"""Mapping and quality on Kaggle Olist (docs/DQ_IMAP_PLAN.md section 5.2). Skipped without the files.

Thresholds come from the configuration, never from this file. The accuracy floor is a regression
guard below the measured value (recorded in docs/TEST_REPORT.md), not a target.
"""

from __future__ import annotations

import numpy as np
import pytest

import edaip_dq
import edaip_synth.olist as olist
from app.core.config_store import SeedLookup
from app.services import dq
from app.services.mapping import propose

pytestmark = pytest.mark.kaggle
if not any(olist.DATA_DIR.glob("*.csv")):
    pytest.skip("Olist not downloaded (data/external/olist)", allow_module_level=True)

GET = SeedLookup()
ACCURACY_FLOOR = 0.85


@pytest.fixture(scope="module")
def results():
    pair = olist.schema_pair()
    return pair, propose(pair.source, pair.target, GET)


def test_every_source_column_gets_one_proposal_below_one(results):
    pair, props = results
    assert len(props) == len(pair.answer_key)
    assert max(p.confidence for p in props) < 1.0
    assert max(p.confidence for p in props) <= GET("mapping.confidence_ceiling")


def test_top1_accuracy_against_the_answer_key(results):
    pair, props = results
    hits = [
        pair.correct_target(p.payload["source_table"], p.payload["source_column"])
        == (p.payload["target_table"], p.payload["target_column"])
        for p in props
    ]
    assert np.mean(hits) >= ACCURACY_FLOOR


def test_nothing_wrong_would_be_auto_approved(results):
    """Even if this model were evaluated for the client, no wrong proposal passes the routing rule."""
    pair, props = results
    for p in props:
        d = p.payload
        eligible = (
            p.confidence >= GET("mapping.auto_approve")
            and d["margin"] >= GET("mapping.min_margin")
            and p.risk == "low"
        )
        if eligible:
            truth = pair.correct_target(d["source_table"], d["source_column"])
            assert truth == (d["target_table"], d["target_column"]), d


def test_quality_finds_the_known_olist_problems():
    raw = olist.raw_tables()
    s = edaip_dq.DQSettings.from_lookup(GET)
    reviews = dq.assess(raw["order_reviews"], settings=s)
    missing = {v["column"] for v in reviews["violations_by_dimension"]["Completeness"]}
    assert {"review_comment_title", "review_comment_message"} <= missing
    products = dq.assess(raw["products"], settings=s)
    missing = {v["column"] for v in products["violations_by_dimension"]["Completeness"]}
    assert {"product_category_name", "product_name_lenght"} <= missing
    assert reviews["quality_score"]["overall"] < 100.0
