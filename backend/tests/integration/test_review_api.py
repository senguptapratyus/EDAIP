import uuid

import pytest

from app.core.config_files import get_config
from app.services import review


def _seed(client):
    r = client.post("/api/v1/dev/seed-demo")
    assert r.status_code == 200, r.text
    return {i["title"]: i for i in r.json()["items"]}


def _by_kind(items, kind, status="pending"):
    return next(i for i in items.values() if i["kind"] == kind and i["status"] == status)


def test_threshold_rule_auto_approves_only_at_or_above_threshold(client):
    items = _seed(client)
    mappings = [i for i in items.values() if i["kind"] == "mapping.column"]
    for m in mappings:
        expected = "auto_approved" if m["confidence"] >= 0.90 else "pending"
        assert m["status"] == expected, m
    auto = next(m for m in mappings if m["status"] == "auto_approved")
    assert auto["decided_by"] == "rule:thresholds.mapping.auto_approve"


def test_approve_low_risk_and_audit_records_reviewer(client):
    item = _by_kind(_seed(client), "cleaning.transform")
    r = client.post(f"/api/v1/reviews/{item['id']}/decision", json={"decision": "approve", "reviewer": "Ana"})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "approved" and r.json()["decided_by"] == "Ana"

    events = client.get("/api/v1/audit", params={"action": "review.approved"}).json()["items"]
    assert any(e["entity_id"] == item["id"] and e["actor"] == "Ana" for e in events)


def test_high_risk_requires_reason(client):
    item = _by_kind(_seed(client), "cleaning.drop_rows")
    assert item["risk"] == "high" and item["affected_rows"]
    r = client.post(f"/api/v1/reviews/{item['id']}/decision", json={"decision": "approve", "reviewer": "Ana"})
    assert r.status_code == 422
    r = client.post(
        f"/api/v1/reviews/{item['id']}/decision",
        json={"decision": "approve", "reviewer": "Ana", "reason": "Both rows are exact duplicates."},
    )
    assert r.status_code == 200, r.text


def test_decision_is_final(client):
    item = _by_kind(_seed(client), "source.accept")
    url = f"/api/v1/reviews/{item['id']}/decision"
    assert client.post(url, json={"decision": "reject", "reviewer": "Ana"}).status_code == 200
    assert client.post(url, json={"decision": "approve", "reviewer": "Bob"}).status_code == 409


def test_rejected_action_is_logged_and_cannot_be_applied(client, session):
    item = _by_kind(_seed(client), "ocr.field")
    r = client.post(
        f"/api/v1/reviews/{item['id']}/decision",
        json={"decision": "reject", "reviewer": "Ana", "reason": "Value is correct as read"},
    )
    assert r.status_code == 200 and r.json()["status"] == "rejected"

    events = client.get("/api/v1/audit", params={"action": "review.rejected"}).json()["items"]
    assert any(e["entity_id"] == item["id"] for e in events)

    with pytest.raises(review.NotApprovedError):
        review.require_approved(session, uuid.UUID(item["id"]))


def test_pending_item_cannot_be_applied(client, session):
    item = _by_kind(_seed(client), "warehouse.load")
    with pytest.raises(review.NotApprovedError):
        review.require_approved(session, uuid.UUID(item["id"]))


def test_list_filter_summary_and_chain(client):
    _seed(client)
    pending = client.get("/api/v1/reviews", params={"status": "pending", "gate": "G5"}).json()
    assert pending["total"] >= 1 and all(
        i["gate"] == "G5" and i["status"] == "pending" for i in pending["items"]
    )
    summary = client.get("/api/v1/reviews/summary").json()
    assert summary["pending"] >= 1 and summary["pending_by_gate"].get("G5", 0) >= 1
    assert client.get("/api/v1/reviews", params={"gate": "G11"}).status_code == 422
    assert client.get("/api/v1/audit/verify").json()["ok"] is True


def test_unknown_gate_is_rejected(session):
    with pytest.raises(review.ReviewError):
        review.create(
            session,
            review.Proposal(gate="G99", stage="x", kind="x", title="x", proposed_by="t"),
            get_config(),
        )


def test_system_info_never_exposes_the_key(client, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk_THIS_MUST_NOT_LEAK_123456")
    body = client.get("/api/v1/system/info").text
    assert "THIS_MUST_NOT_LEAK" not in body
    assert '"api_key_present":true' in body.replace(" ", "")
