"""DQService: the platform's adapter around the ``edaip_dq`` package.

Assessment is read-only. Cleaning only produces *proposals*: each group of cell changes (same
column, same rule) and each group of row removals becomes one review item at gate G5, with
the affected rows attached. Nothing is applied here; a later CleaningService applies approved
items to make a new Silver version.
"""

from __future__ import annotations

import uuid
from typing import Any

import pandas as pd

import edaip_dq
from app.core.config_store import Lookup
from app.services.review import Proposal

PROPOSER = "rule:edaip_dq"
GATE = "G5"


def settings(lookup: Lookup) -> edaip_dq.DQSettings:
    """DQ settings for one client, read through a config lookup (``ConfigStore.lookup(client_id)``)."""
    return edaip_dq.DQSettings.from_lookup(lookup)


def assess(
    df: pd.DataFrame,
    assessment_rules: dict[str, str] | None = None,
    *,
    settings: edaip_dq.DQSettings,
) -> dict[str, Any]:
    """Quality report for a table (counts per dimension and column). The input is not modified."""
    return edaip_dq.assess(df, assessment_rules, settings=settings)


def propose_cleaning(
    df: pd.DataFrame,
    cleaning_rules: dict[str, str] | None = None,
    *,
    settings: edaip_dq.DQSettings,
    dedup_method: edaip_dq.api.DedupMethod = "keep-first",
) -> edaip_dq.CleaningProposal:
    return edaip_dq.propose_cleaning(df, cleaning_rules, settings=settings, dedup_method=dedup_method)


def _value(v: Any) -> str | None:
    return None if v is None or (not isinstance(v, str) and pd.isna(v)) else str(v)


def review_proposals(
    proposal: edaip_dq.CleaningProposal,
    *,
    max_rows: int | None = None,
    dataset_id: uuid.UUID | None = None,
    dataset_version_id: uuid.UUID | None = None,
) -> list[Proposal]:
    """Turn a cleaning proposal into review-queue proposals (one per column+rule, one per drop reason).

    Cell changes are low risk; removing rows is high risk, so a reviewer must see the rows and
    give a reason. Rule-based proposals carry no confidence score and are never auto-approved.
    """
    mode = proposal.summary.get("mode", "default")
    items: list[Proposal] = []

    changes = proposal.changes
    if len(changes):
        for (column, rule), group in changes.groupby(["column", "rule"], sort=True):
            shown = group if max_rows is None else group.head(max_rows)
            rows = [
                {
                    "row": int(r.source_row),
                    "column": str(column),
                    "before": _value(r.original_value),
                    "after": _value(r.proposed_value),
                }
                for r in shown.itertuples(index=False)
            ]
            n = len(group)
            items.append(
                Proposal(
                    gate=GATE,
                    stage="cleaning",
                    kind="cleaning.cell_changes",
                    title=f"{rule or 'Custom rule'}: column '{column}'",
                    summary=f"{n} value(s) would change ({mode} rules).",
                    payload={"column": str(column), "rule": str(rule), "mode": mode},
                    affected_rows=rows,
                    affected_row_count=n,
                    risk="low",
                    proposed_by=PROPOSER,
                    dataset_id=dataset_id,
                    dataset_version_id=dataset_version_id,
                )
            )

    dropped = proposal.dropped
    if len(dropped):
        for reason, group in dropped.groupby("reason", sort=True):
            shown = group if max_rows is None else group.head(max_rows)
            n = len(group)
            items.append(
                Proposal(
                    gate=GATE,
                    stage="cleaning",
                    kind="cleaning.row_drops",
                    title=f"Remove {n} row(s): {reason}",
                    summary="Removing rows is high-risk: check the rows and give a reason.",
                    payload={"reason": str(reason), "dedup_method": proposal.summary.get("dedup_method")},
                    affected_rows=[
                        {"row": int(r.source_row), "reason": str(reason)} for r in shown.itertuples()
                    ],
                    affected_row_count=n,
                    risk="high",
                    proposed_by=PROPOSER,
                    dataset_id=dataset_id,
                    dataset_version_id=dataset_version_id,
                )
            )
    return items
