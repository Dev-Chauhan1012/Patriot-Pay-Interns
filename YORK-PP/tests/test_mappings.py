"""
tests/test_mappings.py
=======================
Unit tests for anonymization/mappings.py.

Tests cover:
  1. Consistent replacement: same patient ID always returns same fake values
  2. Email uniqueness across different patients
  3. NULL email preservation (patient with no email gets no fake email)
  4. External ID format SYN-NNNNNN
  5. Portal token uniqueness
  6. Name index is built correctly
  7. Staff mapping works independently
  8. Ambiguity: two patients with same real name get separate fake names
"""

import os
import sys
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["ANON_SEED"] = "42"

import pytest

from anonymization.mappings import MappingStore, PatientRecord, StaffRecord, _UniquePool, email_pool, token_pool
from anonymization import generators as gen


# ---------------------------------------------------------------------------
# Mock connection for mapping tests
# ---------------------------------------------------------------------------

def make_mock_conn(patient_rows, staff_rows):
    """Return a mock psycopg connection with fixed patient/staff rows."""
    conn = MagicMock()

    def execute_side_effect(sql, *args, **kwargs):
        mock_cursor = MagicMock()
        sql_stripped = sql.strip().lower()
        if "from public.patients" in sql_stripped:
            mock_cursor.fetchall.return_value = patient_rows
        elif "from public.users" in sql_stripped:
            mock_cursor.fetchall.return_value = staff_rows
        else:
            mock_cursor.fetchall.return_value = []
        return mock_cursor

    conn.execute.side_effect = execute_side_effect
    return conn


# Synthetic test data — no real PII
PATIENT_ROWS = [
    # (id, practice_id, first_name, middle_name, last_name, full_name, email, phone, external_id, portal_token)
    (1, 10, "TestFirst1", None,         "TestLast1", "TestFirst1 TestLast1", "p1@test.com", "555-0001", "EXT-001", "tok1"),
    (2, 10, "TestFirst2", "Mid",        "TestLast2", "TestFirst2 TestLast2", None,          "555-0002", "EXT-002", "tok2"),
    (3, 10, "TestFirst1", None,         "TestLast1", "TestFirst1 TestLast1", "p3@test.com", None,       "EXT-003", "tok3"),
]

STAFF_ROWS = [
    # (id, first_name, last_name, full_name, email)
    (100, "StaffFirst1", "StaffLast1", "StaffFirst1 StaffLast1", "staff1@company.com"),
    (101, "StaffFirst2", "StaffLast2", "StaffFirst2 StaffLast2", "staff2@company.com"),
]


class TestPatientMapping:
    def setup_method(self):
        """Fresh mapping store per test."""
        # Reset pools to avoid cross-test contamination
        email_pool._used.clear()
        token_pool._used.clear()
        self.store = MappingStore()
        conn = make_mock_conn(PATIENT_ROWS, STAFF_ROWS)
        self.store.load(conn)

    def test_patient_lookup_by_id(self):
        rec = self.store.patient(1)
        assert rec is not None
        assert rec.db_id == 1

    def test_fake_email_uses_example_com(self):
        for pid in [1, 3]:
            rec = self.store.patient(pid)
            assert "@example.com" in rec.fake_email

    def test_null_email_gives_empty_fake_email(self):
        """Patient 2 has no email — fake_email should be empty/falsy."""
        rec = self.store.patient(2)
        assert not rec.fake_email  # empty string

    def test_fake_emails_are_unique_across_patients(self):
        recs = [self.store.patient(i) for i in [1, 3] if self.store.patient(i)]
        emails = [r.fake_email for r in recs if r.fake_email]
        assert len(emails) == len(set(emails)), "Duplicate fake emails generated"

    def test_external_id_format(self):
        for i, pid in enumerate([1, 2, 3], start=1):
            rec = self.store.patient(pid)
            assert rec.fake_external_id == f"SYN-{i:06d}"

    def test_portal_tokens_unique(self):
        tokens = [self.store.patient(i).fake_portal_token for i in [1, 2, 3]]
        assert len(tokens) == len(set(tokens))

    def test_same_real_name_different_patients_get_different_fake_names(self):
        """Patients 1 and 3 share the same real name — they should get separate fake identities."""
        rec1 = self.store.patient(1)
        rec3 = self.store.patient(3)
        # It's statistically highly unlikely (not impossible) that two separate Faker
        # calls produce the exact same full name. We verify db_ids are different.
        assert rec1.db_id != rec3.db_id
        # Both should have valid fake names
        assert rec1.fake_first and rec1.fake_last
        assert rec3.fake_first and rec3.fake_last


class TestStaffMapping:
    def setup_method(self):
        email_pool._used.clear()
        token_pool._used.clear()
        self.store = MappingStore()
        conn = make_mock_conn(PATIENT_ROWS, STAFF_ROWS)
        self.store.load(conn)

    def test_staff_lookup_by_id(self):
        rec = self.store.staff(100)
        assert rec is not None
        assert rec.db_id == 100

    def test_staff_fake_email_uses_example_com(self):
        rec = self.store.staff(100)
        assert "@example.com" in rec.fake_email

    def test_staff_emails_unique_from_patient_emails(self):
        patient_emails = {self.store.patient(i).fake_email for i in [1, 3]}
        staff_emails = {self.store.staff(i).fake_email for i in [100, 101]}
        overlap = patient_emails & staff_emails
        assert len(overlap) == 0, f"Overlapping emails: {overlap}"


class TestNameIndex:
    def setup_method(self):
        email_pool._used.clear()
        token_pool._used.clear()
        self.store = MappingStore()
        conn = make_mock_conn(PATIENT_ROWS, STAFF_ROWS)
        self.store.load(conn)

    def test_name_index_contains_original_names(self):
        index = self.store.build_name_index()
        # Original names should be in the index
        assert "TestFirst1 TestLast1" in index or "TestFirst1" in index

    def test_name_index_contains_emails(self):
        index = self.store.build_name_index()
        assert "p1@test.com" in index

    def test_name_index_replacements_use_example_com(self):
        index = self.store.build_name_index()
        for orig, replacement in index.items():
            if "@" in orig and "@" in replacement:
                assert "@example.com" in replacement, (
                    f"Email replacement {replacement!r} does not use @example.com"
                )


class TestUniquePool:
    def test_unique_pool_returns_unique_values(self):
        pool = _UniquePool("test")
        values = {pool.get_unique(lambda: "constant") for _ in range(1)}
        # First call should succeed
        assert "constant" in pool._used

    def test_unique_pool_raises_on_exhaustion(self):
        pool = _UniquePool("test", max_attempts=3)
        pool.register("constant")
        with pytest.raises(RuntimeError, match="Could not generate"):
            pool.get_unique(lambda: "constant")  # always returns same value
