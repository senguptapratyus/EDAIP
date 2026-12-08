"""Request/response models for stages 1-3 (topics, sources, ingestion, Bronze, OCR)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


Actor = Field(min_length=1, max_length=120, description="Name of the person acting (no login yet)")


class TopicIn(BaseModel):
    text: str = Field(min_length=3, max_length=500)
    user: str = Actor


class SourceOut(ORM):
    id: uuid.UUID
    topic_request_id: uuid.UUID | None
    type: str
    connector: str
    name: str
    url_or_connection: str
    params: dict[str, Any]
    licence: str
    terms_note: str
    approval_status: str
    review_item_id: uuid.UUID | None
    has_saved_credentials: bool = False
    created_at: datetime


class TopicOut(ORM):
    id: uuid.UUID
    text: str
    status: str
    llm_used: bool
    plan_json: dict[str, Any]
    review_item_id: uuid.UUID | None
    created_by: str
    created_at: datetime
    sources: list[SourceOut] = []


class TopicList(BaseModel):
    items: list[TopicOut]
    total: int


class SourceEditIn(BaseModel):
    user: str = Actor
    search_terms: list[str] | None = Field(default=None, min_length=1, max_length=10)
    countries: str | None = Field(
        default=None, max_length=250, description="'all' or ISO codes, e.g. IND;BGD"
    )
    date: str | None = Field(default=None, max_length=9, description="YYYY or YYYY:YYYY")
    remove: bool = False


class SourceList(BaseModel):
    items: list[SourceOut]
    total: int


class DatabaseSourceIn(BaseModel):
    user: str = Actor
    engine: Literal["postgres", "mysql"]
    host: str = Field(min_length=1, max_length=255)
    port: int = Field(ge=1, le=65535)
    database: str = Field(min_length=1, max_length=128)
    username: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=1024, repr=False)
    table: str = Field(min_length=1, max_length=63)
    schema_name: str | None = Field(default=None, max_length=63)
    row_limit: int = Field(default=100_000, ge=1, le=1_000_000)
    save_credentials: bool = False


class JobOut(BaseModel):
    queued: bool
    job_id: str | None = None
    detail: str = ""


class ActorIn(BaseModel):
    user: str = Actor


class BronzeObjectOut(ORM):
    id: uuid.UUID
    source_id: uuid.UUID
    run_id: uuid.UUID
    object_key: str
    sha256: str
    size: int
    content_type: str
    original_name: str
    encoding: str | None
    delimiter: str | None
    sheet_names: list[Any]
    row_count: int | None
    column_count: int | None
    pii_flags: list[Any]
    meta: dict[str, Any]
    needs_ocr: bool
    excluded: bool
    collected_at: datetime


class RunObjectOut(BaseModel):
    object: BronzeObjectOut
    duplicate: bool
    original_name: str


class RunOut(ORM):
    id: uuid.UUID
    source_id: uuid.UUID
    status: str
    started_at: datetime | None
    finished_at: datetime | None
    error: str | None
    rows: int | None
    bytes: int | None
    collector_version: str
    review_item_id: uuid.UUID | None
    created_by: str
    created_at: datetime
    source_name: str = ""
    objects: list[RunObjectOut] = []


class RunList(BaseModel):
    items: list[RunOut]
    total: int


class ExcludeIn(BaseModel):
    user: str = Actor
    object_ids: list[uuid.UUID] = Field(min_length=1, max_length=500)
    reason: str = Field(min_length=1, max_length=2000)


class TablePreviewOut(BaseModel):
    name: str
    columns: list[str]
    rows: list[list[str]]
    row_count: int
    column_count: int
    masked_columns: list[str]


class BronzePreviewOut(BaseModel):
    object_id: uuid.UUID
    kind: str
    encoding: str | None
    delimiter: str | None
    sheet_names: list[str]
    notes: list[str]
    tables: list[TablePreviewOut]
    sha256_verified: bool


class OcrFieldOut(ORM):
    id: uuid.UUID
    page: int
    name: str
    value: str
    confidence: float
    bbox: list[Any]
    review_status: str
    corrected_value: str | None
    corrected_by: str | None
    correction_reason: str | None
    review_item_id: uuid.UUID | None


class OcrDocumentOut(ORM):
    id: uuid.UUID
    bronze_object_id: uuid.UUID
    page_count: int | None
    engine: str | None
    engine_version: str | None
    preprocessing: dict[str, Any]
    output_key: str | None
    status: str
    error: str | None
    review_item_id: uuid.UUID | None
    created_at: datetime
    document_name: str = ""
    fields: list[OcrFieldOut] = []


class OcrDocumentList(BaseModel):
    items: list[OcrDocumentOut]
    total: int


class CorrectionIn(BaseModel):
    user: str = Actor
    value: str = Field(min_length=1, max_length=2000)
    reason: str = Field(min_length=1, max_length=2000)


class ReviewRef(BaseModel):
    review_item_id: uuid.UUID
    status: str
