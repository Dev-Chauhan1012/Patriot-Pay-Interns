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

import ctypes
from ctypes import wintypes
import json
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")
from time import perf_counter
from typing import Any
from db import Database
import strategies
from strategies import UrlRegistry


def get_os_peak_memory_mb() -> float | None:
    """Return total OS process working set RAM in MB (Windows Task Manager metric)."""
    try:
        if sys.platform == "win32":
            class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
                _fields_ = [
                    ("cb", wintypes.DWORD),
                    ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]

            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            psapi = ctypes.WinDLL("psapi", use_last_error=True)
            psapi.GetProcessMemoryInfo.argtypes = [
                wintypes.HANDLE,
                ctypes.POINTER(PROCESS_MEMORY_COUNTERS),
                wintypes.DWORD,
            ]
            psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
            handle = kernel32.GetCurrentProcess()

            counters = PROCESS_MEMORY_COUNTERS()
            counters.cb = ctypes.sizeof(counters)
            if psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
                return counters.PeakWorkingSetSize / (1024 * 1024)
        else:
            import resource
            peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            return (peak * 1024) / (1024 * 1024) if sys.platform != "darwin" else peak / (1024 * 1024)
    except Exception:
        pass
    return None


class AnonymizerRunner:
    """Coordinates and executes the entire anonymization workflow."""

    def __init__(self, db: Database | None = None) -> None:
        self.db: Database = db or Database()
        self.schema: str = self.db.schema
        self.name_map: dict[str, str] = {}
        self.patient_name_maps: dict[int, dict[str, str]] = {}
        self.patient_offsets: dict[int, int] = {}
        self.url_registry: UrlRegistry = UrlRegistry()

    def run_all(self) -> None:
    #    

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
            self.db.commit()
            # self.db.rollback()  # Uncomment this to benchmark without saving changes
            
        except Exception:
            # In case of any error, automatically roll back to protect original data
            self.db.rollback()
            raise

    # -------------------------------------------------------------------------
    # STEP 1: Anonymize Root 'patients' in Bulk

    
    # -------------------------------------------------------------------------
    def step1_anonymize_patients(self) -> None:
        print("\n[Step 1/4] Anonymizing root table: 'patients' in bulk...")

        sql_fetch = f"""
            SELECT id, full_name, first_name, middle_name, last_name, dob, email_address
            FROM {self.schema}.patients
        """
        rows: list[dict[str, Any]] = self.db.fetch_all(sql_fetch)
        print(f"  Found {len(rows)} patients to anonymize.")

        all_patient_updates: list[tuple[Any, ...]] = []

        for row in rows:
            patient_id: int = row["id"]
            orig_full: str | None = row.get("full_name")
            orig_first: str | None = row.get("first_name")
            orig_last: str | None = row.get("last_name")
            orig_email: str | None = row.get("email_address")

            fake_first: str = strategies.generate_different_value("fake_first_name", orig_first)
            fake_middle: str = strategies.generate_fake_value("fake_first_name")
            fake_last: str = strategies.generate_different_value("fake_last_name", orig_last)
            fake_full: str = f"{fake_first} {fake_last}"
            fake_email: str = strategies.generate_fake_value("fake_email")

            offset: int = strategies.stable_date_offset(patient_id)
            shifted_dob = strategies.shift_date(row.get("dob"), offset)
            self.patient_offsets[patient_id] = offset

            p_map: dict[str, str] = {}
            if orig_full:
                self.name_map[orig_full] = fake_full
                p_map[orig_full] = fake_full
            if orig_first:
                self.name_map[orig_first] = fake_first
                p_map[orig_first] = fake_first
            if orig_last:
                self.name_map[orig_last] = fake_last
                p_map[orig_last] = fake_last
            if orig_email:
                self.name_map[orig_email] = fake_email
                p_map[orig_email] = fake_email
            self.patient_name_maps[patient_id] = p_map

            all_patient_updates.append((
                fake_first,
                fake_middle,
                fake_last,
                strategies.generate_fake_value("fake_phone"),
                fake_email,
                shifted_dob,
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
                city = %s,
                state = %s,
                zip_code = %s
            WHERE id = %s
        """
        self.db.execute_many(sql_update, all_patient_updates)
        print(f"  ✓ Updated all 9 direct fields for {len(rows)} patients (full_name auto-generated).")
        print(f"  ✓ Stored {len(self.name_map)} name mappings in memory.")
 
    # -------------------------------------------------------------------------
    # STEP 2: Anonymize 'claims' via SQL JOIN 
    # -------------------------------------------------------------------------
    def step2_anonymize_claims_via_join(self) -> None:
        print("\n[Step 2/4] Anonymizing 'claims' via set-based SQL JOIN...")

        # 1. Create a temporary table to hold patient date offsets
        self.db.execute("""
            CREATE TEMP TABLE temp_offsets (
                patient_id INT PRIMARY KEY,
                offset_days INT
            ) ON COMMIT DROP;
        """) 

        # Turn {patient_id: offset} into a list of tuples: [(1, 45), (2, -120), ...]
        offset_list = list(self.patient_offsets.items())

        # Load the offsets into the temporary table
        self.db.execute_many(
            "INSERT INTO temp_offsets (patient_id, offset_days) VALUES (%s, %s);",
            offset_list
        )

        # 2. Update claims: BOTH name AND date shifted in 1 single SQL JOIN!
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
            JOIN temp_offsets t ON p.id = t.patient_id
            WHERE c.patient_id = p.id;
        """
        self.db.execute(sql_join_claims)
        print("  ✓ Updated claims (names and shifted visit dates) via set-based SQL JOIN.")

        # 3. Update Doctor/Provider names (distinct bulk update)
        sql_distinct_providers = f"""
            SELECT DISTINCT provider_name
            FROM {self.schema}.claims
            WHERE provider_name IS NOT NULL
        """
        providers: list[dict[str, Any]] = self.db.fetch_all(sql_distinct_providers)

        provider_updates: list[tuple[Any, ...]] = []
        for p_row in providers:
            orig_provider: str = p_row["provider_name"]
            fake_provider: str = strategies.generate_fake_value("fake_provider_name")
            provider_updates.append((fake_provider, orig_provider))

        if provider_updates:
            sql_provider_update = f"""
                UPDATE {self.schema}.claims
                SET provider_name = %s
                WHERE provider_name = %s
            """
            self.db.execute_many(sql_provider_update, provider_updates)
            print(f"  ✓ Updated {len(providers)} distinct provider names in bulk.")

    # -------------------------------------------------------------------------
    # STEP 3: Anonymize Free-Text Tables (claim_details, reminders_timeline)
    # -------------------------------------------------------------------------
    def step3_anonymize_free_text(self) -> None:
        print("\n[Step 3/4] Anonymizing free-text message tables...")

        # --- A. claim_details (description column) ---
        # Scoped to linked patient via claims table for precision and speed
        sql_fetch_cd = f"""
            SELECT cd.id, cd.description, c.patient_id
            FROM {self.schema}.claim_details cd
            LEFT JOIN {self.schema}.claims c ON cd.claim_id = c.id
            WHERE cd.description IS NOT NULL
        """
        cd_rows: list[dict[str, Any]] = self.db.fetch_all(sql_fetch_cd)
        print(f"  Checking {len(cd_rows)} rows in 'claim_details'...")

        cd_updates: list[tuple[Any, ...]] = []
        for row in cd_rows:
            p_id = row.get("patient_id")
            p_map = self.patient_name_maps.get(p_id) if p_id else self.name_map
            cleaned_desc = strategies.replace_names_in_text(row["description"], p_map or self.name_map)
            if cleaned_desc != row["description"]:
                cd_updates.append((cleaned_desc, row["id"]))

        if cd_updates:
            sql_update_cd = f"""
                UPDATE {self.schema}.claim_details
                SET description = %s
                WHERE id = %s
            """
            self.db.execute_many(sql_update_cd, cd_updates)
            print(f"  ✓ Updated {len(cd_updates)} descriptions in 'claim_details' in 1 bulk query.")
        else:
            print("  ✓ No patient names found in 'claim_details' descriptions.")

        # --- B. reminders_timeline (message column) ---
        # Scoped to linked patient via patient_timeline for 7x speedup and zero word corruption
        sql_fetch_reminders = f"""
            SELECT r.id, r.message, pt.patient_id
            FROM {self.schema}.reminders_timeline r
            LEFT JOIN {self.schema}.patient_timeline pt ON r.patient_timeline_id = pt.id
            WHERE r.message IS NOT NULL
        """
        reminder_rows: list[dict[str, Any]] = self.db.fetch_all(sql_fetch_reminders)
        print(f"  Checking {len(reminder_rows)} rows in 'reminders_timeline'...")

        reminder_updates: list[tuple[Any, ...]] = []
        for row in reminder_rows:
            p_id = row.get("patient_id")
            p_map = self.patient_name_maps.get(p_id) if p_id else self.name_map
            cleaned_msg = strategies.replace_names_in_text(row["message"], p_map or self.name_map)
            if cleaned_msg != row["message"]:
                reminder_updates.append((cleaned_msg, row["id"]))

        if reminder_updates:
            sql_update_reminders = f"""
                UPDATE {self.schema}.reminders_timeline
                SET message = %s
                WHERE id = %s
            """
            self.db.execute_many(sql_update_reminders, reminder_updates)
            print(f"  ✓ Updated {len(reminder_updates)} messages in 'reminders_timeline' in 1 bulk query.")
        else:
            print("  ✓ No patient names found in 'reminders_timeline' messages.")

  
    def step4_anonymize_json_and_urls(self) -> None:
        print("\n[Step 4/4] Anonymizing JSON metadata and invoice URLs...")

        combined_map: dict[str, str] = dict(self.name_map)

       
        sql_fetch_payments = f"""
            SELECT id, payment_invoice_uri, metadata
            FROM {self.schema}.payments
            WHERE payment_invoice_uri IS NOT NULL OR metadata IS NOT NULL
        """
        payment_rows = self.db.fetch_all(sql_fetch_payments)
        print(f"  Processing {len(payment_rows)} rows in 'payments'...")

        payment_updates: list[tuple[Any, ...]] = []
        for row in payment_rows:
            orig_url: str | None = row.get("payment_invoice_uri")
            fake_url: str | None = self.url_registry.get_or_create(orig_url) if orig_url else None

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
            print(f"  ✓ Updated {len(payment_updates)} rows in 'payments' in 1 bulk query.")

      
        sql_fetch_ptl = f"""
            SELECT id, payment_invoice_url, claims_snapshot
            FROM {self.schema}.payment_timeline
            WHERE payment_invoice_url IS NOT NULL OR claims_snapshot IS NOT NULL
        """
        ptl_rows = self.db.fetch_all(sql_fetch_ptl)
        print(f"  Processing {len(ptl_rows)} rows in 'payment_timeline'...")

        ptl_updates: list[tuple[Any, ...]] = []
        for row in ptl_rows:
            orig_url = row.get("payment_invoice_url")
            fake_url = self.url_registry.get_or_create(orig_url) if orig_url else None

            if orig_url and fake_url:
                combined_map[orig_url] = fake_url

            cleaned_snapshot = strategies.sanitize_json(row.get("claims_snapshot"), combined_map)
            json_snapshot = json.dumps(cleaned_snapshot) if isinstance(cleaned_snapshot, (dict, list)) else cleaned_snapshot
            ptl_updates.append((fake_url, json_snapshot, row["id"]))

        if ptl_updates:
            sql_update_ptl = f"""
                UPDATE {self.schema}.payment_timeline
                SET payment_invoice_url = %s,
                    claims_snapshot = %s
                WHERE id = %s
            """
            self.db.execute_many(sql_update_ptl, ptl_updates)
            print(f"  ✓ Updated {len(ptl_updates)} rows in 'payment_timeline' in 1 bulk query.")


if __name__ == "__main__":
    total_start: float = perf_counter()

    runner = AnonymizerRunner()
    main_start: float = perf_counter()
    try:
        runner.run_all()
    finally:
        main_duration: float = perf_counter() - main_start
        runner.db.close()

    total_duration: float = perf_counter() - total_start
    os_ram_mb: float | None = get_os_peak_memory_mb()

   
    print(f" Main Script Time : {main_duration:.2f} seconds")
    print(f" Total Script Time: {total_duration:.2f} seconds")
    if os_ram_mb is not None:
        print(f"🧠 Memory Usage     : {os_ram_mb:.2f} MB")
    print("==================================================")
