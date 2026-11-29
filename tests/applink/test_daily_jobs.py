"""The jobs that run every day (build plan D6; task A3.3, part 1): the owner's 8 AM SMS and
the families' reminders two days before a plan part is due. Green Life is made a real shop
here, with an owner who signed in on the core app; the mock takes every SMS.
"""
import os
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.applink import daily, sms
from app.applink.client import factory as client_factory
from app.applink.config import get_settings
from app.applink.family import join
from app.applink.models import FamilyContact, SmsMessage
from app.auth import crypto, signin
from app.db import models as m
from app.db.seed import load_seed
from app.engines import patients
from app.jobs import runner, scheduler
from app.jobs.models import Job

PID = "green-life"
TODAY = date(2026, 12, 1)
_URL = os.environ.get("TEST_DATABASE_URL", "sqlite://")


@pytest.fixture
def factory(monkeypatch):
    monkeypatch.setenv("APPLINK_MODE", "mock")
    get_settings.cache_clear()
    client_factory.reset()
    engine = (create_engine(_URL, connect_args={"check_same_thread": False}, poolclass=StaticPool)
              if _URL.startswith("sqlite") else create_engine(_URL))
    s = sessionmaker(bind=engine, expire_on_commit=False)
    with s() as db:
        load_seed(db)
        ph = db.get(m.Pharmacy, PID)
        ph.kind, ph.settings = "real", {k: v for k, v in (ph.settings or {}).items() if k != "as_of_date"}
        owner = signin.shop_owner(db, PID)
        owner.subscriber_ref = mock().address("core", "01912345650")
        db.commit()
    yield s
    engine.dispose()
    get_settings.cache_clear()
    client_factory.reset()


def mock():
    return client_factory.client_for("demo")


def run(factory):
    while runner.run_due(factory, datetime(2100, 1, 1)):
        pass


def texts() -> list[str]:
    return [body["message"] for _, path, body in mock().sent if path == "/sms/send"]


def family_on(db, code: str, number: str = "01912345651") -> FamilyContact:
    address = mock().address("core", number)
    now = datetime(2026, 11, 29, 4, 0)
    c = FamilyContact(pharmacy_id=PID, card_code=code, ref_hash=sms.hash_of(address),
                      ref_enc=crypto.seal(address, purpose=join.ADDRESS), join_route="text", sms_status="ON",
                      language="en", created_at=now, updated_at=now)
    db.add(c)
    db.flush()
    return c


def test_both_run_at_their_dhaka_time():
    times = {d.kind: d.at.isoformat(timespec="minutes") for d in scheduler.SCHEDULE if hasattr(d, "at")}
    assert (times["brief.morning"], times["family.reminders"], times["applink.reconcile"]) == ("08:00", "10:00", "02:00")


# --- The 8 AM brief --------------------------------------------------------------------------------

def test_the_owner_gets_the_8am_sms_once(factory):
    with factory() as db:
        daily.morning(db, {"on": TODAY.isoformat()})
        db.commit()
    run(factory)
    with factory() as db:
        daily.morning(db, {"on": TODAY.isoformat()})  # the same day again: nothing new
        db.commit()
    run(factory)
    (text,) = texts()
    assert text.startswith("LaMP 1 Dec: cash BDT")
    with factory() as db:
        owner = signin.shop_owner(db, PID)
        (msg,) = db.scalars(select(SmsMessage).where(SmsMessage.template == "brief"))
        assert msg.recipient_hash == sms.hash_of(owner.subscriber_ref) and msg.status == "sent"
        assert [e.event for e in db.scalars(select(m.AuditLog).where(m.AuditLog.event == "brief_sent"))]


def test_no_brief_for_demo_shops_or_owners_without_a_number(factory):
    with factory() as db:
        signin.shop_owner(db, PID).subscriber_ref = None
        db.commit()
        daily.morning(db, {"on": TODAY.isoformat()})
        db.commit()
    run(factory)
    with factory() as db:
        db.get(m.Pharmacy, PID).kind = "demo"
        db.commit()
        daily.morning(db, {"on": (TODAY + timedelta(days=1)).isoformat()})
        db.commit()
        assert not db.scalars(select(Job).where(Job.kind == "brief.send",
                                                Job.dedupe_key.like(f"%{TODAY + timedelta(days=1)}"))).all()
    run(factory)
    assert texts() == []


# --- Reminders two days before -----------------------------------------------------------------------

def _card_with_plan(db, first_on: date) -> m.PatientDue:
    d = db.scalars(select(m.PatientDue).where(m.PatientDue.pharmacy_id == PID, m.PatientDue.amount > 0)
                   .order_by(m.PatientDue.code)).first()
    d.plan_parts, d.plan_first_on = 2, first_on
    db.flush()
    return d


def test_a_family_is_reminded_two_days_before_a_part(factory):
    with factory() as db:
        d = _card_with_plan(db, TODAY + timedelta(days=2))
        family_on(db, d.code)
        first = patients.schedule(d.amount, 2, d.plan_first_on)[0]
        db.commit()
        daily.reminders(db, {"on": TODAY.isoformat()})
        db.commit()
    run(factory)
    (text,) = texts()
    assert f"{first.amount:,.0f}" in text and "3 Dec" in text
    assert d.label not in text  # amounts only, never the customer


def test_the_job_run_twice_in_a_day_reminds_once(factory):
    with factory() as db:
        d = _card_with_plan(db, TODAY + timedelta(days=2))
        family_on(db, d.code)
        db.commit()
        daily.reminders(db, {"on": TODAY.isoformat()})
        daily.reminders(db, {"on": TODAY.isoformat()})
        db.commit()
        assert len(db.scalars(select(Job).where(Job.kind == "family.reminder")).all()) == 1


@pytest.mark.parametrize("change", ["not_on", "paid_off", "other_day", "demo_shop"])
def test_no_reminder_when_it_doesnt_apply(factory, change):
    with factory() as db:
        d = _card_with_plan(db, TODAY + timedelta(days=3 if change == "other_day" else 2))
        c = family_on(db, d.code)
        if change == "not_on":
            c.sms_status = "STOPPED"
        if change == "paid_off":
            d.amount = 0
        if change == "demo_shop":
            db.get(m.Pharmacy, PID).kind = "demo"
        db.commit()
        daily.reminders(db, {"on": TODAY.isoformat()})
        db.commit()
    run(factory)
    assert texts() == []


# --- Stuck charges -------------------------------------------------------------------------------------

def _charge(db, status: str, minutes_ago: int) -> str:
    from app.applink.models import Charge

    at = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0) - timedelta(minutes=minutes_ago)
    c = Charge(id=f"chg-{status.lower()}", pharmacy_id=PID, owner_id=signin.shop_owner(db, PID).id,
               product="credit_record", amount=10, external_trx_id=f"LMP-TEST-{status}", status=status,
               otp_attempts=0, otp_sent_at=at, created_at=at, updated_at=at)
    db.add(c)
    db.commit()
    return c.id


def test_the_sweep_expires_old_codes_and_alerts_once_on_a_stuck_charge(factory):
    from app.applink.models import Charge

    with factory() as db:
        code, stuck, fresh = _charge(db, "OTP_SENT", 11), _charge(db, "AWAIT_RESULT", 31), _charge(db, "UNKNOWN", 5)
        daily.charge_sweep(db, {})
        daily.charge_sweep(db, {})
        db.commit()
        assert db.get(Charge, code).status == "EXPIRED"
        assert db.get(Charge, stuck).status == "AWAIT_RESULT" and db.get(Charge, stuck).alerted_at is not None
        assert db.get(Charge, fresh).alerted_at is None
        alerts = db.scalars(select(m.AuditLog).where(m.AuditLog.event == "charge_unsettled")).all()
        assert len(alerts) == 1


def test_the_sweep_runs_every_5_minutes():
    (sweep,) = [d for d in scheduler.SCHEDULE if d.kind == "caas.sweep"]
    assert sweep.minutes == 5


# --- The nightly reconcile ---------------------------------------------------------------------------

def _mirrored(db, number: str, status: str = "REGISTERED", confirmed_days_ago: int | None = None):
    from app.applink.models import Subscriber

    ref = mock().address("core", number)
    now = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
    row = Subscriber(app="core", subscriber_ref=ref, status=status, created_at=now, updated_at=now,
                     last_confirmed_at=None if confirmed_days_ago is None else now - timedelta(days=confirmed_days_ago))
    db.add(row)
    db.commit()
    return row


def charging_calls() -> list[dict]:
    return [body for _, path, body in mock().sent if path == "/subscription/getSubscriberChargingInfo"]


def test_reconcile_applies_what_banglalink_says(factory):
    from app.applink import subscriptions
    from app.applink.models import Subscriber

    heard = []
    subscriptions.on_change(lambda db, row, old, new: heard.append((old, new)))
    try:
        with factory() as db:
            gone = _mirrored(db, "01912345660")          # the mock never heard of it: UNREGISTERED
            mock().subscribe("core", "01912345661")
            mock().drain()
            kept = _mirrored(db, "01912345661")          # REGISTERED at Banglalink too
            recent = _mirrored(db, "01912345662", confirmed_days_ago=1)
            daily.reconcile(db, {"on": TODAY.isoformat()})
            db.commit()
            assert db.get(Subscriber, gone.id).status == "UNREGISTERED"
            assert db.get(Subscriber, kept.id).status == "REGISTERED"
            assert db.get(Subscriber, kept.id).last_confirmed_at is not None
            assert db.get(Subscriber, recent.id).status == "REGISTERED"  # confirmed yesterday: not asked
            asked = {ref for body in charging_calls() for ref in body["subscriberIds"]}
            assert recent.subscriber_ref not in asked
    finally:
        subscriptions.LISTENERS.pop()
    assert heard == [("REGISTERED", "UNREGISTERED")]


def test_reconcile_asks_10_at_a_time(factory):
    with factory() as db:
        for i in range(12):
            _mirrored(db, f"019123457{i:02d}")
        daily.reconcile(db, {"on": TODAY.isoformat()})
        db.commit()
    assert [len(b["subscriberIds"]) for b in charging_calls()] == [10, 2]


def test_reconcile_gives_plus_its_renewal_date(factory):
    from app.applink import plus
    from app.applink.models import Subscriber

    with factory() as db:
        owner = signin.shop_owner(db, PID)
        mock().subscribe("plus", "01912345670")
        mock().drain()
        ref = mock().address("plus", "01912345670")
        now = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
        db.add(Subscriber(app="plus", subscriber_ref=ref, owner_id=owner.id, status="REGISTERED", frequency="monthly",
                          created_at=now, updated_at=now))
        db.commit()
        assert plus.view(db, owner.id) == {"status": "ACTIVE", "renews_on": None}  # no charge seen yet
        daily.reconcile(db, {"on": TODAY.isoformat()})
        db.commit()
        row = db.scalar(select(Subscriber).where(Subscriber.subscriber_ref == ref))
        assert row.last_charged_on == now.date()  # the mock charged BDT 50 just now
        assert plus.view(db, owner.id)["renews_on"] == plus.renews_on(row, "ACTIVE") > row.last_charged_on


def test_a_core_row_charged_nothing_keeps_no_date(factory):
    with factory() as db:
        mock().subscribe("core", "01912345671")
        mock().drain()
        row = _mirrored(db, "01912345671")
        daily.reconcile(db, {"on": TODAY.isoformat()})
        db.commit()
        db.refresh(row)
        assert row.last_charged_on is None  # the core app is free: BDT 0.00


@pytest.mark.parametrize("charged,renews", [(date(2026, 1, 31), date(2026, 2, 28)), (date(2026, 12, 15), date(2027, 1, 15)),
                                            (date(2028, 1, 30), date(2028, 2, 29))])
def test_plus_renews_a_month_after_the_charge(charged, renews):
    from types import SimpleNamespace

    from app.applink import plus

    assert plus.renews_on(SimpleNamespace(last_charged_on=charged), "ACTIVE") == renews
    assert plus.renews_on(SimpleNamespace(last_charged_on=charged), "BLOCKED") is None
