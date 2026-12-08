"""Control-plane tables. They live in their own database (EDAIP_CONTROL_DATABASE_URL) and hold
routing and configuration only, never client data (docs/DQ_IMAP_PLAN.md, section 4.1).

The control plane also has an `audit_event` table with the same append-only trigger as every
client's governance schema; it records platform actions (provisioning, config changes)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, Integer, MetaData, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.models.base import NAMING

CEILING_CHECK = (
    "key NOT LIKE '%confidence_ceiling' OR "
    "(jsonb_typeof(value) = 'number' AND (value #>> '{}')::float > 0 AND (value #>> '{}')::float < 1)"
)


class ControlBase(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING)
    type_annotation_map = {dict[str, Any]: JSONB, Any: JSONB}


class ConfigDefault(ControlBase):
    __tablename__ = "config_default"
    __table_args__ = (
        CheckConstraint(CEILING_CHECK, name="ceiling_below_one"),
        CheckConstraint("client_override in ('any', 'lower_only', 'none')", name="client_override"),
    )

    key: Mapped[str] = mapped_column(String(120), primary_key=True)
    value: Mapped[Any] = mapped_column(JSONB)
    min_value: Mapped[float | None] = mapped_column(Float)
    max_value: Mapped[float | None] = mapped_column(Float)
    exclusive_max: Mapped[float | None] = mapped_column(Float)
    client_override: Mapped[str] = mapped_column(String(12), default="any")
    reason: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Tenant(ControlBase):
    __tablename__ = "tenant"
    __table_args__ = (
        CheckConstraint("backend in ('local', 'neon')", name="backend"),
        CheckConstraint("slug ~ '^[a-z][a-z0-9-]{1,38}[a-z0-9]$'", name="slug"),
    )

    client_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(40), unique=True)
    display_name: Mapped[str] = mapped_column(String(200))
    backend: Mapped[str] = mapped_column(String(8))
    neon_project_id: Mapped[str | None] = mapped_column(String(80))
    region: Mapped[str | None] = mapped_column(String(60))
    database_name: Mapped[str] = mapped_column(String(63))
    status: Mapped[str] = mapped_column(String(16), default="ready")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ClientConfig(ControlBase):
    __tablename__ = "client_config"
    __table_args__ = (CheckConstraint(CEILING_CHECK, name="ceiling_below_one"),)

    client_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant.client_id"), primary_key=True)
    key: Mapped[str] = mapped_column(ForeignKey("config_default.key"), primary_key=True)
    value: Mapped[Any] = mapped_column(JSONB)
    set_by: Mapped[str] = mapped_column(String(120))
    reason: Mapped[str] = mapped_column(Text)
    set_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TenantSecret(ControlBase):
    __tablename__ = "tenant_secret"

    client_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant.client_id"), primary_key=True)
    connection_uri_encrypted: Mapped[str] = mapped_column(Text)
    rotated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TenantSchema(ControlBase):
    """When each phase schema first appeared for a client (source for docs/NEON_SCHEMA_MAP.md)."""

    __tablename__ = "tenant_schema"

    client_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant.client_id"), primary_key=True)
    schema_name: Mapped[str] = mapped_column(String(63), primary_key=True)
    seq: Mapped[int] = mapped_column(Integer)
    created_by_run_id: Mapped[uuid.UUID | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
