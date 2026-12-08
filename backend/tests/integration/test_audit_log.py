from itertools import pairwise

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.services import audit


def _append(session, n=3):
    for i in range(n):
        audit.append(
            session,
            actor="tester",
            action="test.event",
            entity_type="test",
            entity_id=str(i),
            details={"i": i, "password": "hunter2", "note": "dsn postgresql://u:pw123@h/db"},
        )
    session.commit()


def test_append_redacts_secrets_and_chains(session):
    _append(session)
    rows = session.execute(text("SELECT details, prev_hash, hash FROM audit_event ORDER BY id")).all()
    assert len(rows) >= 3
    for details, _prev, _hash in rows:
        assert details.get("password") == "***"
        assert "pw123" not in str(details)
    for (_, _, prev_row_hash), (_, prev_hash, _) in pairwise(rows):
        assert prev_hash == prev_row_hash
    assert audit.verify_chain(session).ok


@pytest.mark.parametrize(
    "statement",
    ["UPDATE audit_event SET actor = 'mallory'", "DELETE FROM audit_event", "TRUNCATE audit_event"],
)
def test_database_refuses_to_change_audit_rows(session, statement):
    _append(session, 1)
    with pytest.raises(DBAPIError, match="append-only"):
        session.execute(text(statement))
        session.commit()
    session.rollback()


def test_verify_detects_tampering(session):
    _append(session, 2)
    # Simulate an attacker with owner rights who bypasses the trigger.
    session.execute(text("ALTER TABLE audit_event DISABLE TRIGGER audit_event_no_update_delete"))
    last_id = session.execute(text("SELECT max(id) FROM audit_event")).scalar()
    session.execute(text("UPDATE audit_event SET actor = 'mallory' WHERE id = :i"), {"i": last_id})
    session.execute(text("ALTER TABLE audit_event ENABLE TRIGGER audit_event_no_update_delete"))
    session.commit()
    result = audit.verify_chain(session)
    assert not result.ok
    assert result.first_bad_id == last_id
    # Restore so later tests start from a valid chain.
    session.execute(text("ALTER TABLE audit_event DISABLE TRIGGER audit_event_no_update_delete"))
    session.execute(text("UPDATE audit_event SET actor = 'tester' WHERE id = :i"), {"i": last_id})
    session.execute(text("ALTER TABLE audit_event ENABLE TRIGGER audit_event_no_update_delete"))
    session.commit()
    assert audit.verify_chain(session).ok
