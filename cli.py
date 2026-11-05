"""Command-Line Interface (CLI) and Interactive Terminal Experience.

Handles:
- Immediate database connection & status check on startup.
- Interactive mode selection:
    1. Anonymize data only
    2. Anonymize data + Scale patients
    3. Force re-anonymize
    4. Exit
- Pre-flight patient count check before prompting or confirming target count.
- Confirmation prompts (y/n) with summary banner.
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
        choices=[1, 2, 3],
        default=None,
        help="Operation mode: 1 = Anonymize only, 2 = Anonymize + Scale patients, 3 = Force re-anonymize",
    )
    parser.add_argument(
        "--practice-id",
        type=int,
        default=None,
        help="Target practice ID to scale (e.g. 6).",
    )
    parser.add_argument(
        "--target-count",
        type=int,
        default=None,
        help="Target total patient count for the practice (e.g. 5000).",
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
    print("  2. Anonymize data + Scale patients")
    print("  3. Force re-anonymize")
    print("  4. Exit")
    while True:
        try:
            choice = input("Enter choice (1-4): ").strip()
            if choice in ("1", "2", "3", "4"):
                return int(choice)
            print("Invalid selection. Please enter 1, 2, 3, or 4.")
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
    practice_name: Optional[str] = None,
    practice_id: Optional[int] = None,
    existing_count: Optional[int] = None,
    target_count: Optional[int] = None,
    missing_count: Optional[int] = None,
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
    elif mode == 2:
        print(" Mode              : 2. Anonymize data + Scale patients")
        if anonymized_status:
            print(f" Anonymization     : {anonymized_status}")
        print(f" Practice Name     : {practice_name} (ID {practice_id})")
        print(f" Existing Patients : {existing_count}")
        print(f" Target Patients   : {target_count}")
        print(f" Patients to Seed  : {missing_count}")
        if claims_per_patient is not None:
            print(f" Claims per Patient: {claims_per_patient}")
            print(f" Details per Claim : 1")
    elif mode == 3:
        print(" Mode              : 3. Force re-anonymize data")
        if total_db_patients is not None:
            print(f" Total Patients    : {total_db_patients}")
        print(" Force Action      : Re-generating identities & shifting dates")
    print("==================================================")


def display_benchmark_summary(
    main_duration: float,
    total_duration: float,
    os_ram_mb: Optional[float],
    mode: Optional[int] = None,
    scaling_info: Optional[Tuple[int, int, int, int, int]] = None,
    practice_id: Optional[int] = None,
) -> None:
    """Print the final execution runtime and RAM metrics."""
    print("\n==================================================")
    print(" EXECUTION BENCHMARKS")
    print("==================================================")
    print(f" Main Task Time   : {main_duration:.2f} seconds")
    print(f" Total Script Time: {total_duration:.2f} seconds")
    if os_ram_mb is not None:
        print(f" Memory Usage     : {os_ram_mb:.2f} MB")
    if scaling_info:
        initial_count, added_count, final_count, added_claims, added_details = scaling_info
        print(f" Practice Scaled  : ID {practice_id}")
        print(f" Initial Patients : {initial_count}")
        print(f" Patients Added   : {added_count}")
        print(f" Claims Added     : {added_claims}")
        print(f" Details Added    : {added_details}")
        print(f" Final Total Count: {final_count}")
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
            mode = 3
        elif args.practice_id is not None or args.target_count is not None:
            mode = 2
        else:
            mode = prompt_for_mode()

    if mode == 4:
        print("\nOperation cancelled by user. Zero changes made.")
        runner.db.close()
        sys.exit(0)

    # Pre-flight Gate: Prevent anonymizing an empty database
    if total_db_patients == 0 and mode in (1, 3):
        print("\n Error: Database has 0 existing patients. Cannot anonymize an empty database.")
        print("   To generate synthetic patient records, please choose Option 2 (Anonymize data + Scale patients).")
        runner.db.close()
        sys.exit(0)

    practice_id = args.practice_id
    target_count = args.target_count
    practice_record = None
    existing_count = 0
    missing_count = 0
    scaling_info = None

    anon_label = f"ALREADY ANONYMIZED ({anon_timestamp}) -> Will Skip" if is_anon else "PENDING (Will Anonymize)"

    # Step 3: Handle mode-specific prompts & validations
    if mode == 1:
        # Mode 1: Anonymize data only
        if is_anon and not args.force_anonymize:
            print(f"\nℹ️ Database was ALREADY anonymized ({anon_timestamp}).")
            print("   To re-anonymize this database, please choose Option 3 (Force re-anonymize).")
            runner.db.close()
            sys.exit(0)

        display_confirmation_banner(
            mode=mode,
            total_db_patients=total_db_patients,
            anonymized_status=anon_label,
        )

    elif mode == 2:
        # Mode 2: Anonymize data + Scale practice patients
        if practice_id is None:
            practice_id = prompt_for_integer("Enter Practice ID: ", "Practice ID")

        practice_record = patient_seeder.ensure_practice_exists(runner.db, practice_id)

        # Query existing count FIRST before target count
        existing_count = patient_seeder.count_existing_patients_by_practice(runner.db, practice_id)
        print(f"\n[Practice {practice_id} - {practice_record['name']}] Current existing patients: {existing_count}")

        if target_count is None:
            target_count = prompt_for_integer(
                f"Enter Target Patient Count (0 to {MAX_PRACTICE_PATIENT_LIMIT:,}): ",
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

        missing_count = max(0, target_count - existing_count)
        if missing_count == 0:
            print(f"ℹ Target count ({target_count}) is already met or exceeded by existing count ({existing_count}).")
            print("   Zero (0) synthetic patients will be inserted.")

        claims_per_patient = args.claims_per_patient
        if claims_per_patient is None and missing_count > 0:
            if args.yes:
                claims_per_patient = 1
            else:
                claims_per_patient = prompt_for_integer(
                    "Enter Claims per Patient (1 to 3): ",
                    "Claims per Patient",
                    min_value=1,
                    max_value=3,
                )

        display_confirmation_banner(
            mode=mode,
            practice_name=practice_record["name"],
            practice_id=practice_id,
            existing_count=existing_count,
            target_count=target_count,
            missing_count=missing_count,
            anonymized_status=anon_label,
            claims_per_patient=claims_per_patient,
        )

    elif mode == 3:
        # Mode 3: Force re-anonymize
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
        # Global Database Anonymization
        if mode in (1, 2):
            print("\nRunning database anonymization...")
            runner.run_all(auto_commit=False, force=False)
        elif mode == 3:
            print("\nForce re-anonymizing database...")
            runner.run_all(auto_commit=False, force=True)

        # Practice Patient Scaling (Mode 2)
        if mode == 2 and missing_count > 0:
            print(f"\nProcessing practice patient volume scaling for Practice {practice_id}...")
            scaling_info = runner.scale_practice_patient_volume(
                practice_id=practice_id,
                target_patient_count=target_count,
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
        scaling_info=scaling_info,
        practice_id=practice_id,
    )


if __name__ == "__main__":
    main()
