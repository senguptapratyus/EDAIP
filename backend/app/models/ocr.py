"""Stage 3: OCR documents and the fields read from them.

What the engine read (`value`, `confidence`, `bbox`, ...) is never overwritten; the database refuses
such an update (trigger in migration 0002). A correction is stored beside it (`corrected_value`)
and only counts once its G3 review item is approved.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.ingestion import _in

OCR_ENGINES = ("paddle", "tesseract", "text_layer")
OCR_DOC_STATUSES = ("queued", "running", "done", "failed", "unavailable")
OCR_FIELD_STATUSES = ("pending", "auto_approved", "approved", "rejected", "corrected")


class OcrDocument(Base):
    __tablename__ = "ocr_document"
    __table_args__ = (
        CheckConstraint(f"engine is null or engine in {_in(OCR_ENGINES)}", name="engine"),
        CheckConstraint(f"status in {_in(OCR_DOC_STATUSES)}", name="status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    bronze_object_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bronze_object.id"), index=True)
    page_count: Mapped[int | None]
    # text_layer = born-digital PDF read without OCR.
    engine: Mapped[str | None] = mapped_column(String(16))
    engine_version: Mapped[str | None] = mapped_column(String(40))
    preprocessing: Mapped[dict[str, Any]] = mapped_column(default=dict)
    # Key of the <sha256>.ocr.json output in the bronze bucket.
    output_key: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(16), default="queued")
    error: Mapped[str | None] = mapped_column(Text)
    review_item_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("review_item.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class OcrField(Base):
    __tablename__ = "ocr_field"
    __table_args__ = (
        CheckConstraint("confidence >= 0 and confidence <= 1", name="confidence"),
        CheckConstraint(f"review_status in {_in(OCR_FIELD_STATUSES)}", name="review_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ocr_document.id"), index=True)
    page: Mapped[int]
    name: Mapped[str] = mapped_column(String(200))
    value: Mapped[str] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Float)
    # [x0, y0, x1, y1] in page pixels.
    bbox: Mapped[list[Any]] = mapped_column(default=list)
    review_status: Mapped[str] = mapped_column(String(16), default="pending")
    corrected_value: Mapped[str | None] = mapped_column(Text)
    corrected_by: Mapped[str | None] = mapped_column(String(120))
    correction_reason: Mapped[str | None] = mapped_column(Text)
    corrected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_item_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("review_item.id"))
