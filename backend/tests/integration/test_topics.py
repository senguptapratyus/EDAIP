"""Stage 1 with the database: G1 is always a person's decision, and nothing runs before it."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.core.config_files import get_config
from app.models import AuditEvent, ReviewItem, Source
from app.services import review, topics


@pytest.fixture()
def config(db_url):
    return get_config()


def _topic(session, config, text="Electric vehicle sales in India"):
    t = topics.create_topic(session, text, "tester", config, chat=None)
    session.commit()
    return t


def test_topic_creates_pending_g1_with_licences(session, config):
    t = _topic(session, config)
    item = session.get(ReviewItem, t.review_item_id)
    assert (item.gate, item.status, item.kind) == ("G1", "pending", "topic.sources")
    assert not t.llm_used
    srcs = item.payload["sources"]
    assert [s["connector"] for s in srcs] == ["worldbank"]
    assert srcs[0]["licence"] == "CC BY 4.0"


def test_g1_is_never_auto_approved_even_with_a_threshold(session, config):
    # 0.99: review_item.confidence must be < 1 (migration 0004), so this is the highest allowed
    item = review.create(
        session,
        review.Proposal(gate="G1", stage="discover", kind="x", title="x", proposed_by="t", confidence=0.99),
        config,
        auto_approve_threshold=0.0,
        auto_rule="test",
    )
    assert item.status == "pending"
    session.rollback()


def test_no_collection_before_g1_approval(session, config):
    t = _topic(session, config)
    src = session.scalars(select(Source).where(Source.topic_request_id == t.id)).one()
    with pytest.raises(review.NotApprovedError):
        topics.require_source_approved(session, src.id)


def test_approval_releases_the_sources(session, config):
    t = _topic(session, config)
    item = review.decide(session, t.review_item_id, "approve", "reviewer", None, config)
    topics.apply_g1_decision(session, item, "reviewer")
    session.commit()
    src = session.scalars(select(Source).where(Source.topic_request_id == t.id)).one()
    assert topics.require_source_approved(session, src.id).approval_status == "approved"


def test_rejection_changes_nothing_and_is_audited(session, config):
    t = _topic(session, config)
    item = review.decide(session, t.review_item_id, "reject", "reviewer", "not relevant", config)
    topics.apply_g1_decision(session, item, "reviewer")
    session.commit()
    src = session.scalars(select(Source).where(Source.topic_request_id == t.id)).one()
    assert src.approval_status == "rejected"
    with pytest.raises(review.NotApprovedError):
        topics.require_source_approved(session, src.id)
    actions = set(
        session.scalars(select(AuditEvent.action).where(AuditEvent.entity_id.in_([str(item.id), str(t.id)])))
    )
    assert {"review.rejected", "topic.sources_rejected"} <= actions


def test_editing_a_source_supersedes_the_g1_item(session, config):
    t = _topic(session, config)
    old_item_id = t.review_item_id
    src = session.scalars(select(Source).where(Source.topic_request_id == t.id)).one()
    new_item = topics.edit_source(session, src.id, "tester", config, search_terms=["ev registrations"])
    session.commit()
    assert session.get(ReviewItem, old_item_id).status == "superseded"
    assert new_item.status == "pending" and new_item.id != old_item_id
    assert new_item.payload["sources"][0]["params"]["search_terms"] == ["ev registrations"]
    # The old item can no longer be approved.
    with pytest.raises(review.ReviewConflictError):
        review.decide(session, old_item_id, "approve", "reviewer", None, config)
    session.rollback()


def test_reviewer_can_narrow_countries_and_years_before_approval(session, config):
    t = _topic(session, config)
    src = session.scalars(select(Source).where(Source.topic_request_id == t.id)).one()
    assert src.params["countries"] == "all" and src.params["date"] == "2000:2025"
    new_item = topics.edit_source(session, src.id, "tester", config, countries="ind;bgd", date="2010:2020")
    session.commit()
    params = new_item.payload["sources"][0]["params"]
    assert (params["countries"], params["date"]) == ("IND;BGD", "2010:2020")
    with pytest.raises(topics.TopicError, match="ISO codes"):
        topics.edit_source(session, src.id, "tester", config, countries="India")
    session.rollback()


def test_removed_source_is_left_out_of_the_new_proposal(session, config):
    t = _topic(session, config)
    src = session.scalars(select(Source).where(Source.topic_request_id == t.id)).one()
    new_item = topics.edit_source(session, src.id, "tester", config, remove=True)
    session.commit()
    assert new_item.payload["sources"] == []
