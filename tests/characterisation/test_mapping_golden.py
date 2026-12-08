"""Characterisation: the copied mapping code must reproduce IMAP-clean's scores exactly.

Golden file recorded from the ORIGINAL code and model (tests/characterisation/mapping/make_golden.py)
with the same library versions this workspace pins. Floats are compared to 1e-9.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd
import pytest

import edaip_mapping
from edaip_mapping.model_store import MODEL_DIR, ModelIntegrityError, load_model
from edaip_mapping.vendored.csv_typing import frames_from_csv_text

pytestmark = pytest.mark.characterisation

HERE = Path(__file__).resolve().parent
GOLDEN = json.loads((HERE / "mapping" / "golden" / "score_candidates.json").read_text(encoding="utf-8"))
META = json.loads((HERE / "mapping" / "golden" / "_meta.json").read_text(encoding="utf-8"))
FIXTURES = HERE.parent / "fixtures" / "mapping"


def _tables(folder: str) -> dict[str, pd.DataFrame]:
    return edaip_mapping.read_tables(sorted((FIXTURES / folder).glob("*.csv")))


@pytest.fixture(scope="module")
def source():
    return _tables("source")


@pytest.fixture(scope="module")
def target():
    return _tables("target")


@pytest.fixture(scope="module")
def candidates(source, target) -> pd.DataFrame:
    s = GOLDEN["settings"]
    settings = edaip_mapping.MappingSettings(
        top_k=s["top_k"],
        weights=s["weights"],
        name_only_cap=s["name_only_cap"],
        max_rows=s["max_upload_rows"],
    )
    return edaip_mapping.score(source, target, settings)


def _same(a, b) -> bool:
    if a is None or (isinstance(a, float) and math.isnan(a)):
        return b is None
    if isinstance(a, float) or isinstance(b, float):
        return b is not None and abs(float(a) - float(b)) <= 1e-9
    return a == b


def test_bundled_model_is_the_original_active_model():
    payload, path = load_model()
    assert path.name == META["active_model"]
    import hashlib

    assert hashlib.sha256(path.read_bytes()).hexdigest() == META["source_sha256"][f"models/{path.name}"]
    assert list(payload["feature_columns"]) == GOLDEN["feature_columns"]


def test_ddl_types_match(source, target):
    _, src_ddl = frames_from_csv_text(source)
    _, tgt_ddl = frames_from_csv_text(target)
    assert {**src_ddl, **tgt_ddl} == GOLDEN["ddl_map"]


def test_scores_match_the_original(candidates):
    expected = GOLDEN["candidates"]
    got = candidates.to_dict(orient="records")
    assert len(got) == len(expected)
    mismatches = [
        (i, key, row[key], exp[key])
        for i, (row, exp) in enumerate(zip(got, expected, strict=True))
        for key in exp
        if not _same(row[key], exp[key])
    ]
    assert mismatches == []


def test_scoring_is_deterministic_and_leaves_inputs_alone(source, target, candidates):
    before = {k: v.copy(deep=True) for k, v in source.items()}
    again = edaip_mapping.score(source, target)
    pd.testing.assert_frame_equal(again, candidates)
    for name, df in source.items():
        pd.testing.assert_frame_equal(df, before[name])


def test_tampered_model_is_refused(tmp_path):
    for f in MODEL_DIR.iterdir():
        (tmp_path / f.name).write_bytes(f.read_bytes())
    pkl = next(tmp_path.glob("*.pkl"))
    pkl.write_bytes(pkl.read_bytes() + b"\x00")
    with pytest.raises(ModelIntegrityError, match="does not match"):
        load_model(tmp_path)
