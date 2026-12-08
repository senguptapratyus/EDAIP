"""Quality score (plan 3.2) and inferred rules (plan 3.3)."""

import pandas as pd
import pytest

import edaip_dq
from app.core.config_store import SeedLookup

S = edaip_dq.DQSettings.from_lookup(SeedLookup())


def _report(checks):
    return {"checks": checks}


def test_score_matches_the_formula_by_hand():
    checks = [
        {
            "dimension": "Completeness",
            "column": "a",
            "type": "Missing Values",
            "severity": "HIGH",
            "checked": 100,
            "failed": 10,
        },
        {
            "dimension": "Completeness",
            "column": "b",
            "type": "Missing Values",
            "severity": "MEDIUM",
            "checked": 100,
            "failed": 0,
        },
        {
            "dimension": "Validity",
            "column": "a",
            "type": "Invalid Email",
            "severity": "LOW",
            "checked": 50,
            "failed": 4,
        },
    ]
    s = edaip_dq.quality_score(_report(checks), S)
    # w_max = 4 (critical). Completeness: 1 - 2*10 / (4*200) = 0.975; Validity: 1 - 0.5*4 / (4*50) = 0.99
    assert s["dimensions"]["Completeness"]["score"] == pytest.approx(97.5)
    assert s["dimensions"]["Validity"]["score"] == pytest.approx(99.0)
    assert s["overall"] == pytest.approx(98.25)


def test_weights_come_from_config():
    checks = [
        {"dimension": "Validity", "column": "a", "type": "x", "severity": "HIGH", "checked": 10, "failed": 5}
    ]
    base = edaip_dq.quality_score(_report(checks), S)["overall"]
    heavier = edaip_dq.DQSettings.from_lookup(
        SeedLookup({"quality.severity_weights": {"critical": 4, "high": 4, "medium": 1, "low": 0.5}})
    )
    assert edaip_dq.quality_score(_report(checks), heavier)["overall"] < base


def test_unknown_severity_raises():
    checks = [
        {"dimension": "Validity", "column": "a", "type": "x", "severity": "SEVERE", "checked": 1, "failed": 1}
    ]
    with pytest.raises(KeyError):
        edaip_dq.quality_score(_report(checks), S)


def test_assessment_records_checks_that_found_nothing():
    df = pd.DataFrame({"email": [f"user{i}@example.com" for i in range(40)]}, dtype=str)
    report = edaip_dq.assess(df, settings=S)
    validity = [c for c in report["checks"] if c["dimension"] == "Validity"]
    assert validity and all(c["failed"] == 0 for c in validity)
    assert report["quality_score"]["overall"] == 100.0


def _frame(n=60):
    return pd.DataFrame(
        {
            "order_id": [str(1000 + i) for i in range(n)],
            "status": [["open", "closed", "pending"][i % 3] for i in range(n)],
            "amount": [f"{(i * 7) % 50 + 0.5:.2f}" for i in range(n)],
            "sku": [f"AB-{i:04d}" for i in range(n)],
            "email": [f"u{i}@example.com" for i in range(n)],
            "note": [None if i % 2 else "x" for i in range(n)],
        },
        dtype=str,
    )


def test_inferred_candidates_have_evidence():
    df = _frame()
    report = edaip_dq.assess(df, settings=S)
    found = {(c.column, c.kind) for c in edaip_dq.infer_rules(df, report, settings=S)}
    assert {
        ("order_id", "not_null"),
        ("order_id", "unique"),
        ("status", "allowed_values"),
        ("amount", "range"),
        ("sku", "pattern"),
        ("email", "type"),
    } <= found
    assert ("note", "not_null") not in found  # half empty
    assert ("amount", "unique") not in found  # decimals are not keys


def test_no_rules_from_too_few_rows():
    df = _frame(10)
    assert edaip_dq.infer_rules(df, edaip_dq.assess(df, settings=S), settings=S) == []


def test_inference_limits_come_from_config():
    df = _frame()
    report = edaip_dq.assess(df, settings=S)
    loose = edaip_dq.DQSettings.from_lookup(SeedLookup({"quality.infer.not_null_max_null_rate": 0.5}))
    assert ("note", "not_null") in {
        (c.column, c.kind) for c in edaip_dq.infer_rules(df, report, settings=loose)
    }
