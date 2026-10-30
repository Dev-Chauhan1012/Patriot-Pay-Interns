# Patriot Pay - Hybrid Database Anonymizer (SQL JOIN Approach)

A high-performance, HIPAA-compliant automated data anonymization pipeline for PostgreSQL. Designed to sanitize Protected Health Information (PHI) across relational tables, unstructured free-text fields, and nested JSON structures while preserving 100% referential integrity, temporal consistency, and data utility.

---

## 🚀 Key Features & Architecture

The anonymizer operates as a **4-step hybrid pipeline** inside a **single atomic ACID transaction** (all changes succeed together or automatically roll back on error):

1. **Step 1: Root Entity Anonymization (`patients`)**
   - Bulk updates 9 direct fields (`first_name`, `middle_name`, `last_name`, `phone_number`, `email_address`, `dob`, `city`, `state`, `zip_code`).
   - Generates deterministic patient date-shift offsets using cryptographic SHA-256 hashing.
   - Ensures age and visit intervals remain consistent by shifting all related dates by the same backward-only offset (30 to 730 days into the past).

2. **Step 2: Relational Set-Based Anonymization (`claims`)**
   - Synchronizes `patient_full_name` directly with `patients.full_name` using high-speed PostgreSQL set-based joins.
   - Applies the patient's exact date offset to `date_of_service` using a session-scoped temporary table.
   - Updates distinct provider names in bulk without row-by-row locking.

3. **Step 3: Clinical Free-Text Sanitization (`claim_details` & `reminders_timeline`)**
   - Sanitizes `description` and `message` columns using patient-scoped word-boundary regex (`\b`).
   - Prevents word corruption (e.g. preserves clinical terms, drug names, or words like "Daily" and "May" while precisely redacting patient names and emails).

4. **Step 4: Nested JSON & URL Traversal (`payments` & `payment_timeline`)**
   - Recursively walks JSON metadata dictionaries and claim snapshots.
   - Utilizes a persistent `UrlRegistry` guaranteeing that URLs appearing in direct columns and nested JSON receive the exact same synthetic replacement URL.

---

## 📁 Repository Structure

```text
├── runner.py          # Main coordinator and execution pipeline (Steps 1–4)
├── strategies.py      # Faker generators, SHA-256 date shifting, UrlRegistry
├── config.py          # Table registry and sensitive field definitions
├── db.py              # PostgreSQL connection manager & transactional helper
├── requirements.txt   # Python package dependencies
├── .env.example       # Template for database environment variables
├── .gitignore         # Ignores secrets, database dumps, and virtual environments
└── README.md          # Project documentation
```

---

## 🛠️ Prerequisites & Installation

### 1. Requirements
- Python 3.10+
- PostgreSQL 12+ (local or Amazon RDS)

### 2. Clone the Repository & Switch Branch
```bash
git clone https://github.com/Dev-Chauhan1012/Patriot-Pay-Interns.git
cd Patriot-Pay-Interns
git checkout sunil
```

### 3. Create & Activate Virtual Environment
```bash
# Windows (PowerShell)
python -m venv .venv
.venv\Scripts\Activate.ps1

# Linux / macOS
python3 -m venv .venv
source .venv/bin/activate
```

### 4. Install Dependencies
```bash
pip install -r requirements.txt
```

---

## ⚙️ Configuration

1. Copy the example environment file:
   ```bash
   cp .env.example .env
   ```
2. Open `.env` and set your PostgreSQL database credentials:
   ```ini
   DATABASE_HOST=localhost
   DATABASE_PORT=5432
   DATABASE_NAME=patriot_pay_db
   DATABASE_USER=postgres
   DATABASE_PASSWORD=your_password
   DATABASE_SSLMODE=prefer
   ```

---

## ▶️ Running the Anonymizer

Execute the main runner:

```bash
python runner.py
```

### Verification & Dry-Run Mode
By default, the script logs execution progress for each of the 4 steps:
- Step 1: Patients processed and name mappings stored.
- Step 2: Claims synchronized and date-shifted via set-based SQL JOIN.
- Step 3: Free-text descriptions and reminder messages sanitized.
- Step 4: JSON metadata and invoice URLs transformed.

---

## 🔒 Security Best Practices
- **Never commit `.env`**: Contains actual database passwords and hostnames.
- **Never commit raw SQL dumps**: Contains production/staging PHI before anonymization.
- Always run the anonymizer in a staging, UAT, or isolated sandbox environment before deploying across test pipelines.
