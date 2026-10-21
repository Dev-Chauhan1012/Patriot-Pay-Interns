#!/usr/bin/env python3
"""
UATLive Schema Audit Utility (Official PostgreSQL Schema Edition)
================================================================
Compares the authoritative official schema (Schema/uatlive-schema.sql /
Schema/official_schema_model.json) against the target PostgreSQL database
and produces a comprehensive schema reconciliation report without modifying data.

Target Databases:
    uatlive_test   - Disposable verification test database
    uatlive_local  - Local development database

Usage:
    python scripts/audit_schema.py                         # Audit default uatlive_local
    python scripts/audit_schema.py --db-name uatlive_test  # Audit disposable test DB
    python scripts/audit_schema.py --post-migration        # Post-migration validation
    python scripts/audit_schema.py --json                  # Output JSON

This script is strictly read-only. No DDL or DML is executed.
"""

import argparse
import datetime
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

# ---------------------------------------------------------------------------
# Dependency imports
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
# Project root and Environment setup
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


def build_dsn(db_name: Optional[str] = None) -> str:
    db = db_name or os.getenv("POSTGRES_DB", "uatlive_local")
    user = os.getenv("POSTGRES_USER", "postgres")
    password = os.getenv("POSTGRES_PASSWORD", "postgres")
    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("HOST_DB_PORT", "5434")
    return f"host={host} port={port} dbname={db} user={user} password={password}"


def verify_local_target(conn: "psycopg.Connection") -> None:
    """Refuse to run against anything that is not the intended local dev/test database."""
    row = conn.execute("SELECT current_database(), inet_server_addr(), inet_server_port()").fetchone()
    db_name, server_addr, server_port = row
    addr_str = str(server_addr) if server_addr else "localhost"

    is_local_db = (
        "uatlive_local" in db_name
        or "uatlive_test" in db_name
        or db_name.endswith("_local")
        or db_name.endswith("_test")
        or db_name.endswith("_dev")
    )
    is_local_host = (
        server_addr is None
        or addr_str in ("127.0.0.1", "::1", "", "localhost")
        or addr_str.startswith("172.")      # Docker bridge
        or addr_str.startswith("10.")       # Docker network
        or addr_str.startswith("192.168.")  # Local LAN / Docker desktop
    )

    if not (is_local_db and is_local_host):
        raise PermissionError(
            f"SAFETY CHECK FAILED: Connected to '{db_name}' at '{addr_str}:{server_port}'. "
            "Audit is restricted to local development/test databases. "
            "Never connect to production or remote UAT."
        )


# ---------------------------------------------------------------------------
# Official Schema Model Loading
# ---------------------------------------------------------------------------

def load_official_model(project_root: Optional[Path] = None) -> Dict[str, Any]:
    root = project_root or locate_project_root()
    model_path = root / "Schema" / "official_schema_model.json"
    if not model_path.exists():
        raise FileNotFoundError(f"Official schema model not found: {model_path}")
    with open(model_path, "r", encoding="utf-8") as f:
        return json.load(f)


OFFICIAL_MODEL = load_official_model()

# Type compatibility groupings
TYPE_FAMILIES: Dict[str, List[str]] = {
    "integer":          ["integer", "int4", "int", "serial"],
    "bigint":           ["bigint", "int8", "bigserial"],
    "smallint":         ["smallint", "int2"],
    "text":             ["text", "character varying", "varchar", "char", "bpchar"],
    "character varying":["character varying", "varchar", "text"],
    "boolean":          ["boolean", "bool"],
    "numeric":          ["numeric", "decimal", "real", "double precision", "float4", "float8"],
    "timestamp with time zone": ["timestamp with time zone", "timestamptz"],
    "timestamp without time zone": ["timestamp without time zone", "timestamp"],
    "date":             ["date"],
    "time without time zone": ["time without time zone", "time with time zone", "time"],
    "jsonb":            ["jsonb", "json"],
    "uuid":             ["uuid"],
    "date[]":           ["date[]", "array"],
}

def types_compatible(actual: str, expected: str) -> bool:
    act = actual.lower()
    exp = expected.lower()
    if act == exp:
        return True
    candidates = TYPE_FAMILIES.get(exp, [exp])
    return any(c in act for c in candidates)


# Construct backwards-compatible SCHEMA_REFERENCE dictionary for callers
def build_schema_reference() -> Dict[str, Dict[str, Any]]:
    ref: Dict[str, Dict[str, Any]] = {}
    for table, tinfo in OFFICIAL_MODEL["tables"].items():
        ref[table] = {
            "pk": OFFICIAL_MODEL["pks"].get(table, {}).get("col", "id"),
            "pk_type": "bigint" if table == "communication_templates" else "integer",
            "unique": [u["columns"] for u in OFFICIAL_MODEL["unique_constraints"] if u["table"] == table],
            "fks": [
                {
                    "col": fk["column"],
                    "conname": fk["conname"],
                    "ref_table": fk["ref_table"],
                    "ref_col": fk["ref_column"],
                    "deferrable": fk.get("deferrable", True),
                    "verified": True,
                }
                for fk in OFFICIAL_MODEL["fks"]
                if fk["table"] == table
            ],
            "checks": [
                {"name": c["name"], "expr": c["expr"], "inferred": False}
                for c in OFFICIAL_MODEL["check_constraints"]
                if c["table"] == table
            ],
            "not_null": [c["name"] for c in tinfo["columns"] if c["not_null"]],
            "identity": table in OFFICIAL_MODEL["identities"],
            "generated_cols": [c for c in tinfo["columns"] if c.get("generated")],
            "indexes": [idx for idx in OFFICIAL_MODEL["indexes"] if idx["table"] == table],
        }
    return ref

SCHEMA_REFERENCE = build_schema_reference()


# ---------------------------------------------------------------------------
# Database Catalog Inspection
# ---------------------------------------------------------------------------

def get_existing_tables(conn: "psycopg.Connection", schema: str = "public") -> List[str]:
    rows = conn.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = %s AND table_type = 'BASE TABLE' ORDER BY table_name",
        (schema,)
    ).fetchall()
    return [r[0] for r in rows]


def get_columns(conn: "psycopg.Connection", table: str, schema: str = "public") -> Dict[str, Dict]:
    rows = conn.execute(
        """
        SELECT column_name,
               data_type,
               udt_name,
               character_maximum_length,
               is_nullable,
               is_identity,
               identity_generation,
               is_generated,
               generation_expression,
               column_default
        FROM information_schema.columns
        WHERE table_schema = %s AND table_name = %s
        ORDER BY ordinal_position
        """,
        (schema, table)
    ).fetchall()
    result = {}
    for r in rows:
        result[r[0]] = {
            "data_type": r[1],
            "udt_name": r[2],
            "char_max_len": r[3],
            "is_nullable": r[4],
            "is_identity": r[5],
            "identity_generation": r[6],
            "is_generated": r[7],
            "gen_expr": r[8],
            "default": r[9],
        }
    return result


def get_constraints(conn: "psycopg.Connection", table: str, schema: str = "public") -> List[Dict]:
    rows = conn.execute(
        """
        SELECT c.conname,
               c.contype,
               c.condeferrable,
               c.condeferred,
               array_agg(a.attname ORDER BY array_position(c.conkey, a.attnum)) AS cols,
               fc.relname AS ref_table,
               array_agg(fa.attname ORDER BY array_position(c.confkey, fa.attnum)) FILTER (WHERE fa.attname IS NOT NULL) AS ref_cols,
               pg_get_expr(c.conbin, c.conrelid) AS expr
        FROM pg_constraint c
        JOIN pg_class rel ON rel.oid = c.conrelid
        JOIN pg_namespace ns  ON ns.oid  = rel.relnamespace
        JOIN pg_attribute a   ON a.attrelid = c.conrelid AND a.attnum = ANY(c.conkey)
        LEFT JOIN pg_class fc ON fc.oid = c.confrelid
        LEFT JOIN pg_attribute fa ON fa.attrelid = c.confrelid AND fa.attnum = ANY(c.confkey)
        WHERE ns.nspname = %s AND rel.relname = %s
        GROUP BY c.conname, c.contype, c.condeferrable, c.condeferred, fc.relname, c.conbin, c.conrelid
        ORDER BY c.contype, c.conname
        """,
        (schema, table)
    ).fetchall()
    result = []
    for r in rows:
        result.append({
            "name": r[0],
            "type": r[1],
            "deferrable": r[2],
            "deferred": r[3],
            "cols": r[4] or [],
            "ref_table": r[5],
            "ref_cols": r[6] or [],
            "expr": r[7],
        })
    return result


def get_indexes(conn: "psycopg.Connection", table: str, schema: str = "public") -> Dict[str, Dict]:
    rows = conn.execute(
        """
        SELECT indexname, indexdef
        FROM pg_indexes
        WHERE schemaname = %s AND tablename = %s
        """,
        (schema, table)
    ).fetchall()
    return {r[0]: {"indexdef": r[1]} for r in rows}


def count_nulls(conn: "psycopg.Connection", table: str, col: str) -> int:
    row = conn.execute(f'SELECT COUNT(*) FROM public."{table}" WHERE "{col}" IS NULL').fetchone()
    return row[0] if row else 0


def count_duplicates(conn: "psycopg.Connection", table: str, cols: List[str]) -> int:
    col_list = ", ".join(f'"{c}"' for c in cols)
    where_clause = " AND ".join(f'"{c}" IS NOT NULL' for c in cols)
    sql = f"""
        SELECT COUNT(*) FROM (
            SELECT {col_list}
            FROM public."{table}"
            WHERE {where_clause}
            GROUP BY {col_list}
            HAVING COUNT(*) > 1
        ) dups
    """
    row = conn.execute(sql).fetchone()
    return row[0] if row else 0


def count_orphans(conn: "psycopg.Connection", child_table: str, child_col: str,
                  parent_table: str, parent_col: str) -> int:
    sql = f"""
        SELECT COUNT(*) FROM public."{child_table}" c
        WHERE c."{child_col}" IS NOT NULL
          AND NOT EXISTS (
              SELECT 1 FROM public."{parent_table}" p
              WHERE p."{parent_col}" = c."{child_col}"
          )
    """
    row = conn.execute(sql).fetchone()
    return row[0] if row else 0


def count_check_violations(conn: "psycopg.Connection", table: str, expr: str) -> int:
    sql = f'SELECT COUNT(*) FROM public."{table}" WHERE NOT ({expr})'
    try:
        row = conn.execute(sql).fetchone()
        return row[0] if row else 0
    except Exception:
        return -1


def get_row_count(conn: "psycopg.Connection", table: str) -> int:
    row = conn.execute(f'SELECT COUNT(*) FROM public."{table}"').fetchone()
    return row[0] if row else 0


# ---------------------------------------------------------------------------
# Audit Execution
# ---------------------------------------------------------------------------

class AuditResult:
    def __init__(self, db_name: str) -> None:
        self.db_name = db_name
        self.tables: Dict[str, Dict] = {}
        self.stats = {
            "tables_total": 42,
            "tables_present": 0,
            "identities_ok": 0,
            "identities_missing": 0,
            "generated_ok": 0,
            "generated_missing": 0,
            "pks_ok": 0,
            "pks_missing": 0,
            "fks_ok": 0,
            "fks_missing": 0,
            "fks_non_deferred": 0,
            "uniques_ok": 0,
            "uniques_missing": 0,
            "checks_ok": 0,
            "checks_missing": 0,
            "obsolete_checks": 0,
            "indexes_ok": 0,
            "indexes_missing": 0,
        }

    def add_table(self, table_name: str, exists: bool, row_count: int = 0) -> None:
        self.tables[table_name] = {
            "exists": exists,
            "row_count": row_count,
            "columns": {},
            "identity": None,
            "generated": [],
            "pks": [],
            "uniques": [],
            "fks": [],
            "checks": [],
            "obsolete_checks": [],
            "indexes": [],
            "not_nulls": [],
        }


def run_audit(conn: "psycopg.Connection", db_name: str, verbose: bool = False) -> AuditResult:
    result = AuditResult(db_name)
    existing_tables = set(get_existing_tables(conn))

    official_check_names = {(c["table"], c["name"]) for c in OFFICIAL_MODEL["check_constraints"]}
    official_unique_names = {(u["table"], u["conname"]) for u in OFFICIAL_MODEL["unique_constraints"]}

    print(f"\n[AUDIT] Starting official audit on database '{db_name}'.")
    print(f"        Catalog tables found: {len(existing_tables)}\n")

    for table_name, tspec in OFFICIAL_MODEL["tables"].items():
        exists = table_name in existing_tables
        row_count = get_row_count(conn, table_name) if exists else 0
        result.add_table(table_name, exists, row_count)

        if not exists:
            if verbose:
                print(f"  [MISSING TABLE] {table_name}")
            continue

        result.stats["tables_present"] += 1
        t_entry = result.tables[table_name]
        actual_columns = get_columns(conn, table_name)
        existing_constraints = get_constraints(conn, table_name)
        existing_indexes = get_indexes(conn, table_name)

        # 1. Identity Check
        id_col = actual_columns.get("id")
        has_identity = (id_col is not None and id_col.get("is_identity") == "YES")
        t_entry["identity"] = {
            "status": "OK" if has_identity else "MISSING",
            "generation": id_col.get("identity_generation") if id_col else None,
        }
        if has_identity:
            result.stats["identities_ok"] += 1
        else:
            result.stats["identities_missing"] += 1

        # 2. Generated Columns Check
        expected_gen_cols = [c for c in tspec["columns"] if c.get("generated")]
        for gen_col in expected_gen_cols:
            col_name = gen_col["name"]
            act_col = actual_columns.get(col_name)
            is_gen_always = (act_col is not None and act_col.get("is_generated") == "ALWAYS")
            t_entry["generated"].append({
                "column": col_name,
                "status": "OK" if is_gen_always else "NOT_GENERATED",
                "actual_gen": act_col.get("is_generated") if act_col else None,
            })
            if is_gen_always:
                result.stats["generated_ok"] += 1
            else:
                result.stats["generated_missing"] += 1

        # 3. Columns & Varchar Length Check
        for exp_col in tspec["columns"]:
            cname = exp_col["name"]
            act = actual_columns.get(cname)
            if not act:
                t_entry["columns"][cname] = {"status": "MISSING_COLUMN"}
                continue

            comp = types_compatible(act["data_type"], exp_col["type"])
            # Length check for varchar
            len_issue = None
            if "varchar" in exp_col["type"] or "character varying" in exp_col["type"]:
                exp_len = None
                # parse varchar(N)
                if "(" in exp_col["type"]:
                    try:
                        exp_len = int(exp_col["type"].split("(")[1].split(")")[0])
                    except ValueError:
                        pass
                act_len = act["char_max_len"]
                if exp_len and act_len and act_len != exp_len:
                    len_issue = f"length mismatch: expected varchar({exp_len}), got varchar({act_len})"

            t_entry["columns"][cname] = {
                "status": "OK" if comp and not len_issue else "TYPE_MISMATCH",
                "expected": exp_col["type"],
                "actual": act["data_type"],
                "char_max_len": act["char_max_len"],
                "issue": len_issue,
            }

        # 4. Primary Key
        pk_info = OFFICIAL_MODEL["pks"].get(table_name)
        if pk_info:
            exp_pk_col = pk_info["col"]
            actual_pk = next((c for c in existing_constraints if c["type"] == "p"), None)
            if actual_pk and exp_pk_col in actual_pk["cols"]:
                t_entry["pks"].append({
                    "col": exp_pk_col, "conname": actual_pk["name"], "status": "ALREADY_EXISTS"
                })
                result.stats["pks_ok"] += 1
            else:
                nulls = count_nulls(conn, table_name, exp_pk_col) if exp_pk_col in actual_columns else 0
                dups = count_duplicates(conn, table_name, [exp_pk_col]) if exp_pk_col in actual_columns else 0
                status = "SAFE" if (nulls == 0 and dups == 0) else "BLOCKED"
                t_entry["pks"].append({
                    "col": exp_pk_col, "status": status, "nulls": nulls, "dups": dups
                })
                result.stats["pks_missing"] += 1

        # 5. Unique Constraints
        table_uqs = [u for u in OFFICIAL_MODEL["unique_constraints"] if u["table"] == table_name]
        for u in table_uqs:
            conname = u["conname"]
            cols = u["columns"]
            act_uq = next((c for c in existing_constraints if c["type"] == "u" and set(c["cols"]) == set(cols)), None)
            if act_uq:
                t_entry["uniques"].append({
                    "conname": conname, "cols": cols, "status": "ALREADY_EXISTS", "act_name": act_uq["name"]
                })
                result.stats["uniques_ok"] += 1
            else:
                dups = count_duplicates(conn, table_name, cols) if all(c in actual_columns for c in cols) else 0
                status = "SAFE" if dups == 0 else "BLOCKED"
                t_entry["uniques"].append({
                    "conname": conname, "cols": cols, "status": status, "dups": dups
                })
                result.stats["uniques_missing"] += 1

        # 6. Foreign Keys
        table_fks = [fk for fk in OFFICIAL_MODEL["fks"] if fk["table"] == table_name]
        for fk in table_fks:
            col = fk["column"]
            ref_t = fk["ref_table"]
            ref_c = fk["ref_column"]
            conname = fk["conname"]

            act_fk = next(
                (c for c in existing_constraints if c["type"] == "f" and col in c["cols"] and c["ref_table"] == ref_t),
                None
            )
            if act_fk:
                is_deferred = act_fk["deferrable"] and act_fk["deferred"]
                t_entry["fks"].append({
                    "col": col, "ref_table": ref_t, "ref_col": ref_c, "conname": conname,
                    "status": "ALREADY_EXISTS" if is_deferred else "NON_DEFERRED",
                    "act_name": act_fk["name"], "deferrable": is_deferred,
                })
                if is_deferred:
                    result.stats["fks_ok"] += 1
                else:
                    result.stats["fks_non_deferred"] += 1
            else:
                orphans = count_orphans(conn, table_name, col, ref_t, ref_c) if col in actual_columns else 0
                status = "SAFE" if orphans == 0 else "BLOCKED_ORPHANS"
                t_entry["fks"].append({
                    "col": col, "ref_table": ref_t, "ref_col": ref_c, "conname": conname,
                    "status": status, "orphans": orphans
                })
                result.stats["fks_missing"] += 1

        # 7. CHECK Constraints & Obsolete Check Detection
        table_chks = [c for c in OFFICIAL_MODEL["check_constraints"] if c["table"] == table_name]
        for chk in table_chks:
            cname = chk["name"]
            expr = chk["expr"]
            act_chk = next((c for c in existing_constraints if c["type"] == "c" and c["name"] == cname), None)
            if act_chk:
                t_entry["checks"].append({
                    "name": cname, "expr": expr, "status": "ALREADY_EXISTS"
                })
                result.stats["checks_ok"] += 1
            else:
                viols = count_check_violations(conn, table_name, expr)
                status = "SAFE" if viols == 0 else "BLOCKED_DATA"
                t_entry["checks"].append({
                    "name": cname, "expr": expr, "status": status, "violations": viols
                })
                result.stats["checks_missing"] += 1

        # Detect obsolete checks on this table
        for c in existing_constraints:
            if c["type"] == "c" and (table_name, c["name"]) not in official_check_names:
                t_entry["obsolete_checks"].append({
                    "name": c["name"], "expr": c["expr"], "status": "OBSOLETE_INFERRED"
                })
                result.stats["obsolete_checks"] += 1

        # 8. Indexes Check
        table_idxs = [idx for idx in OFFICIAL_MODEL["indexes"] if idx["table"] == table_name]
        for idx in table_idxs:
            iname = idx["name"]
            present = iname in existing_indexes
            t_entry["indexes"].append({
                "name": iname, "unique": idx["unique"], "status": "ALREADY_EXISTS" if present else "MISSING"
            })
            if present:
                result.stats["indexes_ok"] += 1
            else:
                result.stats["indexes_missing"] += 1

        if verbose:
            print(f"  Audited: {table_name:32s} (rows: {row_count:6d})")

    return result


# ---------------------------------------------------------------------------
# Report Generation
# ---------------------------------------------------------------------------

def generate_reconciliation_report(result: AuditResult, report_path: Path, post_migration: bool = False) -> None:
    report_path.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    mode = "Post-Migration Validation" if post_migration else "Official Schema Reconciliation Audit"

    s = result.stats
    lines: List[str] = [
        f"# Schema Audit & Reconciliation Report — {mode}",
        f"\n**Target Database:** `{result.db_name}`  ",
        f"**Generated:** {ts}  ",
        "**Authority:** `Schema/uatlive-schema.sql` (Official Native Dump)  ",
        "\n---\n",
        "## 1. Executive Summary\n",
        "| Component | Official Target | In Live Database | Missing / Incompatible | Compliance Status |",
        "| :--- | :--- | :--- | :--- | :--- |",
        f"| **Tables** | 42 | {s['tables_present']} | {42 - s['tables_present']} | {'✅ 100%' if s['tables_present'] == 42 else '🔴 Mismatched'} |",
        f"| **Identity Columns** | 42 | {s['identities_ok']} | {s['identities_missing']} | {'✅ 100%' if s['identities_missing'] == 0 else '🔴 Incomplete'} |",
        f"| **Generated Columns** | 2 | {s['generated_ok']} | {s['generated_missing']} | {'✅ 100%' if s['generated_missing'] == 0 else '🔴 Incomplete'} |",
        f"| **Primary Keys** | 42 | {s['pks_ok']} | {s['pks_missing']} | {'✅ 100%' if s['pks_missing'] == 0 else '🔴 Incomplete'} |",
        f"| **Deferred Foreign Keys** | 65 | {s['fks_ok']} | {s['fks_missing'] + s['fks_non_deferred']} ({s['fks_non_deferred']} non-deferred) | {'✅ 100%' if s['fks_missing'] + s['fks_non_deferred'] == 0 else '🔴 Action Required'} |",
        f"| **Unique Constraints** | 20 | {s['uniques_ok']} | {s['uniques_missing']} | {'✅ 100%' if s['uniques_missing'] == 0 else '🔴 Action Required'} |",
        f"| **CHECK Constraints** | 7 | {s['checks_ok']} | {s['checks_missing']} ({s['obsolete_checks']} obsolete present) | {'✅ 100%' if s['checks_missing'] == 0 and s['obsolete_checks'] == 0 else '🔴 Action Required'} |",
        f"| **Performance Indexes** | 219 | {s['indexes_ok']} | {s['indexes_missing']} | {'✅ 100%' if s['indexes_missing'] == 0 else '🔴 Missing Indexes'} |",
        "\n---\n",
        "## 2. Table-by-Table Detailed Findings\n",
    ]

    for table_name, tdata in sorted(result.tables.items()):
        if not tdata["exists"]:
            lines.append(f"### ❌ Table: `{table_name}` — MISSING\n")
            continue

        id_stat = tdata["identity"]["status"] if tdata["identity"] else "MISSING"
        lines.append(f"### Table: `{table_name}` (Rows: {tdata['row_count']:,})")
        lines.append(f"- **Identity (`id`):** {'✅' if id_stat == 'OK' else '🔴'} {id_stat}")

        # Generated
        for gen in tdata["generated"]:
            lines.append(f"- **Generated Column (`{gen['column']}`):** {'✅' if gen['status'] == 'OK' else '🔴'} {gen['status']}")

        # PK
        for pk in tdata["pks"]:
            lines.append(f"- **Primary Key (`{pk['col']}`):** {'✅' if pk['status'] == 'ALREADY_EXISTS' else '🔴'} {pk['status']}")

        # Uniques
        for u in tdata["uniques"]:
            stat = u["status"]
            icon = "✅" if stat == "ALREADY_EXISTS" else ("🟢" if stat == "SAFE" else "🔴")
            lines.append(f"- **UNIQUE `{u['conname']}`** `({', '.join(u['cols'])})`: {icon} {stat}")

        # Foreign keys
        for fk in tdata["fks"]:
            stat = fk["status"]
            icon = "✅" if stat == "ALREADY_EXISTS" else ("🟢" if stat == "SAFE" else "🔴")
            lines.append(f"- **FK `{fk['conname']}`** `({fk['col']} -> {fk['ref_table']}.{fk['ref_col']})`: {icon} {stat}")

        # Checks
        for chk in tdata["checks"]:
            stat = chk["status"]
            icon = "✅" if stat == "ALREADY_EXISTS" else ("🟢" if stat == "SAFE" else "🔴")
            lines.append(f"- **CHECK `{chk['name']}`**: {icon} {stat}")

        # Obsolete Checks
        if tdata["obsolete_checks"]:
            lines.append(f"- ⚠️ **OBSOLETE INFERRED CHECKS TO DROP:**")
            for ob in tdata["obsolete_checks"]:
                lines.append(f"  - `{ob['name']}`: `{ob['expr']}`")

        # Indexes summary
        missing_idx = [idx["name"] for idx in tdata["indexes"] if idx["status"] == "MISSING"]
        if missing_idx:
            lines.append(f"- ⚠️ **Missing Performance Indexes ({len(missing_idx)}):** `{', '.join(missing_idx)}`")

        lines.append("")

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"\n[REPORT] Saved audit report to: {report_path}")


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Official PostgreSQL Schema Audit Utility")
    parser.add_argument("--db-name", type=str, default=None,
                        help="Database name to audit (default: POSTGRES_DB or uatlive_local)")
    parser.add_argument("--post-migration", action="store_true",
                        help="Run in post-migration validation mode")
    parser.add_argument("--json", action="store_true",
                        help="Output machine-readable JSON")
    parser.add_argument("--verbose", action="store_true",
                        help="Print verbose table progress")
    args = parser.parse_args()

    project_root = locate_project_root()
    load_env(project_root)

    db = args.db_name or os.getenv("POSTGRES_DB", "uatlive_local")
    dsn = build_dsn(db)

    print("=" * 72)
    print(" UATLive Official Schema Audit Utility")
    print(f" Target Database: {db}")
    print(f" Mode:            {'Post-Migration Validation' if args.post_migration else 'Reconciliation Audit'}")
    print("=" * 72)

    try:
        with psycopg.connect(dsn) as conn:
            verify_local_target(conn)
            print(f"[OK] Safety checks passed. Connected to local database: {db}\n")
            audit_result = run_audit(conn, db_name=db, verbose=args.verbose)
    except psycopg.OperationalError as e:
        print(f"[ERROR] Database connection failed: {e}", file=sys.stderr)
        sys.exit(1)
    except PermissionError as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        sys.exit(1)

    if args.json:
        print(json.dumps({
            "db_name": audit_result.db_name,
            "stats": audit_result.stats,
            "tables": audit_result.tables,
        }, indent=2, default=str))
    else:
        report_file = "schema_post_migration_validation.md" if args.post_migration else "schema_reconciliation_report.md"
        report_path = project_root / "reports" / report_file
        generate_reconciliation_report(audit_result, report_path, post_migration=args.post_migration)

        s = audit_result.stats
        print("\n" + "=" * 72)
        print(" AUDIT SUMMARY")
        print("=" * 72)
        print(f"  Database:               {db}")
        print(f"  Tables Present:         {s['tables_present']} / 42")
        print(f"  Identity Columns OK:    {s['identities_ok']} / 42 (missing: {s['identities_missing']})")
        print(f"  Generated Columns OK:   {s['generated_ok']} / 2 (missing: {s['generated_missing']})")
        print(f"  Primary Keys OK:        {s['pks_ok']} / 42 (missing: {s['pks_missing']})")
        print(f"  Deferred FKs OK:        {s['fks_ok']} / 65 (non-deferred: {s['fks_non_deferred']}, missing: {s['fks_missing']})")
        print(f"  Unique Constraints OK:  {s['uniques_ok']} / 20 (missing: {s['uniques_missing']})")
        print(f"  CHECK Constraints OK:   {s['checks_ok']} / 7 (missing: {s['checks_missing']}, obsolete: {s['obsolete_checks']})")
        print(f"  Performance Indexes OK: {s['indexes_ok']} / 219 (missing: {s['indexes_missing']})")
        print("=" * 72)


if __name__ == "__main__":
    main()
