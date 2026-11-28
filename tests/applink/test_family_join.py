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
from app.engines import patients
from app.engines.common import as_of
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


# --- From the owner's app (A2.2 part 2b): the counter route, Stop SMS, Remind, receipts ------------

def _masking_off(env):
    env.setenv("APPLINK_MASKING", "false")
    env.setenv("FAMILY_JOIN_ROUTES", "text,counter")
    get_settings.cache_clear()
    client_factory.reset()


def _phone_body(phone=PHONE, wording=None, language="en"):
    from app.auth.legal import FAMILY_WORDING

    return {"phone": phone, "language": language, "consent": {"agreed": True, "wording_version": wording or FAMILY_WORDING}}


def test_the_counter_route_is_refused_while_numbers_are_masked(client, factory):
    d = a_card(factory)
    r = client.post(f"{P}/customers/{d.code}/phone", json=_phone_body())
    assert r.status_code == 403 and r.json()["code"] == "join_by_text"
    assert contact(factory, d.code) is None


def test_the_counter_route_once_masking_is_off(client, factory, env):
    _masking_off(env)
    d = a_card(factory)
    r = client.post(f"{P}/customers/{d.code}/phone", json=_phone_body())
    assert r.status_code == 202 and r.json() == {"sms_status": "PENDING"}
    run(factory)
    c = contact(factory, d.code)
    assert (c.sms_status, c.join_route, c.language) == ("ON", "counter", "en")
    assert c.phone_enc.startswith("v1.") and "1912345620" not in c.phone_enc + c.ref_enc
    assert sent() == [templates.render("card", "en", pharmacy="Green Life Pharmacy", amount=d.amount, code=d.code)]
    with factory() as db:
        assert db.get(ApplinkConsent, c.consent_id).channel == "counter"
    assert client.post(f"{P}/customers/{d.code}/phone", json=_phone_body()).json() == {"sms_status": "ON"}  # same phone
    r = client.post(f"{P}/customers/{d.code}/phone", json=_phone_body(OTHER))
    assert r.status_code == 409  # one phone per card


@pytest.mark.parametrize("body,status,code", [
    (_phone_body("01712345678"), 422, "not_banglalink"),
    (_phone_body("12345"), 422, "invalid"),
    (_phone_body(wording="family-sms-2020-01-01"), 422, "invalid"),
])
def test_the_counter_route_checks_the_number_and_the_wording(client, factory, env, body, status, code):
    _masking_off(env)
    r = client.post(f"{P}/customers/{a_card(factory).code}/phone", json=body)
    assert r.status_code == status and r.json()["code"] == code


def test_the_counter_route_needs_this_shops_card(client, factory, env):
    _masking_off(env)
    assert client.post(f"{P}/customers/ZZ-AAAA-BBBB/phone", json=_phone_body()).status_code == 404


def test_stop_sms_from_the_app(client, factory):
    d = a_card(factory)
    texts(client, factory, PHONE, f"LAMP {compact(d.code)}")
    r = client.delete(f"{P}/customers/{d.code}/phone")
    assert r.status_code == 200 and r.json() == {"sms_status": "STOPPED"}
    run(factory)
    assert status_in_app(client, d.code) == "STOPPED"
    with factory() as db:
        assert db.scalar(select(Subscriber.status).where(Subscriber.app == "core")) == "UNREGISTERED"
    other = a_card(factory, 1)
    assert client.delete(f"{P}/customers/{other.code}/phone").json() == {"sms_status": "NONE"}


def test_stopping_one_card_keeps_the_phones_other_cards(client, factory):
    d0, d1 = a_card(factory, 0), a_card(factory, 1)
    for d in (d0, d1):
        texts(client, factory, PHONE, f"LAMP {compact(d.code)}")
    client.delete(f"{P}/customers/{d0.code}/phone")
    run(factory)
    assert (status_in_app(client, d0.code), status_in_app(client, d1.code)) == ("STOPPED", "ON")
    assert calls("/subscription/send") == 1  # no unsubscribe while another card still uses the phone


def _with_plan(client, factory, d, parts=4):
    with factory() as db:
        today = as_of(db.get(m.Pharmacy, PID))
    r = client.put(f"{P}/customers/{d.code}/plan", json={"parts": parts, "first_on": (today + timedelta(days=7)).isoformat()})
    assert r.status_code == 200, r.text
    return today


def test_remind_sends_the_next_part_once_a_day(client, factory):
    d = a_card(factory)
    texts(client, factory, PHONE, f"LAMP {compact(d.code)}")
    today = _with_plan(client, factory, d)
    r = client.post(f"{P}/customers/{d.code}/remind")
    assert r.status_code == 202 and r.json() == {"sms_status": "ON"}
    run(factory)
    with factory() as db:
        part = patients.next_part(db.scalar(select(m.PatientDue).where(m.PatientDue.code == d.code)), today)
    assert sent()[-1] == bn("reminder", pharmacy="Green Life Pharmacy", n=part.n, of=4, amount=part.amount,
                            due_on=part.due_on)
    again = client.post(f"{P}/customers/{d.code}/remind")
    assert again.status_code == 429 and again.json()["code"] == "rate_limited"
    assert "reminder_queued" in history(client)


def test_remind_needs_sms_and_a_plan(client, factory):
    d = a_card(factory)
    assert client.post(f"{P}/customers/{d.code}/remind").status_code == 409  # no SMS
    texts(client, factory, PHONE, f"LAMP {compact(d.code)}")
    with factory() as db:
        assert db.scalar(select(m.PatientDue.plan_parts).where(m.PatientDue.code == d.code)) is None
    assert client.post(f"{P}/customers/{d.code}/remind").status_code == 409  # no plan


def test_a_payment_sends_the_receipt_to_a_family_on_sms(client, factory):
    d0, d1 = a_card(factory, 0), a_card(factory, 1)
    texts(client, factory, PHONE, f"LAMP {compact(d0.code)}")
    with factory() as db:
        today = as_of(db.get(m.Pharmacy, PID))
    r = client.post(f"{P}/customers/{d0.code}/payments", json={"amount": 100, "on": today.isoformat()})
    assert r.status_code == 201
    client.post(f"{P}/customers/{d1.code}/payments", json={"amount": 100, "on": today.isoformat()})  # no SMS: none
    run(factory)
    assert sent()[-1] == bn("receipt", pharmacy="Green Life Pharmacy", paid=100, paid_on=today,
                            balance=r.json()["amount"])
    assert len(sent()) == 2


# --- The plan SMS and the demo shop's drawn phone (A2.3) ------------------------------------------

def test_the_plan_sms_goes_when_the_owner_sets_the_parts(client, factory):
    d = a_card(factory)
    texts(client, factory, PHONE, f"LAMP {compact(d.code)}")
    _with_plan(client, factory, d, parts=2)
    _with_plan(client, factory, d, parts=2)  # the same plan again: one SMS
    run(factory)
    with factory() as db:
        card = db.scalar(select(m.PatientDue).where(m.PatientDue.code == d.code))
        first = patients.schedule(card.amount, 2, card.plan_first_on)[0]
    assert sent()[1:] == [bn("plan", pharmacy="Green Life Pharmacy", parts=2, part_amount=first.amount,
                             first_on=card.plan_first_on)]


def test_the_plan_sms_goes_when_the_family_sets_it_on_the_web_card(client, factory):
    d = a_card(factory)
    texts(client, factory, PHONE, f"LAMP {compact(d.code)}")
    with factory() as db:
        today = as_of(db.get(m.Pharmacy, PID))
    r = client.post(f"/api/v1/cards/{d.code}/plan", json={"parts": 4, "first_on": (today + timedelta(days=3)).isoformat()},
                    headers={"Authorization": ""})
    assert r.status_code == 200, r.text
    run(factory)
    assert len(sent()) == 2 and sent()[-1].startswith("Green Life Pharmacy: ")


def test_no_plan_sms_without_sms(client, factory):
    _with_plan(client, factory, a_card(factory))
    run(factory)
    assert sent() == []


def demo_text(client, message):
    r = client.post("/api/v1/demo/sms", json={"text": message})
    assert r.status_code == 200, r.text
    return [x["text"] for x in r.json()["replies"]]


def test_the_drawn_phone_joins_and_gets_the_card_sms_in_the_same_answer(client, factory):
    d = a_card(factory)
    replies = demo_text(client, f"LAMP {compact(d.code)}")
    assert replies == [bn("card", pharmacy="Green Life Pharmacy", amount=d.amount, code=d.code)]
    assert status_in_app(client, d.code) == "ON"
    assert demo_text(client, "LAMP")[0].startswith("Green Life Pharmacy: ")
    thread = client.get("/api/v1/demo/sms/thread").json()["messages"]
    assert [x["direction"] for x in thread] == ["in", "out", "in", "out"]
    assert thread[0]["text"] == f"LAMP {compact(d.code)}"


def test_what_the_owner_does_reaches_the_drawn_phones_thread(client, factory):
    d = a_card(factory)
    demo_text(client, f"LAMP {compact(d.code)}")
    _with_plan(client, factory, d)
    run(factory)
    with factory() as db:
        card = db.scalar(select(m.PatientDue).where(m.PatientDue.code == d.code))
        first = patients.schedule(card.amount, 4, card.plan_first_on)[0]
    assert client.get("/api/v1/demo/sms/thread").json()["messages"][-1]["text"] == bn(
        "plan", pharmacy="Green Life Pharmacy", parts=4, part_amount=first.amount, first_on=card.plan_first_on)


def test_the_drawn_phone_has_no_quiet_hours(client, factory, env):
    night = datetime(2026, 11, 29, 17, 0, 0)  # 23:00 in Dhaka
    at(env, night)
    d = a_card(factory)
    assert len(demo_text(client, f"LAMP {compact(d.code)}")) == 1


def test_the_drawn_phone_never_reaches_applink(client, factory, env):
    env.setenv("APPLINK_MODE", "sandbox")
    get_settings.cache_clear()

    def no_network():
        raise AssertionError("the drawn phone must only ever use the mock")

    no_network.cache_clear = lambda: None  # factory.reset() clears it after the test

    env.setattr(client_factory, "_http", no_network)
    d = a_card(factory)
    assert demo_text(client, "LAMP HELP") == [bn("help")]
    assert demo_text(client, "LAMP ZZ2QWERTYU") == [bn("not_found")]
    assert len(demo_text(client, f"LAMP {compact(d.code)}")) == 1
    demo_text(client, "LAMP STOP")
    assert status_in_app(client, d.code) == "STOPPED"


def test_reset_starts_the_drawn_phone_again(client, factory):
    d = a_card(factory)
    demo_text(client, f"LAMP {compact(d.code)}")
    demo_text(client, "LAMP HELP")
    assert client.post("/api/v1/demo/reset").status_code == 204
    assert client.get("/api/v1/demo/sms/thread").json() == {"messages": []}
    assert status_in_app(client, d.code) == "NONE"
    later = time.time() + 60  # a person can't reset and text again within Applink's one-second stamp
    mock()._clock = lambda: later
    assert len(demo_text(client, f"LAMP {compact(d.code)}")) == 1  # joins again, limits cleared
    assert demo_text(client, "LAMP HELP") == [bn("help")]


def test_the_drawn_phone_is_for_demo_and_team_test_shops_only(client, factory):
    with factory() as db:
        ph = db.get(m.Pharmacy, PID)
        ph.kind, ph.settings = "real", {k: v for k, v in (ph.settings or {}).items() if k != "as_of_date"}
        db.commit()
    assert client.post("/api/v1/demo/sms", json={"text": "LAMP"}).status_code == 404
    assert client.get("/api/v1/demo/sms/thread").status_code == 404
    assert client.post("/api/v1/demo/reset").status_code == 404
    assert TestClient(app).post("/api/v1/demo/sms", json={"text": "LAMP"}).status_code == 401
