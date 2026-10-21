# UATLive Database PII / PHI Column Inventory & Classification

**Database:** `uatlive_local` (PostgreSQL)  
**Schema:** `public`  
**Total Tables:** 42  
**Snapshot Source:** Parquet snapshot exports  
**Date:** 2026-10-19  

This inventory is the authoritative reference identifying all Direct Identifiers, Protected Health Information (PHI), Financial Identifiers, Secrets/Access Tokens, Workforce Data, Free-Text Fields, and Structured JSON fields across the 42 tables.

---

## 1. Executive Classification Taxonomy

| Category | Description | Policy & Treatment |
|---|---|---|
| **Direct Identifiers (Patient)** | Explicit patient identifiers (names, emails, phones, SSN/DOBs, home addresses) | Synthetic generation via Faker & Twilio conventions; @example.com domain; preserved NULLs |
| **Patient Business IDs** | Practice PM/EHR IDs, portal tokens, Stripe IDs, ARNs | Consistent mapped pseudonyms (e.g., `SYN-000001`); unique constraint adherence |
| **Dates of Birth & Service** | Patient DOB and clinical service dates | Plausible DOB age ranges (18–85 yrs); coordinated uniform date shifting (47 days) |
| **Clinical PHI** | CPT descriptions, diagnosis, visit notes | Replaced with synthetic generic clinical service descriptions |
| **Financial Identifiers & Amounts** | Invoice URLs, payment tokens, fees, balances | URLs replaced with local dummy links; **numeric amounts preserved** to maintain financial consistency |
| **Workforce / Staff PII** | Internal users/managers/operators | Synthetic staff names and unique `@example.com` emails |
| **Free-Text Fields** | Unstructured chat, tickets, summaries, error logs | Layered sanitization (known-value substitution + regex pattern masking) |
| **Structured JSON** | JSON metadata & snapshots (stored as text) | Recursive JSON parse-traverse-sanitize-reserialize |
| **Secrets & Links** | Pay-now URLs, chat URLs, portal tokens | Non-functional synthetic test endpoints |
| **Non-PII / Relational Anchors** | PKs, pure FKs, enum tables, practice info | **Untouched** — must preserve database integrity and joins |

---

## 2. Table-by-Table Inventory (42 Tables)

### 1. `patients` (370 rows)
- `first_name` — **PII** (Patient First Name) -> Faker first name
- `middle_name` — **PII** (Patient Middle Name) -> Faker middle name / NULL
- `last_name` — **PII** (Patient Last Name) -> Faker last name
- `full_name` — **PII** (Patient Full Name) -> Concatenated fake first + last
- `gender` — Demographic (MALE/FEMALE) -> Preserve enum
- `phone_number` — **PII / Twilio Recipient** -> Twilio configurable test number (default `+10005550000`)
- `email_address` — **PII** -> Unique `@example.com` synthetic address
- `dob` — **PHI / Quasi-Identifier** -> Synthetic date (age 18–85)
- `address1` — **PII** (Street Address) -> Faker street address
- `address2` — **PII** (Unit/Suite) -> Faker unit / NULL
- `city` — **PII** -> Faker city
- `state` — **PII** -> Faker state abbreviation
- `zip_code` — **PII** -> Faker zip code
- `external_id` — **Patient Business ID** -> `SYN-{seq:06d}` (unique per practice)
- `payment_portal_token` — **Secret / Token** -> 64-char hex token (unique constraint)
- `short_url_email` — **Secret / Link** -> `https://test.example.com/p/{id}/email/{token}`
- `short_url_sms` — **Secret / Link** -> `https://test.example.com/p/{id}/sms/{token}`
- `short_url_paper` — **Secret / Link** -> `https://test.example.com/p/{id}/paper/{token}`
- `stripe_customer_id` — **Financial ID** -> `cus_TEST{hex}`
- `state_machine_arn` — **System Identifier** -> Synthetic ARN placeholder
- *Relational / Metadata (Preserved):* `id`, `practice_id`, `communication_approach_id`, `previous_communication_approach_id`, `created_by_id`, `updated_by_id`, `created_at`, `updated_at`, `cell_line_type`, `preferred_language`, `arn_count`, `address_updated_at`, `first_outreach_date`, `last_paper_statement_sent_at`, `paper_address_verification_status`, `paper_address_verified_at`, `email_opt_out_at`, `sms_opt_out_at`, `call_opt_out_at`, `paper_opt_in_at`, `terms_accepted_at`, `prediction`.

### 2. `users` (11 rows)
- `first_name` — **Workforce PII** -> Faker first name
- `last_name` — **Workforce PII** -> Faker last name
- `full_name` — **Workforce PII** -> Faker full name
- `email` — **Workforce PII** -> Unique `@example.com` email (enforcing UNIQUE)
- `profile_picture` — **Workforce Asset** -> Set to NULL or dummy asset URL
- *Preserved:* `id`, `cognito_sub_id`, `role`, `is_available`, `enabled`, `created_at`, `updated_at`.

### 3. `claims` (402 rows)
- `patient_full_name` — **PHI / Patient Reference** -> Mapped from `patients.full_name` via `patient_id`
- `patient_external_id` — **PHI / Business ID** -> Mapped from `patients.external_id` via `patient_id`
- `date_of_service` — **PHI / Clinical Date** -> Coordinated shift (+47 days)
- *Financial Balances (Preserved for Invariant Integrity):* `total_fee`, `total_insurance`, `total_network_discount`, `total_paid`, `total_manual_paid`, `total_resolved_amount`, `total_due`, `statement_total_paid`.
- *Preserved:* `id`, `external_id`, `provider_name`, `location`, `is_resolved_as_not_present`, `resolved_at`, `patient_id`, `practice_id`, `created_at`, `updated_at`.

### 4. `claim_details` (634 rows)
- `description` — **Clinical PHI** (CPT & procedure text) -> Synthetic generic CPT description
- `date_of_service` — **PHI / Clinical Date** -> Coordinated shift (+47 days)
- *Financial Line Amounts (Preserved):* `fee`, `insurance`, `network_discount`, `paid`, `due`.
- *Preserved:* `id`, `is_latest`, `claim_id`, `created_at`, `updated_at`.

### 5. `payments` (6 rows)
- `payment_invoice_uri` — **Financial Document URL** -> `https://test.example.com/invoices/{id}.pdf`
- `metadata` — **Structured JSON (text)** -> Recursive sanitization of sensitive keys (names, stripe IDs, cardholder data)
- *Financial Balances (Preserved):* `payment_amount`, `remaining_amount`, `old_patient_due`, `old_patient_insurance`, `old_patient_network_discount`, `old_patient_paid`, `old_patient_fee`.
- *Preserved:* `id`, `transaction_id`, `payment_status`, `payment_method`, `communication_channel`, `external_transaction_at`, `first_outreach_date`, `patient_id`, `created_by_id`, `created_at`, `updated_at`.

### 6. `payment_timeline` (6 rows)
- `payment_invoice_url` — **Financial Document URL** -> Dummy invoice URL
- `claims_snapshot` — **Structured JSON (text)** -> Recursive sanitization of nested claim objects and patient names
- *Preserved:* `id`, `payment_event_type`, `payment_amount`, `paid_amount`, `due_amount`, `payment_channel`, `payment_method`, `payment_at`, `payment_transaction_id`, `status`, `date_of_service`, `patient_timeline_id`, `payment_id`.

### 7. `pending_payments` (6 rows)
- `metadata` — **Structured JSON (text)** -> Recursive sanitization
- *Preserved:* `id`, `transaction_id`, `payment_intent_id`, `amount`, `status`, `expires_at`, `claim_id`, `patient_id`, `created_at`, `updated_at`.

### 8. `agent_conversation` (13 rows)
- `latest_ai_summary` — **Free-Text PHI** -> Text scanner (known values + pattern replacement)
- `last_message` — **Free-Text PHI** -> Text scanner
- `resolved_comments` — **Free-Text PHI** -> Text scanner
- `close_comments` — **Free-Text PHI** -> Text scanner
- `short_web_app_link` — **Secret / Chat Link** -> `https://test.example.com/chat/{session_id}`
- `short_web_app_link_email` — **Secret / Chat Link** -> `https://test.example.com/chat/{session_id}`
- `short_web_app_link_sms` — **Secret / Chat Link** -> `https://test.example.com/chat/{session_id}`
- `phone_number` — **Patient Phone** (currently 100% NULL in snapshot) -> Twilio replacement if populated
- *Preserved:* `id`, `session_id`, `status`, `channel`, `is_ready_to_assign`, `latest_ai_summary_updated_at`, `last_message_sender_type`, `last_message_at`, `messages_count`, `resolved_at`, `closed_at`, `sms_to_chat_at`, `patient_id`, `practice_id`, `assigned_operator_id`, `created_at`, `updated_at`.

### 9. `conversation_messages` (81 rows)
- `message` — **Free-Text PHI / PII** -> Layered text scanner (patient names, phone numbers, emails)
- *Preserved:* `id`, `sender_type`, `message_id`, `sent_at`, `read_at`, `email_provider_message_id`, `sms_provider_message_id`, `conversation_id`, `parent_message_id`, `assigned_operator_id`.

### 10. `patient_concerns` (1 row)
- `concern_description` — **Free-Text PHI** -> Text scanner
- *Preserved:* `id`, `is_resolved`, `payment_channel`, `patient_id`, `resolved_by_id`, `created_at`, `updated_at`.

### 11. `patient_timeline` (651 rows)
- `created_by_name` — **Staff/Patient Name in Text** -> Replaced via mapped patient/staff name index
- *Preserved:* `id`, `timeline_type`, `created_by`, `created_by_source`, `created_by_id`, `patient_id`, `practice_id`, `created_at`, `updated_at`.

### 12. `reminders_timeline` (319 rows)
- `message` — **Free-Text PII/PHI** -> Text scanner (replaces embedded names, dates, pay links)
- *Preserved:* `id`, `reminder_date`, `reminder_event_type`, `date_of_service`, `due_amount`, `patient_timeline_id`.

### 13. `other_timeline` (306 rows)
- `message` — **Free-Text PII/PHI** -> Text scanner
- *Preserved:* `id`, `other_event_type`, `date_of_service`, `due_amount`, `patient_timeline_id`.

### 14. `pba_timeline` (17 rows)
- `message` — **Free-Text PHI** -> Text scanner
- `link` — **Secret / Chat Link** -> `https://test.example.com/pba/{id}`
- *Preserved:* `id`, `pba_event_type`, `conversation_id`, `patient_timeline_id`.

### 15. `bugs` (24 rows)
- `title` — **Free-Text** (may contain patient identifiers reported by staff) -> Pattern & name scanner
- `description` — **Free-Text** -> Pattern & name scanner
- *Preserved:* `id`, `severity`, `bug_status`, `created_by_id`, `updated_by_id`, `created_at`, `updated_at`.

### 16. `bug_attachments` (20 rows)
- `attachment_uri` — **S3 Key / Asset Pointer** -> Replaced with dummy attachment URI
- *Preserved:* `id`, `bug_id`, `created_at`.

### 17. `file_histories` (12 rows)
- `reason` — **Free-Text Error / Log** -> Text scanner
- *Preserved:* `id`, `file_name`, `file_type`, `status`, `patient_count`, `active_patient_count`, `practice_id`, `created_by_id`, `created_at`, `updated_at`.

### 18. `file_processing` (0 rows - empty)
- `failure_reason` — **Free-Text** -> Text scanner (configured)
- *Preserved:* `id`, `file_name`, `status`, `batch_id`, `created_at`, `updated_at`.

### 19. `failed_migration_logs` (0 rows - empty)
- `patient` — **Patient Name** -> Text scanner / name replacement
- `raw_data` — **Free-Text / JSON dump** -> Text scanner
- `error_message` — **Free-Text** -> Text scanner
- *Preserved:* `id`, `migration_name`, `table_name`, `practice`, `created_at`.

### 20. `physical_paper_statements` (0 rows - empty)
- `error_message` — **Free-Text** -> Text scanner
- `reason` — **Free-Text** -> Text scanner
- `lob_metadata` — **Structured JSON (text)** -> JSON scanner
- `pdf_url` — **Document URL** -> Dummy test PDF link
- *Preserved:* `id`, `statement_date`, `status`, `lob_letter_id`, `last_lob_event_type`, `patient_id`, `practice_id`, `created_at`, `updated_at`.

### 21. `incorrect_address_info` (0 rows - empty)
- `address1`, `address2`, `city`, `state`, `zip_code` — **Patient Address PII** -> Faker address generators
- `lob_response` — **Structured JSON (text)** -> JSON scanner
- *Preserved:* `id`, `source`, `lob_status`, `lob_deliverability`, `created_at`, `patient_id`, `practice_id`.

---

## 3. Explicitly Excluded Tables (Business Data & System Metadata)

The following tables contain **no patient or workforce PII/PHI** and are strictly preserved:

1. `practices` (10 rows) — Healthcare provider tenant business profile (clinic address, billing phone, platform, scheduling config).
2. `users_practices` (5 rows) — Relational junction table linking users to practices.
3. `practice_master` (10 rows) — Master 835/EDI crosswalk table.
4. `communication_approaches` (15 rows) — Static system cadences/rules.
5. `communication_timeline` (3 rows) — Approach transition audit log (no PII).
6. `claims_payments` (7 rows) — M2M allocation link between claims and payments (relational amount join).
7. `physical_paper_statements_claims` (0 rows) — Junction table between paper statements and claims.
8. `score_board_daily_data` (1,094 rows) — Daily practice-level aggregate metrics.
9. `django_migrations` (22 rows) — Django framework migration log.
10. `graphql_api_rate_limit_window` (78 rows) — Sliding window rate limit counters (`resolved_user_key`, `endpoint_key`).
11. `communication_templates` (0 rows) — Communication template definitions.
12. `edi835_practices` (0 rows) — EDI clearinghouse metadata.
13. `edi835_claims` (0 rows) — EDI 835 claims remittance data.
14. `edi835_services` (0 rows) — EDI 835 service lines.
15. `edi835_adjustments` (0 rows) — EDI 835 adjustment codes.
16. `file_upload_batch` (0 rows) — Batch upload metadata counters.
17. `patient_otp_state` (0 rows) — Portal OTP hashes and throttling counters.
18. `patient_dob_verification_lock` (0 rows) — Lock state for DOB attempts.
19. `patient_language_choice_override` (0 rows) — Language choice codes.
20. `language_preference_reports` (0 rows) — Language preference summary codes.
21. `practice_timeline` (0 rows) — Practice lifecycle audit log.
