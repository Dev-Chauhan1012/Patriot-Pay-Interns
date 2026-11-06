"""Central configuration for the join-based high-performance anonymizer."""

# Declarative table configuration mapping
CONFIG = {
    # -------------------------------------------------------------------------
    # 1. Root Entity: patients
    # The source of truth for patient identity and deterministic date shifts.
    # -------------------------------------------------------------------------
    "patients": {
        "type": "root",
        "primary_key": "id",
        "fields": {
            "first_name": "fake_first_name",
            "middle_name": "fake_first_name",
            "last_name": "fake_last_name",
            "phone_number": "fake_phone",
            "email_address": "fake_email",
            "dob": "shifted_date",
            "address1": "fake_address1",
            "address2": "none",
            "city": "fake_city",
            "state": "fake_state",
            "zip_code": "fake_zip_code",
            "external_id": "fake_external_id",
        },
    },

    # -------------------------------------------------------------------------
    # 2. Direct Relational Table: claims
    # Updated using a single set-based SQL JOIN query.
    # -------------------------------------------------------------------------
    "claims": {
        "type": "sql_join",
        "primary_key": "id",
        "patient_fk": "patient_id",
        "column_mappings": {
            "patient_full_name": "full_name",
        },
        "date_shift_columns": [
            "date_of_service",
        ],
        "disconnected_fields": {
            "provider_name": "fake_provider_name",
            "external_id": "fake_claim_external_id",
        },
    },

    # -------------------------------------------------------------------------
    # 3. Descriptive Free-Text Table: claim_details
    # Links to patients via intermediate 'claims' table (claim_id -> claims.id)
    # -------------------------------------------------------------------------
    "claim_details": {
        "type": "free_text",
        "primary_key": "id",
        "text_columns": ["description"],
        "link_table": "claims",
        "link_fk": "claim_id",
    },

    # -------------------------------------------------------------------------
    # 4. Descriptive Free-Text Table: reminders_timeline
    # Links to patients via 'patient_timeline' (patient_timeline_id -> patient_timeline.id)
    # -------------------------------------------------------------------------
    "reminders_timeline": {
        "type": "free_text",
        "primary_key": "id",
        "text_columns": ["message"],
        "date_shift_columns": [
            "date_of_service",
        ],
        "link_table": "patient_timeline",
        "link_fk": "patient_timeline_id",
    },

    # -------------------------------------------------------------------------
    # 5. Timeline Event Table: other_timeline
    # Links to patients via 'patient_timeline' (patient_timeline_id -> patient_timeline.id)
    # -------------------------------------------------------------------------
    "other_timeline": {
        "type": "date_shift",
        "primary_key": "id",
        "date_shift_columns": [
            "date_of_service",
        ],
        "link_table": "patient_timeline",
        "link_fk": "patient_timeline_id",
    },

    # -------------------------------------------------------------------------
    # 5. Direct FK + URL + Nested JSON: payments
    # Has direct patient_id column.
    # -------------------------------------------------------------------------
    "payments": {
        "type": "json_and_url",
        "primary_key": "id",
        "patient_fk": "patient_id",
        "url_columns": ["payment_invoice_uri"],
        "json_columns": ["metadata"],
    },

    # -------------------------------------------------------------------------
    # 6. Multi-Hop FK + URL + Nested JSON: payment_timeline
    # Links to patients via 'patient_timeline'
    # -------------------------------------------------------------------------
    "payment_timeline": {
        "type": "json_and_url",
        "primary_key": "id",
        "link_table": "patient_timeline",
        "link_fk": "patient_timeline_id",
        "url_columns": ["payment_invoice_url"],
        "json_columns": ["claims_snapshot"],
    },
}
