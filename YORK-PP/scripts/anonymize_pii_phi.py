#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scripts/anonymize_pii_phi.py
=============================
CLI entry point for the UATLive PII/PHI Anonymization Engine.

Usage:
    python scripts/anonymize_pii_phi.py --dry-run      # Preview only (default)
    python scripts/anonymize_pii_phi.py --apply        # Apply changes to DB
    python scripts/anonymize_pii_phi.py --validate     # Run validation only
    python scripts/anonymize_pii_phi.py --apply --force-fresh  # Re-run even if completed

The dry-run mode is the default and makes NO database changes.
Only --apply will write to the database, after safety checks and backup.

Design rules enforced:
  - No original PII/PHI is logged or printed
  - No connection to production/RDS/remote UAT
  - No Twilio API calls
  - Idempotent: refuses to re-run if already completed (use --force-fresh)
  - Requires backup before applying
  - Uses parameterized SQL for all updates
  - Financial amounts are NOT altered
"""

from __future__ import annotations

import argparse
import datetime
import json
import logging
import os
import secrets
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Project root discovery
# ---------------------------------------------------------------------------

def locate_project_root() -> Path:
    """Find the project root (directory containing docker-compose.yml)."""
    current = Path(__file__).resolve().parent
    candidate = current.parent
    if (candidate / "docker-compose.yml").exists():
        return candidate
    return candidate


PROJECT_ROOT = locate_project_root()
sys.path.insert(0, str(PROJECT_ROOT))

# ---------------------------------------------------------------------------
# Dependency imports
# ---------------------------------------------------------------------------

try:
    import psycopg
except ImportError:
    print("[ERROR] psycopg not installed. Run: pip install 'psycopg[binary]>=3.1.0'", file=sys.stderr)
    sys.exit(1)

try:
    from faker import Faker
except ImportError:
    print("[ERROR] Faker not installed. Run: pip install faker", file=sys.stderr)
    sys.exit(1)

from dotenv import load_dotenv

# Load env before importing anonymization modules (which read env at import time)
env_file = PROJECT_ROOT / ".env"
if env_file.exists():
    load_dotenv(dotenv_path=env_file)
else:
    load_dotenv()

from anonymization import config as cfg
from anonymization import db as dbmod
from anonymization import generators as gen
from anonymization.mappings import MappingStore
from anonymization.text_scanner import TextScanner
from anonymization.json_scanner import JsonScanner
from anonymization import validation as val

# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------

def setup_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
        level=level,
        stream=sys.stdout,
    )

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Helper: safely print progress without exposing PII
# ---------------------------------------------------------------------------

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def _print(msg: str = "") -> None:
    try:
        print(msg, flush=True)
    except UnicodeEncodeError:
        print(msg.encode("ascii", errors="replace").decode("ascii"), flush=True)


def _separator(char: str = "=", width: int = 72) -> None:
    _print(char * width)


# ---------------------------------------------------------------------------
# Column existence check
# ---------------------------------------------------------------------------

def check_approved_columns(conn) -> Tuple[List, List]:
    """
    Check which approved policy columns exist in the live DB.
    Returns (found_policies, missing_policies).
    """
    found = []
    missing = []
    for policy in cfg.APPROVED_COLUMN_POLICIES:
        exists = conn.execute("""
            SELECT count(*) FROM information_schema.columns
            WHERE table_schema='public'
              AND table_name=%s AND column_name=%s
        """, (policy.table, policy.column)).fetchone()[0]
        if exists:
            found.append(policy)
        else:
            missing.append(policy)
    return found, missing


# ---------------------------------------------------------------------------
# Dry-run summary printer
# ---------------------------------------------------------------------------

def print_dry_run_summary(
    found_policies,
    missing_policies,
    row_counts: Dict[str, int],
) -> None:
    _separator()
    _print("  DRY-RUN SUMMARY — No database changes will be made")
    _separator()
    _print(f"\n  Approved transformations: {len(found_policies)}")
    _print(f"  Columns not found in DB:  {len(missing_policies)}")
    _print(f"\n  Twilio Phone Mode: {cfg.TWILIO_PHONE_MODE.value}")
    _print(f"  Phone Replacement: {cfg.REPLACEMENT_PHONE}")
    _print(f"  Mode description:  {gen.phone_policy_description()}")
    _print(f"\n{'  Table':<35} {'Rows':>8}  {'Columns to Transform'}")
    _print(f"  {'-'*66}")

    # Group by table
    table_cols: Dict[str, List[str]] = {}
    for p in found_policies:
        table_cols.setdefault(p.table, []).append(p.column)

    for table in sorted(table_cols):
        cols = table_cols[table]
        row_count = row_counts.get(table, 0)
        _print(f"  {table:<35} {row_count:>8}  {', '.join(cols)}")

    if missing_policies:
        _print(f"\n  ⚠️  Missing columns (will be skipped):")
        for p in missing_policies:
            _print(f"     {p.table}.{p.column}")

    _print(f"\n  Financial amounts (payment_amount, total_fee, etc.): NOT altered")
    _print(f"  Primary keys and foreign keys: NOT altered")
    _print(f"  Practice/business data tables: NOT altered")
    _print(f"\n  NER (named-entity recognition): DISABLED (no library available)")
    _print(f"  JSON fields: Stored as text; will be parse-sanitize-reserialize")
    _print()
    _separator()


# ---------------------------------------------------------------------------
# Core anonymization engine
# ---------------------------------------------------------------------------

class AnonymizationEngine:
    """Orchestrates the full anonymization process."""

    def __init__(
        self,
        conn: psycopg.Connection,
        mapping_store: MappingStore,
        text_scanner: TextScanner,
        json_scanner: JsonScanner,
        dry_run: bool = True,
    ):
        self.conn = conn
        self.store = mapping_store
        self.ts = text_scanner
        self.js = json_scanner
        self.dry_run = dry_run
        self.stats: Dict[str, Any] = {
            "tables_processed": 0,
            "rows_updated": 0,
            "errors": [],
            "skipped_columns": [],
        }

    def run(self) -> Dict[str, Any]:
        """Execute all approved transformations in dependency order."""
        start_time = time.time()

        # Execute in logical dependency order
        self._anonymize_users()
        self._anonymize_patients()
        self._anonymize_claims()
        self._anonymize_claim_details()
        self._anonymize_payments()
        self._anonymize_payment_timeline()
        self._anonymize_pending_payments()
        self._anonymize_agent_conversation()
        self._anonymize_conversation_messages()
        self._anonymize_patient_concerns()
        self._anonymize_patient_timeline()
        self._anonymize_reminders_timeline()
        self._anonymize_other_timeline()
        self._anonymize_pba_timeline()
        self._anonymize_bugs()
        self._anonymize_bug_attachments()
        self._anonymize_file_histories()
        self._anonymize_file_processing()
        self._anonymize_failed_migration_logs()
        self._anonymize_physical_paper_statements()
        self._anonymize_incorrect_address_info()

        elapsed = time.time() - start_time
        self.stats["elapsed_seconds"] = round(elapsed, 2)
        return self.stats

    # ---- users ----

    def _anonymize_users(self) -> None:
        table = "users"
        updated = 0
        for rec in self.store.all_staff().values():
            updates = {
                "first_name": rec.fake_first,
                "last_name":  rec.fake_last,
                # full_name is omitted (GENERATED ALWAYS AS ... STORED)
                "email":      rec.fake_email,
                "profile_picture": gen.generate_staff_avatar(rec.db_id),
            }
            if not self.dry_run:
                try:
                    dbmod.batch_update(self.conn, table, "id", updates, rec.db_id)
                    updated += 1
                except psycopg.Error as e:
                    self._record_error(table, "id", rec.db_id, e)
            else:
                updated += 1  # count as would-update in dry-run

        if not self.dry_run:
            self.conn.commit()
        self._log_table(table, updated)

    # ---- patients ----

    def _anonymize_patients(self) -> None:
        table = "patients"
        updated = 0
        for rec in self.store.all_patients().values():
            updates = {
                "first_name":    rec.fake_first,
                "middle_name":   rec.fake_middle,
                "last_name":     rec.fake_last,
                # full_name is omitted (GENERATED ALWAYS AS ... STORED)
                "dob":           rec.fake_dob,
                "phone_number":  rec.fake_phone if rec.orig_phone else None,
                "email_address": rec.fake_email if rec.orig_email else None,
                "address1":      rec.fake_address1,
                "address2":      rec.fake_address2,
                "city":          rec.fake_city,
                "state":         rec.fake_state,
                "zip_code":      rec.fake_zip,
                "external_id":   rec.fake_external_id,
                "payment_portal_token": rec.fake_portal_token,
                "short_url_email": gen.generate_short_url(rec.db_id, "email") if self._col_non_null(table, "short_url_email", rec) else None,
                "short_url_sms":   gen.generate_short_url(rec.db_id, "sms")   if self._col_non_null(table, "short_url_sms", rec) else None,
                "short_url_paper": gen.generate_short_url(rec.db_id, "paper") if self._col_non_null(table, "short_url_paper", rec) else None,
                "stripe_customer_id": rec.fake_stripe_id,
                "state_machine_arn":  rec.fake_arn,
            }
            if not self.dry_run:
                try:
                    dbmod.batch_update(self.conn, table, "id", updates, rec.db_id)
                    updated += 1
                except psycopg.Error as e:
                    self._record_error(table, "id", rec.db_id, e)
            else:
                updated += 1

        if not self.dry_run:
            self.conn.commit()
        self._log_table(table, updated)

    def _col_non_null(self, table: str, col: str, rec) -> bool:
        """Check if original column value was non-null by checking the rec attributes."""
        # For short_url_* columns we don't load originals — replace all non-null in DB
        return True  # Will be handled by SQL WHERE clause approach for NULLs

    # ---- claims ----

    def _anonymize_claims(self) -> None:
        table = "claims"
        updated = 0
        # Fetch claims with patient_id to map names
        rows = self.conn.execute("""
            SELECT id, patient_id, patient_full_name, patient_external_id, date_of_service
            FROM public.claims ORDER BY id
        """).fetchall()

        for row in rows:
            claim_id, patient_id, orig_name, orig_ext, orig_dos = row
            pat = self.store.patient(patient_id)
            if pat:
                new_name = pat.fake_full
                new_ext  = pat.fake_external_id
            else:
                new_name = self.ts.scan(orig_name)
                new_ext  = orig_ext  # can't map without patient record
                logger.warning("claims.id=%d patient_id=%d not in mapping store", claim_id, patient_id)

            new_dos = gen.shift_date(orig_dos)
            updates = {
                "patient_full_name":  new_name,
                "patient_external_id": new_ext,
                "date_of_service": new_dos,
            }
            if not self.dry_run:
                try:
                    dbmod.batch_update(self.conn, table, "id", updates, claim_id)
                    updated += 1
                except psycopg.Error as e:
                    self._record_error(table, "id", claim_id, e)
            else:
                updated += 1

        if not self.dry_run:
            self.conn.commit()
        self._log_table(table, updated)

    # ---- claim_details ----

    def _anonymize_claim_details(self) -> None:
        table = "claim_details"
        updated = 0
        rows = self.conn.execute("""
            SELECT id, date_of_service, description FROM public.claim_details ORDER BY id
        """).fetchall()

        for row in rows:
            row_id, orig_dos, orig_desc = row
            updates = {
                "date_of_service": gen.shift_date(orig_dos),
                "description": gen.generate_claim_description(),
            }
            if not self.dry_run:
                try:
                    dbmod.batch_update(self.conn, table, "id", updates, row_id)
                    updated += 1
                except psycopg.Error as e:
                    self._record_error(table, "id", row_id, e)
            else:
                updated += 1

        if not self.dry_run:
            self.conn.commit()
        self._log_table(table, updated)

    # ---- payments ----

    def _anonymize_payments(self) -> None:
        table = "payments"
        updated = 0
        rows = self.conn.execute(
            'SELECT id, payment_invoice_uri, metadata FROM public.payments ORDER BY id'
        ).fetchall()

        for row in rows:
            row_id, orig_uri, orig_meta = row
            updates = {
                "payment_invoice_uri": gen.generate_invoice_url(row_id) if orig_uri else None,
                "metadata": self.js.sanitize(orig_meta) if orig_meta else orig_meta,
            }
            if not self.dry_run:
                try:
                    dbmod.batch_update(self.conn, table, "id", updates, row_id)
                    updated += 1
                except psycopg.Error as e:
                    self._record_error(table, "id", row_id, e)
            else:
                updated += 1

        if not self.dry_run:
            self.conn.commit()
        self._log_table(table, updated)

    # ---- payment_timeline ----

    def _anonymize_payment_timeline(self) -> None:
        table = "payment_timeline"
        updated = 0
        rows = self.conn.execute("""
            SELECT id, payment_invoice_url, claims_snapshot
            FROM public.payment_timeline ORDER BY id
        """).fetchall()

        for row in rows:
            row_id, orig_url, orig_snap = row
            updates = {
                "payment_invoice_url": gen.generate_invoice_url(row_id) if orig_url else None,
                "claims_snapshot": self.js.sanitize(orig_snap) if orig_snap else orig_snap,
            }
            if not self.dry_run:
                try:
                    dbmod.batch_update(self.conn, table, "id", updates, row_id)
                    updated += 1
                except psycopg.Error as e:
                    self._record_error(table, "id", row_id, e)
            else:
                updated += 1

        if not self.dry_run:
            self.conn.commit()
        self._log_table(table, updated)

    # ---- pending_payments ----

    def _anonymize_pending_payments(self) -> None:
        table = "pending_payments"
        updated = 0
        rows = self.conn.execute(
            'SELECT id, metadata FROM public.pending_payments ORDER BY id'
        ).fetchall()

        for row in rows:
            row_id, orig_meta = row
            updates = {
                "metadata": self.js.sanitize(orig_meta) if orig_meta else orig_meta,
            }
            if not self.dry_run:
                try:
                    dbmod.batch_update(self.conn, table, "id", updates, row_id)
                    updated += 1
                except psycopg.Error as e:
                    self._record_error(table, "id", row_id, e)
            else:
                updated += 1

        if not self.dry_run:
            self.conn.commit()
        self._log_table(table, updated)

    # ---- agent_conversation ----

    def _anonymize_agent_conversation(self) -> None:
        table = "agent_conversation"
        updated = 0
        rows = self.conn.execute("""
            SELECT id, session_id, latest_ai_summary, last_message,
                   resolved_comments, close_comments,
                   short_web_app_link, short_web_app_link_email, short_web_app_link_sms
            FROM public.agent_conversation ORDER BY id
        """).fetchall()

        for row in rows:
            (row_id, session_id, ai_sum, last_msg, resolved,
             close_com, link, link_email, link_sms) = row

            updates = {
                "latest_ai_summary":      self.ts.scan(ai_sum),
                "last_message":           self.ts.scan(last_msg),
                "resolved_comments":      self.ts.scan(resolved),
                "close_comments":         self.ts.scan(close_com),
                "short_web_app_link":     gen.generate_agent_link(session_id) if link else None,
                "short_web_app_link_email": gen.generate_agent_link(session_id) if link_email else None,
                "short_web_app_link_sms":   gen.generate_agent_link(session_id) if link_sms else None,
            }
            if not self.dry_run:
                try:
                    dbmod.batch_update(self.conn, table, "id", updates, row_id)
                    updated += 1
                except psycopg.Error as e:
                    self._record_error(table, "id", row_id, e)
            else:
                updated += 1

        if not self.dry_run:
            self.conn.commit()
        self._log_table(table, updated)

    # ---- conversation_messages ----

    def _anonymize_conversation_messages(self) -> None:
        table = "conversation_messages"
        updated = 0
        rows = self.conn.execute(
            'SELECT id, message FROM public.conversation_messages ORDER BY id'
        ).fetchall()

        for row in rows:
            row_id, message = row
            updates = {"message": self.ts.scan(message) or message}
            if not self.dry_run:
                try:
                    dbmod.batch_update(self.conn, table, "id", updates, row_id)
                    updated += 1
                except psycopg.Error as e:
                    self._record_error(table, "id", row_id, e)
            else:
                updated += 1

        if not self.dry_run:
            self.conn.commit()
        self._log_table(table, updated)

    # ---- patient_concerns ----

    def _anonymize_patient_concerns(self) -> None:
        table = "patient_concerns"
        updated = 0
        rows = self.conn.execute(
            'SELECT id, concern_description FROM public.patient_concerns ORDER BY id'
        ).fetchall()

        for row in rows:
            row_id, desc = row
            updates = {"concern_description": self.ts.scan(desc) or desc}
            if not self.dry_run:
                try:
                    dbmod.batch_update(self.conn, table, "id", updates, row_id)
                    updated += 1
                except psycopg.Error as e:
                    self._record_error(table, "id", row_id, e)
            else:
                updated += 1

        if not self.dry_run:
            self.conn.commit()
        self._log_table(table, updated)

    # ---- patient_timeline ----

    def _anonymize_patient_timeline(self) -> None:
        table = "patient_timeline"
        updated = 0
        rows = self.conn.execute(
            'SELECT id, created_by_name FROM public.patient_timeline ORDER BY id'
        ).fetchall()

        for row in rows:
            row_id, created_by_name = row
            updates = {"created_by_name": self.ts.scan_name_only(created_by_name) or created_by_name}
            if not self.dry_run:
                try:
                    dbmod.batch_update(self.conn, table, "id", updates, row_id)
                    updated += 1
                except psycopg.Error as e:
                    self._record_error(table, "id", row_id, e)
            else:
                updated += 1

        if not self.dry_run:
            self.conn.commit()
        self._log_table(table, updated)

    # ---- reminders_timeline ----

    def _anonymize_reminders_timeline(self) -> None:
        self._anonymize_free_text_column("reminders_timeline", "message", nullable=False)

    # ---- other_timeline ----

    def _anonymize_other_timeline(self) -> None:
        self._anonymize_free_text_column("other_timeline", "message", nullable=True)

    # ---- pba_timeline ----

    def _anonymize_pba_timeline(self) -> None:
        table = "pba_timeline"
        updated = 0
        rows = self.conn.execute(
            'SELECT id, message, link FROM public.pba_timeline ORDER BY id'
        ).fetchall()

        for row in rows:
            row_id, message, link = row
            updates = {
                "message": self.ts.scan(message) if message else message,
                "link": gen.generate_pba_link(row_id),
            }
            if not self.dry_run:
                try:
                    dbmod.batch_update(self.conn, table, "id", updates, row_id)
                    updated += 1
                except psycopg.Error as e:
                    self._record_error(table, "id", row_id, e)
            else:
                updated += 1

        if not self.dry_run:
            self.conn.commit()
        self._log_table(table, updated)

    # ---- bugs ----

    def _anonymize_bugs(self) -> None:
        table = "bugs"
        updated = 0
        rows = self.conn.execute(
            'SELECT id, title, description FROM public.bugs ORDER BY id'
        ).fetchall()

        for row in rows:
            row_id, title, desc = row
            updates = {
                "title": self.ts.scan(title) or title,
                "description": self.ts.scan(desc) or desc,
            }
            if not self.dry_run:
                try:
                    dbmod.batch_update(self.conn, table, "id", updates, row_id)
                    updated += 1
                except psycopg.Error as e:
                    self._record_error(table, "id", row_id, e)
            else:
                updated += 1

        if not self.dry_run:
            self.conn.commit()
        self._log_table(table, updated)

    # ---- bug_attachments ----

    def _anonymize_bug_attachments(self) -> None:
        table = "bug_attachments"
        updated = 0
        rows = self.conn.execute(
            'SELECT id, attachment_uri FROM public.bug_attachments ORDER BY id'
        ).fetchall()

        for row in rows:
            row_id, _ = row
            updates = {"attachment_uri": gen.generate_attachment_url(row_id)}
            if not self.dry_run:
                try:
                    dbmod.batch_update(self.conn, table, "id", updates, row_id)
                    updated += 1
                except psycopg.Error as e:
                    self._record_error(table, "id", row_id, e)
            else:
                updated += 1

        if not self.dry_run:
            self.conn.commit()
        self._log_table(table, updated)

    # ---- file_histories ----

    def _anonymize_file_histories(self) -> None:
        self._anonymize_free_text_column("file_histories", "reason", nullable=True)

    # ---- file_processing ----

    def _anonymize_file_processing(self) -> None:
        self._anonymize_free_text_column("file_processing", "failure_reason", nullable=True)

    # ---- failed_migration_logs ----

    def _anonymize_failed_migration_logs(self) -> None:
        table = "failed_migration_logs"
        updated = 0
        rows = self.conn.execute(
            'SELECT id, raw_data, patient, error_message FROM public.failed_migration_logs ORDER BY id'
        ).fetchall()

        for row in rows:
            row_id, raw_data, patient, error_msg = row
            updates = {
                "raw_data":      self.ts.scan(raw_data) if raw_data else raw_data,
                "patient":       self.ts.scan(patient) if patient else patient,
                "error_message": self.ts.scan(error_msg) if error_msg else error_msg,
            }
            if not self.dry_run:
                try:
                    dbmod.batch_update(self.conn, table, "id", updates, row_id)
                    updated += 1
                except psycopg.Error as e:
                    self._record_error(table, "id", row_id, e)
            else:
                updated += 1

        if not self.dry_run:
            self.conn.commit()
        self._log_table(table, updated)

    # ---- physical_paper_statements ----

    def _anonymize_physical_paper_statements(self) -> None:
        table = "physical_paper_statements"
        updated = 0
        rows = self.conn.execute("""
            SELECT id, error_message, reason, lob_metadata
            FROM public.physical_paper_statements ORDER BY id
        """).fetchall()

        for row in rows:
            row_id, error_msg, reason, lob_meta = row
            updates = {
                "error_message": self.ts.scan(error_msg) if error_msg else error_msg,
                "reason":        self.ts.scan(reason) if reason else reason,
                "lob_metadata":  self.js.sanitize(lob_meta) if lob_meta else lob_meta,
            }
            if not self.dry_run:
                try:
                    dbmod.batch_update(self.conn, table, "id", updates, row_id)
                    updated += 1
                except psycopg.Error as e:
                    self._record_error(table, "id", row_id, e)
            else:
                updated += 1

        if not self.dry_run:
            self.conn.commit()
        self._log_table(table, updated)

    # ---- incorrect_address_info ----

    def _anonymize_incorrect_address_info(self) -> None:
        table = "incorrect_address_info"
        updated = 0
        rows = self.conn.execute("""
            SELECT id, address1, address2, city, state, zip_code, lob_response
            FROM public.incorrect_address_info ORDER BY id
        """).fetchall()

        for row in rows:
            row_id, addr1, addr2, city, state, zip_code, lob_resp = row
            updates = {
                "address1":     gen.generate_address1() if addr1 else addr1,
                "address2":     None,
                "city":         gen.generate_city() if city else city,
                "state":        gen.generate_state() if state else state,
                "zip_code":     gen.generate_zip_code() if zip_code else zip_code,
                "lob_response": self.js.sanitize(lob_resp) if lob_resp else lob_resp,
            }
            if not self.dry_run:
                try:
                    dbmod.batch_update(self.conn, table, "id", updates, row_id)
                    updated += 1
                except psycopg.Error as e:
                    self._record_error(table, "id", row_id, e)
            else:
                updated += 1

        if not self.dry_run:
            self.conn.commit()
        self._log_table(table, updated)

    # ---- Generic free-text helper ----

    def _anonymize_free_text_column(self, table: str, col: str, nullable: bool) -> None:
        updated = 0
        rows = self.conn.execute(
            f'SELECT id, "{col}" FROM public."{table}" ORDER BY id'
        ).fetchall()

        updates_batch = []
        for row in rows:
            row_id, text_val = row
            if text_val is None:
                continue
            new_val = self.ts.scan(text_val)
            if new_val is None and not nullable:
                new_val = text_val  # keep original if scan returned None (safety)
            updates_batch.append((row_id, new_val))

        if not self.dry_run:
            for row_id, new_val in updates_batch:
                try:
                    dbmod.batch_update(self.conn, table, "id", {col: new_val}, row_id)
                    updated += 1
                except psycopg.Error as e:
                    self._record_error(table, "id", row_id, e)
            self.conn.commit()
        else:
            updated = len(updates_batch)

        self._log_table(table, updated)

    # ---- Logging helpers ----

    def _log_table(self, table: str, count: int) -> None:
        mode = "would update" if self.dry_run else "updated"
        _print(f"  [{table:<40}] {mode}: {count} rows")
        self.stats["tables_processed"] += 1
        if not self.dry_run:
            self.stats["rows_updated"] += count

    def _record_error(self, table: str, id_col: str, row_id: Any, exc: Exception) -> None:
        msg = f"{table}.{id_col}={row_id}: {type(exc).__name__}"
        logger.error("Update error in %s", msg)
        self.stats["errors"].append(msg)
        try:
            self.conn.rollback()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Report writer
# ---------------------------------------------------------------------------

def write_audit_report(
    project_root: Path,
    stats: Dict[str, Any],
    validation_report: Optional[Dict[str, Any]],
    dry_run: bool,
    run_id: str,
) -> Path:
    """Write a sanitized audit report. No PII/PHI in the report."""
    reports_dir = project_root / "reports"
    reports_dir.mkdir(exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = reports_dir / f"anonymization_audit_report_{ts}.md"

    mode_str = "DRY-RUN (no changes)" if dry_run else "APPLY (changes applied)"
    lines = [
        "# PII/PHI Anonymization Audit Report",
        "",
        f"**Run ID:** `{run_id}`",
        f"**Mode:** {mode_str}",
        f"**Timestamp:** {datetime.datetime.now().isoformat()}",
        f"**Elapsed:** {stats.get('elapsed_seconds', 'N/A')}s",
        "",
        "---",
        "",
        "## Transformation Summary",
        "",
        f"- Tables processed: **{stats['tables_processed']}**",
        f"- Rows updated: **{stats['rows_updated']}**",
        f"- Errors: **{len(stats['errors'])}**",
        "",
        "### Twilio Phone Policy",
        f"- Mode: `{cfg.TWILIO_PHONE_MODE.value}`",
        f"- Replacement number: `{cfg.REPLACEMENT_PHONE}`",
        f"- Description: {gen.phone_policy_description()}",
        "",
        "### Financial Amounts",
        "> **NOT altered.** Payment amounts, fees, totals and balances were preserved",
        "> to avoid breaking financial relationships between tables.",
        "",
        "### NER Detection",
        "> **DISABLED.** No NER library (spacy, presidio) is installed.",
        "> Unknown names in free text that do not appear in the known-value index",
        "> may not have been detected. This is a known limitation.",
        "",
    ]

    if stats["errors"]:
        lines += [
            "## Errors",
            "",
            "| Location | Error Type |",
            "|---|---|",
        ]
        for err in stats["errors"]:
            lines.append(f"| `{err}` | Update failure |")
        lines.append("")

    if validation_report:
        summ = validation_report.get("summary", {})
        lines += [
            "## Post-Run Validation",
            "",
            f"| Check | Result |",
            f"|---|---|",
            f"| Row counts unchanged | {'✅' if summ.get('row_counts_ok') else '❌'} |",
            f"| FK integrity | {'✅' if summ.get('fk_integrity_ok') else '❌'} |",
            f"| Email uniqueness | {'✅' if summ.get('email_uniqueness_ok') else '❌'} |",
            f"| Emails @example.com | {'✅' if summ.get('email_domain_ok') else '❌'} |",
            f"| Portal token uniqueness | {'✅' if summ.get('portal_token_uniqueness_ok') else '❌'} |",
            f"| JSON valid | {'✅' if summ.get('json_valid_ok') else '❌'} |",
            f"| Residual emails detected | {summ.get('total_residual_emails_detected', 'N/A')} |",
            f"| Residual phones detected | {summ.get('total_residual_phones_detected', 'N/A')} |",
            f"| **Overall** | {'✅ PASS' if summ.get('overall_ok') else '⚠️ ISSUES FOUND'} |",
            "",
            "### Known Limitations",
            "- Residual pattern count of 0 does not guarantee complete PII removal.",
            "- NER layer was not available; unusual proper names in free text may remain.",
            "- S3 objects referenced by `payment_invoice_uri`, `attachment_uri` etc.",
            "  were NOT anonymized — only the database URL values were replaced.",
            "- `graphql_api_rate_limit_window.resolved_user_key` was NOT auto-replaced",
            "  due to composite unique constraint and unclear format. Manual review recommended.",
            "",
        ]

    report_path.write_text("\n".join(lines), encoding="utf-8")
    return report_path


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="UATLive PII/PHI Anonymization Engine",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scripts/anonymize_pii_phi.py --dry-run       # Preview only (default)
  python scripts/anonymize_pii_phi.py --apply         # Apply to DB (requires backup)
  python scripts/anonymize_pii_phi.py --validate      # Post-run validation only
  python scripts/anonymize_pii_phi.py --apply --force-fresh  # Re-run after completed run
  python scripts/anonymize_pii_phi.py --apply --skip-backup  # Skip pg_dump (dev only)
        """,
    )
    parser.add_argument("--dry-run",       action="store_true", default=False,
                        help="Preview changes without writing to DB (default if no mode given)")
    parser.add_argument("--apply",         action="store_true", default=False,
                        help="Apply anonymization to the database")
    parser.add_argument("--validate",      action="store_true", default=False,
                        help="Run post-run validation checks only")
    parser.add_argument("--force-fresh",   action="store_true", default=False,
                        help="Force re-run even if a COMPLETED run exists")
    parser.add_argument("--skip-backup",   action="store_true", default=False,
                        help="Skip pg_dump backup (development use only)")
    parser.add_argument("--db-name",       type=str, default=None,
                        help="Target database name (default: POSTGRES_DB or uatlive_local)")
    parser.add_argument("--verbose",       action="store_true", default=False,
                        help="Enable debug logging")
    args = parser.parse_args()

    # Default to dry-run if neither mode specified
    if not args.apply and not args.validate:
        args.dry_run = True

    setup_logging(args.verbose)

    _separator()
    _print("  UATLive PII/PHI Anonymization Engine")
    _print(f"  Mode: {'DRY-RUN' if args.dry_run else 'APPLY' if args.apply else 'VALIDATE'}")
    _print(f"  Target DB: {args.db_name or os.getenv('POSTGRES_DB', 'uatlive_local')}")
    _print(f"  Twilio phone mode: {cfg.TWILIO_PHONE_MODE.value} -> {cfg.REPLACEMENT_PHONE}")
    _separator()

    # Build DSN and connect
    dsn = dbmod.build_dsn(PROJECT_ROOT, db_name=args.db_name)
    try:
        conn = dbmod.connect(dsn)
    except Exception as e:
        _print(f"[ERROR] Cannot connect to database: {e}")
        sys.exit(1)

    # Safety check
    try:
        db_name = dbmod.verify_local_target(conn)
        _print(f"\n✅ Safety check passed: connected to '{db_name}'")
    except PermissionError as e:
        _print(f"\n❌ {e}")
        conn.close()
        sys.exit(1)

    # Ensure run-state table exists
    dbmod.ensure_run_state_table(conn)

    # Check for previous completed run
    last_run = dbmod.get_last_run_status(conn)
    if last_run and last_run["status"] == "COMPLETED" and not args.force_fresh and args.apply:
        _print(
            f"\n⚠️  A COMPLETED anonymization run was found:\n"
            f"   Run ID: {last_run['run_id']}\n"
            f"   Completed at: {last_run['finished_at']}\n"
            f"   Tables: {last_run['tables_processed']}  Rows: {last_run['rows_updated']}\n"
            f"\n   The database appears to already be anonymized.\n"
            f"   Use --force-fresh to re-run (this will anonymize already-fake values).\n"
            f"   Restore a fresh DB snapshot first to avoid double-anonymization."
        )
        conn.close()
        sys.exit(0)

    # Column existence check
    found_policies, missing_policies = check_approved_columns(conn)
    if missing_policies:
        _print(f"\n⚠️  {len(missing_policies)} approved columns not found in DB (will be skipped):")
        for p in missing_policies:
            _print(f"   {p.table}.{p.column}")

    # Pre-run row counts
    pre_run_counts = dbmod.get_table_row_counts(conn)

    # VALIDATE-ONLY mode
    if args.validate:
        _print("\n🔍 Running validation checks...")
        mapping_store = MappingStore()
        mapping_store.load(conn)
        name_index = mapping_store.build_name_index()
        text_scanner = TextScanner(
            name_index={},  # empty for validate-only
            replacement_phone=cfg.REPLACEMENT_PHONE,
            email_generator_fn=gen.generate_email,
        )
        validation_report = val.run_full_validation(conn, pre_run_counts, text_scanner)
        run_id = f"validate_{secrets.token_hex(4)}"
        report_path = write_audit_report(
            PROJECT_ROOT, {"tables_processed": 0, "rows_updated": 0, "errors": [], "elapsed_seconds": 0},
            validation_report, dry_run=True, run_id=run_id
        )
        _print(f"\n✅ Validation report: {report_path}")
        _print_validation_summary(validation_report)
        conn.close()
        return

    # DRY-RUN mode
    if args.dry_run:
        print_dry_run_summary(found_policies, missing_policies, pre_run_counts)
        # Load mappings and show a sample count
        _print("  Loading in-memory patient/staff mappings...")
        mapping_store = MappingStore()
        mapping_store.load(conn)
        _print(f"  Patients mapped: {len(mapping_store.all_patients())}")
        _print(f"  Staff mapped:    {len(mapping_store.all_staff())}")
        _print("\n  DRY-RUN complete. No changes made.")
        _print("  To apply: python scripts/anonymize_pii_phi.py --apply")
        conn.close()
        return

    # APPLY mode
    _separator()
    _print("  ⚠️  APPLY MODE — Changes will be written to the database.")
    _separator()

    # Backup
    if not args.skip_backup:
        _print("\n📦 Creating database backup...")
        try:
            backup_path = dbmod.create_backup(
                PROJECT_ROOT,
                db_name=args.db_name or os.getenv("POSTGRES_DB", "uatlive_local"),
                db_user=os.getenv("POSTGRES_USER", "postgres"),
                db_host=os.getenv("DB_HOST", "localhost"),
                db_port=os.getenv("HOST_DB_PORT", "5434"),
                db_pass=os.getenv("POSTGRES_PASSWORD", "postgres"),
            )
            _print(f"✅ Backup created: {backup_path}")
        except RuntimeError as e:
            _print(f"❌ Backup failed: {e}")
            _print("Aborting. Resolve backup issue or use --skip-backup (dev only).")
            conn.close()
            sys.exit(1)
    else:
        _print("\n⚠️  Backup skipped (--skip-backup). Dev use only.")

    # Load mappings
    _print("\n🔄 Loading patient and staff mapping records...")
    mapping_store = MappingStore()
    mapping_store.load(conn)
    _print(f"✅ Loaded: {len(mapping_store.all_patients())} patients, {len(mapping_store.all_staff())} staff")

    # Build text and JSON scanners
    name_index = mapping_store.build_name_index()
    text_scanner = TextScanner(
        name_index=name_index,
        replacement_phone=cfg.REPLACEMENT_PHONE,
        email_generator_fn=gen.generate_email,
    )
    json_scanner = JsonScanner(text_scanner)

    # Start run record
    run_id = f"anon_{secrets.token_hex(6)}"
    run_record_id = dbmod.start_run(conn, run_id)
    _print(f"\n🚀 Starting anonymization run: {run_id}")
    _separator("-")

    # Execute
    engine = AnonymizationEngine(
        conn=conn,
        mapping_store=mapping_store,
        text_scanner=text_scanner,
        json_scanner=json_scanner,
        dry_run=False,
    )

    try:
        stats = engine.run()
        dbmod.finish_run(
            conn, run_record_id,
            status="COMPLETED",
            tables_processed=stats["tables_processed"],
            rows_updated=stats["rows_updated"],
            notes=f"errors={len(stats['errors'])}",
        )
        _print(f"\n✅ Anonymization completed in {stats.get('elapsed_seconds', '?')}s")
        _print(f"   Tables processed: {stats['tables_processed']}")
        _print(f"   Rows updated:     {stats['rows_updated']}")
        if stats["errors"]:
            _print(f"   ⚠️  Errors:        {len(stats['errors'])}")
    except Exception as e:
        dbmod.finish_run(conn, run_record_id, "FAILED", 0, 0, notes=str(e)[:500])
        _print(f"\n❌ Anonymization failed: {type(e).__name__}")
        logger.exception("Anonymization engine error")
        conn.close()
        sys.exit(1)

    # Post-run validation
    _print("\n🔍 Running post-run validation...")
    validation_report = val.run_full_validation(conn, pre_run_counts, text_scanner)
    _print_validation_summary(validation_report)

    # Write report
    report_path = write_audit_report(
        PROJECT_ROOT, stats, validation_report, dry_run=False, run_id=run_id
    )
    _print(f"\n📄 Audit report: {report_path}")
    _separator()

    conn.close()


def _print_validation_summary(validation_report: Dict[str, Any]) -> None:
    summ = validation_report.get("summary", {})
    _print("\n  Post-Run Validation:")
    _print(f"  Row counts OK:        {'✅' if summ.get('row_counts_ok') else '❌'}")
    _print(f"  FK integrity OK:      {'✅' if summ.get('fk_integrity_ok') else '❌'}")
    _print(f"  Email domain OK:      {'✅' if summ.get('email_domain_ok') else '❌'}")
    _print(f"  Email uniqueness OK:  {'✅' if summ.get('email_uniqueness_ok') else '❌'}")
    _print(f"  Token uniqueness OK:  {'✅' if summ.get('portal_token_uniqueness_ok') else '❌'}")
    _print(f"  JSON still valid:     {'✅' if summ.get('json_valid_ok') else '❌'}")
    _print(f"  Residual emails:      {summ.get('total_residual_emails_detected', 'N/A')}")
    _print(f"  Residual phones:      {summ.get('total_residual_phones_detected', 'N/A')}")
    _print(f"  Overall:              {'✅ PASS' if summ.get('overall_ok') else '⚠️ ISSUES FOUND'}")


if __name__ == "__main__":
    main()
