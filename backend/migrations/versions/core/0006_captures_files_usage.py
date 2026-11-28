"""Capture changes: stored_file, ai_usage, idempotency_key, and the capture's file, hash, key
and cost (build plan 2.2, 4.2; task I2.3)

Revision ID: 0006
Revises: 0005
Create Date: 2026-11-29
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | Sequence[str] | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "stored_file",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("pharmacy_id", sa.String(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("mime", sa.String(), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(), nullable=False),
        sa.Column("bytes", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["pharmacy_id"], ["pharmacy.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_stored_file_pharmacy_id", "stored_file", ["pharmacy_id"])
    op.create_table(
        "ai_usage",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("pharmacy_id", sa.String(), nullable=False),
        sa.Column("month", sa.String(), nullable=False),
        sa.Column("component", sa.String(), nullable=False),
        sa.Column("calls", sa.Integer(), nullable=False),
        sa.Column("in_tokens", sa.Integer(), nullable=False),
        sa.Column("out_tokens", sa.Integer(), nullable=False),
        sa.Column("cost_usd", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(["pharmacy_id"], ["pharmacy.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("pharmacy_id", "month", "component", name="uq_ai_usage_month"),
    )
    op.create_table(
        "idempotency_key",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("pharmacy_id", sa.String(), nullable=False),
        sa.Column("key", sa.String(), nullable=False),
        sa.Column("route", sa.String(), nullable=False),
        sa.Column("request_hash", sa.String(), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=False),
        sa.Column("response", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["pharmacy_id"], ["pharmacy.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("pharmacy_id", "key", name="uq_idempotency_shop_key"),
    )
    op.create_index("ix_idempotency_key_created_at", "idempotency_key", ["created_at"])
    with op.batch_alter_table("capture") as b:
        b.add_column(sa.Column("file_id", sa.String(), nullable=True))
        b.add_column(sa.Column("image_sha256", sa.String(), nullable=True))
        b.add_column(sa.Column("idempotency_key", sa.String(), nullable=True))
        b.add_column(sa.Column("cost_usd", sa.Float(), nullable=True))
        b.create_foreign_key("fk_capture_file_id", "stored_file", ["file_id"], ["id"])


def downgrade() -> None:
    with op.batch_alter_table("capture") as b:
        b.drop_constraint("fk_capture_file_id", type_="foreignkey")
        b.drop_column("cost_usd")
        b.drop_column("idempotency_key")
        b.drop_column("image_sha256")
        b.drop_column("file_id")
    op.drop_index("ix_idempotency_key_created_at", table_name="idempotency_key")
    op.drop_table("idempotency_key")
    op.drop_table("ai_usage")
    op.drop_index("ix_stored_file_pharmacy_id", table_name="stored_file")
    op.drop_table("stored_file")
