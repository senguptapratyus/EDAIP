import json

import pandas as pd
import pytest

import edaip_dq
from app.core.config_store import SeedLookup
from app.core.settings import REPO_ROOT
from app.services import dq

S = dq.settings(SeedLookup())

FIXTURE = REPO_ROOT / "tests" / "fixtures" / "dq" / "customers_messy.csv"


@pytest.fixture(scope="module")
def df() -> pd.DataFrame:
    return edaip_dq.load_table(FIXTURE)


def test_every_change_and_drop_becomes_a_g5_proposal(df):
    proposal = dq.propose_cleaning(df, settings=S)
    items = dq.review_proposals(proposal)
    assert items and all(i.gate == "G5" and i.stage == "cleaning" for i in items)
    cells = [i for i in items if i.kind == "cleaning.cell_changes"]
    drops = [i for i in items if i.kind == "cleaning.row_drops"]
    assert sum(i.affected_row_count or 0 for i in cells) == proposal.summary["cells_changed"]
    assert sum(i.affected_row_count or 0 for i in drops) == proposal.summary["rows_dropped"]


def test_row_removal_is_high_risk_and_nothing_is_auto_approvable(df):
    items = dq.review_proposals(dq.propose_cleaning(df, settings=S, dedup_method="remove-all"))
    assert {i.risk for i in items if i.kind == "cleaning.row_drops"} == {"high"}
    assert {i.risk for i in items if i.kind == "cleaning.cell_changes"} == {"low"}
    assert all(i.confidence is None for i in items)


def test_affected_rows_are_json_safe_and_capped(df):
    items = dq.review_proposals(dq.propose_cleaning(df, settings=S), max_rows=3)
    for item in items:
        assert len(item.affected_rows) <= 3
        json.dumps(item.affected_rows)
        json.dumps(item.payload)
    phone = next(i for i in items if i.payload.get("column") == "phone")
    assert set(phone.affected_rows[0]) == {"row", "column", "before", "after"}


def test_assessment_does_not_modify_input(df):
    snapshot = df.copy(deep=True)
    report = dq.assess(df, {"customer_id": "must be unique"}, settings=S)
    pd.testing.assert_frame_equal(df, snapshot)
    assert report["summary"]["total_records"] == len(df)


def test_inferred_rules_become_g4_items_without_confidence(df):
    report = dq.assess(df, settings=S)
    candidates = dq.infer_rules(df, report, settings=S)
    items = dq.rule_proposals(candidates)
    assert items and all(i.gate == "G4" and i.kind == dq.RULE_KIND and i.confidence is None for i in items)
    assert all("conforming_share" in i.payload and "evidence" in i.payload for i in items)
    skipped = dq.rule_proposals(candidates, rejected_keys={candidates[0].key})
    assert len(skipped) == len(items) - 1


@pytest.mark.parametrize(
    ("accepted", "decided", "expected"),
    [(0, 0, 0.5), (10, 10, 11 / 12), (0, 10, 1 / 12), (1000, 1000, 0.97)],
)
def test_cleaning_confidence_is_the_beta_posterior_under_the_ceiling(accepted, decided, expected):
    assert dq.cleaning_confidence(accepted, decided, (1, 1), 0.97) == pytest.approx(expected)


def test_cleaning_confidence_rejects_a_bad_ceiling():
    with pytest.raises(ValueError):
        dq.cleaning_confidence(1, 1, (1, 1), 1.0)
