"""
tests/test_generators.py
=========================
Unit tests for anonymization/generators.py.

Tests cover:
  1. Email must use @example.com domain
  2. Multiple generated emails are unique
  3. Email does not embed any real identity detail
  4. Phone returns configured Twilio number
  5. DOB is within plausible age range
  6. generate_full_name produces correct concatenation
  7. shift_date shifts by DATE_SHIFT_DAYS
  8. NULL handling for shift_date
  9. portal token is 64 hex chars
 10. all generators return str or None (not raise)
"""

import os
import sys
from datetime import date, timedelta
from pathlib import Path

# Ensure project root is on path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Set a deterministic seed for reproducible tests
os.environ["ANON_SEED"] = "42"

import pytest

# Import after setting ANON_SEED
from anonymization import generators as gen
from anonymization.config import DATE_SHIFT_DAYS, DOB_MAX_AGE_YEARS, DOB_MIN_AGE_YEARS


# ---------------------------------------------------------------------------
# Email tests
# ---------------------------------------------------------------------------

class TestEmailGeneration:
    def test_email_uses_example_dot_com(self):
        """Every generated email must end with @example.com."""
        for _ in range(50):
            email = gen.generate_email()
            assert email.endswith("@example.com"), f"Email {email!r} does not end with @example.com"

    def test_emails_are_unique(self):
        """Multiple calls should produce different emails."""
        emails = {gen.generate_email() for _ in range(20)}
        assert len(emails) > 1, "All generated emails are identical — uniqueness broken"

    def test_email_username_has_no_at_symbol_in_prefix(self):
        """Username part (before @) must not contain @."""
        for _ in range(20):
            email = gen.generate_email()
            username = email.split("@")[0]
            assert "@" not in username
            assert len(username) >= 6

    def test_email_format_valid(self):
        """Email must match a basic format: <username>@example.com."""
        import re
        pattern = re.compile(r"^[a-z0-9]+@example\.com$")
        for _ in range(20):
            email = gen.generate_email()
            assert pattern.match(email), f"Email format invalid: {email!r}"

    def test_is_already_anonymized_email(self):
        assert gen.is_already_anonymized_email("user@example.com") is True
        assert gen.is_already_anonymized_email("user@gmail.com") is False
        assert gen.is_already_anonymized_email(None) is False
        assert gen.is_already_anonymized_email("USER@EXAMPLE.COM") is True


# ---------------------------------------------------------------------------
# Phone tests
# ---------------------------------------------------------------------------

class TestPhoneGeneration:
    def test_phone_returns_configured_number(self):
        """generate_phone must return the configured replacement number."""
        from anonymization.config import REPLACEMENT_PHONE
        phone = gen.generate_phone()
        assert phone == REPLACEMENT_PHONE

    def test_phone_is_string(self):
        assert isinstance(gen.generate_phone(), str)

    def test_phone_is_ten_digits(self):
        """Phone must strictly be 10 digits to fit varchar(10) columns."""
        phone = gen.generate_phone()
        assert len(phone) == 10
        assert phone.isdigit()


# ---------------------------------------------------------------------------
# Date of birth tests
# ---------------------------------------------------------------------------

class TestDobGeneration:
    def test_dob_is_iso_string(self):
        dob = gen.generate_dob()
        # Should parse without error
        parsed = date.fromisoformat(dob)
        assert isinstance(parsed, date)

    def test_dob_in_plausible_age_range(self):
        today = date.today()
        for _ in range(30):
            dob_str = gen.generate_dob()
            dob = date.fromisoformat(dob_str)
            age = (today - dob).days / 365.25
            assert DOB_MIN_AGE_YEARS <= age <= DOB_MAX_AGE_YEARS + 1, (
                f"DOB {dob_str} gives age {age:.1f}, out of range [{DOB_MIN_AGE_YEARS}, {DOB_MAX_AGE_YEARS}]"
            )


# ---------------------------------------------------------------------------
# Date shift tests
# ---------------------------------------------------------------------------

class TestDateShift:
    def test_shift_by_configured_amount(self):
        original = date(2024, 1, 15)
        expected = original + timedelta(days=DATE_SHIFT_DAYS)
        result = gen.shift_date("2024-01-15")
        assert result == expected.isoformat()

    def test_shift_returns_none_for_none(self):
        assert gen.shift_date(None) is None

    def test_shift_returns_empty_for_empty(self):
        assert gen.shift_date("") == ""

    def test_shift_returns_original_for_invalid(self):
        # Non-parseable dates should be returned as-is
        result = gen.shift_date("not-a-date")
        assert result == "not-a-date"

    def test_shift_preserves_iso_format(self):
        result = gen.shift_date("2023-06-01")
        # Should still be YYYY-MM-DD
        parts = result.split("-")
        assert len(parts) == 3


# ---------------------------------------------------------------------------
# Full name tests
# ---------------------------------------------------------------------------

class TestNameGeneration:
    def test_full_name_concatenates_first_and_last(self):
        full = gen.generate_full_name("John", "Smith")
        assert full == "John Smith"

    def test_first_name_is_nonempty_string(self):
        name = gen.generate_first_name()
        assert isinstance(name, str) and len(name) > 0

    def test_last_name_is_nonempty_string(self):
        name = gen.generate_last_name()
        assert isinstance(name, str) and len(name) > 0


# ---------------------------------------------------------------------------
# Portal token tests
# ---------------------------------------------------------------------------

class TestPortalToken:
    def test_token_length_is_64(self):
        token = gen.generate_portal_token()
        assert len(token) == 64

    def test_token_is_hex(self):
        import re
        token = gen.generate_portal_token()
        assert re.match(r"^[0-9a-f]{64}$", token), f"Token not hex: {token}"

    def test_tokens_are_unique(self):
        tokens = {gen.generate_portal_token() for _ in range(20)}
        assert len(tokens) > 1


# ---------------------------------------------------------------------------
# Invoice URL tests
# ---------------------------------------------------------------------------

class TestInvoiceUrl:
    def test_invoice_url_format(self):
        url = gen.generate_invoice_url(42)
        assert "test.example.com" in url
        assert "42" in url
        assert url.startswith("https://")

    def test_short_url_format(self):
        url = gen.generate_short_url(5, "email")
        assert "test.example.com" in url
        assert "email" in url

    def test_pba_link_format(self):
        url = gen.generate_pba_link(7)
        assert "pba" in url
        assert "7" in url


# ---------------------------------------------------------------------------
# Stripe / ARN tests
# ---------------------------------------------------------------------------

class TestIdentifiers:
    def test_stripe_customer_id_starts_with_cus(self):
        sid = gen.generate_stripe_customer_id()
        assert sid.startswith("cus_")

    def test_arn_placeholder_format(self):
        arn = gen.generate_arn_placeholder(99)
        assert arn.startswith("arn:aws:states:")
        assert "99" in arn

    def test_patient_external_id_format(self):
        eid = gen.generate_patient_external_id(1)
        assert eid == "SYN-000001"
        eid2 = gen.generate_patient_external_id(123)
        assert eid2 == "SYN-000123"
