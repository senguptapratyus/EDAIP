"""Phase 1 schema: migrations match the models, and the database itself guards Bronze and OCR rows."""

from __future__ import annotations

import hashlib
import uuid

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.models import Base, BronzeObject, IngestionRun, OcrDocument, OcrField, Source


def test_migrations_match_the_models(db_url):
    engine = create_engine(db_url)
    try:
        with engine.connect() as conn:
            ctx = MigrationContext.configure(conn, opts={"compare_type": True})
            diff = compare_metadata(ctx, Base.metadata)
    finally:
        engine.dispose()
    assert diff == [], f"models and migrations differ: {diff}"


def _sha(seed: str) -> str:
    return hashlib.sha256(seed.encode()).hexdigest()


def _bronze(session, seed: str | None = None) -> BronzeObject:
    seed = seed or uuid.uuid4().hex
    src = Source(type="upload", connector="upload", name="fake.csv", created_by="tester")
    session.add(src)
    session.flush()
    run = IngestionRun(source_id=src.id, collector_version="test", created_by="tester")
    session.add(run)
    session.flush()
    sha = _sha(seed)
    obj = BronzeObject(
        source_id=src.id,
        run_id=run.id,
        object_key=f"bronze/{src.id}/{sha}.csv",
        sha256=sha,
        size=10,
        content_type="text/csv",
    )
    session.add(obj)
    session.commit()
    return obj


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE bronze_object SET sha256 = repeat('0', 64) WHERE id = :id",
        "UPDATE bronze_object SET object_key = 'bronze/x/y.csv' WHERE id = :id",
        "UPDATE bronze_object SET size = 11 WHERE id = :id",
        "DELETE FROM bronze_object WHERE id = :id",
    ],
)
def test_database_refuses_to_change_bronze_identity(session, statement):
    obj = _bronze(session)
    with pytest.raises(DBAPIError, match="bronze_object"):
        session.execute(text(statement), {"id": obj.id})
    session.rollback()


def test_database_refuses_to_truncate_bronze(session):
    _bronze(session)
    with pytest.raises(DBAPIError):
        session.execute(text("TRUNCATE bronze_object CASCADE"))
    session.rollback()


def test_g2_exclusion_is_the_only_allowed_bronze_change(session):
    obj = _bronze(session)
    session.execute(text("UPDATE bronze_object SET excluded = true WHERE id = :id"), {"id": obj.id})
    session.commit()
    assert session.execute(text("SELECT excluded FROM bronze_object WHERE id = :id"), {"id": obj.id}).scalar()


def test_same_content_cannot_be_stored_twice(session):
    seed = uuid.uuid4().hex
    _bronze(session, seed)
    with pytest.raises(IntegrityError):
        _bronze(session, seed)
    session.rollback()


def _field(session) -> OcrField:
    obj = _bronze(session)
    doc = OcrDocument(bronze_object_id=obj.id, engine="tesseract", status="done")
    session.add(doc)
    session.flush()
    field = OcrField(document_id=doc.id, page=1, name="Invoice total", value="1,2O4.50", confidence=0.62)
    session.add(field)
    session.commit()
    return field


@pytest.mark.parametrize(
    "assignment", ["value = '1,204.50'", "confidence = 0.99", "name = 'Total'", "bbox = '[1,2,3,4]'"]
)
def test_database_refuses_to_overwrite_what_ocr_read(session, assignment):
    field = _field(session)
    with pytest.raises(DBAPIError, match="never overwritten"):
        session.execute(text(f"UPDATE ocr_field SET {assignment} WHERE id = :id"), {"id": field.id})
    session.rollback()


def test_ocr_correction_is_stored_beside_the_original(session):
    field = _field(session)
    session.execute(
        text("UPDATE ocr_field SET corrected_value = '1,204.50', corrected_by = 'tester' WHERE id = :id"),
        {"id": field.id},
    )
    session.commit()
    value, corrected = session.execute(
        text("SELECT value, corrected_value FROM ocr_field WHERE id = :id"), {"id": field.id}
    ).one()
    assert (value, corrected) == ("1,2O4.50", "1,204.50")
