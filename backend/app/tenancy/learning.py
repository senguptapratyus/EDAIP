"""Mapping feedback loop (docs/DQ_IMAP_PLAN.md sections 2.2 and 2.6).

* :func:`record_decision` writes the review decision, its audit event and the feedback rows in one
  transaction (all or nothing). Approve -> label 1; reject -> label 0; modify ("map it to X
  instead") -> the proposed pair label 0 and the chosen pair label 1. Feedback rows are append-only.
  A source column maps to one target, so after approve or modify every OTHER candidate of that
  column is also wrong: those are written as ``implied`` label-0 rows from ``mapping.candidates``.
  Without them the feedback would hold only top-ranked pairs (mostly correct) and a retrained model
  would inflate every pair's confidence (measured: wrong pairs 0.14 -> 0.31 before this rule).
* :func:`retrain` trains a client model on the prior's rows plus the client's feedback. The prior's
  share of the total training weight is k / (k + n) (k = mapping.retrain.prior_strength, n = the
  client's feedback count), so with no feedback the model is the prior and the client's decisions
  take over as they accumulate. It is evaluated on the newest feedback (time-ordered hold-out) and
  promoted only if its log loss is no worse than the active model's on the same hold-out and its
  ECE is within mapping.promotion.max_ece. Every version is kept.
* :func:`active_model` returns the model to score with and whether it passed evaluation (D4).
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any

import numpy as np
from sqlalchemy import text

import edaip_dq
import edaip_synth
from app.core.config_store import Lookup
from app.core.settings import REPO_ROOT
from app.services import review
from app.services.mapping_prior import corpus_rows
from app.tenancy.phases import platform_config
from app.tenancy.service import TenantHandle
from edaip_mapping.model import LogisticModel, evaluate, rows_digest
from edaip_mapping.prior import load_prior
from edaip_mapping.scoring import MappingSettings
from edaip_mapping.signals import FEATURES
from edaip_mapping.training import train_model

CACHE_DIR = REPO_ROOT / "data" / "cache"


# ----------------------------------------------------------------------------- versions


def _store_version(conn: Any, m: LogisticModel, status: str, run_id: uuid.UUID | None) -> None:
    d = m.to_dict()
    conn.execute(
        text(
            "INSERT INTO mapping.model_versions (model_version_id, parent_version_id, kind, feature_set, "
            "coefficients, intercept, training_snapshot, metrics, status, run_id, promoted_at) VALUES "
            "(:v, :p, :k, CAST(:f AS jsonb), CAST(:c AS jsonb), :i, CAST(:s AS jsonb), CAST(:m AS jsonb), "
            ":st, :r, :pa) ON CONFLICT (model_version_id) DO NOTHING"
        ),
        {
            "v": m.version,
            "p": m.parent_version,
            "k": m.kind,
            "f": json.dumps(d["feature_names"]),
            "c": json.dumps(d["coefficients"]),
            "i": m.intercept,
            "s": json.dumps(m.training_snapshot, default=str),
            "m": json.dumps(m.metrics, default=str),
            "st": status,
            "r": run_id,
            "pa": datetime.now(UTC) if status == "active" else None,
        },
    )


def ensure_prior_registered(h: TenantHandle) -> None:
    prior = load_prior()
    with h.engine.begin() as conn:
        has_active = conn.execute(
            text("SELECT 1 FROM mapping.model_versions WHERE status = 'active'")
        ).first()
        _store_version(conn, prior, "candidate" if has_active else "active", None)


def _load(row: Any) -> LogisticModel:
    return LogisticModel.from_dict(
        {
            "version": row.model_version_id,
            "kind": row.kind,
            "parent_version": row.parent_version_id,
            "feature_names": row.feature_set,
            "coefficients": row.coefficients,
            "intercept": row.intercept,
            "metrics": row.metrics,
            "training_snapshot": row.training_snapshot,
        }
    )


@dataclass(frozen=True)
class ActiveModel:
    model: LogisticModel
    evaluated: bool  # D4: True only for the client's own promoted model


def active_model(h: TenantHandle) -> ActiveModel:
    with h.engine.connect() as conn:
        has_schema = conn.execute(text("SELECT to_regclass('mapping.model_versions')")).scalar()
        row = (
            conn.execute(text("SELECT * FROM mapping.model_versions WHERE status = 'active'")).first()
            if has_schema
            else None
        )
    if row is None:
        return ActiveModel(load_prior(), evaluated=False)
    m = _load(row)
    return ActiveModel(m, evaluated=m.kind == "client")


# ----------------------------------------------------------------------------- decisions


def record_decision(
    h: TenantHandle,
    review_item_id: uuid.UUID,
    decision: str,
    reviewer: str,
    get: Lookup,
    *,
    reason: str | None = None,
    chosen: tuple[str, str] | None = None,
) -> None:
    """``decision``: approve | reject | modify. For modify, ``chosen`` = (target_table, target_column);
    its signals come from the candidates scored with the proposal."""
    if decision not in ("approve", "reject", "modify"):
        raise ValueError("decision must be approve, reject or modify")
    if decision == "modify" and chosen is None:
        raise ValueError("modify needs the chosen target")
    config = platform_config(get)
    with h.session() as s, s.begin():
        p = s.execute(
            text("SELECT * FROM mapping.proposals WHERE review_item_id = :i"), {"i": review_item_id}
        ).one()
        cands = {
            (c.target_table, c.target_column): c.features
            for c in s.execute(
                text(
                    "SELECT target_table, target_column, features FROM mapping.candidates "
                    "WHERE proposal_id = :p"
                ),
                {"p": p.proposal_id},
            )
        }
        if chosen is not None and chosen not in cands:
            raise ValueError(f"{chosen[0]}.{chosen[1]} was not among the scored candidates")
        review.decide(
            s,
            review_item_id,
            "approve" if decision == "approve" else "reject",
            reviewer,
            reason or (f"mapped to {chosen[0]}.{chosen[1]} instead" if chosen else None),
            config,
        )
        proposed = (p.target_table, p.target_column)
        rows = [(decision, proposed, p.features, 1 if decision == "approve" else 0)]
        right: tuple[str, str] | None = proposed if decision == "approve" else None
        if decision == "modify" and chosen is not None:
            rows.append((decision, chosen, cands[chosen], 1))
            right = chosen
        if right is not None:  # one target per source column: every other candidate is wrong
            rows += [("implied", t, f, 0) for t, f in cands.items() if t not in (right, proposed)]
        s.execute(
            text(
                "INSERT INTO mapping.feedback (proposal_id, run_id, decision, source_table, source_column, "
                "target_table, target_column, label, features, model_version_id, reviewer) VALUES "
                "(:p, :r, :d, :st, :sc, :tt, :tc, :l, CAST(:f AS jsonb), :v, :rv)"
            ),
            [
                {
                    "p": p.proposal_id,
                    "r": p.run_id,
                    "d": dec,
                    "st": p.source_table,
                    "sc": p.source_column,
                    "tt": t[0],
                    "tc": t[1],
                    "l": label,
                    "f": json.dumps(feats),
                    "v": p.model_version_id,
                    "rv": reviewer,
                }
                for dec, t, feats, label in rows
            ],
        )


# ----------------------------------------------------------------------------- retraining


def prior_rows(get: Lookup) -> tuple[np.ndarray, np.ndarray]:
    """The prior's training rows, rebuilt from the synthetic corpus and checked against the
    SHA-256 recorded in prior_v0.json. Cached on disk (data/, git-ignored) and in memory."""
    prior = load_prior()
    return _prior_rows_cached(prior.training_snapshot["rows_sha256"], get)


@lru_cache(maxsize=2)
def _prior_rows_cached(digest: str, get: Lookup) -> tuple[np.ndarray, np.ndarray]:
    path = CACHE_DIR / f"prior_rows_{digest[:16]}.npz"
    if path.exists():
        data = np.load(path)
        X, y = data["X"], data["y"]
        if rows_digest(X, y) == digest:
            return X, y
    snap = load_prior().training_snapshot
    first, last = snap["train_seeds"]
    seeds = [s for s in edaip_synth.PRIOR_SEEDS if first <= s <= last]
    X, y, _ = corpus_rows(
        seeds,
        MappingSettings.from_lookup(get),
        edaip_dq.DQSettings.from_lookup(get),
        rows=int(snap["rows_per_table"]),
    )
    if rows_digest(X, y) != digest:
        raise RuntimeError(
            "prior training rows do not match prior_v0.json; rerun scripts/train_mapping_prior.py"
        )
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, X=X, y=y)
    return X, y


@dataclass(frozen=True)
class RetrainResult:
    trained: bool
    reason: str
    version: str | None = None
    promoted: bool = False
    metrics: dict[str, Any] | None = None


def retrain(h: TenantHandle, get: Lookup, *, force: bool = False) -> RetrainResult:
    k = float(get("mapping.retrain.prior_strength"))
    holdout_share = float(get("mapping.retrain.holdout_share"))
    min_new = int(get("mapping.retrain.min_new_feedback"))
    min_per_class = int(get("mapping.retrain.min_per_class"))
    bins = int(get("mapping.calibration.bins"))
    with h.engine.connect() as conn:
        fb = conn.execute(
            text(
                "SELECT feedback_id, proposal_id, decision, label, features FROM mapping.feedback "
                "ORDER BY feedback_id"
            )
        ).all()
        last = conn.execute(
            text(
                "SELECT coalesce(max((training_snapshot->>'max_feedback_id')::bigint), 0) "
                "FROM mapping.model_versions WHERE kind = 'client'"
            )
        ).scalar_one()
    # Count reviewer decisions (one per proposal), not rows: implied negatives add many rows each.
    order: list[Any] = []
    for r in fb:
        if r.proposal_id not in order:
            order.append(r.proposal_id)
    new = len({r.proposal_id for r in fb if r.feedback_id > last})
    if not force and new < min_new:
        return RetrainResult(False, f"{new} new reviewer decisions, need {min_new}")
    explicit = np.array([r.label for r in fb if r.decision != "implied"], dtype=float)
    if (explicit == 1).sum() < min_per_class or (explicit == 0).sum() < min_per_class:
        return RetrainResult(False, f"need at least {min_per_class} decisions with each label")
    y_all = np.array([r.label for r in fb], dtype=float)
    X_all = np.array([[float(r.features[f]) for f in FEATURES] for r in fb])
    # Time-ordered hold-out by decision: the newest holdout_share of decisions, with their rows.
    n_hold = max(1, round(len(order) * holdout_share))
    hold = set(order[-n_hold:])
    is_ho = np.array([r.proposal_id in hold for r in fb])
    X_tr, y_tr, X_ho, y_ho = X_all[~is_ho], y_all[~is_ho], X_all[is_ho], y_all[is_ho]

    Xp, yp = prior_rows(get)
    n = len(order) - n_hold  # decisions in the training part
    total = len(yp) + len(y_tr)
    prior_share = k / (k + n) if (k + n) else 0.0
    w = np.concatenate(
        [
            np.full(len(yp), prior_share * total / len(yp)),
            np.full(len(y_tr), (1 - prior_share) * total / len(y_tr)),
        ]
    )
    current = active_model(h).model
    version = f"client-{uuid.uuid4().hex[:8]}"
    m = train_model(
        np.vstack([Xp, X_tr]),
        np.concatenate([yp, y_tr]),
        C=float(get("mapping.lr.C")),
        version=version,
        kind="client",
        bins=bins,
        sample_weight=w,
        holdout=(X_ho, y_ho),
        parent_version=current.version,
        snapshot={
            "max_feedback_id": int(fb[-1].feedback_id),
            "feedback_rows": len(fb),
            "train_decisions": n,
            "holdout_decisions": n_hold,
            "train_rows": len(y_tr),
            "holdout_rows": len(y_ho),
            "labels": {"1": int(y_all.sum()), "0": int(len(y_all) - y_all.sum())},
            "prior_version": load_prior().version,
            "prior_share": prior_share,
            "feedback_sha256": rows_digest(X_all, y_all),
        },
    )
    active_eval = evaluate(y_ho, current.predict(X_ho), bins=bins)
    new_eval = m.metrics["holdout"]
    ok = new_eval["log_loss"] <= active_eval["log_loss"] + float(
        get("mapping.promotion.max_logloss_increase")
    ) and (new_eval["ece"] <= float(get("mapping.promotion.max_ece")))
    m = LogisticModel(
        **{**m.__dict__, "metrics": {**m.metrics, "active_on_holdout": active_eval, "promoted": ok}}
    )
    with h.engine.begin() as conn:
        if ok:
            conn.execute(text("UPDATE mapping.model_versions SET status = 'retired' WHERE status = 'active'"))
        _store_version(conn, m, "active" if ok else "candidate", None)
    return RetrainResult(True, "promoted" if ok else "kept as candidate", version, ok, m.metrics)
