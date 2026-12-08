"""Stage 3 against the compose PostgreSQL and MinIO, with real Tesseract (in the check image)."""

from __future__ import annotations

import sys
import uuid
from pathlib import Path

import pytest
from PIL import ImageDraw
from sqlalchemy import select

from app.core.config_files import get_config
from app.models import AuditEvent, OcrField, ReviewItem
from app.services import ingestion, ocr, review
from edaip_ocr.engines import TesseractEngine

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tests.ocr.conftest import make_invoice, png_bytes


@pytest.fixture()
def config(db_url):
    return get_config()


def _landed_invoice(session, config, store, approve=True):
    img = make_invoice()
    ImageDraw.Draw(img).text((5, 5), uuid.uuid4().hex[:8], fill=0)  # unique content per test
    run = ingestion.ingest_upload(session, store, "invoice.png", png_bytes(img), "tester", config)
    item = session.get(ReviewItem, run.review_item_id)
    if approve and item.status == "pending":
        review.decide(session, item.id, "approve", "reviewer", None, config)
    session.commit()
    return uuid.UUID(item.payload["items"][0]["bronze_object_id"])


@pytest.fixture()
def tesseract():
    if not TesseractEngine.available():
        pytest.skip("Tesseract not installed")


def test_ocr_reads_fields_routes_g3_and_leaves_bronze_unchanged(
    session, config, bronze_test_store, tesseract
):
    oid = _landed_invoice(session, config, bronze_test_store)
    obj = ingestion.require_landed(session, oid)
    doc = ocr.run_ocr(session, bronze_test_store, oid, "tester", config)
    session.commit()
    assert doc.status == "done" and doc.engine == "tesseract"
    assert doc.output_key == obj.object_key.removesuffix(".png") + ".ocr.json"
    assert bronze_test_store.verify(obj.object_key, obj.sha256)

    fields = {
        f.name.lower(): f for f in session.scalars(select(OcrField).where(OcrField.document_id == doc.id))
    }
    assert fields["total"].value == "1204.50"
    threshold = config.thresholds.ocr.auto_approve
    for f in fields.values():
        assert f.review_status == ("auto_approved" if f.confidence >= threshold else "pending")
    if any(f.review_status == "pending" for f in fields.values()):
        assert session.get(ReviewItem, doc.review_item_id).gate == "G3"


def test_no_ocr_before_g2(session, config, bronze_test_store):
    oid = _landed_invoice(session, config, bronze_test_store, approve=False)
    item_status = session.scalar(
        select(ReviewItem.status).where(ReviewItem.payload["items"][0]["bronze_object_id"].astext == str(oid))
    )
    if item_status == "pending":
        with pytest.raises(review.NotApprovedError):
            ocr.run_ocr(session, bronze_test_store, oid, "tester", config)
    session.rollback()


def test_ocr_unavailable_is_reported_not_raised(session, config, bronze_test_store):
    oid = _landed_invoice(session, config, bronze_test_store)
    doc = ocr.run_ocr(session, bronze_test_store, oid, "tester", config, engines=[])
    session.commit()
    assert doc.status == "unavailable" and "no OCR engine" in doc.error


def _doc_with_field(session, config, store):
    from edaip_ocr.engines import Line

    class Fake:
        name = "tesseract"

        def version(self):
            return "fake"

        def read(self, image):
            return [Line("Total: 1,2O4.50", 0.5, (1, 2, 3, 4), (("Total:", 0.9), ("1,2O4.50", 0.5)))]

    oid = _landed_invoice(session, config, store)
    doc = ocr.run_ocr(session, store, oid, "tester", config, engines=[Fake()])
    session.commit()
    return doc, session.scalars(select(OcrField).where(OcrField.document_id == doc.id)).one()


def test_low_confidence_field_goes_to_a_person(session, config, bronze_test_store):
    doc, f = _doc_with_field(session, config, bronze_test_store)
    item = session.get(ReviewItem, doc.review_item_id)
    assert (item.gate, item.status, f.review_status) == ("G3", "pending", "pending")


def test_correction_counts_only_after_approval(session, config, bronze_test_store):
    _, f = _doc_with_field(session, config, bronze_test_store)
    item = ocr.propose_correction(session, f.id, "1,204.50", "clerk", "letter O read for zero", config)
    session.commit()
    assert session.get(OcrField, f.id).corrected_value is None  # nothing changed yet
    decided = review.decide(session, item.id, "approve", "reviewer", None, config)
    ocr.apply_g3_decision(session, decided, "reviewer")
    session.commit()
    f = session.get(OcrField, f.id)
    assert (f.value, f.corrected_value, f.review_status) == ("1,2O4.50", "1,204.50", "corrected")
    assert ocr.effective_value(f) == "1,204.50"


def test_rejected_correction_changes_nothing_and_is_audited(session, config, bronze_test_store):
    _, f = _doc_with_field(session, config, bronze_test_store)
    item = ocr.propose_correction(session, f.id, "9999", "clerk", "guess", config)
    decided = review.decide(session, item.id, "reject", "reviewer", "wrong value", config)
    ocr.apply_g3_decision(session, decided, "reviewer")
    session.commit()
    f = session.get(OcrField, f.id)
    assert (f.corrected_value, f.review_status) == (None, "pending")
    assert session.scalar(
        select(AuditEvent.id).where(
            AuditEvent.action == "review.rejected", AuditEvent.entity_id == str(item.id)
        )
    )


def test_bronze_checksums_unchanged_after_ocr(session, config, bronze_test_store):
    doc, _ = _doc_with_field(session, config, bronze_test_store)
    from app.models import BronzeObject

    obj = session.get(BronzeObject, doc.bronze_object_id)
    assert bronze_test_store.verify(obj.object_key, obj.sha256)
    assert bronze_test_store.head(doc.output_key) is not None
