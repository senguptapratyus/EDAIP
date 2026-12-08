"""Mapping prior (model version 0): learned from the synthetic corpus, never hand-set.

``build_prior`` turns the generator's labelled schema pairs (``edaip_synth.corpus``) into signal
rows (every source column x every target column, label 1 for the answer-key pair), and fits the
logistic regression. Reproducible: same seeds and config, same coefficients (a test checks it).
It is never trained on Kaggle data, which is used to test it. Run scripts/train_mapping_prior.py
to rebuild ``edaip_mapping/models/prior_v0.json``.
"""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import pandas as pd

import edaip_dq
import edaip_synth
from app.core.config_store import Lookup
from app.services.mapping import semantic_types
from edaip_mapping.model import LogisticModel
from edaip_mapping.scoring import MappingSettings, feature_matrix, pair_table, profiles
from edaip_mapping.training import train_model

PRIOR_VERSION = "prior-v0"


def labelled_pairs(
    pair: edaip_synth.SchemaPair, settings: MappingSettings, dq: edaip_dq.DQSettings
) -> tuple[pd.DataFrame, np.ndarray]:
    sem = {**semantic_types(pair.source, dq), **semantic_types(pair.target, dq)}
    src = profiles(pair.source, settings, sem)
    tgt = profiles(pair.target, settings, sem)
    pairs = pair_table(src, tgt, settings)
    key = pair.answer_key.dropna(subset=["target_column"])
    truth = set(zip(key.source_table, key.source_column, key.target_table, key.target_column, strict=True))
    y = np.array(
        [
            (r.source_table, r.source_column, r.target_table, r.target_column) in truth
            for r in pairs.itertuples(index=False)
        ],
        dtype=float,
    )
    return pairs, y


def corpus_rows(
    seeds: Iterable[int], settings: MappingSettings, dq: edaip_dq.DQSettings, *, rows: int
) -> tuple[np.ndarray, np.ndarray, list[int]]:
    Xs, ys, origin = [], [], []
    for pair in edaip_synth.corpus(list(seeds), rows=rows):
        pairs, y = labelled_pairs(pair, settings, dq)
        Xs.append(feature_matrix(pairs))
        ys.append(y)
        origin += [pair.seed] * len(y)
    return np.vstack(Xs), np.concatenate(ys), origin


def build_prior(
    get: Lookup, seeds: Iterable[int] = edaip_synth.PRIOR_SEEDS, *, rows: int = 120
) -> LogisticModel:
    """Fit the prior on the corpus. The newest ``holdout_share`` of seeds is held out for metrics."""
    settings = MappingSettings.from_lookup(get)
    dq = edaip_dq.DQSettings.from_lookup(get)
    seeds = list(seeds)
    n_hold = max(1, round(len(seeds) * float(get("mapping.retrain.holdout_share"))))
    train_seeds, hold_seeds = seeds[:-n_hold], seeds[-n_hold:]
    X, y, _ = corpus_rows(train_seeds, settings, dq, rows=rows)
    Xh, yh, _ = corpus_rows(hold_seeds, settings, dq, rows=rows)
    return train_model(
        X,
        y,
        C=float(get("mapping.lr.C")),
        version=PRIOR_VERSION,
        kind="prior",
        bins=int(get("mapping.calibration.bins")),
        holdout=(Xh, yh),
        snapshot={
            "source": "edaip_synth.corpus (synthetic, Faker)",
            "train_seeds": [train_seeds[0], train_seeds[-1]],
            "holdout_seeds": [hold_seeds[0], hold_seeds[-1]],
            "rows_per_table": rows,
        },
    )
