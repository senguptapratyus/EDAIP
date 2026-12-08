"""Inferred rules are never auto-approved; cleaning is auto-approved only with enough human history."""

import uuid
from dataclasses import replace

from app.core.config_files import get_config
from app.core.config_store import SeedLookup
from app.services import dq, review
from app.services.review import Proposal


def _cell_change(rule: str) -> Proposal:
    return Proposal(
        gate="G5",
        stage="cleaning",
        kind=dq.CELL_KIND,
        title=f"{rule}: col",
        proposed_by="test",
        payload={"column": "col", "rule": rule},
        affected_row_count=3,
    )


def test_inferred_rule_is_never_auto_approved_even_with_full_confidence(session):
    config = get_config()
    p = Proposal(
        gate="G4",
        stage="quality",
        kind=dq.RULE_KIND,
        title="Inferred rule",
        proposed_by="test",
        confidence=0.96,
        payload={"key": "k"},
    )
    item = review.create(session, p, config, auto_approve_threshold=0.0, auto_rule="test")
    assert item.status == "pending"


def test_cleaning_auto_approval_needs_enough_human_decisions(session):
    config = get_config()
    get = SeedLookup()
    rule = f"Trim spaces {uuid.uuid4().hex[:6]}"
    min_decisions = get("quality.cleaning.min_decisions")

    first = dq.queue_cleaning(session, [_cell_change(rule)], config, get)[0]
    assert first.status == "pending" and first.confidence == 0.5  # no history -> prior mean

    for _ in range(min_decisions):
        item = dq.queue_cleaning(session, [_cell_change(rule)], config, get)[0]
        if item.status == "pending":
            review.decide(session, item.id, "approve", "user:test", None, config)
    session.flush()
    # The very first item is still pending and does not count.
    nxt = dq.queue_cleaning(session, [_cell_change(rule)], config, get)[0]
    accepted, decided = nxt.payload["history"]["accepted"], nxt.payload["history"]["decided"]
    assert decided >= min_decisions and accepted == decided
    assert nxt.confidence < 1.0
    assert nxt.status == "auto_approved" and nxt.decided_by == f"rule:{dq.AUTO_RULE}"


def test_row_drops_are_never_auto_approved(session):
    config = get_config()
    get = SeedLookup()
    p = Proposal(
        gate="G5",
        stage="cleaning",
        kind="cleaning.row_drops",
        title="Remove rows",
        proposed_by="t",
        risk="high",
        payload={"reason": "dup"},
    )
    item = dq.queue_cleaning(session, [replace(p)], config, get)[0]
    assert item.status == "pending" and item.confidence is None
