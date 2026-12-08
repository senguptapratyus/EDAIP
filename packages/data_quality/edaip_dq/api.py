"""Public, read-only API of the data-quality package.

Both functions take a DataFrame and never modify it: they work on a deep copy and return new
objects. Nothing here writes files or touches a database; the platform stores the results.
The logic is the copied DQ_Validator code in ``edaip_dq.vendored`` (see docs/PROVENANCE.md).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import pandas as pd

from . import settings as _settings
from .score import quality_score
from .settings import DQSettings
from .vendored.assessment_first_pipeline import DQAssessmentFirst
from .vendored.llm_client import LLMClient

DedupMethod = Literal["keep-first", "keep-last", "remove-all"]


@dataclass(frozen=True)
class CleaningProposal:
    """What a cleaning run WOULD do. Nothing is applied until a reviewer approves it."""

    cleaned: pd.DataFrame
    """The table after the proposed changes (row order kept, index reset)."""
    changes: pd.DataFrame
    """One row per changed cell: source_row, column, original_value, proposed_value, rule."""
    dropped: pd.DataFrame
    """One row per removed row: source_row, reason."""
    summary: dict[str, Any] = field(default_factory=dict)


def load_table(path: str | Path) -> pd.DataFrame:
    """Read CSV/XLSX/XLS entirely as text, exactly as DQ_Validator does (leading zeros kept)."""
    return DQAssessmentFirst(data_path=str(path)).load_data()


def column_types(df: pd.DataFrame, *, settings: DQSettings) -> dict[str, str]:
    """Detected semantic type per column (email, phone, date, numeric, category, url, boolean, text)."""
    from .vendored.default_cleaning import detect_column_types

    with _settings.use(settings):
        return detect_column_types(df)


def _pipeline(df: pd.DataFrame, llm_client: LLMClient | None) -> DQAssessmentFirst:
    pipeline = DQAssessmentFirst(llm_client=llm_client)
    pipeline.df_original = df.copy(deep=True)
    pipeline.fast_mode = True  # per-column free-text LLM notes are advisory only; skipped
    return pipeline


def assess(
    df: pd.DataFrame,
    assessment_rules: dict[str, str] | None = None,
    *,
    settings: DQSettings,
    llm_client: LLMClient | None = None,
) -> dict[str, Any]:
    """Profile the table and count violations per dimension. Read-only.

    ``assessment_rules`` are plain-English ``{column: rule}``; without an LLM they are interpreted
    by fixed heuristics, and rules that can't be interpreted are reported as ``skipped``.
    """
    with _settings.use(settings):
        pipeline = _pipeline(df, llm_client)
        pipeline.load_and_interpret_rules(None)
        if assessment_rules:
            pipeline.assessment_rules = {
                str(k): str(v) for k, v in assessment_rules.items() if str(v).strip()
            }
        pipeline.profile_data()
        pipeline.detect_violations()
        report = pipeline.build_report()
    report["quality_score"] = quality_score(report, settings)
    return report


def propose_cleaning(
    df: pd.DataFrame,
    cleaning_rules: dict[str, str] | None = None,
    *,
    settings: DQSettings,
    dedup_method: DedupMethod = "keep-first",
    llm_client: LLMClient | None = None,
) -> CleaningProposal:
    """Propose cleaning: the custom rules if given, otherwise the 14 default rules; then dedup."""
    with _settings.use(settings):
        pipeline = _pipeline(df, llm_client)
        pipeline.load_and_interpret_rules(dict(cleaning_rules) if cleaning_rules else None)
        pipeline.profile_data()
        result = pipeline.propose_cleansing(dedup_method=dedup_method)
    return CleaningProposal(
        cleaned=result["cleaned"],
        changes=result["changes"],
        dropped=result["dropped"],
        summary=result["summary"],
    )
