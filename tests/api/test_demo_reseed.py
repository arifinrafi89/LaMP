"""The demo shop's nightly reseed (build plan 0.6; task A3.3, part 3): only the demo shop's
rows go back to the seed. A real shop next to it, and everyone's sign-ins, stay as they are."""
from datetime import datetime, timezone

import pytest
from sqlalchemy import func, select

from app.applink import daily
from app.applink.models import Charge, ChargeEvent
from app.db import models as m
from app.db import reseed
from app.engines import credit_record
from api_support import PIN

P = "/api/v1/pharmacies/green-life"
NOW = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def counts(db, pid: str) -> dict[str, int]:
    out = {}
    for name, cond in reseed._shop_conditions(pid).items():
        t = m.Base.metadata.tables[name]
        out[name] = db.scalar(select(func.count()).select_from(t).where(cond))
    return out


def a_real_shop(db) -> None:
    db.add(m.Pharmacy(id="real-1", name="Real Shop", city="Dhaka", cash_on_hand=5000, settings={}, kind="real",
                      card_prefix="RS", setup_complete=True, created_at=NOW))
    db.flush()
    db.add(m.Supplier(pharmacy_id="real-1", name="Real Supplier", verified=True, return_cutoff_days=30))
    db.add(m.PatientDue(pharmacy_id="real-1", label="Customer 001", amount=300, since=NOW.date(), code="RS-AAAA-BBBB"))
    db.commit()


def busy_demo_day(client, db) -> None:
    """A day of judges clicking: a new customer, a loan, a request for more days, a shared
    credit record and a charge."""
    assert client.post(f"{P}/customers", json={"amount": 450, "since": "2026-10-10"}).status_code in (200, 201)
    client.post(f"{P}/consents", json={"lender_id": "wallet-lender", "scopes": ["passport.summary"]})
    loan = client.post(f"{P}/actions", json={"kind": "loan_application", "payload": {
        "lender_id": "wallet-lender", "product_key": "wallet_loan", "amount": 8200}}).json()
    client.post(f"{P}/actions/{loan['id']}/approve", json={"pin": PIN})
    ext = client.post(f"{P}/actions", json={"kind": "extension_request", "payload": {"amount": 8200}}).json()
    client.post(f"{P}/actions/{ext['id']}/approve")
    credit_record.share(db, "green-life", "chg-demo", "Demo Bank", 7, "http://testserver")
    owner = db.scalar(select(m.Owner).where(m.Owner.pharmacy_id == "green-life"))
    db.add(Charge(id="chg-demo", pharmacy_id="green-life", owner_id=owner.id, product="credit_record", amount=10,
                  external_trx_id="LMP-DEMO-1", status="PAID", otp_attempts=0, created_at=NOW, updated_at=NOW))
    db.flush()
    db.add(ChargeEvent(charge_id="chg-demo", from_status="AWAIT_RESULT", to_status="PAID", at=NOW))
    db.commit()


def test_the_demo_shop_goes_back_to_the_seed_and_nothing_else_moves(client, api_db):
    fresh = counts(api_db, "green-life")
    a_real_shop(api_db)
    real_before = counts(api_db, "real-1")
    busy_demo_day(client, api_db)
    assert counts(api_db, "green-life") != fresh
    assert api_db.scalar(select(func.count()).select_from(m.RegistryLock)) > 0
    sessions_before = api_db.scalar(select(func.count()).select_from(m.Base.metadata.tables["auth_session"]))

    api_db.rollback()
    reseed.reseed_shop(api_db, "green-life", with_demo_captures=True)

    assert counts(api_db, "green-life") == fresh
    assert counts(api_db, "real-1") == real_before
    assert api_db.scalar(select(func.count()).select_from(m.RegistryLock)) == 0
    assert api_db.scalar(select(func.count()).select_from(m.Base.metadata.tables["auth_session"])) == sessions_before
    assert client.get(f"{P}/logs/verify").json()["intact"] is True   # still signed in; the History chain is whole
    assert client.get(f"{P}/customers").status_code == 200


def test_a_real_shop_can_never_be_reseeded(client, api_db):
    a_real_shop(api_db)
    with pytest.raises(ValueError):
        reseed.reseed_shop(api_db, "real-1")
    assert counts(api_db, "real-1")["patient_dues"] == 1


def test_the_nightly_job_reseeds_the_demo_shop(client, api_db):
    assert client.post(f"{P}/customers", json={"amount": 450, "since": "2026-10-10"}).status_code in (200, 201)
    n = api_db.scalar(select(func.count()).select_from(m.PatientDue).where(m.PatientDue.pharmacy_id == "green-life"))
    api_db.rollback()
    daily.demo_reseed(api_db, {"on": "2026-12-01"})
    api_db.commit()
    after = api_db.scalar(select(func.count()).select_from(m.PatientDue).where(m.PatientDue.pharmacy_id == "green-life"))
    assert after == n - 1
    assert "demo_reseeded" in {e["event"] for e in client.get(f"{P}/logs").json()}
