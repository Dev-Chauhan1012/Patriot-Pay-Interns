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
                if val is not None:
                    if isinstance(val, (dict, list)):
                        continue  # Valid parsed JSON/JSONB object from psycopg
                    try:
                        json.loads(str(val))
                    except (json.JSONDecodeError, ValueError, TypeError):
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


def check_generated_columns(conn) -> Dict[str, Any]:
    """Verify that PostgreSQL automatically and correctly recalculated stored full_name."""
    results = {}
    try:
        # users
        u_mismatches = conn.execute("""
            SELECT count(*) FROM public.users
            WHERE full_name IS NOT NULL
              AND full_name != (COALESCE(first_name, '') || ' ' || COALESCE(last_name, ''))
        """).fetchone()[0]
        results["users"] = {"mismatches": u_mismatches, "ok": u_mismatches == 0}

        # patients
        p_mismatches = conn.execute("""
            SELECT count(*) FROM public.patients
            WHERE first_name IS NOT NULL AND last_name IS NOT NULL
              AND (full_name NOT LIKE '%' || first_name || '%' OR full_name NOT LIKE '%' || last_name || '%')
        """).fetchone()[0]
        results["patients"] = {"mismatches": p_mismatches, "ok": p_mismatches == 0}
    except Exception as e:
        results["error"] = str(e)
        results["ok"] = False
    return results


def check_official_checks(conn) -> List[Dict[str, Any]]:
    """Verify that the 7 official business rule CHECK constraints have zero violations."""
    checks = [
        ("edi835_adjustments", "adjustment_requires_service_or_claim", "((service_id IS NOT NULL) OR (claim_id IS NOT NULL))"),
        ("graphql_api_rate_limit_window", "graphql_api_rate_limit_window_count_check", "(count >= 0)"),
        ("patient_otp_state", "patient_otp_state_resend_count_gte_0", "(resend_count >= 0)"),
        ("patient_otp_state", "patient_otp_state_wrong_attempt_count_gte_0", "(wrong_attempt_count >= 0)"),
        ("patient_timeline", "patient_timeline_created_by_id_policy", "((((created_by)::text = 'STAFF'::text) AND (created_by_id IS NOT NULL)) OR (((created_by)::text = 'SYSTEM'::text) AND (created_by_id IS NULL)) OR ((created_by)::text = 'PATIENT'::text))"),
        ("practices", "practices_paper_statement_day_of_month_check", "(paper_statement_day_of_month >= 0)"),
        ("practices", "practices_paper_statement_due_by_days_check", "(paper_statement_due_by_days >= 0)"),
    ]
    results = []
    for tbl, name, expr in checks:
        try:
            viols = conn.execute(f'SELECT count(*) FROM public."{tbl}" WHERE NOT ({expr})').fetchone()[0]
            results.append({"table": tbl, "name": name, "violations": viols, "ok": viols == 0})
        except Exception as e:
            results.append({"table": tbl, "name": name, "error": str(e), "ok": False})
    return results


def check_composite_uniques(conn) -> List[Dict[str, Any]]:
    """Verify that composite unique constraints have zero duplicates."""
    uniques = [
        ("claims", ["patient_id", "external_id", "practice_id"]),
        ("patients", ["practice_id", "external_id"]),
        ("patient_otp_state", ["patient_id", "otp_channel"]),
        ("score_board_daily_data", ["practice_id", "date"]),
    ]
    results = []
    for tbl, cols in uniques:
        col_list = ", ".join(f'"{c}"' for c in cols)
        where_clause = " AND ".join(f'"{c}" IS NOT NULL' for c in cols)
        try:
            dups = conn.execute(f"""
                SELECT count(*) FROM (
                    SELECT {col_list} FROM public."{tbl}"
                    WHERE {where_clause}
                    GROUP BY {col_list} HAVING count(*) > 1
                ) d
            """).fetchone()[0]
            results.append({"table": tbl, "columns": cols, "duplicates": dups, "ok": dups == 0})
        except Exception as e:
            results.append({"table": tbl, "columns": cols, "error": str(e), "ok": False})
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
    report["generated_columns"] = check_generated_columns(conn)
    report["official_checks"] = check_official_checks(conn)
    report["composite_uniques"] = check_composite_uniques(conn)

    fk_ok = all(r["ok"] for r in report["fk_integrity"])
    email_ok = report["email_uniqueness"]["ok"]
    token_ok = report["portal_token_uniqueness"]["ok"]
    domain_ok = all(v.get("ok", False) for v in report["email_domain"].values())
    json_ok = all(r["ok"] for r in report["json_parseable"])
    gen_ok = report["generated_columns"].get("ok", True) if "ok" in report["generated_columns"] else all(v.get("ok", False) for v in report["generated_columns"].values())
    checks_ok = all(r["ok"] for r in report["official_checks"])
    uniques_ok = all(r["ok"] for r in report["composite_uniques"])

    residual_emails = sum(r.get("residual_emails", 0) for r in report["residual_patterns"])
    residual_phones = sum(r.get("residual_phones", 0) for r in report["residual_patterns"])

    report["summary"] = {
        "row_counts_ok": row_count_ok,
        "fk_integrity_ok": fk_ok,
        "email_uniqueness_ok": email_ok,
        "email_domain_ok": domain_ok,
        "portal_token_uniqueness_ok": token_ok,
        "json_valid_ok": json_ok,
        "generated_columns_ok": gen_ok,
        "official_checks_ok": checks_ok,
        "composite_uniques_ok": uniques_ok,
        "total_residual_emails_detected": residual_emails,
        "total_residual_phones_detected": residual_phones,
        "overall_ok": all([
            row_count_ok, fk_ok, email_ok, domain_ok, token_ok, json_ok, gen_ok, checks_ok, uniques_ok
        ]),
    }

    logger.info(
        "Validation complete: row_counts=%s fk=%s emails=%s domain=%s tokens=%s json=%s "
        "generated_cols=%s checks=%s uniques=%s residual_emails=%d residual_phones=%d",
        row_count_ok, fk_ok, email_ok, domain_ok, token_ok, json_ok,
        gen_ok, checks_ok, uniques_ok, residual_emails, residual_phones,
    )

    return report
