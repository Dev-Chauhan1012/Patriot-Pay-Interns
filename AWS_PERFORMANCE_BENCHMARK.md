# AWS Cloud Performance Benchmark Report

**Project**: Patriot Pay Hybrid Anonymizer (`patriot_Pay_join_approch`)  
**Test Date**: October 29, 2026  
**AWS Region**: `ap-south-1` (Asia Pacific - Mumbai)  

---

## 1. Cloud Infrastructure Environment

| Component | AWS Resource | Specifications | Pricing / Tier |
| :--- | :--- | :--- | :--- |
| **Compute Server** | Amazon EC2 | `t3.micro` (2 vCPUs, 1.0 GiB RAM, Ubuntu 24.04 LTS) | AWS Free Tier ($0.00) |
| **Database Server** | Amazon RDS | PostgreSQL (`db.t4g.micro`, Single-AZ, 20 GiB SSD) | AWS Free Tier ($0.00) |
| **Network** | AWS VPC | Same Default VPC (`ap-south-1`), Internal network ping < 1 ms | Free ($0.00) |
| **Security** | Security Groups | Private RDS (`Public Access: No`), SSL Encrypted (`sslmode=require`) | Free ($0.00) |

---

## 2. Benchmark Results Summary

```text
==================================================
🚀 HYBRID ANONYMIZATION RUNNER - AWS BENCHMARK
==================================================

[Step 1/4] Anonymizing root table: 'patients' in bulk...
  • Found 370 patients to anonymize.
  • Updated all 9 direct fields for 370 patients (full_name auto-generated).
  • Stored 329 name mappings in memory.

[Step 2/4] Anonymizing 'claims' via set-based SQL JOIN...
  • Updated 'claims.patient_full_name' directly using SQL JOIN.
  • Shifted date_of_service for 402 claims in bulk.
  • Updated 10 distinct provider names in bulk.

[Step 3/4] Anonymizing free-text message tables...
  • Checking 634 rows in 'claim_details'...
    ✓ Updated 15 descriptions in 'claim_details' in 1 bulk query.
  • Checking 319 rows in 'reminders_timeline'...
    ✓ Updated 319 messages in 'reminders_timeline' in 1 bulk query.

[Step 4/4] Anonymizing JSON metadata and invoice URLs...
  • Processing 6 rows in 'payments'...
    ✓ Updated 6 rows in 'payments' in 1 bulk query.
  • Processing 6 rows in 'payment_timeline'...
    ✓ Updated 6 rows in 'payment_timeline' in 1 bulk query.

✓ Single transaction committed successfully (All tables updated atomically).

==================================================
📊 PERFORMANCE BENCHMARK
==================================================
⏱️  Main Script Time : 0.40 - 0.61 seconds
⏱️  Total Script Time: 0.74 seconds
🧠 Memory Usage     : 43.05 MB
==================================================
```

---

## 3. Key Metrics & Analysis

| Metric | Result | Analysis |
| :--- | :--- | :--- |
| **Execution Speed** | **0.40 – 0.61 seconds** | Faster than a human blink (~300–400 ms). Eliminating row-by-row queries allows 1,700+ records to be transformed almost instantaneously. |
| **RAM Utilization** | **43.05 MB** | Uses less than **4.5%** of the 1,000 MB available on a `t3.micro`. Zero risk of Out-Of-Memory (OOM) crashes. |
| **Data Integrity** | **100% ACID Atomicity** | All 4 stages executed inside a single database transaction. If any error had occurred, the database would automatically rollback to pristine state. |
| **Total Rows Processed** | **1,737 rows** across 6 tables | `patients` (370), `claims` (402), `claim_details` (634), `reminders_timeline` (319), `payments` (6), `payment_timeline` (6). |

---

## 4. Projected Scalability at Enterprise Volumes

Based on our AWS benchmark throughput of **~2,800 operations/second**:

| Patient Count | Combined Child Rows | Projected Execution Time | Projected RAM | Feasibility |
| :--- | :--- | :--- | :--- | :--- |
| **370 (Current)** | ~1,700 rows | **~0.4 seconds** | 43 MB | ⚡ Instantaneous |
| **10,000** | ~50,000 rows | **~3 – 5 seconds** | ~65 MB | 🚀 Blazing Fast |
| **100,000** | ~500,000 rows | **~30 – 45 seconds** | ~180 MB | ✅ Production Ready |
| **1,000,000** | ~5,000,000 rows | **~3 – 5 minutes** | ~600 MB | ⚠️ Use cursor streaming |

---

## 5. Quick Reference Commands for Future Tests

### A. Reconnect to EC2
```powershell
ssh -i "C:\Users\sunil\Downloads\sunil.pem" -o ServerAliveInterval=15 ubuntu@<EC2-IP>
```

### B. Run the Benchmark
```bash
source venv/bin/activate
python3 runner.py
```

### C. Reset Database to Clean Original State
```bash
psql -h database-1.czcq6a8k64dt.ap-south-1.rds.amazonaws.com -U postgres "sslmode=require" -d uatlive_local_test < uatlive_original_dump.sql
```

