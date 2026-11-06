"""Synthetic Claims and Claim Details Seeder.

Provides clear, robust functions to generate realistic medical claims
and synchronized claim details line items for newly created synthetic patients.

Design Principles:
- Single Responsibility: Handles billing claims and procedure line items.
- Financial Consistency: due = fee - paid - insurance - network_discount (strictly >= 0.00, no negative balances).
- Relational Integrity: Strict foreign key compliance (patient_id, practice_id, claim_id).
- Bulk Performance: Batched multi-row inserts via psycopg2 execute_values.
"""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
import random
from typing import Any, Dict, List, Optional, Tuple
import uuid

from psycopg2.extras import RealDictCursor, execute_values

from db import Database
import strategies

# Standard outpatient clinical procedure descriptions (CPT codes + text)
CPT_PROCEDURE_CATALOG: List[str] = [
    "99214: OFFICE VISIT, ESTABLISHED, 25 MINS",
    "99213: OFFICE VISIT, ESTABLISHED, 15 MINS",
    "99215: OFFICE VISIT, ESTABLISHED, 40 MINS",
    "99212: OFFICE VISIT, ESTABLISHED, 10 MINS",
    "99203: OFFICE VISIT, NEW PATIENT, 30 MINS",
    "99204: OFFICE VISIT, NEW PATIENT, 45 MINS",
    "99395: PREVENTIVE MEDICINE ESTABLISHED 18-39 YRS",
    "99396: PREVENTIVE MEDICINE ESTABLISHED 40-64 YRS",
    "99385: PREVENTIVE MEDICINE NEW PATIENT 18-39 YRS",
]

# Cached attending doctor rosters per practice (20 to 30 doctors each)
# Mirrors real-world medical staff rosters and eliminates redundant Faker calls at scale
_PRACTICE_DOCTOR_ROSTERS: Dict[Any, List[str]] = {}


def get_practice_doctor_roster(practice_id: Any) -> List[str]:
    """Retrieve or generate a staff roster of 20 to 30 doctors for a given practice."""
    if practice_id not in _PRACTICE_DOCTOR_ROSTERS:
        _PRACTICE_DOCTOR_ROSTERS[practice_id] = [
            strategies.generate_fake_value("fake_provider_name")
            for _ in range(random.randint(20, 30))
        ]
    return _PRACTICE_DOCTOR_ROSTERS[practice_id]


def clear_doctor_rosters() -> None:
    """Clear cached doctor rosters (useful for test resets)."""
    _PRACTICE_DOCTOR_ROSTERS.clear()

def synchronize_claims_primary_key_sequences(database: Database) -> None:
    """Synchronize claims and claim_details PostgreSQL identity sequences.

    Guarantees that new synthetic inserts will never collide with existing primary keys.
    """
    database.execute(f"""
        SELECT setval(
            COALESCE(pg_get_serial_sequence('{database.schema}.claims', 'id'), '{database.schema}.claims_id_seq'),
            COALESCE((SELECT MAX(id) FROM {database.schema}.claims), 1),
            (SELECT MAX(id) IS NOT NULL FROM {database.schema}.claims)
        );
        SELECT setval(
            COALESCE(pg_get_serial_sequence('{database.schema}.claim_details', 'id'), '{database.schema}.claim_details_id_seq'),
            COALESCE((SELECT MAX(id) FROM {database.schema}.claim_details), 1),
            (SELECT MAX(id) IS NOT NULL FROM {database.schema}.claim_details)
        );
    """)


def generate_claim_financials() -> Tuple[Decimal, Decimal, Decimal, Decimal, Decimal]:
    """Generate mathematically consistent billing line item amounts.

    Returns:
        Tuple of (fee, paid, insurance, network_discount, due)
        Invariant: due = fee - paid - insurance - network_discount (strictly >= 0.00).
    """
    # Total charges: random dollar amount between $120.00 and $380.00
    fee = Decimal(random.randint(120, 380)).quantize(Decimal("0.01"))

    # Contractual network discount: 10% to 20% of fee
    discount_rate = Decimal(str(round(random.uniform(0.10, 0.20), 2)))
    discount = (fee * discount_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    # Insurance covered amount: 40% to 60% of fee
    insurance_rate = Decimal(str(round(random.uniform(0.40, 0.60), 2)))
    insurance = (fee * insurance_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    remaining_balance = max(Decimal("0.00"), fee - discount - insurance)

    # Standard positive balance: copay between $0.00 and $30.00 (strictly capped at remaining balance)
    paid_attempt = Decimal(random.randint(0, 30)).quantize(Decimal("0.01"))
    paid = min(remaining_balance, paid_attempt)

    # Patient responsibility (strictly non-negative due >= 0.00)
    due = (fee - paid - insurance - discount).quantize(Decimal("0.01"))
    if due < Decimal("0.00"):
        due = Decimal("0.00")

    return fee, paid, insurance, discount, due


def generate_fake_date_of_service(patient_dob: Optional[date] = None) -> date:
    """Generate a realistic past date of service (past 30 to 365 days, strictly after DOB)."""
    today = date.today()

    if patient_dob and isinstance(patient_dob, date):
        # Service date must be at least 18 years after birth
        earliest_allowed = patient_dob + timedelta(days=365 * 18)
        if earliest_allowed >= today:
            return today
        # Choose a date strictly between earliest_allowed and today
        max_days_back = min(365, max(1, (today - earliest_allowed).days))
        days_ago = random.randint(1, max_days_back)
        return today - timedelta(days=days_ago)

    days_ago = random.randint(30, 365)
    return today - timedelta(days=days_ago)


def create_claims_and_details_for_patients(
    database: Database,
    patients: List[Dict[str, Any]],
    claims_per_patient: int = 1,
    batch_size: int = 1000,
) -> Tuple[int, int]:
    """Generate and insert claims and claim details for the given newly created patients.

    Args:
        database: Active Database connection wrapper.
        patients: List of patient records with keys:
                  'id', 'external_id', 'first_name', 'last_name', 'dob', 'practice_id'.
        claims_per_patient: Exact count of claims to create (must strictly be 1, 2, or 3).
        batch_size: Number of records to batch per SQL execution.

    Returns:
        Tuple of (total_claims_created, total_claim_details_created).
    """
    if not patients:
        return 0, 0

    if claims_per_patient not in (1, 2, 3):
        raise ValueError(
            f"claims_per_patient must strictly be 1, 2, or 3 (got {claims_per_patient}). Cannot be null or random."
        )

    # Ensure identity sequences are synchronized before inserting
    synchronize_claims_primary_key_sequences(database)

    sql_bulk_insert_claim = """
        INSERT INTO claims (
            external_id,
            patient_full_name,
            date_of_service,
            total_due,
            total_fee,
            total_paid,
            total_manual_paid,
            total_network_discount,
            total_insurance,
            total_resolved_amount,
            provider_name,
            location,
            is_resolved_as_not_present,
            resolved_at,
            created_at,
            updated_at,
            patient_id,
            practice_id,
            statement_total_paid,
            patient_external_id
        ) VALUES %s
        RETURNING id, external_id;
    """

    sql_bulk_insert_claim_detail = """
        INSERT INTO claim_details (
            claim_id,
            description,
            date_of_service,
            fee,
            paid,
            insurance,
            network_discount,
            due,
            is_latest,
            created_at,
            updated_at
        ) VALUES %s;
    """

    total_claims_created = 0
    total_details_created = 0
    current_timestamp_utc = datetime.now(timezone.utc)

    # 1. Generate line item details first in memory, then derive claim totals from them
    claim_records_to_insert = []
    pending_details_by_claim_ext_id: Dict[str, List[Dict[str, Any]]] = {}

    for patient in patients:
        patient_id = patient["id"]
        patient_external_id = patient.get("external_id")
        practice_id = patient.get("practice_id")
        first_name = patient.get("first_name", "")
        last_name = patient.get("last_name", "")
        patient_full_name = patient.get("full_name") or f"{first_name} {last_name}".strip()
        patient_dob = patient.get("dob")
        doctor_roster = get_practice_doctor_roster(practice_id)

        # Exact count of claims to create (must strictly be 1, 2, or 3)
        num_claims = claims_per_patient

        for _ in range(num_claims):
            claim_external_id = f"CLM-{uuid.uuid4().hex[:8].upper()}"
            date_of_service = generate_fake_date_of_service(patient_dob)

            # Step A: Create procedure line item(s) FIRST
            fee, paid, insurance, discount, due = generate_claim_financials()
            procedure_description = random.choice(CPT_PROCEDURE_CATALOG)

            line_items = [{
                "description": procedure_description,
                "date_of_service": date_of_service,
                "fee": fee,
                "paid": paid,
                "insurance": insurance,
                "discount": discount,
                "due": due,
            }]
            pending_details_by_claim_ext_id[claim_external_id] = line_items

            # Step B: Calculate claim totals by summing its line item(s)
            claim_total_fee = sum(item["fee"] for item in line_items)
            claim_total_paid = sum(item["paid"] for item in line_items)
            claim_total_insurance = sum(item["insurance"] for item in line_items)
            claim_total_discount = sum(item["discount"] for item in line_items)
            claim_total_due = sum(item["due"] for item in line_items)

            fake_provider_name = random.choice(doctor_roster) if doctor_roster else strategies.generate_fake_value("fake_provider_name")

            claim_records_to_insert.append((
                claim_external_id,
                patient_full_name,
                date_of_service,
                claim_total_due,
                claim_total_fee,
                claim_total_paid,
                Decimal("0.00"),  # total_manual_paid
                claim_total_discount,
                claim_total_insurance,
                Decimal("0.00"),  # total_resolved_amount
                fake_provider_name,
                None,             # location
                None,             # is_resolved_as_not_present
                None,             # resolved_at
                current_timestamp_utc,
                current_timestamp_utc,
                patient_id,
                practice_id,
                Decimal("0.00"),  # statement_total_paid
                patient_external_id,
            ))

    if not claim_records_to_insert:
        return 0, 0

    # 2. Batch insert claims in chunks and retrieve generated claim IDs
    cursor = database.conn.cursor(cursor_factory=RealDictCursor)
    try:
        claim_id_map: Dict[str, int] = {}

        for i in range(0, len(claim_records_to_insert), batch_size):
            chunk = claim_records_to_insert[i : i + batch_size]
            returned_rows = execute_values(
                cursor,
                sql_bulk_insert_claim,
                chunk,
                page_size=batch_size,
                fetch=True,
            )
            for row in returned_rows:
                claim_id_map[row["external_id"]] = row["id"]

        total_claims_created = len(claim_id_map)

        # 3. Build claim_details records using the real claim IDs
        claim_detail_records_to_insert = []
        for claim_ext_id, items in pending_details_by_claim_ext_id.items():
            real_claim_id = claim_id_map[claim_ext_id]
            for item in items:
                claim_detail_records_to_insert.append((
                    real_claim_id,
                    item["description"],
                    item["date_of_service"],
                    item["fee"],
                    item["paid"],
                    item["insurance"],
                    item["discount"],
                    item["due"],
                    True,  # is_latest
                    current_timestamp_utc,
                    current_timestamp_utc,
                ))

        # 4. Batch insert claim details
        for i in range(0, len(claim_detail_records_to_insert), batch_size):
            chunk = claim_detail_records_to_insert[i : i + batch_size]
            execute_values(
                cursor,
                sql_bulk_insert_claim_detail,
                chunk,
                page_size=batch_size,
            )

        total_details_created = len(claim_detail_records_to_insert)

    finally:
        cursor.close()

    return total_claims_created, total_details_created

