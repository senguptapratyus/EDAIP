"""Mapping proposals go through the shared review queue with the YAML threshold rule."""

import edaip_mapping
from app.core.config_files import get_config
from app.core.settings import REPO_ROOT
from app.services import audit, mapping

FIXTURES = REPO_ROOT / "tests" / "fixtures" / "mapping"


def _proposals(config):
    source = edaip_mapping.read_tables(sorted((FIXTURES / "source").glob("*.csv")))
    target = edaip_mapping.read_tables(sorted((FIXTURES / "target").glob("*.csv")))
    return mapping.propose(source, target, config)


def test_threshold_routes_mappings_and_everything_is_audited(session):
    base = get_config()
    # The fixture's best score is about 0.84, so use a lower threshold to exercise both routes.
    thresholds = base.thresholds.model_copy(
        update={"mapping": base.thresholds.mapping.model_copy(update={"auto_approve": 0.80})}
    )
    config = base.model_copy(update={"thresholds": thresholds})
    proposals = _proposals(config)
    items = mapping.queue(session, proposals, config)
    session.commit()

    auto = [i for i in items if i.status == "auto_approved"]
    pending = [i for i in items if i.status == "pending"]
    assert auto and pending and len(auto) + len(pending) == len(items)
    assert all((i.confidence or 0) >= 0.80 and i.decided_by == f"rule:{mapping.AUTO_RULE}" for i in auto)
    assert all((i.confidence or 0) < 0.80 and i.decided_by is None for i in pending)
    assert audit.verify_chain(session).ok


def test_with_the_real_threshold_nothing_in_the_fixture_is_auto_approved(session):
    config = get_config()
    items = mapping.queue(session, _proposals(config), config)
    session.commit()
    assert {i.status for i in items} == {"pending"}
