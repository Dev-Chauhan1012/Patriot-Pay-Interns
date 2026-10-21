"""
tests/test_json_scanner.py
===========================
Unit tests for anonymization/json_scanner.py.

Tests cover:
  1. Simple flat JSON object with sensitive key
  2. Nested JSON object traversal
  3. JSON array traversal
  4. Non-sensitive keys preserved unchanged
  5. NULL input returns None
  6. Empty string handled gracefully
  7. Malformed JSON handled without raising (returns scanned text)
  8. Re-serialized output is valid JSON
  9. Numeric and boolean values preserved
 10. Email in JSON value replaced
"""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["ANON_SEED"] = "42"

import pytest

from anonymization.json_scanner import JsonScanner
from anonymization.text_scanner import TextScanner
from anonymization import generators as gen


def make_json_scanner(name_index=None) -> JsonScanner:
    ts = TextScanner(
        name_index=name_index or {},
        replacement_phone="+10005550000",
        email_generator_fn=gen.generate_email,
    )
    return JsonScanner(ts)


class TestFlatJsonObject:
    def test_name_key_sanitized(self):
        scanner = make_json_scanner({"Alice Smith": "Fake Name"})
        data = json.dumps({"name": "Alice Smith", "amount": 150.00})
        result = scanner.sanitize(data)
        parsed = json.loads(result)
        assert "Alice Smith" not in parsed["name"]
        assert parsed["amount"] == 150.00   # amount preserved

    def test_email_key_sanitized(self):
        scanner = make_json_scanner()
        data = json.dumps({"email": "user@real.com", "status": "PAID"})
        result = scanner.sanitize(data)
        parsed = json.loads(result)
        assert "@real.com" not in parsed["email"]
        assert "@example.com" in parsed["email"]
        assert parsed["status"] == "PAID"  # status preserved

    def test_amount_preserved(self):
        scanner = make_json_scanner()
        data = json.dumps({"amount": 99.99, "fee": 10.00, "due": 89.99})
        result = scanner.sanitize(data)
        parsed = json.loads(result)
        assert parsed["amount"] == 99.99
        assert parsed["fee"] == 10.00

    def test_boolean_preserved(self):
        scanner = make_json_scanner()
        data = json.dumps({"active": True, "resolved": False})
        result = scanner.sanitize(data)
        parsed = json.loads(result)
        assert parsed["active"] is True
        assert parsed["resolved"] is False

    def test_null_value_preserved(self):
        scanner = make_json_scanner()
        data = json.dumps({"name": None, "amount": 5.00})
        result = scanner.sanitize(data)
        parsed = json.loads(result)
        assert parsed["name"] is None


class TestNestedJsonObject:
    def test_nested_name_sanitized(self):
        scanner = make_json_scanner({"Bob Jones": "Anon Person"})
        data = json.dumps({
            "patient": {"name": "Bob Jones", "dob": "1990-01-01"},
            "practice_id": 1,
        })
        result = scanner.sanitize(data)
        parsed = json.loads(result)
        assert "Bob Jones" not in json.dumps(parsed)

    def test_deeply_nested(self):
        scanner = make_json_scanner()
        data = json.dumps({
            "level1": {
                "level2": {
                    "email_address": "deep@test.com"
                }
            }
        })
        result = scanner.sanitize(data)
        assert "@test.com" not in result
        assert "@example.com" in result


class TestJsonArray:
    def test_array_of_strings(self):
        scanner = make_json_scanner()
        data = json.dumps(["user@test.com", "other@test.com"])
        result = scanner.sanitize(data)
        assert "@test.com" not in result

    def test_array_of_objects(self):
        scanner = make_json_scanner({"John Doe": "Anon Person"})
        data = json.dumps([
            {"name": "John Doe", "amount": 100},
            {"name": "John Doe", "amount": 200},
        ])
        result = scanner.sanitize(data)
        parsed = json.loads(result)
        for item in parsed:
            assert "John Doe" not in item["name"]
            assert item["amount"] in (100, 200)  # amounts preserved

    def test_empty_array_preserved(self):
        scanner = make_json_scanner()
        data = json.dumps([])
        result = scanner.sanitize(data)
        assert json.loads(result) == []


class TestEdgeCases:
    def test_null_input_returns_none(self):
        scanner = make_json_scanner()
        assert scanner.sanitize(None) is None

    def test_empty_string_returned_as_is(self):
        scanner = make_json_scanner()
        result = scanner.sanitize("")
        assert result == ""

    def test_malformed_json_does_not_raise(self):
        scanner = make_json_scanner()
        malformed = "{not valid json"
        result = scanner.sanitize(malformed)
        assert result is not None  # should not raise
        assert scanner.malformed_count == 1

    def test_result_is_valid_json(self):
        scanner = make_json_scanner()
        data = json.dumps({
            "patient_name": "Test Patient",
            "amount": 50.0,
            "nested": {"phone_number": "555-1234", "id": 42},
        })
        result = scanner.sanitize(data)
        # Must be parseable
        parsed = json.loads(result)
        assert isinstance(parsed, dict)

    def test_processed_count_increments(self):
        scanner = make_json_scanner()
        scanner.sanitize(json.dumps({"key": "value"}))
        scanner.sanitize(json.dumps({"key2": "value2"}))
        assert scanner.processed_count == 2
