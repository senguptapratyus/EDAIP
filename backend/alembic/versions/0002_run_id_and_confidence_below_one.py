"""review_item.run_id (lineage across phases) and confidence strictly below 1.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-08
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("review_item", sa.Column("run_id", sa.Uuid(), nullable=True))
    op.create_index("ix_review_item_run_id", "review_item", ["run_id"])
    op.drop_constraint("ck_review_item_confidence", "review_item", type_="check")
    op.create_check_constraint(
        "ck_review_item_confidence",
        "review_item",
        "confidence is null or (confidence >= 0 and confidence < 1)",
    )


def downgrade() -> None:
    op.drop_constraint("ck_review_item_confidence", "review_item", type_="check")
    op.create_check_constraint(
        "ck_review_item_confidence",
        "review_item",
        "confidence is null or (confidence >= 0 and confidence <= 1)",
    )
    op.drop_index("ix_review_item_run_id", "review_item")
    op.drop_column("review_item", "run_id")
