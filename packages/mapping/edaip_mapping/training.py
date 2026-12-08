"""Train and evaluate a mapping model version (docs/DQ_IMAP_PLAN.md sections 2.2 and 2.6)."""

from __future__ import annotations

from typing import Any

import numpy as np

from .model import LogisticModel, evaluate, fit_logistic, rows_digest
from .signals import FEATURES


def train_model(
    X: np.ndarray,
    y: np.ndarray,
    *,
    C: float,
    version: str,
    kind: str,
    bins: int,
    sample_weight: np.ndarray | None = None,
    holdout: tuple[np.ndarray, np.ndarray] | None = None,
    parent_version: str | None = None,
    snapshot: dict[str, Any] | None = None,
) -> LogisticModel:
    if X.shape[1] != len(FEATURES):
        raise ValueError("feature matrix does not match FEATURES")
    if len(np.unique(y)) < 2:
        raise ValueError("training needs both correct and wrong examples")
    coef, intercept = fit_logistic(X, y, C=C, sample_weight=sample_weight)
    model = LogisticModel(version, kind, FEATURES, tuple(float(c) for c in coef), intercept)
    metrics: dict[str, Any] = {"train": evaluate(y, model.predict(X), bins=bins)}
    if holdout is not None and len(holdout[1]):
        metrics["holdout"] = evaluate(holdout[1], model.predict(holdout[0]), bins=bins)
    snap = {
        **(snapshot or {}),
        "rows": len(y),
        "positives": int(y.sum()),
        "negatives": int(len(y) - y.sum()),
        "rows_sha256": rows_digest(X, y, sample_weight),
        "C": C,
    }
    return LogisticModel(
        version=version,
        kind=kind,
        feature_names=FEATURES,
        coefficients=model.coefficients,
        intercept=model.intercept,
        metrics=metrics,
        training_snapshot=snap,
        parent_version=parent_version,
    )
