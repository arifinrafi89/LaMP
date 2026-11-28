"""Families on SMS: family_contact, sms_message, sms_inbound (build plan 3.4-3.6, 4.3; task A2.2)

Revision ID: a004
Revises: a003
Create Date: 2026-11-29
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a004"
down_revision: str | Sequence[str] | None = "a003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "family_contact",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("pharmacy_id", sa.String(), nullable=False),
        sa.Column("card_code", sa.String(), nullable=False),
        sa.Column("ref_hash", sa.String(), nullable=False),
        sa.Column("ref_enc", sa.String(), nullable=False),
        sa.Column("join_route", sa.String(), nullable=False),
        sa.Column("phone_hash", sa.String(), nullable=True),
        sa.Column("phone_enc", sa.String(), nullable=True),
        sa.Column("sms_status", sa.String(), nullable=False),
        sa.Column("language", sa.String(), nullable=False),
        sa.Column("consent_id", sa.Integer(), nullable=True),
        sa.Column("undeliverable_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["pharmacy_id"], ["pharmacy.id"]),
        sa.ForeignKeyConstraint(["consent_id"], ["applink_consent.id"]),
        sa.PrimaryKeyConstraint("id"),
        sqlite_autoincrement=True,
    )
    op.create_index("ix_family_contact_pharmacy_id", "family_contact", ["pharmacy_id"])
    op.create_index("ix_family_contact_card_code", "family_contact", ["card_code"])
    op.create_index("ix_family_contact_ref_hash", "family_contact", ["ref_hash"])
    op.create_table(
        "sms_message",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("pharmacy_id", sa.String(), nullable=True),
        sa.Column("app", sa.String(), nullable=False),
        sa.Column("contact_id", sa.Integer(), nullable=True),
        sa.Column("recipient_hash", sa.String(), nullable=False),
        sa.Column("template", sa.String(), nullable=False),
        sa.Column("language", sa.String(), nullable=False),
        sa.Column("request_id", sa.String(), nullable=True),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("status_code", sa.String(), nullable=True),
        sa.Column("dlr_status", sa.String(), nullable=True),
        sa.Column("dedupe_key", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["contact_id"], ["family_contact.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("dedupe_key"),
    )
    op.create_index("ix_sms_message_pharmacy_id", "sms_message", ["pharmacy_id"])
    op.create_index("ix_sms_message_recipient_hash", "sms_message", ["recipient_hash"])
    op.create_index("ix_sms_message_request_id", "sms_message", ["request_id"])
    op.create_table(
        "sms_inbound",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("app", sa.String(), nullable=False),
        sa.Column("request_id", sa.String(), nullable=False),
        sa.Column("source_hash", sa.String(), nullable=False),
        sa.Column("command", sa.String(), nullable=False),
        sa.Column("card_code", sa.String(), nullable=True),
        sa.Column("outcome", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("request_id"),
    )
    op.create_index("ix_sms_inbound_source_hash", "sms_inbound", ["source_hash"])


def downgrade() -> None:
    op.drop_index("ix_sms_inbound_source_hash", table_name="sms_inbound")
    op.drop_table("sms_inbound")
    for ix in ("request_id", "recipient_hash", "pharmacy_id"):
        op.drop_index(f"ix_sms_message_{ix}", table_name="sms_message")
    op.drop_table("sms_message")
    for ix in ("ref_hash", "card_code", "pharmacy_id"):
        op.drop_index(f"ix_family_contact_{ix}", table_name="family_contact")
    op.drop_table("family_contact")
