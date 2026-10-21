"""
anonymization/config.py
========================
Approved transformation policy and configuration for the UATLive PII/PHI
anonymization engine.

This file is the single source of truth for:
  - Which tables and columns are approved for transformation
  - What transformation strategy applies to each column
  - Twilio phone-number test policy
  - Faker locale and seed settings
  - Run-state / idempotency configuration
"""

from __future__ import annotations
import os
from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, FrozenSet, List, Optional


# ---------------------------------------------------------------------------
# Transformation strategies
# ---------------------------------------------------------------------------

class Strategy(str, Enum):
    PATIENT_FIRST_NAME   = "patient_first_name"
    PATIENT_MIDDLE_NAME  = "patient_middle_name"
    PATIENT_LAST_NAME    = "patient_last_name"
    PATIENT_FULL_NAME    = "patient_full_name"     # derived from first+last mapping
    PATIENT_EMAIL        = "patient_email"         # unique @example.com
    PATIENT_PHONE        = "patient_phone"         # Twilio-aware policy
    PATIENT_DOB          = "patient_dob"           # synthetic date, plausible age
    PATIENT_ADDRESS1     = "patient_address1"
    PATIENT_ADDRESS2     = "patient_address2"
    PATIENT_CITY         = "patient_city"
    PATIENT_STATE        = "patient_state"
    PATIENT_ZIP          = "patient_zip"
    PATIENT_EXTERNAL_ID  = "patient_external_id"   # SYN-{n:06d}, consistent
    PATIENT_PORTAL_TOKEN = "patient_portal_token"  # unique random token
    PATIENT_SHORT_URL    = "patient_short_url"     # non-functional test URL
    PATIENT_STRIPE_ID    = "patient_stripe_id"     # synthetic cus_XXXX
    PATIENT_ARN          = "patient_arn"           # synthetic ARN placeholder
    CLAIM_PATIENT_NAME   = "claim_patient_name"    # copy from patient name mapping
    CLAIM_PATIENT_EXT_ID = "claim_patient_ext_id"  # copy from patient ext_id mapping
    CLAIM_DATE_SHIFT     = "claim_date_shift"      # shift ±N days consistent per claim
    CLAIM_DESCRIPTION    = "claim_description"     # generic CPT description
    INVOICE_URL          = "invoice_url"           # non-functional test URL
    STAFF_FIRST_NAME     = "staff_first_name"
    STAFF_LAST_NAME      = "staff_last_name"
    STAFF_FULL_NAME      = "staff_full_name"
    STAFF_EMAIL          = "staff_email"           # unique @example.com
    STAFF_AVATAR         = "staff_avatar"          # test URL or NULL
    FREE_TEXT            = "free_text"             # layer 1+2 scanner
    FREE_TEXT_NAME_ONLY  = "free_text_name_only"   # name mapping only (created_by_name)
    JSON_TEXT            = "json_text"             # parse-sanitize-serialize JSON stored as text
    AGENT_LINK           = "agent_link"            # non-functional chat link
    PBA_LINK             = "pba_link"              # non-functional PBA link
    SKIP                 = "skip"                  # explicitly excluded


# ---------------------------------------------------------------------------
# Twilio phone number policy
# ---------------------------------------------------------------------------

class TwilioPhoneMode(str, Enum):
    PLACEHOLDER       = "PLACEHOLDER"        # +10005550000 — non-dialable, safe default
    TEST_FROM_SENDER  = "TEST_FROM_SENDER"   # +15005550006 — Twilio valid *From* sender test
    TEST_INVALID_TO   = "TEST_INVALID_TO"    # +15005550001 — invalid recipient test (error)
    TEST_UNSUBSCRIBED = "TEST_UNSUBSCRIBED"  # +15005550004 — blocklisted recipient test (error)


TWILIO_NUMBERS: Dict[TwilioPhoneMode, str] = {
    TwilioPhoneMode.PLACEHOLDER:       "0005550000",   # 10-digit non-dialable placeholder
    TwilioPhoneMode.TEST_FROM_SENDER:  "5005550006",   # 10-digit Twilio valid sender
    TwilioPhoneMode.TEST_INVALID_TO:   "5005550001",   # 10-digit Twilio invalid recipient
    TwilioPhoneMode.TEST_UNSUBSCRIBED: "5005550004",   # 10-digit Twilio unsubscribed
}

TWILIO_NUMBER_DESCRIPTIONS: Dict[TwilioPhoneMode, str] = {
    TwilioPhoneMode.PLACEHOLDER: (
        "Non-dialable 10-digit placeholder (0005550000). Fits varchar(10). Safe for all rows. "
        "Does NOT test any Twilio flow."
    ),
    TwilioPhoneMode.TEST_FROM_SENDER: (
        "Twilio documented valid *From* (sender) 10-digit test number (5005550006). "
        "WARNING: This is a SENDER number, not a recipient. "
        "Using it as patients.phone_number (a To/recipient field) does NOT test "
        "successful SMS delivery. Use only if testing sender registration."
    ),
    TwilioPhoneMode.TEST_INVALID_TO: (
        "Twilio magic 10-digit number (5005550001) that simulates an invalid recipient error. "
        "The SMS API will return an error when this number is the To field."
    ),
    TwilioPhoneMode.TEST_UNSUBSCRIBED: (
        "Twilio magic 10-digit number (5005550004) that simulates a blocklisted/unsubscribed recipient. "
        "The SMS API will return an error when this number is the To field."
    ),
}


# ---------------------------------------------------------------------------
# Column policy definitions
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ColumnPolicy:
    table: str
    column: str
    strategy: Strategy
    nullable: bool = True        # whether NULL should be preserved
    unique: bool = False         # whether replacement must be unique
    notes: str = ""


# The authoritative list of approved columns for transformation.
# ONLY columns in this list will be modified. All others are untouched.
# Note: patients.full_name and users.full_name are GENERATED ALWAYS AS ... STORED
# columns in the official PostgreSQL schema and are automatically recalculated by
# PostgreSQL when first_name, middle_name, and last_name are updated.
APPROVED_COLUMN_POLICIES: List[ColumnPolicy] = [

    # =========================================================================
    # patients — direct identifiers
    # =========================================================================
    ColumnPolicy("patients", "first_name",       Strategy.PATIENT_FIRST_NAME,   nullable=False),
    ColumnPolicy("patients", "middle_name",      Strategy.PATIENT_MIDDLE_NAME,  nullable=True),
    ColumnPolicy("patients", "last_name",        Strategy.PATIENT_LAST_NAME,    nullable=False),
    # Note: patients.full_name is omitted (GENERATED ALWAYS AS ... STORED in official DDL)
    ColumnPolicy("patients", "phone_number",     Strategy.PATIENT_PHONE,        nullable=True),
    ColumnPolicy("patients", "email_address",    Strategy.PATIENT_EMAIL,        nullable=True,  unique=False,
                 notes="No unique constraint on patients.email_address per schema"),
    ColumnPolicy("patients", "dob",              Strategy.PATIENT_DOB,          nullable=False),
    ColumnPolicy("patients", "address1",         Strategy.PATIENT_ADDRESS1,     nullable=True),
    ColumnPolicy("patients", "address2",         Strategy.PATIENT_ADDRESS2,     nullable=True),
    ColumnPolicy("patients", "city",             Strategy.PATIENT_CITY,         nullable=True),
    ColumnPolicy("patients", "state",            Strategy.PATIENT_STATE,        nullable=True),
    ColumnPolicy("patients", "zip_code",         Strategy.PATIENT_ZIP,          nullable=True),
    ColumnPolicy("patients", "payment_portal_token", Strategy.PATIENT_PORTAL_TOKEN, nullable=True, unique=True),
    ColumnPolicy("patients", "short_url_email",  Strategy.PATIENT_SHORT_URL,    nullable=True),
    ColumnPolicy("patients", "short_url_sms",    Strategy.PATIENT_SHORT_URL,    nullable=True),
    ColumnPolicy("patients", "short_url_paper",  Strategy.PATIENT_SHORT_URL,    nullable=True),
    ColumnPolicy("patients", "stripe_customer_id", Strategy.PATIENT_STRIPE_ID,  nullable=True),
    ColumnPolicy("patients", "state_machine_arn",  Strategy.PATIENT_ARN,        nullable=True),
    ColumnPolicy("patients", "external_id",      Strategy.PATIENT_EXTERNAL_ID,  nullable=False, unique=True,
                 notes="Composite unique with practice_id; SYN-{n:06d} per patient"),

    # =========================================================================
    # users — staff/workforce PII
    # =========================================================================
    ColumnPolicy("users", "first_name",     Strategy.STAFF_FIRST_NAME, nullable=False),
    ColumnPolicy("users", "last_name",      Strategy.STAFF_LAST_NAME,  nullable=False),
    # Note: users.full_name is omitted (GENERATED ALWAYS AS ... STORED in official DDL)
    ColumnPolicy("users", "email",          Strategy.STAFF_EMAIL,      nullable=False, unique=True),
    ColumnPolicy("users", "profile_picture", Strategy.STAFF_AVATAR,   nullable=True),

    # =========================================================================
    # claims — patient name + external ID references
    # =========================================================================
    ColumnPolicy("claims", "patient_full_name", Strategy.CLAIM_PATIENT_NAME,  nullable=False,
                 notes="Mapped from patients.full_name replacement via patient_id FK"),
    ColumnPolicy("claims", "patient_external_id", Strategy.CLAIM_PATIENT_EXT_ID, nullable=True,
                 notes="Mapped from patients.external_id replacement via patient_id FK"),
    ColumnPolicy("claims", "date_of_service", Strategy.CLAIM_DATE_SHIFT, nullable=False),

    # =========================================================================
    # claim_details — service line dates and descriptions
    # =========================================================================
    ColumnPolicy("claim_details", "date_of_service", Strategy.CLAIM_DATE_SHIFT, nullable=False,
                 notes="Shifted by same offset as parent claim"),
    ColumnPolicy("claim_details", "description", Strategy.CLAIM_DESCRIPTION, nullable=False),

    # =========================================================================
    # payments — invoice URL
    # =========================================================================
    ColumnPolicy("payments", "payment_invoice_uri", Strategy.INVOICE_URL, nullable=True),
    ColumnPolicy("payments", "metadata",            Strategy.JSON_TEXT,   nullable=True,
                 notes="Stored as text (not jsonb). Contains service_dates, user_ids, stripe session data"),

    # =========================================================================
    # payment_timeline — invoice URL + claims snapshot
    # =========================================================================
    ColumnPolicy("payment_timeline", "payment_invoice_url", Strategy.INVOICE_URL,  nullable=True),
    ColumnPolicy("payment_timeline", "claims_snapshot",     Strategy.JSON_TEXT,    nullable=False,
                 notes="Stored as text. Array of claim objects at payment time; contains patient names/amounts"),

    # =========================================================================
    # pending_payments — metadata
    # =========================================================================
    ColumnPolicy("pending_payments", "metadata", Strategy.JSON_TEXT, nullable=True,
                 notes="Stored as text. Contains practice_id, payment_channel"),

    # =========================================================================
    # agent_conversation — free text + chat links
    # =========================================================================
    ColumnPolicy("agent_conversation", "latest_ai_summary",  Strategy.FREE_TEXT, nullable=True),
    ColumnPolicy("agent_conversation", "last_message",       Strategy.FREE_TEXT, nullable=True),
    ColumnPolicy("agent_conversation", "resolved_comments",  Strategy.FREE_TEXT, nullable=True),
    ColumnPolicy("agent_conversation", "close_comments",     Strategy.FREE_TEXT, nullable=True),
    ColumnPolicy("agent_conversation", "short_web_app_link",       Strategy.AGENT_LINK, nullable=True),
    ColumnPolicy("agent_conversation", "short_web_app_link_email", Strategy.AGENT_LINK, nullable=True),
    ColumnPolicy("agent_conversation", "short_web_app_link_sms",   Strategy.AGENT_LINK, nullable=True),

    # =========================================================================
    # conversation_messages — free text
    # =========================================================================
    ColumnPolicy("conversation_messages", "message", Strategy.FREE_TEXT, nullable=False),

    # =========================================================================
    # patient_concerns — free text
    # =========================================================================
    ColumnPolicy("patient_concerns", "concern_description", Strategy.FREE_TEXT, nullable=False),

    # =========================================================================
    # patient_timeline — created_by_name
    # =========================================================================
    ColumnPolicy("patient_timeline", "created_by_name", Strategy.FREE_TEXT_NAME_ONLY, nullable=False,
                 notes="Name of staff/patient who created timeline entry. Map through name indexes"),

    # =========================================================================
    # reminders_timeline — free text
    # =========================================================================
    ColumnPolicy("reminders_timeline", "message", Strategy.FREE_TEXT, nullable=False),

    # =========================================================================
    # other_timeline — free text
    # =========================================================================
    ColumnPolicy("other_timeline", "message", Strategy.FREE_TEXT, nullable=True),

    # =========================================================================
    # pba_timeline — free text + link
    # =========================================================================
    ColumnPolicy("pba_timeline", "message", Strategy.FREE_TEXT, nullable=True),
    ColumnPolicy("pba_timeline", "link",    Strategy.PBA_LINK,  nullable=False),

    # =========================================================================
    # bugs — free text (staff-filed; no patient ID linkage)
    # =========================================================================
    ColumnPolicy("bugs", "title",       Strategy.FREE_TEXT, nullable=False,
                 notes="Pattern scan only — no patient identity link available"),
    ColumnPolicy("bugs", "description", Strategy.FREE_TEXT, nullable=False,
                 notes="Pattern scan only — no patient identity link available"),

    # =========================================================================
    # bug_attachments — S3 URI
    # =========================================================================
    ColumnPolicy("bug_attachments", "attachment_uri", Strategy.INVOICE_URL, nullable=False,
                 notes="S3 key. Replaced with placeholder. Referenced S3 object is NOT anonymized by this script"),

    # =========================================================================
    # file_histories — reason text
    # =========================================================================
    ColumnPolicy("file_histories", "reason", Strategy.FREE_TEXT, nullable=True),

    # =========================================================================
    # file_processing — failure reason
    # =========================================================================
    ColumnPolicy("file_processing", "failure_reason", Strategy.FREE_TEXT, nullable=True),

    # =========================================================================
    # failed_migration_logs — patient name and raw data (empty in snapshot)
    # =========================================================================
    ColumnPolicy("failed_migration_logs", "raw_data",      Strategy.FREE_TEXT, nullable=True),
    ColumnPolicy("failed_migration_logs", "patient",       Strategy.FREE_TEXT, nullable=True),
    ColumnPolicy("failed_migration_logs", "error_message", Strategy.FREE_TEXT, nullable=True),

    # =========================================================================
    # physical_paper_statements — error + reason text, lob metadata
    # =========================================================================
    ColumnPolicy("physical_paper_statements", "error_message", Strategy.FREE_TEXT, nullable=True),
    ColumnPolicy("physical_paper_statements", "reason",        Strategy.FREE_TEXT, nullable=True),
    ColumnPolicy("physical_paper_statements", "lob_metadata",  Strategy.JSON_TEXT, nullable=True,
                 notes="Stored as text. Lob response may contain patient address"),

    # =========================================================================
    # incorrect_address_info — address fields + lob_response JSON
    # =========================================================================
    ColumnPolicy("incorrect_address_info", "address1",    Strategy.PATIENT_ADDRESS1, nullable=True),
    ColumnPolicy("incorrect_address_info", "address2",    Strategy.PATIENT_ADDRESS2, nullable=True),
    ColumnPolicy("incorrect_address_info", "city",        Strategy.PATIENT_CITY,     nullable=True),
    ColumnPolicy("incorrect_address_info", "state",       Strategy.PATIENT_STATE,    nullable=True),
    ColumnPolicy("incorrect_address_info", "zip_code",    Strategy.PATIENT_ZIP,      nullable=True),
    ColumnPolicy("incorrect_address_info", "lob_response", Strategy.JSON_TEXT,       nullable=True,
                 notes="Stored as text. Lob address verification response"),
]


# ---------------------------------------------------------------------------
# Build lookup sets
# ---------------------------------------------------------------------------

def build_policy_lookup() -> Dict[str, Dict[str, ColumnPolicy]]:
    """Return {table: {column: ColumnPolicy}} for O(1) lookup."""
    lookup: Dict[str, Dict[str, ColumnPolicy]] = {}
    for p in APPROVED_COLUMN_POLICIES:
        lookup.setdefault(p.table, {})[p.column] = p
    return lookup


POLICY_LOOKUP: Dict[str, Dict[str, ColumnPolicy]] = build_policy_lookup()

APPROVED_TABLES: FrozenSet[str] = frozenset(POLICY_LOOKUP.keys())


# ---------------------------------------------------------------------------
# Date-shift configuration
# ---------------------------------------------------------------------------

DATE_SHIFT_DAYS: int = 47           # fixed offset applied to all claim dates
                                     # deterministic: same offset per run keeps order consistent

# ---------------------------------------------------------------------------
# DOB age range
# ---------------------------------------------------------------------------

DOB_MIN_AGE_YEARS: int = 18
DOB_MAX_AGE_YEARS: int = 85

# ---------------------------------------------------------------------------
# Anonymization run-state table
# ---------------------------------------------------------------------------

RUN_STATE_TABLE: str = "anonymization_run_log"

# ---------------------------------------------------------------------------
# Faker settings
# ---------------------------------------------------------------------------

FAKER_LOCALE: str = "en_US"

# Seed can be set via env var ANON_SEED for reproducible test runs.
# In production anonymization, leave unset for non-deterministic values.
FAKER_SEED: Optional[int] = (
    int(os.environ["ANON_SEED"]) if "ANON_SEED" in os.environ else None
)

# ---------------------------------------------------------------------------
# Twilio phone mode (read from env, default PLACEHOLDER)
# ---------------------------------------------------------------------------

_mode_env = os.environ.get("TWILIO_PHONE_MODE", "PLACEHOLDER").upper()
try:
    TWILIO_PHONE_MODE: TwilioPhoneMode = TwilioPhoneMode(_mode_env)
except ValueError:
    TWILIO_PHONE_MODE = TwilioPhoneMode.PLACEHOLDER

REPLACEMENT_PHONE: str = TWILIO_NUMBERS[TWILIO_PHONE_MODE]

# ---------------------------------------------------------------------------
# JSON sensitive keys — keys whose values should be sanitized in JSON blobs
# ---------------------------------------------------------------------------

JSON_SENSITIVE_KEYS: FrozenSet[str] = frozenset({
    "first_name", "last_name", "full_name", "name",
    "email", "email_address",
    "phone", "phone_number",
    "address", "address1", "address2", "city", "state", "zip_code", "zip",
    "dob", "date_of_birth",
    "patient_name", "patient_first_name", "patient_last_name",
    "stripe_customer_id", "customer_id",
    "invoice_url", "invoice_uri", "pdf_url",
    "paid_by_user_name",
})

# Keys to SKIP entirely (preserve as-is)
JSON_SKIP_KEYS: FrozenSet[str] = frozenset({
    "id", "practice_id", "patient_id", "claim_id", "payment_id",
    "amount", "fee", "due", "paid", "insurance",
    "status", "type", "channel",
    "created_at", "updated_at", "date_of_service",
})
