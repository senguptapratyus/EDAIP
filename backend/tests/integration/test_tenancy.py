"""Per-client storage on the local backend: provisioning, schema-on-first-use, isolation,
run_id lineage, append-only audit per client (plan sections 4 and 6)."""

from __future__ import annotations

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError

import edaip_synth as synth
from app.core.config_store import SeedLookup
from app.models.control import TenantSchema, TenantSecret
from app.services import review
from app.tenancy import phases
from app.tenancy.backends import LocalBackend
from app.tenancy.service import drop, provision, schemas, start_run

GET = SeedLookup()


@pytest.fixture(scope="module")
def backend(db_url):
    return LocalBackend(db_url, prefix=f"{make_url(db_url).database}_t_")


@pytest.fixture()
def tenants(control_session, backend):
    hs = [provision(control_session, slug, slug.title(), backend) for slug in ("acme-test", "globex-test")]
    control_session.commit()
    yield hs
    for h in hs:
        drop(control_session, h, backend)
    control_session.commit()


def _tables(seed=synth.TEST_SEEDS["clean"]):
    p = synth.schema_pair(seed, "clean", rows=60)
    return dict(list(p.source.items())[:2])


def test_provisioning_is_idempotent_and_the_uri_is_encrypted(control_session, backend, tenants, db_url):
    a, _ = tenants
    again = provision(control_session, "acme-test", "Acme", backend)
    assert again.client_id == a.client_id
    secret = control_session.get(TenantSecret, a.client_id)
    password = make_url(db_url).password or ""
    assert password and password not in secret.connection_uri_encrypted
    assert schemas(a) == {"governance"}


def test_schemas_appear_on_first_use_only(control_session, tenants):
    a, _ = tenants
    run = start_run(a, "crm")
    raw = phases.ingest(control_session, a, run, "crm", _tables())
    assert schemas(a) == {"governance", "ingestion"}
    run2 = start_run(a, "crm")
    phases.ingest(control_session, a, run2, "crm", _tables(synth.TEST_SEEDS["clean_batch2"]))
    assert schemas(a) == {"governance", "ingestion"}  # re-running creates nothing

    phases.assess(control_session, a, run, raw, GET)
    assert "quality" in schemas(a)
    items = phases.propose_cleaning(a, run, raw[0], GET)
    assert phases.apply_cleaning(control_session, a, run, raw[0], items, GET) is None
    assert "cleaning" not in schemas(a)  # nothing approved yet -> no Silver schema

    config = phases.platform_config(GET)
    with a.session() as s, s.begin():
        first = next(i for i in items if s.get(review.ReviewItem, i).risk == "low")
        review.decide(s, first, "approve", "user:test", None, config)
    name = phases.apply_cleaning(control_session, a, run, raw[0], items, GET)
    assert name and "cleaning" in schemas(a)

    control_session.commit()
    order = [
        r.schema_name
        for r in control_session.query(TenantSchema)
        .filter_by(client_id=a.client_id)
        .order_by(TenantSchema.seq)
    ]
    assert order == ["governance", "ingestion", "quality", "cleaning"]


def test_clients_are_isolated(control_session, tenants):
    a, b = tenants
    run = start_run(a, "crm")
    phases.ingest(control_session, a, run, "crm", _tables())
    with a.engine.connect() as ca, b.engine.connect() as cb:
        assert (
            ca.execute(text("select current_database()")).scalar()
            != cb.execute(text("select current_database()")).scalar()
        )
        assert (
            cb.execute(
                text("select count(*) from information_schema.tables where table_schema='ingestion'")
            ).scalar()
            == 0
        )
        assert cb.execute(text("select count(*) from governance.run")).scalar() == 0


def test_every_row_traces_to_an_ingestion_run(control_session, tenants):
    a, _ = tenants
    run = start_run(a, "crm")
    raw = phases.ingest(control_session, a, run, "crm", _tables())
    phases.assess(control_session, a, run, raw, GET)
    with a.engine.connect() as c:
        cols = c.execute(
            text(
                "select table_schema, table_name from information_schema.columns "
                "where column_name = 'run_id' and table_schema in "
                "('ingestion', 'quality', 'cleaning', 'mapping', 'warehouse', 'reporting')"
            )
        ).all()
        assert cols
        for schema, table in cols:
            orphans = c.execute(
                text(
                    f'select count(*) from "{schema}"."{table}" t where t.run_id is not null and not exists '
                    "(select 1 from ingestion.runs r where r.run_id = t.run_id)"
                )
            ).scalar()
            assert orphans == 0, (schema, table)
        n_items = c.execute(
            text("select count(*) from governance.review_item where run_id = :r"), {"r": run}
        ).scalar()
        assert n_items > 0


def test_bronze_and_audit_are_append_only_per_client(control_session, tenants):
    a, b = tenants
    run = start_run(a, "crm")
    raw = phases.ingest(control_session, a, run, "crm", _tables())
    phases.assess(control_session, a, run, raw, GET)
    for h, stmt in (
        (a, f"UPDATE ingestion.{raw[0]} SET row_no = 0"),
        (a, "DELETE FROM governance.audit_event"),
        (b, "TRUNCATE governance.audit_event"),
    ):
        with h.engine.connect() as c, pytest.raises(DBAPIError):
            c.execute(text(stmt))


def test_mappings_need_an_ingested_run(control_session, tenants):
    a, _ = tenants
    p = synth.schema_pair(synth.TEST_SEEDS["clean"], "clean", rows=30)
    with pytest.raises(ValueError, match="no ingestion record"):
        phases.propose_mappings(control_session, a, start_run(a, "crm"), p.source, p.target, GET)
