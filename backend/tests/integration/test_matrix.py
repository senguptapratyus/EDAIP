"""The test matrix (docs/DQ_IMAP_PLAN.md section 6): two clients with different configs, three
datasets (Olist when downloaded, the clean-answer set, the ambiguous set), every phase.

Thresholds are read from each client's configuration inside the test; no number is baked in.
The measured numbers are written to ``data/reports/test_matrix.json`` (git-ignored), from which
``scripts/write_test_report.py`` renders docs/TEST_REPORT.md and docs/NEON_SCHEMA_MAP.md.

Routing is exercised twice per dataset:

* *as deployed*: the prior model is not evaluated for the client (D4), so nothing is auto-approved;
* *routing exercise*: ``model_evaluated=True`` is forced in a separate run, to check the other
  conditions (client threshold, margin, risk) against the client's own configuration. It checks the
  rule, not a claim that the prior should auto-approve.
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError

import edaip_synth as synth
import edaip_synth.olist as olist
from app.core.config_store import ConfigStore
from app.core.settings import REPO_ROOT
from app.models.control import TenantSchema
from app.services import review
from app.tenancy import phases
from app.tenancy.backends import LocalBackend
from app.tenancy.service import drop, provision, schemas, start_run

REPORT = REPO_ROOT / "data" / "reports" / "test_matrix.json"
PHASE_SCHEMAS = ("ingestion", "quality", "cleaning", "mapping", "warehouse", "reporting")
# Client 2 differs from the defaults (reasons are recorded in the audit log with the override).
GLOBEX_OVERRIDES = {"mapping.auto_approve": 0.93, "mapping.confidence_ceiling": 0.95}
ACCURACY_FLOOR = 0.85  # regression guard on the clean set, below the measured value


def _datasets() -> dict[str, synth.SchemaPair]:
    out = {
        "clean": synth.schema_pair(synth.TEST_SEEDS["clean"], "clean"),
        "ambiguous": synth.schema_pair(synth.TEST_SEEDS["ambiguous"], "ambiguous"),
    }
    if any(olist.DATA_DIR.glob("*.csv")):
        out["olist"] = olist.schema_pair(rows=1000)
    return out


@pytest.fixture(scope="module")
def matrix(control_url, db_url):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    engine = create_engine(control_url)
    control = sessionmaker(bind=engine, expire_on_commit=False)()
    backend = LocalBackend(db_url, prefix=f"{make_url(db_url).database}_t_")
    store = ConfigStore(control)
    clients = {}
    for slug in ("acme-test", "globex-test"):
        clients[slug] = provision(control, slug, slug.split("-")[0].title(), backend)
    control.commit()
    for key, value in GLOBEX_OVERRIDES.items():
        store.set_override(
            clients["globex-test"].client_id,
            key,
            value,
            actor="test:matrix",
            reason="client 2 runs a stricter routing policy",
        )
    control.commit()

    results: dict = {"clients": {}, "datasets": {}}
    data = _datasets()
    for slug, h in clients.items():
        get = store.lookup(h.client_id)
        cfg = {
            k: get(k) for k in ("mapping.auto_approve", "mapping.confidence_ceiling", "mapping.min_margin")
        }
        per: dict = {"config": cfg, "datasets": {}}
        for name, pair in data.items():
            per["datasets"][name] = _run_dataset(control, h, get, name, pair)
        per["phases_reached"] = sorted(schemas(h) - {"governance"})
        per["schema_log"] = [
            {"schema": r.schema_name, "seq": r.seq}
            for r in control.query(TenantSchema).filter_by(client_id=h.client_id).order_by(TenantSchema.seq)
        ]
        per["tables"] = _tables_by_schema(h)
        per["database"] = h.engine.url.database
        results["clients"][slug] = per
    for name, pair in data.items():
        results["datasets"][name] = {
            "source_tables": {t: list(df.shape) for t, df in pair.source.items()},
            "target_tables": {t: list(df.shape) for t, df in pair.target.items()},
            "answer_key_rows": len(pair.answer_key),
            "ambiguous_columns": int(pair.answer_key.ambiguous.sum()),
        }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
    yield control, clients, results
    for h in clients.values():
        drop(control, h, backend)
    control.commit()
    control.close()
    engine.dispose()


def _tables_by_schema(h) -> dict[str, list[str]]:
    with h.engine.connect() as c:
        rows = c.execute(
            text(
                "SELECT table_schema, table_name FROM information_schema.tables "
                "WHERE table_schema = ANY(:s) ORDER BY 1, 2"
            ),
            {"s": ["governance", *PHASE_SCHEMAS]},
        ).all()
    out: dict[str, list[str]] = {}
    for schema, table in rows:
        out.setdefault(schema, []).append(table)
    return out


def _run_dataset(control, h, get, name: str, pair: synth.SchemaPair) -> dict:
    run = start_run(h, name)
    bronze = phases.ingest(control, h, run, name, pair.source)
    reports = phases.assess(control, h, run, bronze, get)

    deployed = phases.propose_mappings(control, h, run, pair.source, pair.target, get)
    exercise_run = start_run(h, f"{name}-routing-exercise")
    phases.ingest(control, h, exercise_run, f"{name}-routing-exercise", pair.source)
    exercised = phases.propose_mappings(
        control, h, exercise_run, pair.source, pair.target, get, model_evaluated=True
    )

    def row(p):
        truth = pair.correct_target(p["source_table"], p["source_column"])
        key = pair.answer_key
        amb = key[(key.source_table == p["source_table"]) & (key.source_column == p["source_column"])]
        return {
            "source": f"{p['source_table']}.{p['source_column']}",
            "target": f"{p['target_table']}.{p['target_column']}",
            "confidence": round(float(p["confidence"]), 4),
            "margin": round(float(p["margin"]), 4),
            "risk": p["risk"],
            "has_target": truth is not None,
            "correct": truth == (p["target_table"], p["target_column"]),
            "ambiguous": bool(amb.ambiguous.iloc[0]) if len(amb) else False,
            "status_deployed": p["status"],
        }

    rows = [row(p) for p in deployed]
    for r, p in zip(rows, exercised, strict=True):
        r["status_exercise"] = p["status"]
    conf = [r["confidence"] for r in rows]

    # Silver: one approved cleaning action, applied. Gold + reporting: one approved mapping, loaded.
    config = phases.platform_config(get)
    items = phases.propose_cleaning(h, run, bronze[0], get)
    with h.session() as s, s.begin():
        low = [i for i in items if s.get(review.ReviewItem, i).risk == "low"]
        if low:
            review.decide(s, low[0], "approve", "user:matrix", None, config)
    silver = phases.apply_cleaning(control, h, run, bronze[0], items, get)
    first = deployed[0]
    with h.session() as s, s.begin():
        review.decide(s, first["review_item_id"], "approve", "user:matrix", None, config)
    entity = f"{name}_{first['source_table']}"
    phases.load_warehouse(
        control, h, run, entity, pair.source[first["source_table"]], first["review_item_id"]
    )
    n_loaded = phases.report_row_count(control, h, run, entity)
    control.commit()

    return {
        "run_id": str(run),
        "proposals": rows,
        "n": len(rows),
        "min": min(conf),
        "median": statistics.median(conf),
        "max": max(conf),
        "top10": sorted(rows, key=lambda r: -r["confidence"])[:10],
        # top-1 accuracy over columns that have a target; columns without one are judged by how
        # low their best (necessarily wrong) candidate scores
        "n_with_target": sum(r["has_target"] for r in rows),
        "accuracy": sum(r["correct"] for r in rows if r["has_target"])
        / max(1, sum(r["has_target"] for r in rows)),
        "misses": [r for r in rows if r["has_target"] and not r["correct"]],
        "no_target_max": max((r["confidence"] for r in rows if not r["has_target"]), default=None),
        "auto_deployed": sum(r["status_deployed"] == "auto_approved" for r in rows),
        "auto_exercise": sum(r["status_exercise"] == "auto_approved" for r in rows),
        "auto_exercise_wrong": sum(
            r["status_exercise"] == "auto_approved" and not r["correct"] for r in rows
        ),
        "quality": {t: reports[t]["quality_score"]["overall"] for t in bronze},
        "silver_table": silver,
        "gold_rows_reported": n_loaded,
        "gold_rows_expected": len(pair.source[first["source_table"]]),
    }


def _all_rows(results):
    for slug, per in results["clients"].items():
        for name, d in per["datasets"].items():
            for r in d["proposals"]:
                yield slug, name, per["config"], r


def test_no_confidence_reaches_one_or_the_client_ceiling(matrix):
    _, _, results = matrix
    for _slug, _name, cfg, r in _all_rows(results):
        assert r["confidence"] < 1.0
        assert r["confidence"] <= cfg["mapping.confidence_ceiling"]


def test_the_clients_really_have_different_configs(matrix):
    _, _, results = matrix
    a, g = (results["clients"][s]["config"] for s in ("acme-test", "globex-test"))
    assert a["mapping.auto_approve"] != g["mapping.auto_approve"]
    assert a["mapping.confidence_ceiling"] != g["mapping.confidence_ceiling"]
    assert g["mapping.auto_approve"] == GLOBEX_OVERRIDES["mapping.auto_approve"]


def test_routing_follows_each_clients_own_rule(matrix):
    _, _, results = matrix
    for _slug, _name, cfg, r in _all_rows(results):
        assert r["status_deployed"] == "pending"  # prior, not evaluated for the client (D4)
        expect = (
            r["confidence"] >= cfg["mapping.auto_approve"]
            and r["margin"] >= cfg["mapping.min_margin"]
            and r["risk"] == "low"
        )
        # payload values are rounded to 4 places in the report; skip pairs on the boundary
        if (
            abs(r["confidence"] - cfg["mapping.auto_approve"]) > 1e-4
            and abs(r["margin"] - cfg["mapping.min_margin"]) > 1e-4
        ):
            assert (r["status_exercise"] == "auto_approved") == expect, r


def test_ambiguous_columns_go_to_people(matrix):
    _, _, results = matrix
    for per in results["clients"].values():
        rows = per["datasets"]["ambiguous"]["proposals"]
        assert all(r["status_exercise"] == "pending" for r in rows if r["ambiguous"])


def test_clean_set_is_mapped_correctly(matrix):
    _, _, results = matrix
    for per in results["clients"].values():
        assert per["datasets"]["clean"]["accuracy"] >= ACCURACY_FLOOR


def test_columns_without_a_target_are_never_auto_approved(matrix):
    _, _, results = matrix
    for per in results["clients"].values():
        for d in per["datasets"].values():
            if d["no_target_max"] is not None:
                assert d["no_target_max"] < per["config"]["mapping.auto_approve"]


def test_every_phase_schema_exists_exactly_once(matrix):
    _, _, results = matrix
    for per in results["clients"].values():
        assert per["phases_reached"] == sorted(PHASE_SCHEMAS)
        names = [r["schema"] for r in per["schema_log"]]
        assert sorted(names) == sorted({"governance", *PHASE_SCHEMAS})  # recorded once each


def test_report_numbers_come_from_gold(matrix):
    _, _, results = matrix
    for per in results["clients"].values():
        for d in per["datasets"].values():
            assert d["gold_rows_reported"] == d["gold_rows_expected"]


def test_clients_are_isolated_and_lineage_holds(matrix):
    _, clients, _ = matrix
    a, g = clients["acme-test"], clients["globex-test"]
    with a.engine.connect() as ca, g.engine.connect() as cg:
        ids_a = {str(r) for r in ca.execute(text("SELECT run_id FROM ingestion.runs")).scalars()}
        ids_g = {str(r) for r in cg.execute(text("SELECT run_id FROM ingestion.runs")).scalars()}
        assert ids_a and ids_g and not ids_a & ids_g
    for h in clients.values():
        with h.engine.connect() as c:
            cols = c.execute(
                text(
                    "SELECT table_schema, table_name FROM information_schema.columns "
                    "WHERE column_name = 'run_id' AND table_schema = ANY(:s)"
                ),
                {"s": list(PHASE_SCHEMAS)},
            ).all()
            for schema, table in cols:
                orphans = c.execute(
                    text(
                        f'SELECT count(*) FROM "{schema}"."{table}" t WHERE t.run_id IS NOT NULL '
                        "AND NOT EXISTS (SELECT 1 FROM ingestion.runs r WHERE r.run_id = t.run_id)"
                    )
                ).scalar()
                assert orphans == 0, (schema, table)


def test_audit_log_is_append_only_per_client(matrix):
    _, clients, _ = matrix
    for h in clients.values():
        for stmt in (
            "UPDATE governance.audit_event SET actor = 'x'",
            "DELETE FROM governance.audit_event",
            "TRUNCATE governance.audit_event",
        ):
            with h.engine.connect() as c, pytest.raises(DBAPIError):
                c.execute(text(stmt))


def test_report_file_written(matrix):
    assert Path(REPORT).is_file()
