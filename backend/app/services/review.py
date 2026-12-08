"""Review queue: the only path by which a proposal becomes an approved action.

Rules enforced here:
* Proposals are created as `pending`, or `auto_approved` when a fixed threshold rule allows it.
* Only a pending item can be decided; a decision is final (reopen is a new proposal).
* High-risk items need a typed reason, for approve and reject alike.
* Appliers (cleaning, loading, ...) must call `require_approved` before acting, so a rejected
  or pending item can never be applied.
* Every creation and decision writes an audit event in the same transaction.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config_files import PlatformConfig
from app.models.review import ReviewItem
from app.services import audit

Decision = Literal["approve", "reject"]
APPROVED_STATUSES = frozenset({"approved", "auto_approved"})


class ReviewError(Exception):
    """Base class; `status_code` maps to the HTTP response."""

    status_code = 400


class ReviewNotFoundError(ReviewError):
    status_code = 404


class ReviewConflictError(ReviewError):
    status_code = 409


class ReasonRequiredError(ReviewError):
    status_code = 422


class NotApprovedError(ReviewError):
    status_code = 409


@dataclass
class Proposal:
    gate: str
    stage: str
    kind: str
    title: str
    proposed_by: str
    summary: str = ""
    payload: dict[str, Any] = field(default_factory=dict)
    affected_rows: list[Any] = field(default_factory=list)
    affected_row_count: int | None = None
    confidence: float | None = None
    risk: Literal["low", "high"] = "low"
    dataset_id: uuid.UUID | None = None
    dataset_version_id: uuid.UUID | None = None
    run_id: uuid.UUID | None = None


def check_decision(
    item_status: str, risk: str, decision: Decision, reason: str | None, min_chars: int
) -> None:
    """Pure decision rules, separated so they can be unit-tested without a database."""
    if item_status != "pending":
        raise ReviewConflictError(f"this item is already {item_status}; only pending items can be decided")
    if decision not in ("approve", "reject"):
        raise ReviewError("decision must be 'approve' or 'reject'")
    if risk == "high" and len((reason or "").strip()) < min_chars:
        raise ReasonRequiredError(f"high-risk items need a reason of at least {min_chars} characters")


def create(
    session: Session,
    proposal: Proposal,
    config: PlatformConfig,
    *,
    auto_approve_threshold: float | None = None,
    auto_rule: str | None = None,
    rule_check: tuple[bool, str] | None = None,
) -> ReviewItem:
    """Queue a proposal. A fixed rule may approve it (status auto_approved) when the gate allows rules
    (gates.yaml `auto_approve: rule`), the item is low risk, its kind is not listed in
    ``review.never_auto_approve``, and either the confidence meets `auto_approve_threshold` or
    `rule_check` is (True, reason) for a pass/fail rule such as G2's "checks within limits"."""
    gate = config.gate(proposal.gate)
    if gate is None:
        raise ReviewError(f"unknown gate {proposal.gate!r}")
    cap = config.thresholds.review.max_affected_rows_in_item
    by_threshold = (
        auto_approve_threshold is not None
        and proposal.confidence is not None
        and proposal.confidence >= auto_approve_threshold
    )
    by_check = rule_check is not None and rule_check[0]
    auto = (
        gate.auto_approve == "rule"  # plan section 7: G1, G7, G9 always need a person
        and proposal.risk == "low"
        and proposal.kind not in config.thresholds.review.never_auto_approve
        and (by_threshold or by_check)
    )
    item = ReviewItem(
        gate=proposal.gate,
        stage=proposal.stage,
        kind=proposal.kind,
        title=proposal.title,
        summary=proposal.summary,
        payload=proposal.payload,
        affected_rows=proposal.affected_rows[:cap],
        affected_row_count=(
            proposal.affected_row_count
            if proposal.affected_row_count is not None
            else len(proposal.affected_rows)
        ),
        confidence=proposal.confidence,
        risk=proposal.risk,
        status="auto_approved" if auto else "pending",
        proposed_by=proposal.proposed_by,
        dataset_id=proposal.dataset_id,
        dataset_version_id=proposal.dataset_version_id,
        run_id=proposal.run_id,
    )
    if auto:
        item.decided_by = f"rule:{auto_rule or 'threshold'}"
        item.decided_at = datetime.now(UTC)
        if by_threshold:
            item.decision_reason = (
                f"confidence {proposal.confidence:.4f} >= threshold {auto_approve_threshold:.2f}"
            )
        else:
            item.decision_reason = rule_check[1] if rule_check else "rule passed"
    session.add(item)
    session.flush()
    audit.append(
        session,
        actor=proposal.proposed_by,
        action="review.proposed",
        entity_type="review_item",
        entity_id=str(item.id),
        details={
            "gate": item.gate,
            "kind": item.kind,
            "title": item.title,
            "confidence": item.confidence,
            "risk": item.risk,
            "run_id": str(item.run_id) if item.run_id else None,
        },
    )
    if auto:
        audit.append(
            session,
            actor=item.decided_by or "rule",
            action="review.auto_approved",
            entity_type="review_item",
            entity_id=str(item.id),
            details={"gate": item.gate, "reason": item.decision_reason},
        )
    return item


def decide(
    session: Session,
    item_id: uuid.UUID,
    decision: Decision,
    reviewer: str,
    reason: str | None,
    config: PlatformConfig,
) -> ReviewItem:
    item = session.get(ReviewItem, item_id, with_for_update=True)
    if item is None:
        raise ReviewNotFoundError("review item not found")
    check_decision(
        item.status, item.risk, decision, reason, config.thresholds.review.high_risk_reason_min_chars
    )
    item.status = "approved" if decision == "approve" else "rejected"
    item.decided_by = reviewer
    item.decision_reason = (reason or "").strip() or None
    item.decided_at = datetime.now(UTC)
    audit.append(
        session,
        actor=reviewer,
        action=f"review.{item.status}",
        entity_type="review_item",
        entity_id=str(item.id),
        details={
            "gate": item.gate,
            "kind": item.kind,
            "title": item.title,
            "risk": item.risk,
            "reason": item.decision_reason,
        },
    )
    return item


def require_approved(session: Session, item_id: uuid.UUID) -> ReviewItem:
    """Guard for every service that applies a change. Raises unless the item was approved."""
    item = session.get(ReviewItem, item_id)
    if item is None:
        raise ReviewNotFoundError("review item not found")
    if item.status not in APPROVED_STATUSES:
        raise NotApprovedError(f"review item is {item.status}; only approved items can be applied")
    return item


def list_items(
    session: Session,
    *,
    status: str | None = None,
    gate: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[ReviewItem], int]:
    query = select(ReviewItem)
    count = select(func.count()).select_from(ReviewItem)
    if status:
        query = query.where(ReviewItem.status == status)
        count = count.where(ReviewItem.status == status)
    if gate:
        query = query.where(ReviewItem.gate == gate)
        count = count.where(ReviewItem.gate == gate)
    items = session.scalars(query.order_by(ReviewItem.created_at.desc()).limit(limit).offset(offset)).all()
    return list(items), int(session.scalar(count) or 0)


def summary(session: Session) -> dict[str, Any]:
    status_rows = session.execute(select(ReviewItem.status, func.count()).group_by(ReviewItem.status)).all()
    by_status: dict[str, int] = {str(s): int(n) for s, n in status_rows}
    gate_rows = session.execute(
        select(ReviewItem.gate, func.count()).where(ReviewItem.status == "pending").group_by(ReviewItem.gate)
    ).all()
    pending_by_gate: dict[str, int] = {str(g): int(n) for g, n in gate_rows}
    return {
        "by_status": by_status,
        "pending_by_gate": pending_by_gate,
        "pending": by_status.get("pending", 0),
    }
