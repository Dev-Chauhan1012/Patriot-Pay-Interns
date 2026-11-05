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
from typing import Any, Dict, List, Optional, Tuple
import uuid

import claims_seeder
from db import Database
import strategies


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


def synchronize_patient_primary_key_sequence(database: Database) -> None:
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


def generate_and_insert_synthetic_patients(
    database: Database,
    practice_id: int,
    missing_patient_count: int,
    available_communication_approach_ids: List[Optional[int]],
    batch_size: int = 1000,
    claims_per_patient: Optional[int] = None,
) -> Tuple[int, int, int]:
    """Generate and batch-insert the exact number of synthetic patients along with their claims and claim_details.
    
    Args:
        database: Active Database connection helper.
        practice_id: The practice ID to assign new synthetic patients to.
        missing_patient_count: The exact number of patients to generate and insert.
        available_communication_approach_ids: Verified valid approach IDs from database.
        batch_size: Number of records to generate and insert per batch.
        claims_per_patient: Number of claims to create per patient (1, 2, 3), or None for random 1-3.
        
    Returns:
        Tuple of (total_patients_created, total_claims_created, total_claim_details_created).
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
            created_at,
            updated_at,
            communication_approach_id,
            practice_id,
            preferred_language,
            payment_portal_token
        ) VALUES %s
        RETURNING id, external_id, first_name, last_name, dob, practice_id;
    """

    total_patients_created = 0
    total_claims_created = 0
    total_details_created = 0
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
            selected_communication_approach_id = (
                random.choice(available_communication_approach_ids) 
                if available_communication_approach_ids else None
            )
            portal_access_token = uuid.uuid4().hex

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
                current_timestamp_utc,
                current_timestamp_utc,
                selected_communication_approach_id,
                practice_id,
                "en",
                portal_access_token,
            ))

        inserted_patients = database.execute_values(
            sql_bulk_insert_patient, 
            synthetic_patient_records, 
            page_size=1000,
            fetch=True,
        )
        total_patients_created += current_batch_size

        # Generate claims and claim_details for these newly inserted patients
        batch_claims, batch_details = claims_seeder.create_claims_and_details_for_patients(
            database=database,
            patients=inserted_patients,
            claims_per_patient=claims_per_patient,
            batch_size=batch_size,
        )
        total_claims_created += batch_claims
        total_details_created += batch_details

    return total_patients_created, total_claims_created, total_details_created
