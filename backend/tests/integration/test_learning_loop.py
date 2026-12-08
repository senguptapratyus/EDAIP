"""The retraining test (docs/DQ_IMAP_PLAN.md section 2.7): reviewer decisions change confidence.

Batch 1 (ambiguous synthetic sets from a client with coded field names) is scored by the prior; a
simulated reviewer decides from the answer key (approve / reject / modify); the client model is
retrained, evaluated and promoted;
batch 2 (different seeds, same kinds of columns) is scored with the new version. A frozen model
run through the same assertions must FAIL them, which shows the test can tell the difference.
"""

from __future__ import annotations

import numpy as np
import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url

import edaip_dq
import edaip_synth as synth
from app.core.config_store import SeedLookup
from app.services.mapping import semantic_types
from app.tenancy import learning, phases
from app.tenancy.backends import LocalBackend
from app.tenancy.service import drop, provision, start_run
from edaip_mapping.model import LogisticModel
from edaip_mapping.prior import load_prior
from edaip_mapping.scoring import MappingSettings, score

GET = SeedLookup()
SETTINGS = MappingSettings.from_lookup(GET)
DQ = edaip_dq.DQSettings.from_lookup(GET)
BATCH1 = (2001, 2003, 2005, 2007)
BATCH2 = (2002, 2004)
# The client's exports use coded field names (FLD_017). The prior corpus never does, so the prior
# has to rely on values alone; reviewer decisions are the only way the platform learns this client.
# With ordinary naming the prior already fits the synthetic data and feedback barely moves it
# (measured: clear-correct pairs 0.673 -> 0.650), so that case cannot show learning honestly.
NAMING = "opaque"


def _scored(pair: synth.SchemaPair, model: LogisticModel):
    sem = {**semantic_types(pair.source, DQ), **semantic_types(pair.target, DQ)}
    return score(pair.source, pair.target, model, SETTINGS, semantic_types=sem)


def _groups(pair: synth.SchemaPair, scored):
    """Confidence of (a) correct pairs of clear columns, (b) wrong targets of ambiguous columns,
    (c) every pair of ambiguous columns."""
    key = pair.answer_key.dropna(subset=["target_column"])
    correct, wrong_amb, amb = [], [], []
    for r in key.itertuples():
        rows = scored[(scored.source_table == r.source_table) & (scored.source_column == r.source_column)]
        hit = (rows.target_table == r.target_table) & (rows.target_column == r.target_column)
        if r.ambiguous:
            amb += rows.confidence.tolist()
            # the decoys: other targets in the same ambiguous group (e.g. order_date for a ship date)
            group = next(c for c in synth.generate.AMBIGUOUS_GROUPS.values() if r.concept in c)
            decoy = rows.target_column.isin([g for g in group if g != r.concept]) & ~hit
            wrong_amb += rows[decoy].confidence.tolist()
        else:
            correct += rows[hit].confidence.tolist()
    return np.array(correct), np.array(wrong_amb), np.array(amb)


def _log_loss(pair: synth.SchemaPair, scored) -> float:
    """Log loss of every candidate pair against the answer key (label 1 = the correct target)."""
    truth = {
        (r.source_table, r.source_column): (r.target_table, r.target_column)
        for r in pair.answer_key.itertuples()
    }
    y = np.array(
        [
            truth[(r.source_table, r.source_column)] == (r.target_table, r.target_column)
            for r in scored.itertuples()
        ],
        dtype=float,
    )
    p = np.clip(scored.confidence.to_numpy(dtype=float), 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def learning_effect(before: LogisticModel, after: LogisticModel) -> dict:
    c0, a0, c1, a1, l0, l1 = [], [], [], [], [], []
    for seed in BATCH2:
        pair = synth.schema_pair(seed, "ambiguous", naming=NAMING)
        s0, s1 = _scored(pair, before), _scored(pair, after)
        g0, g1 = _groups(pair, s0), _groups(pair, s1)
        c0.append(g0[0]), a0.append(g0[2]), c1.append(g1[0]), a1.append(g1[2])
        l0.append(_log_loss(pair, s0)), l1.append(_log_loss(pair, s1))
    c0, a0, c1, a1 = (np.concatenate(x) for x in (c0, a0, c1, a1))
    return {
        "correct_up": bool(c1.mean() > c0.mean()),
        "ambiguous_changed": not np.allclose(a0, a1, atol=1e-6),
        "logloss_down": bool(np.mean(l1) < np.mean(l0)),
        "numbers": {"correct": (c0.mean(), c1.mean()), "logloss": (np.mean(l0), np.mean(l1))},
    }


def _save_report(prior: LogisticModel, result, effect: dict, decided: int) -> None:
    """Numbers for docs/TEST_REPORT.md (rendered by scripts/write_test_report.py)."""
    import json

    from app.core.settings import REPO_ROOT

    out = REPO_ROOT / "data" / "reports" / "learning_loop.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(
            {
                "batch1_seeds": BATCH1,
                "batch2_seeds": BATCH2,
                "naming": NAMING,
                "decisions": decided,
                "prior_version": prior.version,
                "new_version": result.version,
                "promoted": result.promoted,
                "metrics": result.metrics,
                "effect": {k: v for k, v in effect.items() if k != "numbers"},
                "numbers": {k: [float(x) for x in v] for k, v in effect["numbers"].items()},
            },
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )


@pytest.fixture(scope="module")
def tenant(control_url, db_url):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    engine = create_engine(control_url)
    control = sessionmaker(bind=engine, expire_on_commit=False)()
    backend = LocalBackend(db_url, prefix=f"{make_url(db_url).database}_t_")
    h = provision(control, "learn-test", "Learn", backend)
    control.commit()
    yield control, h
    drop(control, h, backend)
    control.commit()
    control.close()
    engine.dispose()


def _review_batch(control, h, seed: int) -> int:
    pair = synth.schema_pair(seed, "ambiguous", naming=NAMING)
    run = start_run(h, f"batch1-{seed}")
    phases.ingest(control, h, run, f"crm-{seed}", pair.source)
    current = learning.active_model(h)
    props = phases.propose_mappings(
        control, h, run, pair.source, pair.target, GET, model=current.model, model_evaluated=current.evaluated
    )
    for p in props:
        assert p["model_version"] == current.model.version
        truth = pair.correct_target(p["source_table"], p["source_column"])
        if truth == (p["target_table"], p["target_column"]):
            learning.record_decision(h, p["review_item_id"], "approve", "sim:reviewer", GET)
        elif truth is None:
            learning.record_decision(
                h, p["review_item_id"], "reject", "sim:reviewer", GET, reason="no target"
            )
        else:
            learning.record_decision(h, p["review_item_id"], "modify", "sim:reviewer", GET, chosen=truth)
    return len(props)


def test_reviewer_feedback_retrains_and_changes_confidence(tenant):
    control, h = tenant
    prior = load_prior()
    decided = sum(_review_batch(control, h, s) for s in BATCH1)
    control.commit()
    with h.engine.connect() as c:
        n_fb = c.execute(text("select count(*) from mapping.feedback")).scalar()
    assert n_fb >= decided

    result = learning.retrain(h, GET)
    assert result.trained and result.version, result.reason
    assert result.promoted, result.metrics
    with h.engine.connect() as c:
        row = c.execute(
            text("select * from mapping.model_versions where model_version_id = :v"), {"v": result.version}
        ).one()
    assert row.status == "active" and row.kind == "client" and row.parent_version_id == prior.version
    assert {"train", "holdout", "active_on_holdout"} <= set(row.metrics)
    assert row.training_snapshot["max_feedback_id"] >= n_fb

    new = learning.active_model(h)
    assert new.evaluated and new.model.version == result.version

    # Batch 2 through the pipeline: every proposal names the new version; nothing reaches 1.0.
    pair = synth.schema_pair(BATCH2[0], "ambiguous", naming=NAMING)
    run = start_run(h, "batch2")
    phases.ingest(control, h, run, "crm-b2", pair.source)
    props = phases.propose_mappings(
        control, h, run, pair.source, pair.target, GET, model=new.model, model_evaluated=new.evaluated
    )
    assert {p["model_version"] for p in props} == {result.version}
    assert max(p["confidence"] for p in props) < 1.0
    amb_cols = set(pair.answer_key[pair.answer_key.ambiguous].source_column)
    assert all(p["status"] == "pending" for p in props if p["source_column"] in amb_cols)

    effect = learning_effect(prior, new.model)
    _save_report(prior, result, effect, decided)
    assert effect["correct_up"] and effect["ambiguous_changed"] and effect["logloss_down"], effect

    # Control: a frozen model must fail the same change assertions.
    frozen = learning_effect(prior, prior)
    assert not (frozen["correct_up"] or frozen["ambiguous_changed"] or frozen["logloss_down"])


def test_feedback_is_append_only(tenant):
    _, h = tenant
    from sqlalchemy.exc import DBAPIError

    with h.engine.connect() as c, pytest.raises(DBAPIError):
        c.execute(text("UPDATE mapping.feedback SET label = 1"))


def test_retrain_job_waits_for_new_feedback(tenant):
    """The worker job retrains only when enough new decisions arrived since the last version."""
    from app.workers.jobs import retrain_for

    control, h = tenant
    out = retrain_for(control, h.client_id)
    assert out["client_id"] == str(h.client_id)
    assert out["trained"] is False and "new reviewer decisions" in out["reason"], out
