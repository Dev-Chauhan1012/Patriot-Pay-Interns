"""
tests/test_config.py
=====================
Tests for the configuration module and policy definitions.

Tests cover:
  1. All APPROVED_COLUMN_POLICIES have valid strategy values
  2. POLICY_LOOKUP is consistent with APPROVED_COLUMN_POLICIES
  3. No duplicate (table, column) entries
  4. Twilio numbers are correctly configured
  5. TWILIO_PHONE_MODE default is PLACEHOLDER
  6. JSON sensitive/skip key sets are disjoint
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.pop("TWILIO_PHONE_MODE", None)  # ensure default

import pytest

from anonymization.config import (
    APPROVED_COLUMN_POLICIES,
    JSON_SENSITIVE_KEYS,
    JSON_SKIP_KEYS,
    POLICY_LOOKUP,
    REPLACEMENT_PHONE,
    TWILIO_NUMBERS,
    TWILIO_PHONE_MODE,
    TwilioPhoneMode,
    Strategy,
    build_policy_lookup,
)


class TestPolicyDefinitions:
    def test_all_policies_have_valid_strategy(self):
        valid_strategies = set(Strategy)
        for p in APPROVED_COLUMN_POLICIES:
            assert p.strategy in valid_strategies, (
                f"{p.table}.{p.column} has invalid strategy {p.strategy!r}"
            )

    def test_no_duplicate_table_column_pairs(self):
        pairs = [(p.table, p.column) for p in APPROVED_COLUMN_POLICIES]
        assert len(pairs) == len(set(pairs)), "Duplicate (table, column) entries in policy"

    def test_policy_lookup_consistent(self):
        lookup = build_policy_lookup()
        for table, cols in lookup.items():
            for col, policy in cols.items():
                assert policy.table == table
                assert policy.column == col

    def test_primary_key_not_in_policy(self):
        """id columns must NOT be in the approved policy."""
        for p in APPROVED_COLUMN_POLICIES:
            assert p.column != "id", (
                f"Primary key 'id' in {p.table} should not be in approved policy"
            )

    def test_fk_columns_not_in_policy(self):
        """Pure FK integer columns should not be approved for transformation."""
        fk_only_cols = {"patient_id", "practice_id", "claim_id", "payment_id",
                        "conversation_id", "created_by_id", "updated_by_id"}
        for p in APPROVED_COLUMN_POLICIES:
            assert p.column not in fk_only_cols, (
                f"FK column {p.table}.{p.column} should not be in approved policy"
            )


class TestTwilioConfig:
    def test_default_twilio_mode_is_placeholder(self):
        """Without env var, mode should be PLACEHOLDER."""
        assert TWILIO_PHONE_MODE == TwilioPhoneMode.PLACEHOLDER

    def test_replacement_phone_matches_mode(self):
        expected = TWILIO_NUMBERS[TWILIO_PHONE_MODE]
        assert REPLACEMENT_PHONE == expected

    def test_all_twilio_modes_have_numbers(self):
        for mode in TwilioPhoneMode:
            assert mode in TWILIO_NUMBERS
            assert len(TWILIO_NUMBERS[mode]) == 10
            assert TWILIO_NUMBERS[mode].isdigit()

    def test_from_sender_number_documented(self):
        """The From/sender test number must be 10 digits (5005550006) per official schema."""
        assert TWILIO_NUMBERS[TwilioPhoneMode.TEST_FROM_SENDER] == "5005550006"

    def test_placeholder_is_non_dialable(self):
        """Placeholder must use non-dialable 10-digit number (0005550000)."""
        assert TWILIO_NUMBERS[TwilioPhoneMode.PLACEHOLDER] == "0005550000"

    def test_generated_columns_not_in_approved_policies(self):
        """patients.full_name and users.full_name must NOT be in approved policies (GENERATED ALWAYS AS ... STORED)."""
        policy_pairs = {(p.table, p.column) for p in APPROVED_COLUMN_POLICIES}
        assert ("patients", "full_name") not in policy_pairs
        assert ("users", "full_name") not in policy_pairs


class TestJsonKeyLists:
    def test_sensitive_and_skip_are_disjoint(self):
        overlap = JSON_SENSITIVE_KEYS & JSON_SKIP_KEYS
        assert len(overlap) == 0, (
            f"Keys appear in both sensitive and skip lists: {overlap}"
        )

    def test_id_in_skip_keys(self):
        assert "id" in JSON_SKIP_KEYS

    def test_email_in_sensitive_keys(self):
        assert "email" in JSON_SENSITIVE_KEYS

    def test_amount_in_skip_keys(self):
        assert "amount" in JSON_SKIP_KEYS
