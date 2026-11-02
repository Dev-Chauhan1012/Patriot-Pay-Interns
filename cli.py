"""Command-Line Interface (CLI) and Interactive Terminal Experience.

Handles:
- Parsing command-line arguments.
- Interactive user prompts for Practice ID and Target Patient Count.
- Confirmation prompts (y/n) with summary banner.
- Displaying execution benchmarks and runtime statistics.
"""

import argparse
import sys
from time import perf_counter

from metrics import get_os_peak_memory_mb
import patient_seeder


def parse_arguments():
    """Parse command-line flags."""
    parser = argparse.ArgumentParser(
        description="Enterprise Database Anonymizer and Practice Patient Scaler."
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
        "--skip-anonymize",
        action="store_true",
        help="Skip the global anonymization step (useful if data is already anonymized).",
    )
    parser.add_argument(
        "--force-anonymize",
        action="store_true",
        help="Force re-anonymization even if database is already marked anonymized.",
    )
    return parser.parse_args()


def prompt_for_integer(prompt_text: str, error_label: str) -> int:
    """Prompt the user interactively for an integer input."""
    try:
        raw_value = input(prompt_text).strip()
        return int(raw_value)
    except (ValueError, KeyboardInterrupt):
        print(f"\nInvalid {error_label} or cancelled. Exiting.")
        sys.exit(1)


def prompt_for_confirmation() -> bool:
    """Prompt the user for a yes/no confirmation."""
    try:
        choice = input("Do you want to proceed? (y/n): ").strip().lower()
        return choice in ("y", "yes")
    except KeyboardInterrupt:
        return False


def display_confirmation_banner(
    practice_name: str, 
    practice_id: int, 
    existing_count: int, 
    target_count: int, 
    missing_count: int,
    anonymized_status: str = None
):
    """Display the pre-execution confirmation summary table."""
    print("\n==================================================")
    print(" PRACTICE PATIENT SCALING CONFIRMATION")
    print("==================================================")
    print(f" Practice Name     : {practice_name} (ID {practice_id})")
    print(f" Existing Patients : {existing_count}")
    print(f" Target Patients   : {target_count}")
    print(f" Patients to Seed  : {missing_count}")
    if anonymized_status:
        print(f" Anonymization     : {anonymized_status}")
    print("==================================================")


def display_benchmark_summary(main_duration: float, total_duration: float, os_ram_mb: float, scaling_info: tuple = None, practice_id: int = None):
    """Print the final execution runtime and RAM metrics."""
    print("\n==================================================")
    print(" EXECUTION BENCHMARKS")
    print("==================================================")
    print(f" Main Script Time : {main_duration:.2f} seconds")
    print(f" Total Script Time: {total_duration:.2f} seconds")
    if os_ram_mb is not None:
        print(f" Memory Usage     : {os_ram_mb:.2f} MB")
    if scaling_info:
        initial_count, added_count, final_count = scaling_info
        print(f" Practice Scaled  : ID {practice_id}")
        print(f" Initial Patients : {initial_count}")
        print(f" Synthetic Added  : {added_count}")
        print(f" Final Total Count: {final_count}")
    print("==================================================")


def main():
    """Main CLI execution flow."""
    from runner import AnonymizerRunner

    args = parse_arguments()

    practice_id = args.practice_id
    target_count = args.target_count

    # Interactive prompts if arguments are not provided via CLI flags
    if practice_id is None:
        practice_id = prompt_for_integer("Enter Practice ID: ", "Practice ID")

    if target_count is None:
        target_count = prompt_for_integer("Enter Target Patient Count: ", "Target Count")

    runner = AnonymizerRunner()

    # Pre-verification and count check before doing any database work
    is_anon, anon_timestamp = runner.is_anonymized()
    if is_anon:
        anon_label = f"ALREADY ANONYMIZED ({anon_timestamp}) -> Will Skip"
    else:
        anon_label = "PENDING (Will Anonymize)"

    practice_record = patient_seeder.ensure_practice_exists(runner.db, practice_id)
    existing_count = patient_seeder.count_existing_patients_by_practice(runner.db, practice_id)
    missing_count = max(0, target_count - existing_count)

    display_confirmation_banner(
        practice_name=practice_record["name"],
        practice_id=practice_id,
        existing_count=existing_count,
        target_count=target_count,
        missing_count=missing_count,
        anonymized_status=anon_label,
    )

    if not args.yes:
        is_confirmed = prompt_for_confirmation()
        if not is_confirmed:
            print("\nOperation cancelled by user. Zero changes made.")
            runner.db.close()
            sys.exit(0)

    total_start = perf_counter()
    main_start = perf_counter()
    scaling_info = None

    print("\nProcessing anonymization and practice patient scaling...")

    try:
        # Step A: Global Anonymization
        if not args.skip_anonymize:
            runner.run_all(auto_commit=False, force=args.force_anonymize)
        else:
            print("Skipping global anonymization (--skip-anonymize).")

        # Step B: Practice Scaling
        scaling_info = runner.scale_practice_patient_volume(
            practice_id=practice_id,
            target_patient_count=target_count,
            batch_size=args.batch_size,
            is_dry_run=args.dry_run,
        )

        # Step C: Finalize Transaction
        if args.dry_run:
            runner.db.rollback()
            print("\n[DRY RUN] All changes rolled back cleanly. Zero modifications saved.")
        else:
            runner.db.commit()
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
        scaling_info=scaling_info,
        practice_id=practice_id,
    )


if __name__ == "__main__":
    main()

