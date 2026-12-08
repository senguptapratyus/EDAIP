"""Inferred rule candidates from profiling (docs/DQ_IMAP_PLAN.md section 3.3).

Each candidate is only a proposal: the platform turns it into a review item at gate G4 of kind
``quality.rule.inferred``, which is never auto-approved. Every limit comes from settings.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from . import settings as _settings
from .settings import DQSettings
from .vendored.default_cleaning import detect_column_types, parse_number

# Detected types that a "type" rule can express. 'text' and 'category' are not a type constraint.
TYPED = ("email", "url", "phone", "date", "numeric", "boolean")
# Types that a uniqueness rule makes no sense for (repeat by nature).
NOT_KEY_TYPES = ("date", "boolean", "category")


@dataclass(frozen=True)
class RuleCandidate:
    column: str
    kind: str  # not_null | unique | range | allowed_values | pattern | type
    params: dict[str, Any]
    conforming_share: float
    evidence: dict[str, Any] = field(default_factory=dict)

    @property
    def key(self) -> str:
        """Stable identity, used to remember rejected candidates (re-proposed only if params change)."""
        return f"{self.column}|{self.kind}|{sorted(self.params.items())!r}"


def value_shape(v: str) -> str:
    """'AB-1234' -> 'AA-9999'; 'ab12' -> 'aa99'. Other characters are kept as they are."""
    return "".join("A" if ch.isupper() else "a" if ch.islower() else "9" if ch.isdigit() else ch for ch in v)


def _samples(values: pd.Series, n: int) -> list[str]:
    return [str(v) for v in values.drop_duplicates().head(n)]


def infer_rules(df: pd.DataFrame, report: dict[str, Any], *, settings: DQSettings) -> list[RuleCandidate]:
    out: list[RuleCandidate] = []
    rows = len(df)
    if rows < settings.infer_min_rows:
        return out
    with _settings.use(settings):
        types = report.get("column_types") or detect_column_types(df)
        k = settings.infer_failure_samples
        for col in df.columns:
            series = df[col]
            text = series.dropna().astype(str).str.strip()
            is_null_token = text.str.lower().isin(settings.null_tokens) | (text == "")
            present = text[~is_null_token]
            missing = rows - len(present)
            col_type = types.get(col, "text")

            null_rate = missing / rows
            if null_rate <= settings.infer_not_null_max_null_rate:
                out.append(
                    RuleCandidate(col, "not_null", {}, 1 - null_rate, {"missing": missing, "rows": rows})
                )

            if (
                len(present) >= settings.infer_min_rows
                and col_type not in NOT_KEY_TYPES
                and _key_like(col_type, present)
            ):
                ratio = present.nunique() / len(present)
                if ratio >= settings.near_unique_ratio:
                    dupes = present[present.duplicated(keep=False)]
                    out.append(
                        RuleCandidate(
                            col,
                            "unique",
                            {},
                            ratio,
                            {"duplicate_values": _samples(dupes, k), "distinct": int(present.nunique())},
                        )
                    )

            if col_type in TYPED:
                out.append(
                    RuleCandidate(col, "type", {"type": col_type}, *_type_share(report, col, len(present)))
                )

            if col_type == "numeric":
                nums = pd.Series([parse_number(v) for v in present], dtype="float64").dropna()
                if len(nums):
                    lo_q, hi_q = settings.infer_range_quantiles
                    lo, hi = float(nums.quantile(lo_q)), float(nums.quantile(hi_q))
                    outside = nums[(nums < lo) | (nums > hi)]
                    out.append(
                        RuleCandidate(
                            col,
                            "range",
                            {"min": lo, "max": hi},
                            1 - len(outside) / len(nums),
                            {
                                "observed_min": float(nums.min()),
                                "observed_max": float(nums.max()),
                                "failing": [str(v) for v in outside.head(k)],
                            },
                        )
                    )

            if col_type == "category":
                counts = present.value_counts()
                out.append(
                    RuleCandidate(
                        col,
                        "allowed_values",
                        {"values": sorted(map(str, counts.index))},
                        1.0,
                        {"counts": {str(a): int(b) for a, b in counts.items()}},
                    )
                )

            if col_type in ("text", "phone", "category") and len(present):
                shapes = Counter(value_shape(v) for v in present)
                shape, n = shapes.most_common(1)[0]
                share = n / len(present)
                if share >= settings.infer_pattern_min_share and len(shape) > 1:
                    failing = present[present.map(value_shape) != shape]
                    out.append(
                        RuleCandidate(
                            col, "pattern", {"shape": shape}, share, {"failing": _samples(failing, k)}
                        )
                    )
    return out


def _key_like(col_type: str, present: pd.Series) -> bool:
    """Measurements (decimals) are unique by chance, not by design; only whole numbers can be keys."""
    if col_type != "numeric":
        return True
    nums = [parse_number(v) for v in present]
    return all(n is not None and float(n).is_integer() for n in nums)


def _type_share(report: dict[str, Any], col: str, present: int) -> tuple[float, dict[str, Any]]:
    failed = sum(
        int(c["failed"])
        for c in report.get("checks", [])
        if c["column"] == col and c["dimension"] == "Validity"
    )
    share = 1 - failed / present if present else 0.0
    return share, {"invalid_values": failed, "checked": present}
