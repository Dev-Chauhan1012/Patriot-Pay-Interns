"""Synthetic Claims and Claim Details Seeder.

Provides clear, robust functions to generate realistic medical claims
and synchronized claim details line items for newly created synthetic patients.

Design Principles:
- Single Responsibility: Handles billing claims and procedure line items.
- Financial Consistency: due = fee - paid - insurance - network_discount (positive for balance due, negative for credit balance / overpayment).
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


def synchronize_claims_primary_key_sequences(database: Database) -> None:
    """Synchronize claims and claim_details PostgreSQL identity sequences.

    Guarantees that new synthetic inserts will never collide with existing primary keys.
    """
    database.execute("""
        SELECT setval(
            'public.claims_id_seq',
            COALESCE((SELECT MAX(id) FROM claims), 1),
            (SELECT MAX(id) IS NOT NULL FROM claims)
        );
        SELECT setval(
            'public.claim_details_id_seq',
            COALESCE((SELECT MAX(id) FROM claim_details), 1),
            (SELECT MAX(id) IS NOT NULL FROM claim_details)
        );
    """)


def generate_claim_financials() -> Tuple[Decimal, Decimal, Decimal, Decimal, Decimal]:
    """Generate mathematically consistent billing line item amounts.

    Returns:
        Tuple of (fee, paid, insurance, network_discount, due)
        Invariant: due = fee - paid - insurance - network_discount.
        Note: due can be positive (balance owed by patient) or negative
              (credit balance / overpayment to be refunded).
    """
    # Total charges: random dollar amount between $120.00 and $380.00
    fee = Decimal(random.randint(120, 380)).quantize(Decimal("0.01"))

    # Contractual network discount: 10% to 20% of fee
    discount_rate = Decimal(str(round(random.uniform(0.10, 0.20), 2)))
    discount = (fee * discount_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    # Insurance covered amount: 40% to 60% of fee
    insurance_rate = Decimal(str(round(random.uniform(0.40, 0.60), 2)))
    insurance = (fee * insurance_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    remaining_balance = fee - discount - insurance

    # Realistic distribution: ~8% of claims simulate a credit balance (overpayment / negative due)
    is_credit_balance = random.random() < 0.08

    if is_credit_balance:
        # Overpayment: patient or payer paid more than remaining balance ($10.00 to $60.00 over)
        overpayment = Decimal(random.randint(10, 60)).quantize(Decimal("0.01"))
        paid = max(Decimal("0.00"), remaining_balance) + overpayment
    else:
        # Standard positive balance: copay between $0.00 and $30.00 (capped at remaining balance)
        paid_attempt = Decimal(random.randint(0, 30)).quantize(Decimal("0.01"))
        paid = min(max(Decimal("0.00"), remaining_balance), paid_attempt)

    # Patient responsibility (due = fee - paid - insurance - discount)
    due = (fee - paid - insurance - discount).quantize(Decimal("0.01"))

    return fee, paid, insurance, discount, due


def generate_fake_date_of_service(patient_dob: Optional[date] = None) -> date:
    """Generate a realistic past date of service (past 30 to 365 days, strictly after DOB)."""
    today = date.today()
    days_ago = random.randint(30, 365)
    candidate_date = today - timedelta(days=days_ago)

    if patient_dob and isinstance(patient_dob, date):
        # Service date must be at least 18 years after birth
        earliest_allowed = patient_dob + timedelta(days=365 * 18)
        if candidate_date <= earliest_allowed:
            candidate_date = earliest_allowed + timedelta(days=random.randint(30, 365))

    # Guard against future dates
    if candidate_date > today:
        candidate_date = today - timedelta(days=random.randint(1, 30))

    return candidate_date


def create_claims_and_details_for_patients(
    database: Database,
    patients: List[Dict[str, Any]],
    claims_per_patient: Optional[int] = None,
    batch_size: int = 1000,
) -> Tuple[int, int]:
    """Generate and insert claims and claim details for the given newly created patients.

    Args:
        database: Active Database connection wrapper.
        patients: List of patient records with keys:
                  'id', 'external_id', 'first_name', 'last_name', 'dob', 'practice_id'.
        claims_per_patient: Exact count of claims to create (1, 2, or 3),
                            or None to assign random 1 to 3 claims per patient.
        batch_size: Number of records to batch per SQL execution.

    Returns:
        Tuple of (total_claims_created, total_claim_details_created).
    """
    if not patients:
        return 0, 0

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
        RETURNING id, date_of_service, total_fee, total_paid, total_insurance, total_network_discount, total_due;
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

    # 1. Prepare claim rows for each patient
    claim_records_to_insert = []
    for patient in patients:
        patient_id = patient["id"]
        patient_external_id = patient.get("external_id")
        practice_id = patient.get("practice_id")
        first_name = patient.get("first_name", "")
        last_name = patient.get("last_name", "")
        patient_full_name = f"{first_name} {last_name}".strip()
        patient_dob = patient.get("dob")

        # Determine number of claims: manual choice (1-3) or random (1-3)
        if claims_per_patient in (1, 2, 3):
            num_claims = claims_per_patient
        else:
            num_claims = random.randint(1, 3)

        for _ in range(num_claims):
            claim_external_id = f"CLM-{uuid.uuid4().hex[:8].upper()}"
            date_of_service = generate_fake_date_of_service(patient_dob)
            fee, paid, insurance, discount, due = generate_claim_financials()
            fake_provider_name = strategies.generate_fake_value("fake_provider_name")

            claim_records_to_insert.append((
                claim_external_id,
                patient_full_name,
                date_of_service,
                due,
                fee,
                paid,
                Decimal("0.00"),  # total_manual_paid
                discount,
                insurance,
                Decimal("0.00"),  # total_resolved_amount
                fake_provider_name,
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
        inserted_claims: List[Dict[str, Any]] = []

        for i in range(0, len(claim_records_to_insert), batch_size):
            chunk = claim_records_to_insert[i : i + batch_size]
            returned_rows = execute_values(
                cursor,
                sql_bulk_insert_claim,
                chunk,
                page_size=batch_size,
                fetch=True,
            )
            inserted_claims.extend(returned_rows)

        total_claims_created = len(inserted_claims)

        # 3. For each returned claim, build the matching claim_details line item
        claim_detail_records_to_insert = []
        for claim in inserted_claims:
            claim_id = claim["id"]
            date_of_service = claim["date_of_service"]
            fee = claim["total_fee"]
            paid = claim["total_paid"]
            insurance = claim["total_insurance"]
            discount = claim["total_network_discount"]
            due = claim["total_due"]

            description = random.choice(CPT_PROCEDURE_CATALOG)

            claim_detail_records_to_insert.append((
                claim_id,
                description,
                date_of_service,
                fee,
                paid,
                insurance,
                discount,
                due,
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

