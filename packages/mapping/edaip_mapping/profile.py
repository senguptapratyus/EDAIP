"""Per-column profiles for mapping v2 (docs/DQ_IMAP_PLAN.md section 2.1).

A profile holds everything the pair signals need, computed once per column. Everything is
scale-free (shares and distributions, not raw counts), so a model trained on one client's
tables transfers to another's. Limits (rows read, top values kept) come from settings.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

import numpy as np
import pandas as pd

_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
_SPLIT = re.compile(r"[^A-Za-z0-9]+|(?<=[A-Za-z])(?=[0-9])|(?<=[0-9])(?=[A-Za-z])")
_NUMBER = re.compile(r"^[-+]?\d+(\.\d+)?$")


def name_tokens(name: str) -> tuple[str, ...]:
    """'CUST_EMAIL' -> ('cust', 'email'); 'customerEmailAddress' -> ('customer', 'email', 'address')."""
    spaced = _CAMEL.sub(" ", str(name))
    return tuple(t.lower() for t in _SPLIT.split(spaced) if t)


def value_shape(v: str) -> str:
    """Character classes with runs collapsed: 'AB-01234' -> 'A-9', '2024-06-08' -> '9-9-9'."""
    out: list[str] = []
    for ch in v:
        c = "A" if ch.isupper() else "a" if ch.islower() else "9" if ch.isdigit() else ch
        if not out or out[-1] != c:
            out.append(c)
    return "".join(out)


@dataclass(frozen=True)
class ColumnProfile:
    table: str
    column: str
    tokens: tuple[str, ...]
    declared_type: str | None
    semantic_type: str | None
    rows: int
    null_rate: float
    distinct_ratio: float
    values: frozenset[str]
    top_values: frozenset[str]
    shapes: dict[str, float]
    mean_length: float
    numeric: np.ndarray

    @property
    def has_data(self) -> bool:
        return self.rows > 0 and self.null_rate < 1.0


def profile_column(
    table: str,
    column: str,
    series: pd.Series,
    *,
    top_values_n: int,
    cardinality_sample: int,
    declared_type: str | None = None,
    semantic_type: str | None = None,
) -> ColumnProfile:
    rows = len(series)
    text = series.dropna().astype(str).str.strip()
    text = text[text != ""]
    present = len(text)
    norm = text.str.lower()
    counts = norm.value_counts()
    numeric_vals = np.array([float(v) for v in text if _NUMBER.match(v)], dtype=float)
    # Numeric distribution only for columns that are numeric in substance (most values parse).
    numeric = numeric_vals if present and len(numeric_vals) * 2 > present else np.array([], dtype=float)
    shapes = Counter(value_shape(v) for v in text)
    total = sum(shapes.values()) or 1
    return ColumnProfile(
        table=table,
        column=column,
        tokens=name_tokens(column),
        declared_type=declared_type,
        semantic_type=semantic_type,
        rows=rows,
        null_rate=(rows - present) / rows if rows else 1.0,
        # Distinct share of the first `cardinality_sample` values, so both sides are measured on
        # samples of the same size whatever the table sizes (a raw share shrinks as rows grow).
        distinct_ratio=(norm.head(cardinality_sample).nunique() / min(cardinality_sample, present))
        if present
        else 0.0,
        values=frozenset(counts.index),
        top_values=frozenset(counts.head(top_values_n).index),
        shapes={k: v / total for k, v in shapes.items()},
        mean_length=float(text.str.len().mean()) if present else 0.0,
        numeric=np.sort(numeric),
    )


def profile_tables(
    tables: dict[str, pd.DataFrame],
    *,
    max_rows: int,
    top_values_n: int,
    cardinality_sample: int,
    declared_types: dict[str, str] | None = None,
    semantic_types: dict[tuple[str, str], str] | None = None,
) -> list[ColumnProfile]:
    """``declared_types`` keys are 'table.column' (as csv_typing returns them)."""
    out = []
    for table, df in tables.items():
        head = df.head(max_rows)
        for col in head.columns:
            out.append(
                profile_column(
                    table,
                    str(col),
                    head[col],
                    top_values_n=top_values_n,
                    cardinality_sample=cardinality_sample,
                    declared_type=(declared_types or {}).get(f"{table}.{col}"),
                    semantic_type=(semantic_types or {}).get((table, str(col))),
                )
            )
    return out
