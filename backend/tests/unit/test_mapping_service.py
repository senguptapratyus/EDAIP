import json

import pytest
from pydantic import ValidationError

import edaip_mapping
from app.core.config_files import MappingConfig, load_config
from app.core.config_store import SeedLookup
from app.core.settings import REPO_ROOT
from app.services import mapping
from app.services.review import Proposal
from edaip_mapping.prior import load_prior

FIXTURES = REPO_ROOT / "tests" / "fixtures" / "mapping"
GET = SeedLookup()


@pytest.fixture(scope="module")
def config():
    return load_config(REPO_ROOT / "configs")


@pytest.fixture(scope="module")
def tables():
    source = edaip_mapping.read_tables(sorted((FIXTURES / "source").glob("*.csv")))
    target = edaip_mapping.read_tables(sorted((FIXTURES / "target").glob("*.csv")))
    return source, target


@pytest.fixture(scope="module")
def proposals(tables):
    return mapping.propose(*tables, GET)


def test_one_g6_proposal_per_source_column(proposals, tables):
    assert len(proposals) == sum(len(df.columns) for df in tables[0].values())
    assert {p.gate for p in proposals} == {"G6"}


def test_no_confidence_reaches_one_or_the_ceiling(proposals):
    ceiling = GET("mapping.confidence_ceiling")
    assert all(0.0 <= (p.confidence or 0) <= ceiling < 1.0 for p in proposals)


def test_lower_client_ceiling_is_respected(tables):
    low = SeedLookup({"mapping.confidence_ceiling": 0.8})
    assert max(p.confidence or 0 for p in mapping.propose(*tables, low)) <= 0.8


def test_payload_names_the_model_and_explains_the_score(proposals):
    prior = load_prior()
    for p in proposals:
        json.dumps(p.payload)
        assert p.payload["model_version"] == prior.version and p.payload["model_kind"] == "prior"
        assert len(p.payload["alternates"]) <= GET("mapping.alternates")
        assert set(p.payload["contributions"]) == {*prior.feature_names, "(intercept)"}
        assert p.payload["margin"] >= 0


def _p(confidence: float, margin: float) -> Proposal:
    return Proposal(
        gate="G6",
        stage="mapping",
        kind="mapping.column",
        title="t",
        proposed_by="m",
        confidence=confidence,
        payload={"margin": margin},
    )


def test_routing_needs_margin_and_an_evaluated_client_model():
    min_margin = GET("mapping.min_margin")
    assert not mapping.auto_eligible(_p(0.96, 0.5), GET, model_evaluated=False)  # D4: prior never
    assert not mapping.auto_eligible(_p(0.96, min_margin / 2), GET, model_evaluated=True)  # near tie
    assert mapping.auto_eligible(_p(0.96, min_margin), GET, model_evaluated=True)


def test_mapping_config_is_validated():
    data = MappingConfig.from_lookup(GET).model_dump()
    with pytest.raises(ValidationError):
        MappingConfig.model_validate({**data, "confidence_ceiling": 1.0})
    with pytest.raises(ValidationError):
        MappingConfig.model_validate({**data, "surprise": 1})
