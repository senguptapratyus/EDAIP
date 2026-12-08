"""Stage 3: read images and scanned PDFs, and route the fields through G3.

- Runs only on Bronze objects that passed G2 and weren't dropped (`ingestion.require_landed`).
- The Bronze bytes are hash-checked before reading; the OCR output is stored beside them,
  write-once, as `<sha256>.ocr.json`. Bronze itself is never changed.
- Fields at or above `thresholds.ocr.auto_approve` are approved by the fixed rule
  `rule:ocr_threshold`; the rest go to one G3 item per document for a person.
- A correction never overwrites what OCR read (the database refuses). It is proposed as its own
  G3 item and stored in `corrected_value` only once that item is approved.
- No OCR engine installed: the document is marked `unavailable` with a clear message.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config_files import PlatformConfig
from app.core.redaction import redact_text
from app.models import BronzeObject, OcrDocument, OcrField, ReviewItem
from app.repositories.bronze_store import BronzeStore
from app.services import audit, ingestion, review
from edaip_ocr.engines import Engine
from edaip_ocr.pipeline import OcrUnavailableError
from edaip_ocr.pipeline import run as run_pipeline

OCR_RULE = "ocr_threshold"
PROPOSER = "ocr@1"


class OcrError(RuntimeError):
    pass


def _field_payload(f: OcrField) -> dict[str, Any]:
    return {
        "field_id": str(f.id),
        "page": f.page,
        "name": f.name,
        "value": f.value,
        "confidence": f.confidence,
        "bbox": f.bbox,
    }


def run_ocr(
    session: Session,
    store: BronzeStore,
    object_id: uuid.UUID,
    actor: str,
    config: PlatformConfig,
    engines: list[Engine] | None = None,
) -> OcrDocument:
    obj = ingestion.require_landed(session, object_id)  # G2 approved, not dropped
    if not obj.needs_ocr:
        raise OcrError("this item is not an image or PDF")
    done = session.scalar(
        select(OcrDocument).where(OcrDocument.bronze_object_id == obj.id, OcrDocument.status == "done")
    )
    if done is not None:
        return done  # already read; running again would only repeat the same proposals

    doc = OcrDocument(bronze_object_id=obj.id, status="running")
    session.add(doc)
    session.flush()
    data = store.get(obj.object_key)
    if ingestion.sha256_hex(data) != obj.sha256:
        raise OcrError(f"Bronze object {obj.object_key} no longer matches its hash")
    try:
        result = run_pipeline(data, str(obj.meta.get("kind", "")), engines)
    except OcrUnavailableError as exc:
        doc.status, doc.error = "unavailable", str(exc)
        audit.append(
            session, actor=actor, action="ocr.unavailable", entity_type="ocr_document",
            entity_id=str(doc.id), details={"reason": str(exc)},
        )  # fmt: skip
        return doc
    except Exception as exc:
        doc.status, doc.error = "failed", redact_text(f"{type(exc).__name__}: {exc}")[:500]
        audit.append(
            session, actor=actor, action="ocr.failed", entity_type="ocr_document",
            entity_id=str(doc.id), details={"error": doc.error},
        )  # fmt: skip
        return doc

    output = store.put_ocr_output(obj.object_key, result.to_json())
    doc.engine = result.engine
    doc.engine_version = result.engine_version[:40]
    doc.page_count = len(result.pages)
    doc.preprocessing = {
        "method": result.method,
        "pages": [{"page": p.page, "engine": p.engine, **p.preprocessing} for p in result.pages],
        "fallbacks": result.fallbacks,
    }
    doc.output_key = output.key
    doc.status = "done"

    threshold = config.thresholds.ocr.auto_approve
    fields = [
        OcrField(
            document_id=doc.id,
            page=f.page,
            name=f.name[:200],
            value=f.value,
            confidence=min(max(f.confidence, 0.0), 1.0),
            bbox=f.bbox,
            review_status="auto_approved" if f.confidence >= threshold else "pending",
        )
        for f in result.fields
    ]
    session.add_all(fields)
    session.flush()
    auto = [f for f in fields if f.review_status == "auto_approved"]
    low = [f for f in fields if f.review_status == "pending"]
    audit.append(
        session,
        actor=actor,
        action="ocr.read",
        entity_type="ocr_document",
        entity_id=str(doc.id),
        details={
            "object": str(obj.id),
            "method": result.method,
            "engine": result.engine,
            "pages": doc.page_count,
            "fields": len(fields),
            "output_key": output.key,
            "fallbacks": result.fallbacks,
        },
    )
    if auto:
        audit.append(
            session,
            actor=f"rule:{OCR_RULE}",
            action="ocr.fields_auto_approved",
            entity_type="ocr_document",
            entity_id=str(doc.id),
            details={"threshold": threshold, "fields": [str(f.id) for f in auto]},
        )
    if low:
        item = review.create(
            session,
            review.Proposal(
                gate="G3",
                stage="ocr",
                kind="ocr.fields",
                title=f"Check {len(low)} uncertain field(s) in {obj.original_name}",
                summary=f"Confidence below {threshold:.2f}. Confirm each value as read, or correct it.",
                payload={
                    "document_id": str(doc.id),
                    "bronze_object_id": str(obj.id),
                    "fields": [_field_payload(f) for f in low],
                },
                affected_row_count=len(low),
                confidence=min(f.confidence for f in low),
                proposed_by=PROPOSER,
            ),
            config,
        )
        doc.review_item_id = item.id
        for f in low:
            f.review_item_id = item.id
    return doc


def propose_correction(
    session: Session, field_id: uuid.UUID, value: str, actor: str, reason: str, config: PlatformConfig
) -> ReviewItem:
    f = session.get(OcrField, field_id)
    if f is None:
        raise OcrError("field not found")
    value = value.strip()
    if not value or value == f.value:
        raise OcrError("give a corrected value that differs from what was read")
    if not reason.strip():
        raise OcrError("say why the value is corrected")
    doc = session.get(OcrDocument, f.document_id)
    assert doc is not None
    obj = session.get(BronzeObject, doc.bronze_object_id)
    item = review.create(
        session,
        review.Proposal(
            gate="G3",
            stage="ocr",
            kind="ocr.correction",
            title=f"Correct '{f.name}' on page {f.page}: '{f.value}' to '{value}'",
            summary=reason.strip(),
            payload={
                **_field_payload(f),
                "document": obj.original_name if obj else None,
                "corrected_value": value,
                "proposed_by_person": actor,
            },
            affected_row_count=1,
            # A person proposes this, not a model: no model confidence. The engine's reading
            # confidence stays in the payload (it may be 1.0; review_item.confidence must be < 1).
            proposed_by=actor,
        ),
        config,
    )
    audit.append(
        session,
        actor=actor,
        action="ocr.correction_proposed",
        entity_type="ocr_field",
        entity_id=str(f.id),
        details={"review_item": str(item.id), "before": f.value, "after": value, "reason": reason.strip()},
    )
    return item


def apply_g3_decision(session: Session, item: ReviewItem, actor: str) -> None:
    """Carry a decided G3 item through to its fields."""
    if item.gate != "G3" or item.status not in ("approved", "rejected"):
        return
    if item.kind == "ocr.fields":
        fields = session.scalars(select(OcrField).where(OcrField.review_item_id == item.id)).all()
        for f in fields:
            if f.review_status == "pending":
                f.review_status = item.status
    elif item.kind == "ocr.correction":
        if item.status != "approved":
            return  # a rejected correction changes nothing
        review.require_approved(session, item.id)
        target = session.get(OcrField, uuid.UUID(item.payload["field_id"]))
        if target is None:
            raise OcrError("field not found")
        target.corrected_value = item.payload["corrected_value"]
        target.corrected_by = item.payload.get("proposed_by_person") or item.proposed_by
        target.correction_reason = item.summary
        target.corrected_at = datetime.now(UTC)
        target.review_status = "corrected"
        target.review_item_id = item.id
    else:
        return
    audit.append(
        session,
        actor=actor,
        action=f"ocr.{item.kind.split('.', 1)[1]}_{item.status}",
        entity_type="review_item",
        entity_id=str(item.id),
        details={"kind": item.kind},
    )


def effective_value(f: OcrField) -> str:
    """What later stages use: an approved correction, else what OCR read."""
    return f.corrected_value if f.review_status == "corrected" and f.corrected_value else f.value
