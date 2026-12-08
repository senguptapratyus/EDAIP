"""API v1. Thin handlers: validate input, call a service, commit, map errors to HTTP codes."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import __version__
from app.core.config_files import PlatformConfig, get_config
from app.core.db import get_session
from app.core.settings import get_settings
from app.models import AuditEvent, Dataset
from app.schemas import (
    AuditList,
    AuditVerify,
    DatasetList,
    Health,
    ReviewDecisionIn,
    ReviewItemOut,
    ReviewList,
    ReviewStatus,
    ReviewSummary,
    SystemInfo,
)
from app.services import appliers, audit, demo, health, review

router = APIRouter(prefix="/api/v1")
SessionDep = Annotated[Session, Depends(get_session)]
ConfigDep = Annotated[PlatformConfig, Depends(get_config)]


# --- health & system -------------------------------------------------------------------------


@router.get("/health", response_model=Health, tags=["system"])
def get_health() -> dict:
    return {"version": __version__, **health.check_all()}


@router.get("/system/info", response_model=SystemInfo, tags=["system"])
def get_system_info(config: ConfigDep) -> dict:
    llm = config.llm
    return {
        "version": __version__,
        "env": get_settings().env,
        "gates": [g.model_dump() for g in config.gates.gates],
        "thresholds": config.thresholds.model_dump(),
        "llm": {
            **llm.model_dump(
                include={
                    "enabled",
                    "provider",
                    "model",
                    "base_url",
                    "api_key_env",
                    "send_sample_values",
                    "max_sample_values",
                }
            ),
            "active": llm.active,
            "api_key_present": llm.api_key_present,
        },
    }


# --- datasets --------------------------------------------------------------------------------


@router.get("/datasets", response_model=DatasetList, tags=["datasets"])
def list_datasets(session: SessionDep) -> dict:
    items = session.scalars(select(Dataset).order_by(Dataset.created_at.desc()).limit(200)).all()
    total = session.scalar(select(func.count()).select_from(Dataset)) or 0
    return {"items": items, "total": total}


# --- review queue ----------------------------------------------------------------------------


def _http(exc: review.ReviewError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=str(exc))


@router.get("/reviews", response_model=ReviewList, tags=["reviews"])
def list_reviews(
    session: SessionDep,
    status: ReviewStatus | None = None,
    gate: Annotated[str | None, Query(pattern=r"^G([1-9]|10)$")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict:
    items, total = review.list_items(session, status=status, gate=gate, limit=limit, offset=offset)
    return {"items": items, "total": total}


@router.get("/reviews/summary", response_model=ReviewSummary, tags=["reviews"])
def review_summary(session: SessionDep) -> dict:
    return review.summary(session)


@router.get("/reviews/{item_id}", response_model=ReviewItemOut, tags=["reviews"])
def get_review(item_id: uuid.UUID, session: SessionDep) -> object:
    from app.models import ReviewItem

    item = session.get(ReviewItem, item_id)
    if item is None:
        raise HTTPException(404, "review item not found")
    return item


@router.post("/reviews/{item_id}/decision", response_model=ReviewItemOut, tags=["reviews"])
def decide_review(
    item_id: uuid.UUID, body: ReviewDecisionIn, session: SessionDep, config: ConfigDep
) -> object:
    try:
        item = review.decide(session, item_id, body.decision, body.reviewer.strip(), body.reason, config)
        followups = appliers.apply(session, item, body.reviewer.strip())
    except review.ReviewError as exc:
        session.rollback()
        raise _http(exc) from exc
    session.commit()
    appliers.enqueue(followups)  # only after the decision is saved
    return item


# --- audit log -------------------------------------------------------------------------------


@router.get("/audit", response_model=AuditList, tags=["audit"])
def list_audit(
    session: SessionDep,
    action: str | None = None,
    entity_type: str | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict:
    query = select(AuditEvent)
    count = select(func.count()).select_from(AuditEvent)
    if action:
        query, count = query.where(AuditEvent.action == action), count.where(AuditEvent.action == action)
    if entity_type:
        query = query.where(AuditEvent.entity_type == entity_type)
        count = count.where(AuditEvent.entity_type == entity_type)
    items = session.scalars(query.order_by(AuditEvent.id.desc()).limit(limit).offset(offset)).all()
    return {"items": items, "total": session.scalar(count) or 0}


@router.get("/audit/verify", response_model=AuditVerify, tags=["audit"])
def verify_audit(session: SessionDep) -> dict:
    result = audit.verify_chain(session)
    return {
        "ok": result.ok,
        "checked": result.checked,
        "first_bad_id": result.first_bad_id,
        "problem": result.problem,
    }


# --- development helpers (EDAIP_ENV=dev only) ------------------------------------------------


@router.post("/dev/seed-demo", response_model=ReviewList, tags=["dev"])
def seed_demo(session: SessionDep, config: ConfigDep) -> dict:
    """Add clearly labelled fake review items so the Review Center can be tried."""
    if get_settings().env != "dev":
        raise HTTPException(404, "not available outside development")
    items = demo.seed(session, config)
    session.commit()
    return {"items": items, "total": len(items)}
