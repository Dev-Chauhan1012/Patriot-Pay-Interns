"""
anonymization/generators.py
============================
Faker-based value generators for every supported transformation strategy.

All generators are pure functions (given a Faker instance and optional context).
They do NOT access the database. The mapping layer (mappings.py) is responsible
for caching and re-using generated values.

Key rules enforced here:
  - Emails must use @example.com domain, generated username must not embed
    any real identity detail.
  - NULL values are preserved (callers check nullable before calling generators).
  - Phones use the configured Twilio policy (config.REPLACEMENT_PHONE).
  - Date-of-birth uses a configurable plausible age range.
  - Claim dates use a consistent fixed offset (not random per-row).
"""

from __future__ import annotations

import hashlib
import random
import secrets
import string
from datetime import date, timedelta
from typing import Optional

from faker import Faker

from anonymization.config import (
    DATE_SHIFT_DAYS,
    DOB_MAX_AGE_YEARS,
    DOB_MIN_AGE_YEARS,
    FAKER_LOCALE,
    FAKER_SEED,
    REPLACEMENT_PHONE,
    TWILIO_PHONE_MODE,
    TWILIO_NUMBER_DESCRIPTIONS,
)

# ---------------------------------------------------------------------------
# Shared Faker instance
# ---------------------------------------------------------------------------

_fake = Faker(FAKER_LOCALE)
if FAKER_SEED is not None:
    Faker.seed(FAKER_SEED)
    random.seed(FAKER_SEED)


def get_faker() -> Faker:
    """Return the shared Faker instance (allows callers to reuse)."""
    return _fake


# ---------------------------------------------------------------------------
# Name generators
# ---------------------------------------------------------------------------

def generate_first_name() -> str:
    return _fake.first_name()


def generate_last_name() -> str:
    return _fake.last_name()


def generate_full_name(first: str, last: str) -> str:
    return f"{first} {last}"[:255]


def generate_middle_name_or_none(original_was_null: bool) -> Optional[str]:
    """Return NULL if original was NULL, otherwise a synthetic first name."""
    if original_was_null:
        return None
    # ~40% chance of a middle name to mirror realistic distribution
    if random.random() < 0.4:
        return _fake.first_name()
    return None


# ---------------------------------------------------------------------------
# Email generators — mandatory @example.com rule
# ---------------------------------------------------------------------------

_SAFE_CHARS = string.ascii_lowercase + string.digits


def _random_username(length: int = 10) -> str:
    """Generate a random username with no identity information."""
    return "".join(secrets.choice(_SAFE_CHARS) for _ in range(length))


def generate_email() -> str:
    """
    Generate a unique-looking email at @example.com.
    Username is purely random — no part of the real email is preserved.
    """
    username = _random_username(random.randint(6, 12))
    return f"{username}@example.com"


def is_already_anonymized_email(email: Optional[str]) -> bool:
    """Return True if email already ends with @example.com."""
    return email is not None and email.lower().endswith("@example.com")


# ---------------------------------------------------------------------------
# Phone generators — Twilio-aware
# ---------------------------------------------------------------------------

def generate_phone() -> str:
    """
    Return the configured Twilio test phone number (strictly 10 digits).
    Fits varchar(10) columns without country code or hyphens.
    See config.TWILIO_PHONE_MODE and config.TWILIO_NUMBER_DESCRIPTIONS.
    """
    digits = "".join(c for c in str(REPLACEMENT_PHONE) if c.isdigit())
    if len(digits) >= 10:
        return digits[-10:]
    return "0005550000"


def phone_policy_description() -> str:
    return TWILIO_NUMBER_DESCRIPTIONS[TWILIO_PHONE_MODE]


# ---------------------------------------------------------------------------
# Date of birth generator
# ---------------------------------------------------------------------------

def generate_dob() -> str:
    """
    Generate a plausible date of birth as ISO string (YYYY-MM-DD).
    Age is uniformly distributed between DOB_MIN_AGE_YEARS and DOB_MAX_AGE_YEARS.
    """
    today = date.today()
    min_birth = today.replace(year=today.year - DOB_MAX_AGE_YEARS)
    max_birth = today.replace(year=today.year - DOB_MIN_AGE_YEARS)
    delta_days = (max_birth - min_birth).days
    dob = min_birth + timedelta(days=random.randint(0, delta_days))
    return dob.isoformat()


# ---------------------------------------------------------------------------
# Claim date shift
# ---------------------------------------------------------------------------

def shift_date(original_iso: Optional[str]) -> Optional[str]:
    """
    Shift a date string by DATE_SHIFT_DAYS (fixed, consistent offset).
    Returns None if original is None/empty.
    Handles ISO date format YYYY-MM-DD.
    """
    if not original_iso:
        return original_iso
    try:
        d = date.fromisoformat(str(original_iso).strip())
        return (d + timedelta(days=DATE_SHIFT_DAYS)).isoformat()
    except (ValueError, TypeError):
        # Non-parseable date: return as-is; scanner will flag it
        return original_iso


# ---------------------------------------------------------------------------
# Address generators
# ---------------------------------------------------------------------------

def generate_address1() -> str:
    return _fake.street_address()


def generate_address2() -> Optional[str]:
    """Return None (majority of records have no address2)."""
    return None


def generate_city() -> str:
    return _fake.city()


def generate_state() -> str:
    """Return 2-letter US state abbreviation."""
    return _fake.state_abbr()


def generate_zip_code() -> str:
    return _fake.zipcode()


# ---------------------------------------------------------------------------
# Patient external ID
# ---------------------------------------------------------------------------

def generate_patient_external_id(seq: int) -> str:
    """Generate a synthetic patient external ID. seq must be >= 1."""
    return f"SYN-{seq:06d}"


# ---------------------------------------------------------------------------
# Payment portal token
# ---------------------------------------------------------------------------

def generate_portal_token() -> str:
    """Generate a 64-char non-functional random token."""
    return secrets.token_hex(32)  # 64 hex chars


# ---------------------------------------------------------------------------
# Short URL / agent links
# ---------------------------------------------------------------------------

def generate_short_url(patient_db_id: int, channel: str) -> str:
    """Generate a non-functional test short URL."""
    suffix = secrets.token_urlsafe(8)
    return f"https://test.example.com/p/{patient_db_id}/{channel}/{suffix}"


def generate_agent_link(session_id: str) -> str:
    """Generate a non-functional test chat link."""
    return f"https://test.example.com/chat/{session_id}"


def generate_pba_link(pba_id: int) -> str:
    """Generate a non-functional PBA test link."""
    return f"https://test.example.com/pba/{pba_id}"


# ---------------------------------------------------------------------------
# Stripe customer ID
# ---------------------------------------------------------------------------

def generate_stripe_customer_id() -> str:
    suffix = secrets.token_hex(8)
    return f"cus_TEST{suffix}"


# ---------------------------------------------------------------------------
# AWS ARN placeholder
# ---------------------------------------------------------------------------

def generate_arn_placeholder(patient_db_id: int) -> str:
    return f"arn:aws:states:us-east-1:000000000000:execution:test-state-machine:patient-{patient_db_id}"


# ---------------------------------------------------------------------------
# Invoice / S3 URL placeholder
# ---------------------------------------------------------------------------

def generate_invoice_url(row_id: int) -> str:
    return f"https://test.example.com/invoices/{row_id}.pdf"


def generate_attachment_url(row_id: int) -> str:
    return f"https://test.example.com/attachments/{row_id}"


# ---------------------------------------------------------------------------
# Claim description
# ---------------------------------------------------------------------------

_CPT_DESCRIPTIONS = [
    "99213: Office or other outpatient visit (established patient)",
    "99214: Office or other outpatient visit (established patient, moderate complexity)",
    "99203: Office or other outpatient visit (new patient)",
    "90834: Psychotherapy 45 minutes",
    "97110: Therapeutic exercises",
    "97530: Therapeutic activities",
    "93000: Electrocardiogram (ECG)",
    "85025: Complete blood count (CBC)",
    "80053: Comprehensive metabolic panel",
    "71046: Chest X-ray 2 views",
    "99213: Evaluation and management service",
    "90837: Psychotherapy 60 minutes",
    "97012: Mechanical traction",
    "99395: Preventive medicine visit (established patient, 18-39 years)",
    "99396: Preventive medicine visit (established patient, 40-64 years)",
]


def generate_claim_description() -> str:
    return random.choice(_CPT_DESCRIPTIONS)


# ---------------------------------------------------------------------------
# Staff avatar
# ---------------------------------------------------------------------------

def generate_staff_avatar(user_db_id: int) -> Optional[str]:
    """Return None (removing real S3 key is safest default)."""
    return None
