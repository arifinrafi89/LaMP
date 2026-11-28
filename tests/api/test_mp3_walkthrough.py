"""MP3, the server half (build plan 7, flow step 12): a new owner goes from nothing to a working
shop through the API alone, in mock mode, the way the app walks it.

Sign in with the mock OTP -> agree to the terms -> create the shop -> suppliers, opening cash,
stock, expenses -> setup complete -> scan a demo bill (and retry it) -> confirm it -> Today
shows the figures -> add a customer -> the family texts the join code -> the card shows SMS ON.

Running the Flutter app against a local server is the other half (Y4.2's integration tests).
"""
from datetime import datetime

import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.agents import llm
from app.applink.client import factory as client_factory
from app.applink.config import get_settings
from app.auth.config import get_settings as auth_settings
from app.config import REPO_ROOT
from app.engines.common import DHAKA
from app.jobs import registry, runner
from app.jobs.models import Job

SECRET = "test-callback-secret-0123456789abcdef"  # test value
PHONE, FAMILY = "01912345640", "01912345641"
BILL = (REPO_ROOT / "seed" / "images" / "invoice_supplier_f.jpg").read_bytes()
DEVICE = {"id": "mp3-phone", "name": "Shop phone", "os": "android", "app_version": "1.0.0"}


@pytest.fixture
def mock_mode(monkeypatch):
    monkeypatch.setattr(llm.settings, "llm_mode", "replay")
    monkeypatch.setenv("APPLINK_MODE", "mock")
    monkeypatch.setenv("APPLINK_CALLBACK_SECRET", SECRET)
    for clear in (get_settings.cache_clear, auth_settings.cache_clear, client_factory.reset):
        clear()
    yield
    for clear in (get_settings.cache_clear, auth_settings.cache_clear, client_factory.reset):
        clear()


def ok(r, status=None):
    """The JSON of a successful answer: exactly `status` if given, else any 2xx."""
    good = r.status_code == status if status else 200 <= r.status_code < 300
    assert good, f"{r.request.method} {r.request.url.path}: {r.status_code} {r.text}"
    return r.json() if r.content else None


def test_a_new_owner_reaches_a_working_shop(anon, api_db, mock_mode):
    web = anon
    today = datetime.now(DHAKA).date().isoformat()

    # 1. Sign in with the mock OTP (123456).
    challenge = ok(web.post("/api/v1/auth/otp/request", json={"phone": PHONE, "language": "en"}), 202)
    signed = ok(web.post("/api/v1/auth/otp/verify",
                         json={"challenge_id": challenge["challenge_id"], "code": "123456", "device": DEVICE}))
    assert signed["is_new"] is True and signed["pharmacy"] is None
    web.headers["Authorization"] = f"Bearer {signed['access_token']}"

    # 2. Agree to the terms and the privacy policy.
    me = ok(web.get("/api/v1/me"))
    assert set(me["consents_needed"]) == {"terms", "privacy"}
    legal = ok(web.get("/api/v1/legal/current"))
    ok(web.post("/api/v1/me/consents", json={"terms_version": legal["terms_version"],
                                             "privacy_version": legal["privacy_version"]}))
    assert ok(web.get("/api/v1/me"))["consents_needed"] == []

    # 3. Create the shop and set it up.
    shop = ok(web.post("/api/v1/pharmacies", json={"name": "Shapla Pharmacy", "city": "Dhaka"}), 201)
    P = f"/api/v1/pharmacies/{shop['id']}"
    supplier = ok(web.post(f"{P}/suppliers", json={"name": "Popular Pharma", "payment_days": 30}), 201)
    ok(web.post(f"{P}/opening", json={"cash_on_hand": 25000, "as_of": today}))
    ok(web.post(f"{P}/stock-batches", json=[{"product": "Napa", "strength": "500 mg", "batch_no": "NP-1",
                                             "expiry_date": "2027-03-31", "qty": 100, "unit_cost": 1.2,
                                             "supplier_id": supplier["id"]}]), 201)
    ok(web.post(f"{P}/expenses", json=[{"category": "Rent", "amount": 8000, "day_of_month": 5}]), 201)
    assert ok(web.post(f"{P}/setup/complete"))["setup_complete"] is True

    # 4. Scan a demo bill; a retry with the same key is the same capture, not a second scan.
    def scan():
        return web.post(f"{P}/captures", files={"file": ("bill.jpg", BILL, "image/jpeg")}, data={"kind": "invoice"},
                        headers={"Idempotency-Key": "mp3-first-bill"})

    capture = ok(scan())
    assert ok(scan())["id"] == capture["id"]
    assert capture["status"] == "needs_review" and capture["extraction"]["invoice"]
    assert ok(web.get("/api/v1/me"))["entitlements"]["scans_left"] == 9
    assert ok(web.post(f"{P}/captures/{capture['id']}/confirm", json={}))["status"] == "confirmed"

    # 5. Today shows the shop's own figures.
    t = ok(web.get(f"{P}/today"))
    assert t["as_of"] == today and t["cash_now"] == 25000
    assert t["one_thing"]["kind"] in {"none", "scan", "approve", "remind"}

    # 6. A customer, and the family joins SMS by texting the code on the bill.
    card = ok(web.post(f"{P}/customers", json={"amount": 1500, "since": today}), 201)
    assert card["join"] == {"text": "LAMP " + card["code"].replace("-", ""), "to": "21213"}
    mock = client_factory.client_for("real")
    body = mock.incoming_sms("core", FAMILY, card["join"]["text"])
    assert ok(web.post(f"/applink/core/{SECRET}/sms/receive", json=body, headers={"Authorization": ""})) == {
        "statusCode": "S1000", "statusDetail": "Success"}
    jobs = sessionmaker(bind=api_db.get_bind(), expire_on_commit=False)
    while runner.run_due(jobs):
        pass
    row = next(c for c in ok(web.get(f"{P}/customers")) if c["code"] == card["code"])
    assert row["sms_status"] == "ON" and row["amount"] == 1500
    api_db.expire_all()
    card_sms = api_db.scalar(select(Job).where(Job.kind == "family.card_sms"))
    runner.run_due(jobs, max(card_sms.run_at, registry.utcnow()))  # 08:00 if this runs at night
    assert any(path == "/sms/send" for _, path, _ in mock.sent)  # the card SMS went out

    # 7. The shop's History holds its own chain, intact.
    assert ok(web.get(f"{P}/logs/verify"))["intact"] is True
