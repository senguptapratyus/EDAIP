from datetime import UTC, datetime, timedelta, timezone

import pytest

from app.services.audit import GENESIS_HASH, compute_hash
from app.services.review import ReasonRequiredError, ReviewConflictError, check_decision


@pytest.mark.parametrize("decision", ["approve", "reject"])
def test_low_risk_pending_item_can_be_decided_without_reason(decision):
    check_decision("pending", "low", decision, None, 10)


@pytest.mark.parametrize("decision", ["approve", "reject"])
@pytest.mark.parametrize("reason", [None, "", "   ", "too short"])
def test_high_risk_needs_typed_reason(decision, reason):
    with pytest.raises(ReasonRequiredError):
        check_decision("pending", "high", decision, reason, 10)


def test_high_risk_with_reason_is_allowed():
    check_decision("pending", "high", "approve", "Checked the 2 rows against the source file.", 10)


@pytest.mark.parametrize("status", ["approved", "rejected", "auto_approved", "superseded"])
def test_only_pending_items_can_be_decided(status):
    with pytest.raises(ReviewConflictError):
        check_decision(status, "low", "approve", "a long enough reason", 10)


def _hash(**overrides):
    base = dict(
        prev_hash=GENESIS_HASH,
        occurred_at=datetime(2026, 12, 8, 10, 0, tzinfo=UTC),
        actor="ana",
        action="review.approved",
        entity_type="review_item",
        entity_id="1",
        details={"b": 1, "a": [1, 2]},
    )
    base.update(overrides)
    return compute_hash(**base)


def test_audit_hash_is_deterministic_and_order_independent():
    assert _hash() == _hash(details={"a": [1, 2], "b": 1})


def test_audit_hash_changes_with_any_field():
    assert _hash() != _hash(actor="bob")
    assert _hash() != _hash(details={"b": 2, "a": [1, 2]})
    assert _hash() != _hash(prev_hash="f" * 64)


def test_audit_hash_is_timezone_independent():
    ist = timezone(timedelta(hours=5, minutes=30))
    same_instant = datetime(2026, 12, 8, 15, 30, tzinfo=ist)
    assert _hash() == _hash(occurred_at=same_instant)
