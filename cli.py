"""Command-Line Interface (CLI) for Database Anonymizer and Synthetic Scaler.

Fully non-interactive (CLI-Only):
- Executes strictly via command-line flags (no interactive input() prompts).
- Supports all operational modes, multi-practice filters, custom target counts,
  configurable claims-per-patient ratios, batch sizing, and dry-run simulations.
- Provides immediate database inspection via --status.
"""

import argparse
import sys
from time import perf_counter
from typing import Any, Dict, List, Optional, Tuple, Union, TYPE_CHECKING

if TYPE_CHECKING:
    from runner import AnonymizerRunner

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

from metrics import get_os_peak_memory_mb
import patient_seeder

MAX_PRACTICE_PATIENT_LIMIT = 10000


def parse_arguments() -> argparse.Namespace:
    """Parse command-line flags for 100% CLI-driven execution."""
    # Support 'help' command directly (e.g. python cli.py help)
    if len(sys.argv) > 1 and sys.argv[1].lower() in ("help", "-help", "h"):
        sys.argv[1] = "--help"

    parser = argparse.ArgumentParser(
        description="Enterprise Database Anonymizer and Practice Patient Scaler (CLI-Only / Non-Interactive).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Execution Policy:
  By default, all operations run in a safe DRY RUN mode (automatic rollback, zero DB writes).
  To apply and persist changes permanently to the database, provide the '--apply' flag.

Examples:
  # 1. Display this help documentation:
  python cli.py help
  python cli.py --help

  # 2. Read-only inspection (status & practice patient counts):
  python cli.py --status

  # 3. Mode 1: Anonymize existing database (Safe Dry Run by default):
  python cli.py --mode 1

  # 4. Mode 1: Anonymize and APPLY changes permanently to the database:
  python cli.py --mode 1 --apply

  # 5. Mode 2: Scale all practices to 10,000 patients with 3 claims (Dry Run by default):
  python cli.py --mode 2 --practice-id all --target-count 10000 --claims-per-patient 3

  # 6. Mode 2: Scale specific practices and APPLY changes permanently:
  python cli.py --mode 2 --practice-id 1,3,5 --target-count 5000 --claims-per-patient 2 --apply

  # 7. Mode 3: Atomic Anonymize + Scale and APPLY changes permanently:
  python cli.py --mode 3 --practice-id all --target-count 10000 --claims-per-patient 3 --apply

  # 8. Mode 4: Force re-anonymize data and APPLY changes permanently:
  python cli.py --mode 4 --apply
        """,
    )
    parser.add_argument(
        "--mode", "-m",
        type=int,
        choices=[1, 2, 3, 4],
        default=None,
        help="Operation mode: 1 = Anonymize only, 2 = Scale patients only, 3 = Anonymize + Scale, 4 = Force re-anonymize",
    )
    parser.add_argument(
        "--practice-id",
        "--practice-ids",
        "-p",
        dest="practice_id",
        type=str,
        default=None,
        help="Target practice ID(s) to scale: single ID (e.g. '10'), comma-separated (e.g. '1,3,5'), or 'all'.",
    )
    parser.add_argument(
        "--target-count",
        "-t",
        type=int,
        default=None,
        help=f"Target total patient count for each selected practice (0 to {MAX_PRACTICE_PATIENT_LIMIT:,}).",
    )
    parser.add_argument(
        "--claims-per-patient",
        "-c",
        type=int,
        choices=[1, 2, 3],
        default=1,
        help="Number of claims per synthetic patient: strictly 1, 2, or 3 (Default: 1). Cannot be null or random.",
    )
    parser.add_argument(
        "--batch-size",
        "-b",
        type=int,
        default=1000,
        help="Batch size for generating and inserting synthetic patient records (default: 1000).",
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="Display live database connection info, registered practices, patient counts, and exit (read-only).",
    )
    parser.add_argument(
        "--apply",
        "--commit",
        action="store_true",
        dest="apply",
        default=False,
        help="Permanently write and commit changes to the database. (If omitted, CLI runs in safe DRY RUN mode by default).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        dest="dry_run",
        default=False,
        help="Simulate the workflow and rollback changes at the end (enabled by default for safety).",
    )
    parser.add_argument(
        "--force-anonymize",
        "--force",
        "-f",
        dest="force_anonymize",
        action="store_true",
        help="Force re-anonymization even if database is already marked anonymized.",
    )
    if len(sys.argv) == 1:
        parser.print_help()
        sys.exit(0)

    return parser.parse_args()


def display_startup_status(runner: "AnonymizerRunner") -> Tuple[bool, Optional[str], int]:
    """Display connected database info and current anonymization status."""
    db_params = runner.db.conn.get_dsn_parameters()
    dbname = db_params.get("dbname", "database")
    host = db_params.get("host", "localhost")
    port = db_params.get("port", "5432")
    total_patients = patient_seeder.count_total_patients_in_database(runner.db)
    is_anon, anon_timestamp = runner.is_anonymized()

    print("\n==================================================")
    print(" DATABASE CONNECTION & STATUS")
    print("==================================================")
    print(f" Database       : {dbname} ({host}:{port})")
    print(f" Total Patients : {total_patients}")
    if is_anon:
        print(f" Status         : ALREADY ANONYMIZED ({anon_timestamp})")
    else:
        print(" Status         : PENDING (Not Anonymized)")
    print("==================================================")

    return is_anon, anon_timestamp, total_patients


def display_status_report(runner: "AnonymizerRunner") -> None:
    """Print complete read-only breakdown of practices, patient counts, and anonymization status."""
    is_anon, anon_timestamp, total_patients = display_startup_status(runner)
    all_practices = patient_seeder.fetch_all_registered_practices(runner.db)
    selected_ids = [p["id"] for p in all_practices]
    counts_map = patient_seeder.fetch_existing_patient_counts_by_practices(runner.db, selected_ids)

    print("\n==================================================")
    print(" REGISTERED PRACTICES & PATIENT COUNTS")
    print("==================================================")
    for p in all_practices:
        pid = p["id"]
        count = counts_map.get(pid, 0)
        print(f"  • Practice ID {pid:<2} : {p['name'][:32]:<32} | {count:>5} patients")
    print("--------------------------------------------------")
    print(f" Total Registered Practices: {len(all_practices)}")
    print(f" Total Database Patients   : {total_patients}")
    print("==================================================\n")


def parse_claims_per_patient(raw_value: Any) -> int:
    """Parse claims per patient count: strictly 1, 2, or 3 (cannot be null or random)."""
    if raw_value is None:
        return 1
    try:
        val = int(raw_value)
        if val in (1, 2, 3):
            return val
    except (ValueError, TypeError):
        pass
    raise ValueError(f"Invalid --claims-per-patient '{raw_value}'. Must strictly be 1, 2, or 3 (cannot be null or random).")


def parse_practice_input(
    raw_input_str: str, 
    all_practices: list[dict]
) -> list[dict]:
    """Parse user practice input supporting single ID, comma-separated IDs, or 'all'.
    
    Args:
        raw_input_str: Raw input string from prompt or CLI arg (e.g. '10', '1, 3, 5', 'all').
        all_practices: List of all practice dictionaries from the database.
        
    Returns:
        list[dict]: List of selected and validated practice dictionaries.
        
    Raises:
        ValueError: If input format is invalid or specified IDs do not exist in the database.
    """
    raw = raw_input_str.strip()
    if not raw:
        raise ValueError("Input cannot be empty. Please enter an ID (e.g. 10), comma-separated IDs (e.g. 1, 3, 5), or 'all'.")

    practices_by_id = {p["id"]: p for p in all_practices}

    # Case 1: All practices
    if raw.lower() in ("all", "*"):
        return all_practices

    # Case 2: Comma-separated or single ID (e.g., '10', '1, 3, 5')
    parts = [part.strip() for part in raw.split(",") if part.strip()]
    if not parts:
        raise ValueError("No valid practice ID found. Please try again.")

    parsed_ids = []
    for part in parts:
        if not part.isdigit():
            raise ValueError(f"Invalid practice ID '{part}'. Please enter numbers only (e.g. 10, or 1, 3, 5) or 'all'.")
        parsed_ids.append(int(part))

    # Deduplicate while preserving input order
    unique_ids = list(dict.fromkeys(parsed_ids))

    # Validate existence of each requested practice ID
    missing_ids = [pid for pid in unique_ids if pid not in practices_by_id]
    if missing_ids:
        available_ids_str = ", ".join(str(p["id"]) for p in all_practices)
        raise ValueError(
            f"Practice ID(s) {missing_ids} do not exist in the database.\n"
            f"Available practice IDs registered: {available_ids_str}"
        )

    return [practices_by_id[pid] for pid in unique_ids]


def validate_and_parse_practices(runner: "AnonymizerRunner", practice_input: Optional[str]) -> list[dict]:
    """Validate and return practice(s) specified via CLI argument."""
    if not practice_input:
        print("\n❌ Error: --practice-id is required for Mode 2 and Mode 3.")
        print("   Examples: --practice-id all  OR  --practice-id 10  OR  --practice-id 1,3,5")
        runner.db.close()
        sys.exit(1)

    all_practices = patient_seeder.fetch_all_registered_practices(runner.db)
    if not all_practices:
        print("\n❌ Error: No practices registered in the database.")
        runner.db.close()
        sys.exit(1)

    try:
        return parse_practice_input(practice_input, all_practices)
    except ValueError as e:
        print(f"\n❌ Error with --practice-id: {e}")
        runner.db.close()
        sys.exit(1)


def display_confirmation_banner(
    mode: int,
    practice_targets: Optional[List[Dict[str, Any]]] = None,
    total_db_patients: Optional[int] = None,
    anonymized_status: Optional[str] = None,
    claims_per_patient: Optional[int] = None,
    is_dry_run: bool = True,
) -> None:
    """Display the pre-execution confirmation summary table."""
    print("\n==================================================")
    print(" CONFIGURATION SUMMARY")
    print("==================================================")
    exec_mode = (
        "DRY RUN (Default Simulation - Zero changes saved)"
        if is_dry_run
        else "LIVE APPLY (--apply active - Changes will be permanently saved)"
    )
    print(f" Execution Mode    : {exec_mode}")
    if is_dry_run:
        print(" Action Notice     : Pass '--apply' to persist modifications permanently to PostgreSQL.")
    if mode == 1:
        print(" Mode              : 1. Anonymize data only")
        if total_db_patients is not None:
            print(f" Total Patients    : {total_db_patients}")
        if anonymized_status:
            print(f" Anonymization     : {anonymized_status}")
    elif mode in (2, 3):
        mode_label = (
            "2. Scale / Generate synthetic patients only"
            if mode == 2
            else "3. Anonymize data + Scale patients"
        )
        print(f" Mode              : {mode_label}")
        if anonymized_status:
            print(f" Anonymization     : {anonymized_status}")
        if practice_targets:
            if len(practice_targets) == 1:
                p = practice_targets[0]
                print(f" Practice Name     : {p['name']} (ID {p['id']})")
                print(f" Existing Patients : {p['existing_count']}")
                print(f" Target Patients   : {p['target_count']}")
                print(f" Patients to Seed  : {p['missing_count']}")
            else:
                print(f" Selected Practices: {len(practice_targets)}")
                for p in practice_targets:
                    print(
                        f"   • ID {p['id']:<2} ({p['name'][:28]}): "
                        f"{p['existing_count']} existing -> {p['missing_count']} to seed (Target: {p['target_count']})"
                    )
                total_to_seed = sum(p["missing_count"] for p in practice_targets)
                print(" -------------------------------------------------")
                print(f" Total Patients to Seed: {total_to_seed}")

        print(f" Claims per Patient: {claims_per_patient}")
        print(" Details per Claim : 1")
    elif mode == 4:
        print(" Mode              : 4. Force re-anonymize data")
        if total_db_patients is not None:
            print(f" Total Patients    : {total_db_patients}")
        print(" Force Action      : Re-generating identities & shifting dates")
    print("==================================================")


def display_benchmark_summary(
    main_duration: float,
    total_duration: float,
    os_ram_mb: Optional[float] = None,
    mode: Optional[int] = None,
    scaling_results: Optional[List[Dict[str, Any]]] = None,
) -> None:
    """Print the final execution runtime and RAM metrics."""
    print("\n==================================================")
    print(" EXECUTION BENCHMARKS")
    print("==================================================")
    print(f" Main Task Time   : {main_duration:.2f} seconds")
    print(f" Total Script Time: {total_duration:.2f} seconds")
    if os_ram_mb is not None:
        print(f" Memory Usage     : {os_ram_mb:.2f} MB")
    if scaling_results:
        if len(scaling_results) == 1:
            res = scaling_results[0]
            print(f" Practice Scaled  : ID {res['practice_id']} ({res['practice_name']})")
            print(f" Initial Patients : {res['initial_count']}")
            print(f" Synthetic Added  : {res['added_count']}")
            print(f" Final Total Count: {res['final_count']}")
            if res.get("claims_count") is not None:
                print(f" Claims Created   : {res.get('claims_count', 0)}")
                print(f" Procedure Details: {res.get('details_count', 0)}")
        else:
            total_added = sum(r["added_count"] for r in scaling_results)
            total_claims = sum(r.get("claims_count", 0) for r in scaling_results)
            total_details = sum(r.get("details_count", 0) for r in scaling_results)
            print(f" Practices Scaled : {len(scaling_results)} practice(s)")
            for res in scaling_results:
                claims_str = (
                    f" | {res.get('claims_count', 0)} claims, {res.get('details_count', 0)} details"
                    if "claims_count" in res
                    else ""
                )
                print(
                    f"   • ID {res['practice_id']:<2} ({res['practice_name'][:28]}): "
                    f"+{res['added_count']} synthetic ({res['initial_count']} -> {res['final_count']}){claims_str}"
                )
            print(f" Total Synthetic Added: {total_added} patient(s)")
            if total_claims > 0:
                print(f" Total Claims Created : {total_claims}")
                print(f" Total Details Created: {total_details}")
    print("==================================================")


def main() -> None:
    """Main CLI execution flow (100% non-interactive)."""
    from runner import AnonymizerRunner

    args = parse_arguments()

    # Determine execution policy: DRY RUN by default unless --apply is explicitly passed
    is_dry_run = not args.apply or args.dry_run

    # Step 1: Connect to DB
    runner = AnonymizerRunner()

    # Handle read-only status inspection
    if args.status:
        display_status_report(runner)
        runner.db.close()
        sys.exit(0)

    # Display live startup status
    is_anon, anon_timestamp, total_db_patients = display_startup_status(runner)

    # Step 2: Determine operation mode strictly from CLI arguments
    mode = args.mode
    if mode is None:
        if args.force_anonymize:
            mode = 4
        else:
            print("\n❌ Error: --mode is required when running the script.")
            print("\nAvailable Modes:")
            print("  --mode 1 : Anonymize existing database only")
            print("  --mode 2 : Scale / Generate synthetic patients only")
            print("  --mode 3 : Anonymize data + Scale patients")
            print("  --mode 4 : Force re-anonymize")
            print("\nQuick Examples:")
            print("  python cli.py --mode 1")
            print("  python cli.py --mode 2 --practice-id all --target-count 10000 --claims-per-patient 3")
            print("  python cli.py --mode 3 --practice-id 1 --target-count 5000 --claims-per-patient 2")
            print("  python cli.py --mode 4")
            print("  python cli.py --status")
            print("\nRun 'python cli.py --help' for complete documentation.\n")
            runner.db.close()
            sys.exit(1)

    # Pre-flight Gate: Prevent anonymizing an empty database
    if total_db_patients == 0 and mode in (1, 4):
        print("\n❌ Error: Database has 0 existing patients. Cannot anonymize an empty database.")
        print("   To generate synthetic patient records, please choose Option 2 (Scale synthetic patients only)")
        print("   or Option 3 (Anonymize data + Scale patients).")
        runner.db.close()
        sys.exit(0)

    practice_targets = []
    scaling_results = None

    anon_label = f"ALREADY ANONYMIZED ({anon_timestamp}) -> Will Skip" if is_anon else "PENDING (Will Anonymize)"

    # Step 3: Handle mode-specific validations strictly from CLI arguments
    if mode == 1:
        # Mode 1: Anonymize data only
        if is_anon and not args.force_anonymize:
            print(f"\nℹ️ Database was ALREADY anonymized ({anon_timestamp}).")
            print("   To re-anonymize this database, please pass --mode 4 or --force-anonymize.")
            runner.db.close()
            sys.exit(0)

        display_confirmation_banner(
            mode=mode,
            total_db_patients=total_db_patients,
            anonymized_status=anon_label,
            is_dry_run=is_dry_run,
        )

    elif mode in (2, 3):
        # Mode 2: Scale patients only (No anonymization)
        # Mode 3: Anonymize data + Scale patients
        selected_practices = validate_and_parse_practices(runner, practice_input=args.practice_id)

        # Batch query existing patient counts for all selected practices
        selected_ids = [p["id"] for p in selected_practices]
        counts_map = patient_seeder.fetch_existing_patient_counts_by_practices(runner.db, selected_ids)

        # Display selected practices and their current counts
        if len(selected_practices) == 1:
            p = selected_practices[0]
            existing_count = counts_map.get(p["id"], 0)
            print(f"\n[Practice {p['id']} - {p['name']}] Current existing patients: {existing_count}")
        else:
            print(f"\nSelected {len(selected_practices)} practices:")
            for p in selected_practices:
                print(f"  • [Practice {p['id']} - {p['name']}] Current existing patients: {counts_map.get(p['id'], 0)}")

        # Validate target count from CLI
        target_count = args.target_count
        if target_count is None:
            print(f"\n❌ Error: --target-count is required for Mode {mode}.")
            print(f"   Example: --target-count 5000 (between 0 and {MAX_PRACTICE_PATIENT_LIMIT:,})")
            runner.db.close()
            sys.exit(1)

        if target_count < 0 or target_count > MAX_PRACTICE_PATIENT_LIMIT:
            print(
                f"\n❌ Error: Target patient count must be between 0 and {MAX_PRACTICE_PATIENT_LIMIT:,} per practice (got {target_count})."
            )
            runner.db.close()
            sys.exit(1)

        # Parse claims per patient
        try:
            claims_per_patient = parse_claims_per_patient(args.claims_per_patient)
        except ValueError as err:
            print(f"\n❌ Error: {err}")
            runner.db.close()
            sys.exit(1)

        # Build practice target data structures
        total_missing = 0
        for p in selected_practices:
            existing_count = counts_map.get(p["id"], 0)
            missing_count = max(0, target_count - existing_count)
            total_missing += missing_count
            practice_targets.append({
                "id": p["id"],
                "name": p["name"],
                "existing_count": existing_count,
                "target_count": target_count,
                "missing_count": missing_count,
            })

        if total_missing == 0:
            print(f"ℹ Target count ({target_count}) is already met or exceeded across all selected practices.")
            print("   Zero (0) synthetic patients will be inserted.")

        # Determine anonymization status label
        if mode == 2:
            mode_anon_status = "SKIPPED (Synthetic generation only)"
        else:
            mode_anon_status = anon_label

        display_confirmation_banner(
            mode=mode,
            practice_targets=practice_targets,
            anonymized_status=mode_anon_status,
            claims_per_patient=claims_per_patient,
            is_dry_run=is_dry_run,
        )

    elif mode == 4:
        # Mode 4: Force re-anonymize
        print("\n⚠️ WARNING: Force re-anonymization will generate brand new fake identities")
        print("   and re-shift all dates even though the database is marked anonymized.")
        display_confirmation_banner(
            mode=mode,
            total_db_patients=total_db_patients,
            anonymized_status="FORCE RE-ANONYMIZE",
            is_dry_run=is_dry_run,
        )

    # Step 4: Execution (Strictly non-interactive, zero input())
    total_start = perf_counter()
    main_start = perf_counter()

    try:
        # Database Anonymization (Mode 1, Mode 3, or Mode 4)
        if mode in (1, 3):
            print("\nRunning database anonymization...")
            runner.run_all(auto_commit=False, force=False)
        elif mode == 4:
            print("\nForce re-anonymizing database...")
            runner.run_all(auto_commit=False, force=True)

        # Practice Patient Scaling (Mode 2 or Mode 3)
        if mode in (2, 3) and practice_targets:
            total_to_seed = sum(p["missing_count"] for p in practice_targets)
            if total_to_seed > 0:
                print(f"\nProcessing patient volume scaling across {len(practice_targets)} practice(s)...")
                scaling_results = runner.scale_multiple_practices_patient_volume(
                    practice_targets=practice_targets,
                    batch_size=args.batch_size,
                    is_dry_run=is_dry_run,
                    claims_per_patient=claims_per_patient,
                )

        # Finalize Transaction
        if is_dry_run:
            runner.db.rollback()
            print("\n[DRY RUN] All changes rolled back cleanly. Zero modifications saved.")
            print("💡 Tip: Running in safe DRY RUN mode by default. Re-run with '--apply' to permanently save changes to PostgreSQL.")
        else:
            runner.db.commit()
            if mode in (1, 3, 4):
                runner.mark_as_anonymized()
            print("\n[SUCCESS - LIVE APPLY] Database transaction committed successfully. All changes saved permanently.")

        main_duration = perf_counter() - main_start
        total_duration = perf_counter() - total_start
        peak_ram_mb = get_os_peak_memory_mb()

        # Step 5: Report Benchmarks
        display_benchmark_summary(
            main_duration=main_duration,
            total_duration=total_duration,
            os_ram_mb=peak_ram_mb,
            mode=mode,
            scaling_results=scaling_results,
        )

    except KeyboardInterrupt:
        print("\nOperation cancelled by user interrupt. Rolling back changes...")
        runner.db.rollback()
        sys.exit(1)
    except Exception as err:
        print(f"\n❌ Pipeline failed with error: {err}")
        print("Rolling back transaction to ensure zero data corruption...")
        runner.db.rollback()
        raise
    finally:
        runner.db.close()


if __name__ == "__main__":
    main()
