"""
tests/test_integration_and_safety.py
====================================
Comprehensive safety and integration tests covering:
  9.  Preservation of database primary keys and foreign keys
  10. No modifications to non-target fields
  11. Detection of ambiguous names
  12. Idempotency or refusal of repeat execution
  13. Dry-run making no database changes
  14. Rollback and error reporting after an update failure
  15. Post-run constraint and residual-risk validation
"""

import json
import os
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["ANON_SEED"] = "42"

import psycopg
import pytest

from anonymization import config as cfg
from anonymization import db as dbmod
from anonymization import generators as gen
from anonymization.mappings import MappingStore
from anonymization.text_scanner import TextScanner
from anonymization.json_scanner import JsonScanner
from anonymization import validation as val
from scripts.anonymize_pii_phi import AnonymizationEngine


# ---------------------------------------------------------------------------
# Test 9: Preservation of primary keys and foreign keys
# ---------------------------------------------------------------------------

class TestKeyPreservation:
    def test_pk_fk_columns_strictly_excluded_from_policy(self):
        """Verify that neither 'id' nor relational FK columns are ever in APPROVED_COLUMN_POLICIES."""
        pure_fks = {
            "patient_id", "practice_id", "claim_id", "payment_id",
            "conversation_id", "batch_id", "bug_id", "users_id", "practices_id",
            "created_by_id", "updated_by_id", "resolved_by_id", "assigned_operator_id"
        }
        for policy in cfg.APPROVED_COLUMN_POLICIES:
            assert policy.column != "id", f"Primary key column in policy: {policy.table}.{policy.column}"
            assert policy.column not in pure_fks, f"Relational foreign key in policy: {policy.table}.{policy.column}"

    def test_update_queries_never_mutate_primary_key(self):
        """Check that batch_update only sets target columns and leaves PK in WHERE clause."""
        mock_conn = MagicMock()
        dbmod.batch_update(mock_conn, "patients", "id", {"first_name": "Alice"}, 42)
        args, kwargs = mock_conn.execute.call_args
        sql = args[0]
        params = args[1]
        assert 'SET "first_name" = %s' in sql
        assert 'WHERE "id" = %s' in sql
        assert params == ["Alice", 42]


# ---------------------------------------------------------------------------
# Test 10: No modifications to non-target fields
# ---------------------------------------------------------------------------

class TestNonTargetPreservation:
    def test_excluded_tables_have_no_policies(self):
        """Tables like practices, score_board_daily_data, etc. must have 0 policies."""
        excluded_tables = [
            "practices", "practice_master", "communication_approaches",
            "django_migrations", "score_board_daily_data", "users_practices",
            "claims_payments"
        ]
        for tbl in excluded_tables:
            assert tbl not in cfg.POLICY_LOOKUP, f"Non-target table '{tbl}' unexpectedly has policy"

    def test_financial_amounts_not_in_policy(self):
        """Ensure no financial amount columns are in policies."""
        financial_amount_cols = {
            "total_fee", "total_insurance", "total_network_discount",
            "total_paid", "total_manual_paid", "total_resolved_amount",
            "total_due", "statement_total_paid", "fee", "insurance",
            "network_discount", "paid", "due", "payment_amount",
            "remaining_amount", "amount"
        }
        for policy in cfg.APPROVED_COLUMN_POLICIES:
            assert policy.column not in financial_amount_cols, (
                f"Financial amount column unexpectedly targeted: {policy.table}.{policy.column}"
            )


# ---------------------------------------------------------------------------
# Test 11: Detection and handling of ambiguous names
# ---------------------------------------------------------------------------

class TestAmbiguousNames:
    def test_longer_name_preferred_over_substring_first_name(self):
        """When text contains 'John Doe' and index has both 'John' and 'John Doe',
        'John Doe' must be matched first so 'John' doesn't partially corrupt it."""
        ts = TextScanner(
            name_index={
                "John": "Bob",
                "John Doe": "Alice Smith",
                "Doe": "Johnson"
            },
            replacement_phone="+10005550000",
            email_generator_fn=lambda: "test@example.com"
        )
        res = ts.scan("Patient John Doe visited today.")
        assert res == "Patient Alice Smith visited today."

    def test_single_letter_names_ignored_in_index(self):
        """Short ambiguous single characters must not corrupt normal text."""
        store = MappingStore()
        # Mock patient with single letter names
        p = MagicMock()
        p.orig_full = "A B"
        p.orig_first = "A"
        p.orig_last = "B"
        p.orig_middle = None
        p.orig_email = None
        p.orig_external_id = None
        p.fake_full = "Synthetic Name"
        p.fake_first = "Synthetic"
        p.fake_last = "Name"
        store._patients = {1: p}
        store._staff = {}
        index = store.build_name_index()
        assert "A" not in index
        assert "B" not in index


# ---------------------------------------------------------------------------
# Test 12: Idempotency & refusal of repeat execution
# ---------------------------------------------------------------------------

class TestIdempotency:
    def test_get_last_run_status_detects_completed_run(self):
        mock_conn = MagicMock()
        mock_conn.execute.return_value.fetchone.return_value = (
            "anon_123456", "2026-10-19 10:00:00", "2026-10-19 10:05:00",
            "COMPLETED", 21, 1500
        )
        status = dbmod.get_last_run_status(mock_conn)
        assert status is not None
        assert status["status"] == "COMPLETED"
        assert status["run_id"] == "anon_123456"

    def test_run_state_lifecycle(self):
        mock_conn = MagicMock()
        mock_conn.execute.return_value.fetchone.return_value = [10]
        run_id = "test_run_1"
        rec_id = dbmod.start_run(mock_conn, run_id)
        assert rec_id == 10
        mock_conn.commit.assert_called()

        dbmod.finish_run(mock_conn, rec_id, "COMPLETED", 21, 2000, "all ok")
        mock_conn.commit.assert_called()


# ---------------------------------------------------------------------------
# Test 13: Dry-run makes no database changes
# ---------------------------------------------------------------------------

class TestDryRunSafety:
    def test_dry_run_executes_no_updates_or_commits(self):
        mock_conn = MagicMock()
        # Mock empty tables so iterations finish quickly
        mock_conn.execute.return_value.fetchall.return_value = []
        store = MappingStore()
        store._patients = {}
        store._staff = {}
        store._loaded = True

        ts = TextScanner({}, "+10005550000", lambda: "a@example.com")
        js = JsonScanner(ts)
        engine = AnonymizationEngine(mock_conn, store, ts, js, dry_run=True)
        stats = engine.run()

        # In dry run, commit() must never be called
        mock_conn.commit.assert_not_called()
        assert stats["rows_updated"] == 0
        assert stats["tables_processed"] > 0


# ---------------------------------------------------------------------------
# Test 14: Rollback and error reporting after update failure
# ---------------------------------------------------------------------------

class TestRollbackAndErrorReporting:
    def test_rollback_on_update_error(self):
        mock_conn = MagicMock()
        mock_conn.execute.side_effect = psycopg.Error("Unique constraint violation")

        store = MagicMock()
        patient = MagicMock()
        patient.db_id = 999
        patient.fake_first = "Test"
        patient.fake_last = "User"
        patient.fake_full = "Test User"
        patient.fake_middle = None
        patient.orig_phone = "555"
        patient.orig_email = "a@b.com"
        patient.fake_phone = "+10005550000"
        patient.fake_email = "fake@example.com"
        patient.fake_dob = "1990-01-01"
        patient.fake_address1 = "123 Main"
        patient.fake_address2 = None
        patient.fake_city = "City"
        patient.fake_state = "ST"
        patient.fake_zip = "12345"
        patient.fake_external_id = "SYN-000999"
        patient.fake_portal_token = "tok"
        patient.fake_stripe_id = "cus"
        patient.fake_arn = "arn"
        store.all_patients.return_value = {999: patient}
        store.all_staff.return_value = {}

        ts = TextScanner({}, "+10005550000", lambda: "a@example.com")
        js = JsonScanner(ts)
        engine = AnonymizationEngine(mock_conn, store, ts, js, dry_run=False)
        engine._anonymize_patients()

        # Rollback should be invoked when psycopg.Error occurs
        mock_conn.rollback.assert_called()
        assert len(engine.stats["errors"]) == 1
        assert "patients.id=999" in engine.stats["errors"][0]


# ---------------------------------------------------------------------------
# Test 15: Post-run constraint and residual-risk validation
# ---------------------------------------------------------------------------

class TestValidationModule:
    def test_check_email_uniqueness_passes_when_no_dupes(self):
        mock_conn = MagicMock()
        mock_conn.execute.return_value.fetchone.return_value = [0]
        res = val.check_email_uniqueness(mock_conn)
        assert res["ok"] is True
        assert res["duplicates"] == 0

    def test_check_email_uniqueness_fails_when_dupes_exist(self):
        mock_conn = MagicMock()
        mock_conn.execute.return_value.fetchone.return_value = [3]
        res = val.check_email_uniqueness(mock_conn)
        assert res["ok"] is False
        assert res["duplicates"] == 3

    def test_check_email_domain_validation(self):
        mock_conn = MagicMock()
        # [total_non_null, non_example_count]
        mock_conn.execute.return_value.fetchone.return_value = [100, 0]
        res = val.check_email_domain(mock_conn)
        assert res["users.email"]["ok"] is True
        assert res["users.email"]["non_example_count"] == 0

    def test_check_fk_integrity_with_no_violations(self):
        mock_conn = MagicMock()
        # Return 1 FK constraint
        mock_conn.execute.return_value.fetchall.return_value = [
            ("claims_patient_id_fkey", "claims", "patients", ["patient_id"], ["id"])
        ]
        # Return 0 violations
        mock_conn.execute.return_value.fetchone.return_value = [0]
        res = val.check_fk_integrity(mock_conn)
        assert len(res) == 1
        assert res[0]["ok"] is True
        assert res[0]["violations"] == 0
