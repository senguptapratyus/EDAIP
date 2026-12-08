"""Mapping proposals go through the shared review queue with the routing rule of plan section 2.5."""

import edaip_mapping
from app.core.config_files import get_config
from app.core.config_store import SeedLookup
from app.core.settings import REPO_ROOT
from app.services import audit, mapping

FIXTURES = REPO_ROOT / "tests" / "fixtures" / "mapping"


def _proposals(get):
    source = edaip_mapping.read_tables(sorted((FIXTURES / "source").glob("*.csv")))
    target = edaip_mapping.read_tables(sorted((FIXTURES / "target").glob("*.csv")))
    return mapping.propose(source, target, get)


def test_with_the_prior_model_nothing_is_auto_approved(session):
    get = SeedLookup()
    items = mapping.queue(session, _proposals(get), get_config(), get)
    session.commit()
    assert {i.status for i in items} == {"pending"}
    assert audit.verify_chain(session).ok


def test_evaluated_model_routes_by_the_clients_threshold_and_margin(session):
    get = SeedLookup({"mapping.auto_approve": 0.8})
    proposals = _proposals(get)
    items = mapping.queue(session, proposals, get_config(), get, model_evaluated=True)
    session.commit()
    min_margin = get("mapping.min_margin")
    for p, i in zip(proposals, items, strict=True):
        expected = (p.confidence or 0) >= 0.8 and p.payload["margin"] >= min_margin
        assert (i.status == "auto_approved") == expected, (p.title, p.confidence, p.payload["margin"])
    assert any(i.status == "auto_approved" for i in items) and any(i.status == "pending" for i in items)
    assert all(i.decided_by == f"rule:{mapping.AUTO_RULE}" for i in items if i.status == "auto_approved")
