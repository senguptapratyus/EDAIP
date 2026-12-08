"""Record golden outputs from the ORIGINAL DQ_Validator code (characterisation baseline).

Run with an environment that has pandas 2.2.3 (the behaviour the original README describes),
python-dateutil 2.9.0.post0, numpy, PyYAML, requests and openpyxl, pointing at a COPY of
DQ_Validator (never the original folder: importing it would write __pycache__ there):

    <py-with-pandas-2.2.3> tests/characterisation/dq/make_golden.py --original <copy of DQ_Validator>

Safety: the LLM is disabled (config enabled: false, GROQ_API_KEY removed, python-dotenv stubbed
so no .env is ever read), and the code runs in a temporary working directory, so all files the
original writes go there. The golden JSON records the SHA-256 of every source file it ran.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIXTURES = HERE.parents[1] / "fixtures" / "dq"
GOLDEN = HERE / "golden"
SOURCES = ["assessment_first_pipeline.py", "rules_engine/default_cleaning.py", "llm/llm_client.py"]


def _isolate(original: Path) -> None:
    sys.dont_write_bytecode = True
    os.environ.pop("GROQ_API_KEY", None)
    stub = types.ModuleType("dotenv")
    stub.load_dotenv = lambda *a, **k: False  # type: ignore[attr-defined]
    sys.modules["dotenv"] = stub
    sys.path.insert(0, str(original))


def _plain(obj):
    """JSON-safe, deterministic: numpy scalars -> Python, floats rounded to 9 places."""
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


def _report_core(report: dict) -> dict:
    keep = (
        "summary",
        "column_profiles",
        "column_types",
        "violations_by_dimension",
        "violations_by_column",
        "assessment_rule_results",
    )
    return _plain({k: report[k] for k in keep})


def run(original: Path) -> dict:
    import pandas as pd
    from assessment_first_pipeline import DQAssessmentFirst  # type: ignore[import-not-found]

    work = Path(tempfile.mkdtemp(prefix="dq_golden_"))
    (work / "config").mkdir()
    (work / "config" / "local.yaml").write_text("llm:\n  enabled: false\n", encoding="utf-8")
    os.chdir(work)

    csv_path = FIXTURES / "customers_messy.csv"
    xlsx_path = work / "customers_messy.xlsx"
    pd.read_csv(csv_path, dtype=str).to_excel(xlsx_path, index=False)
    assessment_rules = json.loads((FIXTURES / "assessment_rules.json").read_text(encoding="utf-8"))
    cleaning_rules_path = str(FIXTURES / "cleaning_rules.json")

    def pipeline(data: Path, with_rules: bool):
        p = DQAssessmentFirst(data_path=str(data))
        assert not p.llm_client.available, "LLM must be off for the baseline"
        p.fast_mode = True
        p.load_data()
        p.load_and_interpret_rules(None)
        if with_rules:
            p.assessment_rules = {str(k): str(v) for k, v in assessment_rules.items() if str(v).strip()}
        p.profile_data()
        p.detect_violations()
        report = p.generate_assessment_report()
        return p, report

    def clean(data: Path, dedup: str, custom: bool) -> dict:
        p, _ = pipeline(data, with_rules=False)
        if custom:
            p.load_and_interpret_rules(cleaning_rules_path)
        p.perform_cleansing(dedup_method=dedup, preview=True)
        out = Path(p.cleaned_file)
        summary = json.loads(out.with_name(out.stem + "_summary.json").read_text(encoding="utf-8"))
        for key in ("cleaned_file", "changes_file", "dropped_file"):
            summary.pop(key)
        return {
            "summary": _plain(summary),
            "cleaned_csv": out.read_text(encoding="utf-8"),
            "changes_csv": out.with_name(out.stem + "_changes.csv").read_text(encoding="utf-8"),
            "dropped_csv": out.with_name(out.stem + "_dropped.csv").read_text(encoding="utf-8"),
        }

    results = {
        "assess_csv": _report_core(pipeline(csv_path, with_rules=False)[1]),
        "assess_csv_rules": _report_core(pipeline(csv_path, with_rules=True)[1]),
        "assess_xlsx": _report_core(pipeline(xlsx_path, with_rules=False)[1]),
        "clean_default_keep-first": clean(csv_path, "keep-first", custom=False),
        "clean_default_keep-last": clean(csv_path, "keep-last", custom=False),
        "clean_default_remove-all": clean(csv_path, "remove-all", custom=False),
        "clean_custom_keep-first": clean(csv_path, "keep-first", custom=True),
        "clean_default_xlsx": clean(xlsx_path, "keep-first", custom=False),
    }
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--original", required=True, type=Path, help="path to a COPY of DQ_Validator")
    args = parser.parse_args()
    original = args.original.resolve()
    _isolate(original)

    import dateutil
    import numpy
    import pandas

    meta = {
        "generated_by": "tests/characterisation/dq/make_golden.py",
        "source_sha256": {f: hashlib.sha256((original / f).read_bytes()).hexdigest() for f in SOURCES},
        "python": sys.version.split()[0],
        "pandas": pandas.__version__,
        "numpy": numpy.__version__,
        "python_dateutil": dateutil.__version__,
        "llm": "disabled",
    }
    results = run(original)
    GOLDEN.mkdir(exist_ok=True)
    for name, data in results.items():
        (GOLDEN / f"{name}.json").write_text(
            json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8"
        )
    (GOLDEN / "_meta.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {len(results)} golden files to {GOLDEN}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
