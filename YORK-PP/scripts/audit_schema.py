#!/usr/bin/env python3
"""
UATLive Schema Audit Utility
==============================
Compares the reconstructed schema reference (Schema/uatlive_schema.sql) against
the live uatlive_local PostgreSQL database and produces a schema reconciliation
report without modifying any data.

Usage:
    python scripts/audit_schema.py                  # Full audit + Markdown report
    python scripts/audit_schema.py --post-migration # Validation after migration
    python scripts/audit_schema.py --json           # Machine-readable output

This script is strictly read-only. No DDL or DML is executed.
"""

import argparse
import datetime
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Dependency imports with clear error messages
# ---------------------------------------------------------------------------
try:
    import psycopg
except ImportError:
    print("[ERROR] psycopg (v3) is not installed. Run: pip install 'psycopg[binary]>=3.1.0'", file=sys.stderr)
    sys.exit(1)

try:
    from dotenv import load_dotenv
except ImportError:
    print("[ERROR] python-dotenv is not installed. Run: pip install python-dotenv", file=sys.stderr)
    sys.exit(1)

# ---------------------------------------------------------------------------
# Project root / env setup
# ---------------------------------------------------------------------------

def locate_project_root() -> Path:
    """Locate the project root (directory containing docker-compose.yml)."""
    current = Path(__file__).resolve().parent
    if (current.parent / "docker-compose.yml").exists():
        return current.parent
    return current.parent


def load_env(project_root: Path) -> None:
    env_file = project_root / ".env"
    if env_file.exists():
        load_dotenv(dotenv_path=env_file)
    else:
        load_dotenv()


def build_dsn() -> str:
    db_name = os.getenv("POSTGRES_DB", "uatlive_local")
    db_user = os.getenv("POSTGRES_USER", "postgres")
    db_pass = os.getenv("POSTGRES_PASSWORD", "postgres")
    db_host = os.getenv("DB_HOST", "localhost")
    db_port = os.getenv("HOST_DB_PORT", "5434")
    return f"host={db_host} port={db_port} dbname={db_name} user={db_user} password={db_pass}"


def verify_local_target(conn: "psycopg.Connection") -> None:
    """Refuse to run against anything that is not the intended local dev database."""
    row = conn.execute("SELECT current_database(), inet_server_addr(), inet_server_port()").fetchone()
    db_name, server_addr, server_port = row
    addr_str = str(server_addr) if server_addr else "localhost"

    is_local_db = "uatlive_local" in db_name or db_name.endswith("_local") or db_name.endswith("_dev")
    # Accept: loopback, Docker bridge (172.x.x.x / 10.x.x.x), and unresolved (None)
    is_local_host = (
        server_addr is None
        or addr_str in ("127.0.0.1", "::1", "")
        or addr_str.startswith("172.")   # Docker default bridge network
        or addr_str.startswith("10.")    # Docker custom network
        or addr_str.startswith("192.168.")  # local LAN / Docker desktop
    )

    if not (is_local_db and is_local_host):
        raise PermissionError(
            f"SAFETY CHECK FAILED: Connected to '{db_name}' at '{addr_str}:{server_port}'. "
            "Audit is restricted to local development databases (uatlive_local). "
            "Detected address does not match any known local/Docker address range."
        )


# ---------------------------------------------------------------------------
# Schema reference definition
# Extracted from Schema/uatlive_schema.sql.
# Each table entry maps to its constraints. Keeping this as structured Python
# avoids fragile SQL parsing and makes constraint metadata easy to annotate.
# ---------------------------------------------------------------------------

# Type-compatibility groups: set of PostgreSQL type name fragments considered
# compatible with each "expected" type family.
TYPE_FAMILIES: Dict[str, List[str]] = {
    "integer":     ["integer", "int4", "int", "serial"],
    "bigint":      ["bigint", "int8", "bigserial"],
    "smallint":    ["smallint", "int2"],
    "text":        ["text", "character varying", "varchar", "char", "bpchar"],
    "boolean":     ["boolean", "bool"],
    "numeric":     ["numeric", "decimal", "real", "double precision", "float4", "float8"],
    "timestamptz": ["timestamp with time zone", "timestamptz"],
    "timestamp":   ["timestamp without time zone", "timestamp"],
    "date":        ["date"],
    "time":        ["time without time zone", "time with time zone", "time"],
    "jsonb":       ["jsonb", "json"],
    "date[]":      ["date[]", "array"],           # Postgres array of dates
}

def types_compatible(actual: str, expected_family: str) -> bool:
    """Return True if the actual pg type string belongs to the expected family."""
    actual_lower = actual.lower()
    candidates = TYPE_FAMILIES.get(expected_family, [expected_family])
    return any(c in actual_lower for c in candidates)


# ---------------------------------------------------------------------------
# Structured schema reference
# ---------------------------------------------------------------------------

# Format for each table:
#   "table_name": {
#       "pk": "column_name",                              # or None
#       "pk_type": "integer",                             # expected type family
#       "unique": [["col1"], ["col2", "col3"], ...],      # list of unique key column lists
#       "fks": [
#           {"col": "col_name", "ref_table": "t", "ref_col": "id",
#            "verified": True/False,  # True = zero orphans confirmed in snapshot
#            "note": "optional description"},
#       ],
#       "checks": [
#           {"col": "col_name", "values": ["A","B"], "inferred": True/False},
#       ],
#       "not_null": ["col1", "col2", ...],                # cols that should be NOT NULL
#       "inferred": True/False,                           # True = table was empty, types unverified
#   }

SCHEMA_REFERENCE: Dict[str, Dict[str, Any]] = {

    # -----------------------------------------------------------------------
    # 1. Reference / tenancy
    # -----------------------------------------------------------------------
    "users": {
        "pk": "id", "pk_type": "integer",
        "unique": [["cognito_sub_id"], ["email"]],
        "fks": [],
        "checks": [
            {"col": "role", "values": ["SUPERUSER","PRODUCTIONMANAGER","CLINICMANAGER","CLINICSTAFF"], "inferred": False},
        ],
        "not_null": ["cognito_sub_id","first_name","last_name","full_name","email","role",
                     "is_available","enabled","created_at","updated_at"],
        "inferred": False,
    },

    "practices": {
        "pk": "id", "pk_type": "integer",
        "unique": [["external_id"]],
        "fks": [
            {"col": "created_by_id", "ref_table": "users", "ref_col": "id", "verified": True, "note": "nullable"},
            {"col": "updated_by_id", "ref_table": "users", "ref_col": "id", "verified": True, "note": "nullable"},
        ],
        "checks": [
            {"col": "platform", "values": ["ATHENAONE","ECW","ALLSCRIPTS","EMDS","PROGNOCIS","WEBPT","EPIC"], "inferred": False},
            {"col": "paper_statement_schedule_type", "values": ["DAY_OF_MONTH","WEEKDAY_OF_MONTH"], "inferred": True},
        ],
        "not_null": ["external_id","platform","name","address_1","city","state","zip_code",
                     "billing_phone_number","timezone","work_start_time","work_end_time",
                     "paper_statement_due_by_days","created_at","updated_at"],
        "inferred": False,
    },

    "users_practices": {
        "pk": "id", "pk_type": "integer",
        "unique": [["users_id", "practices_id"]],
        "fks": [
            {"col": "users_id",     "ref_table": "users",     "ref_col": "id", "verified": True},
            {"col": "practices_id", "ref_table": "practices", "ref_col": "id", "verified": True},
        ],
        "checks": [],
        "not_null": ["users_id", "practices_id"],
        "inferred": False,
    },

    "practice_master": {
        "pk": "id", "pk_type": "integer",
        "unique": [["existing_practice_id"], ["practice_id_835"]],
        "fks": [],
        "checks": [
            {"col": "platform", "values": ["ATHENAONE","ECW","ALLSCRIPTS","EMDS","PROGNOCIS","WEBPT","EPIC"], "inferred": False},
        ],
        "not_null": ["practice_name","platform","existing_city","existing_practice_id",
                     "location_835","practice_id_835","created_at","updated_at"],
        "inferred": False,
    },

    "practice_timeline": {
        "pk": "id", "pk_type": "integer",
        "unique": [],
        "fks": [
            {"col": "practice_id",   "ref_table": "practices", "ref_col": "id", "verified": False, "note": "unverified: table empty"},
            {"col": "created_by_id", "ref_table": "users",     "ref_col": "id", "verified": False, "note": "unverified: table empty"},
            {"col": "updated_by_id", "ref_table": "users",     "ref_col": "id", "verified": False, "note": "unverified: table empty"},
        ],
        "checks": [],
        "not_null": ["status","created_at","updated_at","practice_id"],
        "inferred": True,
    },

    # -----------------------------------------------------------------------
    # 2. Patients
    # -----------------------------------------------------------------------
    "communication_approaches": {
        "pk": "id", "pk_type": "integer",
        "unique": [["approach_type"]],
        "fks": [],
        "checks": [
            {"col": "approach_type", "values": [
                "CONTACT_INFO_NEEDED","DND","PAPER_ONLY","VERSION_THREE_CP",
                "CPAS1","W25_CP","LANDLINE_CP","CP_30","CP_60","CP_90","CP_120","CP_120_PLUS",
                "CP_NEVER","W26_CP","CP_AFFINITY"
            ], "inferred": False},
        ],
        "not_null": ["approach_type","created_at","updated_at"],
        "inferred": False,
    },

    "patients": {
        "pk": "id", "pk_type": "integer",
        "unique": [["payment_portal_token"], ["practice_id", "external_id"]],
        "fks": [
            {"col": "communication_approach_id",          "ref_table": "communication_approaches", "ref_col": "id", "verified": True,  "note": "nullable"},
            {"col": "previous_communication_approach_id", "ref_table": "communication_approaches", "ref_col": "id", "verified": True,  "note": "nullable"},
            {"col": "practice_id",                        "ref_table": "practices",                "ref_col": "id", "verified": True},
            {"col": "created_by_id",                      "ref_table": "users",                    "ref_col": "id", "verified": True,  "note": "nullable"},
            {"col": "updated_by_id",                      "ref_table": "users",                    "ref_col": "id", "verified": True,  "note": "nullable"},
        ],
        "checks": [
            {"col": "gender",          "values": ["MALE","FEMALE"],                                            "inferred": False},
            {"col": "cell_line_type",  "values": ["CELLPHONE","LANDLINE","TOLL_FREE","FAKE"],                  "inferred": True},
        ],
        "not_null": ["external_id","first_name","last_name","full_name","gender","dob",
                     "arn_count","paper_address_verification_status","practice_id",
                     "created_at","updated_at"],
        "inferred": False,
    },

    "patient_concerns": {
        "pk": "id", "pk_type": "integer",
        "unique": [],
        "fks": [
            {"col": "patient_id",    "ref_table": "patients", "ref_col": "id", "verified": True},
            {"col": "resolved_by_id","ref_table": "users",    "ref_col": "id", "verified": True, "note": "nullable"},
        ],
        "checks": [],
        "not_null": ["concern_description","is_resolved","patient_id","created_at","updated_at"],
        "inferred": False,
    },

    "patient_language_choice_override": {
        "pk": "id", "pk_type": "integer",
        "unique": [],
        "fks": [
            {"col": "patient_id", "ref_table": "patients", "ref_col": "id", "verified": False, "note": "unverified: table empty"},
        ],
        "checks": [],
        "not_null": ["chosen_language","created_at","patient_id"],
        "inferred": True,
    },

    "language_preference_reports": {
        "pk": "id", "pk_type": "integer",
        "unique": [],
        "fks": [
            {"col": "patient_id",    "ref_table": "patients",  "ref_col": "id", "verified": False, "note": "unverified: table empty"},
            {"col": "practice_id",   "ref_table": "practices", "ref_col": "id", "verified": False, "note": "unverified: table empty"},
            {"col": "updated_by_id", "ref_table": "users",     "ref_col": "id", "verified": False, "note": "unverified: table empty"},
        ],
        "checks": [],
        "not_null": ["created_at","updated_at","patient_id","practice_id"],
        "inferred": True,
    },

    "patient_otp_state": {
        "pk": "id", "pk_type": "integer",
        "unique": [["patient_id"]],           # 1:1 — unique FK
        "fks": [
            {"col": "patient_id", "ref_table": "patients", "ref_col": "id", "verified": False, "note": "unverified: table empty; unique (1:1)"},
        ],
        "checks": [],
        "not_null": ["resend_count","wrong_attempt_count","created_at","updated_at","patient_id"],
        "inferred": True,
    },

    "patient_dob_verification_lock": {
        "pk": "id", "pk_type": "integer",
        "unique": [["subject_key"]],
        "fks": [],
        "checks": [],
        "not_null": ["subject_key","failure_timestamps"],
        "inferred": True,
    },

    "incorrect_address_info": {
        "pk": "id", "pk_type": "integer",
        "unique": [],
        "fks": [
            {"col": "patient_id",  "ref_table": "patients",  "ref_col": "id", "verified": False, "note": "unverified: table empty; nullable"},
            {"col": "practice_id", "ref_table": "practices", "ref_col": "id", "verified": False, "note": "unverified: table empty; nullable"},
        ],
        "checks": [],
        "not_null": ["created_at"],
        "inferred": True,
    },

    # -----------------------------------------------------------------------
    # 3. Claims & billing
    # -----------------------------------------------------------------------
    "claims": {
        "pk": "id", "pk_type": "integer",
        "unique": [["external_id"]],
        "fks": [
            {"col": "patient_id",  "ref_table": "patients",  "ref_col": "id", "verified": True},
            {"col": "practice_id", "ref_table": "practices", "ref_col": "id", "verified": True},
        ],
        "checks": [],
        "not_null": ["external_id","patient_full_name","date_of_service","total_fee",
                     "total_insurance","total_network_discount","total_paid","total_manual_paid",
                     "total_resolved_amount","total_due","statement_total_paid",
                     "patient_id","practice_id","created_at","updated_at"],
        "inferred": False,
    },

    "claim_details": {
        "pk": "id", "pk_type": "integer",
        "unique": [],
        "fks": [
            {"col": "claim_id", "ref_table": "claims", "ref_col": "id", "verified": True},
        ],
        "checks": [],
        "not_null": ["description","date_of_service","fee","insurance","network_discount",
                     "paid","due","is_latest","claim_id","created_at","updated_at"],
        "inferred": False,
    },

    # -----------------------------------------------------------------------
    # 4. Payments
    # -----------------------------------------------------------------------
    "payments": {
        "pk": "id", "pk_type": "integer",
        "unique": [["transaction_id"]],
        "fks": [
            {"col": "patient_id",    "ref_table": "patients", "ref_col": "id", "verified": True},
            {"col": "created_by_id", "ref_table": "users",    "ref_col": "id", "verified": True, "note": "nullable"},
        ],
        "checks": [
            {"col": "payment_status",  "values": ["PAID"],                  "inferred": True},
            {"col": "payment_method",  "values": ["CARD","CASH","CHECK"],   "inferred": True},
            {"col": "communication_channel", "values": ["MANUAL"],          "inferred": True},
        ],
        "not_null": ["transaction_id","payment_status","payment_amount","patient_id","created_at","updated_at"],
        "inferred": False,
    },

    "claims_payments": {
        "pk": "id", "pk_type": "integer",
        "unique": [],
        "fks": [
            {"col": "claim_id",   "ref_table": "claims",   "ref_col": "id", "verified": True},
            {"col": "payment_id", "ref_table": "payments", "ref_col": "id", "verified": True},
        ],
        "checks": [],
        "not_null": ["amount","claim_id","payment_id"],
        "inferred": False,
    },

    "pending_payments": {
        "pk": "id", "pk_type": "integer",
        "unique": [],
        "fks": [
            {"col": "claim_id",   "ref_table": "claims",   "ref_col": "id", "verified": True, "note": "nullable"},
            {"col": "patient_id", "ref_table": "patients", "ref_col": "id", "verified": True},
        ],
        "checks": [
            {"col": "status", "values": ["expired","completed"], "inferred": True},
        ],
        "not_null": ["transaction_id","amount","status","expires_at","patient_id","created_at","updated_at"],
        "inferred": False,
    },

    # -----------------------------------------------------------------------
    # 5. Paper statements
    # -----------------------------------------------------------------------
    "physical_paper_statements": {
        "pk": "id", "pk_type": "integer",
        "unique": [],
        "fks": [
            {"col": "patient_id",  "ref_table": "patients",  "ref_col": "id", "verified": False, "note": "unverified: table empty"},
            {"col": "practice_id", "ref_table": "practices", "ref_col": "id", "verified": False, "note": "unverified: table empty"},
        ],
        "checks": [],
        "not_null": ["patient_id","practice_id","created_at","updated_at"],
        "inferred": True,
    },

    "physical_paper_statements_claims": {
        "pk": "id", "pk_type": "integer",
        "unique": [["physicalpaperstatement_id", "claims_id"]],
        "fks": [
            {"col": "physicalpaperstatement_id", "ref_table": "physical_paper_statements", "ref_col": "id", "verified": False, "note": "unverified: table empty"},
            {"col": "claims_id",                 "ref_table": "claims",                    "ref_col": "id", "verified": False, "note": "unverified: table empty"},
        ],
        "checks": [],
        "not_null": ["physicalpaperstatement_id","claims_id"],
        "inferred": True,
    },

    # -----------------------------------------------------------------------
    # 7. Agent / patient chat
    # -----------------------------------------------------------------------
    "agent_conversation": {
        "pk": "id", "pk_type": "integer",
        "unique": [["session_id"]],
        "fks": [
            {"col": "patient_id",           "ref_table": "patients",  "ref_col": "id", "verified": True},
            {"col": "practice_id",          "ref_table": "practices", "ref_col": "id", "verified": True},
            {"col": "assigned_operator_id", "ref_table": "users",     "ref_col": "id", "verified": True, "note": "nullable"},
        ],
        "checks": [
            {"col": "status",  "values": ["ACTIVE","IN_PROGRESS","AI_DONE","CLOSED"],               "inferred": True},
            {"col": "channel", "values": ["CHAT_WINDOW"],                                            "inferred": True},
            {"col": "last_message_sender_type", "values": ["PATIENT","AI","SYSTEM","SYSTEM_STATIC","OPERATOR"], "inferred": True},
        ],
        "not_null": ["session_id","status","channel","is_ready_to_assign","messages_count",
                     "patient_id","practice_id","created_at","updated_at"],
        "inferred": False,
    },

    "conversation_messages": {
        "pk": "id", "pk_type": "integer",
        "unique": [["message_id"]],
        "fks": [
            {"col": "conversation_id",      "ref_table": "agent_conversation",    "ref_col": "id", "verified": True},
            {"col": "parent_message_id",    "ref_table": "conversation_messages", "ref_col": "id", "verified": True, "note": "self-referencing; nullable"},
            {"col": "assigned_operator_id", "ref_table": "users",                 "ref_col": "id", "verified": True, "note": "nullable"},
        ],
        "checks": [
            {"col": "sender_type", "values": ["PATIENT","AI","SYSTEM","SYSTEM_STATIC","OPERATOR"], "inferred": False},
        ],
        "not_null": ["sender_type","message","message_id","sent_at","conversation_id"],
        "inferred": False,
    },

    "communication_templates": {
        "pk": "id", "pk_type": "bigint",
        "unique": [],
        "fks": [],
        "checks": [],
        "not_null": ["template_name","channel","language","content","created_at","updated_at"],
        "inferred": True,
    },

    # -----------------------------------------------------------------------
    # 6. Patient timeline
    # -----------------------------------------------------------------------
    "patient_timeline": {
        "pk": "id", "pk_type": "integer",
        "unique": [],
        "fks": [
            {"col": "patient_id",  "ref_table": "patients",  "ref_col": "id", "verified": True},
            {"col": "practice_id", "ref_table": "practices", "ref_col": "id", "verified": True},
            # created_by_id is POLYMORPHIC — intentionally no FK (documented in schema)
        ],
        "checks": [
            {"col": "timeline_type",     "values": ["REMINDER","OTHER","PBA","PAYMENT","COMMUNICATION"], "inferred": False},
            {"col": "created_by",        "values": ["SYSTEM","PATIENT","STAFF"],                         "inferred": False},
            {"col": "created_by_source", "values": ["AUTO_LOGIC","CHAT_WINDOW","ADMIN_UI","PAYMENT_LINK"],"inferred": False},
        ],
        "not_null": ["timeline_type","created_by","created_by_source","created_by_name",
                     "patient_id","practice_id","created_at","updated_at"],
        "inferred": False,
    },

    "reminders_timeline": {
        "pk": "id", "pk_type": "integer",
        "unique": [["patient_timeline_id"]],   # 1:1
        "fks": [
            {"col": "patient_timeline_id", "ref_table": "patient_timeline", "ref_col": "id", "verified": True},
        ],
        "checks": [
            {"col": "reminder_event_type", "values": ["REMINDER_EMAIL","REMINDER_SMS"], "inferred": False},
        ],
        "not_null": ["reminder_date","reminder_event_type","date_of_service","due_amount",
                     "message","patient_timeline_id"],
        "inferred": False,
    },

    "other_timeline": {
        "pk": "id", "pk_type": "integer",
        "unique": [["patient_timeline_id"]],   # 1:1
        "fks": [
            {"col": "patient_timeline_id", "ref_table": "patient_timeline", "ref_col": "id", "verified": True},
        ],
        "checks": [
            {"col": "other_event_type", "values": ["PAYMENT_DUE","CUSTOM_EMAIL","PATIENT_INQUIRY"], "inferred": False},
        ],
        "not_null": ["other_event_type","date_of_service","patient_timeline_id"],
        "inferred": False,
    },

    "payment_timeline": {
        "pk": "id", "pk_type": "integer",
        "unique": [["patient_timeline_id"]],   # 1:1
        "fks": [
            {"col": "patient_timeline_id", "ref_table": "patient_timeline", "ref_col": "id", "verified": True},
            {"col": "payment_id",          "ref_table": "payments",         "ref_col": "id", "verified": True},
        ],
        "checks": [
            {"col": "payment_event_type", "values": ["PARTIAL_PAYMENT_SUCCESSFUL","MANUAL_PAYMENT_SUCCESSFUL"], "inferred": False},
            {"col": "payment_channel",    "values": ["MANUAL"],                                                 "inferred": True},
            {"col": "payment_method",     "values": ["CARD","CASH","CHECK"],                                    "inferred": True},
            {"col": "status",             "values": ["PAID"],                                                   "inferred": True},
        ],
        "not_null": ["payment_event_type","payment_amount","paid_amount","due_amount",
                     "payment_at","payment_transaction_id","status","date_of_service",
                     "claims_snapshot","patient_timeline_id","payment_id"],
        "inferred": False,
    },

    "pba_timeline": {
        "pk": "id", "pk_type": "integer",
        "unique": [["patient_timeline_id"]],   # 1:1
        "fks": [
            {"col": "conversation_id",      "ref_table": "agent_conversation", "ref_col": "id", "verified": True},
            {"col": "patient_timeline_id",  "ref_table": "patient_timeline",   "ref_col": "id", "verified": True},
        ],
        "checks": [
            {"col": "pba_event_type", "values": ["PBA_CHAT_INITIATED","PBA_CHAT_ESCALATED","PBA_CHAT_CLOSED"], "inferred": False},
        ],
        "not_null": ["pba_event_type","link","conversation_id","patient_timeline_id"],
        "inferred": False,
    },

    "communication_timeline": {
        "pk": "id", "pk_type": "integer",
        "unique": [["patient_timeline_id"]],   # 1:1
        "fks": [
            {"col": "new_communication_id",      "ref_table": "communication_approaches", "ref_col": "id", "verified": True},
            {"col": "previous_communication_id", "ref_table": "communication_approaches", "ref_col": "id", "verified": True, "note": "nullable"},
            {"col": "patient_timeline_id",       "ref_table": "patient_timeline",         "ref_col": "id", "verified": True},
        ],
        "checks": [
            {"col": "communication_event_type", "values": ["CHANGE_CP"], "inferred": False},
        ],
        "not_null": ["communication_event_type","new_communication_id","patient_timeline_id"],
        "inferred": False,
    },

    # -----------------------------------------------------------------------
    # 8. File ingestion
    # -----------------------------------------------------------------------
    "file_histories": {
        "pk": "id", "pk_type": "integer",
        "unique": [],
        "fks": [
            {"col": "practice_id",   "ref_table": "practices", "ref_col": "id", "verified": True},
            {"col": "created_by_id", "ref_table": "users",     "ref_col": "id", "verified": True, "note": "nullable"},
        ],
        "checks": [
            {"col": "file_type", "values": ["DUE","DEMOGRAPHIC","PROGNOCIS"], "inferred": False},
            {"col": "status",    "values": ["SUCCESS","FAIL"],                "inferred": False},
        ],
        "not_null": ["file_name","file_type","status","patient_count","active_patient_count",
                     "practice_id","created_at","updated_at"],
        "inferred": False,
    },

    "file_upload_batch": {
        "pk": "id", "pk_type": "integer",
        "unique": [],
        "fks": [
            {"col": "uploaded_by_id", "ref_table": "users", "ref_col": "id", "verified": False, "note": "unverified: table empty; nullable"},
        ],
        "checks": [],
        "not_null": ["total_count","success_count","failed_count","created_at","updated_at"],
        "inferred": True,
    },

    "file_processing": {
        "pk": "id", "pk_type": "integer",
        "unique": [],
        "fks": [
            {"col": "batch_id", "ref_table": "file_upload_batch", "ref_col": "id", "verified": False, "note": "unverified: table empty"},
        ],
        "checks": [],
        "not_null": ["file_name","status","batch_id","created_at","updated_at"],
        "inferred": True,
    },

    "failed_migration_logs": {
        "pk": "id", "pk_type": "integer",
        "unique": [],
        "fks": [],
        "checks": [],
        "not_null": ["created_at"],
        "inferred": True,
    },

    # -----------------------------------------------------------------------
    # 9. EDI 835 (all empty in snapshot)
    # -----------------------------------------------------------------------
    "edi835_practices": {
        "pk": "id", "pk_type": "integer",
        "unique": [],
        "fks": [
            {"col": "practice_master_id", "ref_table": "practice_master", "ref_col": "id", "verified": False, "note": "unverified: table empty; nullable"},
        ],
        "checks": [],
        "not_null": ["created_at","updated_at"],
        "inferred": True,
    },

    "edi835_claims": {
        "pk": "id", "pk_type": "integer",
        "unique": [],
        "fks": [
            {"col": "core_claim_id", "ref_table": "claims",         "ref_col": "id", "verified": False, "note": "unverified: table empty; nullable"},
            {"col": "practice_id",   "ref_table": "edi835_practices","ref_col": "id", "verified": False, "note": "unverified: table empty; nullable"},
        ],
        "checks": [],
        "not_null": ["created_at","updated_at"],
        "inferred": True,
    },

    "edi835_services": {
        "pk": "id", "pk_type": "integer",
        "unique": [],
        "fks": [
            {"col": "claim_id", "ref_table": "edi835_claims", "ref_col": "id", "verified": False, "note": "unverified: table empty; nullable"},
        ],
        "checks": [],
        "not_null": ["created_at","updated_at"],
        "inferred": True,
    },

    "edi835_adjustments": {
        "pk": "id", "pk_type": "integer",
        "unique": [],
        "fks": [
            {"col": "claim_id",   "ref_table": "edi835_claims",   "ref_col": "id", "verified": False, "note": "unverified: table empty; nullable"},
            {"col": "service_id", "ref_table": "edi835_services", "ref_col": "id", "verified": False, "note": "unverified: table empty; nullable"},
        ],
        "checks": [],
        "not_null": ["created_at","updated_at"],
        "inferred": True,
    },

    # -----------------------------------------------------------------------
    # 10. Reporting, support & platform
    # -----------------------------------------------------------------------
    "score_board_daily_data": {
        "pk": "id", "pk_type": "integer",
        "unique": [["practice_id", "date"]],
        "fks": [
            {"col": "practice_id", "ref_table": "practices", "ref_col": "id", "verified": True},
        ],
        "checks": [],
        "not_null": ["date","active_patient_count","sms_count","call_count","email_count",
                     "payment_velocity_count","practice_id","created_at","updated_at"],
        "inferred": False,
    },

    "bugs": {
        "pk": "id", "pk_type": "integer",
        "unique": [],
        "fks": [
            {"col": "created_by_id", "ref_table": "users", "ref_col": "id", "verified": True},
            {"col": "updated_by_id", "ref_table": "users", "ref_col": "id", "verified": True, "note": "nullable"},
        ],
        "checks": [
            {"col": "severity",   "values": ["LOW","MEDIUM","HIGH","CRITICAL"], "inferred": True},
            {"col": "bug_status", "values": ["OPEN","CLOSED"],                  "inferred": False},
        ],
        "not_null": ["title","description","severity","bug_status","created_by_id","created_at","updated_at"],
        "inferred": False,
    },

    "bug_attachments": {
        "pk": "id", "pk_type": "integer",
        "unique": [],
        "fks": [
            {"col": "bug_id", "ref_table": "bugs", "ref_col": "id", "verified": True},
        ],
        "checks": [],
        "not_null": ["attachment_uri","bug_id","created_at"],
        "inferred": False,
    },

    "graphql_api_rate_limit_window": {
        "pk": "id", "pk_type": "integer",
        "unique": [["resolved_user_key", "endpoint_key", "window_start"]],
        "fks": [],
        "checks": [],
        "not_null": ["resolved_user_key","endpoint_key","window_start","count"],
        "inferred": False,
    },

    "django_migrations": {
        "pk": "id", "pk_type": "integer",
        "unique": [],
        "fks": [],
        "checks": [],
        "not_null": ["app","name","applied"],
        "inferred": False,
    },
}


# ---------------------------------------------------------------------------
# Database inspection helpers
# ---------------------------------------------------------------------------

def get_existing_tables(conn: "psycopg.Connection", schema: str = "public") -> List[str]:
    rows = conn.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = %s AND table_type = 'BASE TABLE' ORDER BY table_name",
        (schema,)
    ).fetchall()
    return [r[0] for r in rows]


def get_columns(conn: "psycopg.Connection", table: str, schema: str = "public") -> Dict[str, Dict]:
    """Return column metadata dict keyed by column name."""
    rows = conn.execute(
        """
        SELECT column_name,
               data_type,
               udt_name,
               is_nullable,
               column_default
        FROM information_schema.columns
        WHERE table_schema = %s AND table_name = %s
        ORDER BY ordinal_position
        """,
        (schema, table)
    ).fetchall()
    result = {}
    for col_name, data_type, udt_name, is_nullable, col_default in rows:
        result[col_name] = {
            "data_type":    data_type,
            "udt_name":     udt_name,
            "is_nullable":  is_nullable,   # 'YES' or 'NO'
            "col_default":  col_default,
        }
    return result


def get_constraints(conn: "psycopg.Connection", table: str, schema: str = "public") -> List[Dict]:
    """Return all constraints on a table from pg_constraint."""
    rows = conn.execute(
        """
        SELECT c.conname,
               c.contype,
               array_agg(a.attname ORDER BY array_position(c.conkey, a.attnum)) AS cols,
               c.confupdtype,
               c.confdeltype,
               fc.relname AS ref_table,
               array_agg(fa.attname ORDER BY array_position(c.confkey, fa.attnum)) FILTER (WHERE fa.attname IS NOT NULL) AS ref_cols
        FROM pg_constraint c
        JOIN pg_class rel ON rel.oid = c.conrelid
        JOIN pg_namespace ns  ON ns.oid  = rel.relnamespace
        JOIN pg_attribute a   ON a.attrelid = c.conrelid AND a.attnum = ANY(c.conkey)
        LEFT JOIN pg_class fc ON fc.oid = c.confrelid
        LEFT JOIN pg_attribute fa ON fa.attrelid = c.confrelid AND fa.attnum = ANY(c.confkey)
        WHERE ns.nspname = %s AND rel.relname = %s
        GROUP BY c.conname, c.contype, c.confupdtype, c.confdeltype, fc.relname
        ORDER BY c.contype, c.conname
        """,
        (schema, table)
    ).fetchall()
    result = []
    for name, ctype, cols, upd, del_, ref_table, ref_cols in rows:
        result.append({
            "name":      name,
            "type":      ctype,   # p=PK, u=unique, f=FK, c=check
            "cols":      cols or [],
            "ref_table": ref_table,
            "ref_cols":  ref_cols or [],
        })
    return result


def count_nulls(conn: "psycopg.Connection", table: str, col: str) -> int:
    row = conn.execute(
        f'SELECT COUNT(*) FROM public."{table}" WHERE "{col}" IS NULL'
    ).fetchone()
    return row[0] if row else 0


def count_duplicates(conn: "psycopg.Connection", table: str, cols: List[str]) -> int:
    col_list = ", ".join(f'"{c}"' for c in cols)
    row = conn.execute(
        f"""
        SELECT COUNT(*) FROM (
            SELECT {col_list}
            FROM public."{table}"
            WHERE {" AND ".join(f'"{c}" IS NOT NULL' for c in cols)}
            GROUP BY {col_list}
            HAVING COUNT(*) > 1
        ) dups
        """
    ).fetchone()
    return row[0] if row else 0


def count_orphans(conn: "psycopg.Connection",
                  child_table: str, child_col: str,
                  parent_table: str, parent_col: str) -> int:
    row = conn.execute(
        f"""
        SELECT COUNT(*) FROM public."{child_table}" c
        WHERE c."{child_col}" IS NOT NULL
          AND NOT EXISTS (
              SELECT 1 FROM public."{parent_table}" p
              WHERE p."{parent_col}" = c."{child_col}"
          )
        """
    ).fetchone()
    return row[0] if row else 0


def get_row_count(conn: "psycopg.Connection", table: str) -> int:
    row = conn.execute(f'SELECT COUNT(*) FROM public."{table}"').fetchone()
    return row[0] if row else 0


def get_distinct_values(conn: "psycopg.Connection", table: str, col: str, limit: int = 50) -> List[str]:
    rows = conn.execute(
        f'SELECT DISTINCT "{col}" FROM public."{table}" WHERE "{col}" IS NOT NULL LIMIT %s',
        (limit,)
    ).fetchall()
    return sorted(str(r[0]) for r in rows)


def check_values_in_set(conn: "psycopg.Connection", table: str, col: str, allowed: List[str]) -> int:
    """Return count of rows whose value is NOT in the allowed set."""
    placeholders = ", ".join(["%s"] * len(allowed))
    row = conn.execute(
        f'SELECT COUNT(*) FROM public."{table}" WHERE "{col}" IS NOT NULL AND "{col}" NOT IN ({placeholders})',
        allowed
    ).fetchone()
    return row[0] if row else 0


# ---------------------------------------------------------------------------
# Main audit logic
# ---------------------------------------------------------------------------

class AuditResult:
    """Collector for all per-table, per-constraint audit findings."""

    def __init__(self) -> None:
        self.tables: Dict[str, Dict] = {}   # table_name -> findings dict

    def add_table(self, table_name: str, exists: bool, row_count: int = 0) -> None:
        self.tables[table_name] = {
            "exists":        exists,
            "row_count":     row_count,
            "columns":       {},  # col_name -> {expected, actual, issue}
            "pks":           [],  # list of pk finding dicts
            "uniques":       [],
            "fks":           [],
            "checks":        [],
            "not_nulls":     [],
        }

    def add_column(self, table: str, col: str, expected_family: str,
                   actual_type: Optional[str], compatible: bool, issue: str = "") -> None:
        self.tables[table]["columns"][col] = {
            "expected_family": expected_family,
            "actual_type":     actual_type,
            "compatible":      compatible,
            "issue":           issue,
        }

    def add_constraint(self, table: str, category: str, finding: Dict) -> None:
        self.tables[table][category].append(finding)


def run_audit(conn: "psycopg.Connection", verbose: bool = False) -> AuditResult:
    result = AuditResult()
    existing_tables = set(get_existing_tables(conn))

    print(f"\n[AUDIT] Found {len(existing_tables)} tables in public schema.\n")

    for table_name, spec in SCHEMA_REFERENCE.items():
        inferred_flag = " *(unverified)*" if spec.get("inferred") else ""
        if verbose:
            print(f"  Auditing: {table_name}{inferred_flag}")

        exists = table_name in existing_tables
        row_count = get_row_count(conn, table_name) if exists else 0
        result.add_table(table_name, exists, row_count)

        if not exists:
            print(f"  [MISSING] Table '{table_name}' does not exist in the database.")
            continue

        actual_columns = get_columns(conn, table_name)
        existing_constraints = get_constraints(conn, table_name)

        existing_pk_cols  = set()
        existing_uq_sets  = []
        existing_fk_names = []
        for c in existing_constraints:
            if c["type"] == "p":
                existing_pk_cols = set(c["cols"])
            elif c["type"] == "u":
                existing_uq_sets.append(frozenset(c["cols"]))
            elif c["type"] == "f":
                existing_fk_names.append((frozenset(c["cols"]), c["ref_table"]))

        # --- Primary key ---
        pk_col = spec.get("pk")
        if pk_col:
            pk_family = spec.get("pk_type", "integer")
            pk_exists_already = pk_col in existing_pk_cols

            if pk_col not in actual_columns:
                result.add_constraint(table_name, "pks", {
                    "col": pk_col, "status": "MISSING_COLUMN",
                    "detail": f"Column '{pk_col}' not found in table.",
                })
            else:
                actual_type = actual_columns[pk_col]["data_type"]
                compatible  = types_compatible(actual_type, pk_family)
                null_count  = count_nulls(conn, table_name, pk_col) if not pk_exists_already else 0
                dup_count   = count_duplicates(conn, table_name, [pk_col]) if not pk_exists_already else 0

                status = "ALREADY_EXISTS" if pk_exists_already else (
                    "SAFE"     if (compatible and null_count == 0 and dup_count == 0) else
                    "BLOCKED"
                )
                detail_parts = []
                if not compatible:
                    detail_parts.append(f"type incompatible: expected {pk_family}, got {actual_type}")
                if null_count:
                    detail_parts.append(f"{null_count} NULL value(s)")
                if dup_count:
                    detail_parts.append(f"{dup_count} duplicate group(s)")

                result.add_constraint(table_name, "pks", {
                    "col":      pk_col,
                    "status":   status,
                    "type_ok":  compatible,
                    "nulls":    null_count,
                    "dups":     dup_count,
                    "detail":   "; ".join(detail_parts) if detail_parts else "OK",
                })

        # --- Unique constraints ---
        for uk_cols in spec.get("unique", []):
            uq_set = frozenset(uk_cols)
            already_exists = (uq_set in existing_uq_sets) or (uq_set == existing_pk_cols)

            missing_cols = [c for c in uk_cols if c not in actual_columns]
            if missing_cols:
                result.add_constraint(table_name, "uniques", {
                    "cols": uk_cols, "status": "MISSING_COLUMN",
                    "detail": f"Column(s) missing: {missing_cols}",
                })
                continue

            if already_exists:
                result.add_constraint(table_name, "uniques", {
                    "cols": uk_cols, "status": "ALREADY_EXISTS", "detail": "OK",
                })
                continue

            dup_count = count_duplicates(conn, table_name, uk_cols)
            null_counts = {c: count_nulls(conn, table_name, c) for c in uk_cols}
            status = "SAFE" if dup_count == 0 else "BLOCKED"
            detail_parts = []
            if dup_count:
                detail_parts.append(f"{dup_count} duplicate group(s)")
            result.add_constraint(table_name, "uniques", {
                "cols":   uk_cols,
                "status": status,
                "dups":   dup_count,
                "detail": "; ".join(detail_parts) if detail_parts else "OK",
            })

        # --- Foreign keys ---
        for fk in spec.get("fks", []):
            fk_col      = fk["col"]
            ref_table   = fk["ref_table"]
            ref_col     = fk["ref_col"]
            fk_note     = fk.get("note", "")
            fk_verified = fk.get("verified", True)

            fk_set = frozenset([fk_col])
            already_exists = any(
                fk_set == cols and ref == ref_table
                for cols, ref in existing_fk_names
            )

            if already_exists:
                result.add_constraint(table_name, "fks", {
                    "col": fk_col, "ref_table": ref_table, "ref_col": ref_col,
                    "status": "ALREADY_EXISTS", "detail": "OK", "note": fk_note,
                })
                continue

            if fk_col not in actual_columns:
                result.add_constraint(table_name, "fks", {
                    "col": fk_col, "ref_table": ref_table, "ref_col": ref_col,
                    "status": "MISSING_COLUMN",
                    "detail": f"Column '{fk_col}' not found.",
                    "note": fk_note,
                })
                continue

            ref_exists = ref_table in existing_tables
            if not ref_exists:
                result.add_constraint(table_name, "fks", {
                    "col": fk_col, "ref_table": ref_table, "ref_col": ref_col,
                    "status": "MISSING_REF_TABLE",
                    "detail": f"Referenced table '{ref_table}' does not exist.",
                    "note": fk_note,
                })
                continue

            orphan_count = count_orphans(conn, table_name, fk_col, ref_table, ref_col)
            inferred_note = " (unverified)" if not fk_verified else ""
            status = "SAFE" if orphan_count == 0 else "BLOCKED_ORPHANS"
            result.add_constraint(table_name, "fks", {
                "col":        fk_col,
                "ref_table":  ref_table,
                "ref_col":    ref_col,
                "status":     status,
                "orphans":    orphan_count,
                "detail":     f"OK{inferred_note}" if orphan_count == 0 else f"{orphan_count} orphan row(s)",
                "note":       fk_note,
                "verified":   fk_verified,
            })

        # --- CHECK constraints ---
        for chk in spec.get("checks", []):
            col        = chk["col"]
            allowed    = chk["values"]
            inferred   = chk.get("inferred", False)

            if col not in actual_columns:
                result.add_constraint(table_name, "checks", {
                    "col": col, "status": "MISSING_COLUMN",
                    "detail": f"Column '{col}' not found.",
                    "inferred": inferred,
                })
                continue

            bad_count = check_values_in_set(conn, table_name, col, allowed)
            actual_vals = get_distinct_values(conn, table_name, col)
            extra_vals  = [v for v in actual_vals if v not in allowed]

            if bad_count == 0 and not extra_vals:
                status = "SAFE"
                detail = "All values within allowed set."
            elif bad_count == 0 and extra_vals and inferred:
                status = "SKIPPED_INFERRED"
                detail = f"Inferred values observed beyond reference: {extra_vals[:10]}. Not applying."
            elif bad_count > 0:
                status = "BLOCKED_DATA"
                detail = f"{bad_count} row(s) with values outside allowed set."
            else:
                status = "SAFE"
                detail = "All values within allowed set."

            result.add_constraint(table_name, "checks", {
                "col":       col,
                "status":    status,
                "allowed":   allowed,
                "actual":    actual_vals,
                "bad_count": bad_count,
                "detail":    detail,
                "inferred":  inferred,
            })

        # --- NOT NULL (informational only in audit — not applied here) ---
        for col in spec.get("not_null", []):
            if col not in actual_columns:
                result.add_constraint(table_name, "not_nulls", {
                    "col": col, "status": "MISSING_COLUMN", "nulls": 0,
                })
                continue
            is_already_nn = actual_columns[col]["is_nullable"] == "NO"
            if is_already_nn:
                result.add_constraint(table_name, "not_nulls", {
                    "col": col, "status": "ALREADY_EXISTS", "nulls": 0,
                })
                continue
            null_count = count_nulls(conn, table_name, col)
            status = "SAFE" if null_count == 0 else "BLOCKED"
            result.add_constraint(table_name, "not_nulls", {
                "col": col, "status": status, "nulls": null_count,
            })

    return result


# ---------------------------------------------------------------------------
# Report generation
# ---------------------------------------------------------------------------

STATUS_EMOJI = {
    "ALREADY_EXISTS":   "✅",
    "SAFE":             "🟢",
    "BLOCKED":          "🔴",
    "BLOCKED_ORPHANS":  "🔴",
    "BLOCKED_DATA":     "🔴",
    "SKIPPED_INFERRED": "⚠️",
    "MISSING_COLUMN":   "⛔",
    "MISSING_REF_TABLE":"⛔",
}


def generate_reconciliation_report(result: AuditResult, report_path: Path,
                                   post_migration: bool = False) -> None:
    report_path.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    mode = "Post-Migration Validation" if post_migration else "Pre-Migration Audit"

    lines: List[str] = []
    lines.append(f"# Schema Reconciliation Report — {mode}")
    lines.append(f"\n**Generated:** {ts}  ")
    lines.append("**Target:** `uatlive_local` (local Docker PostgreSQL)  ")
    lines.append("**Reference:** `Schema/uatlive_schema.sql`  ")
    lines.append("\n---\n")

    # Summary counts
    total_tables    = len(result.tables)
    missing_tables  = sum(1 for t in result.tables.values() if not t["exists"])
    present_tables  = total_tables - missing_tables

    pk_safe     = pk_exists   = pk_blocked = pk_missing = 0
    fk_safe     = fk_exists   = fk_blocked = fk_missing = 0
    uq_safe     = uq_exists   = uq_blocked = uq_missing = 0
    chk_safe    = chk_skip    = chk_blocked= chk_missing = 0
    nn_safe     = nn_exists   = nn_blocked = nn_missing  = 0

    for tdata in result.tables.values():
        for pk in tdata["pks"]:
            s = pk["status"]
            if s == "ALREADY_EXISTS": pk_exists  += 1
            elif s == "SAFE":         pk_safe    += 1
            elif s == "BLOCKED":      pk_blocked += 1
            else:                     pk_missing += 1
        for fk in tdata["fks"]:
            s = fk["status"]
            if s == "ALREADY_EXISTS":            fk_exists  += 1
            elif s == "SAFE":                    fk_safe    += 1
            elif s in ("BLOCKED_ORPHANS",):      fk_blocked += 1
            else:                                fk_missing += 1
        for uq in tdata["uniques"]:
            s = uq["status"]
            if s == "ALREADY_EXISTS": uq_exists  += 1
            elif s == "SAFE":         uq_safe    += 1
            elif s == "BLOCKED":      uq_blocked += 1
            else:                     uq_missing += 1
        for chk in tdata["checks"]:
            s = chk["status"]
            if s == "SAFE":              chk_safe    += 1
            elif s == "SKIPPED_INFERRED":chk_skip    += 1
            elif s in ("BLOCKED_DATA",): chk_blocked += 1
            else:                        chk_missing += 1
        for nn in tdata["not_nulls"]:
            s = nn["status"]
            if s == "ALREADY_EXISTS": nn_exists  += 1
            elif s == "SAFE":         nn_safe    += 1
            elif s == "BLOCKED":      nn_blocked += 1
            else:                     nn_missing += 1

    lines.append("## Executive Summary\n")
    lines.append(f"| Category | Total | Already Exists | Safe to Add | Blocked | Missing/Error |")
    lines.append(f"|---|---|---|---|---|---|")
    lines.append(f"| **Tables**         | {total_tables} | {present_tables} | — | — | {missing_tables} |")
    lines.append(f"| **Primary Keys**   | {pk_safe+pk_exists+pk_blocked+pk_missing} | {pk_exists} | {pk_safe} | {pk_blocked} | {pk_missing} |")
    lines.append(f"| **Foreign Keys**   | {fk_safe+fk_exists+fk_blocked+fk_missing} | {fk_exists} | {fk_safe} | {fk_blocked} | {fk_missing} |")
    lines.append(f"| **Unique Keys**    | {uq_safe+uq_exists+uq_blocked+uq_missing} | {uq_exists} | {uq_safe} | {uq_blocked} | {uq_missing} |")
    lines.append(f"| **CHECK**          | {chk_safe+chk_skip+chk_blocked+chk_missing} | — | {chk_safe} | {chk_blocked} | {chk_skip} skipped (inferred) |")
    lines.append(f"| **NOT NULL**       | {nn_safe+nn_exists+nn_blocked+nn_missing} | {nn_exists} | {nn_safe} | {nn_blocked} | {nn_missing} |")
    lines.append("\n---\n")

    lines.append("## Per-Table Detail\n")

    for table_name, tdata in result.tables.items():
        inferred_badge = " *(unverified — was empty in snapshot)*" if SCHEMA_REFERENCE[table_name].get("inferred") else ""
        lines.append(f"### `{table_name}`{inferred_badge}\n")

        if not tdata["exists"]:
            lines.append("> ⛔ **Table does not exist in the database. All constraints skipped.**\n")
            continue

        lines.append(f"- **Row count:** {tdata['row_count']:,}")

        # Primary keys
        if tdata["pks"]:
            lines.append("\n#### Primary Key\n")
            lines.append("| Column | Status | Detail |")
            lines.append("|---|---|---|")
            for pk in tdata["pks"]:
                em = STATUS_EMOJI.get(pk["status"], "❓")
                lines.append(f"| `{pk['col']}` | {em} {pk['status']} | {pk.get('detail','—')} |")

        # Unique constraints
        if tdata["uniques"]:
            lines.append("\n#### Unique Constraints\n")
            lines.append("| Column(s) | Status | Detail |")
            lines.append("|---|---|---|")
            for uq in tdata["uniques"]:
                em = STATUS_EMOJI.get(uq["status"], "❓")
                cols_str = ", ".join(f"`{c}`" for c in uq["cols"])
                lines.append(f"| {cols_str} | {em} {uq['status']} | {uq.get('detail','—')} |")

        # Foreign keys
        if tdata["fks"]:
            lines.append("\n#### Foreign Keys\n")
            lines.append("| Column | References | Status | Orphans | Note |")
            lines.append("|---|---|---|---|---|")
            for fk in tdata["fks"]:
                em = STATUS_EMOJI.get(fk["status"], "❓")
                ref = f"`{fk['ref_table']}.{fk['ref_col']}`"
                orphans = fk.get("orphans", "—")
                note = fk.get("note", "—")
                if not fk.get("verified", True):
                    note += " ⚠️ unverified"
                lines.append(f"| `{fk['col']}` | {ref} | {em} {fk['status']} | {orphans} | {note} |")

        # CHECK constraints
        if tdata["checks"]:
            lines.append("\n#### CHECK Constraints\n")
            lines.append("| Column | Status | Inferred? | Detail |")
            lines.append("|---|---|---|---|")
            for chk in tdata["checks"]:
                em = STATUS_EMOJI.get(chk["status"], "❓")
                inf = "⚠️ Yes" if chk.get("inferred") else "No"
                lines.append(f"| `{chk['col']}` | {em} {chk['status']} | {inf} | {chk.get('detail','—')} |")

        # NOT NULL
        blocked_nns = [nn for nn in tdata["not_nulls"] if nn["status"] == "BLOCKED"]
        if blocked_nns:
            lines.append("\n#### NOT NULL — Blocked Columns (NULL values found)\n")
            lines.append("| Column | NULL Count |")
            lines.append("|---|---|")
            for nn in blocked_nns:
                lines.append(f"| `{nn['col']}` | {nn['nulls']} |")

        lines.append("")

    lines.append("---\n")
    lines.append("## Legend\n")
    lines.append("| Symbol | Meaning |")
    lines.append("|---|---|")
    lines.append("| ✅ ALREADY_EXISTS | Constraint already present in database — no action needed |")
    lines.append("| 🟢 SAFE | Safe to add — data passes all prerequisite checks |")
    lines.append("| 🔴 BLOCKED | Cannot add — data violations found (NULLs, duplicates, orphans) |")
    lines.append("| ⚠️ SKIPPED_INFERRED | Inferred constraint — not applied due to unverifiable definition |")
    lines.append("| ⛔ MISSING_COLUMN / MISSING_REF_TABLE | Column or referenced table absent |")
    lines.append("")

    report_text = "\n".join(lines)
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_text)

    print(f"\n[REPORT] Written to: {report_path}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="UATLive Schema Audit — read-only comparison of schema reference vs live DB"
    )
    parser.add_argument("--post-migration", action="store_true",
                        help="Run in post-migration validation mode")
    parser.add_argument("--json",           action="store_true",
                        help="Output machine-readable JSON instead of Markdown report")
    parser.add_argument("--verbose",        action="store_true",
                        help="Print per-table progress during audit")
    args = parser.parse_args()

    project_root = locate_project_root()
    load_env(project_root)

    schema_sql = project_root / "Schema" / "uatlive_schema.sql"
    if not schema_sql.exists():
        print(f"[ERROR] Schema reference file not found: {schema_sql}", file=sys.stderr)
        print("        Expected location: Schema/uatlive_schema.sql", file=sys.stderr)
        sys.exit(1)

    dsn = build_dsn()
    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("HOST_DB_PORT", "5434")
    db   = os.getenv("POSTGRES_DB", "uatlive_local")

    print("=" * 72)
    print(" UATLive Schema Audit Utility")
    print(f" Target:  {db} @ {host}:{port}")
    print(f" Mode:    {'Post-Migration Validation' if args.post_migration else 'Pre-Migration Audit'}")
    print("=" * 72)

    try:
        with psycopg.connect(dsn) as conn:
            verify_local_target(conn)
            print(f"[OK] Connected to local database: {db}\n")
            audit_result = run_audit(conn, verbose=args.verbose)
    except psycopg.OperationalError as e:
        print(f"[ERROR] Cannot connect to database: {e}", file=sys.stderr)
        sys.exit(1)
    except PermissionError as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        sys.exit(1)

    if args.json:
        # Serialise — convert frozensets/sets to lists
        def serialise(obj):
            if isinstance(obj, (set, frozenset)):
                return list(obj)
            raise TypeError(f"Not serialisable: {type(obj)}")
        print(json.dumps(
            {t: d for t, d in audit_result.tables.items()},
            default=serialise, indent=2
        ))
    else:
        report_path = project_root / "reports" / "schema_reconciliation_report.md"
        generate_reconciliation_report(audit_result, report_path,
                                       post_migration=args.post_migration)

        # Console summary
        total = sum(1 for t in audit_result.tables.values() if t["exists"])
        safe_fks = sum(
            1 for t in audit_result.tables.values()
            for fk in t["fks"] if fk["status"] == "SAFE"
        )
        blocked_fks = sum(
            1 for t in audit_result.tables.values()
            for fk in t["fks"] if fk["status"] in ("BLOCKED_ORPHANS",)
        )
        safe_pks = sum(
            1 for t in audit_result.tables.values()
            for pk in t["pks"] if pk["status"] == "SAFE"
        )

        print(f"\n[SUMMARY]")
        print(f"  Tables present:   {total} / {len(SCHEMA_REFERENCE)}")
        print(f"  PKs safe to add:  {safe_pks}")
        print(f"  FKs safe to add:  {safe_fks}  |  blocked by orphans: {blocked_fks}")
        print(f"\nReview {report_path} before running apply_schema_constraints.py")


if __name__ == "__main__":
    main()
