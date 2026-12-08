"""Config registry: seeds are complete and validated, overrides are checked, nothing falls back."""

from pathlib import Path

import pandas as pd
import pytest
import yaml

import edaip_dq
from app.core.config_store import (
    ConfigError,
    MissingConfigError,
    SeedEntry,
    SeedLookup,
    load_seed,
    validate_value,
)
from edaip_dq.settings import CONFIG_KEYS, SettingsNotInstalledError


def test_every_seed_has_a_reason_and_a_source():
    entries = load_seed()
    assert entries
    for e in entries.values():
        assert e.reason and e.source, e.key


def test_dq_settings_keys_all_exist_in_the_seed():
    entries = load_seed()
    assert set(CONFIG_KEYS.values()) <= set(entries), set(CONFIG_KEYS.values()) - set(entries)


def test_missing_key_raises_instead_of_falling_back():
    with pytest.raises(MissingConfigError):
        SeedLookup()("quality.does_not_exist")
    with pytest.raises(MissingConfigError):
        SeedLookup({"quality.does_not_exist": 1})


def test_seed_without_reason_is_rejected(tmp_path: Path):
    (tmp_path / "a.yaml").write_text(yaml.safe_dump({"x.y": {"value": 1, "source": "s"}}), encoding="utf-8")
    with pytest.raises(ConfigError, match="reason"):
        load_seed(tmp_path)


def test_duplicate_key_across_files_is_rejected(tmp_path: Path):
    entry = {"x.y": {"value": 1, "reason": "r", "source": "s"}}
    for name in ("a.yaml", "b.yaml"):
        (tmp_path / name).write_text(yaml.safe_dump(entry), encoding="utf-8")
    with pytest.raises(ConfigError, match="twice"):
        load_seed(tmp_path)


@pytest.mark.parametrize(
    ("value", "ok"),
    [(0.5, True), (0.2, False), (1.5, False), ("0.9", False), (True, False), (float("nan"), False)],
)
def test_numbers_are_type_and_bound_checked(value, ok):
    entry = SeedEntry("q.share", 0.8, "r", "s", min_value=0.5, max_value=1.0)
    if ok:
        validate_value(entry, value)
    else:
        with pytest.raises(ConfigError):
            validate_value(entry, value)


def test_integers_must_be_whole():
    entry = SeedEntry("q.n", 10, "r", "s", min_value=1)
    validate_value(entry, 12)
    with pytest.raises(ConfigError):
        validate_value(entry, 12.5)


@pytest.mark.parametrize("value", [0.0, 1.0, 1.2])
def test_confidence_ceiling_must_be_strictly_below_one(value):
    entry = SeedEntry("mapping.confidence_ceiling", 0.97, "r", "s")
    with pytest.raises(ConfigError):
        validate_value(entry, value)


def test_dq_code_refuses_to_run_without_settings():
    df = pd.DataFrame({"a": ["1", "2"]}, dtype=str)
    with pytest.raises(SettingsNotInstalledError):
        edaip_dq.vendored.default_cleaning.detect_column_types(df)


def test_a_changed_value_changes_behaviour():
    """Proof the literals really moved: the null-token vocabulary is read from config."""
    df = pd.DataFrame({"code": ["A1", "B2", "C3", "zzz", "D4"]}, dtype=str)
    seed = SeedLookup()
    base = edaip_dq.DQSettings.from_lookup(seed)
    tokens = [*sorted(seed("quality.vocab.null_tokens")), "zzz"]
    custom = edaip_dq.DQSettings.from_lookup(SeedLookup({"quality.vocab.null_tokens": tokens}))

    def placeholders(settings) -> int:
        report = edaip_dq.assess(df, settings=settings)
        found = [
            v
            for v in report["violations_by_dimension"]["Completeness"]
            if v["type"].startswith("Placeholder")
        ]
        return sum(int(v["count"]) for v in found)

    assert placeholders(base) == 0
    assert placeholders(custom) == 1


def test_category_limit_is_read_from_config():
    df = pd.DataFrame({"c": ["x", "y", "x", "y", "x", "y"] * 5}, dtype=str)
    seed = SeedLookup()
    assert edaip_dq.column_types(df, settings=edaip_dq.DQSettings.from_lookup(seed))["c"] == "category"
    strict = edaip_dq.DQSettings.from_lookup(SeedLookup({"quality.category.max_distinct": 1}))
    assert edaip_dq.column_types(df, settings=strict)["c"] != "category"
