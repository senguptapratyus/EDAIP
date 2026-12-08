"""Kaggle Olist Brazilian E-Commerce as a mapping/DQ test set (docs/DQ_IMAP_PLAN.md section 5.2).

Reads only the files downloaded with the Kaggle API into ``data/external/olist/`` (git-ignored,
licence CC BY-NC-SA 4.0). Nothing is generated: if the files are missing, ``OlistMissing`` is raised.

The target is a hand-written warehouse schema (``tests/fixtures/olist/answer_key.csv``) with
different names. Its rows are real Olist rows that are *not* in the source sample: each table is
split by a hash of its first column, so the warehouse holds earlier loads and the source is a new
one, like a real incremental load.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd

from .generate import SchemaPair

REPO = Path(__file__).resolve().parents[3]
DATA_DIR = REPO / "data" / "external" / "olist"
ANSWER_KEY = REPO / "tests" / "fixtures" / "olist" / "answer_key.csv"
LICENCE = "CC BY-NC-SA 4.0"
SOURCE_URL = "https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce"


class OlistMissing(FileNotFoundError):
    pass


def _table_name(path: Path) -> str:
    return path.stem.removeprefix("olist_").removesuffix("_dataset")


def raw_tables(data_dir: Path = DATA_DIR) -> dict[str, pd.DataFrame]:
    """Every Olist file as it comes (text columns kept as read)."""
    files = sorted(data_dir.glob("*.csv"))
    if not files:
        raise OlistMissing(
            f"Olist is not in {data_dir}. Download it with the Kaggle API "
            "(KAGGLE_USERNAME/KAGGLE_KEY or a Kaggle API token); nothing is substituted."
        )
    # read as text, like uploaded CSVs (csv_typing.read_csv_as_text): only empty cells are missing
    return {
        _table_name(f): pd.read_csv(f, dtype=str, keep_default_na=False, na_values=[""], encoding="utf-8-sig")
        for f in files
    }


def _half(df: pd.DataFrame, parity: int) -> pd.DataFrame:
    keys = df.iloc[:, 0].astype(str)
    h = keys.map(lambda v: int(hashlib.md5(v.encode(), usedforsecurity=False).hexdigest()[:8], 16) % 2)
    return df[h == parity]


def answer_key() -> pd.DataFrame:
    key = pd.read_csv(ANSWER_KEY, dtype=str, keep_default_na=False)
    key["ambiguous"] = key["ambiguous"].str.lower() == "true"
    for c in ("target_table", "target_column"):
        key[c] = key[c].replace("", None)
    return key


def schema_pair(rows: int = 2000, seed: int = 0, data_dir: Path = DATA_DIR) -> SchemaPair:
    """Source = a sample of one half of each Olist table; target = the warehouse schema filled
    from the other half. ``rows`` caps each side per table."""
    raw = raw_tables(data_dir)
    key = answer_key()
    source: dict[str, pd.DataFrame] = {}
    target_parts: dict[str, dict[str, pd.Series]] = {}
    for name, df in raw.items():
        src, tgt = _half(df, 0), _half(df, 1)
        src = src.sample(min(rows, len(src)), random_state=seed).reset_index(drop=True)
        tgt = tgt.sample(min(rows, len(tgt)), random_state=seed).reset_index(drop=True)
        source[name] = src
        for r in key[(key.source_table == name) & key.target_table.notna()].itertuples():
            target_parts.setdefault(str(r.target_table), {})[str(r.target_column)] = tgt[r.source_column]
    target = {t: pd.DataFrame(cols) for t, cols in target_parts.items()}
    missing = set(zip(key.source_table, key.source_column, strict=True)) ^ {
        (t, c) for t, df in source.items() for c in df.columns
    }
    if missing:
        raise ValueError(f"answer key and Olist files disagree on columns: {sorted(missing)}")
    return SchemaPair(seed=seed, kind="olist", source=source, target=target, answer_key=key)
