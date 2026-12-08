"""Inject quality problems into a table and label every one (plan section 5.1).

Each injected problem is recorded as (row, column, issue). A cell is changed at most once, so the
labels are exact. ``EXPECTED_FINDING`` says which DQ assessment finding each issue should produce;
issues with ``None`` need a rule (an inferred or custom one) to be found, which is the point of
inferring rules.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

PLACEHOLDERS = ("N/A", "null", "-", "none", "?")

DEFAULT_RATES = {
    "missing": 0.03,
    "placeholder": 0.02,
    "out_of_range": 0.02,
    "inconsistent_case": 0.05,
    "non_numeric": 0.02,
    "invalid_date": 0.02,
    "duplicate_row": 0.02,
    "near_duplicate": 0.01,
}

# issue -> (assessment dimension, finding type) the default assessment should report, or None.
EXPECTED_FINDING: dict[str, tuple[str, str] | None] = {
    "missing": ("Completeness", "Missing Values"),
    "placeholder": ("Completeness", "Placeholder Values (N/A, null, -, ...)"),
    "inconsistent_case": ("Consistency", "Inconsistent Case/Spacing"),
    "non_numeric": ("Validity", "Non-numeric Value"),
    "invalid_date": ("Validity", "Invalid Date"),
    "duplicate_row": ("Uniqueness", "Duplicate Rows"),
    "out_of_range": None,
    "near_duplicate": None,
}

# Which column kinds each cell-level issue applies to.
APPLIES_TO = {
    "missing": ("text", "email", "phone", "date", "amount", "int", "category", "postcode", "code"),
    "placeholder": ("text", "email", "phone", "category", "postcode", "code"),
    "out_of_range": ("amount",),
    "inconsistent_case": ("category",),
    "non_numeric": ("amount",),
    "invalid_date": ("date",),
}


@dataclass
class Injected:
    table: pd.DataFrame
    labels: pd.DataFrame  # row, column, issue

    def counts(self) -> dict[tuple[str, str], int]:
        return {(c, i): int(n) for (c, i), n in self.labels.groupby(["column", "issue"]).size().items()}


def _case_variant(v: str, rng: np.random.Generator) -> str:
    options = [v.upper(), v.title() if v.title() != v else v.upper(), f" {v}", f"{v}  "]
    return str(rng.choice([o for o in options if o != v]))


def inject(
    df: pd.DataFrame,
    kinds: dict[str, str],
    *,
    seed: int,
    rates: dict[str, float] | None = None,
) -> Injected:
    """``kinds`` maps column -> concept kind (from ``SchemaPair.concepts``)."""
    rates = {**DEFAULT_RATES, **(rates or {})}
    rng = np.random.default_rng(seed)
    out = df.copy()
    n = len(out)
    labels: list[dict] = []
    touched: set[tuple[int, str]] = set()

    for issue in (
        "inconsistent_case",
        "out_of_range",
        "non_numeric",
        "invalid_date",
        "placeholder",
        "missing",
    ):
        cols = [c for c in out.columns if kinds.get(c) in APPLIES_TO[issue]]
        for col in cols:
            k = round(rates[issue] * n)
            if issue == "inconsistent_case":
                # Must stay a minority spelling of each label, or the "right" spelling flips.
                k = min(k, max(0, int(out[col].value_counts().min() // 3)))
            free = [
                r
                for r in range(n)
                if (r, col) not in touched and pd.notna(out.iat[r, out.columns.get_loc(col)])
            ]
            if not free or k <= 0:
                continue
            for r in rng.choice(free, size=min(k, len(free)), replace=False):
                r = int(r)
                j = out.columns.get_loc(col)
                v = str(out.iat[r, j])
                if issue == "missing":
                    out.iat[r, j] = None
                elif issue == "placeholder":
                    out.iat[r, j] = str(rng.choice(PLACEHOLDERS))
                elif issue == "inconsistent_case":
                    out.iat[r, j] = _case_variant(v, rng)
                elif issue == "out_of_range":
                    out.iat[r, j] = f"-{abs(float(v)) * 1000:.2f}"
                elif issue == "non_numeric":
                    out.iat[r, j] = str(rng.choice(["abc", "twelve", "n.a.x", "1,2,3x"]))
                elif issue == "invalid_date":
                    out.iat[r, j] = str(rng.choice(["2024-13-45", "31/02/2023x", "not a date", "0000-00-00"]))
                touched.add((r, col))
                labels.append({"row": r, "column": col, "issue": issue})

    # Row-level problems are appended at the end (labelled with their new row numbers).
    extra = []
    for issue in ("duplicate_row", "near_duplicate"):
        k = round(rates[issue] * n)
        text_cols = [c for c in out.columns if kinds.get(c) in ("text", "category")]
        for r in rng.choice(n, size=min(k, n), replace=False):
            row = out.iloc[int(r)].copy()
            if issue == "near_duplicate":
                if not text_cols:
                    continue
                col = str(rng.choice(text_cols))
                if pd.isna(row[col]) or (int(r), col) in touched:
                    continue
                row[col] = f"{row[col]} "
            extra.append(row)
            new_row = n + len(extra) - 1
            labels.append({"row": new_row, "column": "(entire row)", "issue": issue})
            if issue == "near_duplicate" and kinds.get(col) == "category":
                # A trailing space in a category value is also a spacing inconsistency.
                labels.append({"row": new_row, "column": col, "issue": "inconsistent_case"})
            # The copy carries the original row's cell problems too; label them on the copy.
            labels.extend(
                {**lab, "row": new_row}
                for lab in list(labels)
                if lab["row"] == int(r) and lab["column"] != "(entire row)"
            )
    if extra:
        out = pd.concat([out, pd.DataFrame(extra, columns=out.columns)], ignore_index=True)
    out = out.astype(str).where(out.notna(), None) if len(out) else out
    out = pd.DataFrame({c: pd.array(out[c], dtype="str") for c in out.columns})
    return Injected(out, pd.DataFrame(labels, columns=["row", "column", "issue"]))
