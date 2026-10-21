# Constraint Validation Report

**Generated:** 2026-10-18 11:49:09  
**Target:** `uatlive_local` (local Docker PostgreSQL)

---

## Overall Status: ✅ SUCCESS

## Summary

| Category | Count |
|---|---|
| ✅ Applied (new) | 160 |
| ✅ Already existed (skipped) | 0 |
| ⚠️ Skipped (data issues / inferred) | 0 |
| ❌ Failed | 0 |
| 🔴 Integrity issues post-apply | 0 |
| 🔴 Row count mismatches | 0 |

## ✅ Applied Constraints

| Table | Kind | Description |
|---|---|---|
| `communication_templates` | pks | PRIMARY KEY (id) |
| `graphql_api_rate_limit_window` | pks | PRIMARY KEY (id) |
| `users` | pks | PRIMARY KEY (id) |
| `communication_approaches` | pks | PRIMARY KEY (id) |
| `failed_migration_logs` | pks | PRIMARY KEY (id) |
| `patient_dob_verification_lock` | pks | PRIMARY KEY (id) |
| `practice_master` | pks | PRIMARY KEY (id) |
| `django_migrations` | pks | PRIMARY KEY (id) |
| `bugs` | pks | PRIMARY KEY (id) |
| `file_upload_batch` | pks | PRIMARY KEY (id) |
| `practices` | pks | PRIMARY KEY (id) |
| `edi835_practices` | pks | PRIMARY KEY (id) |
| `bug_attachments` | pks | PRIMARY KEY (id) |
| `file_processing` | pks | PRIMARY KEY (id) |
| `file_histories` | pks | PRIMARY KEY (id) |
| `patients` | pks | PRIMARY KEY (id) |
| `practice_timeline` | pks | PRIMARY KEY (id) |
| `score_board_daily_data` | pks | PRIMARY KEY (id) |
| `users_practices` | pks | PRIMARY KEY (id) |
| `agent_conversation` | pks | PRIMARY KEY (id) |
| `claims` | pks | PRIMARY KEY (id) |
| `incorrect_address_info` | pks | PRIMARY KEY (id) |
| `language_preference_reports` | pks | PRIMARY KEY (id) |
| `patient_concerns` | pks | PRIMARY KEY (id) |
| `patient_language_choice_override` | pks | PRIMARY KEY (id) |
| `patient_otp_state` | pks | PRIMARY KEY (id) |
| `patient_timeline` | pks | PRIMARY KEY (id) |
| `payments` | pks | PRIMARY KEY (id) |
| `physical_paper_statements` | pks | PRIMARY KEY (id) |
| `conversation_messages` | pks | PRIMARY KEY (id) |
| `claim_details` | pks | PRIMARY KEY (id) |
| `edi835_claims` | pks | PRIMARY KEY (id) |
| `pending_payments` | pks | PRIMARY KEY (id) |
| `communication_timeline` | pks | PRIMARY KEY (id) |
| `other_timeline` | pks | PRIMARY KEY (id) |
| `pba_timeline` | pks | PRIMARY KEY (id) |
| `reminders_timeline` | pks | PRIMARY KEY (id) |
| `claims_payments` | pks | PRIMARY KEY (id) |
| `payment_timeline` | pks | PRIMARY KEY (id) |
| `physical_paper_statements_claims` | pks | PRIMARY KEY (id) |
| `edi835_services` | pks | PRIMARY KEY (id) |
| `edi835_adjustments` | pks | PRIMARY KEY (id) |
| `graphql_api_rate_limit_window` | uniques | UNIQUE (resolved_user_key, endpoint_key, window_start) |
| `users` | uniques | UNIQUE (cognito_sub_id) |
| `users` | uniques | UNIQUE (email) |
| `communication_approaches` | uniques | UNIQUE (approach_type) |
| `patient_dob_verification_lock` | uniques | UNIQUE (subject_key) |
| `practice_master` | uniques | UNIQUE (existing_practice_id) |
| `practice_master` | uniques | UNIQUE (practice_id_835) |
| `practices` | uniques | UNIQUE (external_id) |
| `patients` | uniques | UNIQUE (payment_portal_token) |
| `patients` | uniques | UNIQUE (practice_id, external_id) |
| `score_board_daily_data` | uniques | UNIQUE (practice_id, date) |
| `users_practices` | uniques | UNIQUE (users_id, practices_id) |
| `agent_conversation` | uniques | UNIQUE (session_id) |
| `claims` | uniques | UNIQUE (external_id) |
| `patient_otp_state` | uniques | UNIQUE (patient_id) |
| `payments` | uniques | UNIQUE (transaction_id) |
| `conversation_messages` | uniques | UNIQUE (message_id) |
| `communication_timeline` | uniques | UNIQUE (patient_timeline_id) |
| `other_timeline` | uniques | UNIQUE (patient_timeline_id) |
| `pba_timeline` | uniques | UNIQUE (patient_timeline_id) |
| `reminders_timeline` | uniques | UNIQUE (patient_timeline_id) |
| `payment_timeline` | uniques | UNIQUE (patient_timeline_id) |
| `physical_paper_statements_claims` | uniques | UNIQUE (physicalpaperstatement_id, claims_id) |
| `bugs` | fks | FK created_by_id → users.id |
| `bugs` | fks | FK updated_by_id → users.id |
| `file_upload_batch` | fks | FK uploaded_by_id → users.id |
| `practices` | fks | FK created_by_id → users.id |
| `practices` | fks | FK updated_by_id → users.id |
| `edi835_practices` | fks | FK practice_master_id → practice_master.id |
| `bug_attachments` | fks | FK bug_id → bugs.id |
| `file_processing` | fks | FK batch_id → file_upload_batch.id |
| `file_histories` | fks | FK practice_id → practices.id |
| `file_histories` | fks | FK created_by_id → users.id |
| `patients` | fks | FK communication_approach_id → communication_approaches.id |
| `patients` | fks | FK previous_communication_approach_id → communication_approaches.id |
| `patients` | fks | FK practice_id → practices.id |
| `patients` | fks | FK created_by_id → users.id |
| `patients` | fks | FK updated_by_id → users.id |
| `practice_timeline` | fks | FK practice_id → practices.id |
| `practice_timeline` | fks | FK created_by_id → users.id |
| `practice_timeline` | fks | FK updated_by_id → users.id |
| `score_board_daily_data` | fks | FK practice_id → practices.id |
| `users_practices` | fks | FK users_id → users.id |
| `users_practices` | fks | FK practices_id → practices.id |
| `agent_conversation` | fks | FK patient_id → patients.id |
| `agent_conversation` | fks | FK practice_id → practices.id |
| `agent_conversation` | fks | FK assigned_operator_id → users.id |
| `claims` | fks | FK patient_id → patients.id |
| `claims` | fks | FK practice_id → practices.id |
| `incorrect_address_info` | fks | FK patient_id → patients.id |
| `incorrect_address_info` | fks | FK practice_id → practices.id |
| `language_preference_reports` | fks | FK patient_id → patients.id |
| `language_preference_reports` | fks | FK practice_id → practices.id |
| `language_preference_reports` | fks | FK updated_by_id → users.id |
| `patient_concerns` | fks | FK patient_id → patients.id |
| `patient_concerns` | fks | FK resolved_by_id → users.id |
| `patient_language_choice_override` | fks | FK patient_id → patients.id |
| `patient_otp_state` | fks | FK patient_id → patients.id |
| `patient_timeline` | fks | FK patient_id → patients.id |
| `patient_timeline` | fks | FK practice_id → practices.id |
| `payments` | fks | FK patient_id → patients.id |
| `payments` | fks | FK created_by_id → users.id |
| `physical_paper_statements` | fks | FK patient_id → patients.id |
| `physical_paper_statements` | fks | FK practice_id → practices.id |
| `conversation_messages` | fks | FK conversation_id → agent_conversation.id |
| `conversation_messages` | fks | FK parent_message_id → conversation_messages.id |
| `conversation_messages` | fks | FK assigned_operator_id → users.id |
| `claim_details` | fks | FK claim_id → claims.id |
| `edi835_claims` | fks | FK core_claim_id → claims.id |
| `edi835_claims` | fks | FK practice_id → edi835_practices.id |
| `pending_payments` | fks | FK claim_id → claims.id |
| `pending_payments` | fks | FK patient_id → patients.id |
| `communication_timeline` | fks | FK new_communication_id → communication_approaches.id |
| `communication_timeline` | fks | FK previous_communication_id → communication_approaches.id |
| `communication_timeline` | fks | FK patient_timeline_id → patient_timeline.id |
| `other_timeline` | fks | FK patient_timeline_id → patient_timeline.id |
| `pba_timeline` | fks | FK conversation_id → agent_conversation.id |
| `pba_timeline` | fks | FK patient_timeline_id → patient_timeline.id |
| `reminders_timeline` | fks | FK patient_timeline_id → patient_timeline.id |
| `claims_payments` | fks | FK claim_id → claims.id |
| `claims_payments` | fks | FK payment_id → payments.id |
| `payment_timeline` | fks | FK patient_timeline_id → patient_timeline.id |
| `payment_timeline` | fks | FK payment_id → payments.id |
| `physical_paper_statements_claims` | fks | FK physicalpaperstatement_id → physical_paper_statements.id |
| `physical_paper_statements_claims` | fks | FK claims_id → claims.id |
| `edi835_services` | fks | FK claim_id → edi835_claims.id |
| `edi835_adjustments` | fks | FK claim_id → edi835_claims.id |
| `edi835_adjustments` | fks | FK service_id → edi835_services.id |
| `users` | checks | CHECK role IN (SUPERUSER, PRODUCTIONMANAGER, CLINICMANAGER, CLINICSTAFF) |
| `communication_approaches` | checks | CHECK approach_type IN (CONTACT_INFO_NEEDED, DND, PAPER_ONLY, VERSION_THREE_CP...) |
| `practice_master` | checks | CHECK platform IN (ATHENAONE, ECW, ALLSCRIPTS, EMDS...) |
| `bugs` | checks | CHECK severity IN (LOW, MEDIUM, HIGH, CRITICAL) |
| `bugs` | checks | CHECK bug_status IN (OPEN, CLOSED) |
| `practices` | checks | CHECK platform IN (ATHENAONE, ECW, ALLSCRIPTS, EMDS...) |
| `practices` | checks | CHECK paper_statement_schedule_type IN (DAY_OF_MONTH, WEEKDAY_OF_MONTH) |
| `file_histories` | checks | CHECK file_type IN (DUE, DEMOGRAPHIC, PROGNOCIS) |
| `file_histories` | checks | CHECK status IN (SUCCESS, FAIL) |
| `patients` | checks | CHECK gender IN (MALE, FEMALE) |
| `patients` | checks | CHECK cell_line_type IN (CELLPHONE, LANDLINE, TOLL_FREE, FAKE) |
| `agent_conversation` | checks | CHECK status IN (ACTIVE, IN_PROGRESS, AI_DONE, CLOSED) |
| `agent_conversation` | checks | CHECK channel IN (CHAT_WINDOW) |
| `agent_conversation` | checks | CHECK last_message_sender_type IN (PATIENT, AI, SYSTEM, SYSTEM_STATIC...) |
| `patient_timeline` | checks | CHECK timeline_type IN (REMINDER, OTHER, PBA, PAYMENT...) |
| `patient_timeline` | checks | CHECK created_by IN (SYSTEM, PATIENT, STAFF) |
| `patient_timeline` | checks | CHECK created_by_source IN (AUTO_LOGIC, CHAT_WINDOW, ADMIN_UI, PAYMENT_LINK) |
| `payments` | checks | CHECK payment_status IN (PAID) |
| `payments` | checks | CHECK payment_method IN (CARD, CASH, CHECK) |
| `payments` | checks | CHECK communication_channel IN (MANUAL) |
| `conversation_messages` | checks | CHECK sender_type IN (PATIENT, AI, SYSTEM, SYSTEM_STATIC...) |
| `pending_payments` | checks | CHECK status IN (expired, completed) |
| `communication_timeline` | checks | CHECK communication_event_type IN (CHANGE_CP) |
| `other_timeline` | checks | CHECK other_event_type IN (PAYMENT_DUE, CUSTOM_EMAIL, PATIENT_INQUIRY) |
| `pba_timeline` | checks | CHECK pba_event_type IN (PBA_CHAT_INITIATED, PBA_CHAT_ESCALATED, PBA_CHAT_CLOSED) |
| `reminders_timeline` | checks | CHECK reminder_event_type IN (REMINDER_EMAIL, REMINDER_SMS) |
| `payment_timeline` | checks | CHECK payment_event_type IN (PARTIAL_PAYMENT_SUCCESSFUL, MANUAL_PAYMENT_SUCCESSFUL) |
| `payment_timeline` | checks | CHECK payment_channel IN (MANUAL) |
| `payment_timeline` | checks | CHECK payment_method IN (CARD, CASH, CHECK) |
| `payment_timeline` | checks | CHECK status IN (PAID) |

## Row Count Verification

| Table | Pre-Migration | Post-Migration | Match |
|---|---|---|---|
| `users` | 11 | 11 | ✅ |
| `practices` | 10 | 10 | ✅ |
| `users_practices` | 5 | 5 | ✅ |
| `practice_master` | 10 | 10 | ✅ |
| `practice_timeline` | 0 | 0 | ✅ |
| `communication_approaches` | 15 | 15 | ✅ |
| `patients` | 370 | 370 | ✅ |
| `patient_concerns` | 1 | 1 | ✅ |
| `patient_language_choice_override` | 0 | 0 | ✅ |
| `language_preference_reports` | 0 | 0 | ✅ |
| `patient_otp_state` | 0 | 0 | ✅ |
| `patient_dob_verification_lock` | 0 | 0 | ✅ |
| `incorrect_address_info` | 0 | 0 | ✅ |
| `claims` | 402 | 402 | ✅ |
| `claim_details` | 634 | 634 | ✅ |
| `payments` | 6 | 6 | ✅ |
| `claims_payments` | 7 | 7 | ✅ |
| `pending_payments` | 6 | 6 | ✅ |
| `physical_paper_statements` | 0 | 0 | ✅ |
| `physical_paper_statements_claims` | 0 | 0 | ✅ |
| `agent_conversation` | 13 | 13 | ✅ |
| `conversation_messages` | 81 | 81 | ✅ |
| `communication_templates` | 0 | 0 | ✅ |
| `patient_timeline` | 651 | 651 | ✅ |
| `reminders_timeline` | 319 | 319 | ✅ |
| `other_timeline` | 306 | 306 | ✅ |
| `payment_timeline` | 6 | 6 | ✅ |
| `pba_timeline` | 17 | 17 | ✅ |
| `communication_timeline` | 3 | 3 | ✅ |
| `file_histories` | 12 | 12 | ✅ |
| `file_upload_batch` | 0 | 0 | ✅ |
| `file_processing` | 0 | 0 | ✅ |
| `failed_migration_logs` | 0 | 0 | ✅ |
| `edi835_practices` | 0 | 0 | ✅ |
| `edi835_claims` | 0 | 0 | ✅ |
| `edi835_services` | 0 | 0 | ✅ |
| `edi835_adjustments` | 0 | 0 | ✅ |
| `score_board_daily_data` | 1,094 | 1,094 | ✅ |
| `bugs` | 24 | 24 | ✅ |
| `bug_attachments` | 20 | 20 | ✅ |
| `graphql_api_rate_limit_window` | 78 | 78 | ✅ |
| `django_migrations` | 22 | 22 | ✅ |

## Applied Constraint Visibility in pg_constraint

| Table | Constraint Name | Kind | Verified |
|---|---|---|---|
| `communication_templates` | `communication_templates_pkey` | pks | ✅ |
| `graphql_api_rate_limit_window` | `graphql_api_rate_limit_window_pkey` | pks | ✅ |
| `users` | `users_pkey` | pks | ✅ |
| `communication_approaches` | `communication_approaches_pkey` | pks | ✅ |
| `failed_migration_logs` | `failed_migration_logs_pkey` | pks | ✅ |
| `patient_dob_verification_lock` | `patient_dob_verification_lock_pkey` | pks | ✅ |
| `practice_master` | `practice_master_pkey` | pks | ✅ |
| `django_migrations` | `django_migrations_pkey` | pks | ✅ |
| `bugs` | `bugs_pkey` | pks | ✅ |
| `file_upload_batch` | `file_upload_batch_pkey` | pks | ✅ |
| `practices` | `practices_pkey` | pks | ✅ |
| `edi835_practices` | `edi835_practices_pkey` | pks | ✅ |
| `bug_attachments` | `bug_attachments_pkey` | pks | ✅ |
| `file_processing` | `file_processing_pkey` | pks | ✅ |
| `file_histories` | `file_histories_pkey` | pks | ✅ |
| `patients` | `patients_pkey` | pks | ✅ |
| `practice_timeline` | `practice_timeline_pkey` | pks | ✅ |
| `score_board_daily_data` | `score_board_daily_data_pkey` | pks | ✅ |
| `users_practices` | `users_practices_pkey` | pks | ✅ |
| `agent_conversation` | `agent_conversation_pkey` | pks | ✅ |
| `claims` | `claims_pkey` | pks | ✅ |
| `incorrect_address_info` | `incorrect_address_info_pkey` | pks | ✅ |
| `language_preference_reports` | `language_preference_reports_pkey` | pks | ✅ |
| `patient_concerns` | `patient_concerns_pkey` | pks | ✅ |
| `patient_language_choice_override` | `patient_language_choice_override_pkey` | pks | ✅ |
| `patient_otp_state` | `patient_otp_state_pkey` | pks | ✅ |
| `patient_timeline` | `patient_timeline_pkey` | pks | ✅ |
| `payments` | `payments_pkey` | pks | ✅ |
| `physical_paper_statements` | `physical_paper_statements_pkey` | pks | ✅ |
| `conversation_messages` | `conversation_messages_pkey` | pks | ✅ |
| `claim_details` | `claim_details_pkey` | pks | ✅ |
| `edi835_claims` | `edi835_claims_pkey` | pks | ✅ |
| `pending_payments` | `pending_payments_pkey` | pks | ✅ |
| `communication_timeline` | `communication_timeline_pkey` | pks | ✅ |
| `other_timeline` | `other_timeline_pkey` | pks | ✅ |
| `pba_timeline` | `pba_timeline_pkey` | pks | ✅ |
| `reminders_timeline` | `reminders_timeline_pkey` | pks | ✅ |
| `claims_payments` | `claims_payments_pkey` | pks | ✅ |
| `payment_timeline` | `payment_timeline_pkey` | pks | ✅ |
| `physical_paper_statements_claims` | `physical_paper_statements_claims_pkey` | pks | ✅ |
| `edi835_services` | `edi835_services_pkey` | pks | ✅ |
| `edi835_adjustments` | `edi835_adjustments_pkey` | pks | ✅ |
| `graphql_api_rate_limit_window` | `graphql_api_rate_limit_window_resolved_user_key_endpoint_key_window_start_key` | uniques | ✅ |
| `users` | `users_cognito_sub_id_key` | uniques | ✅ |
| `users` | `users_email_key` | uniques | ✅ |
| `communication_approaches` | `communication_approaches_approach_type_key` | uniques | ✅ |
| `patient_dob_verification_lock` | `patient_dob_verification_lock_subject_key_key` | uniques | ✅ |
| `practice_master` | `practice_master_existing_practice_id_key` | uniques | ✅ |
| `practice_master` | `practice_master_practice_id_835_key` | uniques | ✅ |
| `practices` | `practices_external_id_key` | uniques | ✅ |
| `patients` | `patients_payment_portal_token_key` | uniques | ✅ |
| `patients` | `patients_practice_id_external_id_key` | uniques | ✅ |
| `score_board_daily_data` | `score_board_daily_data_practice_id_date_key` | uniques | ✅ |
| `users_practices` | `users_practices_users_id_practices_id_key` | uniques | ✅ |
| `agent_conversation` | `agent_conversation_session_id_key` | uniques | ✅ |
| `claims` | `claims_external_id_key` | uniques | ✅ |
| `patient_otp_state` | `patient_otp_state_patient_id_key` | uniques | ✅ |
| `payments` | `payments_transaction_id_key` | uniques | ✅ |
| `conversation_messages` | `conversation_messages_message_id_key` | uniques | ✅ |
| `communication_timeline` | `communication_timeline_patient_timeline_id_key` | uniques | ✅ |
| `other_timeline` | `other_timeline_patient_timeline_id_key` | uniques | ✅ |
| `pba_timeline` | `pba_timeline_patient_timeline_id_key` | uniques | ✅ |
| `reminders_timeline` | `reminders_timeline_patient_timeline_id_key` | uniques | ✅ |
| `payment_timeline` | `payment_timeline_patient_timeline_id_key` | uniques | ✅ |
| `physical_paper_statements_claims` | `physical_paper_statements_claims_physicalpaperstatement_id_claims_id_key` | uniques | ✅ |
| `bugs` | `bugs_created_by_id_fk` | fks | ✅ |
| `bugs` | `bugs_updated_by_id_fk` | fks | ✅ |
| `file_upload_batch` | `file_upload_batch_uploaded_by_id_fk` | fks | ✅ |
| `practices` | `practices_created_by_id_fk` | fks | ✅ |
| `practices` | `practices_updated_by_id_fk` | fks | ✅ |
| `edi835_practices` | `edi835_practices_practice_master_id_fk` | fks | ✅ |
| `bug_attachments` | `bug_attachments_bug_id_fk` | fks | ✅ |
| `file_processing` | `file_processing_batch_id_fk` | fks | ✅ |
| `file_histories` | `file_histories_practice_id_fk` | fks | ✅ |
| `file_histories` | `file_histories_created_by_id_fk` | fks | ✅ |
| `patients` | `patients_communication_approach_id_fk` | fks | ✅ |
| `patients` | `patients_previous_communication_approach_id_fk` | fks | ✅ |
| `patients` | `patients_practice_id_fk` | fks | ✅ |
| `patients` | `patients_created_by_id_fk` | fks | ✅ |
| `patients` | `patients_updated_by_id_fk` | fks | ✅ |
| `practice_timeline` | `practice_timeline_practice_id_fk` | fks | ✅ |
| `practice_timeline` | `practice_timeline_created_by_id_fk` | fks | ✅ |
| `practice_timeline` | `practice_timeline_updated_by_id_fk` | fks | ✅ |
| `score_board_daily_data` | `score_board_daily_data_practice_id_fk` | fks | ✅ |
| `users_practices` | `users_practices_users_id_fk` | fks | ✅ |
| `users_practices` | `users_practices_practices_id_fk` | fks | ✅ |
| `agent_conversation` | `agent_conversation_patient_id_fk` | fks | ✅ |
| `agent_conversation` | `agent_conversation_practice_id_fk` | fks | ✅ |
| `agent_conversation` | `agent_conversation_assigned_operator_id_fk` | fks | ✅ |
| `claims` | `claims_patient_id_fk` | fks | ✅ |
| `claims` | `claims_practice_id_fk` | fks | ✅ |
| `incorrect_address_info` | `incorrect_address_info_patient_id_fk` | fks | ✅ |
| `incorrect_address_info` | `incorrect_address_info_practice_id_fk` | fks | ✅ |
| `language_preference_reports` | `language_preference_reports_patient_id_fk` | fks | ✅ |
| `language_preference_reports` | `language_preference_reports_practice_id_fk` | fks | ✅ |
| `language_preference_reports` | `language_preference_reports_updated_by_id_fk` | fks | ✅ |
| `patient_concerns` | `patient_concerns_patient_id_fk` | fks | ✅ |
| `patient_concerns` | `patient_concerns_resolved_by_id_fk` | fks | ✅ |
| `patient_language_choice_override` | `patient_language_choice_override_patient_id_fk` | fks | ✅ |
| `patient_otp_state` | `patient_otp_state_patient_id_fk` | fks | ✅ |
| `patient_timeline` | `patient_timeline_patient_id_fk` | fks | ✅ |
| `patient_timeline` | `patient_timeline_practice_id_fk` | fks | ✅ |
| `payments` | `payments_patient_id_fk` | fks | ✅ |
| `payments` | `payments_created_by_id_fk` | fks | ✅ |
| `physical_paper_statements` | `physical_paper_statements_patient_id_fk` | fks | ✅ |
| `physical_paper_statements` | `physical_paper_statements_practice_id_fk` | fks | ✅ |
| `conversation_messages` | `conversation_messages_conversation_id_fk` | fks | ✅ |
| `conversation_messages` | `conversation_messages_parent_message_id_fk` | fks | ✅ |
| `conversation_messages` | `conversation_messages_assigned_operator_id_fk` | fks | ✅ |
| `claim_details` | `claim_details_claim_id_fk` | fks | ✅ |
| `edi835_claims` | `edi835_claims_core_claim_id_fk` | fks | ✅ |
| `edi835_claims` | `edi835_claims_practice_id_fk` | fks | ✅ |
| `pending_payments` | `pending_payments_claim_id_fk` | fks | ✅ |
| `pending_payments` | `pending_payments_patient_id_fk` | fks | ✅ |
| `communication_timeline` | `communication_timeline_new_communication_id_fk` | fks | ✅ |
| `communication_timeline` | `communication_timeline_previous_communication_id_fk` | fks | ✅ |
| `communication_timeline` | `communication_timeline_patient_timeline_id_fk` | fks | ✅ |
| `other_timeline` | `other_timeline_patient_timeline_id_fk` | fks | ✅ |
| `pba_timeline` | `pba_timeline_conversation_id_fk` | fks | ✅ |
| `pba_timeline` | `pba_timeline_patient_timeline_id_fk` | fks | ✅ |
| `reminders_timeline` | `reminders_timeline_patient_timeline_id_fk` | fks | ✅ |
| `claims_payments` | `claims_payments_claim_id_fk` | fks | ✅ |
| `claims_payments` | `claims_payments_payment_id_fk` | fks | ✅ |
| `payment_timeline` | `payment_timeline_patient_timeline_id_fk` | fks | ✅ |
| `payment_timeline` | `payment_timeline_payment_id_fk` | fks | ✅ |
| `physical_paper_statements_claims` | `physical_paper_statements_claims_physicalpaperstatement_id_fk` | fks | ✅ |
| `physical_paper_statements_claims` | `physical_paper_statements_claims_claims_id_fk` | fks | ✅ |
| `edi835_services` | `edi835_services_claim_id_fk` | fks | ✅ |
| `edi835_adjustments` | `edi835_adjustments_claim_id_fk` | fks | ✅ |
| `edi835_adjustments` | `edi835_adjustments_service_id_fk` | fks | ✅ |
| `users` | `users_role_check` | checks | ✅ |
| `communication_approaches` | `communication_approaches_approach_type_check` | checks | ✅ |
| `practice_master` | `practice_master_platform_check` | checks | ✅ |
| `bugs` | `bugs_severity_check` | checks | ✅ |
| `bugs` | `bugs_bug_status_check` | checks | ✅ |
| `practices` | `practices_platform_check` | checks | ✅ |
| `practices` | `practices_paper_statement_schedule_type_check` | checks | ✅ |
| `file_histories` | `file_histories_file_type_check` | checks | ✅ |
| `file_histories` | `file_histories_status_check` | checks | ✅ |
| `patients` | `patients_gender_check` | checks | ✅ |
| `patients` | `patients_cell_line_type_check` | checks | ✅ |
| `agent_conversation` | `agent_conversation_status_check` | checks | ✅ |
| `agent_conversation` | `agent_conversation_channel_check` | checks | ✅ |
| `agent_conversation` | `agent_conversation_last_message_sender_type_check` | checks | ✅ |
| `patient_timeline` | `patient_timeline_timeline_type_check` | checks | ✅ |
| `patient_timeline` | `patient_timeline_created_by_check` | checks | ✅ |
| `patient_timeline` | `patient_timeline_created_by_source_check` | checks | ✅ |
| `payments` | `payments_payment_status_check` | checks | ✅ |
| `payments` | `payments_payment_method_check` | checks | ✅ |
| `payments` | `payments_communication_channel_check` | checks | ✅ |
| `conversation_messages` | `conversation_messages_sender_type_check` | checks | ✅ |
| `pending_payments` | `pending_payments_status_check` | checks | ✅ |
| `communication_timeline` | `communication_timeline_communication_event_type_check` | checks | ✅ |
| `other_timeline` | `other_timeline_other_event_type_check` | checks | ✅ |
| `pba_timeline` | `pba_timeline_pba_event_type_check` | checks | ✅ |
| `reminders_timeline` | `reminders_timeline_reminder_event_type_check` | checks | ✅ |
| `payment_timeline` | `payment_timeline_payment_event_type_check` | checks | ✅ |
| `payment_timeline` | `payment_timeline_payment_channel_check` | checks | ✅ |
| `payment_timeline` | `payment_timeline_payment_method_check` | checks | ✅ |
| `payment_timeline` | `payment_timeline_status_check` | checks | ✅ |

---

## DBeaver Verification Instructions

Follow these steps to visually confirm the restored relationships:

1. **Refresh the connection**: Right-click `uatlive_local` → **Disconnect**, then reconnect. Or press **F5** on the connection node.
2. **Expand**: `uatlive_local` → `Schemas` → `public` → `Tables`.
3. **Inspect a table**: Right-click any table → **View Table** → switch to the **Properties** tab. Check the `Columns`, `Constraints`, and `Foreign Keys` sub-tabs.
4. **ER Diagram**: Right-click `public` → **View Schema** → **ER Diagram**. Or select multiple tables → right-click → **View Diagram**.
5. **Verify key relationships**:
   - `patients` → `claims` (via `claims.patient_id`)
   - `claims` → `claim_details` (via `claim_details.claim_id`)
   - `patients` → `payments` (via `payments.patient_id`)
   - `agent_conversation` → `conversation_messages` (via `conversation_messages.conversation_id`)
   - `conversation_messages` → `conversation_messages` (self-ref via `parent_message_id`)
   - `users` ↔ `practices` through `users_practices` (M2M)
   - `patient_timeline` → child tables (`reminders_timeline`, `other_timeline`, `payment_timeline`, `pba_timeline`, `communication_timeline`) via `patient_timeline_id` (unique FK = 1:1)

> **Note:** `patient_timeline.created_by_id` is intentionally **not** a foreign key — it is a polymorphic field that references either `users.id` or `patients.id` depending on `created_by` value. This is documented in the schema reference and was not added.
