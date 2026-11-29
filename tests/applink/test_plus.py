"""LaMP Plus (build plan 3.3; task A3.2): the price agreed word for word, the code from the Plus
app, the mirror the notifications keep, and cancelling. The seeded demo shop's owner has no
number, so its code goes to the mock's happy-path number; the scenarios sign Green Life's
owner in with a number whose last two digits pick one (01 wrong code first, 02 expired,
07 REG_PENDING, 09 blocked after renewal).
"""
import os
import re
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.applink import callbacks
from app.applink.client import factory as client_factory
from app.applink.config import get_settings
from app.applink.models import ApplinkConsent, Subscriber
from app.auth import crypto, sessions, signin
from app.auth.config import get_settings as auth_settings
from app.auth.legal import PLUS_WORDING
from app.db import models as m
from app.db.seed import load_seed
from app.db.session import get_db
from app.jobs import runner
from app.main import app

SECRET = "test-callback-secret-0123456789abcdef"  # test value
PID = "green-life"
P = f"/api/v1/pharmacies/{PID}/plus"
CONSENT = {"consent": {"price_text": "BDT 50 a month + VAT", "wording_version": PLUS_WORDING}}
ROOT = Path(__file__).resolve().parents[2]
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


def sent(path: str) -> list[dict]:
    return [body for _, p, body in mock().sent if p == path]


def settle(factory) -> None:
    """Banglalink's notifications arrive and their jobs run."""
    with factory() as db:
        callbacks.deliver_mock(db, mock())
        db.commit()
    while runner.run_due(factory, datetime(2100, 1, 1)):
        pass


def owner_with(factory, number: str) -> None:
    """Green Life's owner, signed in with `number` (a mock scenario)."""
    with factory() as db:
        owner = signin.shop_owner(db, PID)
        owner.phone_enc = crypto.seal(number, purpose=signin.OWNER_PHONE)
        db.commit()


def status(client) -> str:
    return client.get(P).json()["status"]


def plan(factory) -> str:
    with factory() as db:
        return sessions.plan_of(db, signin.shop_owner(db, PID))


def start(client) -> dict:
    r = client.post(f"{P}/subscribe", json=CONSENT)
    assert r.status_code == 202, r.text
    return r.json()


# --- The happy path -----------------------------------------------------------------------------------

def test_agree_type_the_code_and_plus_is_on(client, factory):
    assert status(client) == "NONE" and plan(factory) == "free"
    assert start(client)["status"] == "OTP_SENT"
    assert status(client) == "OTP_SENT"
    assert client.get("/api/v1/me").json()["plus_status"] == "OTP_SENT"
    (request,) = sent("/otp/request")
    assert request["applicationId"] == "APP_MOCK_PLUS"  # the Plus app, not the core one
    with factory() as db:
        owner = signin.shop_owner(db, PID)
        (c,) = db.scalars(select(ApplinkConsent).where(ApplinkConsent.purpose == "plus"))
    assert (c.subject, c.subject_id, c.wording_version, c.price_text, c.channel) == (
        "owner", owner.id, PLUS_WORDING, "BDT 50 a month + VAT", "app")

    wrong = client.post(f"{P}/otp", json={"otp": "000000"})
    assert wrong.status_code == 400 and wrong.json()["code"] == "otp_wrong"
    r = client.post(f"{P}/otp", json={"otp": "123456"})
    assert r.status_code == 200 and r.json()["status"] == "ACTIVE"
    assert plan(factory) == "plus"
    settle(factory)  # Banglalink's REGISTERED arrives: still on
    assert status(client) == "ACTIVE" and client.get("/api/v1/me").json()["plus_status"] == "ACTIVE"
    events = {e["event"] for e in client.get(f"/api/v1/pharmacies/{PID}/logs").json()}
    assert {"plus_code_sent", "plus_started"} <= events


def test_agreeing_again_sends_nothing_more(client):
    start(client)
    start(client)  # a second tap within 30 seconds keeps the first code
    assert len(sent("/otp/request")) == 1
    client.post(f"{P}/otp", json={"otp": "123456"})
    assert start(client)["status"] == "ACTIVE"  # already on: no new code
    assert len(sent("/otp/request")) == 1


@pytest.mark.parametrize("consent", [
    {"price_text": "BDT 40 a month + VAT", "wording_version": PLUS_WORDING},
    {"price_text": "BDT 50 a month + VAT", "wording_version": "plus_v1"},
])
def test_only_the_current_price_and_words_count(client, factory, consent):
    r = client.post(f"{P}/subscribe", json={"consent": consent})
    assert r.status_code == 422 and r.json()["code"] == "invalid"
    assert sent("/otp/request") == []
    with factory() as db:
        assert db.scalar(select(ApplinkConsent).where(ApplinkConsent.purpose == "plus")) is None


def test_a_code_without_starting_is_expired(client):
    r = client.post(f"{P}/otp", json={"otp": "123456"})
    assert r.status_code == 400 and r.json()["code"] == "otp_expired"


# --- Cancel -------------------------------------------------------------------------------------------

def test_cancel_stops_it_and_a_new_start_needs_a_new_consent(client, factory):
    start(client)
    client.post(f"{P}/otp", json={"otp": "123456"})
    settle(factory)
    r = client.post(f"{P}/cancel")
    assert r.status_code == 200 and r.json()["status"] == "STOPPED"
    (stop,) = [b for b in sent("/subscription/send") if b["action"] == "0"]
    assert stop["applicationId"] == "APP_MOCK_PLUS"
    assert plan(factory) == "free"
    with factory() as db:
        assert db.scalar(select(ApplinkConsent).where(ApplinkConsent.purpose == "plus")).withdrawn_at is not None
    settle(factory)  # Banglalink's UNREGISTERED
    assert status(client) == "STOPPED"
    assert client.post(f"{P}/cancel").json()["status"] == "STOPPED"
    assert len([b for b in sent("/subscription/send") if b["action"] == "0"]) == 1  # nothing more to stop
    assert "plus_stopped" in {e["event"] for e in client.get(f"/api/v1/pharmacies/{PID}/logs").json()}

    assert start(client)["status"] == "OTP_SENT"
    assert client.post(f"{P}/otp", json={"otp": "123456"}).json()["status"] == "ACTIVE"
    with factory() as db:
        consents = list(db.scalars(select(ApplinkConsent).where(ApplinkConsent.purpose == "plus")))
    assert len(consents) == 2 and consents[1].withdrawn_at is None


def test_cancel_with_nothing_on_does_nothing(client):
    assert client.post(f"{P}/cancel").json()["status"] == "NONE"
    assert sent("/subscription/send") == []


# --- The mock's scenarios -------------------------------------------------------------------------------

def test_waiting_for_banglalink_then_on(client, factory):
    owner_with(factory, "01912345607")
    start(client)
    assert client.post(f"{P}/otp", json={"otp": "123456"}).json()["status"] == "PENDING"
    assert plan(factory) == "free"
    settle(factory)
    assert status(client) == "ACTIVE" and plan(factory) == "plus"


def test_waiting_over_48_hours_shows_none(client, factory):
    owner_with(factory, "01912345607")
    start(client)
    client.post(f"{P}/otp", json={"otp": "123456"})
    with factory() as db:
        row = db.scalar(select(Subscriber).where(Subscriber.app == "plus"))
        row.updated_at -= timedelta(hours=49)
        db.commit()
    assert status(client) == "NONE"


def test_a_failed_renewal_blocks_it(client, factory):
    owner_with(factory, "01912345609")
    start(client)
    client.post(f"{P}/otp", json={"otp": "123456"})
    settle(factory)
    assert status(client) == "BLOCKED" and plan(factory) == "free"


def test_the_first_code_wrong_then_right(client, factory):
    owner_with(factory, "01912345601")
    start(client)
    assert client.post(f"{P}/otp", json={"otp": "123456"}).json()["code"] == "otp_wrong"
    assert client.post(f"{P}/otp", json={"otp": "123456"}).json()["status"] == "ACTIVE"


def test_an_expired_code(client, factory):
    owner_with(factory, "01912345602")
    start(client)
    r = client.post(f"{P}/otp", json={"otp": "123456"})
    assert r.status_code == 400 and r.json()["code"] == "otp_expired"
    assert status(client) == "NONE"


def test_a_real_shops_demo_owner_cant_start(client, factory):
    with factory() as db:
        db.get(m.Pharmacy, PID).kind = "team_test"
        db.commit()
    r = client.post(f"{P}/subscribe", json=CONSENT)
    assert r.status_code == 409


# --- The app sends what the server records -------------------------------------------------------------

def test_the_apps_consent_words_are_the_servers():
    dart = (ROOT / "mobile/lib/features/plus/plus_controller.dart").read_text(encoding="utf-8")
    assert re.search(r"plusConsentVersion = '([^']+)'", dart).group(1) == PLUS_WORDING
    assert re.search(r"plusPriceText = '([^']+)'", dart).group(1) == get_settings().price_plus_text
    family = (ROOT / "mobile/lib/features/customers/customers_controller.dart").read_text(encoding="utf-8")
    from app.auth.legal import FAMILY_WORDING
    assert re.search(r"familyConsentVersion = '([^']+)'", family).group(1) == FAMILY_WORDING
