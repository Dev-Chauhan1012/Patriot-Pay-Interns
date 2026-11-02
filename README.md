# Patriot Pay Database Anonymizer

An automated, HIPAA-compliant data anonymization pipeline for PostgreSQL healthcare databases. It de-identifies Protected Health Information (PHI) across relational tables, clinical free-text notes, and nested JSON structures in sub-second execution time (< 0.5s) while preserving referential integrity and realistic date intervals.

---

## What Is Our Goal?

Development, QA, and staging environments require realistic data to build features and test software. However, using production healthcare data creates extreme legal liability under HIPAA regulations, where exposing real patient identities can carry fines of $50,000 or more per violation.

Our goal is to completely sanitize production databases for testing while ensuring:
1. **Clinical and Date Realism**: Patient age calculations and chronological intervals between clinic visits stay mathematically accurate.
2. **Referential Integrity**: Primary and foreign key relationships (`patient_id`, `claim_id`) remain intact so reporting dashboards and applications function without errors.
3. **High Performance and Low Overhead**: The entire process executes in under half a second using less than 50 MB of RAM, allowing it to run easily inside CI/CD pipelines or on small cloud instances.

---

## Why a Table-Wise Approach?

Treating every database table the same way causes severe performance and data quality issues:
* **Row-by-row loops in application code** require thousands of network round-trips to the database, causing long runtimes and connection timeouts.
* **Pure SQL updates** cannot easily traverse and modify deeply nested, arbitrary JSON structures without risk of schema corruption.
* **Blind string replacement** corrupts medical terminology. For example, replacing a patient named "Ann" corrupts "Annual Checkup" into "Davidual Checkup", or changes the clinical abbreviation for the month "May".

To prevent these issues, the pipeline classifies tables into four categories and applies the optimal tool for each data type:

| Table Category | Tables | Stored Data | Selected Strategy | Rationale |
| :--- | :--- | :--- | :--- | :--- |
| **1. Root Entity** | `patients` | Direct identifiers (names, contact info, DOB) | In-memory Faker + Cryptographic Date Shift | Generates format-valid demographics and keeps patient age calculations consistent. |
| **2. Relational Child** | `claims` | Billing records linked by `patient_id` | Set-based SQL JOIN | PostgreSQL executes updates in bulk inside the database engine at native speed. |
| **3. Clinical Free-Text** | `claim_details`, `reminders_timeline` | Procedure descriptions and outbound SMS notes | Patient-scoped regex with word boundaries (`\b`) | Replaces only the specific patient's names without corrupting clinical terms. |
| **4. Nested JSON and URLs** | `payments`, `payment_timeline` | Embedded metadata, claim snapshots, and invoice URLs | Recursive JSON traversal + Central URL Registry | Safely sanitizes nested keys and ensures URLs match across standard columns and JSON snapshots. |

---

## How Each Table Category Works

### 1. Root Entity (`patients`)
* **Target Columns**: `first_name`, `middle_name`, `last_name`, `phone_number`, `email_address`, `dob`, `address1`, `city`, `state`, `zip_code`.
* **Method**:
  * Direct identity fields are replaced using synthetic generators (`Faker`).
  * Dates of birth are shifted using a deterministic day offset derived from a SHA-256 hash of the patient's primary key:
    $$\text{Offset} = (\text{SHA256}(\text{patient\_id}) \pmod{730}) - 365 \quad \text{days}$$
  * Shifting both the patient's birth date and all downstream visit dates by the exact same day offset guarantees that patient age calculations and visit intervals remain consistent.

### 2. Relational Child Tables (`claims`)
* **Target Columns**: `patient_full_name`, `date_of_service`, `provider_name`.
* **Method**:
  * Instead of retrieving and updating rows one by one in Python, patient offsets are loaded into a temporary session table.
  * PostgreSQL executes a single set-based SQL `UPDATE ... FROM patients JOIN ...` query.
  * This eliminates network latency and updates thousands of linked rows in a few milliseconds.

### 3. Clinical Free-Text Notes (`claim_details`, `reminders_timeline`)
* **Target Columns**: `claim_details.description`, `reminders_timeline.message`.
* **Method**:
  * Patient notes often contain text such as `"99214: OFFICE VISIT for patient John Doe established 25 mins"`.
  * The sanitizer applies regex word boundaries (`\bJohn\b`) and strictly scopes search terms to the patient associated with that specific row.
  * Scoping searches to the individual patient prevents false positives and protects common words like "Daily", "May", or "Bill".

### 4. Nested JSON and URLs (`payments`, `payment_timeline`)
* **Target Columns**: `payments.metadata`, `payment_timeline.claims_snapshot`, and invoice URL columns.
* **Method**:
  * Deep JSON payloads are recursively traversed in memory to locate and pseudonymize sensitive dictionary keys.
  * A shared `UrlRegistry` maps each real URL to a unique synthetic URL.
  * This ensures that an invoice URL in a database column matches the exact same URL stored inside a nested JSON snapshot.

---

## Core Guarantees

1. **Transactional Atomicity (ACID)**:  
   The entire anonymization pipeline runs within a single database transaction. If any failure occurs, an automatic rollback is triggered. No partial or corrupted state is ever saved.

2. **Financial Consistency**:  
   All claims satisfy the fundamental medical accounting formula:
   $$\text{total\_due} = \text{total\_fee} - \text{total\_paid} - \text{total\_insurance} - \text{total\_network\_discount}$$
   This ensures financial reports and dashboards do not produce negative balances or calculation errors.

3. **Deterministic Date Shifting**:  
   Because date offsets are calculated deterministically per patient, clinical timelines stay chronologically sound. Visits always occur after the birth date, and past visits never shift into the future.

4. **Resource Efficiency**:  
   The script uses under 50 MB of process memory and completes execution in approximately 0.4 seconds on basic hardware.

---

## Project Structure

```text
├── runner.py          # Coordinates execution of the four pipeline stages in order
├── strategies.py      # Core logic: Faker rules, date shifting, UrlRegistry, and JSON sanitizer
├── config.py          # Declarative configuration defining table types and target columns
├── db.py              # PostgreSQL database wrapper: connection management and bulk execution
├── requirements.txt   # Python package dependencies (psycopg2-binary, faker)
├── .env.example       # Template for database connection configuration
├── .gitignore         # Ignores credentials, local dumps, and temporary logs
└── README.md          # Project documentation
```

---

## Setup and Usage

### Prerequisites
* Python 3.10 or higher
* PostgreSQL 12 or higher

### 1. Environment Setup

```bash
# Clone repository and enter directory
cd patriot_Pay_join_approch

# Create virtual environment
python -m venv .venv

# Activate virtual environment
# Windows (PowerShell):
.venv\Scripts\Activate.ps1

# Linux / macOS:
source .venv/bin/activate

# Install required dependencies
pip install -r requirements.txt
```

### 2. Database Configuration

Copy the example configuration file:
```bash
cp .env.example .env
```

Update `.env` with your PostgreSQL connection parameters:
```ini
DATABASE_HOST=localhost
DATABASE_PORT=5432
DATABASE_NAME=uatlive_local_test
DATABASE_USER=postgres
DATABASE_PASSWORD=your_password
DATABASE_SSLMODE=prefer
```

### 3. Run the Anonymizer

Execute the pipeline runner:
```bash
python runner.py
```

Console output upon successful execution:
```text
==================================================
Patriot Pay Hybrid Database Anonymizer
==================================================
  Updated all direct fields for 370 patients.
  Updated 402 claims in 1 bulk query via set-based SQL JOIN.
  Updated 634 rows in 'claim_details' in 1 bulk query.
  Updated 319 rows in 'reminders_timeline' in 1 bulk query.
  Updated 6 rows in 'payments' in 1 bulk query.
  Updated 6 rows in 'payment_timeline' in 1 bulk query.
==================================================
PERFORMANCE BENCHMARK
==================================================
Main Script Time : 0.39 seconds
Total Script Time: 0.42 seconds
Memory Usage     : 46.31 MB
==================================================
```

---

## Performance Benchmarks

Measured on standard AWS Free Tier infrastructure (EC2 `t3.micro` + RDS PostgreSQL `db.t4g.micro`):

| Metric | Target | Measured Result | Status |
| :--- | :---: | :---: | :---: |
| **Total Script Execution Time** | < 5.00s | **0.428s** | Exceeds Target |
| **Peak Working Set Memory (RAM)** | < 256 MB | **46.31 MB** | Minimal Footprint |
| **Database Transaction Time** | < 3.00s | **0.391s** | Sub-Second |
| **Transactional Atomicity** | 100% | **100%** | Single Commit / Auto Rollback |
| **PHI Field Sanitization** | 100% | **19 of 19 fields** | Fully Sanitized |
