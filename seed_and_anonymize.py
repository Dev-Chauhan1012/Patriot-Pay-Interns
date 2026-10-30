"""Synthetic Patient Generator per Practice.

Reuses existing AnonymizerRunner and strategies infrastructure to generate
and bulk-insert synthetic patients per practice into the 'patients' table only.
"""

from datetime import datetime, timezone
from time import perf_counter
import random
import sys
import uuid

from runner import AnonymizerRunner, get_os_peak_memory_mb
import strategies


def generate_synthetic_patients(
    count: int, practices: list[int], comms: list[int]
) -> list[dict]:
    """Reuses user generator function using strategies.fake."""
    now, f, batch = datetime.now(timezone.utc), strategies.fake, []
    p_id = practices[0] if practices else 1
    for _ in range(count):
        fname, lname, u = f.first_name(), f.last_name(), uuid.uuid4().hex
        batch.append({
            "first_name": fname,
            "middle_name": f.first_name() if random.random() > 0.5 else None,
            "last_name": lname,
            "gender": random.choice(["Male", "Female"]),
            "phone_number": f"+155501{random.randint(10, 99)}",
            "email_address": f"{fname.lower()}.{lname.lower()}{random.randint(10, 999)}@example.com",
            "dob": f.date_of_birth(minimum_age=18, maximum_age=85),
            "address1": f.street_address(),
            "address2": f.secondary_address() if random.random() > 0.7 else None,
            "city": f.city(),
            "state": f.state_abbr(),
            "zip_code": f.postcode()[:10],
            "external_id": f"EXT-P{p_id}-{u[:8].upper()}",
            "payment_portal_token": f"tok_live_{u[:20]}",
            "short_url_email": f"https://pay.internal.app/s/{u[:6]}",
            "short_url_sms": f"https://pay.internal.app/s/{u[6:12]}",
            "short_url_paper": f"https://pay.internal.app/s/{u[12:18]}",
            "stripe_customer_id": f"cus_{u[:14]}",
            "state_machine_arn": f"arn:aws:states:us-east-1:123456789012:execution:StateMachine:{uuid.uuid4()}",
            "practice_id": p_id,
            "communication_approach_id": random.choice(comms) if comms else 14,
            "created_at": now,
            "updated_at": now,
        })
    return batch


def run_seeder(count_per_practice: int = 10000) -> None:
    t0, runner = perf_counter(), AnonymizerRunner()
    try:
        # Reuses runner.db & runner.schema directly (no duplicate DB class)
        practices = runner.db.fetch_all(f"SELECT id, name FROM {runner.schema}.practices ORDER BY id;")
        comms = [r["id"] for r in runner.db.fetch_all(f"SELECT id FROM {runner.schema}.communication_approaches;")]

        records: list[dict] = []
        for p in practices:
            records.extend(generate_synthetic_patients(count_per_practice, [p["id"]], comms))

        cols = [
            "first_name", "middle_name", "last_name", "gender", "phone_number", "email_address", "dob",
            "address1", "address2", "city", "state", "zip_code", "external_id", "payment_portal_token",
            "short_url_email", "short_url_sms", "short_url_paper", "stripe_customer_id", "state_machine_arn",
            "practice_id", "communication_approach_id", "created_at", "updated_at"
        ]

        runner.db.execute_values(
            f"INSERT INTO {runner.schema}.patients ({', '.join(cols)}) VALUES %s",
            [tuple(r[c] for c in cols) for r in records],
            page_size=1000,
        )
        runner.db.commit()

        # Display clean summary
        print(f"✓ Added {len(records)} synthetic patients across {len(practices)} practices in {perf_counter() - t0:.2f}s.")
        peak_ram = get_os_peak_memory_mb()
        if peak_ram is not None:
            print(f"🧠 Peak RAM: {peak_ram:.2f} MB")
    except Exception:
        runner.db.rollback()
        raise
    finally:
        runner.db.close()


if __name__ == "__main__":
    count = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 500
    run_seeder(count)
