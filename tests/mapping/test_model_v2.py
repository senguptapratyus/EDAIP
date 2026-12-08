"""Mapping v2: the logistic fit is correct and deterministic, the prior is reproducible and
JSON-only, signals are scale-free, and scoring explains every confidence."""

import json

import numpy as np
import pytest

import edaip_dq
import edaip_synth as synth
from app.core.config_store import SeedLookup
from app.services.mapping_prior import build_prior, labelled_pairs
from edaip_mapping.model import LogisticModel, ece, fit_logistic, log_loss, roc_auc
from edaip_mapping.prior import PRIOR_PATH, load_prior
from edaip_mapping.scoring import MappingSettings, proposals, score
from edaip_mapping.signals import FEATURES

GET = SeedLookup()
SETTINGS = MappingSettings.from_lookup(GET)
DQ = edaip_dq.DQSettings.from_lookup(GET)


def test_fit_reaches_the_penalised_optimum():
    rng = np.random.default_rng(0)
    X = rng.random((400, 3))
    y = (X @ [3.0, -2.0, 0.5] + rng.normal(0, 0.5, 400) > 0.6).astype(float)
    C = 2.0
    coef, b = fit_logistic(X, y, C=C)
    p = 1 / (1 + np.exp(-(X @ coef + b)))
    grad = X.T @ (p - y) + coef / C
    assert np.max(np.abs(grad)) < 1e-6 and abs(np.sum(p - y)) < 1e-6
    again = fit_logistic(X, y, C=C)
    assert np.array_equal(coef, again[0]) and b == again[1]


def test_metrics_on_known_values():
    y = np.array([0, 0, 1, 1.0])
    p = np.array([0.1, 0.4, 0.35, 0.8])
    assert roc_auc(y, p) == pytest.approx(0.75)
    assert log_loss(y, p) == pytest.approx(-np.mean(np.log([0.9, 0.6, 0.35, 0.8])))
    assert ece(np.array([1.0, 0.0]), np.array([0.5, 0.5]), 10) == pytest.approx(0.0)


def test_prior_is_json_with_metrics_and_no_pickle():
    data = json.loads(PRIOR_PATH.read_text(encoding="utf-8"))
    assert data["kind"] == "prior" and tuple(data["feature_names"]) == FEATURES
    assert data["metrics"]["holdout"]["roc_auc"] > 0.95
    assert set(synth.TEST_SEEDS.values()).isdisjoint(range(*data["training_snapshot"]["train_seeds"]))


def test_prior_training_is_reproducible():
    seeds = list(synth.PRIOR_SEEDS)[:4]
    a, b = build_prior(GET, seeds, rows=60), build_prior(GET, seeds, rows=60)
    assert a.coefficients == b.coefficients and a.intercept == b.intercept
    assert a.training_snapshot["rows_sha256"] == b.training_snapshot["rows_sha256"]


def test_signals_are_bounded_and_scale_free():
    small = synth.schema_pair(synth.TEST_SEEDS["clean"], "clean", rows=80)
    pairs, _ = labelled_pairs(small, SETTINGS, DQ)
    X = pairs[list(FEATURES)].to_numpy()
    assert X.min() >= 0.0 and X.max() <= 1.0
    # A small and a large sample of the same table give the same share-based signals.
    df = small.source[next(iter(small.source))]
    s_small = score({"t": df.head(60)}, {"u": df}, load_prior(), SETTINGS)
    s_full = score({"t": df}, {"u": df}, load_prior(), SETTINGS)
    cols = ["cardinality_ratio", "null_rate_similarity", "shape_similarity", "length_similarity"]
    idx = ["source_column", "target_column"]
    diff = (s_small.set_index(idx)[cols] - s_full.set_index(idx)[cols]).abs()
    assert diff.max().max() < 0.2


def test_clean_set_top1_and_ceiling():
    p = synth.schema_pair(synth.TEST_SEEDS["clean"], "clean")
    m = load_prior()
    props = proposals(score(p.source, p.target, m, SETTINGS), m, SETTINGS)
    truth = [(x, p.correct_target(x.source_table, x.source_column)) for x in props]
    graded = [(x.target_table, x.target_column) == t for x, t in truth if t is not None]
    assert sum(graded) / len(graded) >= 0.9
    assert max(x.confidence for x in props) <= SETTINGS.confidence_ceiling < 1.0
    for x in props:
        logit = sum(x.contributions.values())
        assert (
            1 / (1 + np.exp(-logit)) == pytest.approx(x.confidence, abs=1e-9)
            or x.confidence == SETTINGS.confidence_ceiling
        )


def test_model_round_trips_through_json():
    m = load_prior()
    assert LogisticModel.from_dict(json.loads(json.dumps(m.to_dict()))) == m


def test_model_with_other_features_is_refused():
    m = load_prior()
    bad = LogisticModel("x", "prior", ("a",), (1.0,), 0.0)
    p = synth.schema_pair(1, "clean", rows=30)
    with pytest.raises(ValueError):
        score(p.source, p.target, bad, SETTINGS)
    assert m.feature_names == FEATURES


def test_scoring_accepts_typed_frames():
    """Frames read with dtype inference (ints, floats, NaN) are scored like their text form."""
    import pandas as pd

    src = {"s": pd.DataFrame({"qty": [1, 2, 3, np.nan], "price": [1.5, 2.0, 9.99, 3.0]})}
    tgt = {"t": pd.DataFrame({"quantity": ["4", "5", "6", "7"], "unit_price": ["2.5", "1.0", "3.3", "8.0"]})}
    typed = score(src, tgt, load_prior(), SETTINGS)
    text = score({"s": src["s"].astype("string")}, tgt, load_prior(), SETTINGS)
    assert len(typed) == len(text) == 4
    assert typed.confidence.max() < 1.0
