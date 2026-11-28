"""The demo shop's drawn phone: its thread (build plan 5.7; task A2.3)

Revision ID: a005
Revises: a004
Create Date: 2026-11-29
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a005"
down_revision: str | Sequence[str] | None = "a004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "demo_sms",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("pharmacy_id", sa.String(), nullable=True),
        sa.Column("direction", sa.String(), nullable=False),
        sa.Column("text", sa.String(), nullable=False),
        sa.Column("at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_demo_sms_pharmacy_id", "demo_sms", ["pharmacy_id"])


def downgrade() -> None:
    op.drop_index("ix_demo_sms_pharmacy_id", table_name="demo_sms")
    op.drop_table("demo_sms")
