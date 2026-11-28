"""The credit record's BDT 10 through CaaS (build plan 3.7; task A3.1). The seeded shop, the
mock client, and the mock's own charging notifications through the callback path.

Mock scenarios (the payer number's last two digits): 03 E1326 on the debit, 04 the
notification says failed, 05 the debit times out and the notification then says paid.
"""
import os
from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.applink import caas
from app.applink.client import factory as client_factory
from app.applink.config import get_settings
from app.applink.models import Charge, ChargeEvent
from app.auth import signin
from app.auth.config import get_settings as auth_settings
from app.db import models as m
from app.db.seed import load_seed
from app.db.session import get_db
from app.jobs import runner
from app.main import app

SECRET = "test-callback-secret-0123456789abcdef"  # test value
PID = "green-life"
P = f"/api/v1/pharmacies/{PID}/credit-record/purchases"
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
def client(factory, monkeypatch, owner_headers):
    monkeypatch.setenv("APPLINK_MODE", "mock")
    monkeypatch.setenv("APPLINK_CALLBACK_SECRET", SECRET)
    for clear in (get_settings.cache_clear, auth_settings.cache_clear, client_factory.reset):
        clear()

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
    yield TestClient(app, headers=headers)
    if previous is None:
        app.dependency_overrides.pop(get_db, None)
    else:
        app.dependency_overrides[get_db] = previous
    for clear in (get_settings.cache_clear, auth_settings.cache_clear, client_factory.reset):
        clear()


def mock():
    return client_factory.client_for("demo")


def run(factory):
    while runner.run_due(factory, datetime(2100, 1, 1)):
        pass


def debits() -> list[dict]:
    return [body for _, path, body in mock().sent if path == "/caas/direct/debit"]


def charge(factory, cid) -> Charge:
    with factory() as db:
        return db.get(Charge, cid)


def real_shop_paying_from(factory, number: str) -> None:
    """Green Life as a real shop whose owner signed in with `number` (a mock scenario)."""
    with factory() as db:
        ph = db.get(m.Pharmacy, PID)
        ph.kind, ph.settings = "real", {k: v for k, v in (ph.settings or {}).items() if k != "as_of_date"}
        owner = signin.shop_owner(db, PID)
        owner.subscriber_ref = mock().address("core", number)
        db.commit()


def buy(client, key=None):
    r = client.post(P, headers={"Idempotency-Key": key} if key else {})
    assert r.status_code == 201, r.text
    return r.json()


# --- The happy path ---------------------------------------------------------------------------------

def test_buy_type_the_code_and_the_notification_says_paid(client, factory):
    first = buy(client, key="buy-1")
    assert (first["status"], first["amount"], first["attempts_left"]) == ("OTP_SENT", 10.0, 3)
    assert buy(client, key="buy-1") == first  # the retry: the same answer
    (debit,) = debits()
    assert debit["amount"] == "10.00" and debit["Currency"] == "BDT"  # from config, never the app
    c = charge(factory, first["charge_id"])
    assert c.external_trx_id.startswith("LMP-") and c.request_correlator_enc.startswith("v1.")
    r = client.post(f"{P}/{first['charge_id']}/otp", json={"otp": "123456"})
    assert r.json()["status"] == "VERIFYING"
    run(factory)
    assert client.get(f"{P}/{first['charge_id']}").json()["status"] == "PAID"
    with factory() as db:
        moves = [e.to_status for e in db.scalars(select(ChargeEvent).where(ChargeEvent.charge_id == first["charge_id"])
                                                 .order_by(ChargeEvent.id))]
    assert moves == ["GEN_SENT", "OTP_SENT", "VERIFYING", "AWAIT_RESULT", "PAID"]
    assert charge(factory, first["charge_id"]).paid_amount == Decimal("10.00")
    events = [e["event"] for e in client.get(f"/api/v1/pharmacies/{PID}/logs").json()]
    assert {"charge_started", "credit_record_paid"} <= set(events)
    assert client.post(P).status_code == 409  # bought already


def test_a_purchase_under_way_is_answered_again(client):
    assert buy(client)["charge_id"] == buy(client)["charge_id"]
    assert len(debits()) == 1


# --- The code ----------------------------------------------------------------------------------------

def test_three_wrong_codes_end_it_then_a_new_purchase_may_start(client):
    c = buy(client)
    assert client.post(f"{P}/{c['charge_id']}/otp", json={"otp": "000000"}).json()["attempts_left"] == 2
    assert client.post(f"{P}/{c['charge_id']}/otp", json={"otp": "111111"}).json()["attempts_left"] == 1
    assert client.post(f"{P}/{c['charge_id']}/otp", json={"otp": "222222"}).json()["status"] == "EXPIRED"
    again = buy(client)
    assert again["charge_id"] != c["charge_id"] and again["status"] == "OTP_SENT"


def test_a_code_that_isnt_digits_counts_without_asking_applink(client):
    c = buy(client)
    assert client.post(f"{P}/{c['charge_id']}/otp", json={"otp": "12a4"}).json()["attempts_left"] == 2
    assert not [p for _, p, _ in mock().sent if p == "/caas/otp/verify"]


def test_the_code_expires_after_10_minutes(client, factory):
    c = buy(client)
    with factory() as db:
        db.get(Charge, c["charge_id"]).otp_sent_at -= timedelta(minutes=11)
        db.commit()
    assert client.get(f"{P}/{c['charge_id']}").json()["status"] == "EXPIRED"
    assert client.post(f"{P}/{c['charge_id']}/otp", json={"otp": "123456"}).json()["status"] == "EXPIRED"


# --- The mock's scenarios ------------------------------------------------------------------------------

def test_not_enough_balance_fails_and_nothing_is_charged(client, factory):
    real_shop_paying_from(factory, "01912345603")
    c = buy(client)
    assert (c["status"], c["reason"]) == ("FAILED", "not_enough_balance")
    assert buy(client)["charge_id"] != c["charge_id"]  # FAILED: no money moved, so again


def test_the_notification_says_failed(client, factory):
    real_shop_paying_from(factory, "01912345604")
    c = buy(client)
    client.post(f"{P}/{c['charge_id']}/otp", json={"otp": "123456"})
    run(factory)
    assert client.get(f"{P}/{c['charge_id']}").json()["status"] == "FAILED"


def test_a_debit_that_times_out_is_never_sent_twice(client, factory):
    real_shop_paying_from(factory, "01912345605")
    c = buy(client)
    assert c["status"] == "UNKNOWN"
    assert buy(client)["charge_id"] == c["charge_id"]  # still under way: no second debit
    run(factory)  # the notification arrives: paid
    assert client.get(f"{P}/{c['charge_id']}").json()["status"] == "PAID"
    assert len(debits()) == 1


def test_a_real_shops_owner_needs_a_number(client, factory):
    with factory() as db:
        ph = db.get(m.Pharmacy, PID)
        ph.kind, ph.settings = "real", {k: v for k, v in (ph.settings or {}).items() if k != "as_of_date"}
        db.commit()
    r = client.post(P)
    assert r.status_code == 409 and r.json()["code"] == "charge_failed"


# --- Only the notification decides ---------------------------------------------------------------------

def _settle(factory, cid, **body):
    with factory() as db:
        c = db.get(Charge, cid)
        out = caas.on_notification(db, "core", {"externalTrxId": c.external_trx_id, **body})
        db.commit()
        return out


def test_paid_less_than_the_price_is_for_the_team(client, factory):
    c = buy(client)
    _settle(factory, c["charge_id"], statusCode="S1000", paidAmount="5.00", balanceDue="5.00")
    assert charge(factory, c["charge_id"]).status == "PARTIAL"
    assert client.get(f"{P}/{c['charge_id']}").json()["status"] == "UNKNOWN"


def test_a_later_failure_never_undoes_paid(client, factory):
    c = buy(client)
    _settle(factory, c["charge_id"], statusCode="S1000", paidAmount="10.00")
    _settle(factory, c["charge_id"], statusCode="E1308", paidAmount="0")
    assert charge(factory, c["charge_id"]).status == "PAID"


def test_a_notification_for_a_charge_we_dont_know_is_ignored(factory):
    with factory() as db:
        assert caas.on_notification(db, "core", {"externalTrxId": "LMP-00000000-NOSUCH", "statusCode": "S1000"}) is None


def test_no_notification_in_30_minutes_alerts_the_team_once(client, factory):
    c = buy(client)
    client.post(f"{P}/{c['charge_id']}/otp", json={"otp": "123456"})
    mock().drain()  # the notification goes missing
    with factory() as db:
        db.get(Charge, c["charge_id"]).updated_at -= timedelta(minutes=31)
        db.commit()
    for _ in range(2):
        assert client.get(f"{P}/{c['charge_id']}").json()["status"] == "VERIFYING"
    assert charge(factory, c["charge_id"]).alerted_at is not None
    events = [e["event"] for e in client.get(f"/api/v1/pharmacies/{PID}/logs").json()]
    assert events.count("charge_unsettled") == 1


def test_another_shops_charge_is_404(client, factory):
    c = buy(client)
    assert client.get(f"{P}/chg-nosuch").status_code == 404
    with factory() as db:
        db.add(m.Pharmacy(id="elsewhere", name="Elsewhere", city="Dhaka", cash_on_hand=0, settings={}, kind="real",
                          card_prefix="EL", setup_complete=True, created_at=datetime(2026, 11, 1)))
        db.flush()  # the shop first: Postgres checks the charge's foreign key
        db.get(Charge, c["charge_id"]).pharmacy_id = "elsewhere"
        db.commit()
    assert client.get(f"{P}/{c['charge_id']}").status_code == 404
    assert client.post(f"{P}/{c['charge_id']}/otp", json={"otp": "123456"}).status_code == 404
