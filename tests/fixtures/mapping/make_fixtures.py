"""Write fake source/target tables for the mapping characterisation tests.

A legacy system (LEG_*, upper-case abbreviated names) and a target system (LP_*, readable
snake_case names) describing the same invented insurance customers, policies and claims.
LEG_AGENT / LP_AGENT have headers only, to exercise the "name only (no data)" path.
All values are generated from a fixed seed. Re-run only to change the fixtures:

    uv run python tests/fixtures/mapping/make_fixtures.py
"""

from __future__ import annotations

import csv
import random
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIRST = ["Ana", "Ben", "Chloe", "Dev", "Ema", "Finn", "Gus", "Hana", "Ivo", "Jade", "Kai", "Lena"]
LAST = ["Abbott", "Baker", "Cole", "Diaz", "Evans", "Frost", "Gale", "Hill", "Ito", "Jensen"]
STATUSES = ["ACTIVE", "LAPSED", "PENDING"]
PRODUCTS = ["HOME", "MOTOR", "TRAVEL", "LIFE"]
CLAIM_STATUS = ["OPEN", "CLOSED", "REJECTED"]


def _write(path: Path, header: list[str], rows: list[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def main() -> None:
    rnd = random.Random(20261208)
    base = date(2020, 1, 1)
    customers, policies, claims = [], [], []
    for i in range(60):
        first, last = rnd.choice(FIRST), rnd.choice(LAST)
        customers.append(
            {
                "id": 50000 + i,
                "name": f"{first} {last}",
                "email": f"{first.lower()}.{last.lower()}{i}@example.com",
                "phone": f"+44 20 7946 {rnd.randint(0, 9999):04d}",
                "birth": base - timedelta(days=rnd.randint(7000, 25000)),
                "postcode": f"{rnd.choice(['AB', 'CD', 'EF'])}{rnd.randint(1, 99)} {rnd.randint(1, 9)}XY",
                "status": rnd.choice(STATUSES),
                "created": datetime(2020, 1, 1)
                + timedelta(days=rnd.randint(0, 1500), minutes=rnd.randint(0, 1439)),
            }
        )
    for i in range(60):
        start = base + timedelta(days=rnd.randint(0, 1400))
        policies.append(
            {
                "no": f"POL{700000 + i}",
                "cust": rnd.choice(customers)["id"],
                "start": start,
                "end": start + timedelta(days=365),
                "premium": round(rnd.uniform(80, 2400), 2),
                "product": rnd.choice(PRODUCTS),
            }
        )
    for i in range(60):
        policy = rnd.choice(policies)
        claims.append(
            {
                "id": 900000 + i,
                "pol": policy["no"],
                "loss": policy["start"] + timedelta(days=rnd.randint(1, 364)),
                "amount": round(rnd.uniform(50, 15000), 2),
                "status": rnd.choice(CLAIM_STATUS),
                "notes": rnd.choice(["water damage", "theft", "collision", "lost luggage", "storm", "fire"]),
            }
        )

    # Legacy (source) side: short upper-case names, legacy date format for birth dates.
    _write(
        HERE / "source" / "LEG_CUSTOMER.csv",
        ["CUST_ID", "CUST_NM", "EMAIL_ADDR", "PHONE_NO", "BIRTH_DT", "POST_CD", "STATUS_CD", "CREATED_TS"],
        [
            [
                str(c["id"]),
                c["name"],
                c["email"],
                c["phone"],
                c["birth"].isoformat(),
                c["postcode"],
                c["status"],
                c["created"].strftime("%Y-%m-%d %H:%M:%S"),
            ]
            for c in customers
        ],
    )
    _write(
        HERE / "source" / "LEG_POLICY.csv",
        ["POL_NO", "CUST_ID", "START_DT", "END_DT", "PREM_AMT", "PROD_CD"],
        [
            [
                p["no"],
                str(p["cust"]),
                p["start"].isoformat(),
                p["end"].isoformat(),
                f"{p['premium']:.2f}",
                p["product"],
            ]
            for p in policies
        ],
    )
    _write(
        HERE / "source" / "LEG_CLAIM.csv",
        ["CLM_ID", "POL_NO", "LOSS_DT", "CLM_AMT", "CLM_STAT", "CLM_TXT"],
        [
            [str(c["id"]), c["pol"], c["loss"].isoformat(), f"{c['amount']:.2f}", c["status"], c["notes"]]
            for c in claims
        ],
    )
    _write(HERE / "source" / "LEG_AGENT.csv", ["AGT_ID", "AGT_NM", "AGT_EMAIL"], [])

    # Target side: readable names; a different row sample (every other row) so values overlap only partly.
    _write(
        HERE / "target" / "LP_CUSTOMER.csv",
        [
            "customer_id",
            "full_name",
            "email_address",
            "phone_number",
            "date_of_birth",
            "postal_code",
            "status",
            "created_at",
        ],
        [
            [
                str(c["id"]),
                c["name"],
                c["email"],
                c["phone"],
                c["birth"].isoformat(),
                c["postcode"],
                c["status"].lower(),
                c["created"].strftime("%Y-%m-%d %H:%M:%S"),
            ]
            for c in customers[::2]
        ],
    )
    _write(
        HERE / "target" / "LP_POLICY.csv",
        ["policy_number", "customer_id", "start_date", "end_date", "annual_premium", "product_code"],
        [
            [
                p["no"],
                str(p["cust"]),
                p["start"].isoformat(),
                p["end"].isoformat(),
                f"{p['premium']:.2f}",
                p["product"],
            ]
            for p in policies[::2]
        ],
    )
    _write(
        HERE / "target" / "LP_CLAIM.csv",
        ["claim_id", "policy_number", "loss_date", "claim_amount", "claim_status", "description"],
        [
            [str(c["id"]), c["pol"], c["loss"].isoformat(), f"{c['amount']:.2f}", c["status"], c["notes"]]
            for c in claims[::2]
        ],
    )
    _write(HERE / "target" / "LP_AGENT.csv", ["agent_id", "agent_name", "agent_email"], [])


if __name__ == "__main__":
    main()
