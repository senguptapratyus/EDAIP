"""MappingService: the platform's adapter around the ``edaip_mapping`` package.

Each source column gets one proposal at gate G6 with its best target, the score breakdown and
runner-up targets. Routing follows configs/thresholds.yaml: at or above ``mapping.auto_approve``
the fixed rule approves it (still logged and reviewable); anything below waits for a person.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping

import pandas as pd
from sqlalchemy.orm import Session

import edaip_mapping
from app.core.config_files import MappingConfig, PlatformConfig
from app.models import ReviewItem
from app.services import review
from app.services.review import Proposal

PROPOSER = "model:edaip_mapping"
GATE = "G6"
AUTO_RULE = "thresholds.mapping.auto_approve"


def settings_from(config: MappingConfig) -> edaip_mapping.MappingSettings:
    return edaip_mapping.MappingSettings(
        top_k=config.top_k,
        weights=config.weights.model_dump(),
        name_only_cap=config.name_only_cap,
        max_rows=config.max_rows,
    )


def propose(
    source: Mapping[str, pd.DataFrame],
    target: Mapping[str, pd.DataFrame],
    config: PlatformConfig,
    *,
    dataset_id: uuid.UUID | None = None,
    dataset_version_id: uuid.UUID | None = None,
) -> list[Proposal]:
    """Score every source column against the target tables. Read-only: returns proposals."""
    candidates = edaip_mapping.score(source, target, settings_from(config.mapping))
    out: list[Proposal] = []
    for p in edaip_mapping.proposals(candidates, alternates=config.mapping.alternates):
        out.append(
            Proposal(
                gate=GATE,
                stage="mapping",
                kind="mapping.column",
                title=f"Map {p.source_table}.{p.source_column} → {p.target_table}.{p.target_column}",
                summary=f"Evidence: {p.evidence}. Confidence {p.confidence:.2f}.",
                payload={
                    "source_table": p.source_table,
                    "source_column": p.source_column,
                    "target_table": p.target_table,
                    "target_column": p.target_column,
                    "breakdown": p.breakdown,
                    "evidence": p.evidence,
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
                proposed_by=PROPOSER,
                dataset_id=dataset_id,
                dataset_version_id=dataset_version_id,
            )
        )
    return out


def queue(session: Session, proposals: list[Proposal], config: PlatformConfig) -> list[ReviewItem]:
    """Write proposals to the review queue; the threshold rule auto-approves the confident ones."""
    threshold = config.thresholds.mapping.auto_approve
    return [
        review.create(session, p, config, auto_approve_threshold=threshold, auto_rule=AUTO_RULE)
        for p in proposals
    ]
