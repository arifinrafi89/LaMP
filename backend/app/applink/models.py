"""Applink tables (build plan 4.3; migration branch `applink`).

Built task by task: the subscription mirror and consents arrive with sign-in (A1.2); the
callbacks add subscription_event (A2.1); families, SMS and charges add theirs in A2.2 and
A3.1. Times are naive UTC.
"""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.models import Base


class Subscriber(Base):
    """Our mirror of one Applink subscription (plan 3.3). No Applink call is made on sign-in
    or page load: entitlements are read from here, kept up to date by the notification
    callback and the nightly check."""

    __tablename__ = "subscriber"
    __table_args__ = (UniqueConstraint("app", "subscriber_ref", name="uq_subscriber_app_ref"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    app: Mapped[str] = mapped_column(String)             # core | plus
    subscriber_ref: Mapped[str] = mapped_column(String)  # exactly as Applink returned it (masked)
    owner_id: Mapped[str | None] = mapped_column(ForeignKey("owner.id"), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String)          # REGISTERED, INITIAL, REG_PENDING, …
    frequency: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(DateTime)
    last_notified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class SubscriptionEvent(Base):
    """One subscription notification as Applink sent it (plan 2.3, 4.3), less its password.
    `dedupe_key` (app, subscriber, status, time stamp) drops a repeat; `applink_ts` keeps a
    late, older notification from overwriting a newer status."""

    __tablename__ = "subscription_event"
    id: Mapped[int] = mapped_column(primary_key=True)
    app: Mapped[str] = mapped_column(String)
    subscriber_ref: Mapped[str] = mapped_column(String)
    status: Mapped[str] = mapped_column(String)          # as normalised; the raw text if unknown
    frequency: Mapped[str | None] = mapped_column(String, nullable=True)
    applink_ts: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)  # Applink's stamp
    received_at: Mapped[datetime] = mapped_column(DateTime)
    applied: Mapped[bool] = mapped_column(Boolean, default=False)  # it set the mirror's status
    dedupe_key: Mapped[str] = mapped_column(String, unique=True)
    __table_args__ = (Index("ix_subscription_event_ref", "app", "subscriber_ref"),)


class ApplinkConsent(Base):
    """What a person agreed to, word for word by version (plan 3.3, 3.4, 13.3). Named so it
    can't clash with the lenders' `consent` table."""

    __tablename__ = "applink_consent"
    id: Mapped[int] = mapped_column(primary_key=True)
    subject: Mapped[str] = mapped_column(String)     # owner | family
    subject_id: Mapped[str] = mapped_column(String, index=True)  # owner id, or the family's card code
    purpose: Mapped[str] = mapped_column(String)     # terms | privacy | family_sms | plus
    wording_version: Mapped[str] = mapped_column(String)
    price_text: Mapped[str | None] = mapped_column(String, nullable=True)
    channel: Mapped[str] = mapped_column(String)     # app | counter | sms
    given_at: Mapped[datetime] = mapped_column(DateTime)
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
