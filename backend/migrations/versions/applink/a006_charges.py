"""The BDT 10 credit-record charge: charge and charge_event (build plan 3.7, 4.3; task A3.1)

Revision ID: a006
Revises: a005
Create Date: 2026-11-29
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a006"
down_revision: str | Sequence[str] | None = "a005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "charge",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("pharmacy_id", sa.String(), nullable=False),
        sa.Column("owner_id", sa.String(), nullable=False),
        sa.Column("product", sa.String(), nullable=False),
        sa.Column("amount", sa.Numeric(10, 2), nullable=False),
        sa.Column("external_trx_id", sa.String(), nullable=False),
        sa.Column("request_correlator_enc", sa.String(), nullable=True),
        sa.Column("internal_trx_id", sa.String(), nullable=True),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("otp_attempts", sa.Integer(), nullable=False),
        sa.Column("paid_amount", sa.Numeric(10, 2), nullable=True),
        sa.Column("balance_due", sa.Numeric(10, 2), nullable=True),
        sa.Column("last_code", sa.String(), nullable=True),
        sa.Column("reason", sa.String(), nullable=True),
        sa.Column("otp_sent_at", sa.DateTime(), nullable=True),
        sa.Column("alerted_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["pharmacy_id"], ["pharmacy.id"]),
        sa.ForeignKeyConstraint(["owner_id"], ["owner.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("external_trx_id"),
    )
    op.create_index("ix_charge_pharmacy_id", "charge", ["pharmacy_id"])
    op.create_table(
        "charge_event",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("charge_id", sa.String(), nullable=False),
        sa.Column("from_status", sa.String(), nullable=True),
        sa.Column("to_status", sa.String(), nullable=False),
        sa.Column("code", sa.String(), nullable=True),
        sa.Column("at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["charge_id"], ["charge.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_charge_event_charge_id", "charge_event", ["charge_id"])


def downgrade() -> None:
    op.drop_index("ix_charge_event_charge_id", table_name="charge_event")
    op.drop_table("charge_event")
    op.drop_index("ix_charge_pharmacy_id", table_name="charge")
    op.drop_table("charge")
