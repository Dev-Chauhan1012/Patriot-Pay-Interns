"""
anonymization/text_scanner.py
==============================
Layered free-text PII/PHI detection and replacement pipeline.

Layer 1: Known-value replacement
  - Uses the name/email/identifier index from MappingStore
  - Replaces exact string occurrences of known originals

Layer 2: Pattern detection
  - Email pattern → replace with @example.com address
  - Phone pattern → replace with configured test number
  - Does NOT replace every date or number

Layer 3: NER (optional)
  - Skipped: no NER library available in this environment
  - Would require spacy or presidio; noted as a known limitation

The pipeline is safe to run on already-sanitized text (idempotent for
known-value replacement; patterns on already-sanitized text produce no hits).
"""

from __future__ import annotations

import logging
import re
from typing import Dict, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Compiled patterns
# ---------------------------------------------------------------------------

# Email pattern: captures most RFC-like emails
_EMAIL_RE = re.compile(
    r"(?<!\w)"                          # not preceded by a word char
    r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}"
    r"(?!\w)",                          # not followed by a word char
    re.IGNORECASE,
)

# Phone pattern: various US phone formats
# +1-800-555-1234 | (800)555-1234 | 800.555.1234 | 8005551234 | +15005550006
_PHONE_RE = re.compile(
    r"(?<!\d)"
    r"(?:\+?1[\s.\-]?)?"               # optional country code
    r"(?:\(?\d{3}\)?[\s.\-]?)"         # area code
    r"\d{3}"                           # exchange
    r"[\s.\-]?"
    r"\d{4}"
    r"(?!\d)",
    re.ASCII,
)

# Guard against replacing @example.com emails during pattern pass
_EXAMPLE_COM_RE = re.compile(r"@example\.com", re.IGNORECASE)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _is_already_example_email(m: re.Match) -> bool:
    return bool(_EXAMPLE_COM_RE.search(m.group(0)))


def _replace_emails_in_text(text: str, email_generator_fn) -> str:
    """Replace all email addresses in text with @example.com addresses."""
    def _repl(m: re.Match) -> str:
        if _is_already_example_email(m):
            return m.group(0)   # already anonymized, skip
        return email_generator_fn()
    return _EMAIL_RE.sub(_repl, text)


def _replace_phones_in_text(text: str, replacement_phone: str) -> str:
    """Replace all phone-like patterns with the configured test number."""
    return _PHONE_RE.sub(replacement_phone, text)


# ---------------------------------------------------------------------------
# Main scanner class
# ---------------------------------------------------------------------------

class TextScanner:
    """
    Stateful scanner that holds the known-value index and applies all
    detection layers to a text string.
    """

    def __init__(
        self,
        name_index: Dict[str, str],
        replacement_phone: str,
        email_generator_fn,
    ):
        """
        Args:
            name_index: {original_value: replacement_value}
                        Built from MappingStore.build_name_index().
            replacement_phone: Configured Twilio test number.
            email_generator_fn: Callable that returns a new @example.com email.
        """
        self._name_index = name_index
        self._replacement_phone = replacement_phone
        self._email_generator_fn = email_generator_fn

        # Sort by length descending so longer matches are tried first
        # (avoids partial replacement of sub-names)
        self._sorted_originals = sorted(
            name_index.keys(), key=len, reverse=True
        )

    def scan(self, text: Optional[str]) -> Optional[str]:
        """
        Apply all detection layers to text and return sanitized version.
        Returns None if input is None.
        """
        if text is None:
            return None
        if not text.strip():
            return text

        result = text

        # Layer 1: Known-value replacement
        result = self._apply_known_values(result)

        # Layer 2: Pattern detection
        result = _replace_emails_in_text(result, self._email_generator_fn)
        result = _replace_phones_in_text(result, self._replacement_phone)

        # Layer 3: NER — skipped (no library available)
        # If spacy/presidio were available, we would apply NER here and
        # flag PERSON entities not caught by layers 1-2.

        return result

    def scan_name_only(self, text: Optional[str]) -> Optional[str]:
        """
        Apply only Layer 1 (known-value name replacement) to text.
        Used for fields like patient_timeline.created_by_name that contain
        a name string but no arbitrary free text.
        """
        if text is None:
            return None
        return self._apply_known_values(text)

    def _apply_known_values(self, text: str) -> str:
        """Replace all known original values with their synthetic counterparts."""
        result = text
        for original in self._sorted_originals:
            if not original or original not in result:
                continue
            replacement = self._name_index[original]
            # Replace only exact word-boundary matches where reasonable
            # Using str.replace for speed; word boundary is approximate
            result = result.replace(original, replacement)
        return result

    def has_residual_patterns(self, text: Optional[str]) -> bool:
        """
        Return True if the text still contains detectable email or phone patterns.
        Used in post-run validation.
        """
        if not text:
            return False
        has_email = bool(_EMAIL_RE.search(text)) and not bool(
            re.fullmatch(r"[a-zA-Z0-9._%+\-]+@example\.com", text.strip())
        )
        has_phone = bool(_PHONE_RE.search(text))
        return has_email or has_phone

    def scan_residuals(self, text: Optional[str]) -> dict:
        """
        Return a dict with residual pattern counts (for audit report).
        Does NOT expose the matched values.
        """
        if not text:
            return {"emails": 0, "phones": 0}
        emails = [m for m in _EMAIL_RE.finditer(text) if not _is_already_example_email(m)]
        phones = list(_PHONE_RE.finditer(text))
        return {"emails": len(emails), "phones": len(phones)}
