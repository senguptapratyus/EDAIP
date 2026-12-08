import json

import pytest
import yaml
from pydantic import ValidationError

import edaip_mapping
from app.core.config_files import MappingConfig, load_config
from app.core.settings import REPO_ROOT
from app.services import mapping

FIXTURES = REPO_ROOT / "tests" / "fixtures" / "mapping"


@pytest.fixture(scope="module")
def config():
    return load_config(REPO_ROOT / "configs")


@pytest.fixture(scope="module")
def proposals(config):
    source = edaip_mapping.read_tables(sorted((FIXTURES / "source").glob("*.csv")))
    target = edaip_mapping.read_tables(sorted((FIXTURES / "target").glob("*.csv")))
    return mapping.propose(source, target, config)


def test_one_g6_proposal_per_source_column(proposals):
    source_columns = sum(
        len(edaip_mapping.read_tables([p]).popitem()[1].columns) for p in (FIXTURES / "source").glob("*.csv")
    )
    assert len(proposals) == source_columns
    assert {p.gate for p in proposals} == {"G6"}
    assert all(0.0 <= (p.confidence or 0) <= 1.0 for p in proposals)


def test_name_only_matches_are_capped_below_auto_approval(proposals, config):
    name_only = [p for p in proposals if p.payload["evidence"].startswith("name only")]
    assert name_only, "fixture has header-only tables"
    assert all((p.confidence or 0) <= config.mapping.name_only_cap + 1e-12 for p in name_only)
    assert all((p.confidence or 0) < config.thresholds.mapping.auto_approve for p in name_only)


def test_payload_is_json_safe_with_alternates(proposals, config):
    for p in proposals:
        json.dumps(p.payload)
        assert len(p.payload["alternates"]) <= config.mapping.alternates
        assert set(p.payload["breakdown"]) == {"ml", "name", "table"}


def test_mapping_yaml_is_validated():
    data = yaml.safe_load((REPO_ROOT / "configs" / "mapping.yaml").read_text(encoding="utf-8"))
    MappingConfig.model_validate(data)
    with pytest.raises(ValidationError):
        MappingConfig.model_validate({**data, "weights": {"ml": 0, "name": 0, "table": 0}})
    with pytest.raises(ValidationError):
        MappingConfig.model_validate({**data, "surprise": 1})
