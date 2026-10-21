# Schema Audit & Reconciliation Report — Official Schema Reconciliation Audit

**Target Database:** `uatlive_test`  
**Generated:** 2026-10-21 16:21:41  
**Authority:** `Schema/uatlive-schema.sql` (Official Native Dump)  

---

## 1. Executive Summary

| Component | Official Target | In Live Database | Missing / Incompatible | Compliance Status |
| :--- | :--- | :--- | :--- | :--- |
| **Tables** | 42 | 42 | 0 | ✅ 100% |
| **Identity Columns** | 42 | 42 | 0 | ✅ 100% |
| **Generated Columns** | 2 | 2 | 0 | ✅ 100% |
| **Primary Keys** | 42 | 42 | 0 | ✅ 100% |
| **Deferred Foreign Keys** | 65 | 65 | 0 (0 non-deferred) | ✅ 100% |
| **Unique Constraints** | 20 | 20 | 0 | ✅ 100% |
| **CHECK Constraints** | 7 | 7 | 0 (0 obsolete present) | ✅ 100% |
| **Performance Indexes** | 219 | 219 | 0 | ✅ 100% |

---

## 2. Table-by-Table Detailed Findings

### Table: `agent_conversation` (Rows: 13)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **FK `agent_conversation_assigned_operator_id_8df8f484_fk_users_id`** `(assigned_operator_id -> users.id)`: ✅ ALREADY_EXISTS
- **FK `agent_conversation_patient_id_4a8733e4_fk_patients_id`** `(patient_id -> patients.id)`: ✅ ALREADY_EXISTS
- **FK `agent_conversation_practice_id_f6d4a29c_fk_practices_id`** `(practice_id -> practices.id)`: ✅ ALREADY_EXISTS

### Table: `bug_attachments` (Rows: 20)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **FK `bug_attachments_bug_id_2dc81afb_fk_bugs_id`** `(bug_id -> bugs.id)`: ✅ ALREADY_EXISTS

### Table: `bugs` (Rows: 24)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **FK `bugs_created_by_id_58f97cef_fk_users_id`** `(created_by_id -> users.id)`: ✅ ALREADY_EXISTS
- **FK `bugs_updated_by_id_7fd05992_fk_users_id`** `(updated_by_id -> users.id)`: ✅ ALREADY_EXISTS

### Table: `claim_details` (Rows: 634)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **FK `claim_details_claim_id_37e322b0_fk_claims_id`** `(claim_id -> claims.id)`: ✅ ALREADY_EXISTS

### Table: `claims` (Rows: 402)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **UNIQUE `unique_patient_external_id_practice`** `(patient_id, external_id, practice_id)`: ✅ ALREADY_EXISTS
- **FK `claims_patient_id_b3f347c1_fk_patients_id`** `(patient_id -> patients.id)`: ✅ ALREADY_EXISTS
- **FK `claims_practice_id_edf2624f_fk_practices_id`** `(practice_id -> practices.id)`: ✅ ALREADY_EXISTS

### Table: `claims_payments` (Rows: 7)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **UNIQUE `claims_payments_payment_id_claim_id_802a582c_uniq`** `(payment_id, claim_id)`: ✅ ALREADY_EXISTS
- **FK `claims_payments_claim_id_545f04a6_fk_claims_id`** `(claim_id -> claims.id)`: ✅ ALREADY_EXISTS
- **FK `claims_payments_payment_id_1c7f25d5_fk_payments_id`** `(payment_id -> payments.id)`: ✅ ALREADY_EXISTS

### Table: `communication_approaches` (Rows: 15)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS

### Table: `communication_templates` (Rows: 0)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **UNIQUE `uq_comm_template_name_channel_lang_variant`** `(template_name, channel, language, variant)`: ✅ ALREADY_EXISTS

### Table: `communication_timeline` (Rows: 3)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **FK `communication_timeli_new_communication_id_7555726b_fk_communica`** `(new_communication_id -> communication_approaches.id)`: ✅ ALREADY_EXISTS
- **FK `communication_timeli_patient_timeline_id_29c4b36b_fk_patient_t`** `(patient_timeline_id -> patient_timeline.id)`: ✅ ALREADY_EXISTS
- **FK `communication_timeli_previous_communicati_1068c9fb_fk_communica`** `(previous_communication_id -> communication_approaches.id)`: ✅ ALREADY_EXISTS

### Table: `conversation_messages` (Rows: 81)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **UNIQUE `conversation_messages_message_id_key`** `(message_id)`: ✅ ALREADY_EXISTS
- **FK `conversation_message_conversation_id_52b02ddd_fk_agent_con`** `(conversation_id -> agent_conversation.id)`: ✅ ALREADY_EXISTS
- **FK `conversation_message_parent_message_id_07be6845_fk_conversat`** `(parent_message_id -> conversation_messages.id)`: ✅ ALREADY_EXISTS
- **FK `conversation_messages_assigned_operator_id_c3fa2ef4_fk_users_id`** `(assigned_operator_id -> users.id)`: ✅ ALREADY_EXISTS

### Table: `django_migrations` (Rows: 22)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS

### Table: `edi835_adjustments` (Rows: 0)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **UNIQUE `unique_service_or_claim`** `(group_code, reason_code, service_id, claim_id)`: ✅ ALREADY_EXISTS
- **FK `edi835_adjustments_claim_id_e2115356_fk_edi835_claims_id`** `(claim_id -> edi835_claims.id)`: ✅ ALREADY_EXISTS
- **FK `edi835_adjustments_service_id_0767f204_fk_edi835_services_id`** `(service_id -> edi835_services.id)`: ✅ ALREADY_EXISTS
- **CHECK `adjustment_requires_service_or_claim`**: ✅ ALREADY_EXISTS

### Table: `edi835_claims` (Rows: 0)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **UNIQUE `unique_claim_practice`** `(claim_id, claim_status_code, icn, practice_id)`: ✅ ALREADY_EXISTS
- **FK `edi835_claims_core_claim_id_25c278ce_fk_claims_id`** `(core_claim_id -> claims.id)`: ✅ ALREADY_EXISTS
- **FK `edi835_claims_practice_id_23346405_fk_edi835_practices_id`** `(practice_id -> edi835_practices.id)`: ✅ ALREADY_EXISTS

### Table: `edi835_practices` (Rows: 0)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **FK `edi835_practices_practice_master_id_10d84b54_fk_practice_`** `(practice_master_id -> practice_master.id)`: ✅ ALREADY_EXISTS

### Table: `edi835_services` (Rows: 0)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **UNIQUE `unique_service_claim`** `(claim_id, service_code, service_date)`: ✅ ALREADY_EXISTS
- **FK `edi835_services_claim_id_c7fc58f5_fk_edi835_claims_id`** `(claim_id -> edi835_claims.id)`: ✅ ALREADY_EXISTS

### Table: `failed_migration_logs` (Rows: 0)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS

### Table: `file_histories` (Rows: 12)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **FK `file_histories_created_by_id_795d7299_fk_users_id`** `(created_by_id -> users.id)`: ✅ ALREADY_EXISTS
- **FK `file_histories_practice_id_14836ecd_fk_practices_id`** `(practice_id -> practices.id)`: ✅ ALREADY_EXISTS

### Table: `file_processing` (Rows: 0)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **FK `file_processing_batch_id_539c5096_fk_file_upload_batch_id`** `(batch_id -> file_upload_batch.id)`: ✅ ALREADY_EXISTS

### Table: `file_upload_batch` (Rows: 0)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **FK `file_upload_batch_uploaded_by_id_8daa8dbb_fk_users_id`** `(uploaded_by_id -> users.id)`: ✅ ALREADY_EXISTS

### Table: `graphql_api_rate_limit_window` (Rows: 78)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **UNIQUE `graphql_ratelimit_user_endpoint_window_uniq`** `(resolved_user_key, endpoint_key, window_start)`: ✅ ALREADY_EXISTS
- **CHECK `graphql_api_rate_limit_window_count_check`**: ✅ ALREADY_EXISTS

### Table: `incorrect_address_info` (Rows: 0)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **FK `incorrect_address_info_patient_id_878d984b_fk_patients_id`** `(patient_id -> patients.id)`: ✅ ALREADY_EXISTS
- **FK `incorrect_address_info_practice_id_79581ee2_fk_practices_id`** `(practice_id -> practices.id)`: ✅ ALREADY_EXISTS

### Table: `language_preference_reports` (Rows: 0)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **FK `language_preference__practice_id_7a0f59bf_fk_practices`** `(practice_id -> practices.id)`: ✅ ALREADY_EXISTS
- **FK `language_preference_reports_patient_id_af178811_fk_patients_id`** `(patient_id -> patients.id)`: ✅ ALREADY_EXISTS
- **FK `language_preference_reports_updated_by_id_be7e20a4_fk_users_id`** `(updated_by_id -> users.id)`: ✅ ALREADY_EXISTS

### Table: `other_timeline` (Rows: 306)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **FK `other_timeline_patient_timeline_id_7ec63a90_fk_patient_t`** `(patient_timeline_id -> patient_timeline.id)`: ✅ ALREADY_EXISTS

### Table: `patient_concerns` (Rows: 1)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **FK `patient_concerns_patient_id_0ce83811_fk_patients_id`** `(patient_id -> patients.id)`: ✅ ALREADY_EXISTS
- **FK `patient_concerns_resolved_by_id_cbad9db0_fk_users_id`** `(resolved_by_id -> users.id)`: ✅ ALREADY_EXISTS

### Table: `patient_dob_verification_lock` (Rows: 0)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **UNIQUE `patient_dob_verification_lock_subject_key_key`** `(subject_key)`: ✅ ALREADY_EXISTS

### Table: `patient_language_choice_override` (Rows: 0)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **FK `patient_language_cho_patient_id_41d38574_fk_patients_`** `(patient_id -> patients.id)`: ✅ ALREADY_EXISTS

### Table: `patient_otp_state` (Rows: 0)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **UNIQUE `unique_patient_otp_channel`** `(patient_id, otp_channel)`: ✅ ALREADY_EXISTS
- **FK `patient_otp_state_patient_id_a02d6657_fk_patients_id`** `(patient_id -> patients.id)`: ✅ ALREADY_EXISTS
- **CHECK `patient_otp_state_resend_count_gte_0`**: ✅ ALREADY_EXISTS
- **CHECK `patient_otp_state_wrong_attempt_count_gte_0`**: ✅ ALREADY_EXISTS

### Table: `patient_timeline` (Rows: 651)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **FK `patient_timeline_patient_id_f08ed6d2_fk_patients_id`** `(patient_id -> patients.id)`: ✅ ALREADY_EXISTS
- **FK `patient_timeline_practice_id_98d0ac43_fk_practices_id`** `(practice_id -> practices.id)`: ✅ ALREADY_EXISTS
- **CHECK `patient_timeline_created_by_id_policy`**: ✅ ALREADY_EXISTS

### Table: `patients` (Rows: 370)
- **Identity (`id`):** ✅ OK
- **Generated Column (`full_name`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **UNIQUE `patients_payment_portal_token_key`** `(payment_portal_token)`: ✅ ALREADY_EXISTS
- **UNIQUE `unique_external_id_per_practice`** `(practice_id, external_id)`: ✅ ALREADY_EXISTS
- **FK `patients_communication_approa_e13643b8_fk_communica`** `(communication_approach_id -> communication_approaches.id)`: ✅ ALREADY_EXISTS
- **FK `patients_created_by_id_4afbbf0c_fk_users_id`** `(created_by_id -> users.id)`: ✅ ALREADY_EXISTS
- **FK `patients_practice_id_ec71a10f_fk_practices_id`** `(practice_id -> practices.id)`: ✅ ALREADY_EXISTS
- **FK `patients_previous_communicati_58d5a0de_fk_communica`** `(previous_communication_approach_id -> communication_approaches.id)`: ✅ ALREADY_EXISTS
- **FK `patients_updated_by_id_60ae9d54_fk_users_id`** `(updated_by_id -> users.id)`: ✅ ALREADY_EXISTS

### Table: `payment_timeline` (Rows: 6)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **FK `payment_timeline_patient_timeline_id_f1889ba9_fk_patient_t`** `(patient_timeline_id -> patient_timeline.id)`: ✅ ALREADY_EXISTS
- **FK `payment_timeline_payment_id_3a0739bd_fk_payments_id`** `(payment_id -> payments.id)`: ✅ ALREADY_EXISTS

### Table: `payments` (Rows: 6)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **UNIQUE `payments_transaction_id_4d63d462_uniq`** `(transaction_id)`: ✅ ALREADY_EXISTS
- **UNIQUE `payments_transaction_id_key`** `(transaction_id)`: ✅ ALREADY_EXISTS
- **FK `payments_created_by_id_968cc366_fk_users_id`** `(created_by_id -> users.id)`: ✅ ALREADY_EXISTS
- **FK `payments_patient_id_0c32f967_fk_patients_id`** `(patient_id -> patients.id)`: ✅ ALREADY_EXISTS

### Table: `pba_timeline` (Rows: 17)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **FK `pba_timeline_conversation_id_22dfacf2_fk_agent_conversation_id`** `(conversation_id -> agent_conversation.id)`: ✅ ALREADY_EXISTS
- **FK `pba_timeline_patient_timeline_id_77a9faad_fk_patient_t`** `(patient_timeline_id -> patient_timeline.id)`: ✅ ALREADY_EXISTS

### Table: `pending_payments` (Rows: 6)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **FK `pending_payments_claim_id_cdb3d6f7_fk_claims_id`** `(claim_id -> claims.id)`: ✅ ALREADY_EXISTS
- **FK `pending_payments_patient_id_e48ecefb_fk_patients_id`** `(patient_id -> patients.id)`: ✅ ALREADY_EXISTS

### Table: `physical_paper_statements` (Rows: 0)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **UNIQUE `physical_paper_statements_lob_letter_id_key`** `(lob_letter_id)`: ✅ ALREADY_EXISTS
- **FK `physical_paper_statements_patient_id_3f826015_fk_patients_id`** `(patient_id -> patients.id)`: ✅ ALREADY_EXISTS
- **FK `physical_paper_statements_practice_id_b69c2f1a_fk_practices_id`** `(practice_id -> practices.id)`: ✅ ALREADY_EXISTS

### Table: `physical_paper_statements_claims` (Rows: 0)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **UNIQUE `physical_paper_statement_physicalpaperstatement_i_3ce32d57_uniq`** `(physicalpaperstatement_id, claims_id)`: ✅ ALREADY_EXISTS
- **FK `physical_paper_state_claims_id_378b4a08_fk_claims_id`** `(claims_id -> claims.id)`: ✅ ALREADY_EXISTS
- **FK `physical_paper_state_physicalpaperstateme_f17ea9d0_fk_physical_`** `(physicalpaperstatement_id -> physical_paper_statements.id)`: ✅ ALREADY_EXISTS

### Table: `practice_master` (Rows: 10)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS

### Table: `practice_timeline` (Rows: 0)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **FK `practice_timeline_created_by_id_ee75bc8e_fk_users_id`** `(created_by_id -> users.id)`: ✅ ALREADY_EXISTS
- **FK `practice_timeline_practice_id_e01e28bb_fk_practices_id`** `(practice_id -> practices.id)`: ✅ ALREADY_EXISTS
- **FK `practice_timeline_updated_by_id_07eefb3b_fk_users_id`** `(updated_by_id -> users.id)`: ✅ ALREADY_EXISTS

### Table: `practices` (Rows: 10)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **UNIQUE `practices_external_id_key`** `(external_id)`: ✅ ALREADY_EXISTS
- **FK `practices_created_by_id_1920fa71_fk_users_id`** `(created_by_id -> users.id)`: ✅ ALREADY_EXISTS
- **FK `practices_updated_by_id_6a6deedb_fk_users_id`** `(updated_by_id -> users.id)`: ✅ ALREADY_EXISTS
- **CHECK `practices_paper_statement_day_of_month_check`**: ✅ ALREADY_EXISTS
- **CHECK `practices_paper_statement_due_by_days_check`**: ✅ ALREADY_EXISTS

### Table: `reminders_timeline` (Rows: 319)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **FK `reminders_timeline_patient_timeline_id_cadba4cc_fk_patient_t`** `(patient_timeline_id -> patient_timeline.id)`: ✅ ALREADY_EXISTS

### Table: `score_board_daily_data` (Rows: 1,094)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **UNIQUE `unique_practice_date`** `(practice_id, date)`: ✅ ALREADY_EXISTS
- **FK `score_board_daily_data_practice_id_a38462f0_fk_practices_id`** `(practice_id -> practices.id)`: ✅ ALREADY_EXISTS

### Table: `users` (Rows: 11)
- **Identity (`id`):** ✅ OK
- **Generated Column (`full_name`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **UNIQUE `users_email_key`** `(email)`: ✅ ALREADY_EXISTS

### Table: `users_practices` (Rows: 5)
- **Identity (`id`):** ✅ OK
- **Primary Key (`id`):** ✅ ALREADY_EXISTS
- **UNIQUE `users_practices_users_id_practices_id_5b62b5ec_uniq`** `(users_id, practices_id)`: ✅ ALREADY_EXISTS
- **FK `users_practices_practices_id_479a09ef_fk_practices_id`** `(practices_id -> practices.id)`: ✅ ALREADY_EXISTS
- **FK `users_practices_users_id_bdaa8371_fk_users_id`** `(users_id -> users.id)`: ✅ ALREADY_EXISTS
