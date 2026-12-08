"""Characterisation of the code still copied from IMAP-clean: CSV typing (``csv_typing.py``).

The v1 ``match_score`` goldens (fixed 0.6/0.25/0.15 blend, name-only cap 0.6, pickled model) were
retired in phase 2 together with the v1 scorer: that behaviour was replaced on purpose by the
learned, capped model (docs/DQ_IMAP_PLAN.md section 7, docs/PROVENANCE.md). The golden file keeps
the original candidates for the record; only its DDL map is still compared.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

import edaip_mapping
from edaip_mapping.vendored.csv_typing import frames_from_csv_text

pytestmark = pytest.mark.characterisation

HERE = Path(__file__).resolve().parent
GOLDEN = json.loads((HERE / "mapping" / "golden" / "score_candidates.json").read_text(encoding="utf-8"))
FIXTURES = HERE.parent / "fixtures" / "mapping"


def _tables(folder: str) -> dict[str, pd.DataFrame]:
    return edaip_mapping.read_tables(sorted((FIXTURES / folder).glob("*.csv")))


def test_ddl_types_match():
    _, src_ddl = frames_from_csv_text(_tables("source"))
    _, tgt_ddl = frames_from_csv_text(_tables("target"))
    assert {**src_ddl, **tgt_ddl} == GOLDEN["ddl_map"]


def test_no_pickled_model_is_shipped():
    models = Path(edaip_mapping.__file__).resolve().parent / "models"
    assert not list(models.glob("*.pkl")) and (models / "prior_v0.json").exists()
