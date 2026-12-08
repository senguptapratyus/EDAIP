"""Control plane: seeds synced and audited, overrides validated, ceiling enforced by the database."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.core.config_store import ConfigError, ConfigStore, load_seed, sync_defaults
from app.core.control_db import init_control_plane
from app.models.audit import AuditEvent
from app.models.control import ConfigDefault, Tenant


def _tenant(session, slug: str) -> uuid.UUID:
    t = Tenant(slug=slug, display_name=slug.title(), backend="local", database_name=f"edaip_{slug}")
    session.add(t)
    session.flush()
    return t.client_id


def test_seeds_are_loaded_and_resync_is_a_no_op(control_url, control_session):
    seeds = load_seed()
    stored = {r.key: r.value for r in control_session.scalars(select(ConfigDefault))}
    assert {k: e.value for k, e in seeds.items()} == stored
    assert init_control_plane(control_url) == []  # idempotent


def test_every_seed_write_was_audited(control_session):
    n = control_session.scalar(
        select(func.count()).select_from(AuditEvent).where(AuditEvent.action == "config.default_set")
    )
    assert n >= len(load_seed())


def test_changed_seed_bumps_version_and_is_audited(control_session):
    seeds = load_seed()
    key = "quality.detect.type_share"
    changed = {key: seeds[key].__class__(**{**seeds[key].__dict__, "value": 0.85})}
    assert sync_defaults(control_session, changed, actor="test") == [key]
    row = control_session.get(ConfigDefault, key)
    assert row.value == 0.85 and row.version == 2
    last = control_session.scalars(select(AuditEvent).order_by(AuditEvent.id.desc()).limit(1)).one()
    assert last.details["old"] == 0.8 and last.details["new"] == 0.85


def test_database_refuses_a_confidence_ceiling_of_one(control_session):
    control_session.add(
        ConfigDefault(
            key="test.confidence_ceiling",
            value=1.0,
            client_override="lower_only",
            reason="r",
            source="s",
            version=1,
        )
    )
    with pytest.raises(IntegrityError):
        control_session.flush()


def test_client_override_is_validated_scoped_and_audited(control_session):
    store = ConfigStore(control_session)
    a, b = _tenant(control_session, "acme-test"), _tenant(control_session, "globex-test")
    with pytest.raises(ConfigError):
        store.set_override(a, "mapping.auto_approve", 1.0, actor="u", reason="too high")
    with pytest.raises(ConfigError, match="reason"):
        store.set_override(a, "mapping.auto_approve", 0.95, actor="u", reason="")
    store.set_override(a, "mapping.auto_approve", 0.95, actor="user:test", reason="stricter for acme")
    assert store.get("mapping.auto_approve", a) == 0.95
    assert store.get("mapping.auto_approve", b) == 0.90
    assert store.get("mapping.auto_approve") == 0.90
    last = control_session.scalars(select(AuditEvent).order_by(AuditEvent.id.desc()).limit(1)).one()
    assert last.action == "config.client_override_set" and last.details["new"] == 0.95


def test_control_audit_log_is_append_only(control_session):
    with pytest.raises(DBAPIError):
        control_session.execute(text("UPDATE audit_event SET actor = 'x'"))
