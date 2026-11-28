"""The subscription mirror (build plan 3.3; task A2.1).

Applink tells us about every subscription change by notification (the callback in
callbacks.py, run as a job). `apply_notification` keeps `subscriber` in step with it:

- every notification is kept once in `subscription_event` (a repeat is dropped);
- a late notification older than the one already applied changes nothing, so a delayed
  REGISTERED can't undo a newer TEMPORARY_BLOCKED;
- a notification for someone we don't know yet makes an unlinked `subscriber` row: a family
  that subscribed before texting its code (plan 3.4 step 5), linked once the code arrives;
- a status we don't recognise is kept in the event row but doesn't touch the mirror.

What a change means for a family (A2.2: the card SMS, STOPPED) or for LaMP Plus (A3.2) is
theirs to add, as listeners: `@on_change` gets (db, subscriber, old_status, new_status),
inside the same transaction. Entitlements read the mirror (`auth.sessions.plan_of`), so a
Plus REGISTERED or UNREGISTERED takes effect at the owner's next token refresh.
"""
import logging
from collections.abc import Callable
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.applink import codes, tel
from app.applink.models import Subscriber, SubscriptionEvent

log = logging.getLogger("lamp.applink.subscriptions")

Listener = Callable[[Session, Subscriber, str | None, str], None]
LISTENERS: list[Listener] = []

# Applink's notification stamps: its samples use yyyyMMddHHmmss; the others are accepted
# in case the live platform differs (sandbox item 2 shows the real one). All-digit stamps go
# by length: strptime alone would read the 10-digit yyMMddHHmm as the year 2611.
_DIGIT_FORMATS = {14: "%Y%m%d%H%M%S", 12: "%Y%m%d%H%M", 10: "%y%m%d%H%M"}
_TS_FORMATS = ("%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d %H:%M:%S")


def on_change(fn: Listener) -> Listener:
    """Register `fn(db, subscriber, old, new)`, called when a notification changes a status."""
    if fn not in LISTENERS:
        LISTENERS.append(fn)
    return fn


def applink_time(raw: str | None) -> datetime | None:
    """Applink's time stamp as a naive datetime, or None if it isn't one we can read. Only ever
    compared with Applink's other stamps, so its time zone doesn't matter."""
    text = (raw or "").strip()
    formats = (_DIGIT_FORMATS[len(text)],) if text.isdigit() and len(text) in _DIGIT_FORMATS else \
        () if text.isdigit() else _TS_FORMATS
    for fmt in formats:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def apply_notification(db: Session, app: str, body: dict, dedupe_key: str,
                       now: datetime | None = None) -> SubscriptionEvent | None:
    """Record one notification and bring the mirror up to date. None if it was a repeat."""
    if db.scalar(select(SubscriptionEvent.id).where(SubscriptionEvent.dedupe_key == dedupe_key)) is not None:
        return None
    now = now or _now()
    ref = str(body["subscriberId"]).strip()
    raw = str(body.get("status") or "").strip()
    status = codes.subscription_status(raw)
    frequency = (str(body.get("frequency") or "").strip() or None)
    ts = applink_time(body.get("timeStamp"))
    event = SubscriptionEvent(app=app, subscriber_ref=ref, status=status or raw.upper()[:40] or "UNKNOWN",
                              frequency=frequency, applink_ts=ts, received_at=now, applied=False,
                              dedupe_key=dedupe_key)
    db.add(event)
    db.flush()
    if status is None:
        log.warning("subscription notification with an unknown status on %s for %s", app, tel.mask(ref))
        return event

    if ts is not None and db.scalar(
            select(SubscriptionEvent.id).where(SubscriptionEvent.app == app, SubscriptionEvent.subscriber_ref == ref,
                                               SubscriptionEvent.applied.is_(True),
                                               SubscriptionEvent.applink_ts > ts).limit(1)) is not None:
        log.info("older subscription notification on %s for %s kept, not applied", app, tel.mask(ref))
        return event

    row = db.scalar(select(Subscriber).where(Subscriber.app == app, Subscriber.subscriber_ref == ref))
    old = None
    if row is None:
        row = Subscriber(app=app, subscriber_ref=ref, status=status, created_at=now, updated_at=now)
        db.add(row)
    else:
        old = row.status
    row.status, row.updated_at, row.last_notified_at = status, now, now
    if frequency:
        row.frequency = frequency
    event.applied = True
    db.flush()
    if old != status:
        log.info("subscription on %s for %s: %s -> %s", app, tel.mask(ref), old or "new", status)
        for fn in list(LISTENERS):
            fn(db, row, old, status)
    return event
