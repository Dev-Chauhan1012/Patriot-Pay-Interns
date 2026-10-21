"""
anonymization/json_scanner.py
==============================
Recursive JSON/JSONB sanitization for fields stored as text in PostgreSQL.

All JSON/JSONB columns in uatlive_local are stored as text (not jsonb)
because they were imported from Parquet as strings. This module:
  1. Parses the text value as JSON
  2. Recursively traverses objects and arrays
  3. Applies known-value mappings and key-based policies
  4. Re-serializes to valid JSON text
  5. Reports malformed JSON without exposing the original value

Design rules:
  - Non-sensitive keys (amounts, dates, IDs) are preserved unchanged
  - Sensitive keys (names, emails, phones, addresses) are sanitized
  - Unknown keys not in either list are scanned with text_scanner
  - Valid JSON structure is always preserved
  - Original PII/PHI is never written to logs
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

from anonymization.config import JSON_SENSITIVE_KEYS, JSON_SKIP_KEYS

logger = logging.getLogger(__name__)


class JsonScanner:
    """
    Stateful JSON scanner that applies text_scanner and key policies
    to JSON values stored as text strings.
    """

    def __init__(self, text_scanner):
        """
        Args:
            text_scanner: TextScanner instance for string-level sanitization.
        """
        self._text_scanner = text_scanner
        self._malformed_count = 0
        self._processed_count = 0

    @property
    def malformed_count(self) -> int:
        return self._malformed_count

    @property
    def processed_count(self) -> int:
        return self._processed_count

    def sanitize(self, json_text: Optional[str]) -> Optional[str]:
        """
        Parse, sanitize, and re-serialize a JSON text value.

        Returns:
            Sanitized JSON string, or original string if malformed JSON,
            or None if input is None.
        """
        if json_text is None:
            return None
        if not json_text.strip():
            return json_text

        try:
            parsed = json.loads(json_text)
        except (json.JSONDecodeError, ValueError):
            # Malformed JSON — count and return as free text to scan
            self._malformed_count += 1
            logger.debug("Malformed JSON value encountered (count: %d)", self._malformed_count)
            # Apply text scanner to the raw string to catch any visible PII
            return self._text_scanner.scan(json_text)

        sanitized = self._sanitize_node(parsed, key_context=None)
        self._processed_count += 1
        return json.dumps(sanitized, ensure_ascii=False, separators=(",", ":"))

    def _sanitize_node(self, node: Any, key_context: Optional[str]) -> Any:
        """Recursively sanitize a parsed JSON node."""
        if isinstance(node, dict):
            return {k: self._sanitize_node(v, key_context=k) for k, v in node.items()}
        elif isinstance(node, list):
            return [self._sanitize_node(item, key_context=key_context) for item in node]
        elif isinstance(node, str):
            return self._sanitize_string(node, key_context)
        else:
            # int, float, bool, None — no sanitization needed
            return node

    def _sanitize_string(self, value: str, key_context: Optional[str]) -> str:
        """Sanitize a string value based on key context and content scanning."""
        if not value:
            return value

        # Keys explicitly skipped
        if key_context and key_context.lower() in JSON_SKIP_KEYS:
            return value

        # Keys explicitly sensitive — apply full text scanner
        if key_context and key_context.lower() in JSON_SENSITIVE_KEYS:
            sanitized = self._text_scanner.scan(value)
            return sanitized if sanitized is not None else value

        # Unknown key — check if it looks like it could contain PII
        # by running the text scanner (which handles known values + patterns)
        # This is conservative: unknown keys get scanned, not blindly preserved.
        if len(value) > 3:
            sanitized = self._text_scanner.scan(value)
            return sanitized if sanitized is not None else value

        return value
