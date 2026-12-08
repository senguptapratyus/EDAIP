"""The one shared review queue. Every gate (G1-G10) writes proposals here."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

REVIEW_STATUSES = ("pending", "approved", "rejected", "auto_approved", "superseded")
RISK_LEVELS = ("low", "high")


class ReviewItem(Base):
    __tablename__ = "review_item"
    __table_args__ = (
        CheckConstraint(f"status in {REVIEW_STATUSES}", name="status"),
        CheckConstraint(f"risk in {RISK_LEVELS}", name="risk"),
        # Never 1.0: every confidence passes a ceiling below 1 (docs/DQ_IMAP_PLAN.md section 2.3).
        CheckConstraint("confidence is null or (confidence >= 0 and confidence < 1)", name="confidence"),
        Index("ix_review_item_status_gate", "status", "gate"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    gate: Mapped[str] = mapped_column(String(4))
    stage: Mapped[str] = mapped_column(String(32))
    kind: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(300))
    summary: Mapped[str] = mapped_column(Text, default="")
    payload: Mapped[dict[str, Any]] = mapped_column(default=dict)
    affected_rows: Mapped[list[Any]] = mapped_column(default=list)
    affected_row_count: Mapped[int] = mapped_column(default=0)
    confidence: Mapped[float | None]
    risk: Mapped[str] = mapped_column(String(8), default="low")
    status: Mapped[str] = mapped_column(String(16), default="pending")
    proposed_by: Mapped[str] = mapped_column(String(200))
    run_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    dataset_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("dataset.id"))
    dataset_version_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("dataset_version.id"))
    decided_by: Mapped[str | None] = mapped_column(String(120))
    decision_reason: Mapped[str | None] = mapped_column(Text)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
