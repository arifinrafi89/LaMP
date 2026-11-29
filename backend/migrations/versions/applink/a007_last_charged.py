"""When Banglalink last charged a subscription (build plan 3.3; A3.3): LaMP Plus's renewal date

Revision ID: a007
Revises: a006
Create Date: 2026-11-29
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a007"
down_revision: str | Sequence[str] | None = "a006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("subscriber") as b:
        b.add_column(sa.Column("last_charged_on", sa.Date(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("subscriber") as b:
        b.drop_column("last_charged_on")
