"""Families on SMS: joining by text, the replies, stopping, and delivery reports (build plan
3.4 route 1, 3.5, 3.6; task A2.2).

The seeded demo shop (Green Life, kind demo, so always the mock). Every text goes the way it
would in production: the mock shapes the body, the callback route checks and queues it, and
the job runner handles it; the mock's own callbacks (REGISTERED, delivery reports) come back
through the same route in-process (`callbacks.deliver_mock`).
"""
import json
import logging
import os
import time
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.applink import callbacks, sms, templates
from app.applink.client import factory as client_factory
from app.applink.config import get_settings
from app.applink.family import join
from app.applink.models import ApplinkConsent, FamilyContact, SmsInbound, SmsMessage, Subscriber
from app.auth.config import get_settings as auth_settings
from app.db import models as m
from app.db.seed import load_seed
from app.db.session import get_db
from app.jobs import registry, runner
from app.jobs.models import Job
from app.main import app

SECRET = "test-callback-secret-0123456789abcdef"  # test value
NOW = datetime(2026, 11, 29, 6, 0, 0)  # UTC: 12:00 in Dhaka, outside the quiet hours
PID = "green-life"
P = f"/api/v1/pharmacies/{PID}"
PHONE, OTHER = "01912345620", "01912345621"

_URL = os.environ.get("TEST_DATABASE_URL", "sqlite://")


@pytest.fixture
def factory():
    engine = (create_engine(_URL, connect_args={"check_same_thread": False}, poolclass=StaticPool)
              if _URL.startswith("sqlite") else create_engine(_URL))
    s = sessionmaker(bind=engine, expire_on_commit=False)
    with s() as db:
        load_seed(db)
    yield s
    engine.dispose()


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("APPLINK_MODE", "mock")
    monkeypatch.setenv("APPLINK_CALLBACK_SECRET", SECRET)
    monkeypatch.delenv("APPLINK_CALLBACK_IPS", raising=False)
    at(monkeypatch, NOW)

    def clear():
        get_settings.cache_clear()
        auth_settings.cache_clear()
        client_factory.reset()

    clear()
    yield monkeypatch
    clear()


@pytest.fixture
def client(factory, env, owner_headers):
    def _get_db():
        db = factory()
        try:
            yield db
        finally:
            db.close()

    previous = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _get_db
    with factory() as db:
        headers = owner_headers(db, PID)
    try:
        yield TestClient(app, headers=headers)
    finally:
        if previous is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous


def at(monkeypatch, when: datetime) -> None:
    """Fix the clock the SMS rules and the job queue read."""
    monkeypatch.setattr(sms, "utcnow", lambda: when)
    monkeypatch.setattr(registry, "utcnow", lambda: when)


def mock():
    return client_factory.client_for("demo")


def run(factory, now=NOW):
    """Run jobs until none are due (a text queues a subscribe's REGISTERED, which queues the card SMS)."""
    while runner.run_due(factory, now):
        pass


def texts(client, factory, number, message, now=NOW):
    body = mock().incoming_sms("core", number, message)
    assert client.post(f"/applink/core/{SECRET}/sms/receive", json=body).json() == callbacks.ACK
    run(factory, now)
    return body


def a_card(factory, n=0) -> m.PatientDue:
    with factory() as db:
        return list(db.scalars(select(m.PatientDue).where(m.PatientDue.pharmacy_id == PID)
                               .order_by(m.PatientDue.id)))[n]


def sent() -> list[str]:
    """The SMS texts the mock was asked to send, oldest first."""
    return [body["message"] for _, path, body in mock().sent if path == "/sms/send"]


def bn(kind, **fields) -> str:
    return templates.render(kind, "bn", **fields)


def calls(path) -> int:
    return sum(1 for _, p, _ in mock().sent if p == path)


def contact(factory, code) -> FamilyContact | None:
    with factory() as db:
        return join.latest(db, code)


def status_in_app(client, code) -> str:
    return next(r["sms_status"] for r in client.get(f"{P}/customers").json() if r["code"] == code)


def history(client) -> list[str]:
    return [e["event"] for e in client.get(f"{P}/logs").json()]


def compact(code):
    return code.replace("-", "")


# --- Joining ---------------------------------------------------------------------------------

def test_a_family_joins_by_text_and_gets_the_card_sms(client, factory):
    d = a_card(factory)
    assert status_in_app(client, d.code) == "NONE"
    texts(client, factory, PHONE, f"LAMP {compact(d.code)}")
    c = contact(factory, d.code)
    assert c.sms_status == "ON" and c.join_route == "text" and c.phone_enc is None
    assert status_in_app(client, d.code) == "ON"
    assert calls("/subscription/send") == 1
    assert sent() == [bn("card", pharmacy="Green Life Pharmacy", amount=d.amount, code=d.code)]
    with factory() as db:
        consent = db.get(ApplinkConsent, c.consent_id)
        assert (consent.subject, consent.subject_id, consent.channel, consent.purpose) == (
            "family", d.code, "sms", "family_sms")
    assert {"family_joining", "family_sms_on"} <= set(history(client))


def test_the_code_can_be_typed_the_way_people_type_it(client, factory):
    d = a_card(factory)
    texts(client, factory, PHONE, "  lamp " + d.code.lower() + " ")
    assert contact(factory, d.code).sms_status == "ON"


def test_the_same_phone_again_gets_the_balance_once_a_day(client, factory, env):
    d = a_card(factory)
    texts(client, factory, PHONE, f"LAMP {compact(d.code)}")
    texts(client, factory, PHONE, f"LAMP {compact(d.code)}")
    texts(client, factory, PHONE, f"LAMP {compact(d.code)}")
    texts(client, factory, PHONE, "LAMP")
    card, balance = sent()
    assert balance.startswith("Green Life Pharmacy: ") and "বাকি" in balance
    tomorrow = NOW + timedelta(days=1)
    at(env, tomorrow)
    texts(client, factory, PHONE, "LAMP", now=tomorrow)
    assert len(sent()) == 3


def test_another_phone_is_refused_and_the_owner_is_told(client, factory):
    d = a_card(factory)
    texts(client, factory, PHONE, f"LAMP {compact(d.code)}")
    texts(client, factory, OTHER, f"LAMP {compact(d.code)}")
    with factory() as db:
        assert db.scalar(select(SmsInbound.outcome).order_by(SmsInbound.id.desc())) == "refused"
    assert sent()[1:] == [bn("taken")]
    assert "family_join_refused" in history(client)
    assert contact(factory, d.code).sms_status == "ON"  # the first phone keeps it


def test_wrong_codes_get_two_replies_then_none(client, factory):
    for i in range(4):
        texts(client, factory, PHONE, f"LAMP ZZ{i}QWERTYU")  # the shape of a code, but no such card
    assert len(sent()) == 2
    with factory() as db:
        outcomes = list(db.scalars(select(SmsInbound.outcome).order_by(SmsInbound.id)))
    assert outcomes == ["not_found", "not_found", "limited_not_found", "limited_not_found"]


def test_lamp_alone_or_help_gets_the_help_text_once_a_day(client, factory):
    texts(client, factory, PHONE, "LAMP")
    texts(client, factory, PHONE, "LAMP HELP")
    texts(client, factory, PHONE, "LAMP what is this")
    assert sent() == [bn("help")]


def test_a_repeated_text_is_handled_once(client, factory):
    d = a_card(factory)
    body = mock().incoming_sms("core", PHONE, f"LAMP {compact(d.code)}")
    for _ in range(2):
        client.post(f"/applink/core/{SECRET}/sms/receive", json=body)
    run(factory)
    with factory() as db:
        handled = join.handle_text(db, "core", body)  # even if the job ran twice
    assert handled is None
    assert calls("/subscription/send") == 1


def test_a_phone_follows_at_most_five_cards(client, factory):
    with factory() as db:
        codes = [d.code for d in db.scalars(select(m.PatientDue).where(m.PatientDue.pharmacy_id == PID))]
    assert len(codes) >= 6
    for code in codes[:6]:
        texts(client, factory, PHONE, f"LAMP {compact(code)}")
    assert [contact(factory, c) is not None for c in codes[:6]] == [True] * 5 + [False]


# --- Stopping -----------------------------------------------------------------------------------

def test_lamp_stop_stops_every_card_and_unsubscribes(client, factory):
    d0, d1 = a_card(factory, 0), a_card(factory, 1)
    texts(client, factory, PHONE, f"LAMP {compact(d0.code)}")
    texts(client, factory, PHONE, f"LAMP {compact(d1.code)}")
    texts(client, factory, PHONE, "LAMP STOP")
    assert [contact(factory, d.code).sms_status for d in (d0, d1)] == ["STOPPED", "STOPPED"]
    assert status_in_app(client, d0.code) == "STOPPED"
    with factory() as db:
        assert db.get(ApplinkConsent, contact(factory, d0.code).consent_id).withdrawn_at is not None
        assert db.scalar(select(Subscriber.status).where(Subscriber.app == "core")) == "UNREGISTERED"
    assert "family_sms_stopped" in history(client)
    later = time.time() + 60  # a person can't stop and rejoin within the second Applink stamps
    mock()._clock = lambda: later
    texts(client, factory, PHONE, f"LAMP {compact(d0.code)}")  # joining again: a fresh text
    assert contact(factory, d0.code).sms_status == "ON"


def test_unsubscribing_at_banglalink_stops_the_card(client, factory):
    d = a_card(factory)
    texts(client, factory, PHONE, f"LAMP {compact(d.code)}")
    address = mock().address("core", PHONE)
    mock().unsubscribe("core", address)
    for app_name, path, body in mock().drain():
        client.post(f"/applink/{app_name}/{SECRET}/{path}", json=body)
    run(factory)
    assert contact(factory, d.code).sms_status == "STOPPED"


# --- Subscribed before texting (plan 3.4 step 5) --------------------------------------------------

def test_a_phone_that_subscribed_first_gets_help_then_links_without_a_second_subscribe(client, factory):
    m_ = mock()
    m_.subscribe("core", PHONE)  # through Banglalink's own subscribe text
    for app_name, path, body in m_.drain():
        client.post(f"/applink/{app_name}/{SECRET}/{path}", json=body)
    run(factory)
    assert sent() == [bn("help")]  # one help SMS
    d = a_card(factory)
    texts(client, factory, PHONE, f"LAMP {compact(d.code)}")
    assert contact(factory, d.code).sms_status == "ON"
    assert calls("/subscription/send") == 1  # only Banglalink's own, none of ours
    assert len(sent()) == 2


# --- Waiting for Banglalink ----------------------------------------------------------------------------

def test_pending_for_48_hours_counts_as_expired(client, factory):
    d = a_card(factory)
    with factory() as db:
        db.add(FamilyContact(pharmacy_id=PID, card_code=d.code, ref_hash="old-hash", ref_enc="v1.x", join_route="text",
                             sms_status="PENDING", language="bn", undeliverable_count=0,
                             created_at=NOW - timedelta(hours=49), updated_at=NOW - timedelta(hours=49)))
        db.commit()
    assert status_in_app(client, d.code) == "NONE"
    texts(client, factory, PHONE, f"LAMP {compact(d.code)}")  # the card is free again
    assert contact(factory, d.code).sms_status == "ON"


def test_still_pending_shows_pending_and_says_nothing_more(client, factory):
    d = a_card(factory)
    with factory() as db:  # the text handled, Banglalink's REGISTERED not yet
        join.handle_text(db, "core", mock().incoming_sms("core", PHONE, f"LAMP {compact(d.code)}"))
        db.commit()
    assert contact(factory, d.code).sms_status == "PENDING"
    assert status_in_app(client, d.code) == "PENDING"
    with factory() as db:
        join.handle_text(db, "core", mock().incoming_sms("core", PHONE, f"LAMP {compact(d.code)}"))
        db.commit()
        assert db.scalar(select(SmsInbound.outcome).order_by(SmsInbound.id.desc())) == "joined"
    assert sent() == [] and calls("/subscription/send") == 1


def test_a_refused_subscribe_marks_the_card_failed(client, factory):
    d = a_card(factory)
    texts(client, factory, "01912345611", f"LAMP {compact(d.code)}")  # mock: /subscription/send refused
    assert contact(factory, d.code).sms_status == "FAILED"
    assert "family_join_failed" in history(client)


def test_the_card_sms_waits_for_the_morning(client, factory, env):
    night = datetime(2026, 11, 29, 17, 0, 0)  # 23:00 in Dhaka
    at(env, night)
    d = a_card(factory)
    texts(client, factory, PHONE, f"LAMP {compact(d.code)}", now=night)
    assert contact(factory, d.code).sms_status == "ON" and sent() == []
    with factory() as db:
        card_job = db.scalar(select(Job).where(Job.kind == "family.card_sms"))
    assert card_job.run_at == datetime(2026, 11, 30, 2, 0, 0)  # 08:00 in Dhaka
    run(factory, now=card_job.run_at)
    assert len(sent()) == 1


# --- Delivery reports --------------------------------------------------------------------------------

def _report(client, factory, status):
    with factory() as db:
        msg = db.scalar(select(SmsMessage).where(SmsMessage.template == "card"))
    body = {"destinationAddress": "tel:MASKX", "timeStamp": "2611291200", "requestId": msg.request_id,
            "deliveryStatus": status}
    client.post(f"/applink/core/{SECRET}/sms/report", json=body)
    run(factory)


def test_the_card_sms_is_reported_delivered(client, factory):
    d = a_card(factory)
    texts(client, factory, PHONE, f"LAMP {compact(d.code)}")
    with factory() as db:
        assert db.scalar(select(SmsMessage.dlr_status).where(SmsMessage.template == "card")) == "DELIVERED"


def test_three_undeliverable_in_a_row_fail_the_card(client, factory):
    d = a_card(factory)
    texts(client, factory, PHONE, f"LAMP {compact(d.code)}")
    for status in ("UNDELIV", "UNDELIVERABLE"):  # each distinct: a repeated report is dropped
        _report(client, factory, status)
    _report(client, factory, "DELIVRD")  # a delivered one in between starts the count again
    for status in ("UNDELIVERED", "EXPIRED"):
        _report(client, factory, status)
    assert contact(factory, d.code).sms_status == "ON"
    _report(client, factory, "REJECTED")
    assert contact(factory, d.code).sms_status == "FAILED" and status_in_app(client, d.code) == "FAILED"
    assert "family_sms_failed" in history(client)


@pytest.mark.parametrize("raw,expected", [("DELIVRD", "DELIVERED"), ("delivered", "DELIVERED"),
                                          ("UNDELIV", "UNDELIVERABLE"), ("Undeliverable", "UNDELIVERABLE"),
                                          ("EXPIRED", "UNDELIVERABLE"), ("ACCEPTD", "ACCEPTD"), ("", "UNKNOWN")])
def test_delivery_statuses_are_normalised(raw, expected):
    assert sms.delivery_status(raw) == expected


# --- Privacy ---------------------------------------------------------------------------------------------

def test_a_familys_number_is_stored_nowhere_in_the_clear(client, factory, env, caplog):
    env.setenv("APPLINK_MASKING", "false")  # plain numbers, the worst case
    get_settings.cache_clear()
    client_factory.reset()
    d = a_card(factory)
    with caplog.at_level(logging.DEBUG):
        texts(client, factory, PHONE, f"LAMP {compact(d.code)}")
        texts(client, factory, PHONE, "LAMP")
    assert contact(factory, d.code).sms_status == "ON"
    with factory() as db:
        dump = json.dumps([[list(map(str, r)) for r in db.execute(text(f"SELECT * FROM {t}"))]
                           for t in ("family_contact", "sms_message", "sms_inbound", "job")])
    assert "8801912345620" not in dump and "1912345620" not in dump
    assert "1912345620" not in caplog.text and compact(d.code) not in caplog.text


# --- Quiet hours and day boundaries ---------------------------------------------------------------------

@pytest.mark.parametrize("utc,quiet", [(datetime(2026, 11, 29, 2, 0), False),   # 08:00 Dhaka
                                       (datetime(2026, 11, 29, 14, 59), False),  # 20:59
                                       (datetime(2026, 11, 29, 15, 0), True),    # 21:00
                                       (datetime(2026, 11, 29, 1, 59), True)])   # 07:59
def test_quiet_hours(utc, quiet):
    assert sms.quiet(utc) is quiet
    assert (sms.send_at(utc) == utc) is not quiet


def test_a_day_starts_at_midnight_in_dhaka():
    assert sms.day_start(datetime(2026, 11, 29, 17, 0)) == datetime(2026, 11, 28, 18, 0)  # 23:00 Dhaka, 29 Nov
    assert sms.day_start(datetime(2026, 11, 29, 19, 0)) == datetime(2026, 11, 29, 18, 0)  # 01:00 Dhaka, 30 Nov
