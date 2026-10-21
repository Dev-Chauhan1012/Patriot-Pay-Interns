# uatlive – PII / PHI Column Inventory

Companion to `uatlive_schema.sql`. Covers all 42 tables in the snapshot.

**Basis:** classification is by column *design and meaning*, not by the values in this snapshot. The patient data in UAT looks synthetic (example.com emails, 555 numbers), but the staff emails in `users` look real, and production will hold real PHI in the same columns. Empty tables are classified from column names only and marked *(empty)*.

## Legend

| Code | Meaning | Examples |
|---|---|---|
| **DI** | Direct identifier (PII) | name, email, phone, DOB, street address |
| **QI** | Quasi-identifier (PII when combined) | city, state, ZIP, gender, language |
| **PHI** | Health / billing info tied to an identifiable patient (HIPAA: payment for care + identifier) | claim numbers, procedures, dates of service, balances, provider |
| **FIN** | Financial / payment identifier | Stripe IDs, transaction IDs, invoices |
| **SEC** | Secret, token or credential-like value | portal tokens, OTP hash, per-patient short links |
| **FT** | Free text that may contain PII/PHI | chat messages, summaries, bug reports |
| **STAFF** | Workforce (operator/admin) PII | staff name, email, Cognito ID |

**Risk:** H = high, M = medium, L = low.

---

## 1. Patient core

### `patients`
| Column | Class | Risk | Notes |
|---|---|---|---|
| external_id | DI/PHI | H | Patient account/MRN number in the practice's PM system |
| first_name, middle_name, last_name, full_name | DI | H | |
| dob | DI/PHI | H | |
| gender | QI | M | |
| phone_number | DI | H | |
| email_address | DI | H | |
| address1, address2 | DI | H | |
| city, state, zip_code | QI | M | ZIP is a HIPAA identifier |
| preferred_language | QI | L | |
| cell_line_type | QI | L | Phone-line type, tied to the number |
| email_opt_out_at, sms_opt_out_at, call_opt_out_at, paper_opt_in_at, terms_accepted_at | QI | M | Consent records tied to an individual |
| first_outreach_date, address_updated_at | QI | L | Dates linked to a patient (HIPAA date elements) |
| last_paper_statement_sent_at, paper_address_verified_at, paper_address_verification_status | QI | L | Statement/verification state per patient |
| prediction | PHI | M | Derived payment/propensity prediction about the patient (currently null) |
| payment_portal_token | SEC | H | Grants access to the patient's payment portal |
| short_url_email, short_url_sms, short_url_paper | SEC | H | Per-patient pay-now links that act as access tokens |
| stripe_customer_id | FIN | H | Links the patient to their Stripe profile |
| state_machine_arn | QI | L | Step Functions execution tied to the patient; internal reference |

### `patient_concerns`
| Column | Class | Risk | Notes |
|---|---|---|---|
| concern_description | FT/PHI | H | Patient-written text about a bill |
| is_resolved, payment_channel, resolved_by_id, created_at | PHI | L | Linked to a patient via `patient_id` |

### `patient_language_choice_override` *(empty)*
| Column | Class | Risk |
|---|---|---|
| preferred_language_at_choice, chosen_language | QI | L |

### `language_preference_reports` *(empty)*
| Column | Class | Risk |
|---|---|---|
| demographic_language, selected_language | QI | L |

### `patient_otp_state` *(empty)*
| Column | Class | Risk | Notes |
|---|---|---|---|
| otp_hash | SEC | H | |
| otp_channel, otp_source, otp_generated_at, otp_expires_at, first_otp_generated_at, resend_count, wrong_attempt_count, locked_until | SEC | M | Authentication state per patient |

### `patient_dob_verification_lock` *(empty)*
| Column | Class | Risk | Notes |
|---|---|---|---|
| subject_key | SEC/DI | M | Likely a hashed patient/session identifier. Confirm what it contains |
| failure_timestamps, locked_until | SEC | L | |

### `incorrect_address_info` *(empty)*
| Column | Class | Risk | Notes |
|---|---|---|---|
| address1, address2 | DI | H | |
| city, state, zip_code | QI | M | |
| lob_response | DI | H | Raw Lob response, normally echoes the address and recipient |
| lob_status, lob_deliverability, source | QI | L | |

---

## 2. Claims & billing (all PHI: tied to a patient)

### `claims`
| Column | Class | Risk | Notes |
|---|---|---|---|
| external_id | PHI | H | Claim number |
| patient_full_name | DI | H | |
| patient_external_id | DI/PHI | H | Patient account/MRN |
| date_of_service | PHI | H | |
| provider_name | PHI | M | Treating provider |
| location | PHI | M | Service location |
| total_fee, total_insurance, total_network_discount, total_paid, total_manual_paid, total_resolved_amount, total_due, statement_total_paid | PHI | M | Billing amounts for an identified patient |
| is_resolved_as_not_present, resolved_at | PHI | L | |

### `claim_details`
| Column | Class | Risk | Notes |
|---|---|---|---|
| description | PHI | H | CPT code + procedure description, reveals the care received |
| date_of_service | PHI | H | |
| fee, insurance, network_discount, paid, due | PHI | M | |

### `claims_payments`
| Column | Class | Risk |
|---|---|---|
| amount | PHI/FIN | M |

### `physical_paper_statements` *(empty)*
| Column | Class | Risk | Notes |
|---|---|---|---|
| pdf_url | PHI | H | Link to the statement PDF (name, address, services, balance) |
| lob_letter_id, lob_metadata | DI/PHI | M | Lob metadata can include recipient and statement details |
| statement_date | PHI | M | |
| error_message, reason | FT | M | May echo address or patient data |

---

## 3. Payments

### `payments`
| Column | Class | Risk | Notes |
|---|---|---|---|
| metadata | FIN/DI/PHI | H | Embeds the full Stripe checkout session (customer ID, invoice ID, possibly email and name), service dates and `paid_by_user_id` |
| transaction_id | FIN | H | Stripe checkout session ID |
| payment_invoice_uri | PHI/FIN | H | Invoice document URL |
| payment_amount, remaining_amount | PHI/FIN | M | |
| old_patient_fee, old_patient_insurance, old_patient_network_discount, old_patient_paid, old_patient_due | PHI | M | Patient balance snapshot |
| payment_method, communication_channel | FIN | L | Card/cash/check type only; no card numbers are stored |
| external_transaction_at, first_outreach_date | QI | L | |

### `pending_payments`
| Column | Class | Risk | Notes |
|---|---|---|---|
| transaction_id, payment_intent_id | FIN | H | Stripe identifiers |
| amount | PHI/FIN | M | |
| metadata | FIN | M | Practice and channel info |
| expires_at, status | FIN | L | |

---

## 4. Patient timeline

### `patient_timeline`
| Column | Class | Risk | Notes |
|---|---|---|---|
| created_by_name | DI/STAFF | M | Name of the staff member or patient who triggered the event |
| created_by_id | QI | M | Polymorphic: a `users.id` or a `patients.id` |
| created_by, created_by_source, timeline_type | PHI | L | Event metadata linked to a patient |

### `reminders_timeline`
| Column | Class | Risk | Notes |
|---|---|---|---|
| message | FT/DI/PHI | H | Full reminder text sent to the patient: first name, balance and links |
| date_of_service | PHI | H | |
| due_amount | PHI | M | |
| reminder_date, reminder_event_type | PHI | L | |

### `other_timeline`
| Column | Class | Risk | Notes |
|---|---|---|---|
| message | FT/PHI | H | Custom email and inquiry text, free-form |
| date_of_service | PHI | H | |
| due_amount | PHI | M | |

### `payment_timeline`
| Column | Class | Risk | Notes |
|---|---|---|---|
| claims_snapshot | DI/PHI | H | Copies of claim rows: patient name, patient ID, claim number, date of service, balances |
| payment_transaction_id | FIN | H | |
| payment_invoice_url | PHI/FIN | H | |
| date_of_service | PHI | H | |
| payment_amount, paid_amount, due_amount | PHI/FIN | M | |
| payment_at, payment_method, payment_channel, payment_event_type, status | FIN | L | |

### `pba_timeline`
| Column | Class | Risk | Notes |
|---|---|---|---|
| link | SEC | M | Dashboard link to the patient's chat conversation |
| message | FT | M | Resolution note |

### `communication_timeline`
| Column | Class | Risk |
|---|---|---|
| date_of_service | PHI | M |
| communication_event_type, new_/previous_communication_id | PHI | L |

---

## 5. Patient chat

### `agent_conversation`
| Column | Class | Risk | Notes |
|---|---|---|---|
| phone_number | DI | H | |
| latest_ai_summary | FT/PHI | H | AI summary of the patient's balance conversation |
| last_message | FT/PHI | H | |
| resolved_comments, close_comments | FT | M | Operator free text |
| session_id | SEC | M | Chat session UUID |
| short_web_app_link, short_web_app_link_email, short_web_app_link_sms | SEC | H | Per-patient chat access links |
| sms_to_chat_at, last_message_at, resolved_at, closed_at | PHI | L | |

### `conversation_messages`
| Column | Class | Risk | Notes |
|---|---|---|---|
| message | FT/PHI | H | Patient, operator and AI chat content; may include HTML |
| email_provider_message_id, sms_provider_message_id | QI | L | Provider IDs that can trace a message to a recipient |
| message_id | QI | L | |
| sent_at, read_at | PHI | L | |

---

## 6. EDI 835 remittance (all *(empty)*)

### `edi835_claims`
| Column | Class | Risk | Notes |
|---|---|---|---|
| patient_first_name, patient_last_name | DI | H | |
| patient_ic, patient_icq | DI/PHI | H | Patient identification code (member/patient ID) and qualifier |
| claim_id, icn | PHI | H | Payer claim control number, internal control number |
| render_provider_first_name, render_provider_last_name | STAFF/DI | M | Rendering provider name |
| render_provider_ic, render_preovider_icq | STAFF/DI | M | Provider ID (e.g. NPI). Note the typo in the real column name |
| total_charge_amount, total_allowed_amount, total_paid_amount, total_balance | PHI | M | |
| payment_effective_date, claim_statement_period_start, claim_statement_period_end | PHI | M | |
| claim_status_code, description, payer_classification, was_forwarded, claim_type | PHI | L | |

### `edi835_services`
| Column | Class | Risk | Notes |
|---|---|---|---|
| service_code, modifier, qualifier | PHI | H | Procedure codes |
| service_date, service_period_start, service_period_end | PHI | H | |
| service_allowed_amount, service_charge_amount, service_paid_amount, service_balance | PHI | M | |
| service_allowed_units, service_billed_units, lx_counter | PHI | L | |

### `edi835_adjustments`
| Column | Class | Risk |
|---|---|---|
| amount, group_code, group_code_description, reason_code, reason_code_description, identifier | PHI | M |

---

## 7. File ingestion

### `failed_migration_logs` *(empty)*
| Column | Class | Risk | Notes |
|---|---|---|---|
| raw_data | DI/PHI | H | Raw source rows that failed to migrate |
| patient | DI | H | |
| practice, error_message | FT | M | |

### `file_histories`
| Column | Class | Risk | Notes |
|---|---|---|---|
| file_name | QI/SEC | M | S3 key with the Cognito identity ID and the original upload file name |
| reason | FT | M | Pydantic validation errors, which can quote bad patient values such as a DOB |
| patient_count, active_patient_count | – | L | Aggregate counts only |

### `file_processing` *(empty)*
| Column | Class | Risk |
|---|---|---|
| file_name | QI | M |
| failure_reason | FT | M |

---

## 8. Staff, support & platform

### `users`
| Column | Class | Risk | Notes |
|---|---|---|---|
| email | STAFF | H | Appears to be real addresses in this snapshot |
| first_name, last_name, full_name | STAFF | M | |
| cognito_sub_id | STAFF/SEC | M | Identity-provider subject ID |
| profile_picture | STAFF | M | Image key of the person |
| role, enabled, is_available | – | L | Not PII on their own |

### `bugs`
| Column | Class | Risk | Notes |
|---|---|---|---|
| title, description | FT | M | Free text; testers may paste PHI or screenshots details |

### `bug_attachments`
| Column | Class | Risk | Notes |
|---|---|---|---|
| attachment_uri | FT/PHI | M | Screenshots and files can show patient data |

### `graphql_api_rate_limit_window`
| Column | Class | Risk | Notes |
|---|---|---|---|
| resolved_user_key | QI/SEC | M | Token-derived key identifying a caller (patient or user) |

---

## 9. Business data (not personal on its own)

These describe organisations, not individuals. They are low risk unless a practice is a sole proprietor.

| Table | Columns |
|---|---|
| `practices` | name, email_address, address_1/2, city, state, zip_code, billing_phone_number, clinic_address_1/2, clinic_city/state/zip_code, primary_logo_uri |
| `practice_master` | practice_name, existing_city, location_835 |
| `edi835_practices` *(empty)* | name, address_line_1/2, city, state, zip_code, country |

---

## 10. Tables with no PII/PHI columns

`communication_approaches`, `communication_templates` *(empty; content could hold PHI placeholders but should be templates only)*, `django_migrations`, `score_board_daily_data` (aggregate counts per practice), `users_practices`, `practice_timeline` *(empty)*, `file_upload_batch` *(empty)*, `physical_paper_statements_claims` *(empty; join table)*.

---

## Findings worth acting on

1. **Free-text columns are the biggest unknown.** `conversation_messages.message`, `agent_conversation.latest_ai_summary`, `patient_concerns.concern_description`, `other_timeline.message`, `reminders_timeline.message` and `bugs.*` can hold anything a patient or tester types.
2. **JSON blobs duplicate PII.** `payments.metadata` (full Stripe session) and `payment_timeline.claims_snapshot` copy names, IDs and balances, so masking or deleting a patient must reach these as well as the main tables.
3. **Access-granting values are stored in plain text.** `patients.payment_portal_token`, the `short_url_*` columns and `agent_conversation.short_web_app_link*` act as bearer links. Treat them like passwords.
4. **PHI appears in object-store paths.** `payment_invoice_uri` / `payment_invoice_url` and `pdf_url` point to S3 objects that likely contain patient names and balances.
5. **Polymorphic `patient_timeline.created_by_id`** holds either a staff or a patient ID with no foreign key, so erasure or anonymisation by `users.id` alone can miss it.
6. **Staff emails in this UAT snapshot look real.** Check whether UAT is meant to hold real staff data.
