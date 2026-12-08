"""Control plane: config registry, tenants, tenant secrets and schemas, platform audit log.

Revision ID: c0001
Revises:
Create Date: 2026-12-08
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.models.control import CEILING_CHECK
from app.models.ddl import append_only_sql

revision = "c0001"
down_revision = None
branch_labels = None
depends_on = None


def _ts(name: str) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())


def upgrade() -> None:
    op.create_table(
        "config_default",
        sa.Column("key", sa.String(120), nullable=False),
        sa.Column("value", postgresql.JSONB(), nullable=False),
        sa.Column("min_value", sa.Float(), nullable=True),
        sa.Column("max_value", sa.Float(), nullable=True),
        sa.Column("exclusive_max", sa.Float(), nullable=True),
        sa.Column("client_override", sa.String(12), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        _ts("updated_at"),
        sa.PrimaryKeyConstraint("key", name="pk_config_default"),
        sa.CheckConstraint(CEILING_CHECK, name="ck_config_default_ceiling_below_one"),
        sa.CheckConstraint(
            "client_override in ('any', 'lower_only', 'none')", name="ck_config_default_client_override"
        ),
    )
    op.create_table(
        "tenant",
        sa.Column("client_id", sa.Uuid(), nullable=False),
        sa.Column("slug", sa.String(40), nullable=False),
        sa.Column("display_name", sa.String(200), nullable=False),
        sa.Column("backend", sa.String(8), nullable=False),
        sa.Column("neon_project_id", sa.String(80), nullable=True),
        sa.Column("region", sa.String(60), nullable=True),
        sa.Column("database_name", sa.String(63), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        _ts("created_at"),
        sa.PrimaryKeyConstraint("client_id", name="pk_tenant"),
        sa.UniqueConstraint("slug", name="uq_tenant_slug"),
        sa.CheckConstraint("backend in ('local', 'neon')", name="ck_tenant_backend"),
        sa.CheckConstraint("slug ~ '^[a-z][a-z0-9-]{1,38}[a-z0-9]$'", name="ck_tenant_slug"),
    )
    op.create_table(
        "client_config",
        sa.Column("client_id", sa.Uuid(), nullable=False),
        sa.Column("key", sa.String(120), nullable=False),
        sa.Column("value", postgresql.JSONB(), nullable=False),
        sa.Column("set_by", sa.String(120), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        _ts("set_at"),
        sa.PrimaryKeyConstraint("client_id", "key", name="pk_client_config"),
        sa.ForeignKeyConstraint(
            ["client_id"], ["tenant.client_id"], name="fk_client_config_client_id_tenant"
        ),
        sa.ForeignKeyConstraint(["key"], ["config_default.key"], name="fk_client_config_key_config_default"),
        sa.CheckConstraint(CEILING_CHECK, name="ck_client_config_ceiling_below_one"),
    )
    op.create_table(
        "tenant_secret",
        sa.Column("client_id", sa.Uuid(), nullable=False),
        sa.Column("connection_uri_encrypted", sa.Text(), nullable=False),
        _ts("rotated_at"),
        sa.PrimaryKeyConstraint("client_id", name="pk_tenant_secret"),
        sa.ForeignKeyConstraint(
            ["client_id"], ["tenant.client_id"], name="fk_tenant_secret_client_id_tenant"
        ),
    )
    op.create_table(
        "tenant_schema",
        sa.Column("client_id", sa.Uuid(), nullable=False),
        sa.Column("schema_name", sa.String(63), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("created_by_run_id", sa.Uuid(), nullable=True),
        _ts("created_at"),
        sa.PrimaryKeyConstraint("client_id", "schema_name", name="pk_tenant_schema"),
        sa.ForeignKeyConstraint(
            ["client_id"], ["tenant.client_id"], name="fk_tenant_schema_client_id_tenant"
        ),
    )
    # Platform audit log: same shape and the same append-only trigger as the main database.
    op.create_table(
        "audit_event",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor", sa.String(120), nullable=False),
        sa.Column("action", sa.String(80), nullable=False),
        sa.Column("entity_type", sa.String(60), nullable=False),
        sa.Column("entity_id", sa.String(80), nullable=True),
        sa.Column("details", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("prev_hash", sa.String(64), nullable=False),
        sa.Column("hash", sa.String(64), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_audit_event"),
        sa.UniqueConstraint("hash", name="uq_audit_event_hash"),
    )
    op.create_index("ix_audit_event_occurred_at", "audit_event", ["occurred_at"])
    op.create_index("ix_audit_event_action", "audit_event", ["action"])
    for statement in append_only_sql():
        op.execute(statement)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS audit_event_no_truncate ON audit_event")
    op.execute("DROP TRIGGER IF EXISTS audit_event_no_update_delete ON audit_event")
    op.execute("DROP FUNCTION IF EXISTS audit_event_append_only()")
    for table in (
        "audit_event",
        "tenant_schema",
        "tenant_secret",
        "client_config",
        "tenant",
        "config_default",
    ):
        op.drop_table(table)
