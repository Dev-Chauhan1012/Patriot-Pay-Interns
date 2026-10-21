# UATLive Database Import Validation Report

**Generated At:** 2026-10-21 16:05:27  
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
| `public.communication_approaches` | 1 | 15 | N/A | Compatible | **SUCCESS** |
| `public.communication_templates` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.django_migrations` | 1 | 22 | N/A | Compatible | **SUCCESS** |
| `public.failed_migration_logs` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.graphql_api_rate_limit_window` | 1 | 78 | N/A | Compatible | **SUCCESS** |
| `public.patient_dob_verification_lock` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.practice_master` | 1 | 10 | N/A | Compatible | **SUCCESS** |
| `public.users` | 1 | 11 | N/A | Compatible | **SUCCESS** |
| `public.edi835_practices` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.bugs` | 1 | 24 | N/A | Compatible | **SUCCESS** |
| `public.file_upload_batch` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.practices` | 1 | 10 | N/A | Compatible | **SUCCESS** |
| `public.bug_attachments` | 1 | 20 | N/A | Compatible | **SUCCESS** |
| `public.file_processing` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.file_histories` | 1 | 12 | N/A | Compatible | **SUCCESS** |
| `public.patients` | 1 | 370 | N/A | Compatible | **SUCCESS** |
| `public.practice_timeline` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.score_board_daily_data` | 1 | 1094 | N/A | Compatible | **SUCCESS** |
| `public.users_practices` | 1 | 5 | N/A | Compatible | **SUCCESS** |
| `public.agent_conversation` | 1 | 13 | N/A | Compatible | **SUCCESS** |
| `public.claims` | 1 | 402 | N/A | Compatible | **SUCCESS** |
| `public.incorrect_address_info` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.language_preference_reports` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.patient_concerns` | 1 | 1 | N/A | Compatible | **SUCCESS** |
| `public.patient_language_choice_override` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.patient_otp_state` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.patient_timeline` | 1 | 651 | N/A | Compatible | **SUCCESS** |
| `public.payments` | 1 | 6 | N/A | Compatible | **SUCCESS** |
| `public.physical_paper_statements` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.conversation_messages` | 1 | 81 | N/A | Compatible | **SUCCESS** |
| `public.claim_details` | 1 | 634 | N/A | Compatible | **SUCCESS** |
| `public.edi835_claims` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.pending_payments` | 1 | 6 | N/A | Compatible | **SUCCESS** |
| `public.communication_timeline` | 1 | 3 | N/A | Compatible | **SUCCESS** |
| `public.other_timeline` | 1 | 306 | N/A | Compatible | **SUCCESS** |
| `public.pba_timeline` | 1 | 17 | N/A | Compatible | **SUCCESS** |
| `public.reminders_timeline` | 1 | 319 | N/A | Compatible | **SUCCESS** |
| `public.claims_payments` | 1 | 7 | N/A | Compatible | **SUCCESS** |
| `public.payment_timeline` | 1 | 6 | N/A | Compatible | **SUCCESS** |
| `public.physical_paper_statements_claims` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.edi835_services` | 1 | 0 | N/A | Compatible | **SUCCESS** |
| `public.edi835_adjustments` | 1 | 0 | N/A | Compatible | **SUCCESS** |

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

### `public.communication_approaches`

- **Files:** 1 (part-00000-7c3e5fa5-3cfe-4561-b8c6-4927881724ea-c000.gz.parquet)
- **Row Count:** 15
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `approach_type` | `string` | `VARCHAR` |
| `created_at` | `string` | `TIMESTAMP` |
| `updated_at` | `string` | `TIMESTAMP` |

### `public.communication_templates`

- **Files:** 1 (part-00000-ca9c431a-10f5-4cc2-884a-5bcd888af826-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int64` | `BIGINT` |
| `template_name` | `string` | `VARCHAR` |
| `channel` | `string` | `VARCHAR` |
| `language` | `string` | `VARCHAR` |
| `content` | `string` | `TEXT` |
| `source` | `string` | `VARCHAR` |
| `variant` | `string` | `VARCHAR` |
| `created_at` | `string` | `TIMESTAMP` |
| `updated_at` | `string` | `TIMESTAMP` |

### `public.django_migrations`

- **Files:** 1 (part-00000-c691e86e-7e4a-44fb-9443-d5d9f7d1f2ee-c000.gz.parquet)
- **Row Count:** 22
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `app` | `string` | `VARCHAR` |
| `name` | `string` | `VARCHAR` |
| `applied` | `string` | `TIMESTAMP` |

### `public.failed_migration_logs`

- **Files:** 1 (part-00000-10ba8c43-b38c-4295-a19e-dbd3d5ed654c-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `migration_name` | `string` | `VARCHAR` |
| `table_name` | `string` | `VARCHAR` |
| `practice` | `string` | `VARCHAR` |
| `patient` | `string` | `VARCHAR` |
| `raw_data` | `string` | `TEXT` |
| `error_message` | `string` | `TEXT` |
| `created_at` | `string` | `TIMESTAMP` |

### `public.graphql_api_rate_limit_window`

- **Files:** 1 (part-00000-8c64a864-67a8-41df-ba3a-0f2f9e3840bd-c000.gz.parquet)
- **Row Count:** 78
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `resolved_user_key` | `string` | `VARCHAR` |
| `endpoint_key` | `string` | `VARCHAR` |
| `window_start` | `string` | `TIMESTAMP` |
| `count` | `int32` | `INTEGER` |

### `public.patient_dob_verification_lock`

- **Files:** 1 (part-00000-e3e22f19-7cf4-4189-bbe8-8938c4b604d4-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `subject_key` | `string` | `VARCHAR` |
| `failure_timestamps` | `string` | `JSON` |
| `locked_until` | `string` | `TIMESTAMP` |

### `public.practice_master`

- **Files:** 1 (part-00000-120982e4-f271-4f82-a9da-8044cdff7e21-c000.gz.parquet)
- **Row Count:** 10
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `practice_name` | `string` | `VARCHAR` |
| `platform` | `string` | `VARCHAR` |
| `existing_city` | `string` | `VARCHAR` |
| `existing_practice_id` | `string` | `VARCHAR` |
| `location_835` | `string` | `VARCHAR` |
| `practice_id_835` | `string` | `VARCHAR` |
| `created_at` | `string` | `TIMESTAMP` |
| `updated_at` | `string` | `TIMESTAMP` |

### `public.users`

- **Files:** 1 (part-00000-bb8ebdce-02ad-4f26-917c-2a473eb6d347-c000.gz.parquet)
- **Row Count:** 11
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `cognito_sub_id` | `string` | `VARCHAR` |
| `first_name` | `string` | `VARCHAR` |
| `last_name` | `string` | `VARCHAR` |
| `profile_picture` | `string` | `VARCHAR` |
| `full_name` | `string` | `VARCHAR` |
| `email` | `string` | `VARCHAR` |
| `role` | `string` | `VARCHAR` |
| `is_available` | `bool` | `BOOLEAN` |
| `enabled` | `bool` | `BOOLEAN` |
| `created_at` | `string` | `TIMESTAMP` |
| `updated_at` | `string` | `TIMESTAMP` |

### `public.edi835_practices`

- **Files:** 1 (part-00000-62601045-04d8-4e27-955d-f9277e783870-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `reference_qualifier` | `string` | `VARCHAR` |
| `reference_value` | `string` | `VARCHAR` |
| `name` | `string` | `VARCHAR` |
| `identifier` | `string` | `VARCHAR` |
| `identification_code_qualifier` | `string` | `VARCHAR` |
| `identification_code` | `string` | `VARCHAR` |
| `address_line_1` | `string` | `VARCHAR` |
| `address_line_2` | `string` | `VARCHAR` |
| `city` | `string` | `VARCHAR` |
| `state` | `string` | `VARCHAR` |
| `zip_code` | `string` | `VARCHAR` |
| `country` | `string` | `VARCHAR` |
| `created_at` | `string` | `TIMESTAMP` |
| `updated_at` | `string` | `TIMESTAMP` |
| `practice_id` | `string` | `VARCHAR` |
| `practice_master_id` | `int32` | `INTEGER` |

### `public.bugs`

- **Files:** 1 (part-00000-a5d38b65-c3d2-4ee6-8a07-d568cb3b2060-c000.gz.parquet)
- **Row Count:** 24
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `title` | `string` | `VARCHAR` |
| `description` | `string` | `TEXT` |
| `severity` | `string` | `VARCHAR` |
| `bug_status` | `string` | `VARCHAR` |
| `created_at` | `string` | `TIMESTAMP` |
| `updated_at` | `string` | `TIMESTAMP` |
| `created_by_id` | `int32` | `INTEGER` |
| `updated_by_id` | `int32` | `INTEGER` |

### `public.file_upload_batch`

- **Files:** 1 (part-00000-67c44532-ee4f-4548-b12f-37894b745b3d-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `created_at` | `string` | `TIMESTAMP` |
| `updated_at` | `string` | `TIMESTAMP` |
| `total_count` | `int32` | `INTEGER` |
| `success_count` | `int32` | `INTEGER` |
| `failed_count` | `int32` | `INTEGER` |
| `uploaded_by_id` | `int32` | `INTEGER` |

### `public.practices`

- **Files:** 1 (part-00000-bfc8eb10-49b7-454d-9dde-55fd62e686be-c000.gz.parquet)
- **Row Count:** 10
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `external_id` | `string` | `VARCHAR` |
| `platform` | `string` | `VARCHAR` |
| `name` | `string` | `VARCHAR` |
| `primary_logo_uri` | `string` | `VARCHAR` |
| `email_address` | `string` | `VARCHAR` |
| `address_1` | `string` | `VARCHAR` |
| `address_2` | `string` | `VARCHAR` |
| `city` | `string` | `VARCHAR` |
| `state` | `string` | `VARCHAR` |
| `zip_code` | `string` | `VARCHAR` |
| `billing_phone_number` | `string` | `VARCHAR` |
| `primary_color_hex` | `string` | `VARCHAR` |
| `secondary_color_hex` | `string` | `VARCHAR` |
| `created_at` | `string` | `TIMESTAMP` |
| `timezone` | `string` | `VARCHAR` |
| `archival_date` | `string` | `DATE` |
| `resume_date` | `string` | `DATE` |
| `work_start_time` | `string` | `TIME` |
| `work_end_time` | `string` | `TIME` |
| `updated_at` | `string` | `TIMESTAMP` |
| `created_by_id` | `int32` | `INTEGER` |
| `updated_by_id` | `int32` | `INTEGER` |
| `location` | `string` | `VARCHAR` |
| `min_date_of_service` | `string` | `DATE` |
| `paper_statement_day_of_month` | `int16` | `SMALLINT` |
| `paper_statement_schedule_type` | `string` | `VARCHAR` |
| `paper_statement_week_ordinal` | `string` | `VARCHAR` |
| `paper_statement_weekday` | `string` | `VARCHAR` |
| `clinic_address_1` | `string` | `VARCHAR` |
| `clinic_address_2` | `string` | `VARCHAR` |
| `clinic_city` | `string` | `VARCHAR` |
| `clinic_state` | `string` | `VARCHAR` |
| `clinic_zip_code` | `string` | `VARCHAR` |
| `paper_statement_due_by_days` | `int16` | `SMALLINT` |

### `public.bug_attachments`

- **Files:** 1 (part-00000-96679266-35fb-44d8-b8e3-48ab6c64758a-c000.gz.parquet)
- **Row Count:** 20
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `attachment_uri` | `string` | `VARCHAR` |
| `created_at` | `string` | `TIMESTAMP` |
| `bug_id` | `int32` | `INTEGER` |

### `public.file_processing`

- **Files:** 1 (part-00000-e1536a31-1822-4b93-a540-f3a75dd6b787-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `file_name` | `string` | `VARCHAR` |
| `status` | `string` | `VARCHAR` |
| `failure_reason` | `string` | `TEXT` |
| `created_at` | `string` | `TIMESTAMP` |
| `updated_at` | `string` | `TIMESTAMP` |
| `batch_id` | `int32` | `INTEGER` |

### `public.file_histories`

- **Files:** 1 (part-00000-48610375-c3ff-4d2a-ba99-e4878e48b70e-c000.gz.parquet)
- **Row Count:** 12
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `active_patient_count` | `int32` | `INTEGER` |
| `file_name` | `string` | `VARCHAR` |
| `file_type` | `string` | `VARCHAR` |
| `patient_count` | `int32` | `INTEGER` |
| `status` | `string` | `VARCHAR` |
| `reason` | `string` | `TEXT` |
| `created_at` | `string` | `TIMESTAMP` |
| `updated_at` | `string` | `TIMESTAMP` |
| `practice_id` | `int32` | `INTEGER` |
| `created_by_id` | `int32` | `INTEGER` |

### `public.patients`

- **Files:** 1 (part-00000-c0ee43c4-c092-4714-b505-53905f6c0c9a-c000.gz.parquet)
- **Row Count:** 370
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `external_id` | `string` | `VARCHAR` |
| `first_name` | `string` | `VARCHAR` |
| `middle_name` | `string` | `VARCHAR` |
| `last_name` | `string` | `VARCHAR` |
| `full_name` | `string` | `VARCHAR` |
| `gender` | `string` | `VARCHAR` |
| `phone_number` | `string` | `VARCHAR` |
| `email_address` | `string` | `VARCHAR` |
| `dob` | `string` | `DATE` |
| `address1` | `string` | `VARCHAR` |
| `address2` | `string` | `VARCHAR` |
| `city` | `string` | `VARCHAR` |
| `state` | `string` | `VARCHAR` |
| `zip_code` | `string` | `VARCHAR` |
| `email_opt_out_at` | `string` | `DATE` |
| `sms_opt_out_at` | `string` | `DATE` |
| `call_opt_out_at` | `string` | `DATE` |
| `paper_opt_in_at` | `string` | `DATE` |
| `terms_accepted_at` | `string` | `TIMESTAMP` |
| `cell_line_type` | `string` | `VARCHAR` |
| `short_url_email` | `string` | `VARCHAR` |
| `short_url_sms` | `string` | `VARCHAR` |
| `short_url_paper` | `string` | `VARCHAR` |
| `stripe_customer_id` | `string` | `VARCHAR` |
| `prediction` | `string` | `VARCHAR` |
| `state_machine_arn` | `string` | `VARCHAR` |
| `arn_count` | `int32` | `INTEGER` |
| `address_updated_at` | `string` | `TIMESTAMP` |
| `first_outreach_date` | `string` | `DATE` |
| `created_at` | `string` | `TIMESTAMP` |
| `updated_at` | `string` | `TIMESTAMP` |
| `communication_approach_id` | `int32` | `INTEGER` |
| `previous_communication_approach_id` | `int32` | `INTEGER` |
| `practice_id` | `int32` | `INTEGER` |
| `created_by_id` | `int32` | `INTEGER` |
| `updated_by_id` | `int32` | `INTEGER` |
| `preferred_language` | `string` | `VARCHAR` |
| `payment_portal_token` | `string` | `VARCHAR` |
| `last_paper_statement_sent_at` | `string` | `TIMESTAMP` |
| `paper_address_verification_status` | `string` | `VARCHAR` |
| `paper_address_verified_at` | `string` | `TIMESTAMP` |

### `public.practice_timeline`

- **Files:** 1 (part-00000-f21202c4-7074-4285-abe8-028e5a52fc56-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `status` | `string` | `VARCHAR` |
| `created_at` | `string` | `TIMESTAMP` |
| `updated_at` | `string` | `TIMESTAMP` |
| `practice_id` | `int32` | `INTEGER` |
| `created_by_id` | `int32` | `INTEGER` |
| `updated_by_id` | `int32` | `INTEGER` |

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
| `payment_velocity_count` | `string` | `NUMERIC` |
| `date` | `string` | `DATE` |
| `created_at` | `string` | `TIMESTAMP` |
| `updated_at` | `string` | `TIMESTAMP` |
| `practice_id` | `int32` | `INTEGER` |

### `public.users_practices`

- **Files:** 1 (part-00000-8a183834-5c16-4b2a-8bfa-05975f031a01-c000.gz.parquet)
- **Row Count:** 5
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `users_id` | `int32` | `INTEGER` |
| `practices_id` | `int32` | `INTEGER` |

### `public.agent_conversation`

- **Files:** 1 (part-00000-6d232aa3-b362-4f1e-86cc-6329c780f75c-c000.gz.parquet)
- **Row Count:** 13
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `session_id` | `string` | `UUID` |
| `phone_number` | `string` | `VARCHAR` |
| `status` | `string` | `VARCHAR` |
| `channel` | `string` | `VARCHAR` |
| `is_ready_to_assign` | `bool` | `BOOLEAN` |
| `latest_ai_summary` | `string` | `TEXT` |
| `last_message_at` | `string` | `TIMESTAMP` |
| `messages_count` | `int32` | `INTEGER` |
| `close_comments` | `string` | `TEXT` |
| `created_at` | `string` | `TIMESTAMP` |
| `updated_at` | `string` | `TIMESTAMP` |
| `resolved_at` | `string` | `TIMESTAMP` |
| `patient_id` | `int32` | `INTEGER` |
| `practice_id` | `int32` | `INTEGER` |
| `assigned_operator_id` | `int32` | `INTEGER` |
| `closed_at` | `string` | `TIMESTAMP` |
| `last_message` | `string` | `TEXT` |
| `last_message_sender_type` | `string` | `VARCHAR` |
| `latest_ai_summary_updated_at` | `string` | `TIMESTAMP` |
| `resolved_comments` | `string` | `TEXT` |
| `short_web_app_link` | `string` | `TEXT` |
| `sms_to_chat_at` | `string` | `TIMESTAMP` |
| `short_web_app_link_email` | `string` | `TEXT` |
| `short_web_app_link_sms` | `string` | `TEXT` |

### `public.claims`

- **Files:** 1 (part-00000-5b9f4aef-1b31-4c60-a2da-a37b392b28c6-c000.gz.parquet)
- **Row Count:** 402
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `external_id` | `string` | `VARCHAR` |
| `patient_full_name` | `string` | `VARCHAR` |
| `date_of_service` | `string` | `DATE` |
| `total_due` | `string` | `NUMERIC` |
| `total_fee` | `string` | `NUMERIC` |
| `total_paid` | `string` | `NUMERIC` |
| `total_manual_paid` | `string` | `NUMERIC` |
| `total_network_discount` | `string` | `NUMERIC` |
| `total_insurance` | `string` | `NUMERIC` |
| `total_resolved_amount` | `string` | `NUMERIC` |
| `provider_name` | `string` | `VARCHAR` |
| `location` | `string` | `VARCHAR` |
| `is_resolved_as_not_present` | `bool` | `BOOLEAN` |
| `resolved_at` | `string` | `TIMESTAMP` |
| `created_at` | `string` | `TIMESTAMP` |
| `updated_at` | `string` | `TIMESTAMP` |
| `patient_id` | `int32` | `INTEGER` |
| `practice_id` | `int32` | `INTEGER` |
| `statement_total_paid` | `string` | `NUMERIC` |
| `patient_external_id` | `string` | `VARCHAR` |

### `public.incorrect_address_info`

- **Files:** 1 (part-00000-5ed1ab11-b4c9-4655-88f9-31197e314584-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `source` | `string` | `VARCHAR` |
| `address1` | `string` | `VARCHAR` |
| `address2` | `string` | `VARCHAR` |
| `city` | `string` | `VARCHAR` |
| `state` | `string` | `VARCHAR` |
| `zip_code` | `string` | `VARCHAR` |
| `lob_status` | `string` | `VARCHAR` |
| `lob_deliverability` | `string` | `VARCHAR` |
| `lob_response` | `string` | `JSON` |
| `created_at` | `string` | `TIMESTAMP` |
| `patient_id` | `int32` | `INTEGER` |
| `practice_id` | `int32` | `INTEGER` |

### `public.language_preference_reports`

- **Files:** 1 (part-00000-713f81e7-4de1-4491-88a4-fa8d2075774f-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `demographic_language` | `string` | `VARCHAR` |
| `selected_language` | `string` | `VARCHAR` |
| `created_at` | `string` | `TIMESTAMP` |
| `updated_at` | `string` | `TIMESTAMP` |
| `patient_id` | `int32` | `INTEGER` |
| `practice_id` | `int32` | `INTEGER` |
| `updated_by_id` | `int32` | `INTEGER` |

### `public.patient_concerns`

- **Files:** 1 (part-00000-055e954c-1623-4489-8514-e251ea8b1fa4-c000.gz.parquet)
- **Row Count:** 1
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `concern_description` | `string` | `TEXT` |
| `is_resolved` | `bool` | `BOOLEAN` |
| `payment_channel` | `string` | `VARCHAR` |
| `created_at` | `string` | `TIMESTAMP` |
| `updated_at` | `string` | `TIMESTAMP` |
| `patient_id` | `int32` | `INTEGER` |
| `resolved_by_id` | `int32` | `INTEGER` |

### `public.patient_language_choice_override`

- **Files:** 1 (part-00000-9346bb0f-5849-4219-a608-f09eb97c7a8c-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `preferred_language_at_choice` | `string` | `VARCHAR` |
| `chosen_language` | `string` | `VARCHAR` |
| `created_at` | `string` | `TIMESTAMP` |
| `patient_id` | `int32` | `INTEGER` |

### `public.patient_otp_state`

- **Files:** 1 (part-00000-6857a91a-f5ff-4a19-b8a3-2bfa4388d384-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `otp_channel` | `string` | `VARCHAR` |
| `otp_hash` | `string` | `VARCHAR` |
| `otp_source` | `string` | `VARCHAR` |
| `otp_generated_at` | `string` | `TIMESTAMP` |
| `otp_expires_at` | `string` | `TIMESTAMP` |
| `first_otp_generated_at` | `string` | `TIMESTAMP` |
| `resend_count` | `int32` | `INTEGER` |
| `wrong_attempt_count` | `int32` | `INTEGER` |
| `locked_until` | `string` | `TIMESTAMP` |
| `created_at` | `string` | `TIMESTAMP` |
| `updated_at` | `string` | `TIMESTAMP` |
| `patient_id` | `int32` | `INTEGER` |

### `public.patient_timeline`

- **Files:** 1 (part-00000-38f32c9d-3c52-4ae2-a5ed-a1b07918dd5a-c000.gz.parquet)
- **Row Count:** 651
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `timeline_type` | `string` | `VARCHAR` |
| `created_at` | `string` | `TIMESTAMP` |
| `updated_at` | `string` | `TIMESTAMP` |
| `patient_id` | `int32` | `INTEGER` |
| `practice_id` | `int32` | `INTEGER` |
| `created_by` | `string` | `VARCHAR` |
| `created_by_id` | `int32` | `INTEGER` |
| `created_by_name` | `string` | `VARCHAR` |
| `created_by_source` | `string` | `VARCHAR` |

### `public.payments`

- **Files:** 1 (part-00000-22dc7794-392a-4d96-af5d-7a0d5b4fdf13-c000.gz.parquet)
- **Row Count:** 6
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `transaction_id` | `string` | `VARCHAR` |
| `metadata` | `string` | `JSON` |
| `payment_status` | `string` | `VARCHAR` |
| `payment_amount` | `string` | `NUMERIC` |
| `payment_invoice_uri` | `string` | `VARCHAR` |
| `communication_channel` | `string` | `VARCHAR` |
| `remaining_amount` | `string` | `NUMERIC` |
| `payment_method` | `string` | `VARCHAR` |
| `external_transaction_at` | `string` | `TIMESTAMP` |
| `first_outreach_date` | `string` | `DATE` |
| `old_patient_due` | `string` | `NUMERIC` |
| `old_patient_insurance` | `string` | `NUMERIC` |
| `old_patient_network_discount` | `string` | `NUMERIC` |
| `old_patient_paid` | `string` | `NUMERIC` |
| `old_patient_fee` | `string` | `NUMERIC` |
| `created_at` | `string` | `TIMESTAMP` |
| `updated_at` | `string` | `TIMESTAMP` |
| `patient_id` | `int32` | `INTEGER` |
| `created_by_id` | `int32` | `INTEGER` |

### `public.physical_paper_statements`

- **Files:** 1 (part-00000-38df33a1-3fb3-496a-a202-19d8b9fdc4b7-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `statement_date` | `string` | `DATE` |
| `status` | `string` | `VARCHAR` |
| `lob_letter_id` | `string` | `VARCHAR` |
| `lob_metadata` | `string` | `JSON` |
| `last_lob_event_type` | `string` | `VARCHAR` |
| `pdf_url` | `string` | `VARCHAR` |
| `error_message` | `string` | `TEXT` |
| `reason` | `string` | `TEXT` |
| `created_at` | `string` | `TIMESTAMP` |
| `updated_at` | `string` | `TIMESTAMP` |
| `patient_id` | `int32` | `INTEGER` |
| `practice_id` | `int32` | `INTEGER` |

### `public.conversation_messages`

- **Files:** 1 (part-00000-876895b0-1664-42f7-b399-199f9620682a-c000.gz.parquet)
- **Row Count:** 81
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `sender_type` | `string` | `VARCHAR` |
| `message` | `string` | `TEXT` |
| `message_id` | `string` | `VARCHAR` |
| `sent_at` | `string` | `TIMESTAMP` |
| `read_at` | `string` | `TIMESTAMP` |
| `conversation_id` | `int32` | `INTEGER` |
| `parent_message_id` | `int32` | `INTEGER` |
| `assigned_operator_id` | `int32` | `INTEGER` |
| `email_provider_message_id` | `string` | `VARCHAR` |
| `sms_provider_message_id` | `string` | `VARCHAR` |

### `public.claim_details`

- **Files:** 1 (part-00000-22dcbc74-8417-4bc9-a045-de6afc00f107-c000.gz.parquet)
- **Row Count:** 634
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `description` | `string` | `TEXT` |
| `date_of_service` | `string` | `DATE` |
| `due` | `string` | `NUMERIC` |
| `fee` | `string` | `NUMERIC` |
| `insurance` | `string` | `NUMERIC` |
| `network_discount` | `string` | `NUMERIC` |
| `paid` | `string` | `NUMERIC` |
| `created_at` | `string` | `TIMESTAMP` |
| `updated_at` | `string` | `TIMESTAMP` |
| `is_latest` | `bool` | `BOOLEAN` |
| `claim_id` | `int32` | `INTEGER` |

### `public.edi835_claims`

- **Files:** 1 (part-00000-c312d0db-1dfc-4f71-a096-544b83657827-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `claim_id` | `string` | `VARCHAR` |
| `claim_status_code` | `string` | `VARCHAR` |
| `description` | `string` | `VARCHAR` |
| `payer_classification` | `string` | `VARCHAR` |
| `was_forwarded` | `bool` | `BOOLEAN` |
| `claim_type` | `string` | `VARCHAR` |
| `icn` | `string` | `VARCHAR` |
| `total_charge_amount` | `string` | `NUMERIC` |
| `total_allowed_amount` | `string` | `NUMERIC` |
| `total_paid_amount` | `string` | `NUMERIC` |
| `total_balance` | `string` | `NUMERIC` |
| `payment_effective_date` | `string` | `DATE` |
| `claim_statement_period_start` | `string` | `DATE` |
| `claim_statement_period_end` | `string` | `DATE` |
| `patient_first_name` | `string` | `VARCHAR` |
| `patient_last_name` | `string` | `VARCHAR` |
| `patient_icq` | `string` | `VARCHAR` |
| `patient_ic` | `string` | `VARCHAR` |
| `render_provider_first_name` | `string` | `VARCHAR` |
| `render_provider_last_name` | `string` | `VARCHAR` |
| `render_preovider_icq` | `string` | `VARCHAR` |
| `render_provider_ic` | `string` | `VARCHAR` |
| `created_at` | `string` | `TIMESTAMP` |
| `updated_at` | `string` | `TIMESTAMP` |
| `core_claim_id` | `int32` | `INTEGER` |
| `practice_id` | `int32` | `INTEGER` |

### `public.pending_payments`

- **Files:** 1 (part-00000-f3b3fefc-d454-49cd-8ea5-b2440e1d463d-c000.gz.parquet)
- **Row Count:** 6
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `transaction_id` | `string` | `VARCHAR` |
| `payment_intent_id` | `string` | `VARCHAR` |
| `amount` | `string` | `NUMERIC` |
| `status` | `string` | `VARCHAR` |
| `metadata` | `string` | `JSON` |
| `expires_at` | `string` | `TIMESTAMP` |
| `created_at` | `string` | `TIMESTAMP` |
| `updated_at` | `string` | `TIMESTAMP` |
| `claim_id` | `int32` | `INTEGER` |
| `patient_id` | `int32` | `INTEGER` |

### `public.communication_timeline`

- **Files:** 1 (part-00000-ad2474a2-4256-4b72-93d6-5aad55689392-c000.gz.parquet)
- **Row Count:** 3
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `communication_event_type` | `string` | `VARCHAR` |
| `date_of_service` | `string` | `ARRAY` |
| `new_communication_id` | `int32` | `INTEGER` |
| `previous_communication_id` | `int32` | `INTEGER` |
| `patient_timeline_id` | `int32` | `INTEGER` |

### `public.other_timeline`

- **Files:** 1 (part-00000-22674c10-9086-4846-833d-766c5705d09d-c000.gz.parquet)
- **Row Count:** 306
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `other_event_type` | `string` | `VARCHAR` |
| `date_of_service` | `string` | `ARRAY` |
| `due_amount` | `string` | `NUMERIC` |
| `message` | `string` | `TEXT` |
| `patient_timeline_id` | `int32` | `INTEGER` |

### `public.pba_timeline`

- **Files:** 1 (part-00000-14c2ba02-0624-4210-acaf-3b5093b6e0bf-c000.gz.parquet)
- **Row Count:** 17
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `pba_event_type` | `string` | `VARCHAR` |
| `message` | `string` | `TEXT` |
| `link` | `string` | `VARCHAR` |
| `conversation_id` | `int32` | `INTEGER` |
| `patient_timeline_id` | `int32` | `INTEGER` |

### `public.reminders_timeline`

- **Files:** 1 (part-00000-72a13dbd-284c-4bf0-9599-7fbcb16fdd86-c000.gz.parquet)
- **Row Count:** 319
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `reminder_date` | `string` | `TIMESTAMP` |
| `reminder_event_type` | `string` | `VARCHAR` |
| `date_of_service` | `string` | `ARRAY` |
| `due_amount` | `string` | `NUMERIC` |
| `message` | `string` | `TEXT` |
| `patient_timeline_id` | `int32` | `INTEGER` |

### `public.claims_payments`

- **Files:** 1 (part-00000-806428b4-7391-4eb1-bc7c-972ded2e72a1-c000.gz.parquet)
- **Row Count:** 7
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `amount` | `string` | `NUMERIC` |
| `claim_id` | `int32` | `INTEGER` |
| `payment_id` | `int32` | `INTEGER` |

### `public.payment_timeline`

- **Files:** 1 (part-00000-20228f75-1854-4ef4-9e9d-e85c2839f4f7-c000.gz.parquet)
- **Row Count:** 6
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `payment_amount` | `string` | `NUMERIC` |
| `payment_channel` | `string` | `VARCHAR` |
| `payment_at` | `string` | `TIMESTAMP` |
| `payment_method` | `string` | `VARCHAR` |
| `payment_transaction_id` | `string` | `VARCHAR` |
| `payment_event_type` | `string` | `VARCHAR` |
| `paid_amount` | `string` | `NUMERIC` |
| `due_amount` | `string` | `NUMERIC` |
| `payment_invoice_url` | `string` | `VARCHAR` |
| `status` | `string` | `VARCHAR` |
| `date_of_service` | `string` | `ARRAY` |
| `claims_snapshot` | `string` | `JSON` |
| `patient_timeline_id` | `int32` | `INTEGER` |
| `payment_id` | `int32` | `INTEGER` |

### `public.physical_paper_statements_claims`

- **Files:** 1 (part-00000-a2dedd50-ce8b-46ea-8e91-fce787d04aa9-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `physicalpaperstatement_id` | `int32` | `INTEGER` |
| `claims_id` | `int32` | `INTEGER` |

### `public.edi835_services`

- **Files:** 1 (part-00000-2e77df1e-acb5-447e-b79a-ef707546245a-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `qualifier` | `string` | `VARCHAR` |
| `service_code` | `string` | `VARCHAR` |
| `lx_counter` | `string` | `VARCHAR` |
| `service_date` | `string` | `DATE` |
| `service_period_start` | `string` | `DATE` |
| `service_period_end` | `string` | `DATE` |
| `service_allowed_amount` | `string` | `NUMERIC` |
| `service_charge_amount` | `string` | `NUMERIC` |
| `service_paid_amount` | `string` | `NUMERIC` |
| `service_balance` | `string` | `NUMERIC` |
| `service_allowed_units` | `string` | `NUMERIC` |
| `service_billed_units` | `string` | `NUMERIC` |
| `created_at` | `string` | `TIMESTAMP` |
| `updated_at` | `string` | `TIMESTAMP` |
| `claim_id` | `int32` | `INTEGER` |
| `modifier` | `string` | `VARCHAR` |

### `public.edi835_adjustments`

- **Files:** 1 (part-00000-365c702d-e881-43f4-8d52-47baf7576e22-c000.gz.parquet)
- **Row Count:** 0
- **Columns & Reconstructed PostgreSQL Types:**

| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |
| :--- | :--- | :--- |
| `id` | `int32` | `INTEGER` |
| `identifier` | `string` | `VARCHAR` |
| `group_code` | `string` | `VARCHAR` |
| `group_code_description` | `string` | `VARCHAR` |
| `reason_code` | `string` | `VARCHAR` |
| `reason_code_description` | `string` | `TEXT` |
| `amount` | `string` | `NUMERIC` |
| `created_at` | `string` | `TIMESTAMP` |
| `updated_at` | `string` | `TIMESTAMP` |
| `claim_id` | `int32` | `INTEGER` |
| `service_id` | `int32` | `INTEGER` |

