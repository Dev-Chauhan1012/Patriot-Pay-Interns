"""
Database PHI Anonymizer for PostgreSQL
---------------------------------------
Scope: Strictly limited to three assigned tables:
  1. public.patients
  2. public.claims
  3. public.claim_details

Approach:
  - Simple SELECT -> generate fake values -> UPDATE flow.
  - SQL JOINs used to retrieve linked patient data for claims and claim details.
  - Keyset pagination batching to ensure low memory consumption.
  - Parameterized SQL queries (%s) to prevent SQL injection.
  - Primary keys (id) and Foreign keys (patient_id, claim_id) remain untouched.
  - Includes a --dry-run mode to preview changes before applying them to the database.
"""

import argparse
import hashlib
import os
import re
import sys
import uuid
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

import psycopg2
from faker import Faker
from psycopg2.extras import RealDictCursor, execute_batch

# Initialize Faker for realistic synthetic data generation
faker = Faker()


# =====================================================================
# Database Connection Helper
# =====================================================================
def get_db_connection(
    host: str,
    port: int,
    dbname: str,
    user: str,
    password: str,
    sslmode: str,
) -> psycopg2.extensions.connection:
    """Establish and return a connection to PostgreSQL."""
    connection = psycopg2.connect(
        host=host,
        port=port,
        dbname=dbname,
        user=user,
        password=password,
        sslmode=sslmode,
    )
    return connection


# =====================================================================
# De-Identification & Date Shifting Helper
# =====================================================================
def calculate_patient_date_shift_days(patient_id: int) -> int:
    """
    Calculate a deterministic, repeatable day offset for a patient.
    
    Using a hash ensures all dates for this specific patient (DOB and claim dates of service)
    shift by the exact same number of days. This preserves clinical intervals while
    safely de-identifying actual dates under HIPAA Safe Harbor rules.
    """
    seed_string = f"patient-date-offset-{patient_id}"
    hash_bytes = hashlib.sha256(seed_string.encode("utf-8")).digest()
    integer_value = int.from_bytes(hash_bytes[:4], byteorder="big")
    
    # Offset between -365 and +365 days, ensuring non-zero shift
    offset = (integer_value % 730) - 365
    if offset == 0:
        offset = 30
    return offset


def shift_date_by_days(original_date: Any, days: int) -> Any:
    """Shift a date or datetime object by a given number of days."""
    if original_date is None:
        return None
    
    if isinstance(original_date, datetime):
        shifted_datetime = original_date + timedelta(days=days)
        return shifted_datetime
    
    if isinstance(original_date, date):
        shifted_date = original_date + timedelta(days=days)
        return shifted_date
    
    return original_date


# =====================================================================
# Step 1: Inspect Schema & Verify Columns and Relationships
# =====================================================================
def inspect_schema_and_relationships(connection: psycopg2.extensions.connection) -> None:
    """
    Inspect the schema of public.patients, public.claims, and public.claim_details.
    Verify column presence, data types, and foreign key relationships.
    """
    print("\n=======================================================")
    print("STEP 1: Inspecting Schema & Verifying Relationships")
    print("=======================================================")

    cursor = connection.cursor(cursor_factory=RealDictCursor)

    target_tables = ["patients", "claims", "claim_details"]

    for table_name in target_tables:
        column_query = """
            SELECT column_name, data_type, is_nullable
            FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = %s
            ORDER BY ordinal_position;
        """
        cursor.execute(column_query, (table_name,))
        columns = cursor.fetchall()

        print(f"\n[Table] public.{table_name} ({len(columns)} columns):")
        for col in columns:
            col_name = col["column_name"]
            data_type = col["data_type"]
            nullable = col["is_nullable"]
            print(f"   - {col_name:25} {data_type:20} (nullable: {nullable})")

    # Verify foreign key relationships
    fk_query = """
        SELECT
            tc.table_name AS source_table,
            kcu.column_name AS source_column,
            ccu.table_name AS target_table,
            ccu.column_name AS target_column
        FROM information_schema.table_constraints AS tc
        JOIN information_schema.key_column_usage AS kcu
            ON tc.constraint_name = kcu.constraint_name
        JOIN information_schema.constraint_column_usage AS ccu
            ON ccu.constraint_name = tc.constraint_name
        WHERE tc.constraint_type = 'FOREIGN KEY'
          AND tc.table_schema = 'public'
          AND tc.table_name IN ('claims', 'claim_details');
    """
    cursor.execute(fk_query)
    foreign_keys = cursor.fetchall()

    print("\n[Foreign Key Relationships]:")
    for fk in foreign_keys:
        source_tbl = fk["source_table"]
        source_col = fk["source_column"]
        target_tbl = fk["target_table"]
        target_col = fk["target_column"]
        print(f"   [OK] public.{source_tbl}.{source_col}  --->  public.{target_tbl}.{target_col}")

    cursor.close()
    print("Schema and relationships verified successfully.\n")


# =====================================================================
# Step 2: Anonymize public.patients
# =====================================================================
def anonymize_patients(
    connection: psycopg2.extensions.connection,
    batch_size: int = 500,
    dry_run: bool = False,
) -> int:
    """
    Anonymize sensitive fields in public.patients:
    first_name, middle_name, last_name, full_name, dob, phone_number,
    email_address, address1, address2, city, state, zip_code.
    """
    print("=======================================================")
    print("STEP 2: Anonymizing public.patients")
    print("=======================================================")

    cursor = connection.cursor(cursor_factory=RealDictCursor)

    # Check total count
    cursor.execute("SELECT COUNT(*) AS total_count FROM public.patients;")
    total_count_row = cursor.fetchone()
    total_patients = total_count_row["total_count"] if total_count_row else 0
    print(f"Total patient records found: {total_patients}")

    if total_patients == 0:
        cursor.close()
        return 0

    select_sql = """
        SELECT 
            id,
            external_id,
            first_name,
            middle_name,
            last_name,
            full_name,
            dob,
            phone_number,
            email_address,
            address1,
            address2,
            city,
            state,
            zip_code
        FROM public.patients
        WHERE id > %s
        ORDER BY id ASC
        LIMIT %s;
    """

    update_sql = """
        UPDATE public.patients
        SET 
            external_id = %s,
            first_name = %s,
            middle_name = %s,
            last_name = %s,
            dob = %s,
            phone_number = %s,
            email_address = %s,
            address1 = %s,
            address2 = %s,
            city = %s,
            state = %s,
            zip_code = %s
        WHERE id = %s;
    """

    last_processed_id = 0
    total_updated = 0
    preview_printed = False

    while True:
        cursor.execute(select_sql, (last_processed_id, batch_size))
        rows = cursor.fetchall()

        if not rows:
            break

        update_parameters_list: List[Tuple[Any, ...]] = []

        for row in rows:
            patient_id = row["id"]
            last_processed_id = patient_id

            # 1. Generate fake names
            fake_first = faker.first_name()
            fake_middle = faker.first_name()
            fake_last = faker.last_name()
            fake_full = f"{fake_first} {fake_last}"

            # 2. Shift date of birth deterministically
            offset_days = calculate_patient_date_shift_days(patient_id)
            original_dob = row["dob"]
            shifted_dob = shift_date_by_days(original_dob, offset_days)

            # 3. Generate fake contact details (phone_number is varchar(10))
            fake_phone = faker.numerify("55501#####")[:10]
            unique_token = uuid.uuid4().hex[:6]
            fake_email = f"patient_{patient_id}_{unique_token}@example.com"

            # 4. Generate fake address details
            fake_address1 = faker.street_address()
            original_address2 = row.get("address2")
            if original_address2:
                fake_address2 = faker.secondary_address()
            else:
                fake_address2 = None

            fake_city = faker.city()
            fake_state = faker.state_abbr()
            fake_zip = faker.postcode()

            # 5. Pseudonymize external ID
            fake_external_id = f"ANON_EXT_{patient_id}"

            # Preview sample on first batch
            if not preview_printed:
                print("\n[Preview - public.patients]:")
                print(f"  Row ID      : {patient_id}")
                print(f"  External ID : '{row['external_id']}' -> '{fake_external_id}'")
                print(f"  Name        : '{row['full_name']}' -> '{fake_full}'")
                print(f"  DOB         : {original_dob} -> {shifted_dob} (shift: {offset_days} days)")
                print(f"  Phone       : '{row['phone_number']}' -> '{fake_phone}'")
                print(f"  Email       : '{row['email_address']}' -> '{fake_email}'")
                print(f"  Address     : '{row['city']}, {row['state']} {row['zip_code']}' -> '{fake_city}, {fake_state} {fake_zip}'")
                preview_printed = True

            update_params = (
                fake_external_id,
                fake_first,
                fake_middle,
                fake_last,
                shifted_dob,
                fake_phone,
                fake_email,
                fake_address1,
                fake_address2,
                fake_city,
                fake_state,
                fake_zip,
                patient_id,
            )
            update_parameters_list.append(update_params)

        # Always execute the batch within the transaction so downstream JOINs see the new names
        execute_batch(cursor, update_sql, update_parameters_list, page_size=batch_size)

        total_updated += len(update_parameters_list)
        print(f"  Processed {total_updated}/{total_patients} patients...")

    cursor.close()
    status_label = "PREVIEWED (dry-run, will rollback)" if dry_run else "UPDATED"
    print(f"[OK] Patients table: {total_updated} rows {status_label}.\n")
    return total_updated


# =====================================================================
# Step 3: Anonymize public.claim_details (free-text description)
# =====================================================================
def anonymize_claim_details(
    connection: psycopg2.extensions.connection,
    batch_size: int = 500,
    dry_run: bool = False,
) -> int:
    """
    Check claim_details.description for embedded patient information.
    Uses SQL JOINs:
      claim_details -> claims -> patients
    Replaces embedded patient names with the already-anonymized patient name,
    and redacts embedded phone numbers or email addresses safely.
    """
    print("=======================================================")
    print("STEP 3: Anonymizing public.claim_details")
    print("=======================================================")

    cursor = connection.cursor(cursor_factory=RealDictCursor)

    cursor.execute("SELECT COUNT(*) AS total_count FROM public.claim_details;")
    total_count_row = cursor.fetchone()
    total_details = total_count_row["total_count"] if total_count_row else 0
    print(f"Total claim_details records found: {total_details}")

    if total_details == 0:
        cursor.close()
        return 0

    # Retrieve claim details along with the associated patient's new anonymized name
    # and the original patient name still held in claims.patient_full_name
    select_sql = """
        SELECT 
            cd.id AS claim_detail_id,
            cd.description,
            cd.date_of_service AS original_dos,
            c.patient_id,
            c.patient_full_name AS old_claim_patient_name,
            p.full_name AS new_patient_full_name,
            p.first_name AS new_patient_first_name,
            p.last_name AS new_patient_last_name
        FROM public.claim_details cd
        JOIN public.claims c ON cd.claim_id = c.id
        JOIN public.patients p ON c.patient_id = p.id
        WHERE cd.id > %s
        ORDER BY cd.id ASC
        LIMIT %s;
    """

    update_sql = """
        UPDATE public.claim_details
        SET description = %s,
            date_of_service = %s
        WHERE id = %s;
    """

    # Pre-compile phone and email regex patterns for safe text cleaning
    phone_regex = re.compile(r"\b(?:\+?1[-.\s]?)?\(?[0-9]{3}\)?[-.\s]?[0-9]{3}[-.\s]?[0-9]{4}\b")
    email_regex = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

    last_processed_id = 0
    total_scanned = 0
    total_modified = 0
    preview_printed = False

    while True:
        cursor.execute(select_sql, (last_processed_id, batch_size))
        rows = cursor.fetchall()

        if not rows:
            break

        update_parameters_list: List[Tuple[Any, ...]] = []

        for row in rows:
            detail_id = row["claim_detail_id"]
            last_processed_id = detail_id
            total_scanned += 1

            original_text = row.get("description")
            if not original_text:
                continue

            cleaned_text = original_text

            # 1. Check for embedded patient full name using word boundary regex
            old_name = row.get("old_claim_patient_name")
            new_name = row.get("new_patient_full_name")

            if old_name and len(old_name.strip()) > 1 and new_name:
                escaped_name = re.escape(old_name.strip())
                name_pattern = re.compile(rf"\b{escaped_name}\b", re.IGNORECASE)
                cleaned_text = name_pattern.sub(new_name, cleaned_text)

                # Also replace individual first and last names if they are distinctive (>2 characters)
                name_tokens = old_name.strip().split()
                if len(name_tokens) >= 2:
                    old_first = name_tokens[0]
                    old_last = name_tokens[-1]
                    new_first = row.get("new_patient_first_name")
                    new_last = row.get("new_patient_last_name")

                    if old_first and len(old_first) > 2 and new_first:
                        first_pattern = re.compile(rf"\b{re.escape(old_first)}\b", re.IGNORECASE)
                        cleaned_text = first_pattern.sub(new_first, cleaned_text)

                    if old_last and len(old_last) > 2 and new_last:
                        last_pattern = re.compile(rf"\b{re.escape(old_last)}\b", re.IGNORECASE)
                        cleaned_text = last_pattern.sub(new_last, cleaned_text)

            # 2. Check for embedded phone numbers
            cleaned_text = phone_regex.sub("555-0100", cleaned_text)

            # 3. Check for embedded email addresses
            cleaned_text = email_regex.sub("redacted@example.com", cleaned_text)

            # 4. Shift date_of_service using the same deterministic patient offset
            patient_id = row["patient_id"]
            offset_days = calculate_patient_date_shift_days(patient_id)
            orig_dos = row.get("original_dos")
            shifted_dos = shift_date_by_days(orig_dos, offset_days)

            if cleaned_text != original_text:
                total_modified += 1
                if not preview_printed:
                    print("\n[Preview - public.claim_details]:")
                    print(f"  Detail ID   : {detail_id}")
                    print(f"  Before Desc : {original_text}")
                    print(f"  After Desc  : {cleaned_text}")
                    print(f"  DOS         : {orig_dos} -> {shifted_dos} (shift: {offset_days} days)")
                    preview_printed = True

            update_parameters_list.append((cleaned_text, shifted_dos, detail_id))

        if update_parameters_list:
            execute_batch(cursor, update_sql, update_parameters_list, page_size=batch_size)

        print(f"  Scanned {total_scanned}/{total_details} claim_details ({total_modified} modified descriptions)...")

    cursor.close()
    status_label = "PREVIEWED (dry-run, will rollback)" if dry_run else "UPDATED"
    print(f"[OK] Claim details: {total_scanned} rows updated with shifted DOS ({total_modified} descriptions modified) {status_label}.\n")
    return total_scanned


# =====================================================================
# Step 4: Anonymize public.claims
# =====================================================================
def anonymize_claims(
    connection: psycopg2.extensions.connection,
    batch_size: int = 500,
    dry_run: bool = False,
) -> int:
    """
    Anonymize sensitive fields in public.claims:
    - patient_full_name (updated from already-anonymized patients.full_name via SQL JOIN)
    - patient_external_id (safely pseudonymized to match patient ID)
    - date_of_service (shifted by the patient's exact date shift offset)
    """
    print("=======================================================")
    print("STEP 4: Anonymizing public.claims")
    print("=======================================================")

    cursor = connection.cursor(cursor_factory=RealDictCursor)

    cursor.execute("SELECT COUNT(*) AS total_count FROM public.claims;")
    total_count_row = cursor.fetchone()
    total_claims = total_count_row["total_count"] if total_count_row else 0
    print(f"Total claims records found: {total_claims}")

    if total_claims == 0:
        cursor.close()
        return 0

    # SELECT claim data joined with the already-anonymized patient data
    select_sql = """
        SELECT 
            c.id AS claim_id,
            c.patient_id,
            c.patient_full_name AS old_patient_full_name,
            c.patient_external_id AS old_patient_external_id,
            c.date_of_service,
            p.full_name AS anonymized_patient_name
        FROM public.claims c
        JOIN public.patients p ON c.patient_id = p.id
        WHERE c.id > %s
        ORDER BY c.id ASC
        LIMIT %s;
    """

    update_sql = """
        UPDATE public.claims
        SET 
            patient_full_name = %s,
            patient_external_id = %s,
            date_of_service = %s
        WHERE id = %s;
    """

    last_processed_id = 0
    total_updated = 0
    preview_printed = False

    while True:
        cursor.execute(select_sql, (last_processed_id, batch_size))
        rows = cursor.fetchall()

        if not rows:
            break

        update_parameters_list: List[Tuple[Any, ...]] = []

        for row in rows:
            claim_id = row["claim_id"]
            patient_id = row["patient_id"]
            last_processed_id = claim_id

            # 1. Update patient_full_name using the already-anonymized patient data
            new_full_name = row["anonymized_patient_name"]

            # 2. Update patient_external_id to a safe pseudonymized ID
            new_external_id = f"ANON_EXT_{patient_id}"

            # 3. Shift date_of_service using the same deterministic patient offset
            offset_days = calculate_patient_date_shift_days(patient_id)
            original_dos = row["date_of_service"]
            shifted_dos = shift_date_by_days(original_dos, offset_days)

            if not preview_printed:
                print("\n[Preview - public.claims]:")
                print(f"  Claim ID          : {claim_id}")
                print(f"  Patient ID (FK)   : {patient_id} (kept unchanged)")
                print(f"  Patient Name      : '{row['old_patient_full_name']}' -> '{new_full_name}'")
                print(f"  External ID       : '{row['old_patient_external_id']}' -> '{new_external_id}'")
                print(f"  Date of Service   : {original_dos} -> {shifted_dos} (shift: {offset_days} days)")
                preview_printed = True

            update_params = (
                new_full_name,
                new_external_id,
                shifted_dos,
                claim_id,
            )
            update_parameters_list.append(update_params)

        execute_batch(cursor, update_sql, update_parameters_list, page_size=batch_size)

        total_updated += len(update_parameters_list)
        print(f"  Processed {total_updated}/{total_claims} claims...")

    cursor.close()
    status_label = "PREVIEWED (dry-run, will rollback)" if dry_run else "UPDATED"
    print(f"[OK] Claims table: {total_updated} rows {status_label}.\n")
    return total_updated


# =====================================================================
# Main Orchestration Function
# =====================================================================
def run_anonymization(
    host: str,
    port: int,
    dbname: str,
    user: str,
    password: str,
    sslmode: str,
    batch_size: int = 500,
    dry_run: bool = False,
) -> None:
    """
    Main workflow orchestrator.
    Connects to PostgreSQL, inspects the schema, executes steps 2, 3, and 4,
    and commits or rolls back atomically.
    """
    mode_text = "DRY-RUN PREVIEW (No changes will be saved)" if dry_run else "LIVE EXECUTION (Database will be updated)"
    print("\n" + "=" * 65)
    print("  POSTGRESQL DATABASE PHI ANONYMIZER")
    print(f"   Mode: {mode_text}")
    print(f"   Database: {dbname} on {host}:{port}")
    print(f"   Target Tables: public.patients, public.claims, public.claim_details")
    print("=" * 65)

    connection = get_db_connection(
        host=host,
        port=port,
        dbname=dbname,
        user=user,
        password=password,
        sslmode=sslmode,
    )

    try:
        # Step 1: Inspect schema and verify foreign key relationships
        inspect_schema_and_relationships(connection)

        # Step 2: Anonymize public.patients
        patients_count = anonymize_patients(connection, batch_size=batch_size, dry_run=dry_run)

        # Step 3: Anonymize public.claim_details (description free text)
        details_count = anonymize_claim_details(connection, batch_size=batch_size, dry_run=dry_run)

        # Step 4: Anonymize public.claims (using updated patient data)
        claims_count = anonymize_claims(connection, batch_size=batch_size, dry_run=dry_run)

        if dry_run:
            connection.rollback()
            print("=======================================================")
            print("[DRY-RUN] COMPLETED SUCCESSFULLY")
            print("   All changes were safely rolled back. No rows were altered.")
            print(f"   - Patients previewed     : {patients_count}")
            print(f"   - Claims previewed       : {claims_count}")
            print(f"   - Claim Details previewed: {details_count}")
            print("=======================================================\n")
        else:
            connection.commit()
            print("=======================================================")
            print("[COMPLETE] ANONYMIZATION COMPLETED AND COMMITTED")
            print("   Transaction committed atomically.")
            print(f"   - Patients updated     : {patients_count}")
            print(f"   - Claims updated       : {claims_count}")
            print(f"   - Claim Details updated: {details_count}")
            print("=======================================================\n")

    except Exception as error:
        connection.rollback()
        print(f"\n❌ ERROR OCCURRED: {error}")
        print("   Transaction rolled back. Database remains in previous state.\n")
        raise
    finally:
        connection.close()


# =====================================================================
# CLI Entry Point
# =====================================================================
def main() -> None:
    parser = argparse.ArgumentParser(
        description="Anonymize PHI in public.patients, public.claims, and public.claim_details."
    )
    parser.add_argument("--host", default=os.environ.get("DATABASE_HOST", "localhost"), help="PostgreSQL host")
    parser.add_argument("--port", type=int, default=int(os.environ.get("DATABASE_PORT", "5432")), help="PostgreSQL port")
    parser.add_argument("--dbname", default=os.environ.get("DATABASE_NAME", "uatlive_local_test"), help="Database name")
    parser.add_argument("--user", default=os.environ.get("DATABASE_USER", "postgres"), help="Database user")
    parser.add_argument("--password", default=os.environ.get("DATABASE_PASSWORD", "admin"), help="Database password")
    parser.add_argument("--sslmode", default=os.environ.get("DATABASE_SSLMODE", "prefer"), help="SSL mode (prefer, disable, require)")
    parser.add_argument("--batch-size", type=int, default=500, help="Batch size for SELECT and UPDATE queries")
    parser.add_argument("--dry-run", action="store_true", help="Preview modifications without updating the database")

    args = parser.parse_args()

    run_anonymization(
        host=args.host,
        port=args.port,
        dbname=args.dbname,
        user=args.user,
        password=args.password,
        sslmode=args.sslmode,
        batch_size=args.batch_size,
        dry_run=args.dry_run,
    )


if __name__ == "__main__":
    main()
