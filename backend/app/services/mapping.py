"""MappingService: the platform's adapter around ``edaip_mapping`` (v2, learned and calibrated).

Each source column gets one proposal at gate G6: its best target, the confidence (never above
``mapping.confidence_ceiling``, never 1.0), the margin to the runner-up, the model version that
scored it, and each signal's exact contribution. Routing (docs/DQ_IMAP_PLAN.md section 2.5): a
fixed rule approves a proposal only if ALL hold, otherwise a person decides:

1. confidence >= ``mapping.auto_approve`` (client's value);
2. margin >= ``mapping.min_margin``;
3. low risk (checked by ``review.create``);
4. decision D4: the client's own model has passed evaluation (never the cold-start prior).
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping

import pandas as pd
from sqlalchemy.orm import Session

import edaip_dq
from app.core.config_files import PlatformConfig
from app.core.config_store import Lookup
from app.models import ReviewItem
from app.services import review
from app.services.review import Proposal
from edaip_mapping.model import LogisticModel
from edaip_mapping.prior import load_prior
from edaip_mapping.scoring import MappingSettings, proposals, score

PROPOSER = "model:edaip_mapping"
GATE = "G6"
KIND = "mapping.column"
AUTO_RULE = "mapping.auto_approve"


def settings(get: Lookup) -> MappingSettings:
    return MappingSettings.from_lookup(get)


def semantic_types(tables: Mapping[str, pd.DataFrame], dq: edaip_dq.DQSettings) -> dict[tuple[str, str], str]:
    out: dict[tuple[str, str], str] = {}
    for name, df in tables.items():
        for col, typ in edaip_dq.column_types(df, settings=dq).items():
            out[(name, str(col))] = typ
    return out


def propose(
    source: Mapping[str, pd.DataFrame],
    target: Mapping[str, pd.DataFrame],
    get: Lookup,
    *,
    model: LogisticModel | None = None,
    dataset_id: uuid.UUID | None = None,
    dataset_version_id: uuid.UUID | None = None,
    run_id: uuid.UUID | None = None,
) -> list[Proposal]:
    """Score every source column against the target tables. Read-only: returns proposals."""
    return propose_scored(
        source,
        target,
        get,
        model=model,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        run_id=run_id,
    )[0]


def propose_scored(
    source: Mapping[str, pd.DataFrame],
    target: Mapping[str, pd.DataFrame],
    get: Lookup,
    *,
    model: LogisticModel | None = None,
    dataset_id: uuid.UUID | None = None,
    dataset_version_id: uuid.UUID | None = None,
    run_id: uuid.UUID | None = None,
) -> tuple[list[Proposal], pd.DataFrame]:
    """Proposals plus every scored candidate pair (kept so feedback can label the other candidates)."""
    model = model or load_prior()
    ms = settings(get)
    dq = edaip_dq.DQSettings.from_lookup(get)
    sem = {**semantic_types(source, dq), **semantic_types(target, dq)}
    scored = score(source, target, model, ms, semantic_types=sem)
    out: list[Proposal] = []
    for p in proposals(scored, model, ms):
        top = sorted(p.contributions.items(), key=lambda kv: -abs(kv[1]))
        evidence = ", ".join(f"{k} {v:+.2f}" for k, v in top if k != "(intercept)")
        out.append(
            Proposal(
                gate=GATE,
                stage="mapping",
                kind=KIND,
                title=f"Map {p.source_table}.{p.source_column} → {p.target_table}.{p.target_column}",
                summary=(
                    f"Confidence {p.confidence:.2f}, margin {p.margin:.2f} over the runner-up "
                    f"(model {p.model_version}). Strongest signals: {evidence[:160]}."
                ),
                payload={
                    "source_table": p.source_table,
                    "source_column": p.source_column,
                    "target_table": p.target_table,
                    "target_column": p.target_column,
                    "margin": p.margin,
                    "model_version": p.model_version,
                    "model_kind": model.kind,
                    "features": p.features,
                    "contributions": p.contributions,
                    "run_id": str(run_id) if run_id else None,
                    "alternates": [
                        {
                            "target_table": a.target_table,
                            "target_column": a.target_column,
                            "confidence": a.confidence,
                        }
                        for a in p.alternates
                    ],
                },
                confidence=p.confidence,
                risk="low",
                proposed_by=f"{PROPOSER}:{p.model_version}",
                dataset_id=dataset_id,
                dataset_version_id=dataset_version_id,
            )
        )
    return out, scored


def auto_eligible(p: Proposal, get: Lookup, *, model_evaluated: bool) -> bool:
    """Conditions 2 and 4 of the routing rule; 1 and 3 are checked by ``review.create``."""
    return model_evaluated and float(p.payload.get("margin", 0.0)) >= float(get("mapping.min_margin"))


def queue(
    session: Session,
    items: list[Proposal],
    config: PlatformConfig,
    get: Lookup,
    *,
    model_evaluated: bool = False,
) -> list[ReviewItem]:
    """Write proposals to the review queue. ``model_evaluated`` is True only when the proposals were
    scored by the client's own promoted model (D4); with the prior, every proposal waits for a person."""
    threshold = float(get("mapping.auto_approve"))
    return [
        review.create(
            session,
            p,
            config,
            auto_approve_threshold=threshold
            if auto_eligible(p, get, model_evaluated=model_evaluated)
            else None,
            auto_rule=AUTO_RULE,
        )
        for p in items
    ]
