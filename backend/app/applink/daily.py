"""The jobs that run every day (build plan D6, 1.4 C; task A3.3, part 1).

    08:00 Dhaka  brief.morning     one brief.send per real shop that finished setup
                 brief.send        the owner's 8 AM SMS (the free plan's), on the core app
    10:00 Dhaka  family.reminders  a family.reminder for each family that is ON and has a
                                   plan part falling due in two days
    02:00 Dhaka  applink.reconcile Banglalink's word on every subscription not confirmed for
                                   7 days, 10 at a time (plan 3.3); a changed status goes
                                   through the notification path, listeners and all
    every 5 min  caas.sweep        expire untyped charge codes; alert once on a charge with
                                   no charging notification for 30 minutes
    03:00 Dhaka  demo.reseed       the demo shop's figures back to the seed (db/reseed.py),
                                   its sign-ins kept, every other shop untouched

Each daily job only fans out: one job per shop or family, each in its own transaction with
its own retries, and a dedupe key so a retried or repeated day never texts anyone twice.
The reminder uses the same key as the owner's "Remind" button, so a family gets at most one
reminder a day. Demo and team-test shops are left out: their dates are fixed, and the owner
taps Remind on the drawn phone instead. No SMS holds a customer's name or a medicine.
"""
import logging
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.applink import caas, codes, services, sms, subscriptions
from app.applink.client.factory import client_for
from app.applink.family import join
from app.applink.models import FamilyContact, Subscriber
from app.db.models import Owner, PatientDue, Pharmacy
from app.engines import brief, logbus, patients
from app.jobs.registry import enqueue_new, job
from app.jobs.scheduler import daily, every

log = logging.getLogger("lamp.applink.daily")

REMIND_DAYS_BEFORE = 2
CONFIRM_EVERY = timedelta(days=7)
BATCH = 10  # getSubscriberChargingInfo takes at most 10

daily("brief.morning", "08:00")
daily("family.reminders", "10:00")
daily("applink.reconcile", "02:00")
daily("demo.reseed", "03:00")
every("caas.sweep", minutes=5)


def _owner(db: Session, pid: str) -> Owner | None:
    return db.scalar(select(Owner).where(Owner.pharmacy_id == pid, Owner.deleted_at.is_(None)))


@job("brief.morning")
def morning(db: Session, payload: dict) -> None:
    on = date.fromisoformat(payload["on"])
    for pid in brief.pharmacies_for_brief(db):
        enqueue_new(db, "brief.send", {"pharmacy_id": pid, "on": on.isoformat()}, dedupe_key=f"brief.send:{pid}:{on}")


@job("brief.send")
def send_brief(db: Session, payload: dict) -> None:
    pid, on = payload["pharmacy_id"], date.fromisoformat(payload["on"])
    shop, owner = db.get(Pharmacy, pid), _owner(db, pid)
    if shop is None or shop.deleted_at is not None or owner is None or not owner.subscriber_ref:
        return  # no shop any more, or no owner number to text
    logbus.set_shop(db, pid)
    b = brief.daily_brief(db, pid, on)
    sms.send(db, app="core", to=owner.subscriber_ref, kind="brief", lang=owner.language, shop=shop,
             dedupe_key=f"brief:{pid}:{on}", on=on, cash_now=b.cash_now,
             short_amount=b.shortfall.amount if b.shortfall else None,
             short_on=b.shortfall.date if b.shortfall else None,
             expiring_value=b.expiring_this_week, steps=b.approvals_waiting)
    logbus.log("T1", "BRIEF", "brief_sent", db, pharmacy=pid, on=on.isoformat())


@job("family.reminders")
def reminders(db: Session, payload: dict) -> None:
    """Plan parts due in two days, for the families of real shops who get SMS."""
    today = date.fromisoformat(payload["on"])
    due_on = today + timedelta(days=REMIND_DAYS_BEFORE)
    now = sms.utcnow()
    for part in patients.parts_due(db, due_on):
        shop = db.get(Pharmacy, part.pharmacy_id)
        if shop is None or shop.kind != "real" or shop.deleted_at is not None:
            continue
        d = db.scalar(select(PatientDue).where(PatientDue.pharmacy_id == part.pharmacy_id,
                                               PatientDue.code == part.code))
        if d is None or d.amount <= 0:
            continue  # paid off
        c = db.scalar(select(FamilyContact).where(FamilyContact.card_code == d.code,
                                                  FamilyContact.sms_status == "ON")
                      .order_by(FamilyContact.id.desc()))
        if c is None:
            continue
        plan = patients._plan(d)
        enqueue_new(db, "family.reminder", {"contact_id": c.id, "n": part.n, "of": plan.parts if plan else part.n,
                                            "amount": part.amount, "due_on": part.due_on.isoformat()},
                    run_at=sms.send_at(now, join.address_of(c)), dedupe_key=services.reminder_key(c.id, today))


@job("caas.sweep")
def charge_sweep(db: Session, payload: dict) -> None:
    caas.sweep(db)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


@job("applink.reconcile")
def reconcile(db: Session, payload: dict) -> None:
    """Ask Banglalink about each mirror row not confirmed for 7 days. Rows of the drawn phone
    are the mock's own and left alone. An answer that isn't S1000 changes nothing."""
    now = _utcnow()
    rows = [r for r in db.scalars(select(Subscriber).where(
        (Subscriber.last_confirmed_at.is_(None)) | (Subscriber.last_confirmed_at < now - CONFIRM_EVERY))
        .order_by(Subscriber.app, Subscriber.id)) if not sms.is_demo(r.subscriber_ref)]
    for app in ("core", "plus"):
        mine = [r for r in rows if r.app == app]
        for i in range(0, len(mine), BATCH):
            _confirm(db, app, mine[i:i + BATCH], now)


def _confirm(db: Session, app: str, batch: list[Subscriber], now: datetime) -> None:
    reply = client_for(None).charging_info(app, [r.subscriber_ref for r in batch])
    if reply.timed_out or not reply.ok:
        log.warning("reconcile on %s: %s for a batch of %d", app, reply.status_code or "no answer", len(batch))
        return
    by_ref = {str(e.get("subscriberId", "")).strip(): e for e in reply.get("destinationResponses") or []}
    for r in batch:
        e = by_ref.get(r.subscriber_ref)
        if not e or str(e.get("statusCode", "")).strip().upper() != "S1000":
            continue
        status = codes.subscription_status(e.get("subscriptionStatus"))
        if status is not None and status != r.status:
            was = r.status
            subscriptions.apply_notification(db, app, {
                "subscriberId": r.subscriber_ref, "status": status, "frequency": r.frequency,
                "timeStamp": now.strftime("%Y%m%d%H%M%S")}, dedupe_key=f"reconcile:{app}:{r.id}:{now:%Y%m%d}", now=now)
            logbus.log("T1", "SUBSCRIPTIONS", "subscription_reconciled", db, app=app, old=was, new=status)
        if (charged := _charged_on(e)) is not None:
            r.last_charged_on = charged
        r.last_confirmed_at = now


def _charged_on(entry: dict) -> date | None:
    """The day Banglalink last took money, from lastChargedDate; None when nothing was charged."""
    amount = str(entry.get("lastChargedAmount") or "").split()[0:1]
    try:
        if not amount or float(amount[0]) <= 0:
            return None
        return datetime.strptime(str(entry.get("lastChargedDate", "")).strip()[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


@job("demo.reseed")
def demo_reseed(db: Session, payload: dict) -> None:
    from app.config import settings
    from app.db import reseed

    pid = reseed.demo_shop(db)
    if pid is None:
        return
    reseed.reseed_shop(db, pid, with_demo_captures=settings.demo_reset_with_captures)
    logbus.set_shop(db, pid)
    logbus.log("T0", "DEV", "demo_reseeded", db, pharmacy=pid)
