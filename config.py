"""Central configuration for the join-based high-performance anonymizer.

Option A Design: Pure declarative metadata (no raw SQL queries).
Fully typed using typing.TypedDict and typing.Literal for maximum IDE safety,
strict autocompletion, and static analysis verification.
"""

from typing import Literal, TypedDict, NotRequired

TableType = Literal["root", "sql_join", "free_text", "json_and_url"]


class RootTableConfig(TypedDict):
    type: Literal["root"]
    primary_key: str
    fields: dict[str, str]


class SqlJoinTableConfig(TypedDict):
    type: Literal["sql_join"]
    primary_key: str
    patient_fk: str
    column_mappings: dict[str, str]
    date_shift_columns: list[str]
    disconnected_fields: NotRequired[dict[str, str]]


class FreeTextTableConfig(TypedDict):
    type: Literal["free_text"]
    primary_key: str
    text_columns: list[str]
    patient_fk: NotRequired[str]
    link_table: NotRequired[str]
    link_fk: NotRequired[str]


class JsonAndUrlTableConfig(TypedDict):
    type: Literal["json_and_url"]
    primary_key: str
    patient_fk: NotRequired[str]
    link_table: NotRequired[str]
    link_fk: NotRequired[str]
    url_columns: list[str]
    json_columns: list[str]


TableConfig = (
    RootTableConfig
    | SqlJoinTableConfig
    | FreeTextTableConfig
    | JsonAndUrlTableConfig
)

# The full type-checked configuration mapping
CONFIG: dict[str, TableConfig] = {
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
