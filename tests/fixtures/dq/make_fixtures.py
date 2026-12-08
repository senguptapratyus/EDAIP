"""Write the fake, deliberately messy data-quality fixtures used by the characterisation tests.

All values are invented (example.com/.org/.net addresses, 555 and Ofcom drama phone ranges).
The output is committed; re-run only to change the fixtures, then regenerate the golden files:

    uv run python tests/fixtures/dq/make_fixtures.py
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
HEADER = [
    "customer_id",
    "name",
    "email",
    "phone",
    "signup_date",
    "amount",
    "status",
    "is_member",
    "website",
    "postcode",
    "account_code",
]

# Hand-written rows that each exercise one or more cleaning rules or violations.
SPECIAL = [
    [
        "1001",
        "Alice Martin",
        "alice.martin@example.com",
        "+44 20 7946 0001",
        "2024-01-15",
        "1,234.50",
        "active",
        "yes",
        "www.example.com",
        "01234",
        "AC-001",
    ],
    [
        "1002",
        "  bob   stone ",
        "BOB.STONE@EXAMPLE.COM",
        "(020) 7946-0002",
        "15/01/2024",
        "$99",
        "Active",
        "no",
        "https://Example.org/",
        "02345",
        "AC-002",
    ],
    [
        "1003",
        '"Carla Diaz"',
        "mailto:carla@example.net",
        "020 7946 0003",
        "2024/02/01",
        "(45)",
        "ACTIVE ",
        "Y",
        "HTTP://EXAMPLE.NET/path",
        "03456",
        "AC-003",
    ],
    [
        "1004",
        "Dan \u2018Danny\u2019 Oster",
        "dan@example",
        "+1-202-555-0104",
        "03.02.2024",
        "12%",
        "inactive",
        "N",
        "www.example.co.uk/",
        "04567",
        "004",
    ],
    [
        "1005",
        "Eve\u200b Adams",
        "eve adams@example.com",
        "202-555-0105",
        "not a date",
        "N/A",
        "inactive",
        "yes",
        "https://example.com",
        "05678",
        "AC-005",
    ],
    [
        "1006",
        "Frank Li",
        "frank.li@example.com",
        "555-0106",
        "2024-02-30",
        "abc",
        "Inactive",
        "no",
        "https://example.com/a",
        "06789",
        "AC-006",
    ],
    [
        "1007",
        "Gina\u00a0Rossi \u2013 Ltd",
        "null",
        "+44 20 7946 0007",
        "2024-03-05 14:30",
        "7.50",
        "pending",
        "y",
        "https://example.org/b",
        "07890",
        "AC-007",
    ],
    ["1008", "-", "henry@example.org", "unknown", "", "", "PENDING", "n", "", "08901", ""],
    [
        "1007",
        "Ivy Chen",
        "ivy.chen@example.com",
        "+44 20 7946 0009",
        "2024-03-09",
        "18.00",
        "active",
        "yes",
        "https://example.net/c",
        "09012",
        "AC-009",
    ],
]

FIRST = ["Jo", "Kim", "Lee", "Max", "Nia", "Oli", "Pat", "Quin", "Ravi", "Sam", "Tara", "Uma", "Vic"]
LAST = ["Hart", "Iqbal", "Jones", "Khan", "Lopez", "Moss", "Novak", "Okafor", "Price", "Quinn"]
STATUSES = ["active", "active", "inactive", "pending"]


def ordinary_rows(n: int) -> list[list[str]]:
    rows = []
    for i in range(n):
        cid = 1010 + i
        first, last = FIRST[i % len(FIRST)], LAST[(i * 3) % len(LAST)]
        day = 1 + (i * 7) % 28
        month = 1 + (i * 5) % 12
        rows.append(
            [
                str(cid),
                f"{first} {last}",
                f"{first.lower()}.{last.lower()}@example.com",
                f"+44 20 7946 {cid % 10000:04d}",
                f"2024-{month:02d}-{day:02d}",
                f"{(i * 37) % 500 + 10}.{(i * 13) % 100:02d}",
                STATUSES[i % len(STATUSES)],
                "yes" if i % 3 else "no",
                f"https://example.com/p/{i}",
                f"{(i * 811) % 100000:05d}",
                f"AC-{cid}",
            ]
        )
    return rows


def main() -> None:
    body = SPECIAL + ordinary_rows(33)
    empty_row = [""] * len(HEADER)
    duplicates = [body[12], body[13]]  # exact copies of two ordinary rows
    rows = [*body[:20], empty_row, *body[20:], *duplicates]
    with (HERE / "customers_messy.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(HEADER)
        writer.writerows(rows)

    assessment_rules = {
        "customer_id": "must be unique",
        "Email": "must be a valid email address",
        "name": "must not be empty",
        "account code": "must start with AC",
        "amount": "must be numeric",
        "signup_date": "must be a valid date",
        "status": "should be one of the approved labels",
        "loyalty_tier": "must not be empty",
    }
    cleaning_rules = {
        "name": "convert to title case",
        "status": "make upper case",
        "amount": "round to 2 decimals",
        "signup_date": "format as dd/mm/yyyy",
        "phone": "digits only",
        "loyalty_tier": "trim spaces",
        "website": "do something sensible",
    }
    for name, data in (("assessment_rules.json", assessment_rules), ("cleaning_rules.json", cleaning_rules)):
        (HERE / name).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
