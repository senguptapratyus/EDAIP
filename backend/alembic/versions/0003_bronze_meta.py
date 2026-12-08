"""Bronze objects record how they were obtained (URL or query, licence, connector version).

The guard trigger now also keeps `meta` unchanged, like the rest of an object's identity.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-08
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

_GUARD = """
CREATE OR REPLACE FUNCTION bronze_object_guard() RETURNS trigger LANGUAGE plpgsql AS $$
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
       OR NEW.collected_at IS DISTINCT FROM OLD.collected_at
       {meta} THEN
        RAISE EXCEPTION 'bronze_object identity is immutable (key, hash, size, type, source, run{meta_label})'
            USING ERRCODE = 'insufficient_privilege';
    END IF;
    RETURN NEW;
END;
$$;
"""


def upgrade() -> None:
    op.add_column("bronze_object", sa.Column("meta", postgresql.JSONB(), nullable=False, server_default="{}"))
    op.execute(_GUARD.format(meta="OR NEW.meta IS DISTINCT FROM OLD.meta", meta_label=", meta"))


def downgrade() -> None:
    op.execute(_GUARD.format(meta="", meta_label=""))
    op.drop_column("bronze_object", "meta")
