"""Flag columns that look like personal data, so a person reviews them at G2.

Only the column, the kind and a count are reported. Matched values are never returned, logged or
stored. These are heuristics: they flag for review, they don't decide anything.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import asdict, dataclass

_EMAIL = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
_PHONE_IN = re.compile(r"^(?:\+?91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}$")
_PHONE_INTL = re.compile(r"^\+\d{1,3}[\s-]?\d[\d\s-]{6,14}\d$")
_PAN = re.compile(r"^[A-Z]{5}\d{4}[A-Z]$")
_AADHAAR = re.compile(r"^[2-9]\d{3}[\s-]?\d{4}[\s-]?\d{4}$")
_NAME_COLUMN = re.compile(
    r"(^|[_\s.-])(first|last|full|given|family|sur|middle|customer|person|patient|employee)?[_\s.-]?name$",
    re.IGNORECASE,
)
_NOT_PERSON_NAME = re.compile(
    r"(country|city|state|company|product|file|sheet|table|indicator|region|column)", re.IGNORECASE
)

# Verhoeff tables, for the Aadhaar check digit (cuts false positives on 12-digit numbers).
_D = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 2, 3, 4, 0, 6, 7, 8, 9, 5], [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
    [3, 4, 0, 1, 2, 8, 9, 5, 6, 7], [4, 0, 1, 2, 3, 9, 5, 6, 7, 8], [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
    [6, 5, 9, 8, 7, 1, 0, 4, 3, 2], [7, 6, 5, 9, 8, 2, 1, 0, 4, 3], [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
    [9, 8, 7, 6, 5, 4, 3, 2, 1, 0],
]  # fmt: skip
_P = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 5, 7, 6, 2, 8, 3, 0, 9, 4], [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
    [8, 9, 1, 6, 0, 4, 3, 5, 2, 7], [9, 4, 5, 3, 1, 2, 6, 8, 7, 0], [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
    [2, 7, 9, 3, 8, 0, 6, 4, 1, 5], [7, 0, 4, 6, 9, 1, 3, 2, 5, 8],
]  # fmt: skip


def verhoeff_ok(digits: str) -> bool:
    c = 0
    for i, ch in enumerate(reversed(digits)):
        c = _D[c][_P[i % 8][int(ch)]]
    return c == 0


def _is_aadhaar(v: str) -> bool:
    return bool(_AADHAAR.match(v)) and verhoeff_ok(re.sub(r"\D", "", v))


_CHECKS = {
    "email": lambda v: bool(_EMAIL.match(v)),
    "phone": lambda v: bool(_PHONE_IN.match(v) or _PHONE_INTL.match(v)),
    "pan": lambda v: bool(_PAN.match(v.upper())),
    "aadhaar": _is_aadhaar,
}


@dataclass(frozen=True)
class PiiFlag:
    column: str
    kind: str
    matches: int
    checked: int

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


def detect_pii(
    columns: Sequence[str], rows: Sequence[Sequence[object]], table: str = "data", min_share: float = 0.3
) -> list[PiiFlag]:
    """Flag a column when at least `min_share` of its non-empty sampled values match a pattern."""
    flags: list[PiiFlag] = []
    for i, col in enumerate(columns):
        values = [
            str(r[i]).strip() for r in rows if i < len(r) and str(r[i]).strip() not in ("", "nan", "None")
        ]
        label = col if table == "data" else f"{table}.{col}"
        if _NAME_COLUMN.search(col) and not _NOT_PERSON_NAME.search(col):
            flags.append(PiiFlag(label, "person_name", len(values), len(values)))
        if not values:
            continue
        for kind, check in _CHECKS.items():
            hits = sum(1 for v in values if check(v))
            if hits and hits / len(values) >= min_share:
                flags.append(PiiFlag(label, kind, hits, len(values)))
    return flags
