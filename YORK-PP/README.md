# UATLive Database Parquet Ingestion & PostgreSQL Environment

This repository provides an automated, reproducible Docker-based PostgreSQL setup and a robust Parquet ingestion utility designed to reconstruct the `uatlive` dataset for local inspection and downstream analysis.

---

## 1. Project Overview & Source Inspection

### Source Directory Discovery
- **Configured Target:** `uatlive_database/`
- **Actual Directory Present:** `uatlive-snapshot/`
- **Archive Metadata:** `__MACOSX/` (contains AppleDouble resource-fork files `._*`, automatically excluded from discovery and ingestion).

> [!NOTE]
> **Source Directory Auto-Detection:**
> The ingestion script [`scripts/import_parquet.py`](file:///scripts/import_parquet.py) automatically resolves the source directory by checking `--source-dir`, the `SOURCE_DIR` environment variable, `uatlive_database`, and `uatlive-snapshot` relative to the project root. Per requirements, no files were renamed, moved, or deleted, and no empty directory was fabricated.

### Snapshot Characteristics
- **Total Parquet Files Discovered:** 42 files (1 partition part per table).
- **Total Logical Tables:** 42 tables in the `public` schema.
- **Total Source Rows:** 4,123 rows (26 tables with data, 16 empty schema tables).
- **Total Columns Ingested:** 479 columns.
- **Data Types Reconstructed:** `BIGINT`, `INTEGER`, `SMALLINT`, `TEXT`, `BOOLEAN`, `TIMESTAMP`.

---

## 2. Prerequisites

- **Docker Desktop** (v20+ with Docker Compose v2+)
- **Python 3.10+**
- **DBeaver Community** or any standard PostgreSQL GUI client

---

## 3. Quick Start & Execution Instructions

### Step 1: Environment Configuration
Copy the template configuration file:
```bash
cp .env.example .env
```
Inspect `.env` and verify settings:
```ini
POSTGRES_DB=uatlive_local
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
HOST_DB_PORT=5434
SOURCE_DIR=uatlive-snapshot
```
> [!TIP]
> **Port Conflict Handling:**
> If host port `5432` or `5433` is already bound by other local services (such as existing PostgreSQL instances), change `HOST_DB_PORT` in `.env` to `5434` or any available port. The container will bind `${HOST_DB_PORT}:5432`.

---

### Step 2: Start PostgreSQL Container
Start PostgreSQL 16 container in detached mode using Docker Compose:
```bash
docker compose up -d
```

---

### Step 3: Verify PostgreSQL Container Readiness
Check that the container is healthy:
```bash
docker compose ps
```
The status should report `Up (healthy)`.

Verify logs if needed:
```bash
docker compose logs -f postgres
```

---

### Step 4: Install Python Dependencies
Install required ingestion and database packages:
```bash
pip install -r requirements.txt
```

---

### Step 5: Run Discovery / Dry-Run Mode
Execute a dry-run to discover Parquet files, inspect schemas, and preview table mappings without writing to the database:
```bash
python scripts/import_parquet.py --dry-run
```
This generates [`reports/discovery_report.md`](file:///reports/discovery_report.md) and [`reports/dry_run_report.md`](file:///reports/dry_run_report.md).

---

### Step 6: Execute the Import
Run the import utility to create PostgreSQL schemas, tables, and ingest all data batches:
```bash
python scripts/import_parquet.py --reset
```
Flags:
- `--reset`: Drops and recreates existing tables before ingesting (restricted to `uatlive_local` development databases for safety).
- `--truncate`: Clears existing rows without dropping tables.
- (No flag): Safely skips tables that already contain data to avoid duplicate records.
- `--batch-size 2000`: Batch chunk size for multi-row insertion (default: 2000).

This generates a full audit log in [`reports/import_report.md`](file:///reports/import_report.md).

---

### Step 7: Validate Imported Tables
Run an idempotent verification by re-running the script without flags:
```bash
python scripts/import_parquet.py
```
All tables will be marked `[SKIP]` as they are already populated, demonstrating duplicate-import protection.

---

### Step 8: Stop the Container Without Losing Persisted Data
To stop the database container while preserving all imported data on the named Docker volume (`uatlive_pgdata`):
```bash
docker compose down
```
> [!CAUTION]
> Do NOT pass `-v` or `--volumes` to `docker compose down` unless you want to destroy the persistent volume.

To restart the database later:
```bash
docker compose up -d
```
All 42 tables and 4,123 rows remain immediately available.

---

## 4. Schema & Relationship Architecture

### Reconstructed vs. Original Database
Parquet snapshot files store serialized columnar records and basic Spark SQL data types, but do not contain relational constraints.

Therefore:
1. **Compatible Schema Reconstruction:** Tables and columns are reconstructed using appropriate PostgreSQL data types matching the source data without artificial truncations.
2. **No Invented Constraints:** No primary keys, foreign keys, unique constraints, check constraints, default sequences, or triggers have been fabricated.
3. **Referential Integrity:** Referential integrity is **not enforced at the database layer** during this preparation phase.
4. **Metadata Required for Future Restoration:**
   - The original Django migration history is stored in the imported table `public.django_migrations` (app `django_setup`).
   - Restoring full foreign key constraints requires access to the original Django models (`models.py`) or original PostgreSQL DDL dump files.

---

## 5. DBeaver Connection & Inspection Guide

### Connection Parameters
Open **DBeaver** -> **Database** -> **New Database Connection** -> **PostgreSQL**:

| Setting | Value |
| :--- | :--- |
| **Host** | `localhost` (or `127.0.0.1`) |
| **Port** | `5434` *(or the port defined in `.env`)* |
| **Database** | `uatlive_local` |
| **Username** | `postgres` *(from `.env`)* |
| **Password** | `postgres` *(from `.env`)* |

Click **Test Connection ...** and then **Finish**.

---

### Inspection SQL Queries

Execute these queries in the DBeaver SQL Editor:

#### 1. List All Tables and Schemas
```sql
SELECT 
    table_schema, 
    table_name, 
    table_type
FROM information_schema.tables
WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY table_schema, table_name;
```

#### 2. Inspect Columns and Data Types
```sql
SELECT 
    table_schema, 
    table_name, 
    column_name, 
    ordinal_position, 
    data_type, 
    is_nullable
FROM information_schema.columns
WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY table_schema, table_name, ordinal_position;
```

#### 3. Inspect Table Row Counts
```sql
SELECT 
    schemaname, 
    relname AS table_name, 
    n_live_tup AS estimated_rows
FROM pg_stat_user_tables
ORDER BY relname;
```

#### 4. Check Constraints (Primary Keys & Foreign Keys)
```sql
SELECT
    tc.table_schema, 
    tc.table_name, 
    tc.constraint_name, 
    tc.constraint_type, 
    kcu.column_name,
    ccu.table_schema AS foreign_table_schema,
    ccu.table_name AS foreign_table_name,
    ccu.column_name AS foreign_column_name 
FROM information_schema.table_constraints AS tc 
JOIN information_schema.key_column_usage AS kcu
  ON tc.constraint_name = kcu.constraint_name
  AND tc.table_schema = kcu.table_schema
LEFT JOIN information_schema.constraint_column_usage AS ccu
  ON ccu.constraint_name = tc.constraint_name
  AND ccu.table_schema = tc.table_schema
WHERE tc.table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY tc.table_schema, tc.table_name, tc.constraint_name;
```
*(Returns 0 rows, verifying that no artificial constraints were assumed).*

---

## 6. Project File Layout

```text
YORK-PP/
├── docker-compose.yml       # Official PostgreSQL 16 container definition with healthcheck
├── .env.example             # Configuration template with placeholders
├── .env                     # Local environment configuration (git-ignored)
├── .gitignore               # Ignores .env, Python caches, dumps, OS metadata
├── requirements.txt         # Python dependencies
├── README.md                # Project documentation and execution instructions
├── scripts/
│   └── import_parquet.py    # Reusable Parquet discovery, conversion & ingestion utility
├── reports/
│   ├── discovery_report.md  # Detailed audit of discovered Parquet files and schemas
│   ├── import_report.md     # Audit report of imported tables and verification
│   └── dry_run_report.md    # Dry-run preview report
└── uatlive-snapshot/        # Source Parquet snapshot data (42 table subfolders)
```
