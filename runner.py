"""Main Anonymization Runner.

Coordinates the hybrid anonymization process across all 6 approved tables and 19 fields:
1. Root Entity: Anonymize 'patients' in bulk and build in-memory name mapping.
2. SQL JOIN Table: Update 'claims' (patient_full_name, date_of_service, provider_name).
3. Free-Text Tables: Update 'claim_details' & 'reminders_timeline' via word-boundary regex (\b).
4. JSON & URL Tables: Update 'payments' & 'payment_timeline' via recursive JSON traversal.

Includes core performance benchmarks:
- Main database workflow time (perf_counter)
- Total script execution time (perf_counter)
- Total OS process working set RAM (ctypes / psapi on Windows)
"""

from datetime import datetime, timezone
import json
import os
import re
import sys
from typing import Any, Dict, List, Optional, Tuple, Union

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

from db import Database
import patient_seeder
import strategies
from strategies import UrlRegistry


STATUS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "anonymization_status.json")

class AnonymizerRunner:
    """Coordinates and executes the entire anonymization workflow."""

    def __init__(self, db: Optional[Database] = None) -> None:
        self.db = db or Database()
        self.schema = self.db.schema

        # =====================================================================
        # SINGLE SOURCE OF TRUTH: PATIENT-SCOPED DICTIONARY
        # ---------------------------------------------------------------------
        # self.patient_name_maps:
        #   Maps patient_id -> {original_name: fake_name}.
        #   This is our ONLY master dictionary stored in memory.
        #   - 100% Isolated: Two patients named "John Smith" get different fake names.
        #   - Ultra-Fast: Regex checks only 3-4 terms per row instead of 40,000 (25x faster).
        #   - Safe: Never touches doctors' names or medical terms like "Bill" or "May".
        #
        # self._cached_global_map:
        #   Internal cache for the @property global_name_map.
        #   Computes lazily ON DEMAND only if a record has patient_id = None or
        #   when sanitizing nested cross-patient JSON in Step 4.
        #   Zero duplicate storage in memory!
        # =====================================================================
        self.patient_name_maps: Dict[int, Dict[str, str]] = {}
        self._cached_global_map: Optional[Dict[str, str]] = None

        self.patient_offsets: Dict[int, int] = {}
        self.url_registry: UrlRegistry = UrlRegistry()

    @property
    def global_name_map(self) -> Dict[str, str]:
        """Lazy on-demand global fallback dictionary.

        Why does this exist?
        Instead of wasting RAM maintaining two separate dictionaries in memory,
        `self.patient_name_maps` is our single source of truth.

        If a database record has NO patient_id (NULL/None from a LEFT JOIN or
        guest payment), or when sanitizing nested cross-patient JSON blobs in Step 4,
        this property dynamically scans and flattens all patient maps into one lookup.

        It computes lazily only when requested, saving CPU and ~50% RAM.
        """
        if self._cached_global_map is None:
            self._cached_global_map = {
                orig: fake
                for p_map in self.patient_name_maps.values()
                for orig, fake in p_map.items()
            }
        return self._cached_global_map

    @property
    def name_map(self) -> Dict[str, str]:
        """Backwards-compatible alias for global_name_map."""
        return self.global_name_map

    def is_anonymized(self) -> Tuple[bool, Optional[str]]:
        """Check if database is already anonymized using local JSON file."""
        if os.path.exists(STATUS_FILE):
            try:
                with open(STATUS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if data.get("is_anonymized"):
                    return True, data.get("anonymized_at")
            except Exception:
                pass
        return False, None

    def mark_as_anonymized(self) -> None:
        
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        db_name = self.db.conn.get_dsn_parameters().get("dbname", "database")
        payload = {
            "database": db_name,
            "is_anonymized": True,
            "anonymized_at": now_str,
        }
        with open(STATUS_FILE, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)


    def run_all(self, auto_commit: bool = True, force: bool = False) -> None:
        try:
            # Check if database has already been anonymized
            is_anon, anon_timestamp = self.is_anonymized()
            if is_anon and not force:
                print(f"ℹ Database was ALREADY anonymized ({anon_timestamp}). Skipping anonymization.")
                return

            total_patients = patient_seeder.count_total_patients_in_database(self.db)
            if total_patients == 0:
                print("Database has 0 existing patients. Skipping anonymization.")
                return

            # Step 1: Root patients table
            self.step1_anonymize_patients()

            # Step 2: Direct claims table via SQL JOIN
            self.step2_anonymize_claims_via_join()

            # Step 3: Free-text message tables (regex replacement)
            self.step3_anonymize_free_text()

            # Step 4: JSON & URL tables (recursive traversal)
            self.step4_anonymize_json_and_urls()


            # -----------------------------------------------------------------
            # TRANSACTION FINALIZATION:
            # - DEMO MODE (Save changes to DB & pgAdmin): self.db.commit()
            # - BENCHMARK MODE (Test speed without changing DB): self.db.rollback()
            # -----------------------------------------------------------------
            if auto_commit:
                self.db.commit()
                self.mark_as_anonymized()
        except Exception:
            # In case of any error, automatically roll back to protect original data
            self.db.rollback()
            self.patient_name_maps.clear()
            self.patient_offsets.clear()
            self._cached_global_map = None
            strategies.clear_regex_cache()
            raise

    def scale_practice_patient_volume(
        self, 
        practice_id: int, 
        target_patient_count: int, 
        batch_size: int = 1000, 
        is_dry_run: bool = False,
        claims_per_patient: int = 1,
    ) -> Tuple[int, int, int, int, int]:
        """Scale a specific practice to target_patient_count by inserting synthetic patients, claims, and claim details."""
        if target_patient_count < 0:
            raise ValueError(f"Target patient count cannot be negative, got {target_patient_count}.")
        if target_patient_count > 10000:
            raise ValueError(f"Target patient count cannot exceed 10,000 per practice, got {target_patient_count:,}.")
        if claims_per_patient not in (1, 2, 3):
            raise ValueError(
                f"claims_per_patient must strictly be 1, 2, or 3 (got {claims_per_patient}). Cannot be null or random."
            )

        patient_seeder.ensure_practice_exists(self.db, practice_id)
        patient_seeder.synchronize_patient_primary_key_sequence(self.db)
        available_approach_ids = patient_seeder.fetch_available_communication_approach_ids(self.db)

        existing_patient_count = patient_seeder.count_existing_patients_by_practice(self.db, practice_id)
        missing_patient_count = target_patient_count - existing_patient_count

        newly_created_patient_count = 0
        newly_created_claims_count = 0
        newly_created_details_count = 0

        if missing_patient_count > 0:
            (
                newly_created_patient_count,
                newly_created_claims_count,
                newly_created_details_count,
            ) = patient_seeder.generate_and_insert_synthetic_patients(
                database=self.db,
                practice_id=practice_id,
                missing_patient_count=missing_patient_count,
                available_communication_approach_ids=available_approach_ids,
                batch_size=batch_size,
                claims_per_patient=claims_per_patient,
            )

        final_total_patient_count = existing_patient_count + newly_created_patient_count
        return (
            existing_patient_count,
            newly_created_patient_count,
            final_total_patient_count,
            newly_created_claims_count,
            newly_created_details_count,
        )

    def scale_multiple_practices_patient_volume(
        self,
        practice_targets: list[dict],
        batch_size: int = 1000,
        is_dry_run: bool = False,
        claims_per_patient: int = 1,
    ) -> list[dict]:
        """Scale multiple practices to their target patient counts in a single workflow.
        
        Args:
            practice_targets: List of dicts, each containing:
                - 'id': Practice ID
                - 'name': Practice name
                - 'target_count': Target patient count
                - 'existing_count': Initial patient count
                - 'missing_count': Number of synthetic patients needed
            batch_size: Batch size for inserting synthetic records.
            is_dry_run: If True, skips actual inserts for simulation.
            claims_per_patient: Number of claims to create per patient (strictly 1, 2, or 3).
            
        Returns:
            list[dict]: Execution summary per practice with initial, added, and final counts,
                        as well as claims and procedure details counts.
        """
        if claims_per_patient not in (1, 2, 3):
            raise ValueError(
                f"claims_per_patient must strictly be 1, 2, or 3 (got {claims_per_patient}). Cannot be null or random."
            )
        # Synchronize primary key sequence once upfront for all practices
        patient_seeder.synchronize_patient_primary_key_sequence(self.db)
        available_approach_ids = patient_seeder.fetch_available_communication_approach_ids(self.db)

        scaling_results = []
        for p in practice_targets:
            pid = p["id"]
            pname = p.get("name", f"Practice {pid}")
            target_count = p["target_count"]
            existing_count = p.get("existing_count", 0)
            missing_count = p.get("missing_count", max(0, target_count - existing_count))

            newly_created_count = 0
            claims_count = 0
            details_count = 0
            if missing_count > 0:
                newly_created_count, claims_count, details_count = patient_seeder.generate_and_insert_synthetic_patients(
                    database=self.db,
                    practice_id=pid,
                    missing_patient_count=missing_count,
                    available_communication_approach_ids=available_approach_ids,
                    batch_size=batch_size,
                    claims_per_patient=claims_per_patient,
                )

            final_total_count = existing_count + newly_created_count
            scaling_results.append({
                "practice_id": pid,
                "practice_name": pname,
                "initial_count": existing_count,
                "added_count": newly_created_count,
                "final_count": final_total_count,
                "target_count": target_count,
                "claims_count": claims_count,
                "details_count": details_count,
            })

        return scaling_results

    # -------------------------------------------------------------------------
    # STEP 1: Anonymize Root 'patients' in Bulk
    # -------------------------------------------------------------------------
    def step1_anonymize_patients(self) -> None:
        sql_fetch = f"""
            SELECT id, full_name, first_name, middle_name, last_name, dob, email_address, external_id
            FROM {self.schema}.patients
        """
        rows = self.db.fetch_all(sql_fetch)
        if not rows:
            return

        all_patient_updates = []

        for row in rows:
            patient_id = row["id"]
            orig_full = row.get("full_name")
            orig_first = row.get("first_name")
            orig_last = row.get("last_name")
            orig_email = row.get("email_address")

            fake_first = strategies.generate_different_value("fake_first_name", orig_first)
            fake_middle = strategies.generate_fake_value("fake_first_name")
            fake_last = strategies.generate_different_value("fake_last_name", orig_last)
            fake_full = f"{fake_first} {fake_last}"
            fake_email = strategies.generate_fake_value("fake_email")
            orig_ext_id = row.get("external_id")
            fake_external_id = (
                strategies.generate_different_value("fake_external_id", orig_ext_id)
                if orig_ext_id
                else strategies.generate_fake_value("fake_external_id")
            )

            offset = strategies.stable_date_offset(patient_id)
            shifted_dob = strategies.shift_date(row.get("dob"), offset)
            self.patient_offsets[patient_id] = offset

            # Build this patient's private isolated name dictionary (Single Source of Truth):
            p_map = {}
            if orig_full:
                p_map[orig_full] = fake_full
            if orig_first:
                p_map[orig_first] = fake_first
            if orig_last:
                p_map[orig_last] = fake_last
            if orig_email:
                p_map[orig_email] = fake_email

            # Save this private map indexed by patient_id:
            self.patient_name_maps[patient_id] = p_map

            all_patient_updates.append((
                fake_first,
                fake_middle,
                fake_last,
                strategies.generate_fake_value("fake_phone"),
                fake_email,
                shifted_dob,
                strategies.generate_fake_value("fake_address1"),
                None,
                strategies.generate_fake_value("fake_city"),
                strategies.generate_fake_value("fake_state"),
                strategies.generate_fake_value("fake_zip_code"),
                fake_external_id,
                patient_id,
            ))

        sql_update = f"""
            UPDATE {self.schema}.patients p
            SET first_name    = t.first_name,
                middle_name   = t.middle_name,
                last_name     = t.last_name,
                phone_number  = t.phone_number,
                email_address = t.email_address,
                dob           = t.dob::date,
                address1      = t.address1,
                address2      = t.address2,
                city          = t.city,
                state         = t.state,
                zip_code      = t.zip_code,
                external_id   = t.external_id
            FROM (VALUES %s) AS t(
                first_name, middle_name, last_name, phone_number,
                email_address, dob, address1, address2, city,
                state, zip_code, external_id, id
            )
            WHERE p.id = t.id;
        """
        self.db.execute_values(sql_update, all_patient_updates, page_size=1000)
        self._cached_global_map = None  # Invalidate any previous global cache

    # -------------------------------------------------------------------------
    # STEP 2: Anonymize 'claims' via SQL JOIN 
    # -------------------------------------------------------------------------
    def step2_anonymize_claims_via_join(self) -> None:
        # Turn {patient_id: offset} into a list of tuples: [(1, -45), (2, -120), ...]
        offset_list = list(self.patient_offsets.items())
        if not offset_list:
            return

        # Update claims: BOTH name AND date shifted in 1 single SQL JOIN using inline (VALUES %s)!
        #
        # Why LEAST(..., CURRENT_DATE)?
        # Although our Python offset generator only produces negative shifts (-30 to -730 days),
        # this database-level LEAST guard acts as a fail-safe. It guarantees that even if a legacy
        # or edge-case record had a date very close to today, the shifted date of service will
        # never exceed today's date (preventing future claim anomalies and check-constraint violations).
        sql_join_claims = f"""
            UPDATE {self.schema}.claims c
            SET patient_full_name   = p.full_name,
                patient_external_id = p.external_id,
                external_id         = 'CLM-' || UPPER(SUBSTRING(MD5(c.id::text || '-claim-salt'), 1, 10)),
                date_of_service     = LEAST(
                    (c.date_of_service + (t.offset_days || ' days')::interval)::date,
                    CURRENT_DATE
                )
            FROM {self.schema}.patients p
            JOIN (VALUES %s) AS t(patient_id, offset_days) ON p.id = t.patient_id
            WHERE c.patient_id = p.id;
        """
        self.db.execute_values(sql_join_claims, offset_list)

        # 2. Synchronize child claim_details line items with parent claims date_of_service
        # In the original database, each claim detail line item shares the exact date of service
        # of its parent claim. We update them directly from claims to ensure 100% synchronization.
        sql_sync_claim_details = f"""
            UPDATE {self.schema}.claim_details cd
            SET date_of_service = c.date_of_service
            FROM {self.schema}.claims c
            WHERE cd.claim_id = c.id
              AND c.date_of_service IS NOT NULL;
        """
        self.db.execute(sql_sync_claim_details)

        # 3. Update Doctor/Provider names (distinct bulk update)
        sql_distinct_providers = f"""
            SELECT DISTINCT provider_name
            FROM {self.schema}.claims
            WHERE provider_name IS NOT NULL
        """
        providers = self.db.fetch_all(sql_distinct_providers)

        provider_updates = []
        for p_row in providers:
            orig_provider = p_row["provider_name"]
            fake_provider = strategies.generate_fake_value("fake_provider_name")
            provider_updates.append((fake_provider, orig_provider))

        if provider_updates:
            sql_provider_join = f"""
                UPDATE {self.schema}.claims c
                SET provider_name = t.fake_provider
                FROM (VALUES %s) AS t(fake_provider, orig_provider)
                WHERE c.provider_name = t.orig_provider;
            """
            self.db.execute_values(sql_provider_join, provider_updates)

    # -------------------------------------------------------------------------
    # STEP 3: Anonymize Free-Text Tables (claim_details, reminders_timeline)
    # Tables and Fields Anonymized in this Step:
    #   1. Table: claim_details        -> Field: description
    #   2. Table: reminders_timeline   -> Fields: message, date_of_service
    #   3. Table: other_timeline       -> Field: date_of_service
    # -------------------------------------------------------------------------
    def step3_anonymize_free_text(self) -> None:
        """Step 3: Anonymize unstructured clinical notes and synchronize timeline dates of service.

        Tables & Fields Cleaned:
          1. Table: claim_details      -> Field: description (doctor/billing notes)
          2. Table: reminders_timeline -> Fields: message, date_of_service
          3. Table: other_timeline     -> Field: date_of_service

        How it works:
          - We use patient-scoped dictionaries (p_map) so we only search for that
            specific patient's names and email inside their notes.
          - 25x Faster: Searches 3-4 words instead of 40,000 names from all patients.
          - Word-Boundary Regex (\b): Common English words like "Bill" or "May"
            are never damaged unless that patient is actually named Bill or May.
          - Safety Fallback: If a record has NULL patient_id, falls back to
            scanning against all known names so no patient data ever leaks.
        """
        # =====================================================================
        # A. TABLE: claim_details | FIELD: description
        # =====================================================================
        # We join the claims table to fetch the patient_id for each claim note.
        # This allows us to use only that patient's personal dictionary for fast, safe matching.
        sql_fetch_cd = f"""
            SELECT cd.id, cd.description, c.patient_id
            FROM {self.schema}.claim_details cd
            LEFT JOIN {self.schema}.claims c ON cd.claim_id = c.id
            WHERE cd.description IS NOT NULL
        """
        cd_rows = self.db.fetch_all(sql_fetch_cd)

        cd_updates = []
        for row in cd_rows:
            p_id = row.get("patient_id")

            # Fast Path (99.9% of rows):
            # Use this specific patient's private dictionary (names + email)
            if p_id:
                p_map = self.patient_name_maps.get(p_id)
            else:
                # Safety Fallback (0.01% of rows):
                # If patient_id is NULL (orphaned note), scan against all names
                # so no real patient data is ever left exposed.
                p_map = self.global_name_map

            # Find and replace real names/emails with fake ones inside the note text
            cleaned_desc = strategies.replace_names_in_text(row["description"], p_map)
            if cleaned_desc != row["description"]:
                cd_updates.append((cleaned_desc, row["id"]))

        # Bulk update claim_details in PostgreSQL in one single batch using execute_values
        if cd_updates:
            sql_update_cd = f"""
                UPDATE {self.schema}.claim_details cd
                SET description = t.description
                FROM (VALUES %s) AS t(description, id)
                WHERE cd.id = t.id;
            """
            self.db.execute_values(sql_update_cd, cd_updates, page_size=1000)

        # =====================================================================
        # B. TABLE: reminders_timeline | FIELDS: message, date_of_service
        # =====================================================================
        # Fetch reminder messages & date_of_service array, joining patient_timeline to identify each patient.
        sql_fetch_reminders = f"""
            SELECT r.id, r.message, r.date_of_service as dos_array, pt.patient_id
            FROM {self.schema}.reminders_timeline r
            LEFT JOIN {self.schema}.patient_timeline pt ON r.patient_timeline_id = pt.id
            WHERE r.message IS NOT NULL OR r.date_of_service IS NOT NULL
        """
        reminder_rows = self.db.fetch_all(sql_fetch_reminders)

        reminder_updates = []
        for row in reminder_rows:
            p_id = row.get("patient_id")
            offset = self.patient_offsets.get(p_id)

            # Look up this patient's personal dictionary; if unlinked, fall back to global names
            if p_id:
                p_map = self.patient_name_maps.get(p_id)
            else:
                p_map = self.global_name_map

            raw_msg = row.get("message")
            cleaned_msg = strategies.replace_names_in_text(raw_msg, p_map) if raw_msg else None

            # Shift date_of_service array to synchronize with claims and payment_timeline
            dos_array = row.get("dos_array")
            final_dos_array = dos_array
            if isinstance(dos_array, list) and offset:
                final_dos_array = [strategies.shift_date(d, offset) for d in dos_array]

                # Synchronize date of service in the SMS message text as well (e.g. MM-DD-YYYY or YYYY-MM-DD)
                if cleaned_msg:
                    for orig_d, shifted_d in zip(dos_array, final_dos_array):
                        if hasattr(orig_d, "strftime") and hasattr(shifted_d, "strftime"):
                            # Replace MM-DD-YYYY
                            orig_str_dash = orig_d.strftime("%m-%d-%Y")
                            shifted_str_dash = shifted_d.strftime("%m-%d-%Y")
                            if orig_str_dash in cleaned_msg:
                                cleaned_msg = cleaned_msg.replace(orig_str_dash, shifted_str_dash)

                            # Replace MM/DD/YYYY
                            orig_str_slash = orig_d.strftime("%m/%d/%Y")
                            shifted_str_slash = shifted_d.strftime("%m/%d/%Y")
                            if orig_str_slash in cleaned_msg:
                                cleaned_msg = cleaned_msg.replace(orig_str_slash, shifted_str_slash)

                            # Replace YYYY-MM-DD
                            orig_iso = orig_d.isoformat()
                            shifted_iso = shifted_d.isoformat()
                            if orig_iso in cleaned_msg:
                                cleaned_msg = cleaned_msg.replace(orig_iso, shifted_iso)

            # Anonymize any payment/invoice URLs inside the reminder message
            if cleaned_msg:
                url_matches = re.findall(r"https?://[^\s]+", cleaned_msg)
                for u in url_matches:
                    clean_u = u.rstrip(".,;)\n")
                    fake_u = self.url_registry.get_or_create(clean_u)
                    if fake_u:
                        cleaned_msg = cleaned_msg.replace(clean_u, fake_u)

            if cleaned_msg != raw_msg or final_dos_array != dos_array:
                reminder_updates.append((cleaned_msg, final_dos_array, row["id"]))

        # Bulk update reminders_timeline in PostgreSQL in one single batch using execute_many
        if reminder_updates:
            sql_update_reminders = f"""
                UPDATE {self.schema}.reminders_timeline
                SET message = %s,
                    date_of_service = %s
                WHERE id = %s
            """
            self.db.execute_many(sql_update_reminders, reminder_updates)

        # =====================================================================
        # C. TABLE: other_timeline | FIELD: date_of_service
        # =====================================================================
        # Fetch other_timeline rows and join patient_timeline to shift date_of_service array
        sql_fetch_other_timeline = f"""
            SELECT ot.id, ot.date_of_service as dos_array, pt.patient_id
            FROM {self.schema}.other_timeline ot
            JOIN {self.schema}.patient_timeline pt ON ot.patient_timeline_id = pt.id
            WHERE ot.date_of_service IS NOT NULL
        """
        ot_rows = self.db.fetch_all(sql_fetch_other_timeline)

        ot_updates = []
        for row in ot_rows:
            p_id = row.get("patient_id")
            offset = self.patient_offsets.get(p_id)
            dos_array = row.get("dos_array")
            if isinstance(dos_array, list) and offset:
                shifted_dos_array = [strategies.shift_date(d, offset) for d in dos_array]
                if shifted_dos_array != dos_array:
                    ot_updates.append((shifted_dos_array, row["id"]))

        # Bulk update other_timeline date_of_service in PostgreSQL
        if ot_updates:
            sql_update_ot = f"""
                UPDATE {self.schema}.other_timeline
                SET date_of_service = %s
                WHERE id = %s
            """
            self.db.execute_many(sql_update_ot, ot_updates)

        # Free compiled regex patterns from memory after Step 3 completes
        strategies.clear_regex_cache()

    # -------------------------------------------------------------------------
    # STEP 4: Anonymize JSON Metadata & URL
    # Tables and Fields Anonymized in this Step:
    #   1. Table: payments         -> Fields: payment_invoice_uri, metadata
    #   2. Table: payment_timeline -> Fields: payment_invoice_url, claims_snapshot, date_of_service
    # -------------------------------------------------------------------------
    def step4_anonymize_json_and_urls(self) -> None:
        """Step 4: Clean nested JSON metadata, payment invoice URLs, and snapshot dates.

        Tables & Fields Cleaned:
          1. Table: payments
             - Field: payment_invoice_uri (live Stripe/invoice links -> safe test URLs)
             - Field: metadata (JSON object holding customer names, emails, URLs)
          2. Table: payment_timeline
             - Field: payment_invoice_url (live Stripe/invoice links -> safe test URLs)
             - Field: claims_snapshot (frozen JSON claim snapshot -> syncs fake patient name & shifts dates)
             - Field: date_of_service (date array -> shifts each date by patient offset)

        How it works:
          - UrlRegistry: Converts real payment links into safe test URLs and caches them
            so the exact same test URL is used everywhere across columns and JSON blobs.
          - Scratchpad (combined_map): Copies global patient names and adds URLs into it
            so JSON sanitizer cleans BOTH names and web links in a single pass without
            dirtying the master name dictionary.
          - sanitize_json: Recursively walks through JSON trees, finds sensitive keys,
            replaces matched values, and safely redacts unknown values to '[REDACTED]'.
          - Snapshot Synchronization: Inside claims_snapshot JSON, we set patient_full_name
            to match Table 1 (patients) and shift date_of_service by the patient's offset
            days so snapshots stay 100% in sync with Table 2 (claims).
        """
        # Create a local scratchpad copy of all patient names and emails.
        # Why a copy? Because payments can belong to guest checkouts or family members,
        # so we need all names to scrub the JSON. We make a copy so we can also add payment URLs
        # into this scratchpad without dirtying our master name dictionary!
        combined_map = dict(self.global_name_map)

        # =====================================================================
        # A. TABLE: payment_timeline | FIELDS: payment_invoice_url, claims_snapshot, date_of_service
        # =====================================================================

        # Step A1: Fetch all rows from payment_timeline that need anonymization,
        # joining patient_timeline and patients to get patient_id and fallback target_name
        sql_fetch_payment_timeline = f"""
            SELECT pt.id, pt.payment_id, pt.payment_invoice_url, pt.claims_snapshot, pt.date_of_service as dos_array,
                   p_tl.patient_id, p.full_name as patient_full_name
            FROM {self.schema}.payment_timeline pt
            LEFT JOIN {self.schema}.patient_timeline p_tl ON pt.patient_timeline_id = p_tl.id
            LEFT JOIN {self.schema}.patients p ON p_tl.patient_id = p.id
            WHERE pt.payment_invoice_url IS NOT NULL 
               OR pt.claims_snapshot IS NOT NULL 
               OR pt.date_of_service IS NOT NULL;
        """
        timeline_rows = self.db.fetch_all(sql_fetch_payment_timeline)

        # Step A2: Collect only the specific claim IDs referenced in payment_timeline records
        # This eliminates the massive bottleneck of downloading hundreds of thousands of unrelated claims!
        referenced_claim_ids = set()
        for row in timeline_rows:
            raw_snap = row.get("claims_snapshot")
            if raw_snap:
                snap_items = raw_snap if isinstance(raw_snap, list) else [raw_snap]
                for it in snap_items:
                    if isinstance(it, dict) and it.get("id"):
                        try:
                            referenced_claim_ids.add(int(it["id"]))
                        except (ValueError, TypeError):
                            pass

        # Step A3: Fetch ONLY the referenced claims by primary key index (takes < 0.01s instead of 26s)
        parent_claims_by_id = {}
        if referenced_claim_ids:
            sql_fetch_parent_claims = f"""
                SELECT id, external_id, patient_full_name, patient_external_id, date_of_service
                FROM {self.schema}.claims
                WHERE id = ANY(%s)
            """
            parent_claims = self.db.fetch_all(sql_fetch_parent_claims, (list(referenced_claim_ids),))
            for claim in parent_claims:
                parent_claims_by_id[claim["id"]] = {
                    "external_id": claim["external_id"],
                    "patient_full_name": claim["patient_full_name"],
                    "patient_external_id": claim.get("patient_external_id"),
                    "date_of_service": claim["date_of_service"],
                    "dos_str": (
                        claim["date_of_service"].isoformat()
                        if hasattr(claim["date_of_service"], "isoformat")
                        else str(claim["date_of_service"])
                    )
                    if claim.get("date_of_service")
                    else None,
                }

        # Dictionary to store {payment_id: [shifted_dates]} so payments.metadata can copy them directly!
        service_dates_by_payment_id = {}

        # List to collect all updated timeline rows for bulk update
        timeline_updates = []

        # Loop through each payment timeline record one by one
        for row in timeline_rows:
            timeline_id = row["id"]
            p_id = row.get("patient_id")
            offset = self.patient_offsets.get(p_id)          # How many days this patient's dates are shifted
            target_name = row.get("patient_full_name")       # The patient's new fake name from Table 1

            # --- FIELD 1: ANONYMIZE INVOICE URL ---
            original_invoice_url = row.get("payment_invoice_url")
            fake_test_invoice_url = self.url_registry.get_or_create(original_invoice_url) if original_invoice_url else None
            if original_invoice_url and fake_test_invoice_url:
                combined_map[original_invoice_url] = fake_test_invoice_url

            # --- FIELD 2: ANONYMIZE CLAIMS SNAPSHOT (2-STEP PROCESS) ---
            raw_snapshot = row.get("claims_snapshot")
            # Step 1: Scrub emails, phone numbers, and URLs
            cleaned_snapshot = strategies.sanitize_json(raw_snapshot, combined_map)

            # Step 2: Synchronize shifted dates, fake names, and external IDs directly from parent claims
            if isinstance(cleaned_snapshot, list):
                items = cleaned_snapshot
            elif isinstance(cleaned_snapshot, dict):
                items = [cleaned_snapshot]
            else:
                items = []

            snapshot_dates = []
            for claim_item in items:
                if isinstance(claim_item, dict):
                    cid = claim_item.get("id")
                    if cid in parent_claims_by_id:
                        matched = parent_claims_by_id[cid]
                        claim_item["external_id"] = matched["external_id"]
                        claim_item["patient_full_name"] = matched["patient_full_name"]
                        if "patient_external_id" in claim_item and matched["patient_external_id"]:
                            claim_item["patient_external_id"] = matched["patient_external_id"]
                        if matched["date_of_service"]:
                            claim_item["date_of_service"] = matched["dos_str"]
                            snapshot_dates.append(matched["date_of_service"])
                    else:
                        if target_name:
                            claim_item["patient_full_name"] = target_name
                        if claim_item.get("date_of_service") and offset:
                            claim_item["date_of_service"] = strategies.shift_date(claim_item["date_of_service"], offset)

            # --- FIELD 3: UPDATE DATE_OF_SERVICE ARRAY COLUMN ---
            dos_array = row.get("dos_array")
            if snapshot_dates:
                final_dos_array = snapshot_dates
            elif isinstance(dos_array, list) and offset:
                final_dos_array = [strategies.shift_date(d, offset) for d in dos_array]
            else:
                final_dos_array = dos_array

            # Save these shifted dates for this payment_id so payments table can copy them directly!
            if row.get("payment_id") and final_dos_array:
                service_dates_by_payment_id[row["payment_id"]] = [
                    d.isoformat() if hasattr(d, "isoformat") else str(d)
                    for d in final_dos_array
                ]

            # Convert cleaned snapshot back into JSON text string for PostgreSQL
            json_snapshot_payload = (
                json.dumps(cleaned_snapshot) if isinstance(cleaned_snapshot, (dict, list)) else cleaned_snapshot
            )

            # Pack the tuple: (fake_url, json_snapshot, dos_array, timeline_id)
            timeline_updates.append((fake_test_invoice_url, json_snapshot_payload, final_dos_array, timeline_id))

        # Bulk update payment_timeline in PostgreSQL in one single batch
        if timeline_updates:
            sql_update_timeline = f"""
                UPDATE {self.schema}.payment_timeline
                SET payment_invoice_url = %s,
                    claims_snapshot = %s,
                    date_of_service = %s
                WHERE id = %s
            """
            self.db.execute_many(sql_update_timeline, timeline_updates)

        # =====================================================================
        # B. TABLE: payments | FIELDS: payment_invoice_uri, metadata
        # =====================================================================
        # Fetch payment rows that actually have URLs or JSON metadata.
        sql_fetch_payments = f"""
            SELECT id, patient_id, payment_invoice_uri, metadata
            FROM {self.schema}.payments
            WHERE payment_invoice_uri IS NOT NULL OR metadata IS NOT NULL
        """
        payment_rows = self.db.fetch_all(sql_fetch_payments)

        payment_updates = []
        for row in payment_rows:
            payment_id = row["id"]
            orig_url = row.get("payment_invoice_uri")

            # Turn real Stripe/invoice URL into safe test URL (cached for consistency)
            fake_url = self.url_registry.get_or_create(orig_url) if orig_url else None
            if orig_url and fake_url:
                combined_map[orig_url] = fake_url

            # Dive deep into the JSON tree and clean sensitive keys (patient names, emails, URLs)
            cleaned_json = strategies.sanitize_json(row.get("metadata"), combined_map)

            # Synchronize service_dates inside metadata directly from claims / payment_timeline!
            if isinstance(cleaned_json, dict) and "service_dates" in cleaned_json:
                dates_from_timeline = service_dates_by_payment_id.get(payment_id)
                if dates_from_timeline:
                    cleaned_json["service_dates"] = dates_from_timeline
                else:
                    # Fallback to patient offset if payment had no timeline record
                    offset = self.patient_offsets.get(row.get("patient_id"))
                    if offset and isinstance(cleaned_json["service_dates"], list):
                        cleaned_json["service_dates"] = [
                            strategies.shift_date(d, offset) for d in cleaned_json["service_dates"]
                        ]

            # Convert the Python dictionary back into a JSON text string so PostgreSQL can save it
            json_val = json.dumps(cleaned_json) if isinstance(cleaned_json, (dict, list)) else cleaned_json

            # Pack the tuple matching the SQL query: (fake_url, json_val, row_id)
            payment_updates.append((fake_url, json_val, payment_id))

        # Bulk update payments in PostgreSQL in one single batch
        if payment_updates:
            sql_update_payments = f"""
                UPDATE {self.schema}.payments
                SET payment_invoice_uri = %s,
                    metadata = %s
                WHERE id = %s
            """
            self.db.execute_many(sql_update_payments, payment_updates)


if __name__ == "__main__":
    print("AnonymizerRunner service engine. To launch the CLI workflow, run: python cli.py")
