"""DQService: the platform's adapter around the ``edaip_dq`` package.

Assessment is read-only and includes the quality score (plan section 3.2). Profiling proposes
inferred rules as G4 review items that are never auto-approved (section 3.3).

Cleaning only produces *proposals*: each group of cell changes (same column, same rule) and each
group of row removals becomes one review item at gate G5, with the affected rows attached.
Nothing is applied here; a later CleaningService applies approved items to make a new Silver
version. Cell changes carry a confidence learned from the client's own decisions (section 3.4).
"""

from __future__ import annotations

import uuid
from typing import Any

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import edaip_dq
from app.core.config_files import PlatformConfig
from app.core.config_store import Lookup
from app.models.review import ReviewItem
from app.services import review
from app.services.review import Proposal
from edaip_mapping.confidence import finalise

PROPOSER = "rule:edaip_dq"
INFER_PROPOSER = "rule:edaip_dq.infer"
GATE = "G5"
RULE_GATE = "G4"
RULE_KIND = "quality.rule.inferred"
CELL_KIND = "cleaning.cell_changes"
AUTO_RULE = "quality.cleaning.auto_approve"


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


# ----------------------------------------------------------------------------- inferred rules (G4)

_RULE_TEXT = {
    "not_null": "must not be empty",
    "unique": "must be unique",
    "type": "must be a valid {type}",
    "range": "must be between {min:g} and {max:g}",
    "allowed_values": "must be one of the observed values",
    "pattern": "must have the shape {shape}",
}


def infer_rules(df: pd.DataFrame, report: dict[str, Any], *, settings: edaip_dq.DQSettings):
    return edaip_dq.infer_rules(df, report, settings=settings)


def rule_proposals(
    candidates: list[edaip_dq.RuleCandidate],
    *,
    rejected_keys: set[str] | frozenset[str] = frozenset(),
    dataset_id: uuid.UUID | None = None,
    dataset_version_id: uuid.UUID | None = None,
) -> list[Proposal]:
    """One G4 review item per candidate. Candidates rejected before (same column, kind and params)
    are not proposed again. No confidence is attached and the kind is never auto-approved."""
    items: list[Proposal] = []
    for c in candidates:
        if c.key in rejected_keys:
            continue
        text = _RULE_TEXT[c.kind].format(**c.params)
        items.append(
            Proposal(
                gate=RULE_GATE,
                stage="quality",
                kind=RULE_KIND,
                title=f"Inferred rule: '{c.column}' {text}",
                summary=f"{c.conforming_share:.1%} of current values already conform.",
                payload={
                    "column": c.column,
                    "rule_kind": c.kind,
                    "params": c.params,
                    "key": c.key,
                    "conforming_share": round(c.conforming_share, 6),
                    "evidence": c.evidence,
                    "origin": "inferred",
                },
                risk="low",
                proposed_by=INFER_PROPOSER,
                dataset_id=dataset_id,
                dataset_version_id=dataset_version_id,
            )
        )
    return items


def rejected_rule_keys(session: Session) -> set[str]:
    rows = session.scalars(
        select(ReviewItem.payload["key"].astext).where(
            ReviewItem.kind == RULE_KIND, ReviewItem.status == "rejected"
        )
    )
    return {k for k in rows if k}


# ----------------------------------------------------------------------------- cleaning confidence (D5)


def cleaning_confidence(accepted: int, decided: int, prior: tuple[float, float], ceiling: float) -> float:
    """Posterior mean of the client's acceptance rate for one rule, Beta(prior) + Binomial,
    through the ceiling: (a + accepted) / (a + b + decided)."""
    a, b = float(prior[0]), float(prior[1])
    if a <= 0 or b <= 0:
        raise ValueError("quality.cleaning.acceptance_prior must be two positive numbers")
    if not 0 <= accepted <= decided:
        raise ValueError("accepted must be between 0 and decided")
    return finalise((a + accepted) / (a + b + decided), ceiling)


def acceptance_counts(session: Session, rule: str) -> tuple[int, int]:
    """(approved, decided) by people for this cleaning rule. Rule-approved items don't count, so a
    rule can never vote for itself."""
    rows = session.execute(
        select(ReviewItem.status, func.count())
        .where(
            ReviewItem.kind == CELL_KIND,
            ReviewItem.payload["rule"].astext == rule,
            ReviewItem.status.in_(("approved", "rejected")),
        )
        .group_by(ReviewItem.status)
    ).all()
    counts = {status: int(n) for status, n in rows}
    return counts.get("approved", 0), counts.get("approved", 0) + counts.get("rejected", 0)


def queue_cleaning(
    session: Session, proposals: list[Proposal], config: PlatformConfig, get: Lookup
) -> list[ReviewItem]:
    """Queue cleaning proposals. Cell changes get the learned confidence and may be auto-approved
    only with enough history (D5); row removals are high risk and always go to a person."""
    prior = tuple(get("quality.cleaning.acceptance_prior"))
    ceiling = float(get("quality.cleaning.confidence_ceiling"))
    threshold = float(get("quality.cleaning.auto_approve"))
    min_decisions = int(get("quality.cleaning.min_decisions"))
    items = []
    for p in proposals:
        eligible = False
        if p.kind == CELL_KIND:
            accepted, decided = acceptance_counts(session, str(p.payload.get("rule")))
            p.confidence = cleaning_confidence(accepted, decided, (prior[0], prior[1]), ceiling)
            p.payload = {**p.payload, "history": {"accepted": accepted, "decided": decided}}
            eligible = decided >= min_decisions
        items.append(
            review.create(
                session,
                p,
                config,
                auto_approve_threshold=threshold if eligible else None,
                auto_rule=AUTO_RULE,
            )
        )
    return items
