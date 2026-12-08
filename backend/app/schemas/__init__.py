"""Pydantic request/response models. These define the OpenAPI schema the frontend client is
generated from, so keep field names stable."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

ReviewStatus = Literal["pending", "approved", "rejected", "auto_approved", "superseded"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ReviewItemOut(ORM):
    id: uuid.UUID
    gate: str
    stage: str
    kind: str
    title: str
    summary: str
    payload: dict[str, Any]
    affected_rows: list[Any]
    affected_row_count: int
    confidence: float | None
    risk: Literal["low", "high"]
    status: ReviewStatus
    proposed_by: str
    dataset_id: uuid.UUID | None
    dataset_version_id: uuid.UUID | None
    decided_by: str | None
    decision_reason: str | None
    decided_at: datetime | None
    created_at: datetime


class ReviewList(BaseModel):
    items: list[ReviewItemOut]
    total: int


class ReviewDecisionIn(BaseModel):
    decision: Literal["approve", "reject"]
    reviewer: str = Field(min_length=1, max_length=120)
    reason: str | None = Field(default=None, max_length=2000)


class ReviewSummary(BaseModel):
    pending: int
    by_status: dict[str, int]
    pending_by_gate: dict[str, int]


class AuditEventOut(ORM):
    id: int
    occurred_at: datetime
    actor: str
    action: str
    entity_type: str
    entity_id: str | None
    details: dict[str, Any]
    prev_hash: str
    hash: str


class AuditList(BaseModel):
    items: list[AuditEventOut]
    total: int


class AuditVerify(BaseModel):
    ok: bool
    checked: int
    first_bad_id: int | None
    problem: str | None


class ComponentHealth(BaseModel):
    status: Literal["ok", "error"]
    latency_ms: float
    detail: str | None


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    version: str
    components: dict[str, ComponentHealth]


class GateOut(BaseModel):
    id: str
    name: str
    stage: str
    description: str


class LlmStatus(BaseModel):
    enabled: bool
    active: bool
    provider: str
    model: str
    base_url: str
    api_key_env: str
    api_key_present: bool
    send_sample_values: bool
    max_sample_values: int


class SystemInfo(BaseModel):
    version: str
    env: str
    gates: list[GateOut]
    thresholds: dict[str, Any]
    llm: LlmStatus


class DatasetOut(ORM):
    id: uuid.UUID
    name: str
    description: str
    topic: str
    current_stage: str
    created_by: str
    created_at: datetime


class DatasetList(BaseModel):
    items: list[DatasetOut]
    total: int
