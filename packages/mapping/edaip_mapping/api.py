"""Public API of the mapping package: score candidate column mappings and turn them into proposals.

The scoring is IMAP-clean's ``score_candidates`` (copied in ``edaip_mapping.vendored``, see
docs/PROVENANCE.md), called the same way as IMAP's dashboard upload path. Nothing here decides
anything: proposals carry a confidence and the platform routes them through review.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

from .model_store import default_model
from .vendored.csv_typing import frames_from_csv_text, read_csv_as_text
from .vendored.mapping_service import score_candidates


@dataclass(frozen=True)
class MappingSettings:
    """Defaults are IMAP's dashboard settings; the platform passes the registry values (mapping.v1.*)."""

    top_k: int = 10
    weights: Mapping[str, float] = field(default_factory=lambda: {"ml": 0.6, "name": 0.25, "table": 0.15})
    name_only_cap: float = 0.6
    max_rows: int = 1000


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
    confidence: float
    """IMAP's match_score (0..1). Name-only matches are capped at ``name_only_cap``."""
    breakdown: dict[str, float | None]
    evidence: str
    alternates: list[Candidate]


def read_tables(paths: list[str | Path]) -> dict[str, pd.DataFrame]:
    """Read CSV files as text (table name = file stem), exactly as IMAP does."""
    return {Path(p).stem: read_csv_as_text(Path(p)) for p in paths}


def score(
    source: Mapping[str, pd.DataFrame],
    target: Mapping[str, pd.DataFrame],
    settings: MappingSettings | None = None,
    payload: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """Every scored (source column, target column) candidate, ranked per source column.

    ``source`` / ``target`` are text tables (as read by :func:`read_tables`); they are typed the
    way IMAP types uploads. Inputs are not modified.
    """
    s = settings or MappingSettings()
    overlap = set(source) & set(target)
    if overlap:
        raise ValueError(f"source and target share table names: {sorted(overlap)[:5]}")
    src_full, src_ddl = frames_from_csv_text({k: v.copy() for k, v in source.items()})
    tgt_full, tgt_ddl = frames_from_csv_text({k: v.copy() for k, v in target.items()})
    return score_candidates(
        {k: v.head(s.max_rows) for k, v in src_full.items()},
        {k: v.head(s.max_rows) for k, v in tgt_full.items()},
        {**src_ddl, **tgt_ddl},
        payload if payload is not None else default_model(),
        s.top_k,
        dict(s.weights),
        s.name_only_cap,
    )


def _float(v: Any) -> float | None:
    return None if v is None or pd.isna(v) else float(v)


def proposals(candidates: pd.DataFrame, alternates: int = 3) -> list[MappingProposal]:
    """One proposal per source column: the rank-1 target plus up to ``alternates`` runners-up."""
    out: list[MappingProposal] = []
    for (s_tbl, s_col), group in candidates.groupby(["source_table", "source_column"], sort=True):
        ranked = group.sort_values("rank")
        best = ranked.iloc[0]
        out.append(
            MappingProposal(
                source_table=str(s_tbl),
                source_column=str(s_col),
                target_table=str(best["target_table"]),
                target_column=str(best["predicted_target_column"]),
                confidence=float(best["match_score"]),
                breakdown={
                    "ml": _float(best["ml_score"]),
                    "name": _float(best["name_score"]),
                    "table": _float(best["table_name_score"]),
                },
                evidence=str(best["evidence"]),
                alternates=[
                    Candidate(
                        str(r["target_table"]), str(r["predicted_target_column"]), float(r["match_score"])
                    )
                    for _, r in ranked.iloc[1 : 1 + alternates].iterrows()
                ],
            )
        )
    return out
