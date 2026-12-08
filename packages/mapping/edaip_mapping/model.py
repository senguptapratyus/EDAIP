"""Logistic regression for mapping v2, stored as JSON (docs/DQ_IMAP_PLAN.md section 2.2).

Fitted with iteratively reweighted least squares (Newton's method) and an L2 penalty
(strength ``1 / C``, C from config). The intercept is not penalised. Deterministic: same rows and
weights give the same coefficients. No pickle anywhere: a model is plain numbers.

The solver constants below are numerical settings of the algorithm, not tuning values.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np

# Solver constants (numerical, class X in the audit): Newton steps and convergence tolerance.
MAX_ITER = 100
TOL = 1e-10
# Probabilities are clipped this far from 0 and 1 only inside the log-loss, to keep it finite.
LOG_EPS = 1e-15


def _sigmoid(z: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(z, -500, 500)))


@dataclass(frozen=True)
class LogisticModel:
    version: str
    kind: str  # prior | client
    feature_names: tuple[str, ...]
    coefficients: tuple[float, ...]
    intercept: float
    metrics: dict[str, Any] = field(default_factory=dict)
    training_snapshot: dict[str, Any] = field(default_factory=dict)
    parent_version: str | None = None

    def logits(self, X: np.ndarray) -> np.ndarray:
        return X @ np.asarray(self.coefficients) + self.intercept

    def predict(self, X: np.ndarray) -> np.ndarray:
        """Raw probabilities. Callers turn them into confidences with ``confidence.finalise``."""
        return _sigmoid(self.logits(X))

    def contributions(self, x: Sequence[float]) -> dict[str, float]:
        """Exact per-feature contribution to the logit (coefficient x value), plus the intercept."""
        out = {n: c * float(v) for n, c, v in zip(self.feature_names, self.coefficients, x, strict=True)}
        out["(intercept)"] = self.intercept
        return out

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "kind": self.kind,
            "parent_version": self.parent_version,
            "feature_names": list(self.feature_names),
            "coefficients": dict(zip(self.feature_names, self.coefficients, strict=True)),
            "intercept": self.intercept,
            "metrics": self.metrics,
            "training_snapshot": self.training_snapshot,
        }

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> LogisticModel:
        names = tuple(d["feature_names"])
        coefs = d["coefficients"]
        return cls(
            version=str(d["version"]),
            kind=str(d["kind"]),
            feature_names=names,
            coefficients=tuple(float(coefs[n]) for n in names),
            intercept=float(d["intercept"]),
            metrics=dict(d.get("metrics") or {}),
            training_snapshot=dict(d.get("training_snapshot") or {}),
            parent_version=d.get("parent_version"),
        )


def fit_logistic(
    X: np.ndarray, y: np.ndarray, *, C: float, sample_weight: np.ndarray | None = None
) -> tuple[np.ndarray, float]:
    if C <= 0:
        raise ValueError("C must be > 0")
    n, d = X.shape
    w = np.ones(n) if sample_weight is None else np.asarray(sample_weight, dtype=float)
    A = np.hstack([X, np.ones((n, 1))])
    beta = np.zeros(d + 1)
    penalty = np.full(d + 1, 1.0 / C)
    penalty[-1] = 0.0  # intercept is not penalised
    for _ in range(MAX_ITER):
        p = _sigmoid(A @ beta)
        grad = A.T @ (w * (p - y)) + penalty * beta
        H = (A * (w * p * (1 - p))[:, None]).T @ A + np.diag(penalty)
        # Tiny ridge on the intercept diagonal keeps H invertible on separable data.
        H[-1, -1] += 1e-12
        step = np.linalg.solve(H, grad)
        beta -= step
        if np.max(np.abs(step)) < TOL:
            break
    return beta[:-1], float(beta[-1])


# ----------------------------------------------------------------------------- metrics


def brier(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.mean((p - y) ** 2))


def log_loss(y: np.ndarray, p: np.ndarray) -> float:
    q = np.clip(p, LOG_EPS, 1 - LOG_EPS)
    return float(-np.mean(y * np.log(q) + (1 - y) * np.log(1 - q)))


def ece(y: np.ndarray, p: np.ndarray, bins: int) -> float:
    """Expected calibration error with equal-width bins."""
    edges = np.linspace(0.0, 1.0, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1]), 0, bins - 1)
    total = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            total += m.sum() / len(p) * abs(p[m].mean() - y[m].mean())
    return float(total)


def roc_auc(y: np.ndarray, p: np.ndarray) -> float | None:
    pos, neg = p[y == 1], p[y == 0]
    if len(pos) == 0 or len(neg) == 0:
        return None
    order = np.argsort(np.concatenate([pos, neg]), kind="mergesort")
    ranks = np.empty(len(order))
    allp = np.concatenate([pos, neg])[order]
    # average ranks for ties
    i = 0
    while i < len(allp):
        j = i
        while j + 1 < len(allp) and allp[j + 1] == allp[i]:
            j += 1
        ranks[order[i : j + 1]] = (i + j) / 2 + 1
        i = j + 1
    r_pos = ranks[: len(pos)].sum()
    return float((r_pos - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def evaluate(y: np.ndarray, p: np.ndarray, *, bins: int) -> dict[str, Any]:
    return {
        "n": len(y),
        "positives": int(y.sum()),
        "negatives": int(len(y) - y.sum()),
        "brier": brier(y, p),
        "log_loss": log_loss(y, p),
        "ece": ece(y, p, bins),
        "roc_auc": roc_auc(y, p),
    }


def rows_digest(X: np.ndarray, y: np.ndarray, w: np.ndarray | None = None) -> str:
    """SHA-256 of the training rows (rounded, so it is stable across platforms)."""
    h = hashlib.sha256()
    h.update(np.round(X, 12).tobytes())
    h.update(y.astype(np.int8).tobytes())
    if w is not None:
        h.update(np.round(w, 12).tobytes())
    return h.hexdigest()


def dumps(model: LogisticModel) -> str:
    def clean(o: Any) -> Any:
        if isinstance(o, float) and not math.isfinite(o):
            return None
        if isinstance(o, dict):
            return {k: clean(v) for k, v in o.items()}
        if isinstance(o, list):
            return [clean(v) for v in o]
        return o

    return json.dumps(clean(model.to_dict()), indent=2, sort_keys=False) + "\n"
