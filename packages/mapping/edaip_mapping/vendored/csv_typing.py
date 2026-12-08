"""CSV typing helpers copied verbatim from IMAP-clean ingestion/neon_dataset.py.

EDAIP: extracted into their own module. In the original they sit in a file that imports psycopg2,
python-dotenv (calling load_dotenv() at import) and the Neon DB client at module level, so they
could not be used without a database driver. The function bodies are unchanged.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd

_INT_RE = re.compile(r"^[+-]?(0|[1-9]\d*)$")
_FLOAT_RE = re.compile(r"^[+-]?(\d+\.\d*|\.\d+|\d+)([eE][+-]?\d+)?$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(:\d{2}(\.\d+)?)?$")

PG_INT_MAX = 2**63 - 1


def infer_pg_type(values: pd.Series) -> str:
    """
    Infer a Postgres type from string values (NULLs already removed).
    Leading-zero codes stay text so values are not altered.
    """
    s = values.dropna()
    if s.empty:
        return "TEXT"
    if s.map(lambda v: bool(_INT_RE.match(v))).all():
        if s.map(lambda v: abs(int(v)) <= PG_INT_MAX).all():
            return "BIGINT"
        return "NUMERIC"
    if s.map(lambda v: bool(_FLOAT_RE.match(v))).all() and not s.str.match(r"^0\d").any():
        return "DOUBLE PRECISION"
    if s.map(lambda v: bool(_DATE_RE.match(v))).all():
        return "DATE"
    if s.map(lambda v: bool(_TS_RE.match(v) or _DATE_RE.match(v))).all():
        return "TIMESTAMP"
    max_len = int(s.str.len().max())
    return f"VARCHAR({max(1, max_len)})"


def read_csv_as_text(path: Path) -> pd.DataFrame:
    """Read every cell as text; only empty cells become NULL."""
    return pd.read_csv(
        path,
        dtype=str,
        keep_default_na=False,
        na_values=[""],
        encoding_errors="replace",
    )


def _coerce(df: pd.DataFrame, columns: List[dict]) -> pd.DataFrame:
    for c in columns:
        name, t = c["name"], c["pg_type"].upper()
        if name not in df.columns:
            continue
        if t in ("BIGINT", "NUMERIC", "DOUBLE PRECISION"):
            df[name] = pd.to_numeric(df[name], errors="coerce")
            if t == "BIGINT":
                df[name] = df[name].astype("Int64")
        elif t in ("DATE", "TIMESTAMP"):
            df[name] = pd.to_datetime(df[name], errors="coerce")
    return df


def frames_from_csv_text(frames: Dict[str, pd.DataFrame]) -> Tuple[Dict[str, pd.DataFrame], Dict[str, Dict[str, str]]]:
    """
    Type text-only DataFrames (e.g. uploaded CSVs read with read_csv_as_text)
    the same way the loader types database columns.
    Returns (typed tables, ddl_map).
    """
    tables: Dict[str, pd.DataFrame] = {}
    ddl_map: Dict[str, Dict[str, str]] = {}
    for name, df in frames.items():
        columns = [{"name": str(c), "pg_type": infer_pg_type(df[c])} for c in df.columns]
        tables[name] = _coerce(df.copy(), columns)
        ddl_map[name] = {c["name"]: c["pg_type"] for c in columns}
    return tables, ddl_map
