"""Command-Line Interface (CLI) and Interactive Terminal Experience.

Handles:
- Parsing command-line arguments (supports single practice ID or --all-practices).
- Interactive user prompts for Practice ID and Target Patient Count.
- Target count range enforcement (10 to 10,000 patients).
- Confirmation prompts (y/n) with summary banners (single-practice or multi-practice).
- Displaying execution benchmarks and runtime statistics.
"""

import argparse
import sys
from time import perf_counter

from metrics import get_os_peak_memory_mb
import patient_seeder

MIN_TARGET_PATIENTS = 10
MAX_TARGET_PATIENTS = 10000


def parse_arguments():
    """Parse command-line flags."""
    parser = argparse.ArgumentParser(
        description="Enterprise Database Anonymizer and Practice Patient Scaler."
    )
    parser.add_argument(
        "--practice-id",
        type=str,
        default=None,
        help="Target practice ID to scale (e.g. 6) or 'all' to scale every registered practice.",
    )
    parser.add_argument(
        "--all-practices",
        action="store_true",
        help="Scale all registered practices in the database.",
    )
    parser.add_argument(
        "--target-count",
        type=int,
        default=None,
        help=f"Target total patient count for the practice ({MIN_TARGET_PATIENTS} to {MAX_TARGET_PATIENTS:,}).",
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
    return parser.parse_args()


def validate_target_count(target_count: int) -> int:
    """Validate that target_count falls strictly within team bounds (10 to 10,000)."""
    if not (MIN_TARGET_PATIENTS <= target_count <= MAX_TARGET_PATIENTS):
        print(f"\nError: Target patient count must be between {MIN_TARGET_PATIENTS} and {MAX_TARGET_PATIENTS:,} (received: {target_count}).")
        sys.exit(1)
    return target_count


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


def display_confirmation_banner(practice_name: str, practice_id: int, existing_count: int, target_count: int, missing_count: int):
    """Display the pre-execution confirmation summary table for a single practice."""
    print("\n==================================================")
    print(" PRACTICE PATIENT SCALING CONFIRMATION")
    print("==================================================")
    print(f" Practice Name     : {practice_name} (ID {practice_id})")
    print(f" Existing Patients : {existing_count:,}")
    print(f" Target Patients   : {target_count:,}")
    print(f" Patients to Seed  : {missing_count:,}")
    print("==================================================")


def display_multi_practice_confirmation_banner(practices_info: list, target_count: int):
    """Display the pre-execution confirmation summary table across all practices."""
    print("\n===================================================================================")
    print(f" ALL PRACTICES SCALING CONFIRMATION (Target: {target_count:,} per practice)")
    print("===================================================================================")
    print(f" {'ID':<4} | {'Practice Name':<35} | {'Existing':>10} | {'Target':>10} | {'To Seed':>10}")
    print("-" * 83)
    total_existing = 0
    total_missing = 0
    for p in practices_info:
        total_existing += p["existing"]
        total_missing += p["missing"]
        print(f" {p['id']:<4} | {p['name']:<35} | {p['existing']:>10,} | {target_count:>10,} | {p['missing']:>10,}")
    print("=" * 83)
    total_target = target_count * len(practices_info)
    print(f" {'TOTAL':<42} | {total_existing:>10,} | {total_target:>10,} | {total_missing:>10,}")
    print("===================================================================================")


def display_benchmark_summary(main_duration: float, total_duration: float, os_ram_mb: float, scaling_info: tuple = None, practice_id: int = None):
    """Print the final execution runtime and RAM metrics for a single practice."""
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
        print(f" Initial Patients : {initial_count:,}")
        print(f" Synthetic Added  : {added_count:,}")
        print(f" Final Total Count: {final_count:,}")
    print("==================================================")


def display_multi_practice_benchmark_summary(main_duration: float, total_duration: float, os_ram_mb: float, scaling_results: list):
    """Print the final execution runtime and RAM metrics for all practices."""
    print("\n==================================================")
    print(" EXECUTION BENCHMARKS (ALL PRACTICES)")
    print("==================================================")
    print(f" Main Script Time : {main_duration:.2f} seconds")
    print(f" Total Script Time: {total_duration:.2f} seconds")
    if os_ram_mb is not None:
        print(f" Memory Usage     : {os_ram_mb:.2f} MB")
    print("--------------------------------------------------")
    total_initial = sum(r["initial_count"] for r in scaling_results)
    total_added = sum(r["added_count"] for r in scaling_results)
    total_final = sum(r["final_count"] for r in scaling_results)
    print(f" Practices Scaled : {len(scaling_results)}")
    print(f" Initial Patients : {total_initial:,}")
    print(f" Synthetic Added  : {total_added:,}")
    print(f" Final Total Count: {total_final:,}")
    print("==================================================")


def main():
    """Main CLI execution flow."""
    from runner import AnonymizerRunner

    args = parse_arguments()

    is_all_practices = args.all_practices
    practice_id = None

    # Handle --practice-id flag if passed
    if args.practice_id is not None:
        if args.practice_id.strip().lower() in ("all", "a", "*"):
            is_all_practices = True
        else:
            try:
                practice_id = int(args.practice_id)
            except ValueError:
                print(f"\nError: Invalid practice ID '{args.practice_id}'. Must be an integer or 'all'.")
                sys.exit(1)

    # Interactive prompt if neither practice ID nor --all-practices was supplied
    if not is_all_practices and practice_id is None:
        try:
            user_choice = input("Enter Practice ID (or type 'all' to scale all practices): ").strip()
            if user_choice.lower() in ("all", "a", "*"):
                is_all_practices = True
            else:
                practice_id = int(user_choice)
        except (ValueError, KeyboardInterrupt):
            print("\nInvalid Practice ID or cancelled. Exiting.")
            sys.exit(1)

    # Prompt for target count if not supplied via flags
    target_count = args.target_count
    if target_count is None:
        target_count = prompt_for_integer(
            f"Enter Target Patient Count ({MIN_TARGET_PATIENTS} to {MAX_TARGET_PATIENTS:,}): ",
            "Target Count"
        )

    # Validate target count range (10 - 10,000)
    validate_target_count(target_count)

    runner = AnonymizerRunner()

    # Pre-verification & confirmation banner
    if is_all_practices:
        all_practices = patient_seeder.fetch_all_registered_practices(runner.db)
        practices_info = []
        for p in all_practices:
            p_exist = patient_seeder.count_existing_patients_by_practice(runner.db, p["id"])
            p_missing = max(0, target_count - p_exist)
            practices_info.append({
                "id": p["id"],
                "name": p["name"],
                "existing": p_exist,
                "missing": p_missing,
            })
        display_multi_practice_confirmation_banner(practices_info, target_count)
    else:
        practice_record = patient_seeder.ensure_practice_exists(runner.db, practice_id)
        existing_count = patient_seeder.count_existing_patients_by_practice(runner.db, practice_id)
        missing_count = max(0, target_count - existing_count)
        display_confirmation_banner(
            practice_name=practice_record["name"],
            practice_id=practice_id,
            existing_count=existing_count,
            target_count=target_count,
            missing_count=missing_count,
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
    multi_scaling_results = None

    print("\nProcessing anonymization and practice patient scaling...")

    try:
        # Step A: Global Anonymization
        if not args.skip_anonymize:
            runner.run_all(auto_commit=False)
        else:
            print("Skipping global anonymization (--skip-anonymize).")

        # Step B: Practice Scaling (Single or All)
        if is_all_practices:
            multi_scaling_results = runner.scale_all_practices_patient_volume(
                target_patient_count=target_count,
                batch_size=args.batch_size,
                is_dry_run=args.dry_run,
            )
        else:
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

    if is_all_practices and multi_scaling_results is not None:
        display_multi_practice_benchmark_summary(
            main_duration=main_duration,
            total_duration=total_duration,
            os_ram_mb=os_ram_mb,
            scaling_results=multi_scaling_results,
        )
    else:
        display_benchmark_summary(
            main_duration=main_duration,
            total_duration=total_duration,
            os_ram_mb=os_ram_mb,
            scaling_info=scaling_info,
            practice_id=practice_id,
        )


if __name__ == "__main__":
    main()
