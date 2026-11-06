"""Anonymization strategies, generators, and data transformation helpers.

Includes:
- Deterministic patient date-shifting via SHA-256
- Faker generators for names, phones, emails, cities, states, zip codes, URLs
- Collision check to guarantee fake value != original value
- Stable URL Registry for consistent test URL generation across columns & JSON
- Word-boundary regex substitution for unstructured free-text (prevents word corruption)
- Recursive JSON tree sanitization for nested metadata and snapshot structures
"""

from datetime import date, datetime, timedelta
import hashlib
import json
import re
from typing import Any, Callable, Dict, List, Optional, Set, Tuple, Union
from uuid import uuid4
from faker import Faker

fake = Faker()

SENSITIVE_JSON_KEYS: Set[str] = {
    "full_name",
    "patient_name",
    "patient_full_name",
    "first_name",
    "middle_name",
    "last_name",
    "email",
    "email_id",
    "email_address",
    "invoice_url",
    "payment_invoice_url",
    "payment_invoice_uri",
    "external_id",
    "patient_external_id",
}


class UrlRegistry:
    """Maintains a stable 1-to-1 mapping of real URLs to safe fake test URLs.

    Guarantees that if a URL appears in a direct database column AND inside
    nested JSON metadata, both places receive the exact same test URL replacement.
    """

    def __init__(self) -> None:
        self._cache: Dict[str, str] = {}

    def get_or_create(self, original_url: Optional[str]) -> Optional[str]:
        """Return cached replacement or generate a new non-working test URL."""
        if not original_url or not isinstance(original_url, str):
            return None

        clean_url = original_url.strip()
        if not clean_url:
            return None

        if clean_url not in self._cache:
            # example.com is RFC 2606 reserved for testing, ensuring no real pings
            unique_token = uuid4().hex[:12]
            self._cache[clean_url] = f"https://example.com/test/invoice/{unique_token}"

        return self._cache[clean_url]

    @property
    def mapping(self) -> Dict[str, str]:
        """Return the dictionary of {real_url: fake_url} for regex and JSON replacements."""
        return self._cache


def stable_date_offset(patient_id: Union[int, str]) -> int:
    """Generate a consistent, backward-only date shift (in days) for a patient.

    What is an Offset?
    An offset is a unique number of days tied to a patient ID. Every date linked
    to that patient (DOB, visit dates, claim dates) is shifted by this exact number.

    Why this design is required:
    1. Prevents Future Dates:
       Shifts strictly backward (-30 to -730 days, ~1 month to ~2 years into the past).
       Medical claims represent past events, so dates must never appear in the future.
    2. Preserves Age & Logical Intervals:
       If dates were randomized independently, a claim date could end up before the
       patient's Date of Birth (DOB). Shifting all dates by the same offset ensures
       the patient's age and the gaps between medical visits stay 100% realistic.
    """
    digest = hashlib.sha256(f"patient-date:{patient_id}".encode()).digest()
    # Range: -30 to -730 days (guaranteed strictly negative/backward shift)
    offset = -((int.from_bytes(digest[:4], "big") % 701) + 30)
    return offset


def shift_date(
    val: Optional[Union[datetime, date, str]], 
    days: int
) -> Optional[Union[datetime, date, str]]:
    """Shift a date, datetime, or ISO string by a given number of days."""
    if val is None:
        return None

    if isinstance(val, datetime):
        return val + timedelta(days=days)

    if isinstance(val, date):
        return val + timedelta(days=days)

    if isinstance(val, str):
        # Extract YYYY-MM-DD cleanly even if string has timestamp or timezone (e.g. 2022-02-15 14:30:00)
        clean_date_str = val.strip().split("T")[0].split(" ")[0]
        parsed_date = date.fromisoformat(clean_date_str)
        return (parsed_date + timedelta(days=days)).isoformat()

    raise TypeError(f"Unsupported date type: {type(val).__name__}")


_RULES: Dict[str, Callable[[], str]] = {
    "fake_first_name": fake.first_name,
    "fake_last_name": fake.last_name,
    "fake_phone": lambda: fake.numerify(text="20255501##"),
    "fake_email": lambda: f"{uuid4().hex[:12]}@example.com",
    "fake_address1": fake.street_address,
    "fake_city": fake.city,
    "fake_state": fake.state_abbr,
    "fake_zip_code": fake.postcode,
    "fake_provider_name": fake.name,
    "fake_invoice_url": lambda: f"https://example.com/test/invoice/{uuid4().hex[:12]}",
    "fake_external_id": lambda: f"EXT-{uuid4().hex[:10].upper()}",
    "fake_claim_external_id": lambda: f"CLM-{uuid4().hex[:10].upper()}",
}


def generate_fake_value(rule_name: str) -> str:
    """Generate a format-valid fake string replacement based on rule name."""
    generator = _RULES.get(rule_name)
    if not generator:
        raise ValueError(f"Unknown generation rule: '{rule_name}'")
    return generator()


def generate_different_value(
    rule_name: str, 
    original: Optional[str], 
    max_attempts: int = 100
) -> str:
    """Generate a fake value guaranteed not to match the real source value.

    Retries up to max_attempts to ensure no sensitive PHI accidentally persists.
    """
    for _ in range(max_attempts):
        candidate = generate_fake_value(rule_name)
        if candidate != original:
            return candidate
    raise RuntimeError(
        f"Could not generate a replacement different from source for rule '{rule_name}'."
    )


MAX_REGEX_CACHE_SIZE: int = 1000
_REGEX_CACHE: Dict[Tuple[int, int], Tuple[Optional[re.Pattern], Dict[str, str]]] = {}


def clear_regex_cache() -> None:
    """Clear the compiled regex cache to reclaim memory."""
    _REGEX_CACHE.clear()


def _get_compiled_replacer(
    replacement_map: Dict[str, str]
) -> Tuple[Optional[re.Pattern], Dict[str, str]]:
    """Return pre-compiled regex pattern and lowercase map, cached by map identity."""
    cache_key = (id(replacement_map), len(replacement_map))
    if cache_key in _REGEX_CACHE:
        return _REGEX_CACHE[cache_key]

    valid_sources = [
        k for k in replacement_map.keys() if k and k.strip()
    ]
    if not valid_sources:
        return None, {}

    # Sort descending by length so full names match before individual names
    sorted_sources = sorted(valid_sources, key=len, reverse=True)
    pattern_str = (
        r"(?<!\w)(" + "|".join(re.escape(s) for s in sorted_sources) + r")(?!\w)"
    )
    pattern = re.compile(pattern_str, re.IGNORECASE)
    lower_map = {k.lower(): v for k, v in replacement_map.items()}

    # Prevent unbounded memory growth: evict the oldest cached regex if limit reached
    if len(_REGEX_CACHE) >= MAX_REGEX_CACHE_SIZE:
        _REGEX_CACHE.pop(next(iter(_REGEX_CACHE)), None)

    _REGEX_CACHE[cache_key] = (pattern, lower_map)
    return pattern, lower_map


def replace_names_in_text(
    text: Optional[str], 
    replacement_map: Dict[str, str]
) -> Optional[str]:
    """Replace patient names inside free-text using word-boundary regex (\b).

    Guarantees:
    1. Only whole words match (e.g. 'Ann' is replaced, but 'Annual' is preserved).
    2. Longest names are matched first to prevent partial prefix replacements.
    3. Case-insensitive lookup matching.
    """
    # Safety check: If the note is empty, NULL, not text, or we have no names to replace, do nothing
    if text is None or not isinstance(text, str) or not replacement_map:
        return text

    pattern, lower_map = _get_compiled_replacer(replacement_map)
    if not pattern:
        return text

    def _replacer(match: re.Match) -> str:
        matched_text = match.group(0)
        return lower_map.get(matched_text.lower(), matched_text)

    return pattern.sub(_replacer, text)


def sanitize_json(value: Any, replacements: Dict[str, str]) -> Any:
    """Recursively traverse arbitrary JSON values or strings.

    Replaces patient names/emails/urls under sensitive keys, and redacts unmapped
    values so PHI never leaks through. Leaves non-sensitive keys intact.
    """
    if value is None:
        return None

    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            # converts JSON string -> Dictionary!
            sanitized = sanitize_json(parsed, replacements)
            return json.dumps(sanitized)
        except (json.JSONDecodeError, TypeError):
            # Not a JSON string, treat as regular text
            return replace_names_in_text(value, replacements)

    if isinstance(value, list):
        return [sanitize_json(item, replacements) for item in value]

    if isinstance(value, dict):
        result: Dict[str, Any] = {}
        for key, item in value.items():
            normalized_key = str(key).lower()
            if normalized_key in SENSITIVE_JSON_KEYS:
                if item is None:
                    result[key] = None
                elif isinstance(item, str):
                    # Check exact replacement map (for URLs, emails, names)
                    if item in replacements:
                        result[key] = replacements[item]
                    else:
                        # Try regex text replacement
                        new_val = replace_names_in_text(item, replacements)
                        if new_val != item:
                            result[key] = new_val
                        else:
                            # Sensitive key value was unmapped: redact for safety
                            result[key] = "[REDACTED]"
                else:
                    result[key] = "[REDACTED]"
            else:
                result[key] = sanitize_json(item, replacements)
        return result

    return value
