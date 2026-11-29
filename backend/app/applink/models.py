"""Applink tables (build plan 4.3; migration branch `applink`).

Built task by task: the subscription mirror and consents arrive with sign-in (A1.2); the
callbacks add subscription_event (A2.1); families and SMS add family_contact, sms_message
and sms_inbound (A2.2); the BDT 10 charge adds charge and charge_event (A3.1). Times are naive UTC.

A family's address is never stored in the clear: `ref_hash` (an HMAC with PHONE_PEPPER) finds
it, `ref_enc` (sealed) is read back only to send an SMS, and both live only in family_contact,
linked to nothing but the card code. SMS rows keep the recipient's hash, never the address.
"""
from datetime import date, datetime

from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, UniqueConstraint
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
    # Banglalink's lastChargedDate (Dhaka time), from the nightly reconcile: Plus renews a month on.
    last_charged_on: Mapped[date | None] = mapped_column(Date, nullable=True, default=None)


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


class FamilyContact(Base):
    """A family's SMS link to one card (plan 3.4). One phone per card at a time; a phone may
    follow up to 5 cards. PENDING until Banglalink says REGISTERED (expired after 48 hours),
    then ON; STOPPED by LAMP STOP, the owner, or an UNREGISTERED notification; FAILED after
    3 undeliverable SMS in a row or a refused subscribe."""

    __tablename__ = "family_contact"
    # Ids are never reused (SQLite would hand a deleted row's id on): job keys name a contact.
    __table_args__ = {"sqlite_autoincrement": True}
    id: Mapped[int] = mapped_column(primary_key=True)
    pharmacy_id: Mapped[str] = mapped_column(ForeignKey("pharmacy.id"), index=True)
    card_code: Mapped[str] = mapped_column(String, index=True)
    ref_hash: Mapped[str] = mapped_column(String, index=True)   # the family's address, keyed hash
    ref_enc: Mapped[str] = mapped_column(String)                 # the address, sealed
    join_route: Mapped[str] = mapped_column(String)              # text | counter
    phone_hash: Mapped[str | None] = mapped_column(String, nullable=True)  # counter route only
    phone_enc: Mapped[str | None] = mapped_column(String, nullable=True)   # counter route only
    sms_status: Mapped[str] = mapped_column(String)              # PENDING | ON | STOPPED | FAILED
    language: Mapped[str] = mapped_column(String, default="bn")
    consent_id: Mapped[int | None] = mapped_column(ForeignKey("applink_consent.id"), nullable=True)
    undeliverable_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(DateTime)


class SmsMessage(Base):
    """One SMS we sent (plan 3.6). `dedupe_key` stops a second card SMS or reminder; the
    delivery report finds the row by Applink's `request_id`."""

    __tablename__ = "sms_message"
    id: Mapped[int] = mapped_column(primary_key=True)
    pharmacy_id: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    app: Mapped[str] = mapped_column(String)
    contact_id: Mapped[int | None] = mapped_column(ForeignKey("family_contact.id"), nullable=True)
    recipient_hash: Mapped[str] = mapped_column(String, index=True)
    template: Mapped[str] = mapped_column(String)   # card | plan | reminder | receipt | balance | help | …
    language: Mapped[str] = mapped_column(String)
    request_id: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    status: Mapped[str] = mapped_column(String)     # sent | failed
    status_code: Mapped[str | None] = mapped_column(String, nullable=True)
    dlr_status: Mapped[str | None] = mapped_column(String, nullable=True)  # DELIVERED | UNDELIVERABLE | …
    dedupe_key: Mapped[str | None] = mapped_column(String, nullable=True, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(DateTime)


class SmsInbound(Base):
    """One text a family sent to 21213 (plan 3.5), as a command and its outcome; never the
    text itself. `request_id` drops a repeat; the wrong-code count reads `outcome`."""

    __tablename__ = "sms_inbound"
    id: Mapped[int] = mapped_column(primary_key=True)
    app: Mapped[str] = mapped_column(String)
    request_id: Mapped[str] = mapped_column(String, unique=True)
    source_hash: Mapped[str] = mapped_column(String, index=True)
    command: Mapped[str] = mapped_column(String)    # code | balance | stop | help | otp | unknown
    card_code: Mapped[str | None] = mapped_column(String, nullable=True)
    outcome: Mapped[str] = mapped_column(String)    # joined | replied | refused | not_found | limited | ignored
    created_at: Mapped[datetime] = mapped_column(DateTime)


class DemoSms(Base):
    """The drawn phone's thread in a demo or team-test shop (plan 5.7). Its number is made up
    and only ever reaches the mock, so the texts themselves are kept, which no real SMS is."""

    __tablename__ = "demo_sms"
    id: Mapped[int] = mapped_column(primary_key=True)
    pharmacy_id: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    direction: Mapped[str] = mapped_column(String)  # in: the phone texted 21213 · out: LaMP texted it
    text: Mapped[str] = mapped_column(String)
    at: Mapped[datetime] = mapped_column(DateTime)


class Charge(Base):
    """One CaaS charge on the owner's mobile balance (plan 3.7): the BDT 10 credit record.
    `external_trx_id` is made and saved before the first call; the amount comes from config.
    Applink's `requestCorrelator` (the OTP's reference) is kept sealed."""

    __tablename__ = "charge"
    id: Mapped[str] = mapped_column(String, primary_key=True)          # chg-<hex>
    pharmacy_id: Mapped[str] = mapped_column(ForeignKey("pharmacy.id"), index=True)
    owner_id: Mapped[str] = mapped_column(ForeignKey("owner.id"))
    product: Mapped[str] = mapped_column(String)                       # credit_record
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    external_trx_id: Mapped[str] = mapped_column(String, unique=True)
    request_correlator_enc: Mapped[str | None] = mapped_column(String, nullable=True)
    internal_trx_id: Mapped[str | None] = mapped_column(String, nullable=True)
    # CREATED GEN_SENT OTP_SENT VERIFYING AWAIT_RESULT UNKNOWN PAID FAILED EXPIRED PARTIAL
    status: Mapped[str] = mapped_column(String)
    otp_attempts: Mapped[int] = mapped_column(Integer, default=0)
    paid_amount: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    balance_due: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    last_code: Mapped[str | None] = mapped_column(String, nullable=True)
    reason: Mapped[str | None] = mapped_column(String, nullable=True)
    otp_sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    alerted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)  # no notification in 30 min
    created_at: Mapped[datetime] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(DateTime)


class ChargeEvent(Base):
    """One move of a charge's state, with the Applink code that caused it."""

    __tablename__ = "charge_event"
    id: Mapped[int] = mapped_column(primary_key=True)
    charge_id: Mapped[str] = mapped_column(ForeignKey("charge.id"), index=True)
    from_status: Mapped[str | None] = mapped_column(String, nullable=True)
    to_status: Mapped[str] = mapped_column(String)
    code: Mapped[str | None] = mapped_column(String, nullable=True)
    at: Mapped[datetime] = mapped_column(DateTime)
