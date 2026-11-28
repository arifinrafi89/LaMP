"""Sending SMS and reading delivery reports (build plan 3.6; task A2.2).

    send(db, app="core", to=address, kind="card", lang="bn", shop=ph, contact=c,
         dedupe_key="card:12", pharmacy=ph.name, amount=6500, code="GL-7KQM-4XPA")

- One address per message, never a broadcast; the text comes from templates/ (amounts and
  the pharmacy's name only, length-checked in English and Bangla).
- A demo shop always gets the mock (client/factory.py), and so does the demo shop's drawn
  phone (plan 5.7, `demo_address()`), whoever sends to it: its number is made up and must
  never reach Applink. Its texts are kept for its thread (`demo_sms`). In mock mode the
  mock's delivery reports go through the callback path (`callbacks.deliver_mock`).
- At most 4 a second to Applink (it allows 5); the mock isn't throttled.
- `dedupe_key` makes a second send of the same card SMS or reminder a no-op.
- Nothing pushed between 21:00 and 08:00 Dhaka: `send_at(now)` gives the next allowed
  moment. Replies to a family's own text go at once.
- Every row keeps the recipient's keyed hash, never the address or the text.

Delivery reports (`applink.sms_report`): DELIVRD/DELIVERED and the like are normalised;
three UNDELIVERABLE in a row turn the family's contact FAILED, and the owner's History says so.
"""
import logging
import threading
import time
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.applink import callbacks, templates
from app.applink.client.factory import client_for
from app.applink.client.mock import MockClient
from app.applink.config import get_settings
from app.applink.models import DemoSms, FamilyContact, SmsMessage
from app.auth import crypto
from app.db.models import Pharmacy
from app.engines import logbus
from app.engines.common import DHAKA
from app.jobs.registry import job

log = logging.getLogger("lamp.applink.sms")

DEMO_NUMBER = "01999990020"      # the drawn phone (plan 5.7); only ever the mock's
QUIET_FROM, QUIET_UNTIL = 21, 8   # Dhaka hours: nothing pushed from 21:00 to 08:00
FAILED_AFTER = 3                  # undeliverable in a row
_DELIVERED = {"DELIVRD", "DELIVERED", "DELIVERY_SUCCESS", "SUCCESS", "S1000"}
_UNDELIVERABLE = {"UNDELIV", "UNDELIVERABLE", "UNDELIVERED", "FAILED", "EXPIRED", "REJECTED", "REJECTD",
                  "DELETED", "UNKNOWN_SUBSCRIBER"}


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def _dhaka(now: datetime) -> datetime:
    return now.replace(tzinfo=timezone.utc).astimezone(DHAKA)


def _utc(local: datetime) -> datetime:
    return local.astimezone(timezone.utc).replace(tzinfo=None)


def day_start(now: datetime) -> datetime:
    """Midnight in Dhaka of `now`'s day, as naive UTC: the start of "at most once a day"."""
    return _utc(_dhaka(now).replace(hour=0, minute=0, second=0, microsecond=0))


def quiet(now: datetime) -> bool:
    hour = _dhaka(now).hour
    return hour >= QUIET_FROM or hour < QUIET_UNTIL


def send_at(now: datetime, to: str | None = None) -> datetime:
    """`now`, or 08:00 Dhaka next if `now` is in the quiet hours. The drawn phone (`to`) has no
    quiet hours: judges may try the demo at any hour, and it reaches nobody."""
    if not quiet(now) or is_demo(to):
        return now
    local = _dhaka(now)
    morning = local.replace(hour=QUIET_UNTIL, minute=0, second=0, microsecond=0)
    if local.hour >= QUIET_FROM:
        morning += timedelta(days=1)
    return _utc(morning)


class _Throttle:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._last = 0.0

    def wait(self, per_second: int) -> None:
        with self._lock:
            gap = 1.0 / per_second - (time.monotonic() - self._last)
            if gap > 0:
                time.sleep(gap)
            self._last = time.monotonic()


_throttle = _Throttle()


def demo_address() -> str:
    """The drawn phone as Applink would show it to the core app (masked while masking is on)."""
    return client_for("demo").address("core", DEMO_NUMBER)


def is_demo(address: str | None) -> bool:
    return bool(address) and address.strip() == demo_address()


def client(shop_kind: str | None, address: str | None = None):
    """The client for a shop of this kind; always the mock for the drawn phone."""
    return client_for("demo" if is_demo(address) else shop_kind)


def hash_of(address: str) -> str:
    return crypto.phone_hash(address)


def sent_today(db: Session, recipient_hash: str, templates_: tuple[str, ...], now: datetime) -> int:
    return db.scalar(select(func.count()).select_from(SmsMessage).where(
        SmsMessage.recipient_hash == recipient_hash, SmsMessage.template.in_(templates_),
        SmsMessage.created_at >= day_start(now))) or 0


def send(db: Session, *, app: str, to: str, kind: str, lang: str, shop: Pharmacy | None,
         contact: FamilyContact | None = None, dedupe_key: str | None = None, now: datetime | None = None,
         **fields) -> SmsMessage:
    """Send one SMS and keep a row for it. A dedupe key already used returns that row."""
    if dedupe_key is not None:
        existing = db.scalar(select(SmsMessage).where(SmsMessage.dedupe_key == dedupe_key))
        if existing is not None:
            return existing
    now = now or utcnow()
    text = templates.render(kind, "bn" if lang == "bn" else "en", **fields)
    sender = client(shop.kind if shop is not None else None, to)
    if not isinstance(sender, MockClient):
        _throttle.wait(get_settings().tps)
    reply = sender.send_sms(app, to, text)
    msg = SmsMessage(pharmacy_id=shop.id if shop is not None else None, app=app,
                     contact_id=contact.id if contact is not None else None, recipient_hash=hash_of(to),
                     template=kind, language=lang, request_id=reply.get("requestId"),
                     status="sent" if reply.ok else "failed", status_code=reply.status_code,
                     dedupe_key=dedupe_key, created_at=now, updated_at=now)
    db.add(msg)
    if is_demo(to):
        db.add(DemoSms(pharmacy_id=shop.id if shop is not None else None, direction="out", text=text, at=now))
    db.flush()
    callbacks.deliver_mock(db, sender)
    if not reply.ok:
        log.warning("SMS %s on %s not sent: %s", kind, app, reply.status_code or "no answer")
    return msg


def delivery_status(raw: str | None) -> str:
    s = (raw or "").strip().upper()
    if s in _DELIVERED:
        return "DELIVERED"
    if s in _UNDELIVERABLE or s.startswith("UNDELIV"):
        return "UNDELIVERABLE"
    return s or "UNKNOWN"


def on_report(db: Session, app: str, body: dict, now: datetime | None = None) -> SmsMessage | None:
    msg = db.scalar(select(SmsMessage).where(SmsMessage.app == app, SmsMessage.request_id == body["requestId"].strip())
                    .order_by(SmsMessage.id.desc()))
    if msg is None:
        return None
    now = now or utcnow()
    status = delivery_status(body.get("deliveryStatus"))
    msg.dlr_status, msg.updated_at = status, now
    c = db.get(FamilyContact, msg.contact_id) if msg.contact_id else None
    if c is not None and status == "DELIVERED":
        c.undeliverable_count, c.updated_at = 0, now
    elif c is not None and status == "UNDELIVERABLE":
        c.undeliverable_count, c.updated_at = (c.undeliverable_count or 0) + 1, now
        if c.undeliverable_count >= FAILED_AFTER and c.sms_status == "ON":
            c.sms_status = "FAILED"
            logbus.log("T1", "FAMILY", "family_sms_failed", db, pharmacy=c.pharmacy_id,
                       customer=_label(db, c), undeliverable=c.undeliverable_count)
    db.flush()
    return msg


def _label(db: Session, c: FamilyContact) -> str | None:
    from app.db.models import PatientDue

    return db.scalar(select(PatientDue.label).where(PatientDue.code == c.card_code))


@job("applink.sms_report")
def sms_report(db: Session, payload: dict) -> None:
    on_report(db, payload["app"], callbacks.opened(payload))
