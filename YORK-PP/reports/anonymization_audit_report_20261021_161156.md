# PII/PHI Anonymization Audit Report

**Run ID:** `anon_c11075fec254`
**Mode:** APPLY (changes applied)
**Timestamp:** 2026-10-21T16:11:56.851421
**Elapsed:** 2.68s

---

## Transformation Summary

- Tables processed: **21**
- Rows updated: **2566**
- Errors: **0**

### Twilio Phone Policy
- Mode: `PLACEHOLDER`
- Replacement number: `0005550000`
- Description: Non-dialable 10-digit placeholder (0005550000). Fits varchar(10). Safe for all rows. Does NOT test any Twilio flow.

### Financial Amounts
> **NOT altered.** Payment amounts, fees, totals and balances were preserved
> to avoid breaking financial relationships between tables.

### NER Detection
> **DISABLED.** No NER library (spacy, presidio) is installed.
> Unknown names in free text that do not appear in the known-value index
> may not have been detected. This is a known limitation.

## Post-Run Validation

| Check | Result |
|---|---|
| Row counts unchanged | ✅ |
| FK integrity | ✅ |
| Email uniqueness | ✅ |
| Emails @example.com | ✅ |
| Portal token uniqueness | ✅ |
| JSON valid | ❌ |
| Residual emails detected | 0 |
| Residual phones detected | 0 |
| **Overall** | ⚠️ ISSUES FOUND |

### Known Limitations
- Residual pattern count of 0 does not guarantee complete PII removal.
- NER layer was not available; unusual proper names in free text may remain.
- S3 objects referenced by `payment_invoice_uri`, `attachment_uri` etc.
  were NOT anonymized — only the database URL values were replaced.
- `graphql_api_rate_limit_window.resolved_user_key` was NOT auto-replaced
  due to composite unique constraint and unclear format. Manual review recommended.
