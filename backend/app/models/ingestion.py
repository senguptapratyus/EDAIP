"""Stages 1-2: topic requests, sources, ingestion runs and the Bronze objects they land.

Bronze is raw and immutable. A `bronze_object` row describes one object in the MinIO `bronze` bucket;
its identity columns (key, hash, size, type) can't change and the row can't be deleted. The database
enforces this with a trigger (migration 0002), not just the application. The only thing that may
change is whether a person dropped the object from the pipeline at G2 (`excluded`), which never
touches the object itself.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

TOPIC_STATUSES = ("planned", "proposed", "approved", "rejected")
SOURCE_TYPES = ("upload", "db", "portal", "api", "wikipedia", "wikidata", "web_page")
SOURCE_STATUSES = ("pending", "approved", "rejected", "removed")
RUN_STATUSES = ("queued", "running", "succeeded", "failed")


def _in(values: tuple[str, ...]) -> str:
    return "(" + ",".join(f"'{v}'" for v in values) + ")"


class TopicRequest(Base):
    __tablename__ = "topic_request"
    __table_args__ = (CheckConstraint(f"status in {_in(TOPIC_STATUSES)}", name="status"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    text: Mapped[str] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(String(120))
    # True when the hosted LLM wrote the plan; False when the deterministic fallback did.
    llm_used: Mapped[bool] = mapped_column(Boolean, default=False)
    plan_json: Mapped[dict[str, Any]] = mapped_column(default=dict)
    status: Mapped[str] = mapped_column(String(16), default="planned")
    review_item_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("review_item.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Source(Base):
    __tablename__ = "source"
    __table_args__ = (
        CheckConstraint(f"type in {_in(SOURCE_TYPES)}", name="type"),
        CheckConstraint(f"approval_status in {_in(SOURCE_STATUSES)}", name="approval_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    topic_request_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("topic_request.id"), index=True)
    type: Mapped[str] = mapped_column(String(16))
    # Which known connector handles it (e.g. "worldbank", "upload", "postgres").
    connector: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(300))
    # URL or a connection description WITHOUT secrets (host, port, database, table).
    url_or_connection: Mapped[str] = mapped_column(Text, default="")
    # Fernet token (app.core.security) for credentials, only when the user chose to save them.
    # Session-only credentials (the default) are never stored.
    connection_secret: Mapped[str | None] = mapped_column(Text)
    params: Mapped[dict[str, Any]] = mapped_column(default=dict)
    licence: Mapped[str] = mapped_column(String(200), default="")
    terms_note: Mapped[str] = mapped_column(Text, default="")
    robots_allowed: Mapped[bool | None] = mapped_column(Boolean)
    approval_status: Mapped[str] = mapped_column(String(16), default="pending")
    review_item_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("review_item.id"))
    created_by: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class IngestionRun(Base):
    __tablename__ = "ingestion_run"
    __table_args__ = (CheckConstraint(f"status in {_in(RUN_STATUSES)}", name="status"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("source.id"), index=True)
    status: Mapped[str] = mapped_column(String(16), default="queued")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(Text)
    rows: Mapped[int | None] = mapped_column(BigInteger)
    bytes: Mapped[int | None] = mapped_column(BigInteger)
    collector_version: Mapped[str] = mapped_column(String(40))
    review_item_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("review_item.id"))
    created_by: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class BronzeObject(Base):
    __tablename__ = "bronze_object"
    __table_args__ = (
        UniqueConstraint("sha256", name="uq_bronze_object_sha256"),
        UniqueConstraint("object_key", name="uq_bronze_object_object_key"),
        CheckConstraint("size >= 0", name="size"),
        CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name="sha256_hex"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # The source and run that first landed this content. Later duplicates link via ingestion_run_object.
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("source.id"), index=True)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ingestion_run.id"), index=True)
    object_key: Mapped[str] = mapped_column(String(500))
    sha256: Mapped[str] = mapped_column(String(64))
    size: Mapped[int] = mapped_column(BigInteger)
    content_type: Mapped[str] = mapped_column(String(120))
    original_name: Mapped[str] = mapped_column(String(500), default="")
    # Read-only preview facts; Bronze itself stays raw.
    encoding: Mapped[str | None] = mapped_column(String(40))
    delimiter: Mapped[str | None] = mapped_column(String(4))
    sheet_names: Mapped[list[Any]] = mapped_column(default=list)
    row_count: Mapped[int | None] = mapped_column(BigInteger)
    column_count: Mapped[int | None]
    pii_flags: Mapped[list[Any]] = mapped_column(default=list)
    # How it was obtained when first landed: URL or query, licence, connector version. No secrets.
    meta: Mapped[dict[str, Any]] = mapped_column(default=dict)
    needs_ocr: Mapped[bool] = mapped_column(Boolean, default=False)
    # G2 "drop": excluded from the pipeline. The object itself is kept.
    excluded: Mapped[bool] = mapped_column(Boolean, default=False)
    excluded_review_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("review_item.id"))
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class IngestionRunObject(Base):
    """What a run landed: new objects and duplicates of existing ones (same content, no new upload)."""

    __tablename__ = "ingestion_run_object"

    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ingestion_run.id"), primary_key=True)
    bronze_object_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bronze_object.id"), primary_key=True)
    duplicate: Mapped[bool] = mapped_column(Boolean, default=False)
    original_name: Mapped[str] = mapped_column(String(500), default="")
