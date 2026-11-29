"""The jobs that run every day (build plan D6, 1.4 C; task A3.3, part 1).

    08:00 Dhaka  brief.morning     one brief.send per real shop that finished setup
                 brief.send        the owner's 8 AM SMS (the free plan's), on the core app
    10:00 Dhaka  family.reminders  a family.reminder for each family that is ON and has a
                                   plan part falling due in two days

Each daily job only fans out: one job per shop or family, each in its own transaction with
its own retries, and a dedupe key so a retried or repeated day never texts anyone twice.
The reminder uses the same key as the owner's "Remind" button, so a family gets at most one
reminder a day. Demo and team-test shops are left out: their dates are fixed, and the owner
taps Remind on the drawn phone instead. No SMS holds a customer's name or a medicine.
"""
import logging
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.applink import services, sms
from app.applink.family import join
from app.applink.models import FamilyContact
from app.db.models import Owner, PatientDue, Pharmacy
from app.engines import brief, logbus, patients
from app.jobs.registry import enqueue_new, job
from app.jobs.scheduler import daily

log = logging.getLogger("lamp.applink.daily")

REMIND_DAYS_BEFORE = 2

daily("brief.morning", "08:00")
daily("family.reminders", "10:00")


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
