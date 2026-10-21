"""
anonymization/mappings.py
==========================
In-memory consistent replacement mapping engine.

Responsibilities:
  - Load approved rows from the database (IDs + sensitive values) in a single query
  - Generate and cache a synthetic replacement per entity
  - Expose lookup methods for use by free-text and JSON scanners
  - Never persist original values to disk or logs
  - Guarantee unique email and portal_token replacements
"""

from __future__ import annotations

import logging
from typing import Dict, Optional, Tuple

from anonymization import generators as gen
from anonymization.config import (
    APPROVED_COLUMN_POLICIES,
    Strategy,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Patient mapping container
# ---------------------------------------------------------------------------

class PatientRecord:
    __slots__ = (
        "db_id", "practice_id", "seq",
        "orig_first", "orig_middle", "orig_last", "orig_full",
        "orig_email", "orig_phone", "orig_external_id",
        "fake_first", "fake_middle", "fake_last", "fake_full",
        "fake_email", "fake_phone", "fake_external_id",
        "fake_dob", "fake_address1", "fake_address2",
        "fake_city", "fake_state", "fake_zip",
        "fake_portal_token", "fake_stripe_id", "fake_arn",
    )

    def __init__(
        self,
        db_id: int,
        practice_id: int,
        seq: int,
        orig_first: str,
        orig_middle: Optional[str],
        orig_last: str,
        orig_full: str,
        orig_email: Optional[str],
        orig_phone: Optional[str],
        orig_external_id: str,
    ):
        self.db_id = db_id
        self.practice_id = practice_id
        self.seq = seq

        # Originals (held only for free-text replacement index, never logged)
        self.orig_first = orig_first or ""
        self.orig_middle = orig_middle or ""
        self.orig_last = orig_last or ""
        self.orig_full = orig_full or ""
        self.orig_email = orig_email or ""
        self.orig_phone = orig_phone or ""
        self.orig_external_id = orig_external_id or ""

        # Synthetic replacements (generated lazily via generate_all)
        self.fake_first: str = ""
        self.fake_middle: Optional[str] = None
        self.fake_last: str = ""
        self.fake_full: str = ""
        self.fake_email: str = ""
        self.fake_phone: str = ""
        self.fake_external_id: str = ""
        self.fake_dob: str = ""
        self.fake_address1: str = ""
        self.fake_address2: Optional[str] = None
        self.fake_city: str = ""
        self.fake_state: str = ""
        self.fake_zip: str = ""
        self.fake_portal_token: str = ""
        self.fake_stripe_id: str = ""
        self.fake_arn: str = ""

    def generate_all(self, email_pool: "_UniquePool") -> None:
        """Populate all fake fields. Call once per patient."""
        self.fake_first   = gen.generate_first_name()
        self.fake_last    = gen.generate_last_name()
        self.fake_full    = gen.generate_full_name(self.fake_first, self.fake_last)
        self.fake_middle  = gen.generate_middle_name_or_none(not bool(self.orig_middle))
        self.fake_email   = email_pool.get_unique(gen.generate_email) if self.orig_email else ""
        self.fake_phone   = gen.generate_phone()
        self.fake_external_id = gen.generate_patient_external_id(self.seq)
        self.fake_dob     = gen.generate_dob()
        self.fake_address1 = gen.generate_address1()
        self.fake_address2 = gen.generate_address2()
        self.fake_city    = gen.generate_city()
        self.fake_state   = gen.generate_state()
        self.fake_zip     = gen.generate_zip_code()
        self.fake_portal_token = token_pool.get_unique(gen.generate_portal_token)
        self.fake_stripe_id = gen.generate_stripe_customer_id()
        self.fake_arn     = gen.generate_arn_placeholder(self.db_id)


# ---------------------------------------------------------------------------
# Staff (users) mapping container
# ---------------------------------------------------------------------------

class StaffRecord:
    __slots__ = (
        "db_id",
        "orig_first", "orig_last", "orig_full", "orig_email",
        "fake_first", "fake_last", "fake_full", "fake_email",
    )

    def __init__(self, db_id: int, orig_first: str, orig_last: str,
                 orig_full: str, orig_email: str):
        self.db_id = db_id
        self.orig_first = orig_first or ""
        self.orig_last  = orig_last or ""
        self.orig_full  = orig_full or ""
        self.orig_email = orig_email or ""
        self.fake_first = ""
        self.fake_last  = ""
        self.fake_full  = ""
        self.fake_email = ""

    def generate_all(self, email_pool: "_UniquePool") -> None:
        self.fake_first = gen.generate_first_name()
        self.fake_last  = gen.generate_last_name()
        self.fake_full  = gen.generate_full_name(self.fake_first, self.fake_last)
        self.fake_email = email_pool.get_unique(gen.generate_email)


# ---------------------------------------------------------------------------
# Unique value pool — prevents duplicate emails / tokens
# ---------------------------------------------------------------------------

class _UniquePool:
    def __init__(self, name: str, max_attempts: int = 1000):
        self._used: set = set()
        self._name = name
        self._max_attempts = max_attempts

    def get_unique(self, generator_fn) -> str:
        for _ in range(self._max_attempts):
            value = generator_fn()
            if value not in self._used:
                self._used.add(value)
                return value
        raise RuntimeError(
            f"[UniquePool:{self._name}] Could not generate a unique value in "
            f"{self._max_attempts} attempts. Check for pool exhaustion."
        )

    def register(self, value: str) -> None:
        """Pre-register an existing value (already in DB) to avoid collisions."""
        self._used.add(value)


# Global pools (populated during load)
email_pool = _UniquePool("email")
token_pool = _UniquePool("portal_token")


# ---------------------------------------------------------------------------
# Main mapping store
# ---------------------------------------------------------------------------

class MappingStore:
    """
    Central repository for all in-memory replacement mappings.
    Loaded once from DB, used throughout the anonymization run.
    """

    def __init__(self):
        # patient_id → PatientRecord
        self._patients: Dict[int, PatientRecord] = {}
        # staff_id → StaffRecord
        self._staff: Dict[int, StaffRecord] = {}
        # claim_id → claim date shift offset (always DATE_SHIFT_DAYS)
        # kept here for clarity; actual logic in generators.shift_date()
        self._loaded = False

    def load(self, conn) -> None:
        """Load patient and staff records from DB. Call once before applying."""
        if self._loaded:
            return
        self._load_patients(conn)
        self._load_staff(conn)
        self._loaded = True
        logger.info(
            "MappingStore loaded: %d patients, %d staff",
            len(self._patients), len(self._staff),
        )

    def _load_patients(self, conn) -> None:
        rows = conn.execute("""
            SELECT id, practice_id,
                   first_name, middle_name, last_name, full_name,
                   email_address, phone_number, external_id,
                   payment_portal_token
            FROM public.patients
            ORDER BY id
        """).fetchall()

        # Pre-register any existing @example.com emails and portal tokens
        for row in rows:
            existing_email = row[6]
            existing_token = row[9]
            if existing_email and gen.is_already_anonymized_email(existing_email):
                email_pool.register(existing_email)
            if existing_token:
                # Do not pre-register tokens from real data — they should all be replaced
                pass

        for seq, row in enumerate(rows, start=1):
            rec = PatientRecord(
                db_id=row[0],
                practice_id=row[1],
                seq=seq,
                orig_first=row[2],
                orig_middle=row[3],
                orig_last=row[4],
                orig_full=row[5],
                orig_email=row[6],
                orig_phone=row[7],
                orig_external_id=row[8],
            )
            rec.generate_all(email_pool)
            self._patients[rec.db_id] = rec

    def _load_staff(self, conn) -> None:
        rows = conn.execute("""
            SELECT id, first_name, last_name, full_name, email
            FROM public.users
            ORDER BY id
        """).fetchall()

        for row in rows:
            rec = StaffRecord(
                db_id=row[0],
                orig_first=row[1],
                orig_last=row[2],
                orig_full=row[3],
                orig_email=row[4],
            )
            rec.generate_all(email_pool)
            self._staff[rec.db_id] = rec

    # ---- Patient lookups ----

    def patient(self, patient_id: int) -> Optional[PatientRecord]:
        return self._patients.get(patient_id)

    def all_patients(self) -> Dict[int, PatientRecord]:
        return self._patients

    # ---- Staff lookups ----

    def staff(self, user_id: int) -> Optional[StaffRecord]:
        return self._staff.get(user_id)

    def all_staff(self) -> Dict[int, StaffRecord]:
        return self._staff

    # ---- Text replacement index ----

    def build_name_index(self) -> Dict[str, str]:
        """
        Build a {original_value: replacement_value} index for known-value
        text replacement. Includes patient and staff names, emails, external IDs.

        Returns only non-empty, non-trivial originals (length > 2).
        """
        index: Dict[str, str] = {}

        for rec in self._patients.values():
            # Names
            if rec.orig_full and len(rec.orig_full) > 2:
                index[rec.orig_full] = rec.fake_full
            if rec.orig_first and len(rec.orig_first) > 1:
                index[rec.orig_first] = rec.fake_first
            if rec.orig_last and len(rec.orig_last) > 1:
                index[rec.orig_last] = rec.fake_last
            if rec.orig_middle and len(rec.orig_middle) > 1:
                index[rec.orig_middle] = rec.fake_first  # use first as middle substitute
            # Email
            if rec.orig_email and "@" in rec.orig_email:
                index[rec.orig_email] = rec.fake_email
            # External ID
            if rec.orig_external_id and len(rec.orig_external_id) > 2:
                index[rec.orig_external_id] = rec.fake_external_id

        for rec in self._staff.values():
            if rec.orig_full and len(rec.orig_full) > 2:
                index[rec.orig_full] = rec.fake_full
            if rec.orig_first and len(rec.orig_first) > 1:
                index[rec.orig_first] = rec.fake_first
            if rec.orig_last and len(rec.orig_last) > 1:
                index[rec.orig_last] = rec.fake_last
            if rec.orig_email and "@" in rec.orig_email:
                index[rec.orig_email] = rec.fake_email

        return index

    def assert_loaded(self) -> None:
        if not self._loaded:
            raise RuntimeError("MappingStore.load() must be called before use")
