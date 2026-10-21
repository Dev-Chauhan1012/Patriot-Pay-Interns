# Constraint Validation Report — Post-Migration

**Target Database:** `uatlive_local`  
**Generated:** 2026-10-21 16:16:15  
**Authority:** `Schema/uatlive-schema.sql`  

---

## Overall Status: ✅ SUCCESS

## Constraint Inventory in Database:

- **Primary Keys:** `43` (Expected: 42)
- **Foreign Keys:** `65` (Expected: 65, all DEFERRABLE INITIALLY DEFERRED)
- **Unique Constraints:** `20` (Expected: 20)
- **CHECK Constraints:** `7` (Expected: 7)

## Row Count Integrity Check (Zero Data Loss):

| Table | Pre-Migration Rows | Post-Migration Rows | Status |
| :--- | :--- | :--- | :--- |
| `agent_conversation` | 13 | 13 | ✅ MATCH |
| `bug_attachments` | 20 | 20 | ✅ MATCH |
| `bugs` | 24 | 24 | ✅ MATCH |
| `claim_details` | 634 | 634 | ✅ MATCH |
| `claims` | 402 | 402 | ✅ MATCH |
| `claims_payments` | 7 | 7 | ✅ MATCH |
| `communication_approaches` | 15 | 15 | ✅ MATCH |
| `communication_templates` | 0 | 0 | ✅ MATCH |
| `communication_timeline` | 3 | 3 | ✅ MATCH |
| `conversation_messages` | 81 | 81 | ✅ MATCH |
| `django_migrations` | 22 | 22 | ✅ MATCH |
| `edi835_adjustments` | 0 | 0 | ✅ MATCH |
| `edi835_claims` | 0 | 0 | ✅ MATCH |
| `edi835_practices` | 0 | 0 | ✅ MATCH |
| `edi835_services` | 0 | 0 | ✅ MATCH |
| `failed_migration_logs` | 0 | 0 | ✅ MATCH |
| `file_histories` | 12 | 12 | ✅ MATCH |
| `file_processing` | 0 | 0 | ✅ MATCH |
| `file_upload_batch` | 0 | 0 | ✅ MATCH |
| `graphql_api_rate_limit_window` | 78 | 78 | ✅ MATCH |
| `incorrect_address_info` | 0 | 0 | ✅ MATCH |
| `language_preference_reports` | 0 | 0 | ✅ MATCH |
| `other_timeline` | 306 | 306 | ✅ MATCH |
| `patient_concerns` | 1 | 1 | ✅ MATCH |
| `patient_dob_verification_lock` | 0 | 0 | ✅ MATCH |
| `patient_language_choice_override` | 0 | 0 | ✅ MATCH |
| `patient_otp_state` | 0 | 0 | ✅ MATCH |
| `patient_timeline` | 651 | 651 | ✅ MATCH |
| `patients` | 370 | 370 | ✅ MATCH |
| `payment_timeline` | 6 | 6 | ✅ MATCH |
| `payments` | 6 | 6 | ✅ MATCH |
| `pba_timeline` | 17 | 17 | ✅ MATCH |
| `pending_payments` | 6 | 6 | ✅ MATCH |
| `physical_paper_statements` | 0 | 0 | ✅ MATCH |
| `physical_paper_statements_claims` | 0 | 0 | ✅ MATCH |
| `practice_master` | 10 | 10 | ✅ MATCH |
| `practice_timeline` | 0 | 0 | ✅ MATCH |
| `practices` | 10 | 10 | ✅ MATCH |
| `reminders_timeline` | 319 | 319 | ✅ MATCH |
| `score_board_daily_data` | 1,094 | 1,094 | ✅ MATCH |
| `users` | 11 | 11 | ✅ MATCH |
| `users_practices` | 5 | 5 | ✅ MATCH |
