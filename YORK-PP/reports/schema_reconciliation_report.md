# Schema Reconciliation Report — Post-Migration Validation

**Generated:** 2026-10-18 11:49:10  
**Target:** `uatlive_local` (local Docker PostgreSQL)  
**Reference:** `Schema/uatlive_schema.sql`  

---

## Executive Summary

| Category | Total | Already Exists | Safe to Add | Blocked | Missing/Error |
|---|---|---|---|---|---|
| **Tables**         | 42 | 42 | — | — | 0 |
| **Primary Keys**   | 42 | 42 | 0 | 0 | 0 |
| **Foreign Keys**   | 65 | 65 | 0 | 0 | 0 |
| **Unique Keys**    | 23 | 23 | 0 | 0 | 0 |
| **CHECK**          | 30 | — | 30 | 0 | 0 skipped (inferred) |
| **NOT NULL**       | 228 | 0 | 228 | 0 | 0 |

---

## Per-Table Detail

### `users`

- **Row count:** 11

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Unique Constraints

| Column(s) | Status | Detail |
|---|---|---|
| `cognito_sub_id` | ✅ ALREADY_EXISTS | OK |
| `email` | ✅ ALREADY_EXISTS | OK |

#### CHECK Constraints

| Column | Status | Inferred? | Detail |
|---|---|---|---|
| `role` | 🟢 SAFE | No | All values within allowed set. |

### `practices`

- **Row count:** 10

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Unique Constraints

| Column(s) | Status | Detail |
|---|---|---|
| `external_id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `created_by_id` | `users.id` | ✅ ALREADY_EXISTS | — | nullable |
| `updated_by_id` | `users.id` | ✅ ALREADY_EXISTS | — | nullable |

#### CHECK Constraints

| Column | Status | Inferred? | Detail |
|---|---|---|---|
| `platform` | 🟢 SAFE | No | All values within allowed set. |
| `paper_statement_schedule_type` | 🟢 SAFE | ⚠️ Yes | All values within allowed set. |

### `users_practices`

- **Row count:** 5

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Unique Constraints

| Column(s) | Status | Detail |
|---|---|---|
| `users_id`, `practices_id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `users_id` | `users.id` | ✅ ALREADY_EXISTS | — |  |
| `practices_id` | `practices.id` | ✅ ALREADY_EXISTS | — |  |

### `practice_master`

- **Row count:** 10

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Unique Constraints

| Column(s) | Status | Detail |
|---|---|---|
| `existing_practice_id` | ✅ ALREADY_EXISTS | OK |
| `practice_id_835` | ✅ ALREADY_EXISTS | OK |

#### CHECK Constraints

| Column | Status | Inferred? | Detail |
|---|---|---|---|
| `platform` | 🟢 SAFE | No | All values within allowed set. |

### `practice_timeline` *(unverified — was empty in snapshot)*

- **Row count:** 0

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `practice_id` | `practices.id` | ✅ ALREADY_EXISTS | — | unverified: table empty |
| `created_by_id` | `users.id` | ✅ ALREADY_EXISTS | — | unverified: table empty |
| `updated_by_id` | `users.id` | ✅ ALREADY_EXISTS | — | unverified: table empty |

### `communication_approaches`

- **Row count:** 15

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Unique Constraints

| Column(s) | Status | Detail |
|---|---|---|
| `approach_type` | ✅ ALREADY_EXISTS | OK |

#### CHECK Constraints

| Column | Status | Inferred? | Detail |
|---|---|---|---|
| `approach_type` | 🟢 SAFE | No | All values within allowed set. |

### `patients`

- **Row count:** 370

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Unique Constraints

| Column(s) | Status | Detail |
|---|---|---|
| `payment_portal_token` | ✅ ALREADY_EXISTS | OK |
| `practice_id`, `external_id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `communication_approach_id` | `communication_approaches.id` | ✅ ALREADY_EXISTS | — | nullable |
| `previous_communication_approach_id` | `communication_approaches.id` | ✅ ALREADY_EXISTS | — | nullable |
| `practice_id` | `practices.id` | ✅ ALREADY_EXISTS | — |  |
| `created_by_id` | `users.id` | ✅ ALREADY_EXISTS | — | nullable |
| `updated_by_id` | `users.id` | ✅ ALREADY_EXISTS | — | nullable |

#### CHECK Constraints

| Column | Status | Inferred? | Detail |
|---|---|---|---|
| `gender` | 🟢 SAFE | No | All values within allowed set. |
| `cell_line_type` | 🟢 SAFE | ⚠️ Yes | All values within allowed set. |

### `patient_concerns`

- **Row count:** 1

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `patient_id` | `patients.id` | ✅ ALREADY_EXISTS | — |  |
| `resolved_by_id` | `users.id` | ✅ ALREADY_EXISTS | — | nullable |

### `patient_language_choice_override` *(unverified — was empty in snapshot)*

- **Row count:** 0

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `patient_id` | `patients.id` | ✅ ALREADY_EXISTS | — | unverified: table empty |

### `language_preference_reports` *(unverified — was empty in snapshot)*

- **Row count:** 0

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `patient_id` | `patients.id` | ✅ ALREADY_EXISTS | — | unverified: table empty |
| `practice_id` | `practices.id` | ✅ ALREADY_EXISTS | — | unverified: table empty |
| `updated_by_id` | `users.id` | ✅ ALREADY_EXISTS | — | unverified: table empty |

### `patient_otp_state` *(unverified — was empty in snapshot)*

- **Row count:** 0

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Unique Constraints

| Column(s) | Status | Detail |
|---|---|---|
| `patient_id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `patient_id` | `patients.id` | ✅ ALREADY_EXISTS | — | unverified: table empty; unique (1:1) |

### `patient_dob_verification_lock` *(unverified — was empty in snapshot)*

- **Row count:** 0

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Unique Constraints

| Column(s) | Status | Detail |
|---|---|---|
| `subject_key` | ✅ ALREADY_EXISTS | OK |

### `incorrect_address_info` *(unverified — was empty in snapshot)*

- **Row count:** 0

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `patient_id` | `patients.id` | ✅ ALREADY_EXISTS | — | unverified: table empty; nullable |
| `practice_id` | `practices.id` | ✅ ALREADY_EXISTS | — | unverified: table empty; nullable |

### `claims`

- **Row count:** 402

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Unique Constraints

| Column(s) | Status | Detail |
|---|---|---|
| `external_id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `patient_id` | `patients.id` | ✅ ALREADY_EXISTS | — |  |
| `practice_id` | `practices.id` | ✅ ALREADY_EXISTS | — |  |

### `claim_details`

- **Row count:** 634

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `claim_id` | `claims.id` | ✅ ALREADY_EXISTS | — |  |

### `payments`

- **Row count:** 6

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Unique Constraints

| Column(s) | Status | Detail |
|---|---|---|
| `transaction_id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `patient_id` | `patients.id` | ✅ ALREADY_EXISTS | — |  |
| `created_by_id` | `users.id` | ✅ ALREADY_EXISTS | — | nullable |

#### CHECK Constraints

| Column | Status | Inferred? | Detail |
|---|---|---|---|
| `payment_status` | 🟢 SAFE | ⚠️ Yes | All values within allowed set. |
| `payment_method` | 🟢 SAFE | ⚠️ Yes | All values within allowed set. |
| `communication_channel` | 🟢 SAFE | ⚠️ Yes | All values within allowed set. |

### `claims_payments`

- **Row count:** 7

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `claim_id` | `claims.id` | ✅ ALREADY_EXISTS | — |  |
| `payment_id` | `payments.id` | ✅ ALREADY_EXISTS | — |  |

### `pending_payments`

- **Row count:** 6

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `claim_id` | `claims.id` | ✅ ALREADY_EXISTS | — | nullable |
| `patient_id` | `patients.id` | ✅ ALREADY_EXISTS | — |  |

#### CHECK Constraints

| Column | Status | Inferred? | Detail |
|---|---|---|---|
| `status` | 🟢 SAFE | ⚠️ Yes | All values within allowed set. |

### `physical_paper_statements` *(unverified — was empty in snapshot)*

- **Row count:** 0

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `patient_id` | `patients.id` | ✅ ALREADY_EXISTS | — | unverified: table empty |
| `practice_id` | `practices.id` | ✅ ALREADY_EXISTS | — | unverified: table empty |

### `physical_paper_statements_claims` *(unverified — was empty in snapshot)*

- **Row count:** 0

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Unique Constraints

| Column(s) | Status | Detail |
|---|---|---|
| `physicalpaperstatement_id`, `claims_id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `physicalpaperstatement_id` | `physical_paper_statements.id` | ✅ ALREADY_EXISTS | — | unverified: table empty |
| `claims_id` | `claims.id` | ✅ ALREADY_EXISTS | — | unverified: table empty |

### `agent_conversation`

- **Row count:** 13

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Unique Constraints

| Column(s) | Status | Detail |
|---|---|---|
| `session_id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `patient_id` | `patients.id` | ✅ ALREADY_EXISTS | — |  |
| `practice_id` | `practices.id` | ✅ ALREADY_EXISTS | — |  |
| `assigned_operator_id` | `users.id` | ✅ ALREADY_EXISTS | — | nullable |

#### CHECK Constraints

| Column | Status | Inferred? | Detail |
|---|---|---|---|
| `status` | 🟢 SAFE | ⚠️ Yes | All values within allowed set. |
| `channel` | 🟢 SAFE | ⚠️ Yes | All values within allowed set. |
| `last_message_sender_type` | 🟢 SAFE | ⚠️ Yes | All values within allowed set. |

### `conversation_messages`

- **Row count:** 81

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Unique Constraints

| Column(s) | Status | Detail |
|---|---|---|
| `message_id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `conversation_id` | `agent_conversation.id` | ✅ ALREADY_EXISTS | — |  |
| `parent_message_id` | `conversation_messages.id` | ✅ ALREADY_EXISTS | — | self-referencing; nullable |
| `assigned_operator_id` | `users.id` | ✅ ALREADY_EXISTS | — | nullable |

#### CHECK Constraints

| Column | Status | Inferred? | Detail |
|---|---|---|---|
| `sender_type` | 🟢 SAFE | No | All values within allowed set. |

### `communication_templates` *(unverified — was empty in snapshot)*

- **Row count:** 0

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

### `patient_timeline`

- **Row count:** 651

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `patient_id` | `patients.id` | ✅ ALREADY_EXISTS | — |  |
| `practice_id` | `practices.id` | ✅ ALREADY_EXISTS | — |  |

#### CHECK Constraints

| Column | Status | Inferred? | Detail |
|---|---|---|---|
| `timeline_type` | 🟢 SAFE | No | All values within allowed set. |
| `created_by` | 🟢 SAFE | No | All values within allowed set. |
| `created_by_source` | 🟢 SAFE | No | All values within allowed set. |

### `reminders_timeline`

- **Row count:** 319

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Unique Constraints

| Column(s) | Status | Detail |
|---|---|---|
| `patient_timeline_id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `patient_timeline_id` | `patient_timeline.id` | ✅ ALREADY_EXISTS | — |  |

#### CHECK Constraints

| Column | Status | Inferred? | Detail |
|---|---|---|---|
| `reminder_event_type` | 🟢 SAFE | No | All values within allowed set. |

### `other_timeline`

- **Row count:** 306

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Unique Constraints

| Column(s) | Status | Detail |
|---|---|---|
| `patient_timeline_id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `patient_timeline_id` | `patient_timeline.id` | ✅ ALREADY_EXISTS | — |  |

#### CHECK Constraints

| Column | Status | Inferred? | Detail |
|---|---|---|---|
| `other_event_type` | 🟢 SAFE | No | All values within allowed set. |

### `payment_timeline`

- **Row count:** 6

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Unique Constraints

| Column(s) | Status | Detail |
|---|---|---|
| `patient_timeline_id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `patient_timeline_id` | `patient_timeline.id` | ✅ ALREADY_EXISTS | — |  |
| `payment_id` | `payments.id` | ✅ ALREADY_EXISTS | — |  |

#### CHECK Constraints

| Column | Status | Inferred? | Detail |
|---|---|---|---|
| `payment_event_type` | 🟢 SAFE | No | All values within allowed set. |
| `payment_channel` | 🟢 SAFE | ⚠️ Yes | All values within allowed set. |
| `payment_method` | 🟢 SAFE | ⚠️ Yes | All values within allowed set. |
| `status` | 🟢 SAFE | ⚠️ Yes | All values within allowed set. |

### `pba_timeline`

- **Row count:** 17

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Unique Constraints

| Column(s) | Status | Detail |
|---|---|---|
| `patient_timeline_id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `conversation_id` | `agent_conversation.id` | ✅ ALREADY_EXISTS | — |  |
| `patient_timeline_id` | `patient_timeline.id` | ✅ ALREADY_EXISTS | — |  |

#### CHECK Constraints

| Column | Status | Inferred? | Detail |
|---|---|---|---|
| `pba_event_type` | 🟢 SAFE | No | All values within allowed set. |

### `communication_timeline`

- **Row count:** 3

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Unique Constraints

| Column(s) | Status | Detail |
|---|---|---|
| `patient_timeline_id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `new_communication_id` | `communication_approaches.id` | ✅ ALREADY_EXISTS | — |  |
| `previous_communication_id` | `communication_approaches.id` | ✅ ALREADY_EXISTS | — | nullable |
| `patient_timeline_id` | `patient_timeline.id` | ✅ ALREADY_EXISTS | — |  |

#### CHECK Constraints

| Column | Status | Inferred? | Detail |
|---|---|---|---|
| `communication_event_type` | 🟢 SAFE | No | All values within allowed set. |

### `file_histories`

- **Row count:** 12

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `practice_id` | `practices.id` | ✅ ALREADY_EXISTS | — |  |
| `created_by_id` | `users.id` | ✅ ALREADY_EXISTS | — | nullable |

#### CHECK Constraints

| Column | Status | Inferred? | Detail |
|---|---|---|---|
| `file_type` | 🟢 SAFE | No | All values within allowed set. |
| `status` | 🟢 SAFE | No | All values within allowed set. |

### `file_upload_batch` *(unverified — was empty in snapshot)*

- **Row count:** 0

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `uploaded_by_id` | `users.id` | ✅ ALREADY_EXISTS | — | unverified: table empty; nullable |

### `file_processing` *(unverified — was empty in snapshot)*

- **Row count:** 0

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `batch_id` | `file_upload_batch.id` | ✅ ALREADY_EXISTS | — | unverified: table empty |

### `failed_migration_logs` *(unverified — was empty in snapshot)*

- **Row count:** 0

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

### `edi835_practices` *(unverified — was empty in snapshot)*

- **Row count:** 0

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `practice_master_id` | `practice_master.id` | ✅ ALREADY_EXISTS | — | unverified: table empty; nullable |

### `edi835_claims` *(unverified — was empty in snapshot)*

- **Row count:** 0

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `core_claim_id` | `claims.id` | ✅ ALREADY_EXISTS | — | unverified: table empty; nullable |
| `practice_id` | `edi835_practices.id` | ✅ ALREADY_EXISTS | — | unverified: table empty; nullable |

### `edi835_services` *(unverified — was empty in snapshot)*

- **Row count:** 0

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `claim_id` | `edi835_claims.id` | ✅ ALREADY_EXISTS | — | unverified: table empty; nullable |

### `edi835_adjustments` *(unverified — was empty in snapshot)*

- **Row count:** 0

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `claim_id` | `edi835_claims.id` | ✅ ALREADY_EXISTS | — | unverified: table empty; nullable |
| `service_id` | `edi835_services.id` | ✅ ALREADY_EXISTS | — | unverified: table empty; nullable |

### `score_board_daily_data`

- **Row count:** 1,094

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Unique Constraints

| Column(s) | Status | Detail |
|---|---|---|
| `practice_id`, `date` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `practice_id` | `practices.id` | ✅ ALREADY_EXISTS | — |  |

### `bugs`

- **Row count:** 24

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `created_by_id` | `users.id` | ✅ ALREADY_EXISTS | — |  |
| `updated_by_id` | `users.id` | ✅ ALREADY_EXISTS | — | nullable |

#### CHECK Constraints

| Column | Status | Inferred? | Detail |
|---|---|---|---|
| `severity` | 🟢 SAFE | ⚠️ Yes | All values within allowed set. |
| `bug_status` | 🟢 SAFE | No | All values within allowed set. |

### `bug_attachments`

- **Row count:** 20

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Foreign Keys

| Column | References | Status | Orphans | Note |
|---|---|---|---|---|
| `bug_id` | `bugs.id` | ✅ ALREADY_EXISTS | — |  |

### `graphql_api_rate_limit_window`

- **Row count:** 78

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

#### Unique Constraints

| Column(s) | Status | Detail |
|---|---|---|
| `resolved_user_key`, `endpoint_key`, `window_start` | ✅ ALREADY_EXISTS | OK |

### `django_migrations`

- **Row count:** 22

#### Primary Key

| Column | Status | Detail |
|---|---|---|
| `id` | ✅ ALREADY_EXISTS | OK |

---

## Legend

| Symbol | Meaning |
|---|---|
| ✅ ALREADY_EXISTS | Constraint already present in database — no action needed |
| 🟢 SAFE | Safe to add — data passes all prerequisite checks |
| 🔴 BLOCKED | Cannot add — data violations found (NULLs, duplicates, orphans) |
| ⚠️ SKIPPED_INFERRED | Inferred constraint — not applied due to unverifiable definition |
| ⛔ MISSING_COLUMN / MISSING_REF_TABLE | Column or referenced table absent |
