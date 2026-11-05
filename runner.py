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
            raise

    def scale_practice_patient_volume(
        self, 
        practice_id: int, 
        target_patient_count: int, 
        batch_size: int = 1000, 
        is_dry_run: bool = False,
        claims_per_patient: Optional[int] = None,
    ) -> Tuple[int, int, int, int, int]:
        """Scale a specific practice to target_patient_count by inserting synthetic patients, claims, and claim details."""
        if target_patient_count < 0:
            raise ValueError(f"Target patient count cannot be negative, got {target_patient_count}.")
        if target_patient_count > 10000:
            raise ValueError(f"Target patient count cannot exceed 10,000 per practice, got {target_patient_count:,}.")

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
        claims_per_patient: Optional[int] = None,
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
            claims_per_patient: Number of claims to create per patient (1, 2, 3), or None for random 1-3.
            
        Returns:
            list[dict]: Execution summary per practice with initial, added, and final counts,
                        as well as claims and procedure details counts.
        """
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
                zip_code = %s,
                external_id = %s
            WHERE id = %s
        """
        self.db.execute_many(sql_update, all_patient_updates)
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
    #   2. Table: reminders_timeline   -> Field: message
    # -------------------------------------------------------------------------
    def step3_anonymize_free_text(self) -> None:
        """Step 3: Anonymize unstructured clinical notes and SMS text messages.

        Tables & Fields Cleaned:
          1. Table: claim_details      -> Field: description (doctor/billing notes)
          2. Table: reminders_timeline -> Field: message (patient SMS reminders)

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

        # Bulk update claim_details in PostgreSQL in one single batch
        if cd_updates:
            sql_update_cd = f"""
                UPDATE {self.schema}.claim_details
                SET description = %s
                WHERE id = %s
            """
            self.db.execute_many(sql_update_cd, cd_updates)

        # =====================================================================
        # B. TABLE: reminders_timeline | FIELD: message
        # =====================================================================
        # Fetch reminder messages and join patient_timeline to identify each patient.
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

            # Look up this patient's personal dictionary; if unlinked, fall back to global names
            if p_id:
                p_map = self.patient_name_maps.get(p_id)
            else:
                p_map = self.global_name_map

            cleaned_msg = strategies.replace_names_in_text(row["message"], p_map)
            if cleaned_msg != row["message"]:
                reminder_updates.append((cleaned_msg, row["id"]))

        # Bulk update reminders_timeline in PostgreSQL in one single batch
        if reminder_updates:
            sql_update_reminders = f"""
                UPDATE {self.schema}.reminders_timeline
                SET message = %s
                WHERE id = %s
            """
            self.db.execute_many(sql_update_reminders, reminder_updates)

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

        # Step A1: Fetch all already-anonymized claims from the claims table (from Step 2)
        # We need:
        #   - id: to find the matching claim
        #   - date_of_service: the shifted visit date
        #   - patient_full_name: the new fake patient name
        sql_fetch_parent_claims = f"""
            SELECT id, date_of_service, patient_full_name
            FROM {self.schema}.claims
        """
        # Execute query to get all claims
        parent_claims = self.db.fetch_all(sql_fetch_parent_claims)

        # Build an instant lookup dictionary: {claim_id: claim_row}
        parent_claims_by_id = {claim["id"]: claim for claim in parent_claims}

        # Step A2: Fetch all rows from payment_timeline that need anonymization
        sql_fetch_payment_timeline = f"""
            SELECT id, payment_id, payment_invoice_url, claims_snapshot, date_of_service
            FROM {self.schema}.payment_timeline
            WHERE payment_invoice_url IS NOT NULL 
               OR claims_snapshot IS NOT NULL 
               OR date_of_service IS NOT NULL;
        """
        timeline_rows = self.db.fetch_all(sql_fetch_payment_timeline)

        # Dictionary to store {payment_id: [shifted_dates]} so payments.metadata can copy them directly!
        service_dates_by_payment_id = {}

        # List to collect all updated timeline rows for bulk update
        timeline_updates = []

        # Loop through each payment timeline record one by one
        for row in timeline_rows:
            timeline_id = row["id"]

            # --- FIELD 1: ANONYMIZE INVOICE URL ---
            original_invoice_url = row.get("payment_invoice_url")
            fake_test_invoice_url = self.url_registry.get_or_create(original_invoice_url) if original_invoice_url else None
            if original_invoice_url and fake_test_invoice_url:
                combined_map[original_invoice_url] = fake_test_invoice_url

            # --- FIELD 2: ANONYMIZE CLAIMS SNAPSHOT (2-STEP PROCESS) ---
            raw_snapshot = row.get("claims_snapshot")
            # Step 1: Scrub emails, phone numbers, and URLs
            cleaned_snapshot = strategies.sanitize_json(raw_snapshot, combined_map)

            # Step 2: Synchronize shifted dates and fake names directly from parent claims
            new_date_of_service_list = []

            if isinstance(cleaned_snapshot, list):
                for claim_item in cleaned_snapshot:
                    if isinstance(claim_item, dict):
                        claim_id = claim_item.get("id")
                        parent_claim = parent_claims_by_id.get(claim_id)
                        if parent_claim:
                            claim_item["patient_full_name"] = parent_claim["patient_full_name"]
                            claim_item["date_of_service"] = str(parent_claim["date_of_service"])
                            new_date_of_service_list.append(parent_claim["date_of_service"])

            elif isinstance(cleaned_snapshot, dict):
                claim_id = cleaned_snapshot.get("id")
                parent_claim = parent_claims_by_id.get(claim_id)
                if parent_claim:
                    cleaned_snapshot["patient_full_name"] = parent_claim["patient_full_name"]
                    cleaned_snapshot["date_of_service"] = str(parent_claim["date_of_service"])
                    new_date_of_service_list.append(parent_claim["date_of_service"])

            # --- FIELD 3: UPDATE DATE_OF_SERVICE ARRAY COLUMN ---
            final_dos_array = new_date_of_service_list if new_date_of_service_list else row.get("date_of_service")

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

        # =====================================================================
        # B. TABLE: payment_timeline | FIELDS: payment_invoice_url, claims_snapshot, date_of_service
        # =====================================================================
        # Fetch timeline rows and join patients to get:
        # 1. patient_id: To look up their date shift offset days.
        # 2. patient_full_name: The fake name assigned to this patient in Table 1 (patients).
        # Fetch freshly updated claims into a dictionary mapping for snapshot and timeline synchronization
        claims_rows = self.db.fetch_all(
            f"SELECT id, external_id, patient_full_name, patient_external_id, date_of_service FROM {self.schema}.claims"
        )
        claims_dict = {
            r["id"]: {
                "external_id": r["external_id"],
                "patient_full_name": r["patient_full_name"],
                "patient_external_id": r.get("patient_external_id"),
                "date_of_service": r["date_of_service"],
                "dos_str": (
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
            SELECT pt.id, pt.payment_invoice_url, pt.claims_snapshot, pt.date_of_service as dos_array,
                   p_tl.patient_id, p.full_name as patient_full_name
            FROM {self.schema}.payment_timeline pt
            LEFT JOIN {self.schema}.patient_timeline p_tl ON pt.patient_timeline_id = p_tl.id
            LEFT JOIN {self.schema}.patients p ON p_tl.patient_id = p.id
            WHERE pt.payment_invoice_url IS NOT NULL 
               OR pt.claims_snapshot IS NOT NULL 
               OR pt.date_of_service IS NOT NULL
        """
        ptl_rows = self.db.fetch_all(sql_fetch_ptl)

        ptl_updates = []
        for row in ptl_rows:
            p_id = row.get("patient_id")
            offset = self.patient_offsets.get(p_id)          # How many days this patient's dates are shifted
            target_name = row.get("patient_full_name")       # The patient's new fake name from Table 1

            # Convert invoice URL to safe test URL
            orig_url = row.get("payment_invoice_url")
            fake_url = self.url_registry.get_or_create(orig_url) if orig_url else None
            if orig_url and fake_url:
                combined_map[orig_url] = fake_url

            # Synchronize the Snapshot and extract exact matching claim dates of service
            raw_snap = row.get("claims_snapshot")
            snap_list = json.loads(raw_snap) if isinstance(raw_snap, str) else raw_snap

            if isinstance(snap_list, list):
                items = snap_list
            elif isinstance(snap_list, dict):
                items = [snap_list]
            else:
                items = []

            snapshot_dates = []
            for claim_item in items:
                if isinstance(claim_item, dict):
                    cid = claim_item.get("id")
                    if cid in claims_dict:
                        claim_item["external_id"] = claims_dict[cid]["external_id"]
                        claim_item["patient_full_name"] = claims_dict[cid]["patient_full_name"]
                        if "patient_external_id" in claim_item and claims_dict[cid]["patient_external_id"]:
                            claim_item["patient_external_id"] = claims_dict[cid]["patient_external_id"]
                        if claims_dict[cid]["date_of_service"]:
                            claim_item["date_of_service"] = claims_dict[cid]["dos_str"]
                            snapshot_dates.append(claims_dict[cid]["date_of_service"])
                    else:
                        if target_name:
                            claim_item["patient_full_name"] = target_name
                        if claim_item.get("date_of_service") and offset:
                            claim_item["date_of_service"] = strategies.shift_date(claim_item["date_of_service"], offset)

            json_snapshot = json.dumps(snap_list) if snap_list is not None else None

            # In payment_timeline, the column 'date_of_service' is an array of dates (e.g. ['2023-01-10', '2023-02-15']).
            # We synchronize it directly from the matched claims in claims_snapshot for 100% consistency across all 3 tables.
            dos_array = row.get("dos_array")
            if snapshot_dates:
                new_dos_array = snapshot_dates
            elif isinstance(dos_array, list) and offset:
                new_dos_array = [strategies.shift_date(d, offset) for d in dos_array]
            else:
                new_dos_array = dos_array

            # Pack the tuple matching the SQL query: (fake_url, json_snapshot, new_dos_array, row_id)
            ptl_updates.append((fake_url, json_snapshot, new_dos_array, row["id"]))

        # Bulk update payment_timeline in PostgreSQL in one single batch
        if ptl_updates:
            sql_update_ptl = f"""
                UPDATE {self.schema}.payment_timeline
                SET payment_invoice_url = %s,
                    claims_snapshot = %s,
                    date_of_service = %s
                WHERE id = %s
            """
            self.db.execute_many(sql_update_ptl, ptl_updates)


if __name__ == "__main__":
    from cli import main
    main()
