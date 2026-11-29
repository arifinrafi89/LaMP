"""LaMP Plus, BDT 50 a month on the Plus app's subscription (build plan 3.3; task A3.2).

    NONE / STOPPED   the owner agrees to the price, word for word (a consent row, channel app),
                     and Applink texts a code from the Plus app       -> OTP_SENT
    OTP_SENT         the owner types it: /otp/verify on the Plus app gives the owner's Plus id,
                     which keys the Plus `subscriber` row             -> ACTIVE or PENDING
    PENDING          REG_PENDING or INITIAL: waiting for Banglalink; after 48 hours, NONE
    ACTIVE           REGISTERED or TRIAL: Cash, Plan, Approvals, Ask and scans without a limit
    BLOCKED          TEMPORARY_BLOCKED: the renewal failed; the free features stay
    STOPPED          UNREGISTERED: cancelled in the app, or Banglalink stopped it; starting
                     again needs a fresh consent and a fresh code

The status comes from our mirror (`subscriber`, app "plus"), which the subscription
notification keeps up to date; no Applink call is made to read it. The plan in the access
token follows at the next refresh (`sessions.plan_of`). The Plus app starts with its own code
because, with masking on, the two apps may give the same owner different ids (plan Q11).
"""
import calendar
import logging
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.problems import ApiProblem
from app.applink import otp
from app.applink.client.factory import client_for
from app.applink.config import get_settings
from app.applink.models import ApplinkConsent, Subscriber
from app.auth import crypto, ratelimit, signin
from app.auth.legal import PLUS_WORDING
from app.auth.models import OtpChallenge
from app.db.models import Owner, Pharmacy
from app.engines import logbus

log = logging.getLogger("lamp.applink.plus")

PURPOSE = "plus"
DEMO_NUMBER = "01999990031"      # the demo owner has no number: the mock's happy path
PENDING_FOR = timedelta(hours=48)
_STATUS = {"REGISTERED": "ACTIVE", "TRIAL": "ACTIVE", "REG_PENDING": "PENDING", "INITIAL": "PENDING",
           "TEMPORARY_BLOCKED": "BLOCKED", "UNREGISTERED": "STOPPED"}


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def mirror_of(db: Session, owner_id: str) -> Subscriber | None:
    return db.scalar(select(Subscriber).where(Subscriber.app == "plus", Subscriber.owner_id == owner_id)
                     .order_by(Subscriber.updated_at.desc(), Subscriber.id.desc()))


def _open_code(db: Session, owner_id: str, now: datetime) -> OtpChallenge | None:
    return db.scalar(select(OtpChallenge).where(OtpChallenge.purpose == PURPOSE, OtpChallenge.owner_id == owner_id,
                                                OtpChallenge.status == "SENT", OtpChallenge.expires_at > now)
                     .order_by(OtpChallenge.created_at.desc()))


def status_of(db: Session, owner_id: str) -> str:
    """NONE, OTP_SENT, PENDING, ACTIVE, BLOCKED or STOPPED, as the app shows it."""
    now = _now()
    row = mirror_of(db, owner_id)
    status = _STATUS.get(row.status, "NONE") if row else "NONE"
    if status == "PENDING" and now - row.updated_at > PENDING_FOR:
        status = "NONE"
    if status in ("NONE", "STOPPED") and _open_code(db, owner_id, now) is not None:
        return "OTP_SENT"
    return status


def renews_on(row: Subscriber | None, status: str) -> date | None:
    """A month after Banglalink last charged it (the nightly reconcile keeps that date)."""
    if status != "ACTIVE" or row is None or row.last_charged_on is None:
        return None
    d = row.last_charged_on
    y, mth = d.year + d.month // 12, d.month % 12 + 1
    return date(y, mth, min(d.day, calendar.monthrange(y, mth)[1]))


def view(db: Session, owner_id: str) -> dict:
    status = status_of(db, owner_id)
    return {"status": status, "renews_on": renews_on(mirror_of(db, owner_id), status)}


def _number(owner: Owner, shop: Pharmacy | None) -> str:
    number = crypto.unseal(owner.phone_enc, purpose=signin.OWNER_PHONE)
    if number == signin.DEMO_PHONE:
        if shop is None or shop.kind != "demo":
            raise ApiProblem(409, "invalid", "Sign in with your Banglalink number to start LaMP Plus.")
        number = DEMO_NUMBER
    return otp.number_for(number)


def start(db: Session, owner: Owner, shop: Pharmacy | None, price_text: str, wording_version: str) -> dict:
    """The owner agreed to the price: record it and text the code from the Plus app. Already on
    (or waiting for Banglalink): nothing is sent. A code sent in the last 30 seconds is kept."""
    if wording_version != PLUS_WORDING or price_text.strip() != get_settings().price_plus_text:
        raise ApiProblem(422, "invalid", "The price or its wording has changed. Update the app and read it again.")
    now = _now()
    current = status_of(db, owner.id)
    if current in ("ACTIVE", "PENDING", "BLOCKED"):
        return view(db, owner.id)
    if (open_ := _open_code(db, owner.id, now)) is not None and (now - open_.created_at).total_seconds() < otp.RESEND_AFTER_S:
        return view(db, owner.id)
    number = _number(owner, shop)
    who = crypto.phone_hash(number)
    ratelimit.hit(db, ratelimit.OTP_PER_NUMBER_15M, who)
    ratelimit.hit(db, ratelimit.OTP_PER_NUMBER_DAY, who)
    db.add(ApplinkConsent(subject="owner", subject_id=owner.id, purpose="plus", wording_version=wording_version,
                          price_text=price_text.strip(), channel="app", given_at=now))
    db.commit()  # the consent and the tries count even if Applink fails
    otp.send(db, number, purpose=PURPOSE, app="plus", language=owner.language, owner_id=owner.id,
             pharmacy_kind=shop.kind if shop else None)
    logbus.log("T1", "PLUS", "plus_code_sent", db, pharmacy=owner.pharmacy_id)
    return view(db, owner.id)


def confirm(db: Session, owner: Owner, shop: Pharmacy | None, code: str) -> dict:
    """The code from the Plus app. Errors as at sign-in: otp_wrong, otp_expired, otp_too_many."""
    ch = _open_code(db, owner.id, _now()) or db.scalar(
        select(OtpChallenge).where(OtpChallenge.purpose == PURPOSE, OtpChallenge.owner_id == owner.id)
        .order_by(OtpChallenge.created_at.desc()))
    if ch is None:
        raise ApiProblem(400, "otp_expired", "Start LaMP Plus again to get a code.")
    verified = otp.check(db, ch.id, code, purpose=PURPOSE, owner_id=owner.id,
                         pharmacy_kind=shop.kind if shop else None)
    signin.mirror(db, "plus", verified.subscriber_ref, verified.subscription_status, owner.id)
    logbus.log("T1", "PLUS", "plus_started", db, pharmacy=owner.pharmacy_id, status=verified.subscription_status)
    return view(db, owner.id)


def cancel(db: Session, owner: Owner, shop: Pharmacy | None) -> dict:
    """Stop LaMP Plus: unsubscribe on the Plus app and withdraw the consent. Banglalink's
    notification confirms it; nothing on: the status as it is."""
    row = mirror_of(db, owner.id)
    if row is None or row.status == "UNREGISTERED":
        return view(db, owner.id)
    reply = client_for(shop.kind if shop else None).unsubscribe("plus", row.subscriber_ref)
    if reply.timed_out or not reply.ok:
        log.error("LaMP Plus cancel answered %s", reply.status_code or "nothing")
        raise otp.applink_down()
    now = _now()
    row.status, row.updated_at = "UNREGISTERED", now
    for c in db.scalars(select(ApplinkConsent).where(ApplinkConsent.subject == "owner",
                                                     ApplinkConsent.subject_id == owner.id,
                                                     ApplinkConsent.purpose == "plus",
                                                     ApplinkConsent.withdrawn_at.is_(None))):
        c.withdrawn_at = now
    logbus.log("T1", "PLUS", "plus_stopped", db, pharmacy=owner.pharmacy_id)
    return view(db, owner.id)
