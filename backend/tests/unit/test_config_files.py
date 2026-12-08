import shutil
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from app.core.config_files import load_config
from app.core.config_store import ConfigError, SeedLookup
from app.core.settings import REPO_ROOT

CONFIG_DIR = REPO_ROOT / "configs"


def test_repository_configs_are_valid():
    cfg = load_config(CONFIG_DIR)
    assert cfg.thresholds.mapping.auto_approve == 0.90
    assert cfg.thresholds.ocr.auto_approve == 0.80
    assert [g.id for g in cfg.gates.gates] == [f"G{i}" for i in range(1, 11)]
    assert cfg.llm.provider == "openai_compatible"


def test_llm_is_inactive_without_a_key(monkeypatch):
    cfg = load_config(CONFIG_DIR)
    monkeypatch.delenv(cfg.llm.api_key_env, raising=False)
    assert cfg.llm.enabled and not cfg.llm.active
    monkeypatch.setenv(cfg.llm.api_key_env, "test-key")
    assert cfg.llm.active


def _write(tmp: Path, name: str, data: object) -> None:
    (tmp / name).write_text(yaml.safe_dump(data), encoding="utf-8")


def test_invalid_threshold_is_rejected():
    # The registry refuses it first; the Pydantic model refuses it too if a lookup bypasses that.
    with pytest.raises(ConfigError):
        SeedLookup({"mapping.auto_approve": 1.5})
    with pytest.raises(ValidationError):
        load_config(CONFIG_DIR, lambda k: 1.5 if k == "mapping.auto_approve" else SeedLookup()(k))


def test_duplicate_gate_is_rejected(tmp_path):
    shutil.copytree(CONFIG_DIR / "defaults", tmp_path / "defaults")
    (tmp_path / "llm.yaml").write_text(
        (CONFIG_DIR / "llm.yaml").read_text(encoding="utf-8"), encoding="utf-8"
    )
    gate = {"id": "G1", "name": "a", "stage": "s", "description": "d"}
    _write(tmp_path, "gates.yaml", {"gates": [gate, gate]})
    with pytest.raises(ValidationError):
        load_config(tmp_path)
