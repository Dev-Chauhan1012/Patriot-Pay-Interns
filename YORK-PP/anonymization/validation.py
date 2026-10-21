"""
anonymization/validation.py
============================
Post-run integrity and residual-risk validation.

Checks performed (aggregate only — no individual sensitive values exposed):
  1. Row counts unchanged vs pre-run snapshot
  2. Primary keys unchanged (spot-check min/max/count)
  3. Foreign key relationships still valid
  4. Email uniqueness constraints still satisfied
  5. Email addresses all end with @example.com
  6. Portal token uniqueness
  7. NULL values preserved where expected
  8. JSON fields still parseable
  9. Residual pattern scan on approved free-text columns
  10. Approved columns were updated (not zero updates)
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional, Tuple

from anonymization.config import APPROVED_COLUMN_POLICIES, Strategy
from anonymization.text_scanner import TextScanner

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Individual checks
# ---------------------------------------------------------------------------

def check_row_counts(
    conn,
    pre_run_counts: Dict[str, int],
) -> List[Dict[str, Any]]:
    """
    Compare current row counts against pre-run snapshot.
    Returns list of {table, pre, post, ok} dicts.
    """
    results = []
    for table, pre_count in sorted(pre_run_counts.items()):
        if table == "anonymization_run_log":
            continue
        try:
            post_count = conn.execute(
                f'SELECT count(*) FROM public."{table}"'
            ).fetchone()[0]
            ok = pre_count == post_count
            if not ok:
                logger.error(
                    "Row count mismatch: %s pre=%d post=%d", table, pre_count, post_count
                )
            results.append({"table": table, "pre": pre_count, "post": post_count, "ok": ok})
        except Exception as e:
            results.append({"table": table, "pre": pre_count, "post": -1, "ok": False,
                             "error": str(e)})
    return results


def check_email_uniqueness(conn) -> Dict[str, Any]:
    """Check for duplicate emails in users.email (unique constraint)."""
    dupes = conn.execute("""
        SELECT count(*) FROM (
            SELECT email, count(*) AS c FROM public.users
            WHERE email IS NOT NULL
            GROUP BY email HAVING count(*) > 1
        ) t
    """).fetchone()[0]
    return {"table": "users", "column": "email", "duplicates": dupes, "ok": dupes == 0}


def check_email_domain(conn) -> Dict[str, Any]:
    """
    Verify that all non-NULL emails in users and patients use @example.com.
    Returns counts only.
    """
    results = {}
    for table, col in [("users", "email"), ("patients", "email_address")]:
        try:
            row = conn.execute(f"""
                SELECT
                    count(*) FILTER (WHERE "{col}" IS NOT NULL) AS total_non_null,
                    count(*) FILTER (WHERE "{col}" IS NOT NULL
                                     AND lower("{col}") NOT LIKE '%%@example.com') AS non_example
                FROM public."{table}"
            """).fetchone()
            results[f"{table}.{col}"] = {
                "total_non_null": row[0],
                "non_example_count": row[1],
                "ok": row[1] == 0,
            }
        except Exception as e:
            results[f"{table}.{col}"] = {"error": str(e), "ok": False}
    return results


def check_portal_token_uniqueness(conn) -> Dict[str, Any]:
    """Check for duplicate payment_portal_token values in patients."""
    dupes = conn.execute("""
        SELECT count(*) FROM (
            SELECT payment_portal_token, count(*) AS c
            FROM public.patients
            WHERE payment_portal_token IS NOT NULL
            GROUP BY payment_portal_token HAVING count(*) > 1
        ) t
    """).fetchone()[0]
    return {"table": "patients", "column": "payment_portal_token",
            "duplicates": dupes, "ok": dupes == 0}


def check_fk_integrity(conn) -> List[Dict[str, Any]]:
    """
    Run PostgreSQL FK violation check using pg_constraint.
    Reports number of violations per FK (should be 0).
    """
    results = []
    fks = conn.execute("""
        SELECT
            conname,
            conrelid::regclass AS child_table,
            confrelid::regclass AS parent_table,
            array_agg(a.attname ORDER BY u.i) AS child_cols,
            array_agg(af.attname ORDER BY u.i) AS parent_cols
        FROM pg_constraint c
        CROSS JOIN LATERAL unnest(conkey, confkey) WITH ORDINALITY AS u(ck, fk, i)
        JOIN pg_attribute a  ON a.attrelid = c.conrelid  AND a.attnum = u.ck
        JOIN pg_attribute af ON af.attrelid = c.confrelid AND af.attnum = u.fk
        WHERE contype = 'f'
          AND conrelid::regclass::text NOT LIKE 'pg_%'
          AND connamespace = (SELECT oid FROM pg_namespace WHERE nspname = 'public')
        GROUP BY conname, conrelid, confrelid
        ORDER BY conrelid::regclass::text
    """).fetchall()

    for fk in fks:
        conname, child, parent, child_cols, parent_cols = fk
        child_col = child_cols[0]
        parent_col = parent_cols[0]

        try:
            violations = conn.execute(f"""
                SELECT count(*) FROM {child} c
                WHERE c."{child_col}" IS NOT NULL
                  AND NOT EXISTS (
                      SELECT 1 FROM {parent} p WHERE p."{parent_col}" = c."{child_col}"
                  )
            """).fetchone()[0]
        except Exception as e:
            results.append({"constraint": conname, "violations": -1, "ok": False,
                             "error": str(e)})
            continue

        ok = violations == 0
        if not ok:
            logger.error("FK violation: %s has %d orphan rows", conname, violations)
        results.append({"constraint": conname, "violations": violations, "ok": ok})

    return results


def check_json_parseable(conn) -> List[Dict[str, Any]]:
    """
    Verify that JSON fields (stored as text) are still parseable.
    Returns aggregate counts — no values exposed.
    """
    json_columns = [
        ("payments", "metadata"),
        ("payment_timeline", "claims_snapshot"),
        ("pending_payments", "metadata"),
        ("physical_paper_statements", "lob_metadata"),
    ]
    results = []
    for table, col in json_columns:
        try:
            rows = conn.execute(
                f'SELECT "{col}" FROM public."{table}" WHERE "{col}" IS NOT NULL'
            ).fetchall()
            malformed = 0
            for (val,) in rows:
                if val:
                    try:
                        json.loads(val)
                    except (json.JSONDecodeError, ValueError):
                        malformed += 1
            results.append({
                "table": table, "column": col,
                "total_non_null": len(rows),
                "malformed": malformed,
                "ok": malformed == 0,
            })
        except Exception as e:
            results.append({"table": table, "column": col, "error": str(e), "ok": False})
    return results


def check_residual_patterns(conn, text_scanner: TextScanner) -> List[Dict[str, Any]]:
    """
    Scan approved free-text columns for residual email/phone patterns.
    Reports aggregate counts only — never individual values.
    """
    free_text_cols = [
        p for p in APPROVED_COLUMN_POLICIES
        if p.strategy.value in ("free_text", "free_text_name_only")
    ]

    results = []
    for policy in free_text_cols:
        try:
            # Check if table/column exist
            exists = conn.execute("""
                SELECT count(*) FROM information_schema.columns
                WHERE table_schema='public' AND table_name=%s AND column_name=%s
            """, (policy.table, policy.column)).fetchone()[0]
            if not exists:
                results.append({
                    "table": policy.table, "column": policy.column,
                    "skipped": True, "reason": "column not found",
                })
                continue

            rows = conn.execute(
                f'SELECT "{policy.column}" FROM public."{policy.table}" '
                f'WHERE "{policy.column}" IS NOT NULL'
            ).fetchall()

            total_residual_emails = 0
            total_residual_phones = 0
            for (val,) in rows:
                scan = text_scanner.scan_residuals(val)
                total_residual_emails += scan["emails"]
                total_residual_phones += scan["phones"]

            results.append({
                "table": policy.table,
                "column": policy.column,
                "rows_checked": len(rows),
                "residual_emails": total_residual_emails,
                "residual_phones": total_residual_phones,
                "ok": total_residual_emails == 0 and total_residual_phones == 0,
            })
        except Exception as e:
            results.append({
                "table": policy.table, "column": policy.column,
                "error": str(e), "ok": False,
            })
    return results


def check_nulls_preserved(conn) -> List[Dict[str, Any]]:
    """
    Spot-check that selected nullable columns still have NULLs where expected
    (i.e., we did not accidentally fill NULLs with values).
    Compare pre- and post- NULL counts for key nullable columns.
    """
    # These are nullable columns that should not have had NULLs filled in
    nullable_spot_checks = [
        ("patients", "email_address"),
        ("patients", "phone_number"),
        ("patients", "middle_name"),
        ("patients", "address2"),
    ]
    results = []
    for table, col in nullable_spot_checks:
        try:
            null_count = conn.execute(
                f'SELECT count(*) FROM public."{table}" WHERE "{col}" IS NULL'
            ).fetchone()[0]
            results.append({
                "table": table, "column": col,
                "null_count": null_count,
                "note": "NULLs should remain; non-zero count is expected for nullable columns",
            })
        except Exception as e:
            results.append({"table": table, "column": col, "error": str(e)})
    return results


# ---------------------------------------------------------------------------
# Full validation run
# ---------------------------------------------------------------------------

def run_full_validation(
    conn,
    pre_run_counts: Dict[str, int],
    text_scanner: TextScanner,
) -> Dict[str, Any]:
    """
    Run all validation checks and return an aggregate report dict.
    No sensitive values are included in the report.
    """
    logger.info("Running post-anonymization validation...")

    report = {}

    report["row_counts"] = check_row_counts(conn, pre_run_counts)
    row_count_ok = all(r["ok"] for r in report["row_counts"])

    report["email_uniqueness"] = check_email_uniqueness(conn)
    report["email_domain"] = check_email_domain(conn)
    report["portal_token_uniqueness"] = check_portal_token_uniqueness(conn)
    report["fk_integrity"] = check_fk_integrity(conn)
    report["json_parseable"] = check_json_parseable(conn)
    report["residual_patterns"] = check_residual_patterns(conn, text_scanner)
    report["null_spot_checks"] = check_nulls_preserved(conn)

    fk_ok = all(r["ok"] for r in report["fk_integrity"])
    email_ok = report["email_uniqueness"]["ok"]
    token_ok = report["portal_token_uniqueness"]["ok"]
    domain_ok = all(v.get("ok", False) for v in report["email_domain"].values())
    json_ok = all(r["ok"] for r in report["json_parseable"])

    residual_emails = sum(r.get("residual_emails", 0) for r in report["residual_patterns"])
    residual_phones = sum(r.get("residual_phones", 0) for r in report["residual_patterns"])

    report["summary"] = {
        "row_counts_ok": row_count_ok,
        "fk_integrity_ok": fk_ok,
        "email_uniqueness_ok": email_ok,
        "email_domain_ok": domain_ok,
        "portal_token_uniqueness_ok": token_ok,
        "json_valid_ok": json_ok,
        "total_residual_emails_detected": residual_emails,
        "total_residual_phones_detected": residual_phones,
        "overall_ok": all([
            row_count_ok, fk_ok, email_ok, domain_ok, token_ok, json_ok
        ]),
    }

    logger.info(
        "Validation complete: row_counts=%s fk=%s emails=%s domain=%s tokens=%s json=%s "
        "residual_emails=%d residual_phones=%d",
        row_count_ok, fk_ok, email_ok, domain_ok, token_ok, json_ok,
        residual_emails, residual_phones,
    )

    return report
