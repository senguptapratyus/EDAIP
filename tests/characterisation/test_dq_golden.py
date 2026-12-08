"""Characterisation: the copied DQ code on pandas 3 must reproduce the ORIGINAL code's outputs.

The golden files were recorded from DQ_Validator under pandas 2.2.3 with the LLM off
(tests/characterisation/dq/make_golden.py). Any difference here is a behaviour change and must
be explained in docs/PROVENANCE.md, never silently accepted.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd
import pytest

import edaip_dq
from app.core.config_store import SeedLookup

pytestmark = pytest.mark.characterisation

HERE = Path(__file__).resolve().parent
GOLDEN = HERE / "dq" / "golden"
FIXTURES = HERE.parent / "fixtures" / "dq"
REPORT_KEYS = (
    "summary",
    "column_profiles",
    "column_types",
    "violations_by_dimension",
    "violations_by_column",
    "assessment_rule_results",
)


def _plain(obj):
    if isinstance(obj, dict):
        return {str(k): _plain(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_plain(v) for v in obj]
    if hasattr(obj, "item") and not isinstance(obj, (str, bytes)):
        obj = obj.item()
    if isinstance(obj, float):
        return round(obj, 9)
    if obj is None or isinstance(obj, (bool, int, str)):
        return obj
    return str(obj)


def _golden(name: str) -> dict:
    return json.loads((GOLDEN / f"{name}.json").read_text(encoding="utf-8"))


def _report(report: dict) -> dict:
    core = _plain({k: report[k] for k in REPORT_KEYS})
    # Documented difference: pandas 3 names the text dtype "str" where pandas 2 said "object".
    for profile in core["column_profiles"].values():
        if profile["data_type"] == "str":
            profile["data_type"] = "object"
    return core


# The seed values in configs/defaults are the original code's literals, so the goldens hold unchanged.
SETTINGS = edaip_dq.DQSettings.from_lookup(SeedLookup())


def _csv(df: pd.DataFrame) -> str:
    return df.to_csv(index=False).replace("\r\n", "\n")


@pytest.fixture(scope="module")
def csv_df() -> pd.DataFrame:
    return edaip_dq.load_table(FIXTURES / "customers_messy.csv")


@pytest.fixture(scope="module")
def xlsx_df(tmp_path_factory, csv_df) -> pd.DataFrame:
    path = tmp_path_factory.mktemp("dq") / "customers_messy.xlsx"
    pd.read_csv(FIXTURES / "customers_messy.csv", dtype=str).to_excel(path, index=False)
    return edaip_dq.load_table(path)


def _rules(name: str) -> dict[str, str]:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_assess_csv(csv_df):
    assert _report(edaip_dq.assess(csv_df, settings=SETTINGS)) == _golden("assess_csv")


def test_assess_csv_with_rules(csv_df):
    report = edaip_dq.assess(csv_df, _rules("assessment_rules.json"), settings=SETTINGS)
    assert _report(report) == _golden("assess_csv_rules")


def test_assess_xlsx(xlsx_df):
    assert _report(edaip_dq.assess(xlsx_df, settings=SETTINGS)) == _golden("assess_xlsx")


@pytest.mark.parametrize(
    ("golden", "dedup", "custom", "source"),
    [
        ("clean_default_keep-first", "keep-first", False, "csv"),
        ("clean_default_keep-last", "keep-last", False, "csv"),
        ("clean_default_remove-all", "remove-all", False, "csv"),
        ("clean_custom_keep-first", "keep-first", True, "csv"),
        ("clean_default_xlsx", "keep-first", False, "xlsx"),
    ],
)
def test_cleaning_proposal(golden, dedup, custom, source, csv_df, xlsx_df):
    df = csv_df if source == "csv" else xlsx_df
    rules = _rules("cleaning_rules.json") if custom else None
    proposal = edaip_dq.propose_cleaning(df, rules, settings=SETTINGS, dedup_method=dedup)
    expected = _golden(golden)
    expected["summary"].pop("preview")  # the package only ever proposes
    assert _plain(proposal.summary) == expected["summary"]
    assert _csv(proposal.changes) == expected["changes_csv"]
    assert _csv(proposal.dropped) == expected["dropped_csv"]
    assert _csv(proposal.cleaned) == expected["cleaned_csv"]


def test_input_is_never_modified(csv_df):
    def digest(df: pd.DataFrame) -> str:
        return hashlib.sha256(pd.util.hash_pandas_object(df, index=True).to_numpy().tobytes()).hexdigest()

    before = digest(csv_df)
    edaip_dq.assess(csv_df, _rules("assessment_rules.json"), settings=SETTINGS)
    edaip_dq.propose_cleaning(csv_df, settings=SETTINGS)
    edaip_dq.propose_cleaning(
        csv_df, _rules("cleaning_rules.json"), settings=SETTINGS, dedup_method="remove-all"
    )
    assert digest(csv_df) == before


def test_golden_files_come_from_the_recorded_original():
    meta = json.loads((GOLDEN / "_meta.json").read_text(encoding="utf-8"))
    assert meta["llm"] == "disabled"
    assert meta["pandas"].startswith("2.2.")
    assert set(meta["source_sha256"]) == {
        "assessment_first_pipeline.py",
        "rules_engine/default_cleaning.py",
        "llm/llm_client.py",
    }
