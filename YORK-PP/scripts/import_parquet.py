#!/usr/bin/env python3
"""
UATLive Database Import Utility
=================================
Discovers Parquet files from the source directory, validates schemas, converts
types to PostgreSQL equivalents, creates tables, and performs batched ingestion
into a local Dockerized PostgreSQL database.

Features:
- Recursive discovery of all .parquet files, excluding OS metadata (__MACOSX, ._*).
- Table and schema inference from folder naming conventions (e.g. public.claims).
- In-depth schema inspection and PyArrow -> SQLAlchemy type mapping.
- Batched ingestion preserving NULL values and column names.
- Duplicate import protection with explicit --reset and --truncate options.
- Safety checks ensuring destructive operations only run on designated local database.
- Comprehensive Markdown reporting under reports/.
- Zero patient/sensitive data leakage.
"""

import argparse
import datetime
import json
import os
import re
import sys
from collections import deque
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any, Set

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import sqlalchemy
from dotenv import load_dotenv
from sqlalchemy import text, types

# Type mapping from PyArrow string representation to SQLAlchemy types
def arrow_type_to_sqlalchemy(arrow_type_str: str) -> types.TypeEngine:
    t = arrow_type_str.lower()
    if t.startswith("int8") or t.startswith("int16"):
        return types.SMALLINT()
    elif t.startswith("int32"):
        return types.INTEGER()
    elif t.startswith("int64"):
        return types.BIGINT()
    elif t.startswith("bool"):
        return types.BOOLEAN()
    elif t.startswith("float32") or t.startswith("float16") or t == "float":
        return types.REAL()
    elif t.startswith("float64") or t == "double":
        return types.DOUBLE_PRECISION()
    elif t.startswith("string") or t.startswith("large_string"):
        return types.TEXT()
    elif t.startswith("binary") or t.startswith("large_binary"):
        return types.BYTEA()
    elif t.startswith("date"):
        return types.DATE()
    elif t.startswith("timestamp"):
        if "tz=" in t or "with_tz" in t:
            return types.TIMESTAMP(timezone=True)
        return types.TIMESTAMP(timezone=False)
    elif t.startswith("decimal"):
        m = re.match(r"decimal\d*\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)", t)
        if m:
            return types.NUMERIC(precision=int(m.group(1)), scale=int(m.group(2)))
        return types.NUMERIC()
    else:
        # Default fallback for arbitrary strings/structures to TEXT
        return types.TEXT()


def locate_project_root() -> Path:
    """Locate the project root (the directory containing docker-compose.yml or scripts/)."""
    current = Path(__file__).resolve().parent
    if (current.parent / "docker-compose.yml").exists() or (current.parent / "uatlive-snapshot").exists() or (current.parent / "uatlive_database").exists():
        return current.parent
    return current.parent


def load_official_model() -> Dict[str, Any]:
    project_root = locate_project_root()
    model_path = project_root / "Schema" / "official_schema_model.json"
    if model_path.exists():
        with open(model_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


OFFICIAL_MODEL = load_official_model()


def get_column_sqlalchemy_type(table_name: str, col_name: str, arrow_type_str: str) -> types.TypeEngine:
    """Return the exact SQLAlchemy type matching the official PostgreSQL schema definition."""
    table_cols = OFFICIAL_MODEL.get("tables", {}).get(table_name, {}).get("columns", [])
    col_info = next((c for c in table_cols if c["name"] == col_name), None)
    if col_info:
        pg_type = col_info["type"].lower()
        if pg_type == "uuid":
            return types.UUID()
        elif pg_type in ("jsonb", "json"):
            return types.JSON()
        elif "date[]" in pg_type or pg_type.startswith("date[]"):
            from sqlalchemy.dialects.postgresql import ARRAY
            return ARRAY(types.DATE())
        elif "timestamp" in pg_type or "timestamptz" in pg_type:
            return types.TIMESTAMP(timezone=("zone" in pg_type or "tz" in pg_type))
        elif pg_type.startswith("time"):
            return types.TIME()
        elif pg_type == "date":
            return types.DATE()
        elif pg_type == "bigint":
            return types.BIGINT()
        elif pg_type in ("integer", "int", "int4"):
            return types.INTEGER()
        elif pg_type in ("smallint", "int2"):
            return types.SMALLINT()
        elif pg_type == "boolean":
            return types.BOOLEAN()
        elif pg_type.startswith("numeric"):
            m = re.match(r"numeric\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)", pg_type)
            if m:
                return types.NUMERIC(precision=int(m.group(1)), scale=int(m.group(2)))
            return types.NUMERIC()
        elif pg_type.startswith("varchar") or pg_type.startswith("character varying"):
            m = re.match(r"(?:varchar|character varying)\s*\(\s*(\d+)\s*\)", pg_type)
            if m:
                return types.VARCHAR(length=int(m.group(1)))
            return types.VARCHAR()
        elif pg_type == "text":
            return types.TEXT()

    return arrow_type_to_sqlalchemy(arrow_type_str)


def order_tables_topologically(tables: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Sort discovered tables in foreign-key dependency order (parents before children)."""
    if not OFFICIAL_MODEL or not OFFICIAL_MODEL.get("fks"):
        return tables

    table_names = set(tinfo["table"] for tinfo in tables.values())
    deps: Dict[str, Set[str]] = {t: set() for t in table_names}
    in_deg: Dict[str, int] = {t: 0 for t in table_names}

    for fk in OFFICIAL_MODEL.get("fks", []):
        parent = fk["ref_table"]
        child = fk["table"]
        if parent != child and parent in table_names and child in table_names:
            if child not in deps[parent]:
                deps[parent].add(child)
                in_deg[child] += 1

    queue = deque(t for t in sorted(table_names) if in_deg[t] == 0)
    ordered_names: List[str] = []

    while queue:
        t = queue.popleft()
        ordered_names.append(t)
        for child in sorted(deps[t]):
            in_deg[child] -= 1
            if in_deg[child] == 0:
                queue.append(child)

    # Append any remaining tables
    for t in sorted(table_names):
        if t not in ordered_names:
            ordered_names.append(t)

    # Reconstruct dictionary in topological order
    ordered_dict: Dict[str, Dict[str, Any]] = {}
    for tname in ordered_names:
        for folder_name, tinfo in tables.items():
            if tinfo["table"] == tname:
                ordered_dict[folder_name] = tinfo
                break

    return ordered_dict


def sanitize_identifier(name: str) -> str:
    """Validate and sanitize an SQL identifier."""
    if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", name):
        raise ValueError(f"Invalid SQL identifier: '{name}'. Only alphanumeric characters and underscores allowed.")
    return name



def find_source_directory(project_root: Path, custom_source: Optional[str] = None) -> Path:
    """
    Locate the source directory relative to project root.
    Checks custom path, then uatlive_database, then uatlive-snapshot.
    """
    if custom_source:
        p = Path(custom_source)
        if not p.is_absolute():
            p = project_root / p
        if p.is_dir():
            return p
        raise FileNotFoundError(f"Specified source directory does not exist: {p}")

    candidates = ["uatlive_database", "uatlive-snapshot"]
    for candidate in candidates:
        candidate_path = project_root / candidate
        if candidate_path.is_dir():
            return candidate_path

    # List existing folders for clear reporting
    existing_items = [item.name for item in project_root.iterdir() if item.is_dir()]
    raise FileNotFoundError(
        f"Could not find source directory 'uatlive_database' or 'uatlive-snapshot' in {project_root}.\n"
        f"Actual directories found: {existing_items}"
    )


def discover_parquet_tables(source_dir: Path) -> Dict[str, Dict[str, Any]]:
    """
    Recursively discover Parquet files and group them by logical table.
    Excludes OS metadata such as __MACOSX and files starting with '._'.
    """
    tables: Dict[str, Dict[str, Any]] = {}

    for root, dirs, files in os.walk(source_dir):
        # Exclude __MACOSX directories
        dirs[:] = [d for d in dirs if d != "__MACOSX"]
        
        for file in files:
            # Skip hidden and AppleDouble metadata files
            if file.startswith("._") or not file.endswith(".parquet"):
                continue

            file_path = Path(root) / file
            # Relative path from source_dir
            rel_path = file_path.relative_to(source_dir)
            # Folder convention: first component is the table name, e.g. public.claims
            parts = rel_path.parts
            if not parts:
                continue

            folder_name = parts[0]
            if folder_name not in tables:
                # Determine schema and table name
                if "." in folder_name:
                    schema_name, table_name = folder_name.split(".", 1)
                else:
                    schema_name, table_name = "public", folder_name

                tables[folder_name] = {
                    "folder_name": folder_name,
                    "schema": schema_name,
                    "table": table_name,
                    "files": [],
                }

            tables[folder_name]["files"].append(file_path)

    # Sort files deterministically for each table
    for table_info in tables.values():
        table_info["files"] = sorted(table_info["files"])

    return dict(sorted(tables.items()))


def inspect_table_schema(table_info: Dict[str, Any]) -> Dict[str, Any]:
    """Inspect schema and row count of a logical table across its Parquet files."""
    files = table_info["files"]
    if not files:
        return {"row_count": 0, "columns": [], "schema_consistent": True, "error": "No files found"}

    total_rows = 0
    reference_schema = None
    consistent = True
    columns_info = []

    for file_path in files:
        try:
            pf = pq.ParquetFile(str(file_path))
            total_rows += pf.metadata.num_rows
            file_schema = [(field.name, str(field.type)) for field in pf.schema_arrow]
            if reference_schema is None:
                reference_schema = file_schema
                columns_info = file_schema
            elif file_schema != reference_schema:
                consistent = False
        except Exception as e:
            return {
                "row_count": total_rows,
                "columns": columns_info,
                "schema_consistent": False,
                "error": f"Error reading file {file_path.name}: {e}"
            }

    return {
        "row_count": total_rows,
        "columns": columns_info,
        "schema_consistent": consistent,
        "error": None
    }


def clean_dataframe_types(tbl: pa.Table, df: pd.DataFrame, table_name: str = "") -> pd.DataFrame:
    """
    Ensure pandas DataFrame retains correct types and Python None for SQL NULLs,
    avoiding float conversion of integer columns containing NaNs.
    Excludes generated columns (patients.full_name, users.full_name) and formats
    narrow varchar fields (phone numbers to 10 digits).
    """
    # 1. Generated column safety: patients and users full_name must NEVER be inserted directly
    if table_name in ("patients", "users") and "full_name" in df.columns:
        df = df.drop(columns=["full_name"])

    # 2. Varchar(10) phone number formatting
    phone_cols = ["phone_number", "billing_phone_number"]
    for col in phone_cols:
        if col in df.columns:
            df[col] = df[col].apply(
                lambda x: re.sub(r"\D", "", str(x))[-10:] if pd.notna(x) and str(x).strip() else None
            )

    # 3. Time columns parsing (practices.work_start_time, work_end_time)
    for time_col in ("work_start_time", "work_end_time"):
        if time_col in df.columns:
            def parse_time(val):
                if pd.isna(val) or val is None:
                    return None
                s = str(val).strip()
                if not s or s == "None":
                    return None
                try:
                    return datetime.time.fromisoformat(s)
                except Exception:
                    return None
            df[time_col] = df[time_col].apply(parse_time)

    # 4. Date array columns parsing (date_of_service in timeline tables)
    if "date_of_service" in df.columns:
        def parse_date_array(val):
            if pd.isna(val) or val is None:
                return None
            if isinstance(val, list):
                return val
            s = str(val).strip()
            if not s or s in ("{}", "None"):
                return []
            s = s.strip("{}")
            return [d.strip() for d in s.split(",") if d.strip()]
        df["date_of_service"] = df["date_of_service"].apply(parse_date_array)

    # 5. UUID parsing (agent_conversation.session_id)
    if "session_id" in df.columns and table_name == "agent_conversation":
        df["session_id"] = df["session_id"].apply(
            lambda x: str(x).strip() if pd.notna(x) and str(x).strip() and str(x).strip() != "None" else None
        )

    # 6. Type retention & NULL handling
    for col in df.columns:
        if col not in tbl.schema.names:
            continue
        arrow_type_str = str(tbl.schema.field(col).type).lower()
        if arrow_type_str.startswith("int"):
            if df[col].dtype == "float64" or df[col].isna().any():
                df[col] = df[col].apply(lambda x: int(x) if pd.notna(x) else None)
        elif arrow_type_str.startswith("bool"):
            if df[col].isna().any():
                df[col] = df[col].apply(lambda x: bool(x) if pd.notna(x) else None)
        elif arrow_type_str.startswith("string") and col not in ("date_of_service", "work_start_time", "work_end_time"):
            if df[col].isna().any():
                df[col] = df[col].apply(lambda x: str(x) if pd.notna(x) else None)
    return df


def get_db_engine(db_url: Optional[str] = None, db_name: Optional[str] = None) -> sqlalchemy.engine.Engine:
    """Create SQLAlchemy engine using environment variables or custom URL/DB name."""
    if db_url:
        return sqlalchemy.create_engine(db_url)

    target_db = db_name or os.getenv("POSTGRES_DB", "uatlive_local")
    db_user = os.getenv("POSTGRES_USER", "postgres")
    db_pass = os.getenv("POSTGRES_PASSWORD", "postgres")
    db_host = os.getenv("DB_HOST", "localhost")
    db_port = os.getenv("HOST_DB_PORT", "5434")

    connection_string = f"postgresql+psycopg://{db_user}:{db_pass}@{db_host}:{db_port}/{target_db}"
    return sqlalchemy.create_engine(connection_string)


def verify_database_safety(engine: sqlalchemy.engine.Engine, operation_name: str) -> None:
    """Ensure destructive operations only run on designated local development/test databases."""
    url = engine.url
    database = url.database or ""
    host = url.host or ""

    is_local_db = (
        "uatlive_local" in database
        or "uatlive_test" in database
        or database.endswith("_local")
        or database.endswith("_test")
        or database.endswith("_dev")
    )
    is_local_host = host in ["localhost", "127.0.0.1", "0.0.0.0"]

    if not (is_local_db and is_local_host):
        raise PermissionError(
            f"SAFETY CHECK FAILED: Cannot perform destructive operation '{operation_name}' on "
            f"database '{database}' at '{host}'. "
            f"Destructive operations are strictly restricted to local development databases (uatlive_local, uatlive_test)."
        )


def generate_markdown_report(
    report_path: Path,
    source_dir: Path,
    summary_data: List[Dict[str, Any]],
    total_files_discovered: int,
    total_files_imported: int,
    total_rows_imported: int,
    is_dry_run: bool
) -> None:
    """Generate a clean, professional Markdown report under reports/."""
    report_path.parent.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    failed_tables = [s for s in summary_data if s.get("status") == "FAILED"]
    skipped_tables = [s for s in summary_data if s.get("status") == "SKIPPED"]
    success_tables = [s for s in summary_data if s.get("status") in ("SUCCESS", "PREVIEW")]

    overall_status = "SUCCESS" if not failed_tables and total_files_discovered == total_files_imported else "FAILED"
    if is_dry_run:
        overall_status = "DRY-RUN COMPLETED"

    content = f"""# UATLive Database Import Validation Report

**Generated At:** {timestamp}  
**Source Directory:** `{source_dir.name}/`  
**Execution Mode:** `{"DRY-RUN (Preview Only)" if is_dry_run else "LIVE IMPORT"}`  
**Final Status:** **{overall_status}**

---

## 1. Executive Summary

| Metric | Count |
| :--- | :--- |
| **Total Parquet Files Discovered** | **{total_files_discovered}** |
| **Total Parquet Files Processed/Imported** | **{total_files_imported}** |
| **Failed Files** | **{len(failed_tables)}** |
| **Total Logical Tables** | **{len(summary_data)}** |
| **Successfully Processed Tables** | **{len(success_tables)}** |
| **Skipped Tables (Already Existing)** | **{len(skipped_tables)}** |
| **Total Rows Discovered** | **{sum(s.get("source_rows", 0) for s in summary_data)}** |
| **Total Rows Ingested to Database** | **{total_rows_imported}** |

---

## 2. Table Ingestion & Verification Summary

| Target Schema & Table | Files | Source Rows | Dest Rows | Schema Status | Ingestion Status |
| :--- | :---: | :---: | :---: | :---: | :---: |
"""
    for item in summary_data:
        full_name = f"`{item['schema']}.{item['table']}`"
        files_cnt = item['files_count']
        src_rows = item['source_rows']
        dest_rows = item['dest_rows'] if not is_dry_run else "N/A"
        schema_st = "Compatible" if item['schema_consistent'] else "Inconsistent"
        ingest_st = item['status']
        content += f"| {full_name} | {files_cnt} | {src_rows} | {dest_rows} | {schema_st} | **{ingest_st}** |\n"

    content += """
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

"""
    for item in summary_data:
        content += f"### `{item['schema']}.{item['table']}`\n\n"
        content += f"- **Files:** {item['files_count']} ({', '.join(Path(f).name for f in item['files'])})\n"
        content += f"- **Row Count:** {item['source_rows']}\n"
        content += "- **Columns & Reconstructed PostgreSQL Types:**\n\n"
        content += "| Column Name | Parquet Data Type | Reconstructed PostgreSQL Type |\n"
        content += "| :--- | :--- | :--- |\n"
        for col_name, arrow_type, pg_type in item.get("columns_typed", []):
            content += f"| `{col_name}` | `{arrow_type}` | `{pg_type}` |\n"
        content += "\n"

    if failed_tables:
        content += "## 5. Errors and Failure Details\n\n"
        for item in failed_tables:
            content += f"- **Table:** `{item['schema']}.{item['table']}`: {item.get('error')}\n"

    with open(report_path, "w", encoding="utf-8") as f:
        f.write(content)

    print(f"\n[INFO] Comprehensive report successfully written to: {report_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="UATLive Database Parquet Importer")
    parser.add_argument("--source-dir", type=str, default=None, help="Custom source directory containing tables")
    parser.add_argument("--dry-run", action="store_true", help="Preview discovered files and schemas without writing to DB")
    parser.add_argument("--reset", action="store_true", help="Drop and recreate existing tables before importing")
    parser.add_argument("--truncate", action="store_true", help="Truncate existing tables before importing")
    parser.add_argument("--batch-size", type=int, default=2000, help="Batch insertion chunk size (default: 2000)")
    parser.add_argument("--db-name", type=str, default=None, help="Target database name (default: POSTGRES_DB or uatlive_local)")
    parser.add_argument("--db-url", type=str, default=None, help="Custom SQLAlchemy database connection URL")
    parser.add_argument("--report-dir", type=str, default="reports", help="Directory for generated reports")
    args = parser.parse_args()

    project_root = locate_project_root()
    # Load environment variables from .env
    env_file = project_root / ".env"
    if env_file.exists():
        load_dotenv(dotenv_path=env_file)
    else:
        load_dotenv()

    # Determine source directory
    custom_source = args.source_dir or os.getenv("SOURCE_DIR")
    try:
        source_dir = find_source_directory(project_root, custom_source)
    except FileNotFoundError as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        sys.exit(1)

    print(f"================================================================================")
    print(f" UATLive Database Parquet Importer")
    print(f" Project Root:     {project_root}")
    print(f" Source Directory: {source_dir}")
    print(f" Execution Mode:   {'DRY-RUN (Preview Only)' if args.dry_run else 'LIVE INGESTION'}")
    if args.reset:
        print(f" Ingestion Mode:   RESET (Drop and recreate existing tables)")
    elif args.truncate:
        print(f" Ingestion Mode:   TRUNCATE (Clear existing table rows)")
    else:
        print(f" Ingestion Mode:   SAFE APPEND (Skip existing populated tables)")
    print(f"================================================================================")

    # Discover tables and order topologically (parents before children)
    tables = discover_parquet_tables(source_dir)
    tables = order_tables_topologically(tables)
    total_files_discovered = sum(len(t["files"]) for t in tables.values())

    print(f"[DISCOVERY] Discovered {len(tables)} logical tables comprising {total_files_discovered} Parquet files.\n")

    engine = None
    if not args.dry_run:
        engine = get_db_engine(args.db_url, args.db_name)
        # Defer foreign key triggers during bulk load to permit arbitrary table order
        @sqlalchemy.event.listens_for(engine, "connect")
        def set_replica_role(dbapi_connection, connection_record):
            try:
                with dbapi_connection.cursor() as cur:
                    cur.execute("SET session_replication_role = 'replica';")
            except Exception:
                pass
        if args.reset:
            verify_database_safety(engine, "RESET (DROP TABLES)")
        elif args.truncate:
            verify_database_safety(engine, "TRUNCATE TABLES")

        # Test database connectivity
        try:
            with engine.connect() as conn:
                version = conn.execute(text("SELECT version();")).scalar()
                print(f"[DATABASE] Connected successfully to PostgreSQL: {version.split(',')[0]}\n")
        except Exception as e:
            print(f"[ERROR] Database connection failed: {e}", file=sys.stderr)
            sys.exit(1)

    summary_data: List[Dict[str, Any]] = []
    total_files_imported = 0
    total_rows_imported = 0

    for folder_name, table_info in tables.items():
        schema_name = sanitize_identifier(table_info["schema"])
        table_name = sanitize_identifier(table_info["table"])
        files = table_info["files"]

        # Inspect schema
        inspection = inspect_table_schema(table_info)
        source_rows = inspection["row_count"]
        schema_consistent = inspection["schema_consistent"]
        columns = inspection["columns"]

        # Map to SQLAlchemy types matching official schema definitions
        sql_dtype_map = {}
        columns_typed = []
        for col_name, arrow_type in columns:
            sql_type = get_column_sqlalchemy_type(table_name, col_name, arrow_type)
            sql_dtype_map[col_name] = sql_type
            columns_typed.append((col_name, arrow_type, sql_type.__class__.__name__))

        record: Dict[str, Any] = {
            "folder_name": folder_name,
            "schema": schema_name,
            "table": table_name,
            "files_count": len(files),
            "files": [str(f) for f in files],
            "source_rows": source_rows,
            "dest_rows": 0,
            "schema_consistent": schema_consistent,
            "columns_typed": columns_typed,
            "status": "PENDING",
            "error": None
        }

        if inspection["error"]:
            record["status"] = "FAILED"
            record["error"] = inspection["error"]
            summary_data.append(record)
            print(f"[-] {schema_name}.{table_name:<30} FAILED: {inspection['error']}")
            continue

        if args.dry_run:
            record["status"] = "PREVIEW"
            summary_data.append(record)
            total_files_imported += len(files)
            print(f"[PREVIEW] {schema_name}.{table_name:<32} Files: {len(files):<2} | Rows: {source_rows:<6} | Cols: {len(columns):<2}")
            continue

        # Ingestion phase
        try:
            with engine.begin() as conn:
                # Ensure schema exists
                conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{schema_name}";'))

                # Check if table already exists
                table_exists_query = text("""
                    SELECT EXISTS (
                        SELECT FROM information_schema.tables 
                        WHERE table_schema = :s AND table_name = :t
                    );
                """)
                table_exists = conn.execute(table_exists_query, {"s": schema_name, "t": table_name}).scalar()

                if table_exists:
                    existing_count = conn.execute(text(f'SELECT count(*) FROM "{schema_name}"."{table_name}";')).scalar()
                    if args.reset:
                        conn.execute(text(f'DROP TABLE "{schema_name}"."{table_name}" CASCADE;'))
                    elif args.truncate:
                        conn.execute(text(f'TRUNCATE TABLE "{schema_name}"."{table_name}" CASCADE;'))
                    elif existing_count > 0:
                        record["status"] = "SKIPPED"
                        record["dest_rows"] = existing_count
                        summary_data.append(record)
                        total_files_imported += len(files)
                        print(f"[SKIP]    {schema_name}.{table_name:<32} Table exists with {existing_count} rows. (Use --reset to overwrite)")
                        continue

            # Query actual columns in the database table (excluding generated columns)
            target_col_names = None
            try:
                with engine.connect() as conn:
                    db_cols = conn.execute(text("""
                        SELECT column_name
                        FROM information_schema.columns
                        WHERE table_schema = :s AND table_name = :t
                          AND (is_generated IS NULL OR is_generated = 'NEVER')
                        ORDER BY ordinal_position
                    """), {"s": schema_name, "t": table_name}).fetchall()
                    if db_cols:
                        target_col_names = set(r[0] for r in db_cols)
            except Exception:
                target_col_names = None

            # Ingest files (if multiple files, append sequentially)
            table_dest_rows = 0
            for file_path in files:
                tbl = pq.read_table(str(file_path))
                df = tbl.to_pandas()
                df = clean_dataframe_types(tbl, df, table_name=table_name)

                # Filter df to only columns that actually exist in the database table
                if target_col_names:
                    valid_cols = [c for c in df.columns if c in target_col_names]
                    df = df[valid_cols]

                # Filter sql_dtype_map to match df columns
                chunk_dtypes = {c: sql_dtype_map[c] for c in df.columns if c in sql_dtype_map}

                # Use to_sql with multi-insert chunks
                df.to_sql(
                    name=table_name,
                    schema=schema_name,
                    con=engine,
                    if_exists="append",
                    index=False,
                    dtype=chunk_dtypes,
                    chunksize=args.batch_size,
                    method="multi"
                )

            # Sync identity sequence if exists
            try:
                with engine.begin() as conn:
                    conn.execute(text(f"""
                        DO $$ BEGIN
                            IF pg_get_serial_sequence('"{schema_name}"."{table_name}"', 'id') IS NOT NULL THEN
                                PERFORM setval(pg_get_serial_sequence('"{schema_name}"."{table_name}"', 'id'),
                                               COALESCE((SELECT MAX(id) FROM "{schema_name}"."{table_name}"), 1));
                            END IF;
                        END $$;
                    """))
            except Exception:
                pass

            # Validate imported row count
            with engine.connect() as conn:
                table_dest_rows = conn.execute(text(f'SELECT count(*) FROM "{schema_name}"."{table_name}";')).scalar()

            record["dest_rows"] = table_dest_rows
            if table_dest_rows == source_rows:
                record["status"] = "SUCCESS"
                total_files_imported += len(files)
                total_rows_imported += table_dest_rows
                print(f"[SUCCESS] {schema_name}.{table_name:<32} Ingested {table_dest_rows:>6} rows (Source: {source_rows})")
            else:
                record["status"] = "FAILED"
                record["error"] = f"Row count mismatch: expected {source_rows}, found {table_dest_rows}"
                print(f"[ERROR]   {schema_name}.{table_name:<32} Row mismatch! Source: {source_rows}, Dest: {table_dest_rows}")

        except Exception as e:
            record["status"] = "FAILED"
            record["error"] = str(e)
            print(f"[ERROR]   {schema_name}.{table_name:<32} Ingestion failed: {e}")

        summary_data.append(record)

    # Generate Reports
    report_dir = project_root / args.report_dir
    report_filename = "dry_run_report.md" if args.dry_run else "import_report.md"
    generate_markdown_report(
        report_path=report_dir / report_filename,
        source_dir=source_dir,
        summary_data=summary_data,
        total_files_discovered=total_files_discovered,
        total_files_imported=total_files_imported,
        total_rows_imported=total_rows_imported,
        is_dry_run=args.dry_run
    )

    # Also generate a discovery report if not exists or during dry-run
    discovery_report_path = report_dir / "discovery_report.md"
    generate_markdown_report(
        report_path=discovery_report_path,
        source_dir=source_dir,
        summary_data=summary_data,
        total_files_discovered=total_files_discovered,
        total_files_imported=total_files_discovered,
        total_rows_imported=sum(s.get("source_rows", 0) for s in summary_data),
        is_dry_run=True
    )

    print(f"\n================================================================================")
    print(f" Summary: Discovered: {total_files_discovered} files | Processed: {total_files_imported} | Rows Ingested: {total_rows_imported}")
    print(f"================================================================================")


if __name__ == "__main__":
    main()
