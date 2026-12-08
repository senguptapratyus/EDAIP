"""Phase 1: topic requests, sources, ingestion runs, Bronze objects, OCR documents and fields.

Two database-level guards, so the rules hold whoever writes to the database:
- bronze_object: rows can't be deleted and their identity (key, hash, size, type, source, run) can't
  change. Only the G2 "excluded" flag and read-only preview facts may be updated.
- ocr_field: what the engine read (page, name, value, confidence, bbox, document) can't change.
  Corrections go in corrected_value beside it.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-08
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def _now() -> sa.Column:
    return sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())


def _fk(table: str, col: str, ref: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint([col], [f"{ref}.id"], name=f"fk_{table}_{col}_{ref}")


def upgrade() -> None:
    op.create_table(
        "topic_request",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("created_by", sa.String(120), nullable=False),
        sa.Column("llm_used", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("plan_json", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("status", sa.String(16), nullable=False, server_default="planned"),
        sa.Column("review_item_id", sa.Uuid(), nullable=True),
        _now(),
        sa.PrimaryKeyConstraint("id", name="pk_topic_request"),
        _fk("topic_request", "review_item_id", "review_item"),
        sa.CheckConstraint(
            "status in ('planned','proposed','approved','rejected')", name="ck_topic_request_status"
        ),
    )

    op.create_table(
        "source",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("topic_request_id", sa.Uuid(), nullable=True),
        sa.Column("type", sa.String(16), nullable=False),
        sa.Column("connector", sa.String(40), nullable=False),
        sa.Column("name", sa.String(300), nullable=False),
        sa.Column("url_or_connection", sa.Text(), nullable=False, server_default=""),
        sa.Column("connection_secret", sa.Text(), nullable=True),
        sa.Column("params", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("licence", sa.String(200), nullable=False, server_default=""),
        sa.Column("terms_note", sa.Text(), nullable=False, server_default=""),
        sa.Column("robots_allowed", sa.Boolean(), nullable=True),
        sa.Column("approval_status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("review_item_id", sa.Uuid(), nullable=True),
        sa.Column("created_by", sa.String(120), nullable=False),
        _now(),
        sa.PrimaryKeyConstraint("id", name="pk_source"),
        _fk("source", "topic_request_id", "topic_request"),
        _fk("source", "review_item_id", "review_item"),
        sa.CheckConstraint(
            "type in ('upload','db','portal','api','wikipedia','wikidata','web_page')", name="ck_source_type"
        ),
        sa.CheckConstraint(
            "approval_status in ('pending','approved','rejected','removed')", name="ck_source_approval_status"
        ),
    )
    op.create_index("ix_source_topic_request_id", "source", ["topic_request_id"])

    op.create_table(
        "ingestion_run",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="queued"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("rows", sa.BigInteger(), nullable=True),
        sa.Column("bytes", sa.BigInteger(), nullable=True),
        sa.Column("collector_version", sa.String(40), nullable=False),
        sa.Column("review_item_id", sa.Uuid(), nullable=True),
        sa.Column("created_by", sa.String(120), nullable=False),
        _now(),
        sa.PrimaryKeyConstraint("id", name="pk_ingestion_run"),
        _fk("ingestion_run", "source_id", "source"),
        _fk("ingestion_run", "review_item_id", "review_item"),
        sa.CheckConstraint(
            "status in ('queued','running','succeeded','failed')", name="ck_ingestion_run_status"
        ),
    )
    op.create_index("ix_ingestion_run_source_id", "ingestion_run", ["source_id"])

    op.create_table(
        "bronze_object",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("object_key", sa.String(500), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("size", sa.BigInteger(), nullable=False),
        sa.Column("content_type", sa.String(120), nullable=False),
        sa.Column("original_name", sa.String(500), nullable=False, server_default=""),
        sa.Column("encoding", sa.String(40), nullable=True),
        sa.Column("delimiter", sa.String(4), nullable=True),
        sa.Column("sheet_names", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("row_count", sa.BigInteger(), nullable=True),
        sa.Column("column_count", sa.Integer(), nullable=True),
        sa.Column("pii_flags", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("needs_ocr", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("excluded", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("excluded_review_id", sa.Uuid(), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id", name="pk_bronze_object"),
        _fk("bronze_object", "source_id", "source"),
        _fk("bronze_object", "run_id", "ingestion_run"),
        _fk("bronze_object", "excluded_review_id", "review_item"),
        sa.UniqueConstraint("sha256", name="uq_bronze_object_sha256"),
        sa.UniqueConstraint("object_key", name="uq_bronze_object_object_key"),
        sa.CheckConstraint("size >= 0", name="ck_bronze_object_size"),
        sa.CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name="ck_bronze_object_sha256_hex"),
    )
    op.create_index("ix_bronze_object_source_id", "bronze_object", ["source_id"])
    op.create_index("ix_bronze_object_run_id", "bronze_object", ["run_id"])

    op.create_table(
        "ingestion_run_object",
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("bronze_object_id", sa.Uuid(), nullable=False),
        sa.Column("duplicate", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("original_name", sa.String(500), nullable=False, server_default=""),
        sa.PrimaryKeyConstraint("run_id", "bronze_object_id", name="pk_ingestion_run_object"),
        _fk("ingestion_run_object", "run_id", "ingestion_run"),
        _fk("ingestion_run_object", "bronze_object_id", "bronze_object"),
    )

    op.create_table(
        "ocr_document",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("bronze_object_id", sa.Uuid(), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("engine", sa.String(16), nullable=True),
        sa.Column("engine_version", sa.String(40), nullable=True),
        sa.Column("preprocessing", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("output_key", sa.String(500), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="queued"),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("review_item_id", sa.Uuid(), nullable=True),
        _now(),
        sa.PrimaryKeyConstraint("id", name="pk_ocr_document"),
        _fk("ocr_document", "bronze_object_id", "bronze_object"),
        _fk("ocr_document", "review_item_id", "review_item"),
        sa.CheckConstraint(
            "engine is null or engine in ('paddle','tesseract','text_layer')", name="ck_ocr_document_engine"
        ),
        sa.CheckConstraint(
            "status in ('queued','running','done','failed','unavailable')", name="ck_ocr_document_status"
        ),
    )
    op.create_index("ix_ocr_document_bronze_object_id", "ocr_document", ["bronze_object_id"])

    op.create_table(
        "ocr_field",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("page", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("bbox", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("review_status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("corrected_value", sa.Text(), nullable=True),
        sa.Column("corrected_by", sa.String(120), nullable=True),
        sa.Column("correction_reason", sa.Text(), nullable=True),
        sa.Column("corrected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_item_id", sa.Uuid(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_ocr_field"),
        _fk("ocr_field", "document_id", "ocr_document"),
        _fk("ocr_field", "review_item_id", "review_item"),
        sa.CheckConstraint("confidence >= 0 and confidence <= 1", name="ck_ocr_field_confidence"),
        sa.CheckConstraint(
            "review_status in ('pending','auto_approved','approved','rejected','corrected')",
            name="ck_ocr_field_review_status",
        ),
    )
    op.create_index("ix_ocr_field_document_id", "ocr_field", ["document_id"])

    op.execute(
        """
        CREATE FUNCTION bronze_object_guard() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION 'bronze_object rows are permanent: DELETE is not allowed'
                    USING ERRCODE = 'insufficient_privilege';
            END IF;
            IF NEW.id IS DISTINCT FROM OLD.id
               OR NEW.source_id IS DISTINCT FROM OLD.source_id
               OR NEW.run_id IS DISTINCT FROM OLD.run_id
               OR NEW.object_key IS DISTINCT FROM OLD.object_key
               OR NEW.sha256 IS DISTINCT FROM OLD.sha256
               OR NEW.size IS DISTINCT FROM OLD.size
               OR NEW.content_type IS DISTINCT FROM OLD.content_type
               OR NEW.collected_at IS DISTINCT FROM OLD.collected_at THEN
                RAISE EXCEPTION 'bronze_object identity is immutable (key, hash, size, type, source, run)'
                    USING ERRCODE = 'insufficient_privilege';
            END IF;
            RETURN NEW;
        END;
        $$;
        """
    )
    op.execute(
        "CREATE TRIGGER bronze_object_guard BEFORE UPDATE OR DELETE ON bronze_object "
        "FOR EACH ROW EXECUTE FUNCTION bronze_object_guard();"
    )
    op.execute(
        "CREATE TRIGGER bronze_object_no_truncate BEFORE TRUNCATE ON bronze_object "
        "FOR EACH STATEMENT EXECUTE FUNCTION audit_event_append_only();"
    )

    op.execute(
        """
        CREATE FUNCTION ocr_field_guard() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.id IS DISTINCT FROM OLD.id
               OR NEW.document_id IS DISTINCT FROM OLD.document_id
               OR NEW.page IS DISTINCT FROM OLD.page
               OR NEW.name IS DISTINCT FROM OLD.name
               OR NEW.value IS DISTINCT FROM OLD.value
               OR NEW.confidence IS DISTINCT FROM OLD.confidence
               OR NEW.bbox IS DISTINCT FROM OLD.bbox THEN
                RAISE EXCEPTION 'ocr_field: what the engine read is never overwritten; use corrected_value'
                    USING ERRCODE = 'insufficient_privilege';
            END IF;
            RETURN NEW;
        END;
        $$;
        """
    )
    op.execute(
        "CREATE TRIGGER ocr_field_guard BEFORE UPDATE ON ocr_field "
        "FOR EACH ROW EXECUTE FUNCTION ocr_field_guard();"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS ocr_field_guard ON ocr_field")
    op.execute("DROP FUNCTION IF EXISTS ocr_field_guard()")
    op.execute("DROP TRIGGER IF EXISTS bronze_object_no_truncate ON bronze_object")
    op.execute("DROP TRIGGER IF EXISTS bronze_object_guard ON bronze_object")
    op.execute("DROP FUNCTION IF EXISTS bronze_object_guard()")
    for table in (
        "ocr_field",
        "ocr_document",
        "ingestion_run_object",
        "bronze_object",
        "ingestion_run",
        "source",
        "topic_request",
    ):
        op.drop_table(table)
