from typing import Dict, Tuple, List
import pandas as pd
import numpy as np
import random

from .io_utils import parse_ddl, load_csvs  # EDAIP: flattened package layout
from .text_sim import string_similarity, normalize_name  # EDAIP: flattened package layout
from .profiler import profile_all, profile_tables


# -------------------------------------------------------------------
# Helper utilities
# -------------------------------------------------------------------

def _dtype_family(dtype: str) -> str:
    """
    Normalize DB datatypes into coarse families.
    Used for metadata-only compatibility.
    """
    if not dtype:
        return "other"
    d = dtype.lower()
    if any(k in d for k in ["int", "decimal", "numeric", "float", "double"]):
        return "number"
    if any(k in d for k in ["char", "varchar", "text", "string"]):
        return "text"
    if "date" in d or "time" in d:
        return "date"
    return "other"


def _len_from_dtype(dtype: str) -> int:
    """
    Extract length from DDL types like varchar(50).
    """
    if not dtype:
        return 0
    import re
    m = re.search(r"\((\d+)", dtype)
    return int(m.group(1)) if m else 0


def _has_real_data(df: pd.DataFrame, col: str) -> bool:
    """
    True only if dataframe has non-null values for a column.
    Critical for metadata-only fallback.
    """
    return (
        df is not None
        and col in df.columns
        and not df[col].dropna().empty
    )


# -------------------------------------------------------------------
# Data-based feature helpers (SAFE-GUARDED)
# -------------------------------------------------------------------

def _extra_data_features(
    s_vals: pd.Series,
    t_vals: pd.Series
) -> Dict[str, float]:
    """
    Value-based similarity features.
    Automatically disabled when data is missing.
    """
    feats = {
        "value_overlap": 0.0,
        "mean_diff": 0.0,
        "std_diff": 0.0,
        "avg_strlen_diff": 0.0,
    }

    try:
        s_vals = s_vals.dropna()
        t_vals = t_vals.dropna()

        if s_vals.empty or t_vals.empty:
            return feats

        s_sample = s_vals.sample(min(200, len(s_vals)), random_state=42)
        t_sample = t_vals.sample(min(200, len(t_vals)), random_state=42)

        # Jaccard overlap
        s_set, t_set = set(map(str, s_sample)), set(map(str, t_sample))
        feats["value_overlap"] = len(s_set & t_set) / max(1, len(s_set | t_set))

        # Numeric stats
        if (
            pd.api.types.is_numeric_dtype(s_sample)
            and pd.api.types.is_numeric_dtype(t_sample)
        ):
            feats["mean_diff"] = abs(s_sample.mean() - t_sample.mean())
            feats["std_diff"] = abs(s_sample.std() - t_sample.std())

        # String length comparison
        # EDAIP: kept as-is. Under pandas 3 text columns are "str", not "object", so this branch never
        # runs; the bundled model was trained that way, so changing it would change every score.
        if s_sample.dtype == "object" or t_sample.dtype == "object":
            s_len = s_sample.astype(str).str.len().mean()
            t_len = t_sample.astype(str).str.len().mean()
            feats["avg_strlen_diff"] = abs(s_len - t_len)

    except Exception:
        pass

    return feats


def _pattern_score(s_vals: pd.Series, t_vals: pd.Series) -> float:
    """
    Distribution-level similarity.
    Returns 0.0 safely when data is unavailable.
    """
    if s_vals is None or t_vals is None:
        return 0.0
    if s_vals.empty or t_vals.empty:
        return 0.0

    try:
        if (
            pd.api.types.is_numeric_dtype(s_vals)
            and pd.api.types.is_numeric_dtype(t_vals)
        ):
            mean_diff = abs(s_vals.mean() - t_vals.mean())
            std_diff = abs(s_vals.std() - t_vals.std())
            denom = max(s_vals.max(), t_vals.max(), 1) + 1e-5
            return max(0.0, 1.0 - (mean_diff + std_diff) / denom)

        elif s_vals.dtype == "object" or t_vals.dtype == "object":
            s_len = s_vals.astype(str).str.len()
            t_len = t_vals.astype(str).str.len()
            denom = max(s_len.mean(), t_len.mean(), 1)
            return max(0.0, 1.0 - abs(s_len.mean() - t_len.mean()) / denom)

    except Exception:
        return 0.0

    return 0.0


# -------------------------------------------------------------------
# Core feature computation per column pair
# -------------------------------------------------------------------

def _pair_features(
    s_tbl: str,
    s_col: str,
    t_tbl: str,
    t_col: str,
    ddl_map: Dict,
    prof_src: Dict,
    prof_tgt: Dict,
    s_df: pd.DataFrame = None,
    t_df: pd.DataFrame = None,
) -> Dict[str, float]:
    """
    Compute feature vector for a (source_column, target_column) pair.
    Fully safe for metadata-only runs.
    """

    # -----------------------------
    # Name similarity (always on)
    # -----------------------------
    fuzzy = string_similarity(s_col, t_col)
    norm_eq = 1.0 if normalize_name(s_col) == normalize_name(t_col) else 0.0

    # -----------------------------
    # DDL-based metadata
    # -----------------------------
    s_dt = ddl_map.get(s_tbl, {}).get(s_col)
    t_dt = ddl_map.get(t_tbl, {}).get(t_col)

    type_match = (
        1.0
        if s_dt and t_dt and _dtype_family(s_dt) == _dtype_family(t_dt)
        else 0.0
    )

    len_diff = abs(_len_from_dtype(s_dt) - _len_from_dtype(t_dt))

    # -----------------------------
    # Profiling metadata (safe)
    # -----------------------------
    sprof = prof_src.get(s_tbl, {}).get(s_col, {})
    tprof = prof_tgt.get(t_tbl, {}).get(t_col, {})

    null_gap = abs(
        (sprof.get("null_ratio", 0.0) or 0.0)
        - (tprof.get("null_ratio", 0.0) or 0.0)
    )

    uniq_gap = abs(
        (sprof.get("distinct_count", 0) or 0)
        - (tprof.get("distinct_count", 0) or 0)
    )

    s_top = set(sprof.get("top_values", []) or [])
    t_top = set(tprof.get("top_values", []) or [])

    top_overlap = (
        float(len(s_top & t_top) / max(1, len(s_top | t_top)))
        if (s_top or t_top)
        else 0.0
    )

    # -----------------------------
    # Data-based features (guarded)
    # -----------------------------
    extra_feats = {}
    if _has_real_data(s_df, s_col) and _has_real_data(t_df, t_col):
        extra_feats = _extra_data_features(
            s_df[s_col],
            t_df[t_col]
        )

    pattern_score = 0.0
    if _has_real_data(s_df, s_col) and _has_real_data(t_df, t_col):
        pattern_score = _pattern_score(
            s_df[s_col],
            t_df[t_col]
        )

    # -----------------------------
    # Semantic score (baseline)
    # -----------------------------
    semantic_score = fuzzy

    return {
        "fuzzy_name": float(fuzzy),
        "name_exact_norm": float(norm_eq),
        "dtype_compat": float(type_match),
        "len_diff": float(len_diff),
        "null_gap": float(null_gap),
        "uniq_gap": float(uniq_gap),
        "top_overlap": float(top_overlap),
        "value_overlap": extra_feats.get("value_overlap", 0.0),
        "mean_diff": extra_feats.get("mean_diff", 0.0),
        "std_diff": extra_feats.get("std_diff", 0.0),
        "avg_strlen_diff": extra_feats.get("avg_strlen_diff", 0.0),
        "semantic_score": float(semantic_score),
        "pattern_score": float(pattern_score),
    }


# -------------------------------------------------------------------
# Feature matrix builder (TRAIN / PREDICT)
# -------------------------------------------------------------------

def build_feature_matrix(
    cfg,
    synonyms: Dict[str, list],
    sample_rows: int = 1000,
    negative_ratio: int = None,
) -> Tuple[pd.DataFrame, pd.Series, pd.DataFrame]:

    negative_ratio = (
        cfg.train.negative_ratio
        if negative_ratio is None
        else negative_ratio
    )

    # -----------------------------
    # Load metadata
    # -----------------------------
    ddl_map = parse_ddl(cfg.paths.ddl_path)

    # -----------------------------
    # Load CSV samples (may be empty)
    # -----------------------------
    src_tables = load_csvs(
        cfg.paths.source_root,
        cfg.paths.source_files,
        nrows=sample_rows,
    )
    tgt_tables = load_csvs(
        cfg.paths.target_root,
        cfg.paths.target_files,
        nrows=sample_rows,
    )

    # -----------------------------
    # Metadata-only fallback
    # -----------------------------
    if not src_tables:
        src_tables = {
            tbl: pd.DataFrame(columns=list(cols.keys()))
            for tbl, cols in ddl_map.items()
        }

    if not tgt_tables:
        tgt_tables = {
            tbl: pd.DataFrame(columns=list(cols.keys()))
            for tbl, cols in ddl_map.items()
        }

    # -----------------------------
    # Profiling (safe for empty)
    # -----------------------------
    prof_src = profile_all(
        cfg.paths.source_root,
        cfg.paths.source_files,
        sample_rows=sample_rows,
    )
    prof_tgt = profile_all(
        cfg.paths.target_root,
        cfg.paths.target_files,
        sample_rows=sample_rows,
    )

    return build_feature_matrix_from_tables(
        src_tables,
        tgt_tables,
        ddl_map,
        synonyms,
        negative_ratio=negative_ratio,
        random_state=cfg.train.random_state,
        prof_src=prof_src,
        prof_tgt=prof_tgt,
    )


def build_feature_matrix_from_tables(
    src_tables: Dict[str, pd.DataFrame],
    tgt_tables: Dict[str, pd.DataFrame],
    ddl_map: Dict[str, Dict[str, str]],
    synonyms: Dict[str, list],
    negative_ratio: float = 3,
    random_state: int = 42,
    prof_src: Dict = None,
    prof_tgt: Dict = None,
    hard_negatives: Dict[str, list] = None,
) -> Tuple[pd.DataFrame, pd.Series, pd.DataFrame]:
    """
    Build the training matrix from tables already loaded in memory
    (CSV files, a database, ...). Profiles are computed from the tables
    when not supplied.

    hard_negatives: optional {"SRC_TABLE::COL": ["TGT_TABLE::COL", ...]} of
    pairs known NOT to match (e.g. same column name in an unrelated table).
    They are added on top of the random negatives.
    """
    if prof_src is None:
        prof_src = profile_tables(src_tables)
    if prof_tgt is None:
        prof_tgt = profile_tables(tgt_tables)

    # -----------------------------
    # Enumerate ALL columns (even empty)
    # -----------------------------
    src_cols = [
        (tbl, col)
        for tbl, df in src_tables.items()
        for col in df.columns
    ]

    tgt_cols = [
        (tbl, col)
        for tbl, df in tgt_tables.items()
        for col in df.columns
    ]

    rows: List[Dict] = []
    labels: List[int] = []

    # -----------------------------
    # Positive samples
    # -----------------------------
    for src_key, tgt_list in (synonyms or {}).items():
        try:
            s_tbl, s_col = src_key.split("::", 1)
        except Exception:
            continue

        for tgt_key in tgt_list:
            try:
                t_tbl, t_col = tgt_key.split("::", 1)
            except Exception:
                continue

            feats = _pair_features(
                s_tbl,
                s_col,
                t_tbl,
                t_col,
                ddl_map,
                prof_src,
                prof_tgt,
                src_tables.get(s_tbl),
                tgt_tables.get(t_tbl),
            )

            rows.append({
                "source_table": s_tbl,
                "source_column": s_col,
                "target_table": t_tbl,
                "target_column": t_col,
                **feats,
            })
            labels.append(1)

    # -----------------------------
    # Explicit (hard) negative samples
    # -----------------------------
    n_pos = len(labels)
    for src_key, tgt_list in (hard_negatives or {}).items():
        s_tbl, _, s_col = src_key.partition("::")
        for tgt_key in tgt_list:
            t_tbl, _, t_col = tgt_key.partition("::")
            if not s_col or not t_col:
                continue
            feats = _pair_features(
                s_tbl, s_col, t_tbl, t_col, ddl_map, prof_src, prof_tgt,
                src_tables.get(s_tbl), tgt_tables.get(t_tbl),
            )
            rows.append({
                "source_table": s_tbl,
                "source_column": s_col,
                "target_table": t_tbl,
                "target_column": t_col,
                **feats,
            })
            labels.append(0)

    # -----------------------------
    # Negative samples
    # -----------------------------
    rng = random.Random(random_state)

    neg_needed = (
        int(n_pos * negative_ratio)
        if n_pos
        else max(100, (len(src_cols) * len(tgt_cols)) // 50)
    )

    for _ in range(neg_needed):
        if not src_cols or not tgt_cols:
            break

        s_tbl, s_col = src_cols[rng.randrange(len(src_cols))]
        t_tbl, t_col = tgt_cols[rng.randrange(len(tgt_cols))]

        src_key = f"{s_tbl}::{s_col}"
        tgt_key = f"{t_tbl}::{t_col}"

        if (
            src_key in (synonyms or {})
            and tgt_key in (synonyms or {}).get(src_key, [])
        ):
            continue

        feats = _pair_features(
            s_tbl,
            s_col,
            t_tbl,
            t_col,
            ddl_map,
            prof_src,
            prof_tgt,
            src_tables.get(s_tbl),
            tgt_tables.get(t_tbl),
        )

        rows.append({
            "source_table": s_tbl,
            "source_column": s_col,
            "target_table": t_tbl,
            "target_column": t_col,
            **feats,
        })
        labels.append(0)

    if not rows:
        return pd.DataFrame(), pd.Series(dtype=int), pd.DataFrame()

    # -----------------------------
    # Final matrices
    # -----------------------------
    full = pd.DataFrame(rows)
    y = pd.Series(labels, name="label")

    feature_cols = [
        "fuzzy_name",
        "name_exact_norm",
        "dtype_compat",
        "len_diff",
        "null_gap",
        "uniq_gap",
        "top_overlap",
        "value_overlap",
        "mean_diff",
        "std_diff",
        "avg_strlen_diff",
        "semantic_score",
        "pattern_score",
    ]

    X = full[feature_cols].astype(float).fillna(0.0)

    return X, y, full



def build_features(cfg, synonyms, sample_rows: int = 1000):
    """
    Backward-compatible wrapper.
    """
    return build_feature_matrix(cfg, synonyms, sample_rows)
