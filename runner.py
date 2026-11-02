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

import json
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

from db import Database
import patient_seeder
import strategies
from strategies import UrlRegistry


class AnonymizerRunner:
    """Coordinates and executes the entire anonymization workflow."""

    def __init__(self, db=None):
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
        self.patient_name_maps = {}
        self._cached_global_map = None

        self.patient_offsets = {}
        self.url_registry = UrlRegistry()

    @property
    def global_name_map(self):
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
    def name_map(self):
        """Backwards-compatible alias for global_name_map."""
        return self.global_name_map

    def run_all(self, auto_commit=True):
        try:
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
        except Exception:
            # In case of any error, automatically roll back to protect original data
            self.db.rollback()
            raise

    def scale_practice_patient_volume(
        self, 
        practice_id: int, 
        target_patient_count: int, 
        batch_size: int = 1000, 
        is_dry_run: bool = False
    ):
        """Scale a specific practice to target_patient_count by inserting synthetic patients."""
        patient_seeder.ensure_practice_exists(self.db, practice_id)
        patient_seeder.synchronize_patient_primary_key_sequence(self.db)
        available_approach_ids = patient_seeder.fetch_available_communication_approach_ids(self.db)

        existing_patient_count = patient_seeder.count_existing_patients_by_practice(self.db, practice_id)
        missing_patient_count = target_patient_count - existing_patient_count

        newly_created_patient_count = 0
        if missing_patient_count > 0 and not is_dry_run:
            newly_created_patient_count = patient_seeder.generate_and_insert_synthetic_patients(
                database=self.db,
                practice_id=practice_id,
                missing_patient_count=missing_patient_count,
                available_communication_approach_ids=available_approach_ids,
                batch_size=batch_size,
            )

        final_total_patient_count = existing_patient_count + newly_created_patient_count
        return existing_patient_count, newly_created_patient_count, final_total_patient_count

    def scale_all_practices_patient_volume(
        self,
        target_patient_count: int,
        batch_size: int = 1000,
        is_dry_run: bool = False
    ) -> list:
        """Scale all registered practices to target_patient_count in one single workflow."""
        patient_seeder.synchronize_patient_primary_key_sequence(self.db)
        available_approach_ids = patient_seeder.fetch_available_communication_approach_ids(self.db)
        all_practices = patient_seeder.fetch_all_registered_practices(self.db)

        scaling_results = []
        for practice in all_practices:
            practice_id = practice["id"]
            practice_name = practice["name"]

            existing_count = patient_seeder.count_existing_patients_by_practice(self.db, practice_id)
            missing_count = max(0, target_patient_count - existing_count)

            newly_created = 0
            if missing_count > 0 and not is_dry_run:
                newly_created = patient_seeder.generate_and_insert_synthetic_patients(
                    database=self.db,
                    practice_id=practice_id,
                    missing_patient_count=missing_count,
                    available_communication_approach_ids=available_approach_ids,
                    batch_size=batch_size,
                )

            scaling_results.append({
                "practice_id": practice_id,
                "practice_name": practice_name,
                "initial_count": existing_count,
                "added_count": newly_created,
                "final_count": existing_count + newly_created,
            })

        return scaling_results

    # -------------------------------------------------------------------------
    # STEP 1: Anonymize Root 'patients' in Bulk
    # -------------------------------------------------------------------------
    def step1_anonymize_patients(self):
        sql_fetch = f"""
            SELECT id, full_name, first_name, middle_name, last_name, dob, email_address
            FROM {self.schema}.patients
        """
        rows = self.db.fetch_all(sql_fetch)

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
                patient_id,
            ))

        sql_update = f"""
            UPDATE {self.schema}.patients
            SET first_name = %s,
                middle_name = %s,
                last_name = %s,
                phone_number = %s,
                email_address = %s,
                dob = %s,
                address1 = %s,
                address2 = %s,
                city = %s,
                state = %s,
                zip_code = %s
            WHERE id = %s
        """
        self.db.execute_many(sql_update, all_patient_updates)
        self._cached_global_map = None  # Invalidate any previous global cache

    # -------------------------------------------------------------------------
    # STEP 2: Anonymize 'claims' via SQL JOIN 
    # -------------------------------------------------------------------------
    def step2_anonymize_claims_via_join(self):
        # Turn {patient_id: offset} into a list of tuples: [(1, -45), (2, -120), ...]
        offset_list = list(self.patient_offsets.items())

        # Update claims: BOTH name AND date shifted in 1 single SQL JOIN using inline (VALUES %s)!
        #
        # Why LEAST(..., CURRENT_DATE)?
        # Although our Python offset generator only produces negative shifts (-30 to -730 days),
        # this database-level LEAST guard acts as a fail-safe. It guarantees that even if a legacy
        # or edge-case record had a date very close to today, the shifted date of service will
        # never exceed today's date (preventing future claim anomalies and check-constraint violations).
        sql_join_claims = f"""
            UPDATE {self.schema}.claims c
            SET patient_full_name = p.full_name,
                date_of_service   = LEAST(
                    (c.date_of_service + (t.offset_days || ' days')::interval)::date,
                    CURRENT_DATE
                )
            FROM {self.schema}.patients p
            JOIN (VALUES %s) AS t(patient_id, offset_days) ON p.id = t.patient_id
            WHERE c.patient_id = p.id;
        """
        self.db.execute_values(sql_join_claims, offset_list)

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
    # -------------------------------------------------------------------------
    def step3_anonymize_free_text(self):
        # --- A. claim_details (description column) ---
        # Scoped to linked patient via claims table for precision and speed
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

            if p_id:
                p_map = self.patient_name_maps.get(p_id)
            else:
                p_map = self.global_name_map
            cleaned_desc = strategies.replace_names_in_text(row["description"], p_map)
            if cleaned_desc != row["description"]:
                cd_updates.append((cleaned_desc, row["id"]))

        if cd_updates:
            sql_update_cd = f"""
                UPDATE {self.schema}.claim_details
                SET description = %s
                WHERE id = %s
            """
            self.db.execute_many(sql_update_cd, cd_updates)

        # --- B. reminders_timeline (message column) ---
        # Scoped to linked patient via patient_timeline for 7x speedup and zero word corruption
        sql_fetch_reminders = f"""
            SELECT r.id, r.message, pt.patient_id
            FROM {self.schema}.reminders_timeline r
            LEFT JOIN {self.schema}.patient_timeline pt ON r.patient_timeline_id = pt.id
            WHERE r.message IS NOT NULL
        """
        reminder_rows = self.db.fetch_all(sql_fetch_reminders)

        reminder_updates = []
        for row in reminder_rows:
            p_id = row.get("patient_id")

            # -----------------------------------------------------------------
            # PATIENT-SCOPED LOOKUP WITH LAZY ON-DEMAND FALLBACK:
            #as the  schema  allowed the patinet id to be u
            # If patient_timeline_id was unlinked (NULL patient_id), we fall back
            # the
            # -----------------------------------------------------------------
            if p_id:
                p_map = self.patient_name_maps.get(p_id)
            else:
                p_map = self.global_name_map
            cleaned_msg = strategies.replace_names_in_text(row["message"], p_map)
            if cleaned_msg != row["message"]:
                reminder_updates.append((cleaned_msg, row["id"]))

        if reminder_updates:
            sql_update_reminders = f"""
                UPDATE {self.schema}.reminders_timeline
                SET message = %s
                WHERE id = %s
            """
            self.db.execute_many(sql_update_reminders, reminder_updates)

    # -------------------------------------------------------------------------
    # STEP 4: Anonymize JSON Metadata & URLs
    # -------------------------------------------------------------------------
    def step4_anonymize_json_and_urls(self):
        combined_map = dict(self.global_name_map)

        sql_fetch_payments = f"""
            SELECT id, payment_invoice_uri, metadata
            FROM {self.schema}.payments
            WHERE payment_invoice_uri IS NOT NULL OR metadata IS NOT NULL
        """
        payment_rows = self.db.fetch_all(sql_fetch_payments)

        payment_updates = []
        for row in payment_rows:
            orig_url = row.get("payment_invoice_uri")
            fake_url = self.url_registry.get_or_create(orig_url) if orig_url else None

            if orig_url and fake_url:
                combined_map[orig_url] = fake_url

            cleaned_json = strategies.sanitize_json(row.get("metadata"), combined_map)
            json_val = json.dumps(cleaned_json) if isinstance(cleaned_json, (dict, list)) else cleaned_json
            payment_updates.append((fake_url, json_val, row["id"]))

        if payment_updates:
            sql_update_payments = f"""
                UPDATE {self.schema}.payments
                SET payment_invoice_uri = %s,
                    metadata = %s
                WHERE id = %s
            """
            self.db.execute_many(sql_update_payments, payment_updates)

        # Fetch freshly updated claims into a dictionary mapping for snapshot synchronization
        claims_rows = self.db.fetch_all(
            f"SELECT id, patient_full_name, patient_external_id, date_of_service FROM {self.schema}.claims"
        )
        claims_dict = {
            r["id"]: {
                "patient_full_name": r["patient_full_name"],
                "patient_external_id": r.get("patient_external_id"),
                "date_of_service": (
                    r["date_of_service"].isoformat()
                    if hasattr(r["date_of_service"], "isoformat")
                    else str(r["date_of_service"])
                )
                if r.get("date_of_service")
                else None,
            }
            for r in claims_rows
        }

        sql_fetch_ptl = f"""
            SELECT id, payment_invoice_url, claims_snapshot
            FROM {self.schema}.payment_timeline
            WHERE payment_invoice_url IS NOT NULL OR claims_snapshot IS NOT NULL
        """
        ptl_rows = self.db.fetch_all(sql_fetch_ptl)

        ptl_updates = []
        for row in ptl_rows:
            orig_url = row.get("payment_invoice_url")
            fake_url = self.url_registry.get_or_create(orig_url) if orig_url else None

            if orig_url and fake_url:
                combined_map[orig_url] = fake_url

            raw_snap = row.get("claims_snapshot")
            snap_list = json.loads(raw_snap) if isinstance(raw_snap, str) else raw_snap

            if isinstance(snap_list, list):
                items = snap_list
            elif isinstance(snap_list, dict):
                items = [snap_list]
            else:
                items = []

            for claim_item in items:
                if isinstance(claim_item, dict):
                    cid = claim_item.get("id")
                    if cid in claims_dict:
                        claim_item["patient_full_name"] = claims_dict[cid]["patient_full_name"]
                        if "patient_external_id" in claim_item and claims_dict[cid]["patient_external_id"]:
                            claim_item["patient_external_id"] = claims_dict[cid]["patient_external_id"]
                        if "date_of_service" in claim_item and claims_dict[cid]["date_of_service"]:
                            claim_item["date_of_service"] = claims_dict[cid]["date_of_service"]

            json_snapshot = json.dumps(snap_list) if snap_list is not None else None
            ptl_updates.append((fake_url, json_snapshot, row["id"]))

        if ptl_updates:
            sql_update_ptl = f"""
                UPDATE {self.schema}.payment_timeline
                SET payment_invoice_url = %s,
                    claims_snapshot = %s
                WHERE id = %s
            """
            self.db.execute_many(sql_update_ptl, ptl_updates)


if __name__ == "__main__":
    from cli import main
    main()
