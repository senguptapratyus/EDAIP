"""Record golden mapping scores from the ORIGINAL IMAP-clean code (characterisation baseline).

Mirrors the IMAP dashboard's upload path: read CSVs as text, type them with
frames_from_csv_text, load the ACTIVE model, score_candidates with the dashboard settings
(top_k 10, weights 0.6/0.25/0.15, name-only cap 0.6, first 1,000 rows).

Run with Python 3.12 + numpy 2.5.5, pandas 3.1.2, scikit-learn 1.9.1, scipy 1.18.1 (the versions
the model was trained with), psycopg2 and PyYAML importable, against a COPY of IMAP-clean
(the original folder must not get __pycache__ files):

    <py> tests/characterisation/mapping/make_golden.py --original <copy of IMAP-clean>

python-dotenv is stubbed so no .env is read. The golden JSON records every source file's SHA-256.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIXTURES = HERE.parents[1] / "fixtures" / "mapping"
GOLDEN = HERE / "golden"
ACTIVE_MODEL = "models/schema_mapper_20261204_061735.pkl"
SOURCES = [
    "src/utils/text_sim.py",
    "src/utils/io_utils.py",
    "src/profiler.py",
    "src/features.py",
    "src/mapping_service.py",
    "ingestion/neon_dataset.py",
    "training/model_registry.py",
    "models/model_registry.json",
    ACTIVE_MODEL,
]
SETTINGS = {
    "top_k": 10,
    "weights": {"ml": 0.6, "name": 0.25, "table": 0.15},
    "name_only_cap": 0.6,
    "max_upload_rows": 1000,
}


def _isolate(original: Path) -> None:
    sys.dont_write_bytecode = True
    stub = types.ModuleType("dotenv")
    stub.load_dotenv = lambda *a, **k: False  # type: ignore[attr-defined]
    sys.modules["dotenv"] = stub
    sys.path.insert(0, str(original))
    os.chdir(original)  # the registry stores model paths relative to the project root


def _num(v):
    if v is None:
        return None
    if hasattr(v, "item"):
        v = v.item()
    if isinstance(v, float) and math.isnan(v):
        return None
    return v


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--original", required=True, type=Path, help="path to a COPY of IMAP-clean")
    args = parser.parse_args()
    original = args.original.resolve()
    _isolate(original)

    import numpy
    import pandas
    import sklearn
    from ingestion.neon_dataset import (  # type: ignore[import-not-found]
        frames_from_csv_text,
        read_csv_as_text,
    )
    from src.mapping_service import load_active_model, score_candidates  # type: ignore[import-not-found]

    def read(folder: str) -> dict:
        return {p.stem: read_csv_as_text(p) for p in sorted((FIXTURES / folder).glob("*.csv"))}

    src_full, src_ddl = frames_from_csv_text(read("source"))
    tgt_full, tgt_ddl = frames_from_csv_text(read("target"))
    payload, model_path = load_active_model("models")
    rows = SETTINGS["max_upload_rows"]
    cands = score_candidates(
        {k: v.head(rows) for k, v in src_full.items()},
        {k: v.head(rows) for k, v in tgt_full.items()},
        {**src_ddl, **tgt_ddl},
        payload,
        SETTINGS["top_k"],
        SETTINGS["weights"],
        SETTINGS["name_only_cap"],
    )
    records = [{k: _num(v) for k, v in r.items()} for r in cands.to_dict(orient="records")]

    GOLDEN.mkdir(exist_ok=True)
    out = {
        "settings": SETTINGS,
        "ddl_map": {**src_ddl, **tgt_ddl},
        "feature_columns": list(payload["feature_columns"]),
        "candidates": records,
    }
    (GOLDEN / "score_candidates.json").write_text(
        json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    meta = {
        "generated_by": "tests/characterisation/mapping/make_golden.py",
        "active_model": Path(model_path).name,
        "source_sha256": {f: hashlib.sha256((original / f).read_bytes()).hexdigest() for f in SOURCES},
        "python": sys.version.split()[0],
        "numpy": numpy.__version__,
        "pandas": pandas.__version__,
        "scikit_learn": sklearn.__version__,
    }
    (GOLDEN / "_meta.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{len(records)} candidates written to {GOLDEN}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
