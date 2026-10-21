"""
anonymization/db.py
====================
PostgreSQL connection management, metadata inspection, run-state tracking,
and safe parameterized SQL execution helpers.

All SQL identifiers (table/column names) are validated against an allowlist
before use. No dynamic SQL with user input.
"""

from __future__ import annotations

import logging
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

import psycopg
from dotenv import load_dotenv

from anonymization.config import (
    APPROVED_TABLES,
    POLICY_LOOKUP,
    RUN_STATE_TABLE,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Valid identifier pattern (same as import_parquet.py convention)
# ---------------------------------------------------------------------------

_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _safe_ident(name: str) -> str:
    """Validate and return a PostgreSQL identifier. Raises ValueError if invalid."""
    if not _IDENT_RE.match(name):
        raise ValueError(f"Unsafe SQL identifier: {name!r}")
    return name


# ---------------------------------------------------------------------------
# Connection helpers
# ---------------------------------------------------------------------------

def build_dsn(project_root: Optional[Path] = None, db_name: Optional[str] = None) -> str:
    """Build psycopg DSN from .env file or environment variables."""
    if project_root:
        env_file = project_root / ".env"
        if env_file.exists():
            load_dotenv(dotenv_path=env_file)
        else:
            load_dotenv()
    else:
        load_dotenv()

    target_db = db_name or os.getenv("POSTGRES_DB", "uatlive_local")
    db_user = os.getenv("POSTGRES_USER", "postgres")
    db_pass = os.getenv("POSTGRES_PASSWORD", "postgres")
    db_host = os.getenv("DB_HOST", "localhost")
    db_port = os.getenv("HOST_DB_PORT", "5434")

    return (
        f"host={db_host} port={db_port} dbname={target_db} "
        f"user={db_user} password={db_pass}"
    )


def connect(dsn: str) -> psycopg.Connection:
    """Open and return a psycopg connection."""
    return psycopg.connect(dsn)


def verify_local_target(conn: psycopg.Connection) -> str:
    """
    Verify that the connection is to the intended local database.
    Returns the database name on success.
    Raises PermissionError if the target is not recognized as a safe local DB.
    """
    row = conn.execute(
        "SELECT current_database(), inet_server_addr(), inet_server_port()"
    ).fetchone()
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
        or addr_str in ("127.0.0.1", "::1", "")
        or addr_str.startswith("172.")
        or addr_str.startswith("10.")
        or addr_str.startswith("192.168.")
    )

    if not (is_local_db and is_local_host):
        raise PermissionError(
            f"SAFETY CHECK FAILED: Connected to '{db_name}' at '{addr_str}:{server_port}'. "
            "Anonymization is restricted to local development databases. "
            "This does not look like a safe local target."
        )

    logger.info("Safety check passed: %s @ %s:%s", db_name, addr_str, server_port)
    return db_name


# ---------------------------------------------------------------------------
# Backup
# ---------------------------------------------------------------------------

def create_backup(
    project_root: Path,
    db_name: str,
    db_user: str,
    db_host: str,
    db_port: str,
    db_pass: str,
) -> Path:
    """
    Run pg_dump inside Docker container or on host to create a local backup.
    Returns the backup file Path.
    """
    backups_dir = project_root / "backups"
    backups_dir.mkdir(exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = backups_dir / f"{db_name}_pre_anonymization_{ts}.sql"

    container = os.getenv("DOCKER_CONTAINER", "uatlive_postgres")

    # Try via docker exec first
    docker_cmd = [
        "docker", "exec", container,
        "pg_dump",
        "-U", db_user,
        "-d", db_name,
        "--schema=public",
        "--no-password",
        "-f", f"/tmp/{backup_path.name}",
    ]
    try:
        res = subprocess.run(docker_cmd, capture_output=True, text=True, timeout=120)
        if res.returncode == 0:
            copy_cmd = ["docker", "cp", f"{container}:/tmp/{backup_path.name}", str(backup_path)]
            cp_res = subprocess.run(copy_cmd, capture_output=True, text=True, timeout=60)
            if cp_res.returncode == 0 and backup_path.exists() and backup_path.stat().st_size > 0:
                # Cleanup container temp file
                subprocess.run(["docker", "exec", container, "rm", "-f", f"/tmp/{backup_path.name}"], capture_output=True)
                size_mb = backup_path.stat().st_size / (1024 * 1024)
                logger.info("Backup created via docker: %s (%.2f MB)", backup_path, size_mb)
                return backup_path
    except Exception as e:
        logger.debug("Docker backup failed or docker not available: %s", e)

    # Fallback to direct pg_dump on host
    env = os.environ.copy()
    env["PGPASSWORD"] = db_pass
    cmd = [
        "pg_dump",
        "-h", db_host,
        "-p", db_port,
        "-U", db_user,
        "-d", db_name,
        "-F", "p",
        "-f", str(backup_path),
    ]
    result = subprocess.run(cmd, env=env, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(
            f"Backup failed. Neither docker pg_dump nor host pg_dump succeeded. "
            f"Stderr: {result.stderr[:500]}"
        )
    if not backup_path.exists() or backup_path.stat().st_size == 0:
        raise RuntimeError(f"Backup file is missing or empty: {backup_path}")

    size_mb = backup_path.stat().st_size / (1024 * 1024)
    logger.info("Backup created via host: %s (%.2f MB)", backup_path, size_mb)
    return backup_path


# ---------------------------------------------------------------------------
# Schema inspection
# ---------------------------------------------------------------------------

def get_table_row_counts(conn: psycopg.Connection) -> Dict[str, int]:
    """Return {table_name: row_count} for all public tables."""
    rows = conn.execute("""
        SELECT table_name FROM information_schema.tables
        WHERE table_schema = 'public' ORDER BY table_name
    """).fetchall()
    counts = {}
    for (tname,) in rows:
        try:
            count = conn.execute(
                f'SELECT count(*) FROM public."{_safe_ident(tname)}"'
            ).fetchone()[0]
            counts[tname] = count
        except Exception as e:
            logger.warning("Could not count rows in %s: %s", tname, e)
            counts[tname] = -1
    return counts


def get_actual_columns(conn: psycopg.Connection, table: str) -> Dict[str, str]:
    """Return {column_name: data_type} for a table."""
    rows = conn.execute("""
        SELECT column_name, data_type
        FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = %s
        ORDER BY ordinal_position
    """, (table,)).fetchall()
    return {r[0]: r[1] for r in rows}


def verify_columns_exist(
    conn: psycopg.Connection,
    table: str,
    columns: List[str],
) -> Tuple[List[str], List[str]]:
    """
    Check which of the requested columns actually exist in the table.
    Returns (found, missing).
    """
    actual = get_actual_columns(conn, table)
    found = [c for c in columns if c in actual]
    missing = [c for c in columns if c not in actual]
    return found, missing


# ---------------------------------------------------------------------------
# Run-state management (idempotency)
# ---------------------------------------------------------------------------

def ensure_run_state_table(conn: psycopg.Connection) -> None:
    """Create the run-state table if it doesn't exist."""
    conn.execute(f"""
        CREATE TABLE IF NOT EXISTS public.{RUN_STATE_TABLE} (
            id          serial PRIMARY KEY,
            run_id      varchar(64)  NOT NULL,
            started_at  timestamptz  NOT NULL DEFAULT now(),
            finished_at timestamptz,
            status      varchar(20)  NOT NULL DEFAULT 'STARTED',
            tables_processed integer DEFAULT 0,
            rows_updated     integer DEFAULT 0,
            notes       text
        )
    """)
    conn.commit()


def get_last_run_status(conn: psycopg.Connection) -> Optional[Dict[str, Any]]:
    """Return the last run record, or None if no previous run."""
    try:
        row = conn.execute(f"""
            SELECT run_id, started_at, finished_at, status, tables_processed, rows_updated
            FROM public.{RUN_STATE_TABLE}
            ORDER BY started_at DESC LIMIT 1
        """).fetchone()
        if row is None:
            return None
        return {
            "run_id": row[0],
            "started_at": row[1],
            "finished_at": row[2],
            "status": row[3],
            "tables_processed": row[4],
            "rows_updated": row[5],
        }
    except psycopg.errors.UndefinedTable:
        return None


def start_run(conn: psycopg.Connection, run_id: str) -> int:
    """Insert a run record with STARTED status. Returns the record ID."""
    row = conn.execute(f"""
        INSERT INTO public.{RUN_STATE_TABLE} (run_id, status)
        VALUES (%s, 'STARTED') RETURNING id
    """, (run_id,)).fetchone()
    conn.commit()
    return row[0]


def finish_run(
    conn: psycopg.Connection,
    run_record_id: int,
    status: str,
    tables_processed: int,
    rows_updated: int,
    notes: str = "",
) -> None:
    conn.execute(f"""
        UPDATE public.{RUN_STATE_TABLE}
        SET finished_at = now(), status = %s,
            tables_processed = %s, rows_updated = %s, notes = %s
        WHERE id = %s
    """, (status, tables_processed, rows_updated, notes, run_record_id))
    conn.commit()


# ---------------------------------------------------------------------------
# Batch update helpers
# ---------------------------------------------------------------------------

def batch_update(
    conn: psycopg.Connection,
    table: str,
    id_col: str,
    col_updates: Dict[str, Any],
    row_id: int,
) -> None:
    """
    Execute a single-row UPDATE for the given row_id.
    col_updates: {column_name: new_value}
    All identifiers are validated. Values are parameterized.
    """
    _safe_ident(table)
    _safe_ident(id_col)
    for col in col_updates:
        _safe_ident(col)

    set_clauses = ", ".join(
        f'"{col}" = %s' for col in col_updates
    )
    values = list(col_updates.values()) + [row_id]
    sql = f'UPDATE public."{table}" SET {set_clauses} WHERE "{id_col}" = %s'
    conn.execute(sql, values)


def iter_table_rows(
    conn: psycopg.Connection,
    table: str,
    columns: List[str],
    batch_size: int = 500,
) -> Iterator[List[Tuple]]:
    """
    Yield batches of rows from a table. Each batch is a list of tuples.
    Only columns in the approved policy are fetched.
    """
    _safe_ident(table)
    for col in columns:
        _safe_ident(col)

    col_list = ", ".join(f'"{c}"' for c in columns)
    count = conn.execute(f'SELECT count(*) FROM public."{table}"').fetchone()[0]

    for offset in range(0, count, batch_size):
        rows = conn.execute(
            f'SELECT "id", {col_list} FROM public."{table}" '
            f'ORDER BY "id" LIMIT %s OFFSET %s',
            (batch_size, offset),
        ).fetchall()
        if rows:
            yield rows
