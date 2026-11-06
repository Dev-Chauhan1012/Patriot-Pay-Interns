"""Command-Line Interface (CLI) and Interactive Terminal Experience.

Handles:
- Immediate database connection & status check on startup.
- Interactive mode selection:
    1. Anonymize data only
    2. Scale / Generate synthetic patients only (standalone generator)
    3. Anonymize data + Scale patients
    4. Force re-anonymize
    5. Exit
- Flexible practice selection: single ID (e.g. 10), multiple IDs (e.g. 1, 3, 5), or 'all'.
- Pre-flight patient count check before prompting or confirming target count.
- Confirmation prompts (y/n) with multi-practice summary banner.
- Displaying execution benchmarks and runtime statistics.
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
    """Parse command-line flags."""
    parser = argparse.ArgumentParser(
        description="Enterprise Database Anonymizer and Practice Patient Scaler."
    )
    parser.add_argument(
        "--mode",
        type=int,
        choices=[1, 2, 3, 4],
        default=None,
        help="Operation mode: 1 = Anonymize only, 2 = Scale patients only, 3 = Anonymize + Scale, 4 = Force re-anonymize",
    )
    parser.add_argument(
        "--practice-id",
        "--practice-ids",
        dest="practice_id",
        type=str,
        default=None,
        help="Target practice ID(s) to scale (e.g. '10', '1,3,5', or 'all').",
    )
    parser.add_argument(
        "--target-count",
        type=int,
        default=None,
        help="Target total patient count for each practice (e.g. 5000).",
    )
    parser.add_argument(
        "--claims-per-patient",
        type=int,
        choices=[1, 2, 3],
        default=None,
        help="Number of claims per synthetic patient (1 to 3).",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=1000,
        help="Batch size for generating synthetic patient records (default: 1000).",
    )
    parser.add_argument(
        "--yes", "-y",
        action="store_true",
        help="Automatic yes to confirmation prompt.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulate the workflow and rollback changes at the end.",
    )
    parser.add_argument(
        "--force-anonymize",
        action="store_true",
        help="Force re-anonymization even if database is already marked anonymized.",
    )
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


def prompt_for_mode() -> int:
    """Prompt the user to select an operational mode."""
    print("\nSelect an operation:")
    print("  1. Anonymize data only")
    print("  2. Scale / Generate synthetic patients only")
    print("  3. Anonymize data + Scale patients")
    print("  4. Force re-anonymize")
    print("  5. Exit")
    while True:
        try:
            choice = input("Enter choice (1-5): ").strip()
            if choice in ("1", "2", "3", "4", "5"):
                return int(choice)
            print("Invalid selection. Please enter 1, 2, 3, 4, or 5.")
        except KeyboardInterrupt:
            print("\nOperation cancelled by user.")
            sys.exit(0)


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


def prompt_for_practices(runner, default_input: str = None) -> list[dict]:
    """Interactively prompt user to select practice(s) by ID, list, or 'all'.
    
    Args:
        runner: AnonymizerRunner instance with active DB connection.
        default_input: Optional practice input from CLI argument.
        
    Returns:
        list[dict]: Validated list of practice dictionaries.
    """
    all_practices = patient_seeder.fetch_all_registered_practices(runner.db)
    if not all_practices:
        print("\n❌ Error: No practices registered in the database.")
        runner.db.close()
        sys.exit(1)

    # If practice was supplied via CLI argument, validate directly
    if default_input:
        try:
            return parse_practice_input(default_input, all_practices)
        except ValueError as e:
            print(f"\n❌ Error with command-line practice input: {e}")
            runner.db.close()
            sys.exit(1)

    # Interactive prompt loop
    while True:
        try:
            print("\nEnter Practice ID(s):")
            print("  • Single ID         : e.g. 10")
            print("  • Multiple IDs      : e.g. 1, 3, 5")
            print("  • All Practices     : 'all'")
            raw_val = input("Enter selection: ").strip()
            selected = parse_practice_input(raw_val, all_practices)
            return selected
        except ValueError as err:
            print(f"❌ {err}")
        except KeyboardInterrupt:
            print("\nOperation cancelled by user.")
            sys.exit(0)


def prompt_for_integer(
    prompt_text: str,
    error_label: str,
    min_value: Optional[int] = 1,
    max_value: Optional[int] = None
) -> int:
    """Prompt the user interactively for an integer input."""
    while True:
        try:
            raw_value = input(prompt_text).strip()
            val = int(raw_value)
            if min_value is not None and val < min_value:
                print(f"Invalid {error_label}: value must be at least {min_value}.")
                continue
            if max_value is not None and val > max_value:
                print(f"Invalid {error_label}: value cannot exceed {max_value:,}.")
                continue
            return val
        except ValueError:
            print(f"Invalid {error_label}: please enter a valid integer.")
        except KeyboardInterrupt:
            print("\nOperation cancelled by user.")
            sys.exit(0) 


def prompt_for_confirmation() -> bool:
    """Prompt the user for a yes/no confirmation."""
    try:
        choice = input("Do you want to proceed? (y/n): ").strip().lower()
        return choice in ("y", "yes")
    except KeyboardInterrupt:
        return False


def display_confirmation_banner(
    mode: int,
    practice_targets: Optional[List[Dict[str, Any]]] = None,
    total_db_patients: Optional[int] = None,
    anonymized_status: Optional[str] = None,
    claims_per_patient: Optional[int] = None,
) -> None:
    """Display the pre-execution confirmation summary table."""
    print("\n==================================================")
    print(" CONFIRMATION SUMMARY")
    print("==================================================")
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

        if claims_per_patient is not None:
            print(f" Claims per Patient: {claims_per_patient}")
            print(f" Details per Claim : 1")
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
    """Main CLI execution flow."""
    from runner import AnonymizerRunner

    args = parse_arguments()

    # Step 1: Connect to DB and display live status upfront
    runner = AnonymizerRunner()
    is_anon, anon_timestamp, total_db_patients = display_startup_status(runner)

    # Step 2: Determine operation mode
    mode = args.mode
    if mode is None:
        if args.force_anonymize:
            mode = 4
        elif args.practice_id is not None or args.target_count is not None:
            # If practice ID or target count is given from command line without mode, default to Mode 2 (Scale only)
            mode = 2
        else:
            mode = prompt_for_mode()

    if mode == 5:
        print("\nOperation cancelled by user. Zero changes made.")
        runner.db.close()
        sys.exit(0)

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

    # Step 3: Handle mode-specific prompts & validations
    if mode == 1:
        # Mode 1: Anonymize data only
        if is_anon and not args.force_anonymize:
            print(f"\nℹ️ Database was ALREADY anonymized ({anon_timestamp}).")
            print("   To re-anonymize this database, please choose Option 4 (Force re-anonymize).")
            runner.db.close()
            sys.exit(0)

        display_confirmation_banner(
            mode=mode,
            total_db_patients=total_db_patients,
            anonymized_status=anon_label,
        )

    elif mode in (2, 3):
        # Mode 2: Scale patients only (No anonymization)
        # Mode 3: Anonymize data + Scale patients
        selected_practices = prompt_for_practices(runner, default_input=args.practice_id)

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

        # Prompt for target count
        target_count = args.target_count
        if target_count is None:
            target_count = prompt_for_integer(
                f"\nEnter Target Patient Count per practice (0 to {MAX_PRACTICE_PATIENT_LIMIT:,}): ",
                "Target Count",
                min_value=0,
                max_value=MAX_PRACTICE_PATIENT_LIMIT,
            )
        else:
            if target_count < 0 or target_count > MAX_PRACTICE_PATIENT_LIMIT:
                print(
                    f"\n Error: Target patient count must be between 0 and {MAX_PRACTICE_PATIENT_LIMIT:,} per practice (got {target_count})."
                )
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

        claims_per_patient = args.claims_per_patient
        if claims_per_patient is None and total_missing > 0:
            if args.yes:
                claims_per_patient = 1
            else:
                claims_per_patient = prompt_for_integer(
                    "Enter Claims per Patient (1 to 3): ",
                    "Claims per Patient",
                    min_value=1,
                    max_value=3,
                )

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
        )

    elif mode == 4:
        # Mode 4: Force re-anonymize
        print("\n⚠️ WARNING: Force re-anonymization will generate brand new fake identities")
        print("   and re-shift all dates even though the database is marked anonymized.")
        display_confirmation_banner(
            mode=mode,
            total_db_patients=total_db_patients,
            anonymized_status="FORCE RE-ANONYMIZE",
        )

    # Step 4: Final confirmation prompt
    if not args.yes:
        is_confirmed = prompt_for_confirmation()
        if not is_confirmed:
            print("\nOperation cancelled by user. Zero changes made.")
            runner.db.close()
            sys.exit(0)

    # Step 5: Execution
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
                    is_dry_run=args.dry_run,
                    claims_per_patient=claims_per_patient,
                )

        # Finalize Transaction
        if args.dry_run:
            runner.db.rollback()
            print("\n[DRY RUN] All changes rolled back cleanly. Zero modifications saved.")
        else:
            runner.db.commit()
            # Only mark as anonymized if anonymization was actually executed
            if mode in (1, 3, 4):
                runner.mark_as_anonymized()
            print("\nDatabase transaction committed successfully.")

    except Exception:
        runner.db.rollback()
        raise
    finally:
        main_duration = perf_counter() - main_start
        runner.db.close()

    total_duration = perf_counter() - total_start
    os_ram_mb = get_os_peak_memory_mb()

    display_benchmark_summary(
        main_duration=main_duration,
        total_duration=total_duration,
        os_ram_mb=os_ram_mb,
        mode=mode,
        scaling_results=scaling_results,
    )


if __name__ == "__main__":
    main()
