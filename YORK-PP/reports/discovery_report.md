# UATLive Database Import Validation Report

**Generated At:** 2026-10-14 21:59:43  
**Source Directory:** `uatlive-snapshot/`  
**Execution Mode:** `DRY-RUN (Preview Only)`  
**Final Status:** **DRY-RUN COMPLETED**

---

## 1. Executive Summary

| Metric | Count |
| :--- | :--- |
| **Total Parquet Files Discovered** | **42** |
| **Total Parquet Files Processed/Imported** | **42** |
| **Failed Files** | **0** |
| **Total Logical Tables** | **42** |
| **Successfully Processed Tables** | **42** |
| **Skipped Tables (Already Existing)** | **0** |
| **Total Rows Discovered** | **4123** |
| **Total Rows Ingested to Database** | **4123** |

---

## 2. Table Ingestion & Verification Summary

| Target Schema & Table | Files | Source Rows | Dest Rows | Schema Status | Ingestion Status |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `public.agent_conversation` | 1 | 13 | N/A | Compatible | **SUCCESS** |
| `public.bug_attachments` | 1 | 20 | N/A | Compatible | **SUCCESS** |
| `public.bugs` | 1 | 24 | N/A | Compatible | **SUCCESS** |
| `public.claim_details` | 1 | 634 | N/A | Compatible | **SUCCESS** |
| `public.claims` | 1 | 402 | N/A | Compatible | **SUCCESS** |
| `public.claims_payments` | 1 | 7 | N/A | Compatible | **SUCCESS** |
| `public.communication_approaches` | 1 | 15 | N/A | Compatible | **SUCCESS** |
| `public.communication_templates` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.communication_timeline` | 1 | 3 | N/A | Compatible | **SUCCESS** |
| `public.conversation_messages` | 1 | 81 | N/A | Compatible | **SUCCESS** |
| `public.django_migrations` | 1 | 22 | N/A | Compatible | **SUCCESS** |
| `public.edi835_adjustments` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.edi835_claims` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.edi835_practices` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.edi835_services` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.failed_migration_logs` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.file_histories` | 1 | 12 | N/A | Compatible | **SUCCESS** |
| `public.file_processing` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.file_upload_batch` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.graphql_api_rate_limit_window` | 1 | 78 | N/A | Compatible | **SUCCESS** |
| `public.incorrect_address_info` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.language_preference_reports` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.other_timeline` | 1 | 306 | N/A | Compatible | **SUCCESS** |
| `public.patient_concerns` | 1 | 1 | N/A | Compatible | **SUCCESS** |
| `public.patient_dob_verification_lock` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.patient_language_choice_override` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.patient_otp_state` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.patient_timeline` | 1 | 651 | N/A | Compatible | **SUCCESS** |
| `public.patients` | 1 | 370 | N/A | Compatible | **SUCCESS** |
| `public.payment_timeline` | 1 | 6 | N/A | Compatible | **SUCCESS** |
| `public.payments` | 1 | 6 | N/A | Compatible | **SUCCESS** |
| `public.pba_timeline` | 1 | 17 | N/A | Compatible | **SUCCESS** |
| `public.pending_payments` | 1 | 6 | N/A | Compatible | **SUCCESS** |
| `public.physical_paper_statements` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.physical_paper_statements_claims` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.practice_master` | 1 | 10 | N/A | Compatible | **SUCCESS** |
| `public.practice_timeline` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.practices` | 1 | 10 | N/A | Compatible | **SUCCESS** |
| `public.reminders_timeline` | 1 | 319 | N/A | Compatible | **SUCCESS** |
| `public.score_board_daily_data` | 1 | 1094 | N/A | Compatible | **SUCCESS** |
| `public.users` | 1 | 11 | N/A | Compatible | **SUCCESS** |
| `public.users_practices` | 1 | 5 | N/A | Compatible | **SUCCESS** |

---

## 3. Schema & Constraint Architecture Analysis

> [!NOTE]
> **Data Reconstruction Architecture:**
> Parquet snapshot files store serialized columnar records and basic Spark SQL data types, but do not contain original relational constraints.
> Therefore:
> 1. Compatible PostgreSQL types (`BIGINT`, `INTEGER`, `SMALLINT`, `TEXT`, `BOOLEAN`, `TIMESTAMP`) have been reconstructed.
> 2. No primary keys, foreign keys, unique constraints, check constraints, or sequences were invented or artificially assumed.
> 3. Referential integrity is intentionally not enforced at the database layer during this preparation phase, accurately reflecting the source snapshot state.
> 4. To recreate full foreign-key relationships in future phases, the original Django migration DDLs or application metadata (found in `public.django_migrations`) can be referenced.

---

## 4. Discovered Table Details & Inferred Column Data Types

### `public.agent_conversation`

- **Files:** 1 (part-00000-6d232aa3-b362-4f1e-86cc-6329c780f75c-c000.gz.parquet)
- **Row Count:** 13
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `session_id` | `string` | `TEXT` |
| `phone_number` | `string` | `TEXT` |
| `status` | `string` | `TEXT` |
| `channel` | `string` | `TEXT` |
| `is_ready_to_assign` | `bool` | `BOOLEAN` |
| `latest_ai_summary` | `string` | `TEXT` |
| `last_message_at` | `string` | `TEXT` |
| `messages_count` | `int32` | `INTEGER` |
| `close_comments` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `updated_at` | `string` | `TEXT` |
| `resolved_at` | `string` | `TEXT` |
| `patient_id` | `int32` | `INTEGER` |
| `practice_id` | `int32` | `INTEGER` |
| `assigned_operator_id` | `int32` | `INTEGER` |
| `closed_at` | `string` | `TEXT` |
| `last_message` | `string` | `TEXT` |
| `last_message_sender_type` | `string` | `TEXT` |
| `latest_ai_summary_updated_at` | `string` | `TEXT` |
| `resolved_comments` | `string` | `TEXT` |
| `short_web_app_link` | `string` | `TEXT` |
| `sms_to_chat_at` | `string` | `TEXT` |
| `short_web_app_link_email` | `string` | `TEXT` |
| `short_web_app_link_sms` | `string` | `TEXT` |

### `public.bug_attachments`

- **Files:** 1 (part-00000-96679266-35fb-44d8-b8e3-48ab6c64758a-c000.gz.parquet)
- **Row Count:** 20
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `attachment_uri` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `bug_id` | `int32` | `INTEGER` |

### `public.bugs`

- **Files:** 1 (part-00000-a5d38b65-c3d2-4ee6-8a07-d568cb3b2060-c000.gz.parquet)
- **Row Count:** 24
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `title` | `string` | `TEXT` |
| `description` | `string` | `TEXT` |
| `severity` | `string` | `TEXT` |
| `bug_status` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `updated_at` | `string` | `TEXT` |
| `created_by_id` | `int32` | `INTEGER` |
| `updated_by_id` | `int32` | `INTEGER` |

### `public.claim_details`

- **Files:** 1 (part-00000-22dcbc74-8417-4bc9-a045-de6afc00f107-c000.gz.parquet)
- **Row Count:** 634
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `description` | `string` | `TEXT` |
| `date_of_service` | `string` | `TEXT` |
| `due` | `string` | `TEXT` |
| `fee` | `string` | `TEXT` |
| `insurance` | `string` | `TEXT` |
| `network_discount` | `string` | `TEXT` |
| `paid` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `updated_at` | `string` | `TEXT` |
| `is_latest` | `bool` | `BOOLEAN` |
| `claim_id` | `int32` | `INTEGER` |

### `public.claims`

- **Files:** 1 (part-00000-5b9f4aef-1b31-4c60-a2da-a37b392b28c6-c000.gz.parquet)
- **Row Count:** 402
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `external_id` | `string` | `TEXT` |
| `patient_full_name` | `string` | `TEXT` |
| `date_of_service` | `string` | `TEXT` |
| `total_due` | `string` | `TEXT` |
| `total_fee` | `string` | `TEXT` |
| `total_paid` | `string` | `TEXT` |
| `total_manual_paid` | `string` | `TEXT` |
| `total_network_discount` | `string` | `TEXT` |
| `total_insurance` | `string` | `TEXT` |
| `total_resolved_amount` | `string` | `TEXT` |
| `provider_name` | `string` | `TEXT` |
| `location` | `string` | `TEXT` |
| `is_resolved_as_not_present` | `bool` | `BOOLEAN` |
| `resolved_at` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `updated_at` | `string` | `TEXT` |
| `patient_id` | `int32` | `INTEGER` |
| `practice_id` | `int32` | `INTEGER` |
| `statement_total_paid` | `string` | `TEXT` |
| `patient_external_id` | `string` | `TEXT` |

### `public.claims_payments`

- **Files:** 1 (part-00000-806428b4-7391-4eb1-bc7c-972ded2e72a1-c000.gz.parquet)
- **Row Count:** 7
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `amount` | `string` | `TEXT` |
| `claim_id` | `int32` | `INTEGER` |
| `payment_id` | `int32` | `INTEGER` |

### `public.communication_approaches`

- **Files:** 1 (part-00000-7c3e5fa5-3cfe-4561-b8c6-4927881724ea-c000.gz.parquet)
- **Row Count:** 15
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `approach_type` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `updated_at` | `string` | `TEXT` |

### `public.communication_templates`

- **Files:** 1 (part-00000-ca9c431a-10f5-4cc2-884a-5bcd888af826-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int64` | `BIGINT` |
| `template_name` | `string` | `TEXT` |
| `channel` | `string` | `TEXT` |
| `language` | `string` | `TEXT` |
| `content` | `string` | `TEXT` |
| `source` | `string` | `TEXT` |
| `variant` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `updated_at` | `string` | `TEXT` |

### `public.communication_timeline`

- **Files:** 1 (part-00000-ad2474a2-4256-4b72-93d6-5aad55689392-c000.gz.parquet)
- **Row Count:** 3
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `communication_event_type` | `string` | `TEXT` |
| `date_of_service` | `string` | `TEXT` |
| `new_communication_id` | `int32` | `INTEGER` |
| `previous_communication_id` | `int32` | `INTEGER` |
| `patient_timeline_id` | `int32` | `INTEGER` |

### `public.conversation_messages`

- **Files:** 1 (part-00000-876895b0-1664-42f7-b399-199f9620682a-c000.gz.parquet)
- **Row Count:** 81
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `sender_type` | `string` | `TEXT` |
| `message` | `string` | `TEXT` |
| `message_id` | `string` | `TEXT` |
| `sent_at` | `string` | `TEXT` |
| `read_at` | `string` | `TEXT` |
| `conversation_id` | `int32` | `INTEGER` |
| `parent_message_id` | `int32` | `INTEGER` |
| `assigned_operator_id` | `int32` | `INTEGER` |
| `email_provider_message_id` | `string` | `TEXT` |
| `sms_provider_message_id` | `string` | `TEXT` |

### `public.django_migrations`

- **Files:** 1 (part-00000-c691e86e-7e4a-44fb-9443-d5d9f7d1f2ee-c000.gz.parquet)
- **Row Count:** 22
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `app` | `string` | `TEXT` |
| `name` | `string` | `TEXT` |
| `applied` | `string` | `TEXT` |

### `public.edi835_adjustments`

- **Files:** 1 (part-00000-365c702d-e881-43f4-8d52-47baf7576e22-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `identifier` | `string` | `TEXT` |
| `group_code` | `string` | `TEXT` |
| `group_code_description` | `string` | `TEXT` |
| `reason_code` | `string` | `TEXT` |
| `reason_code_description` | `string` | `TEXT` |
| `amount` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `updated_at` | `string` | `TEXT` |
| `claim_id` | `int32` | `INTEGER` |
| `service_id` | `int32` | `INTEGER` |

### `public.edi835_claims`

- **Files:** 1 (part-00000-c312d0db-1dfc-4f71-a096-544b83657827-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `claim_id` | `string` | `TEXT` |
| `claim_status_code` | `string` | `TEXT` |
| `description` | `string` | `TEXT` |
| `payer_classification` | `string` | `TEXT` |
| `was_forwarded` | `bool` | `BOOLEAN` |
| `claim_type` | `string` | `TEXT` |
| `icn` | `string` | `TEXT` |
| `total_charge_amount` | `string` | `TEXT` |
| `total_allowed_amount` | `string` | `TEXT` |
| `total_paid_amount` | `string` | `TEXT` |
| `total_balance` | `string` | `TEXT` |
| `payment_effective_date` | `string` | `TEXT` |
| `claim_statement_period_start` | `string` | `TEXT` |
| `claim_statement_period_end` | `string` | `TEXT` |
| `patient_first_name` | `string` | `TEXT` |
| `patient_last_name` | `string` | `TEXT` |
| `patient_icq` | `string` | `TEXT` |
| `patient_ic` | `string` | `TEXT` |
| `render_provider_first_name` | `string` | `TEXT` |
| `render_provider_last_name` | `string` | `TEXT` |
| `render_preovider_icq` | `string` | `TEXT` |
| `render_provider_ic` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `updated_at` | `string` | `TEXT` |
| `core_claim_id` | `int32` | `INTEGER` |
| `practice_id` | `int32` | `INTEGER` |

### `public.edi835_practices`

- **Files:** 1 (part-00000-62601045-04d8-4e27-955d-f9277e783870-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `reference_qualifier` | `string` | `TEXT` |
| `reference_value` | `string` | `TEXT` |
| `name` | `string` | `TEXT` |
| `identifier` | `string` | `TEXT` |
| `identification_code_qualifier` | `string` | `TEXT` |
| `identification_code` | `string` | `TEXT` |
| `address_line_1` | `string` | `TEXT` |
| `address_line_2` | `string` | `TEXT` |
| `city` | `string` | `TEXT` |
| `state` | `string` | `TEXT` |
| `zip_code` | `string` | `TEXT` |
| `country` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `updated_at` | `string` | `TEXT` |
| `practice_id` | `string` | `TEXT` |
| `practice_master_id` | `int32` | `INTEGER` |

### `public.edi835_services`

- **Files:** 1 (part-00000-2e77df1e-acb5-447e-b79a-ef707546245a-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `qualifier` | `string` | `TEXT` |
| `service_code` | `string` | `TEXT` |
| `lx_counter` | `string` | `TEXT` |
| `service_date` | `string` | `TEXT` |
| `service_period_start` | `string` | `TEXT` |
| `service_period_end` | `string` | `TEXT` |
| `service_allowed_amount` | `string` | `TEXT` |
| `service_charge_amount` | `string` | `TEXT` |
| `service_paid_amount` | `string` | `TEXT` |
| `service_balance` | `string` | `TEXT` |
| `service_allowed_units` | `string` | `TEXT` |
| `service_billed_units` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `updated_at` | `string` | `TEXT` |
| `claim_id` | `int32` | `INTEGER` |
| `modifier` | `string` | `TEXT` |

### `public.failed_migration_logs`

- **Files:** 1 (part-00000-10ba8c43-b38c-4295-a19e-dbd3d5ed654c-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `migration_name` | `string` | `TEXT` |
| `table_name` | `string` | `TEXT` |
| `practice` | `string` | `TEXT` |
| `patient` | `string` | `TEXT` |
| `raw_data` | `string` | `TEXT` |
| `error_message` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |

### `public.file_histories`

- **Files:** 1 (part-00000-48610375-c3ff-4d2a-ba99-e4878e48b70e-c000.gz.parquet)
- **Row Count:** 12
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `active_patient_count` | `int32` | `INTEGER` |
| `file_name` | `string` | `TEXT` |
| `file_type` | `string` | `TEXT` |
| `patient_count` | `int32` | `INTEGER` |
| `status` | `string` | `TEXT` |
| `reason` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `updated_at` | `string` | `TEXT` |
| `practice_id` | `int32` | `INTEGER` |
| `created_by_id` | `int32` | `INTEGER` |

### `public.file_processing`

- **Files:** 1 (part-00000-e1536a31-1822-4b93-a540-f3a75dd6b787-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `file_name` | `string` | `TEXT` |
| `status` | `string` | `TEXT` |
| `failure_reason` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `updated_at` | `string` | `TEXT` |
| `batch_id` | `int32` | `INTEGER` |

### `public.file_upload_batch`

- **Files:** 1 (part-00000-67c44532-ee4f-4548-b12f-37894b745b3d-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `created_at` | `string` | `TEXT` |
| `updated_at` | `string` | `TEXT` |
| `total_count` | `int32` | `INTEGER` |
| `success_count` | `int32` | `INTEGER` |
| `failed_count` | `int32` | `INTEGER` |
| `uploaded_by_id` | `int32` | `INTEGER` |

### `public.graphql_api_rate_limit_window`

- **Files:** 1 (part-00000-8c64a864-67a8-41df-ba3a-0f2f9e3840bd-c000.gz.parquet)
- **Row Count:** 78
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `resolved_user_key` | `string` | `TEXT` |
| `endpoint_key` | `string` | `TEXT` |
| `window_start` | `string` | `TEXT` |
| `count` | `int32` | `INTEGER` |

### `public.incorrect_address_info`

- **Files:** 1 (part-00000-5ed1ab11-b4c9-4655-88f9-31197e314584-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `source` | `string` | `TEXT` |
| `address1` | `string` | `TEXT` |
| `address2` | `string` | `TEXT` |
| `city` | `string` | `TEXT` |
| `state` | `string` | `TEXT` |
| `zip_code` | `string` | `TEXT` |
| `lob_status` | `string` | `TEXT` |
| `lob_deliverability` | `string` | `TEXT` |
| `lob_response` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `patient_id` | `int32` | `INTEGER` |
| `practice_id` | `int32` | `INTEGER` |

### `public.language_preference_reports`

- **Files:** 1 (part-00000-713f81e7-4de1-4491-88a4-fa8d2075774f-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `demographic_language` | `string` | `TEXT` |
| `selected_language` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `updated_at` | `string` | `TEXT` |
| `patient_id` | `int32` | `INTEGER` |
| `practice_id` | `int32` | `INTEGER` |
| `updated_by_id` | `int32` | `INTEGER` |

### `public.other_timeline`

- **Files:** 1 (part-00000-22674c10-9086-4846-833d-766c5705d09d-c000.gz.parquet)
- **Row Count:** 306
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `other_event_type` | `string` | `TEXT` |
| `date_of_service` | `string` | `TEXT` |
| `due_amount` | `string` | `TEXT` |
| `message` | `string` | `TEXT` |
| `patient_timeline_id` | `int32` | `INTEGER` |

### `public.patient_concerns`

- **Files:** 1 (part-00000-055e954c-1623-4489-8514-e251ea8b1fa4-c000.gz.parquet)
- **Row Count:** 1
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `concern_description` | `string` | `TEXT` |
| `is_resolved` | `bool` | `BOOLEAN` |
| `payment_channel` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `updated_at` | `string` | `TEXT` |
| `patient_id` | `int32` | `INTEGER` |
| `resolved_by_id` | `int32` | `INTEGER` |

### `public.patient_dob_verification_lock`

- **Files:** 1 (part-00000-e3e22f19-7cf4-4189-bbe8-8938c4b604d4-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `subject_key` | `string` | `TEXT` |
| `failure_timestamps` | `string` | `TEXT` |
| `locked_until` | `string` | `TEXT` |

### `public.patient_language_choice_override`

- **Files:** 1 (part-00000-9346bb0f-5849-4219-a608-f09eb97c7a8c-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `preferred_language_at_choice` | `string` | `TEXT` |
| `chosen_language` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `patient_id` | `int32` | `INTEGER` |

### `public.patient_otp_state`

- **Files:** 1 (part-00000-6857a91a-f5ff-4a19-b8a3-2bfa4388d384-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `otp_channel` | `string` | `TEXT` |
| `otp_hash` | `string` | `TEXT` |
| `otp_source` | `string` | `TEXT` |
| `otp_generated_at` | `string` | `TEXT` |
| `otp_expires_at` | `string` | `TEXT` |
| `first_otp_generated_at` | `string` | `TEXT` |
| `resend_count` | `int32` | `INTEGER` |
| `wrong_attempt_count` | `int32` | `INTEGER` |
| `locked_until` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `updated_at` | `string` | `TEXT` |
| `patient_id` | `int32` | `INTEGER` |

### `public.patient_timeline`

- **Files:** 1 (part-00000-38f32c9d-3c52-4ae2-a5ed-a1b07918dd5a-c000.gz.parquet)
- **Row Count:** 651
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `timeline_type` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `updated_at` | `string` | `TEXT` |
| `patient_id` | `int32` | `INTEGER` |
| `practice_id` | `int32` | `INTEGER` |
| `created_by` | `string` | `TEXT` |
| `created_by_id` | `int32` | `INTEGER` |
| `created_by_name` | `string` | `TEXT` |
| `created_by_source` | `string` | `TEXT` |

### `public.patients`

- **Files:** 1 (part-00000-c0ee43c4-c092-4714-b505-53905f6c0c9a-c000.gz.parquet)
- **Row Count:** 370
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `external_id` | `string` | `TEXT` |
| `first_name` | `string` | `TEXT` |
| `middle_name` | `string` | `TEXT` |
| `last_name` | `string` | `TEXT` |
| `full_name` | `string` | `TEXT` |
| `gender` | `string` | `TEXT` |
| `phone_number` | `string` | `TEXT` |
| `email_address` | `string` | `TEXT` |
| `dob` | `string` | `TEXT` |
| `address1` | `string` | `TEXT` |
| `address2` | `string` | `TEXT` |
| `city` | `string` | `TEXT` |
| `state` | `string` | `TEXT` |
| `zip_code` | `string` | `TEXT` |
| `email_opt_out_at` | `string` | `TEXT` |
| `sms_opt_out_at` | `string` | `TEXT` |
| `call_opt_out_at` | `string` | `TEXT` |
| `paper_opt_in_at` | `string` | `TEXT` |
| `terms_accepted_at` | `string` | `TEXT` |
| `cell_line_type` | `string` | `TEXT` |
| `short_url_email` | `string` | `TEXT` |
| `short_url_sms` | `string` | `TEXT` |
| `short_url_paper` | `string` | `TEXT` |
| `stripe_customer_id` | `string` | `TEXT` |
| `prediction` | `string` | `TEXT` |
| `state_machine_arn` | `string` | `TEXT` |
| `arn_count` | `int32` | `INTEGER` |
| `address_updated_at` | `string` | `TEXT` |
| `first_outreach_date` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `updated_at` | `string` | `TEXT` |
| `communication_approach_id` | `int32` | `INTEGER` |
| `previous_communication_approach_id` | `int32` | `INTEGER` |
| `practice_id` | `int32` | `INTEGER` |
| `created_by_id` | `int32` | `INTEGER` |
| `updated_by_id` | `int32` | `INTEGER` |
| `preferred_language` | `string` | `TEXT` |
| `payment_portal_token` | `string` | `TEXT` |
| `last_paper_statement_sent_at` | `string` | `TEXT` |
| `paper_address_verification_status` | `string` | `TEXT` |
| `paper_address_verified_at` | `string` | `TEXT` |

### `public.payment_timeline`

- **Files:** 1 (part-00000-20228f75-1854-4ef4-9e9d-e85c2839f4f7-c000.gz.parquet)
- **Row Count:** 6
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `payment_amount` | `string` | `TEXT` |
| `payment_channel` | `string` | `TEXT` |
| `payment_at` | `string` | `TEXT` |
| `payment_method` | `string` | `TEXT` |
| `payment_transaction_id` | `string` | `TEXT` |
| `payment_event_type` | `string` | `TEXT` |
| `paid_amount` | `string` | `TEXT` |
| `due_amount` | `string` | `TEXT` |
| `payment_invoice_url` | `string` | `TEXT` |
| `status` | `string` | `TEXT` |
| `date_of_service` | `string` | `TEXT` |
| `claims_snapshot` | `string` | `TEXT` |
| `patient_timeline_id` | `int32` | `INTEGER` |
| `payment_id` | `int32` | `INTEGER` |

### `public.payments`

- **Files:** 1 (part-00000-22dc7794-392a-4d96-af5d-7a0d5b4fdf13-c000.gz.parquet)
- **Row Count:** 6
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `transaction_id` | `string` | `TEXT` |
| `metadata` | `string` | `TEXT` |
| `payment_status` | `string` | `TEXT` |
| `payment_amount` | `string` | `TEXT` |
| `payment_invoice_uri` | `string` | `TEXT` |
| `communication_channel` | `string` | `TEXT` |
| `remaining_amount` | `string` | `TEXT` |
| `payment_method` | `string` | `TEXT` |
| `external_transaction_at` | `string` | `TEXT` |
| `first_outreach_date` | `string` | `TEXT` |
| `old_patient_due` | `string` | `TEXT` |
| `old_patient_insurance` | `string` | `TEXT` |
| `old_patient_network_discount` | `string` | `TEXT` |
| `old_patient_paid` | `string` | `TEXT` |
| `old_patient_fee` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `updated_at` | `string` | `TEXT` |
| `patient_id` | `int32` | `INTEGER` |
| `created_by_id` | `int32` | `INTEGER` |

### `public.pba_timeline`

- **Files:** 1 (part-00000-14c2ba02-0624-4210-acaf-3b5093b6e0bf-c000.gz.parquet)
- **Row Count:** 17
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `pba_event_type` | `string` | `TEXT` |
| `message` | `string` | `TEXT` |
| `link` | `string` | `TEXT` |
| `conversation_id` | `int32` | `INTEGER` |
| `patient_timeline_id` | `int32` | `INTEGER` |

### `public.pending_payments`

- **Files:** 1 (part-00000-f3b3fefc-d454-49cd-8ea5-b2440e1d463d-c000.gz.parquet)
- **Row Count:** 6
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `transaction_id` | `string` | `TEXT` |
| `payment_intent_id` | `string` | `TEXT` |
| `amount` | `string` | `TEXT` |
| `status` | `string` | `TEXT` |
| `metadata` | `string` | `TEXT` |
| `expires_at` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `updated_at` | `string` | `TEXT` |
| `claim_id` | `int32` | `INTEGER` |
| `patient_id` | `int32` | `INTEGER` |

### `public.physical_paper_statements`

- **Files:** 1 (part-00000-38df33a1-3fb3-496a-a202-19d8b9fdc4b7-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `statement_date` | `string` | `TEXT` |
| `status` | `string` | `TEXT` |
| `lob_letter_id` | `string` | `TEXT` |
| `lob_metadata` | `string` | `TEXT` |
| `last_lob_event_type` | `string` | `TEXT` |
| `pdf_url` | `string` | `TEXT` |
| `error_message` | `string` | `TEXT` |
| `reason` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `updated_at` | `string` | `TEXT` |
| `patient_id` | `int32` | `INTEGER` |
| `practice_id` | `int32` | `INTEGER` |

### `public.physical_paper_statements_claims`

- **Files:** 1 (part-00000-a2dedd50-ce8b-46ea-8e91-fce787d04aa9-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `physicalpaperstatement_id` | `int32` | `INTEGER` |
| `claims_id` | `int32` | `INTEGER` |

### `public.practice_master`

- **Files:** 1 (part-00000-120982e4-f271-4f82-a9da-8044cdff7e21-c000.gz.parquet)
- **Row Count:** 10
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `practice_name` | `string` | `TEXT` |
| `platform` | `string` | `TEXT` |
| `existing_city` | `string` | `TEXT` |
| `existing_practice_id` | `string` | `TEXT` |
| `location_835` | `string` | `TEXT` |
| `practice_id_835` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `updated_at` | `string` | `TEXT` |

### `public.practice_timeline`

- **Files:** 1 (part-00000-f21202c4-7074-4285-abe8-028e5a52fc56-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `status` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `updated_at` | `string` | `TEXT` |
| `practice_id` | `int32` | `INTEGER` |
| `created_by_id` | `int32` | `INTEGER` |
| `updated_by_id` | `int32` | `INTEGER` |

### `public.practices`

- **Files:** 1 (part-00000-bfc8eb10-49b7-454d-9dde-55fd62e686be-c000.gz.parquet)
- **Row Count:** 10
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `external_id` | `string` | `TEXT` |
| `platform` | `string` | `TEXT` |
| `name` | `string` | `TEXT` |
| `primary_logo_uri` | `string` | `TEXT` |
| `email_address` | `string` | `TEXT` |
| `address_1` | `string` | `TEXT` |
| `address_2` | `string` | `TEXT` |
| `city` | `string` | `TEXT` |
| `state` | `string` | `TEXT` |
| `zip_code` | `string` | `TEXT` |
| `billing_phone_number` | `string` | `TEXT` |
| `primary_color_hex` | `string` | `TEXT` |
| `secondary_color_hex` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `timezone` | `string` | `TEXT` |
| `archival_date` | `string` | `TEXT` |
| `resume_date` | `string` | `TEXT` |
| `work_start_time` | `string` | `TEXT` |
| `work_end_time` | `string` | `TEXT` |
| `updated_at` | `string` | `TEXT` |
| `created_by_id` | `int32` | `INTEGER` |
| `updated_by_id` | `int32` | `INTEGER` |
| `location` | `string` | `TEXT` |
| `min_date_of_service` | `string` | `TEXT` |
| `paper_statement_day_of_month` | `int16` | `SMALLINT` |
| `paper_statement_schedule_type` | `string` | `TEXT` |
| `paper_statement_week_ordinal` | `string` | `TEXT` |
| `paper_statement_weekday` | `string` | `TEXT` |
| `clinic_address_1` | `string` | `TEXT` |
| `clinic_address_2` | `string` | `TEXT` |
| `clinic_city` | `string` | `TEXT` |
| `clinic_state` | `string` | `TEXT` |
| `clinic_zip_code` | `string` | `TEXT` |
| `paper_statement_due_by_days` | `int16` | `SMALLINT` |

### `public.reminders_timeline`

- **Files:** 1 (part-00000-72a13dbd-284c-4bf0-9599-7fbcb16fdd86-c000.gz.parquet)
- **Row Count:** 319
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `reminder_date` | `string` | `TEXT` |
| `reminder_event_type` | `string` | `TEXT` |
| `date_of_service` | `string` | `TEXT` |
| `due_amount` | `string` | `TEXT` |
| `message` | `string` | `TEXT` |
| `patient_timeline_id` | `int32` | `INTEGER` |

### `public.score_board_daily_data`

- **Files:** 1 (part-00000-3274a7c6-915f-4c4a-9a8f-9b31e110b0e9-c000.gz.parquet)
- **Row Count:** 1094
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `active_patient_count` | `int32` | `INTEGER` |
| `sms_count` | `int32` | `INTEGER` |
| `call_count` | `int32` | `INTEGER` |
| `email_count` | `int32` | `INTEGER` |
| `payment_velocity_count` | `string` | `TEXT` |
| `date` | `string` | `TEXT` |
| `created_at` | `string` | `TEXT` |
| `updated_at` | `string` | `TEXT` |
| `practice_id` | `int32` | `INTEGER` |

### `public.users`

- **Files:** 1 (part-00000-bb8ebdce-02ad-4f26-917c-2a473eb6d347-c000.gz.parquet)
- **Row Count:** 11
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `cognito_sub_id` | `string` | `TEXT` |
| `first_name` | `string` | `TEXT` |
| `last_name` | `string` | `TEXT` |
| `profile_picture` | `string` | `TEXT` |
| `full_name` | `string` | `TEXT` |
| `email` | `string` | `TEXT` |
| `role` | `string` | `TEXT` |
| `is_available` | `bool` | `BOOLEAN` |
| `enabled` | `bool` | `BOOLEAN` |
| `created_at` | `string` | `TEXT` |
| `updated_at` | `string` | `TEXT` |

### `public.users_practices`

- **Files:** 1 (part-00000-8a183834-5c16-4b2a-8bfa-05975f031a01-c000.gz.parquet)
- **Row Count:** 5
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `users_id` | `int32` | `INTEGER` |
| `practices_id` | `int32` | `INTEGER` |

