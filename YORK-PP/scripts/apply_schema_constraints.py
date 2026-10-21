#!/usr/bin/env python3
"""
UATLive Schema Constraint Application Utility
===============================================
Safely applies missing primary keys, foreign keys, unique constraints,
and CHECK constraints to the existing uatlive_local PostgreSQL database.

This script NEVER modifies data. All operations are DDL-only.
It creates a pg_dump backup before the first change, requires explicit
confirmation (unless --yes is passed), and is fully idempotent.

Usage:
    python scripts/apply_schema_constraints.py --dry-run     # Preview SQL only
    python scripts/apply_schema_constraints.py               # Interactive apply
    python scripts/apply_schema_constraints.py --yes         # Apply without prompt

Requirements: psycopg[binary]>=3.1, python-dotenv, psutil (optional, for backup size)
"""

import argparse
import datetime
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import psycopg
except ImportError:
    print("[ERROR] psycopg (v3) not installed. Run: pip install 'psycopg[binary]>=3.1.0'", file=sys.stderr)
    sys.exit(1)

try:
    from dotenv import load_dotenv
except ImportError:
    print("[ERROR] python-dotenv not installed. Run: pip install python-dotenv", file=sys.stderr)
    sys.exit(1)

# Re-use the schema reference and helpers from audit_schema
sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from audit_schema import (
        SCHEMA_REFERENCE,
        locate_project_root,
        load_env,
        build_dsn,
        verify_local_target,
        get_existing_tables,
        get_columns,
        get_constraints,
        count_nulls,
        count_duplicates,
        count_orphans,
        get_row_count,
        check_values_in_set,
        run_audit,
        generate_reconciliation_report,
        AuditResult,
    )
except ImportError as e:
    print(f"[ERROR] Cannot import from audit_schema.py: {e}", file=sys.stderr)
    sys.exit(1)


# ---------------------------------------------------------------------------
# Topological ordering for FK dependency resolution
# ---------------------------------------------------------------------------

def topological_fk_order(schema_ref: Dict[str, Any]) -> List[str]:
    """
    Return table names in an order such that referenced (parent) tables
    come before dependent (child) tables. Self-referencing tables are
    placed at the end of the list so their self-FK is added last.
    """
    from collections import deque

    # Build adjacency: child depends on parent
    all_tables  = set(schema_ref.keys())
    dependents: Dict[str, set] = {t: set() for t in all_tables}
    in_degree:  Dict[str, int] = {t: 0 for t in all_tables}

    for table, spec in schema_ref.items():
        for fk in spec.get("fks", []):
            ref = fk["ref_table"]
            if ref == table:
                continue       # self-reference — handle separately
            if ref not in all_tables:
                continue       # external ref, ignore
            if table not in dependents[ref]:
                dependents[ref].add(table)
                in_degree[table] += 1

    queue: deque = deque(t for t in all_tables if in_degree[t] == 0)
    order: List[str] = []

    while queue:
        t = queue.popleft()
        order.append(t)
        for child in sorted(dependents[t]):
            in_degree[child] -= 1
            if in_degree[child] == 0:
                queue.append(child)

    # Append any that didn't make it (cycles / self-refs)
    remaining = [t for t in all_tables if t not in order]
    order.extend(sorted(remaining))
    return order


# ---------------------------------------------------------------------------
# Backup
# ---------------------------------------------------------------------------

def create_backup(project_root: Path) -> Optional[Path]:
    """
    Run pg_dump inside the Docker container to create a plain-text SQL backup.
    Returns the backup path on success, or None on failure.
    """
    backup_dir = project_root / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)

    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_file = backup_dir / f"uatlive_local_pre_migration_{ts}.sql"

    container = "uatlive_postgres"
    db_name   = os.getenv("POSTGRES_DB",      "uatlive_local")
    db_user   = os.getenv("POSTGRES_USER",    "postgres")

    cmd = [
        "docker", "exec", container,
        "pg_dump",
        "-U", db_user,
        "-d", db_name,
        "--schema=public",
        "--no-password",
        "-f", f"/tmp/{backup_file.name}",
    ]

    print(f"\n[BACKUP] Running pg_dump inside container '{container}'...")
    print(f"         Command: {' '.join(cmd)}")

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if result.returncode != 0:
            print(f"[ERROR] pg_dump failed (exit {result.returncode}):", file=sys.stderr)
            print(result.stderr, file=sys.stderr)
            return None

        # Copy from container to host
        copy_cmd = [
            "docker", "cp",
            f"{container}:/tmp/{backup_file.name}",
            str(backup_file),
        ]
        copy_result = subprocess.run(copy_cmd, capture_output=True, text=True, timeout=60)
        if copy_result.returncode != 0:
            print(f"[ERROR] docker cp failed: {copy_result.stderr}", file=sys.stderr)
            return None

        if not backup_file.exists() or backup_file.stat().st_size == 0:
            print("[ERROR] Backup file is missing or empty after copy.", file=sys.stderr)
            return None

        size_kb = backup_file.stat().st_size // 1024
        print(f"[BACKUP] ✅  Backup complete: {backup_file}  ({size_kb:,} KB)")
        return backup_file

    except FileNotFoundError:
        print("[WARN] 'docker' command not found. Attempting pg_dump directly on host...", file=sys.stderr)
        return _host_pg_dump(project_root, backup_file)
    except subprocess.TimeoutExpired:
        print("[ERROR] pg_dump timed out after 300 seconds.", file=sys.stderr)
        return None


def _host_pg_dump(project_root: Path, backup_file: Path) -> Optional[Path]:
    """Fallback: run pg_dump directly on the host if Docker is unavailable."""
    db_name = os.getenv("POSTGRES_DB",      "uatlive_local")
    db_user = os.getenv("POSTGRES_USER",    "postgres")
    db_pass = os.getenv("POSTGRES_PASSWORD","postgres")
    db_host = os.getenv("DB_HOST",          "localhost")
    db_port = os.getenv("HOST_DB_PORT",     "5434")

    env = os.environ.copy()
    env["PGPASSWORD"] = db_pass

    cmd = [
        "pg_dump",
        "-h", db_host,
        "-p", db_port,
        "-U", db_user,
        "-d", db_name,
        "--schema=public",
        "-f", str(backup_file),
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=300)
        if result.returncode != 0:
            print(f"[ERROR] Host pg_dump failed: {result.stderr}", file=sys.stderr)
            return None
        if not backup_file.exists() or backup_file.stat().st_size == 0:
            print("[ERROR] Backup file is empty after host pg_dump.", file=sys.stderr)
            return None
        size_kb = backup_file.stat().st_size // 1024
        print(f"[BACKUP] ✅  Backup complete (host pg_dump): {backup_file}  ({size_kb:,} KB)")
        return backup_file
    except FileNotFoundError:
        print("[ERROR] Neither Docker nor pg_dump is available on this host.", file=sys.stderr)
        print("        Please create a manual backup before proceeding.", file=sys.stderr)
        return None


# ---------------------------------------------------------------------------
# Constraint operation builders
# ---------------------------------------------------------------------------

def quote(name: str) -> str:
    return f'"{name}"'


def constraint_exists(conn: "psycopg.Connection", schema: str, table: str, con_name: str) -> bool:
    row = conn.execute(
        """
        SELECT 1 FROM pg_constraint c
        JOIN pg_class r ON r.oid = c.conrelid
        JOIN pg_namespace n ON n.oid = r.relnamespace
        WHERE n.nspname = %s AND r.relname = %s AND c.conname = %s
        """,
        (schema, table, con_name)
    ).fetchone()
    return row is not None


def generate_constraint_name(table: str, kind: str, cols: List[str], ref_table: str = "") -> str:
    """Generate a deterministic, pg-style constraint name."""
    col_part = "_".join(cols)
    if kind == "pk":
        return f"{table}_pkey"
    elif kind == "uq":
        return f"{table}_{col_part}_key"
    elif kind == "fk":
        return f"{table}_{col_part}_fk"
    elif kind == "chk":
        return f"{table}_{col_part}_check"
    return f"{table}_{col_part}_{kind}"


# ---------------------------------------------------------------------------
# Operation result tracking
# ---------------------------------------------------------------------------

class ConstraintOp:
    APPLIED        = "APPLIED"
    ALREADY_EXISTS = "ALREADY_EXISTS"
    SKIPPED        = "SKIPPED"
    FAILED         = "FAILED"

    def __init__(self, table: str, kind: str, description: str, sql: str = "") -> None:
        self.table       = table
        self.kind        = kind
        self.description = description
        self.sql         = sql
        self.status      = ""
        self.detail      = ""

    def __repr__(self) -> str:
        return f"<ConstraintOp {self.kind} {self.table} {self.status}>"


# ---------------------------------------------------------------------------
# Migration plan builder
# ---------------------------------------------------------------------------

def build_migration_plan(audit: AuditResult, table_order: List[str]) -> List[ConstraintOp]:
    """
    Build the ordered list of DDL operations to execute, based on audit results.
    Only SAFE and ALREADY_EXISTS constraints are included.
    Blocked / missing constraints are represented as SKIPPED ops for reporting.
    """
    ops: List[ConstraintOp] = []

    for phase_kind, phase_label in [
        ("pks",     "Primary Key"),
        ("uniques", "Unique"),
        ("fks",     "Foreign Key"),
        ("checks",  "CHECK"),
    ]:
        for table_name in table_order:
            tdata = audit.tables.get(table_name)
            if not tdata or not tdata["exists"]:
                continue

            for finding in tdata.get(phase_kind, []):
                status = finding["status"]

                if phase_kind == "pks":
                    col     = finding["col"]
                    con_name = generate_constraint_name(table_name, "pk", [col])
                    sql     = (f'ALTER TABLE public.{quote(table_name)} '
                               f'ADD CONSTRAINT {quote(con_name)} PRIMARY KEY ({quote(col)});')
                    desc    = f"PRIMARY KEY ({col})"

                elif phase_kind == "uniques":
                    cols    = finding["cols"]
                    con_name = generate_constraint_name(table_name, "uq", cols)
                    col_list = ", ".join(quote(c) for c in cols)
                    sql     = (f'ALTER TABLE public.{quote(table_name)} '
                               f'ADD CONSTRAINT {quote(con_name)} UNIQUE ({col_list});')
                    desc    = f"UNIQUE ({', '.join(cols)})"

                elif phase_kind == "fks":
                    col       = finding["col"]
                    ref_table = finding["ref_table"]
                    ref_col   = finding["ref_col"]
                    con_name  = generate_constraint_name(table_name, "fk", [col])
                    sql       = (f'ALTER TABLE public.{quote(table_name)} '
                                 f'ADD CONSTRAINT {quote(con_name)} '
                                 f'FOREIGN KEY ({quote(col)}) '
                                 f'REFERENCES public.{quote(ref_table)} ({quote(ref_col)});')
                    desc      = f"FK {col} → {ref_table}.{ref_col}"

                elif phase_kind == "checks":
                    col      = finding["col"]
                    allowed  = finding["allowed"]
                    con_name = generate_constraint_name(table_name, "chk", [col])
                    vals_str = ", ".join(f"'{v}'" for v in allowed)
                    sql      = (f'ALTER TABLE public.{quote(table_name)} '
                                f'ADD CONSTRAINT {quote(con_name)} '
                                f'CHECK ({quote(col)} IN ({vals_str}));')
                    desc     = f"CHECK {col} IN ({', '.join(allowed[:4])}{'...' if len(allowed)>4 else ''})"
                else:
                    continue

                op = ConstraintOp(table_name, phase_kind, desc, sql)

                if status == "ALREADY_EXISTS":
                    op.status = ConstraintOp.ALREADY_EXISTS
                    op.detail = "Constraint already present in database."
                elif status == "SAFE":
                    op.status = ""   # pending — will be executed
                elif status == "SKIPPED_INFERRED":
                    op.status = ConstraintOp.SKIPPED
                    op.detail = "Inferred CHECK constraint — not applied to avoid restricting valid future values."
                else:
                    op.status = ConstraintOp.SKIPPED
                    op.detail = f"Blocked: {finding.get('detail','data issue')}"

                ops.append(op)

    return ops


# ---------------------------------------------------------------------------
# SQL Migration File Generator
# ---------------------------------------------------------------------------

def generate_migration_sql(ops: List[ConstraintOp], migration_path: Path) -> None:
    migration_path.parent.mkdir(parents=True, exist_ok=True)
    ts  = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines: List[str] = [
        "-- ============================================================",
        "-- Migration: 001_restore_constraints.sql",
        f"-- Generated: {ts}",
        "-- Target:    uatlive_local (local Docker PostgreSQL)",
        "-- Reference: Schema/uatlive_schema.sql",
        "--",
        "-- This file is idempotent: each block checks for constraint",
        "-- existence before attempting to add it.",
        "-- ============================================================",
        "",
        "BEGIN;",
        "",
    ]

    pending_ops = [op for op in ops if not op.status]

    if not pending_ops:
        lines.append("-- No new constraints to add (all already exist or are blocked).")
    else:
        current_table = None
        for op in pending_ops:
            if op.table != current_table:
                current_table = op.table
                lines.append(f"-- ---- {op.table} ----")

            con_name = _extract_constraint_name(op.sql)
            lines.append(f"DO $$ BEGIN")
            lines.append(f"    -- {op.description}")
            lines.append(f"    IF NOT EXISTS (")
            lines.append(f"        SELECT 1 FROM pg_constraint c")
            lines.append(f"        JOIN pg_class r ON r.oid = c.conrelid")
            lines.append(f"        JOIN pg_namespace n ON n.oid = r.relnamespace")
            lines.append(f"        WHERE n.nspname = 'public' AND r.relname = '{op.table}'")
            lines.append(f"          AND c.conname = '{con_name}'")
            lines.append(f"    ) THEN")
            lines.append(f"        {op.sql}")
            lines.append(f"    END IF;")
            lines.append(f"END $$;")
            lines.append("")

    lines.append("COMMIT;")
    lines.append("")

    with open(migration_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"\n[MIGRATION SQL] Written to: {migration_path}")


def _extract_constraint_name(sql: str) -> str:
    """Extract the quoted constraint name from an ALTER TABLE ... ADD CONSTRAINT statement."""
    import re
    m = re.search(r'ADD CONSTRAINT\s+"([^"]+)"', sql, re.IGNORECASE)
    return m.group(1) if m else "unknown"


# ---------------------------------------------------------------------------
# Apply logic
# ---------------------------------------------------------------------------

def apply_operations(conn: "psycopg.Connection", ops: List[ConstraintOp],
                     schema: str = "public") -> None:
    """
    Apply each pending operation using individual savepoints so one failure
    doesn't abort the entire batch.
    """
    pending = [op for op in ops if not op.status]

    print(f"\n[APPLY] Applying {len(pending)} constraint(s)...\n")

    for i, op in enumerate(pending, 1):
        con_name = _extract_constraint_name(op.sql)
        sp_name  = f"sp_{i}"

        try:
            conn.execute(f"SAVEPOINT {sp_name}")

            # Double-check: re-verify constraint doesn't exist (race guard)
            if constraint_exists(conn, schema, op.table, con_name):
                conn.execute(f"RELEASE SAVEPOINT {sp_name}")
                op.status = ConstraintOp.ALREADY_EXISTS
                op.detail = "Found at apply time (race condition guard)."
                print(f"  [SKIP]    {op.table:40s} {op.description[:50]}")
                continue

            conn.execute(op.sql)
            conn.execute(f"RELEASE SAVEPOINT {sp_name}")
            op.status = ConstraintOp.APPLIED
            op.detail = "Applied and validated."
            print(f"  [APPLIED] {op.table:40s} {op.description[:50]}")

        except Exception as e:
            try:
                conn.execute(f"ROLLBACK TO SAVEPOINT {sp_name}")
                conn.execute(f"RELEASE SAVEPOINT {sp_name}")
            except Exception:
                pass
            op.status = ConstraintOp.FAILED
            op.detail = str(e)
            print(f"  [FAILED]  {op.table:40s} {op.description[:50]}")
            print(f"            Error: {e}")


# ---------------------------------------------------------------------------
# Validation after apply
# ---------------------------------------------------------------------------

def validate_applied(conn: "psycopg.Connection",
                     ops: List[ConstraintOp],
                     pre_counts: Dict[str, int],
                     schema: str = "public") -> Dict[str, Any]:
    """
    After applying, verify:
    1. All APPLIED constraints are visible in pg_constraint.
    2. Row counts are unchanged.
    3. No new referential integrity violations.
    """
    results: Dict[str, Any] = {
        "constraint_checks": [],
        "row_count_checks":  [],
        "integrity_issues":  [],
    }

    for op in ops:
        if op.status != ConstraintOp.APPLIED:
            continue
        con_name = _extract_constraint_name(op.sql)
        found    = constraint_exists(conn, schema, op.table, con_name)
        results["constraint_checks"].append({
            "table":      op.table,
            "constraint": con_name,
            "kind":       op.kind,
            "verified":   found,
        })
        if not found:
            results["integrity_issues"].append(
                f"{op.table}.{con_name}: APPLIED but not visible in pg_constraint"
            )

    # Row count verification
    for table_name, pre_count in pre_counts.items():
        try:
            post_count = get_row_count(conn, table_name)
            match = post_count == pre_count
            results["row_count_checks"].append({
                "table":    table_name,
                "pre":      pre_count,
                "post":     post_count,
                "match":    match,
            })
            if not match:
                results["integrity_issues"].append(
                    f"{table_name}: row count changed! pre={pre_count}, post={post_count}"
                )
        except Exception as e:
            results["row_count_checks"].append({
                "table": table_name, "pre": pre_count, "post": -1, "match": False,
            })

    return results


# ---------------------------------------------------------------------------
# Report generation
# ---------------------------------------------------------------------------

def generate_validation_report(ops: List[ConstraintOp],
                                validation: Dict[str, Any],
                                report_path: Path) -> None:
    report_path.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    applied   = [op for op in ops if op.status == ConstraintOp.APPLIED]
    existing  = [op for op in ops if op.status == ConstraintOp.ALREADY_EXISTS]
    skipped   = [op for op in ops if op.status == ConstraintOp.SKIPPED]
    failed    = [op for op in ops if op.status == ConstraintOp.FAILED]

    integrity_issues = validation.get("integrity_issues", [])
    row_mismatches   = [r for r in validation.get("row_count_checks", []) if not r["match"]]

    lines: List[str] = []
    lines.append("# Constraint Validation Report")
    lines.append(f"\n**Generated:** {ts}  ")
    lines.append("**Target:** `uatlive_local` (local Docker PostgreSQL)\n")
    lines.append("---\n")

    overall = "✅ SUCCESS" if not failed and not integrity_issues and not row_mismatches else "⚠️ PARTIAL / REVIEW REQUIRED"
    lines.append(f"## Overall Status: {overall}\n")

    lines.append("## Summary\n")
    lines.append("| Category | Count |")
    lines.append("|---|---|")
    lines.append(f"| ✅ Applied (new) | {len(applied)} |")
    lines.append(f"| ✅ Already existed (skipped) | {len(existing)} |")
    lines.append(f"| ⚠️ Skipped (data issues / inferred) | {len(skipped)} |")
    lines.append(f"| ❌ Failed | {len(failed)} |")
    lines.append(f"| 🔴 Integrity issues post-apply | {len(integrity_issues)} |")
    lines.append(f"| 🔴 Row count mismatches | {len(row_mismatches)} |")
    lines.append("")

    if applied:
        lines.append("## ✅ Applied Constraints\n")
        lines.append("| Table | Kind | Description |")
        lines.append("|---|---|---|")
        for op in applied:
            lines.append(f"| `{op.table}` | {op.kind} | {op.description} |")
        lines.append("")

    if existing:
        lines.append("## ✅ Already-Existing Constraints (no action)\n")
        lines.append("| Table | Kind | Description |")
        lines.append("|---|---|---|")
        for op in existing:
            lines.append(f"| `{op.table}` | {op.kind} | {op.description} |")
        lines.append("")

    if skipped:
        lines.append("## ⚠️ Skipped Constraints\n")
        lines.append("| Table | Kind | Description | Reason |")
        lines.append("|---|---|---|---|")
        for op in skipped:
            lines.append(f"| `{op.table}` | {op.kind} | {op.description} | {op.detail} |")
        lines.append("")

    if failed:
        lines.append("## ❌ Failed Constraints\n")
        lines.append("| Table | Kind | Description | Error |")
        lines.append("|---|---|---|---|")
        for op in failed:
            lines.append(f"| `{op.table}` | {op.kind} | {op.description} | {op.detail} |")
        lines.append("")

    # Row count verification
    lines.append("## Row Count Verification\n")
    lines.append("| Table | Pre-Migration | Post-Migration | Match |")
    lines.append("|---|---|---|---|")
    for r in validation.get("row_count_checks", []):
        icon = "✅" if r["match"] else "🔴"
        lines.append(f"| `{r['table']}` | {r['pre']:,} | {r['post']:,} | {icon} |")
    lines.append("")

    # Constraint visibility check
    chk_results = validation.get("constraint_checks", [])
    if chk_results:
        lines.append("## Applied Constraint Visibility in pg_constraint\n")
        lines.append("| Table | Constraint Name | Kind | Verified |")
        lines.append("|---|---|---|---|")
        for c in chk_results:
            icon = "✅" if c["verified"] else "🔴"
            lines.append(f"| `{c['table']}` | `{c['constraint']}` | {c['kind']} | {icon} |")
        lines.append("")

    if integrity_issues:
        lines.append("## 🔴 Post-Apply Integrity Issues\n")
        for issue in integrity_issues:
            lines.append(f"- {issue}")
        lines.append("")

    lines.append("---\n")
    lines.append("## DBeaver Verification Instructions\n")
    lines.append("Follow these steps to visually confirm the restored relationships:\n")
    lines.append("1. **Refresh the connection**: Right-click `uatlive_local` → **Disconnect**, then reconnect. Or press **F5** on the connection node.")
    lines.append("2. **Expand**: `uatlive_local` → `Schemas` → `public` → `Tables`.")
    lines.append("3. **Inspect a table**: Right-click any table → **View Table** → switch to the **Properties** tab. Check the `Columns`, `Constraints`, and `Foreign Keys` sub-tabs.")
    lines.append("4. **ER Diagram**: Right-click `public` → **View Schema** → **ER Diagram**. Or select multiple tables → right-click → **View Diagram**.")
    lines.append("5. **Verify key relationships**:")
    lines.append("   - `patients` → `claims` (via `claims.patient_id`)")
    lines.append("   - `claims` → `claim_details` (via `claim_details.claim_id`)")
    lines.append("   - `patients` → `payments` (via `payments.patient_id`)")
    lines.append("   - `agent_conversation` → `conversation_messages` (via `conversation_messages.conversation_id`)")
    lines.append("   - `conversation_messages` → `conversation_messages` (self-ref via `parent_message_id`)")
    lines.append("   - `users` ↔ `practices` through `users_practices` (M2M)")
    lines.append("   - `patient_timeline` → child tables (`reminders_timeline`, `other_timeline`, `payment_timeline`, `pba_timeline`, `communication_timeline`) via `patient_timeline_id` (unique FK = 1:1)")
    lines.append("")
    lines.append("> **Note:** `patient_timeline.created_by_id` is intentionally **not** a foreign key — it is a polymorphic field that references either `users.id` or `patients.id` depending on `created_by` value. This is documented in the schema reference and was not added.")
    lines.append("")

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"\n[REPORT] Validation report written to: {report_path}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="UATLive Schema Constraint Applicator — safely restores missing constraints"
    )
    parser.add_argument("--dry-run", action="store_true",
                        help="Print proposed SQL without executing any DDL")
    parser.add_argument("--yes", "-y", action="store_true",
                        help="Skip interactive confirmation prompt")
    parser.add_argument("--skip-backup", action="store_true",
                        help="Skip backup step (use only if backup already exists)")
    args = parser.parse_args()

    project_root = locate_project_root()
    load_env(project_root)

    schema_sql = project_root / "Schema" / "uatlive_schema.sql"
    if not schema_sql.exists():
        print(f"[ERROR] Schema reference not found: {schema_sql}", file=sys.stderr)
        sys.exit(1)

    host = os.getenv("DB_HOST",        "localhost")
    port = os.getenv("HOST_DB_PORT",   "5434")
    db   = os.getenv("POSTGRES_DB",    "uatlive_local")

    print("=" * 72)
    print(" UATLive Schema Constraint Applicator")
    print(f" Target:  {db} @ {host}:{port}")
    print(f" Mode:    {'DRY-RUN (no changes)' if args.dry_run else 'LIVE APPLY'}")
    print("=" * 72)

    dsn = build_dsn()

    # -----------------------------------------------------------------------
    # Step 1: Connect and verify
    # -----------------------------------------------------------------------
    try:
        conn = psycopg.connect(dsn, autocommit=False)
    except psycopg.OperationalError as e:
        print(f"[ERROR] Cannot connect to database: {e}", file=sys.stderr)
        sys.exit(1)

    try:
        verify_local_target(conn)
        print(f"[OK] Connected to local database: {db}\n")
    except PermissionError as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        conn.close()
        sys.exit(1)

    # -----------------------------------------------------------------------
    # Step 2: Run audit
    # -----------------------------------------------------------------------
    print("[STEP 1/5] Running schema audit...")
    audit_result = run_audit(conn, verbose=False)

    reconciliation_path = project_root / "reports" / "schema_reconciliation_report.md"
    generate_reconciliation_report(audit_result, reconciliation_path)

    # -----------------------------------------------------------------------
    # Step 3: Build migration plan
    # -----------------------------------------------------------------------
    print("\n[STEP 2/5] Building migration plan...")
    table_order = topological_fk_order(SCHEMA_REFERENCE)
    ops         = build_migration_plan(audit_result, table_order)

    pending  = [op for op in ops if not op.status]
    existing = [op for op in ops if op.status == ConstraintOp.ALREADY_EXISTS]
    skipped  = [op for op in ops if op.status == ConstraintOp.SKIPPED]

    print(f"\n  Pending (to apply):      {len(pending)}")
    print(f"  Already existing:        {len(existing)}")
    print(f"  Skipped (blocked/infer): {len(skipped)}")

    # -----------------------------------------------------------------------
    # Step 4: Generate migration SQL file
    # -----------------------------------------------------------------------
    migration_path = project_root / "migrations" / "001_restore_constraints.sql"
    generate_migration_sql(ops, migration_path)

    if args.dry_run:
        print("\n[DRY-RUN] Proposed SQL operations:")
        print("-" * 72)
        for op in pending:
            print(f"\n  -- {op.table}: {op.description}")
            print(f"  {op.sql}")
        print("\n" + "-" * 72)
        print(f"\n[DRY-RUN] {len(pending)} constraint(s) would be applied.")
        print(f"[DRY-RUN] Migration SQL: {migration_path}")
        print(f"[DRY-RUN] Run without --dry-run to apply changes.")
        conn.close()
        return

    if not pending:
        print("\n[INFO] No new constraints to apply. Database is already up to date.")
        conn.close()
        return

    # -----------------------------------------------------------------------
    # Step 5: Collect pre-migration row counts
    # -----------------------------------------------------------------------
    existing_tables = set(get_existing_tables(conn))
    pre_counts: Dict[str, int] = {}
    for tname in SCHEMA_REFERENCE:
        if tname in existing_tables:
            pre_counts[tname] = get_row_count(conn, tname)

    # -----------------------------------------------------------------------
    # Step 6: Backup
    # -----------------------------------------------------------------------
    print("\n[STEP 3/5] Creating database backup...")
    if args.skip_backup:
        print("  [WARN] --skip-backup specified. Proceeding without backup.")
        backup_ok = True
    else:
        backup_file = create_backup(project_root)
        if backup_file is None:
            print(
                "\n[ERROR] Backup failed. Refusing to apply changes without a backup.\n"
                "        Fix the backup issue or use --skip-backup to override (NOT recommended).",
                file=sys.stderr
            )
            conn.close()
            sys.exit(1)
        backup_ok = True

    # -----------------------------------------------------------------------
    # Step 7: Confirmation
    # -----------------------------------------------------------------------
    print(f"\n[STEP 4/5] Confirmation")
    print("-" * 72)
    print(f"  The following {len(pending)} constraint(s) will be applied to '{db}':\n")
    for op in pending:
        print(f"    [{op.kind.upper():8s}] {op.table}: {op.description}")
    print("\n" + "-" * 72)

    if not args.yes:
        try:
            answer = input("\nProceed with applying these constraints? [y/N] ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            answer = "n"

        if answer not in ("y", "yes"):
            print("\n[CANCELLED] No changes were made.")
            conn.close()
            sys.exit(0)

    # -----------------------------------------------------------------------
    # Step 8: Apply
    # -----------------------------------------------------------------------
    print(f"\n[STEP 5/5] Applying constraints...")
    try:
        apply_operations(conn, ops)
        conn.commit()
        print("\n[OK] All operations committed.")
    except Exception as e:
        conn.rollback()
        print(f"\n[ERROR] Unexpected error during apply: {e}", file=sys.stderr)
        print("        Transaction rolled back. No changes were committed.", file=sys.stderr)
        conn.close()
        sys.exit(1)

    # -----------------------------------------------------------------------
    # Step 9: Validate
    # -----------------------------------------------------------------------
    print("\n[VALIDATE] Verifying applied constraints and row counts...")
    validation = validate_applied(conn, ops, pre_counts)

    # -----------------------------------------------------------------------
    # Step 10: Generate reports
    # -----------------------------------------------------------------------
    validation_path = project_root / "reports" / "constraint_validation_report.md"
    generate_validation_report(ops, validation, validation_path)

    # Re-run audit for post-migration reconciliation report
    post_audit = run_audit(conn, verbose=False)
    post_reconciliation_path = project_root / "reports" / "schema_reconciliation_report.md"
    generate_reconciliation_report(post_audit, post_reconciliation_path, post_migration=True)

    conn.close()

    # -----------------------------------------------------------------------
    # Console summary
    # -----------------------------------------------------------------------
    applied_count = sum(1 for op in ops if op.status == ConstraintOp.APPLIED)
    failed_count  = sum(1 for op in ops if op.status == ConstraintOp.FAILED)
    issues        = validation.get("integrity_issues", [])
    row_issues    = [r for r in validation.get("row_count_checks", []) if not r["match"]]

    print("\n" + "=" * 72)
    print(" FINAL SUMMARY")
    print("=" * 72)
    print(f"  Constraints applied:  {applied_count}")
    print(f"  Already existed:      {len(existing)}")
    print(f"  Skipped:              {len(skipped)}")
    print(f"  Failed:               {failed_count}")
    print(f"  Integrity issues:     {len(issues)}")
    print(f"  Row count mismatches: {len(row_issues)}")
    print(f"\n  Reports:")
    print(f"    {reconciliation_path}")
    print(f"    {validation_path}")
    print(f"    {migration_path}")
    print("=" * 72)

    if failed_count or issues or row_issues:
        print("\n⚠️  Some issues require manual review. See constraint_validation_report.md.")
        sys.exit(2)
    else:
        print("\n✅  Schema constraint restoration completed successfully.")


if __name__ == "__main__":
    main()
