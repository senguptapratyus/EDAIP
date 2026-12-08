"""
Score source columns against target columns with the active model and pick
the best target for each source column.

Works on tables already in memory, so the caller decides where they come
from (Neon schema, uploaded CSVs, files on disk).

Scores
------
name_score   similarity of the column names (0..1)
ml_score     model probability that the *data* of the two columns agree
             (types, value patterns, profiles). Only available when both
             columns have data; otherwise NaN.
table_name_score  similarity of the table names, system prefixes ignored
match_score  what the dashboard ranks and thresholds on, a weighted blend:
               with data:    w_ml*ml_score + w_name*name_score + w_table*table_name_score
               without data: (w_name*name_score + w_table*table_name_score)
                             / (w_name + w_table) * name_only_cap   (unverified, capped)
"""

from __future__ import annotations

from collections import Counter
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

from .features import _has_real_data, _pair_features  # EDAIP: package-relative imports
from .profiler import profile_tables
from .text_sim import string_similarity


# -------------------------------------------------------------------
# Model
# -------------------------------------------------------------------

# EDAIP: load_active_model() moved to edaip_mapping/model_store.py: the registry's Windows-style
# relative paths are resolved with pathlib next to the registry file, and the pickle's SHA-256
# is checked before it is loaded.


# -------------------------------------------------------------------
# Table-name similarity (ignores a shared system prefix like LEG_ / LP_)
# -------------------------------------------------------------------

def common_prefix(table_names) -> str:
    """
    First underscore-separated token shared by most table names
    (e.g. 'LEG_' for LEG_AGENCY, LEG_CLAIM, ...). Empty if there is none.
    """
    names = [str(n) for n in table_names if "_" in str(n)]
    if len(names) < 2:
        return ""
    token, count = Counter(n.split("_", 1)[0] + "_" for n in names).most_common(1)[0]
    return token if count / len(table_names) >= 0.6 else ""


def _strip(name: str, prefix: str) -> str:
    return name[len(prefix):] if prefix and name.startswith(prefix) else name


def table_similarity(src_tbl: str, tgt_tbl: str, src_prefix: str = "", tgt_prefix: str = "") -> float:
    return string_similarity(_strip(src_tbl, src_prefix), _strip(tgt_tbl, tgt_prefix))


# -------------------------------------------------------------------
# Candidates + scoring
# -------------------------------------------------------------------

def _candidates(
    src_cols: List[Tuple[str, str]],
    tgt_cols: List[Tuple[str, str]],
    top_k: int,
    tbl_sim,
) -> List[Tuple[str, str, str, str]]:
    """
    Keep the top_k target columns per source column by column-name
    similarity; equal names are ordered by table-name similarity.
    """
    tgt_names = sorted({c for _, c in tgt_cols})
    by_name: Dict[str, List[Tuple[str, str]]] = {}
    for t_tbl, t_col in tgt_cols:
        by_name.setdefault(t_col, []).append((t_tbl, t_col))

    sim_cache: Dict[str, np.ndarray] = {}
    out = []
    for s_tbl, s_col in src_cols:
        if s_col not in sim_cache:
            sim_cache[s_col] = np.array([string_similarity(s_col, t) for t in tgt_names])
        sims = sim_cache[s_col]
        scored = [
            (float(sims[i]), tbl_sim(s_tbl, t_tbl), t_tbl, t_col)
            for i, name in enumerate(tgt_names)
            for t_tbl, t_col in by_name[name]
        ]
        scored.sort(key=lambda x: (-x[0], -x[1]))
        out.extend((s_tbl, s_col, t_tbl, t_col) for _, _, t_tbl, t_col in scored[:top_k])
    return out


def score_candidates(
    src_tables: Dict[str, pd.DataFrame],
    tgt_tables: Dict[str, pd.DataFrame],
    ddl_map: Dict[str, Dict[str, str]],
    payload: dict,
    top_k: int = 10,
    weights: Dict[str, float] = None,
    name_only_cap: float = 0.6,
) -> pd.DataFrame:
    """
    Every scored (source column, target column) candidate, ranked per source
    column (rank 1 = best).
    """
    out_cols = ["source_table", "source_column", "target_table", "predicted_target_column",
                "match_score", "ml_score", "name_score", "table_name_score", "evidence", "rank"]
    src_cols = [(t, c) for t, df in src_tables.items() for c in df.columns]
    tgt_cols = [(t, c) for t, df in tgt_tables.items() for c in df.columns]
    if not src_cols or not tgt_cols:
        return pd.DataFrame(columns=out_cols)

    sp, tp = common_prefix(list(src_tables)), common_prefix(list(tgt_tables))
    tsim_cache: Dict[Tuple[str, str], float] = {}

    def tbl_sim(a, b):
        if (a, b) not in tsim_cache:
            tsim_cache[(a, b)] = table_similarity(a, b, sp, tp)
        return tsim_cache[(a, b)]

    prof_src = profile_tables(src_tables)
    prof_tgt = profile_tables(tgt_tables)

    rows = []
    for s_tbl, s_col, t_tbl, t_col in _candidates(src_cols, tgt_cols, top_k, tbl_sim):
        s_df, t_df = src_tables.get(s_tbl), tgt_tables.get(t_tbl)
        feats = _pair_features(s_tbl, s_col, t_tbl, t_col, ddl_map, prof_src, prof_tgt, s_df, t_df)
        rows.append({
            "source_table": s_tbl, "source_column": s_col,
            "target_table": t_tbl, "predicted_target_column": t_col,
            "has_data": _has_real_data(s_df, s_col) and _has_real_data(t_df, t_col),
            "table_name_score": tbl_sim(s_tbl, t_tbl),
            **feats,
        })

    cand = pd.DataFrame(rows)
    cand["name_score"] = cand["fuzzy_name"]

    X = cand[payload["feature_columns"]].astype(float).fillna(0.0)
    ml = payload["model"].predict_proba(X)[:, 1]
    cand["ml_score"] = np.where(cand["has_data"], ml, np.nan)

    w = {"ml": 0.6, "name": 0.25, "table": 0.15, **(weights or {})}
    total = w["ml"] + w["name"] + w["table"]
    with_data = (w["ml"] * cand["ml_score"].fillna(0) + w["name"] * cand["name_score"]
                 + w["table"] * cand["table_name_score"]) / total
    name_only = (w["name"] * cand["name_score"] + w["table"] * cand["table_name_score"])         / max(w["name"] + w["table"], 1e-9) * name_only_cap
    cand["match_score"] = np.where(cand["has_data"], with_data, name_only)
    cand["evidence"] = np.where(cand["has_data"], "name + data", "name only (no data)")

    cand = cand.sort_values(
        ["source_table", "source_column", "match_score", "table_name_score"],
        ascending=[True, True, False, False],
    )
    cand["rank"] = cand.groupby(["source_table", "source_column"]).cumcount() + 1
    return cand[out_cols].reset_index(drop=True)


def generate_mappings(*args, **kwargs) -> pd.DataFrame:
    """Best target per source column (rank 1 of score_candidates)."""
    cand = score_candidates(*args, **kwargs)
    return cand[cand["rank"] == 1].drop(columns="rank").reset_index(drop=True)
