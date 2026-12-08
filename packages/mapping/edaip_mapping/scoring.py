"""Mapping v2 scoring: profiles -> pair signals -> learned probability -> capped confidence.

Every number used here comes from :class:`MappingSettings`, which the platform builds from the
config registry (``mapping.*`` keys). There are no defaults: a missing key is an error upstream.
Every confidence passes through :func:`confidence.finalise`, so none can reach 1.0.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from .confidence import check_ceiling, finalise
from .model import LogisticModel
from .profile import ColumnProfile, profile_tables
from .signals import FEATURES, SignalSettings, pair_signals, strip_shared_prefix
from .vendored.csv_typing import frames_from_csv_text


@dataclass(frozen=True)
class MappingSettings:
    max_rows: int
    top_values_n: int
    cardinality_sample: int
    alternates: int
    confidence_ceiling: float
    signals: SignalSettings

    def __post_init__(self) -> None:
        check_ceiling(self.confidence_ceiling)

    @classmethod
    def from_lookup(cls, get: Callable[[str], Any]) -> MappingSettings:
        return cls(
            max_rows=int(get("mapping.max_rows")),
            top_values_n=int(get("mapping.top_values_n")),
            cardinality_sample=int(get("mapping.cardinality_sample")),
            alternates=int(get("mapping.alternates")),
            confidence_ceiling=float(get("mapping.confidence_ceiling")),
            signals=SignalSettings(
                name_ngram_n=int(get("mapping.name_ngram_n")),
                type_families={k: tuple(v) for k, v in get("mapping.type_vocabulary").items()},
                compatible_families=tuple(tuple(p) for p in get("mapping.compatible_types")),
            ),
        )


@dataclass(frozen=True)
class Candidate:
    target_table: str
    target_column: str
    confidence: float


@dataclass(frozen=True)
class MappingProposal:
    source_table: str
    source_column: str
    target_table: str
    target_column: str
    confidence: float  # finalised: in [0, ceiling], never 1.0
    margin: float  # confidence minus the runner-up's confidence for the same source column
    model_version: str
    features: dict[str, float]
    contributions: dict[str, float]
    alternates: list[Candidate] = field(default_factory=list)


def _as_text(df: pd.DataFrame) -> pd.DataFrame:
    """csv_typing expects text cells (as ``read_csv_as_text`` gives). Typed frames (numbers, dates
    from a database or ``read_csv``) are turned into text first; missing values stay missing."""
    return df.astype("string").astype(object).where(df.notna(), None)


def _declared(tables: Mapping[str, pd.DataFrame]) -> dict[str, str]:
    _, ddl = frames_from_csv_text({k: _as_text(v) for k, v in tables.items()})
    return {f"{t}.{c}": typ for t, cols in ddl.items() for c, typ in cols.items()}


def profiles(
    tables: Mapping[str, pd.DataFrame],
    settings: MappingSettings,
    semantic_types: Mapping[tuple[str, str], str] | None = None,
) -> list[ColumnProfile]:
    return profile_tables(
        dict(tables),
        max_rows=settings.max_rows,
        top_values_n=settings.top_values_n,
        cardinality_sample=settings.cardinality_sample,
        declared_types=_declared(tables),
        semantic_types=dict(semantic_types or {}),
    )


def pair_table(
    source: list[ColumnProfile], target: list[ColumnProfile], settings: MappingSettings
) -> pd.DataFrame:
    """Signals for every (source column, target column) pair."""
    from difflib import SequenceMatcher

    s_names = strip_shared_prefix(sorted({p.table for p in source}))
    t_names = strip_shared_prefix(sorted({p.table for p in target}))
    table_sim = {
        (a, b): SequenceMatcher(None, s_names[a].lower(), t_names[b].lower()).ratio()
        for a in s_names
        for b in t_names
    }
    rows = []
    for s in source:
        for t in target:
            sig = pair_signals(s, t, table_sim[(s.table, t.table)], settings.signals)
            rows.append(
                {
                    "source_table": s.table,
                    "source_column": s.column,
                    "target_table": t.table,
                    "target_column": t.column,
                    **sig,
                }
            )
    return pd.DataFrame(
        rows, columns=["source_table", "source_column", "target_table", "target_column", *FEATURES]
    )


def score(
    source: Mapping[str, pd.DataFrame],
    target: Mapping[str, pd.DataFrame],
    model: LogisticModel,
    settings: MappingSettings,
    *,
    semantic_types: Mapping[tuple[str, str], str] | None = None,
) -> pd.DataFrame:
    """Every pair with its signals, raw probability and finalised confidence. Inputs not modified."""
    if tuple(model.feature_names) != FEATURES:
        raise ValueError(f"model {model.version} was trained on different features")
    pairs = pair_table(
        profiles(source, settings, semantic_types), profiles(target, settings, semantic_types), settings
    )
    if pairs.empty:
        return pairs.assign(probability=[], confidence=[])
    p = model.predict(pairs[list(FEATURES)].to_numpy(dtype=float))
    pairs["probability"] = p
    pairs["confidence"] = [finalise(v, settings.confidence_ceiling) for v in p]
    return pairs.sort_values(
        ["source_table", "source_column", "probability", "target_table", "target_column"],
        ascending=[True, True, False, True, True],
        kind="mergesort",
    ).reset_index(drop=True)


def proposals(scored: pd.DataFrame, model: LogisticModel, settings: MappingSettings) -> list[MappingProposal]:
    """Best target per source column, with margin, contributions and runner-ups."""
    out: list[MappingProposal] = []
    for (st, sc), group in scored.groupby(["source_table", "source_column"], sort=True):
        g = group.sort_values("probability", ascending=False, kind="mergesort")
        best = g.iloc[0]
        second = float(g.iloc[1].confidence) if len(g) > 1 else 0.0
        x = [float(best[f]) for f in FEATURES]
        out.append(
            MappingProposal(
                source_table=str(st),
                source_column=str(sc),
                target_table=str(best.target_table),
                target_column=str(best.target_column),
                confidence=float(best.confidence),
                margin=float(best.confidence) - second,
                model_version=model.version,
                features=dict(zip(FEATURES, x, strict=True)),
                contributions=model.contributions(x),
                alternates=[
                    Candidate(str(r.target_table), str(r.target_column), float(r.confidence))
                    for r in g.iloc[1 : 1 + settings.alternates].itertuples()
                ],
            )
        )
    return out


def feature_matrix(pairs: pd.DataFrame) -> np.ndarray:
    return pairs[list(FEATURES)].to_numpy(dtype=float)
