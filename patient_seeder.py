"""Synthetic Patient Seeder.

Provides clear, professional functions to validate practice configurations
and generate synthetic patient volume to reach an exact target count.

Design Principles:
- Descriptive, self-documenting function and variable names.
- Zero cryptic abbreviations.
- Resilient database constraint compliance (10-digit phone, UTC timestamps, FK checks).
"""

from datetime import datetime, timezone
import random
import sys
import uuid

from db import Database
import strategies

CELL_LINE_TYPE_CHOICES = ["FAKE", "LANDLINE", "CELLPHONE", "TOLL_FREE"]
DEFAULT_PAPER_VERIFICATION_STATUS = "verification_pending"
DEFAULT_ARN_COUNT = 0


def ensure_practice_exists(database: Database, practice_id: int) -> dict:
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


def synchronize_patient_primary_key_sequence(database: Database):
    """Synchronize the PostgreSQL auto-increment sequence with the highest current patient ID.
    
    Guarantees that new synthetic patient inserts will never collide with existing primary keys.
    """
    database.execute("""
        SELECT setval(
            'public.patients_id_seq',
            COALESCE((SELECT MAX(id) FROM patients), 1),
            (SELECT MAX(id) IS NOT NULL FROM patients)
        );
    """)


def fetch_available_communication_approach_ids(database: Database) -> list:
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
    available_communication_approach_ids: list = None,
    batch_size: int = 1000,
) -> int:
    """Generate and batch-insert the exact number of synthetic patients required to reach the target count.
    
    Args:
        database: Active Database connection helper.
        practice_id: The practice ID to assign new synthetic patients to.
        missing_patient_count: The exact number of patients to generate and insert.
        available_communication_approach_ids: Optional approach IDs (retained for backward compatibility).
        batch_size: Number of records to generate and insert per batch.
        
    Returns:
        int: Total number of synthetic patients successfully inserted into the database.
    """
    if missing_patient_count <= 0:
        return 0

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
        ) VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s,
            %s
        );
    """

    total_patients_created = 0
    current_timestamp_utc = datetime.now(timezone.utc)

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
                None,  # communication_approach_id set to NULL
                practice_id,
                "en",
                None,  # payment_portal_token set to NULL
            ))

        database.execute_many(
            sql_bulk_insert_patient, 
            synthetic_patient_records, 
            page_size=500
        )
        total_patients_created += current_batch_size

    return total_patients_created
