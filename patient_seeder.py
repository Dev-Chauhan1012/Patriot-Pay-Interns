"""Synthetic Patient Seeder.

Provides clear, professional functions to validate practice configurations
and generate synthetic patient volume to reach an exact target count,
with synchronized claims and procedure line items.

Design Principles:
- Descriptive, self-documenting function and variable names.
- Zero cryptic abbreviations.
- Resilient database constraint compliance (10-digit phone, UTC timestamps, FK checks).
- Relational synchronization: Patient creation automatically triggers claims & claim_details generation.
"""

from datetime import datetime, timezone
import random
import sys
from typing import Any, Dict, List, Optional, Tuple
import uuid

from psycopg2.extras import RealDictCursor, execute_values
import claims_seeder
from db import Database
import strategies

CELL_LINE_TYPE_CHOICES = ["FAKE", "LANDLINE", "CELLPHONE", "TOLL_FREE"]
DEFAULT_PAPER_VERIFICATION_STATUS = "verification_pending"
DEFAULT_ARN_COUNT = 0


def ensure_practice_exists(database: Database, practice_id: int) -> Dict[str, Any]:
    """Validate that the target practice exists in the practices table.
    
    If the practice is not found, displays all available practices and exits cleanly.
    """
    practice_records = database.fetch_all(
        "SELECT id, name FROM practices WHERE id = %s;", 
        (practice_id,)
    )
    if practice_records:
        return practice_records[0]

    all_registered_practices = database.fetch_all(
        "SELECT id, name FROM practices ORDER BY id;"
    )
    print(f"\nError: Practice ID {practice_id} does not exist in 'practices' table.")
    print("Available practices registered in this database:")
    for registered_practice in all_registered_practices:
        print(f"  - Practice ID {registered_practice['id']}: {registered_practice['name']}")
    sys.exit(1)


def fetch_all_registered_practices(database: Database) -> list[dict]:
    """Retrieve all registered practices from the practices table sorted by ID."""
    return database.fetch_all("SELECT id, name FROM practices ORDER BY id;")


def synchronize_patient_primary_key_sequence(database: Database) -> None:
    """Synchronize the PostgreSQL auto-increment sequence with the highest current patient ID.
    
    Guarantees that new synthetic patient inserts will never collide with existing primary keys.
    """
    database.execute(f"""
        SELECT setval(
            COALESCE(pg_get_serial_sequence('{database.schema}.patients', 'id'), '{database.schema}.patients_id_seq'),
            COALESCE((SELECT MAX(id) FROM {database.schema}.patients), 1),
            (SELECT MAX(id) IS NOT NULL FROM {database.schema}.patients)
        );
    """)
    claims_seeder.synchronize_claims_primary_key_sequences(database)


def fetch_available_communication_approach_ids(database: Database) -> List[Optional[int]]:
    """Retrieve all valid communication approach IDs from the database to prevent foreign key errors."""
    approach_rows = database.fetch_all(
        "SELECT id FROM communication_approaches ORDER BY id;"
    )
    if approach_rows:
        return [row["id"] for row in approach_rows]
    return [None]


def count_total_patients_in_database(database: Database) -> int:
    """Query the grand total number of patients currently existing across the entire database."""
    count_result = database.fetch_all("SELECT COUNT(*) AS total_count FROM patients;")
    return count_result[0]["total_count"] if count_result else 0


def count_existing_patients_by_practice(database: Database, practice_id: int) -> int:
    """Query the total number of patients currently assigned to a given practice."""
    count_result = database.fetch_all(
        "SELECT COUNT(*) AS total_count FROM patients WHERE practice_id = %s;",
        (practice_id,)
    )
    return count_result[0]["total_count"] if count_result else 0


def fetch_existing_patient_counts_by_practices(
    database: Database, 
    practice_ids: list[int] = None
) -> dict[int, int]:
    """Query the existing patient counts for multiple practices in a single batch query.
    
    Args:
        database: Active Database connection helper.
        practice_ids: Optional list of practice IDs to filter. If None, counts for all practices.
        
    Returns:
        dict[int, int]: Mapping of practice_id to current existing patient count.
    """
    if practice_ids:
        query = """
            SELECT practice_id, COUNT(*) AS total_count 
            FROM patients 
            WHERE practice_id = ANY(%s) 
            GROUP BY practice_id;
        """
        rows = database.fetch_all(query, (practice_ids,))
    else:
        query = """
            SELECT practice_id, COUNT(*) AS total_count 
            FROM patients 
            GROUP BY practice_id;
        """
        rows = database.fetch_all(query)
    
    counts = {r["practice_id"]: r["total_count"] for r in rows}
    # Ensure any requested practice with 0 patients defaults to 0
    if practice_ids:
        for pid in practice_ids:
            counts.setdefault(pid, 0)
    return counts


def generate_and_insert_synthetic_patients(
    database: Database,
    practice_id: int,
    missing_patient_count: int,
    available_communication_approach_ids: Optional[list] = None,
    batch_size: int = 1000,
    claims_per_patient: Optional[int] = None,
) -> Tuple[int, int, int]:
    """Generate and batch-insert synthetic patients, along with realistic claims and line items.
    
    Args:
        database: Active Database connection helper.
        practice_id: The practice ID to assign new synthetic patients to.
        missing_patient_count: The exact number of patients to generate and insert.
        available_communication_approach_ids: Optional approach IDs (retained for backward compatibility).
        batch_size: Number of records to generate and insert per batch.
        claims_per_patient: Number of claims to create per patient (1, 2, 3), or None for random 1-3.
        
    Returns:
        Tuple[int, int, int]: (patients_created, claims_created, details_created).
    """
    if missing_patient_count <= 0:
        return 0, 0, 0

    sql_bulk_insert_patient = """
        INSERT INTO patients (
            external_id,
            first_name,
            middle_name,
            last_name,
            gender,
            phone_number,
            email_address,
            dob,
            address1,
            city,
            state,
            zip_code,
            cell_line_type,
            arn_count,
            paper_address_verification_status,
            created_at,
            updated_at,
            communication_approach_id,
            practice_id,
            preferred_language,
            payment_portal_token
        ) VALUES %s
        RETURNING id, external_id, first_name, last_name, full_name, dob, practice_id;
    """

    total_patients_created = 0
    total_claims_created = 0
    total_details_created = 0
    current_timestamp_utc = datetime.now(timezone.utc)
    inserted_patient_records: List[Dict[str, Any]] = []

    cursor = database.conn.cursor(cursor_factory=RealDictCursor)
    try:
        while total_patients_created < missing_patient_count:
            current_batch_size = min(
                batch_size, 
                missing_patient_count - total_patients_created
            )
            synthetic_patient_records = []

            for _ in range(current_batch_size):
                external_identifier = f"SYNTH-{uuid.uuid4().hex[:10].upper()}"
                fake_first_name = strategies.generate_fake_value("fake_first_name")
                fake_middle_name = strategies.generate_fake_value("fake_first_name")
                fake_last_name = strategies.generate_fake_value("fake_last_name")
                patient_gender = random.choice(["Male", "Female"])
                ten_digit_phone_number = strategies.generate_fake_value("fake_phone")
                fake_email_address = strategies.generate_fake_value("fake_email")
                date_of_birth = strategies.fake.date_of_birth(minimum_age=18, maximum_age=85)
                street_address = strategies.generate_fake_value("fake_address1")
                city_name = strategies.generate_fake_value("fake_city")
                state_abbreviation = strategies.generate_fake_value("fake_state")
                postal_code = strategies.generate_fake_value("fake_zip_code")
                cell_line_type = random.choice(CELL_LINE_TYPE_CHOICES)
                arn_count = DEFAULT_ARN_COUNT
                paper_verification_status = DEFAULT_PAPER_VERIFICATION_STATUS

                synthetic_patient_records.append((
                    external_identifier,
                    fake_first_name,
                    fake_middle_name,
                    fake_last_name,
                    patient_gender,
                    ten_digit_phone_number,
                    fake_email_address,
                    date_of_birth,
                    street_address,
                    city_name,
                    state_abbreviation,
                    postal_code,
                    cell_line_type,
                    arn_count,
                    paper_verification_status,
                    current_timestamp_utc,
                    current_timestamp_utc,
                    (
                        random.choice(available_communication_approach_ids)
                        if available_communication_approach_ids and available_communication_approach_ids[0] is not None
                        else None
                    ),
                    practice_id,
                    "en",
                    None,  # payment_portal_token set to NULL
                ))

            returned_rows = execute_values(
                cursor,
                sql_bulk_insert_patient,
                synthetic_patient_records,
                page_size=batch_size,
                fetch=True,
            )
            inserted_patient_records.extend(returned_rows)
            total_patients_created += len(returned_rows)

    finally:
        cursor.close()

    total_claims_created = 0
    total_details_created = 0

    # Generate synchronized claims and procedure line items for all newly created patients
    if inserted_patient_records:
        total_claims_created, total_details_created = claims_seeder.create_claims_and_details_for_patients(
            database=database,
            patients=inserted_patient_records,
            claims_per_patient=claims_per_patient,
            batch_size=batch_size,
        )


    return total_patients_created, total_claims_created, total_details_created
