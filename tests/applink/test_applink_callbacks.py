"""Applink's four callbacks and the subscription mirror (build plan 2.3, 3.3; task A2.1).

Their own database: SQLite in memory, or TEST_DATABASE_URL (Postgres in CI). Callback bodies
come from the mock (`MockClient.drain()`), which posts what Applink would, password included.
"""
import json
import logging
import os
import uuid
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.applink import callbacks, subscriptions
from app.applink.client import factory as client_factory
from app.applink.client.mock import MockClient
from app.applink.config import get_settings
from app.applink.models import Subscriber, SubscriptionEvent
from app.auth import crypto, sessions, signin
from app.auth.config import get_settings as auth_settings
from app.db import models as m
from app.db.session import get_db
from app.jobs import runner
from app.jobs.models import Job
from app.main import app

SECRET = "test-callback-secret-0123456789abcdef"  # test value, 36 characters
NOW = datetime(2026, 11, 29, 4, 0, 0)
# The job passes run "later than anything queued": jobs are queued at the real time, so a fixed
# NOW stops running them once the clock passes it (it did on 29 Nov at 04:00 UTC).
LATER = datetime(2100, 1, 1)

_URL = os.environ.get("TEST_DATABASE_URL", "sqlite://")


@pytest.fixture
def factory():
    engine = (create_engine(_URL, connect_args={"check_same_thread": False}, poolclass=StaticPool)
              if _URL.startswith("sqlite") else create_engine(_URL))
    m.Base.metadata.drop_all(engine)
    m.Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, expire_on_commit=False)
    engine.dispose()


@pytest.fixture
def env(monkeypatch):
    """Mock mode with a callback secret; anything else a test sets is undone after it."""
    monkeypatch.setenv("APPLINK_MODE", "mock")
    monkeypatch.setenv("APPLINK_CALLBACK_SECRET", SECRET)
    for name in ("APPLINK_CALLBACK_IPS", "APPLINK_CORE_APP_ID", "APPLINK_CORE_PASSWORD", "APPLINK_PLUS_APP_ID",
                 "APPLINK_PLUS_PASSWORD", "PROXY_HOPS"):
        monkeypatch.delenv(name, raising=False)

    def clear():
        get_settings.cache_clear()
        auth_settings.cache_clear()
        client_factory.reset()

    clear()
    yield monkeypatch
    clear()


@pytest.fixture
def client(factory, env):
    def _get_db():
        db = factory()
        try:
            yield db
        finally:
            db.close()

    previous = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _get_db
    try:
        yield TestClient(app)
    finally:
        if previous is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous


def _set(env, **values):
    for k, v in values.items():
        env.setenv(k, v)
    get_settings.cache_clear()
    auth_settings.cache_clear()


def post(client, app_name, path, body, secret=SECRET, **kw):
    return client.post(f"/applink/{app_name}/{secret}/{path}", json=body, **kw)


def jobs(factory) -> list[Job]:
    with factory() as db:
        return list(db.scalars(select(Job).order_by(Job.id)))


def deliver(client, mock: MockClient) -> None:
    """Post every callback the mock has collected, the way Applink would."""
    for app_name, path, body in mock.drain():
        assert post(client, app_name, path, body).json() == callbacks.ACK


def mirror(factory, app_name, ref) -> Subscriber | None:
    with factory() as db:
        return db.scalar(select(Subscriber).where(Subscriber.app == app_name, Subscriber.subscriber_ref == ref))


def bodies() -> dict[str, dict]:
    """One body of each kind, as the mock shapes them."""
    mock = MockClient(get_settings())
    mock.subscribe("core", "01912345620")
    mock.send_sms("core", mock.address("core", "01912345620"), "Green Life Pharmacy: you owe BDT 6,500.")
    out = {path: body for _, path, body in mock.drain()}
    out["sms/receive"] = mock.incoming_sms("core", "01912345620", "LAMP GL7KQM4XPA")
    out["caas/notify"] = {"timeStamp": "29-Nov-2026 10:00", "TotalAmount": "10.00", "externalTrxId": "LAMPTRX0001",
                          "balanceDue": "0", "statusDetail": "Success", "currency": "BDT", "version": "1.0",
                          "internalTrxId": "MOCKTRX1", "paidAmount": "10.00", "referenceId": "MOCKCORR1",
                          "statusCode": "S1000"}
    return out


KIND_PATHS = [k.path for k in callbacks.KINDS]


# --- Answer first, once -------------------------------------------------------------------

@pytest.mark.parametrize("path", KIND_PATHS)
def test_each_callback_is_answered_s1000_and_queued_once(client, factory, path):
    body = bodies()[path]
    for _ in range(2):  # the repeat is answered the same way
        r = post(client, "core", path, body)
        assert r.status_code == 200 and r.json() == {"statusCode": "S1000", "statusDetail": "Success"}
    queued = jobs(factory)
    assert [j.kind for j in queued] == [next(k.job for k in callbacks.KINDS if k.path == path)]
    assert queued[0].dedupe_key.startswith(f"applink:core:{path}:")


def test_each_app_has_its_own_set(client, factory):
    body = bodies()["caas/notify"]
    post(client, "core", "caas/notify", body)
    post(client, "plus", "caas/notify", body)
    assert len(jobs(factory)) == 2


def test_a_report_with_a_new_status_is_not_a_repeat(client, factory):
    body = bodies()["sms/report"]
    post(client, "core", "sms/report", body)
    post(client, "core", "sms/report", body | {"deliveryStatus": "UNDELIVERABLE"})
    assert len(jobs(factory)) == 2


# --- Is it Applink? ------------------------------------------------------------------------

@pytest.mark.parametrize("app_name,secret", [("core", "wrong-secret"), ("core", SECRET + "x"), ("other", SECRET),
                                             ("core", "")])
def test_a_wrong_secret_or_app_is_not_found(client, factory, app_name, secret):
    r = client.post(f"/applink/{app_name}/{secret}/sms/receive", json=bodies()["sms/receive"])
    assert r.status_code == 404 and "S1000" not in r.text
    assert jobs(factory) == []


def test_no_secret_set_means_callbacks_are_off(client, factory, env):
    _set(env, APPLINK_CALLBACK_SECRET="")
    assert post(client, "core", "sms/receive", bodies()["sms/receive"], secret="").status_code == 404
    assert post(client, "core", "sms/receive", bodies()["sms/receive"], secret="anything").status_code == 404
    assert jobs(factory) == []


def test_the_ip_list_once_applink_publishes_it(client, factory, env):
    _set(env, APPLINK_CALLBACK_IPS="203.0.113.0/24, 198.51.100.7", PROXY_HOPS="1")
    body = bodies()["caas/notify"]
    assert post(client, "core", "caas/notify", body, headers={"x-forwarded-for": "203.0.113.9"}).status_code == 200
    assert post(client, "core", "caas/notify", body | {"statusCode": "E1308"},
                headers={"x-forwarded-for": "10.0.0.1, 198.51.100.7"}).status_code == 200
    assert post(client, "core", "caas/notify", body | {"statusCode": "P1003"},
                headers={"x-forwarded-for": "192.0.2.1"}).status_code == 404
    assert post(client, "core", "caas/notify", body | {"statusCode": "E1326"}).status_code == 404  # no header
    assert len(jobs(factory)) == 2


def test_a_typo_in_the_ip_list_fails_at_start_up(env):
    _set(env, APPLINK_CALLBACK_IPS="203.0.113.0/24, 203.0.113.999")
    with pytest.raises(ValueError):
        get_settings()


# --- Is it sane? ---------------------------------------------------------------------------

def test_a_body_over_16_kb_is_refused(client, factory):
    body = bodies()["sms/receive"] | {"message": "x" * (16 * 1024)}
    assert post(client, "core", "sms/receive", body).status_code == 413
    chunked = client.post(f"/applink/core/{SECRET}/sms/receive", content=iter([b"{" + b" " * 9000, b" " * 9000 + b"}"]))
    assert chunked.status_code == 413
    assert jobs(factory) == []


@pytest.mark.parametrize("raw", [b"not json", b"[1, 2]", b'"text"', b""])
def test_a_body_that_isnt_a_json_object_is_400(client, factory, raw):
    r = client.post(f"/applink/core/{SECRET}/sms/receive", content=raw, headers={"content-type": "application/json"})
    assert r.status_code == 400
    assert jobs(factory) == []


# --- Is it ours? ---------------------------------------------------------------------------

def test_another_apps_id_is_acknowledged_and_dropped(client, factory, env, caplog):
    _set(env, APPLINK_CORE_APP_ID="APP_019205")
    body = bodies()["sms/receive"]
    with caplog.at_level(logging.WARNING, logger="lamp.applink.callbacks"):
        assert post(client, "core", "sms/receive", body | {"applicationId": "APP_000001"}).json() == callbacks.ACK
    assert jobs(factory) == [] and "another app" in caplog.text
    post(client, "core", "sms/receive", body | {"applicationId": "APP_019205"})
    assert len(jobs(factory)) == 1


def test_a_notification_with_the_wrong_password_is_dropped(client, factory, env):
    _set(env, APPLINK_PLUS_APP_ID="APP_019207", APPLINK_PLUS_PASSWORD="test-plus-password")
    body = bodies()["subscription/notify"] | {"applicationId": "APP_019207"}
    for wrong in ({"password": "guess"}, {"password": ""}, {}):
        b = {k: v for k, v in body.items() if k != "password"} | wrong
        assert post(client, "plus", "subscription/notify", b).json() == callbacks.ACK
    assert jobs(factory) == []
    post(client, "plus", "subscription/notify", body | {"password": "test-plus-password"})
    assert len(jobs(factory)) == 1


@pytest.mark.parametrize("path", KIND_PATHS)
def test_a_missing_field_is_acknowledged_and_dropped(client, factory, path):
    kind = next(k for k in callbacks.KINDS if k.path == path)
    body = bodies()[path]
    for field in kind.required:
        assert post(client, "core", path, {k: v for k, v in body.items() if k != field}).json() == callbacks.ACK
        assert post(client, "core", path, body | {field: 42}).json() == callbacks.ACK
    assert jobs(factory) == []


# --- What is kept ----------------------------------------------------------------------------

def test_the_password_is_never_stored_and_the_rest_is_sealed(client, factory, caplog):
    body = bodies()["subscription/notify"] | {"password": "pw-must-not-leak"}
    with caplog.at_level(logging.DEBUG):
        post(client, "core", "subscription/notify", body)
    (row,) = jobs(factory)
    stored = json.dumps(row.payload) + row.dedupe_key
    assert "pw-must-not-leak" not in stored and body["subscriberId"] not in stored
    assert "password" not in callbacks.opened(row.payload)
    assert callbacks.opened(row.payload)["subscriberId"] == body["subscriberId"]
    assert "pw-must-not-leak" not in caplog.text and body["subscriberId"] not in caplog.text


def test_a_family_number_and_text_never_reach_the_logs(client, factory, env, caplog):
    _set(env, APPLINK_MASKING="false")
    mock = MockClient(get_settings())
    body = mock.incoming_sms("core", "01912345620", "LAMP GL7KQM4XPA")
    assert body["sourceAddress"] == "tel:8801912345620"
    with caplog.at_level(logging.DEBUG):
        post(client, "core", "sms/receive", body)
    assert "8801912345620" not in caplog.text and "GL7KQM4XPA" not in caplog.text
    assert "8801912345620" not in json.dumps(jobs(factory)[0].payload)


def test_a_body_sealed_for_a_callback_cant_be_read_as_anything_else(client, factory):
    post(client, "core", "caas/notify", bodies()["caas/notify"])
    (row,) = jobs(factory)
    with pytest.raises(Exception):
        crypto.unseal(row.payload["body"], purpose=signin.OWNER_PHONE)


# --- The subscription mirror ----------------------------------------------------------------

def test_a_family_subscribing_shows_up_in_the_mirror(client, factory):
    mock = client_factory.client_for(None)
    assert mock.subscribe("core", "01912345620").ok
    deliver(client, mock)
    assert runner.run_due(factory, LATER) == 1
    row = mirror(factory, "core", mock.address("core", "01912345620"))
    assert row.status == "REGISTERED" and row.frequency == "monthly" and row.owner_id is None
    assert row.last_notified_at is not None


def test_reg_pending_then_registered(client, factory):
    mock = client_factory.client_for(None)
    assert mock.subscribe("core", "01912345607").get("subscriptionStatus") == "REG_PENDING."
    deliver(client, mock)
    runner.run_due(factory, LATER)
    assert mirror(factory, "core", mock.address("core", "01912345607")).status == "REGISTERED"


def test_plus_blocked_after_renewal_fails(client, factory):
    mock = client_factory.client_for(None)
    mock.subscribe("plus", "01912345609")
    deliver(client, mock)
    assert runner.run_due(factory, LATER) == 2
    assert mirror(factory, "plus", mock.address("plus", "01912345609")).status == "TEMPORARY_BLOCKED"


def _notify(ref, status, stamp, app_name="core"):
    return {"timeStamp": stamp, "version": "1.0", "applicationId": f"APP_MOCK_{app_name.upper()}",
            "password": "mock-password", "subscriberId": ref, "frequency": "monthly", "status": status}


def test_a_late_older_notification_changes_nothing(client, factory):
    ref = "tel:MASKOUTOFORDER0001"
    post(client, "core", "subscription/notify", _notify(ref, "TEMPORARY_BLOCKED", "20261129100500"))
    post(client, "core", "subscription/notify", _notify(ref, "REGISTERED.", "20261129100000"))
    runner.run_due(factory, LATER)
    assert mirror(factory, "core", ref).status == "TEMPORARY_BLOCKED"
    with factory() as db:
        events = list(db.scalars(select(SubscriptionEvent).order_by(SubscriptionEvent.id)))
    assert [(e.status, e.applied) for e in events] == [("TEMPORARY_BLOCKED", True), ("REGISTERED", False)]
    post(client, "core", "subscription/notify", _notify(ref, "REGISTERED.", "20261129110000"))
    runner.run_due(factory, LATER)
    assert mirror(factory, "core", ref).status == "REGISTERED"


def test_an_unknown_status_is_kept_but_not_applied(client, factory):
    ref = "tel:MASKUNKNOWNSTATUS01"
    post(client, "core", "subscription/notify", _notify(ref, "REGISTERED", "20261129100000"))
    post(client, "core", "subscription/notify", _notify(ref, "SOMETHING_NEW", "20261129100500"))
    runner.run_due(factory, LATER)
    assert mirror(factory, "core", ref).status == "REGISTERED"
    with factory() as db:
        assert db.scalar(select(SubscriptionEvent.status).where(SubscriptionEvent.applied.is_(False))) == "SOMETHING_NEW"


def test_the_same_notification_applied_twice_is_one_event(factory):
    body = _notify("tel:MASKTWICE00000001", "REGISTERED", "20261129100000")
    with factory() as db:
        assert subscriptions.apply_notification(db, "core", body, "k1", NOW) is not None
        assert subscriptions.apply_notification(db, "core", body, "k1", NOW) is None
        db.commit()
        assert db.scalar(text("SELECT count(*) FROM subscription_event")) == 1


def test_listeners_hear_each_change_once(client, factory):
    heard = []

    def listener(db, row, old, new):
        heard.append((row.subscriber_ref, old, new))

    subscriptions.on_change(listener)
    try:
        ref = "tel:MASKLISTENER00001"
        for status, stamp in (("REG_PENDING", "20261129100000"), ("REGISTERED", "20261129100100"),
                              ("REGISTERED", "20261129100200"), ("UNREGISTERED", "20261129100300")):
            post(client, "core", "subscription/notify", _notify(ref, status, stamp))
        runner.run_due(factory, LATER)
    finally:
        subscriptions.LISTENERS.remove(listener)
    assert heard == [(ref, None, "REG_PENDING"), (ref, "REG_PENDING", "REGISTERED"),
                     (ref, "REGISTERED", "UNREGISTERED")]


def test_plus_unlocks_and_locks_with_the_notifications(client, factory):
    ref = "tel:MASKPLUSOWNER00001"
    with factory() as db:
        owner = m.Owner(id=str(uuid.uuid4()), pharmacy_id=None, phone_hash="test-hash-plus",
                        phone_enc=crypto.seal("demo", purpose=signin.OWNER_PHONE), language="en", created_at=NOW)
        db.add(owner)
        db.flush()
        signin.mirror(db, "plus", ref, "INITIAL", owner.id)  # what the Plus OTP's verify will do (A3.2)
        db.commit()
        assert sessions.plan_of(db, owner) == "free"
    post(client, "plus", "subscription/notify", _notify(ref, "REGISTERED", "20261129100000", "plus"))
    runner.run_due(factory, LATER)
    with factory() as db:
        assert sessions.plan_of(db, db.get(m.Owner, owner.id)) == "plus"
    post(client, "plus", "subscription/notify", _notify(ref, "UNREGISTERED", "20261129120000", "plus"))
    runner.run_due(factory, LATER)
    with factory() as db:
        assert sessions.plan_of(db, db.get(m.Owner, owner.id)) == "free"
        assert mirror(factory, "plus", ref).owner_id == owner.id


def test_the_other_callbacks_are_noted_until_their_tasks(client, factory):
    for path in ("sms/receive", "sms/report", "caas/notify"):
        post(client, "core", path, bodies()[path])
    assert runner.run_due(factory, LATER) == 3
    assert {j.status for j in jobs(factory)} == {"done"}


@pytest.mark.parametrize("raw,expected", [
    ("20261129100500", datetime(2026, 11, 29, 10, 5, 0)),
    ("2611291005", datetime(2026, 11, 29, 10, 5)),
    ("2026-11-29T10:05:00.000Z", datetime(2026, 11, 29, 10, 5)),
    ("202611291005", datetime(2026, 11, 29, 10, 5)),
    ("261129100", None), ("yesterday", None), ("", None), (None, None),
])
def test_applink_time_stamps(raw, expected):
    assert subscriptions.applink_time(raw) == expected
