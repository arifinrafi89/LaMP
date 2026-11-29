"""The owner's own data: the export and deleting the account (build plan 2.2, 13.3; flow
step 17, part 2). A new owner signs in with the mock OTP and makes a real shop."""
import io
import zipfile
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from app.applink.client import factory as client_factory
from app.applink.config import get_settings
from app.auth.config import get_settings as auth_settings
from app.db import models as m
from app.engines import account
from app.jobs import runner

PHONE = "01912345680"
DEVICE = {"id": "acct-phone", "name": "Shop phone", "os": "android", "app_version": "1.0.0"}


@pytest.fixture
def owner(anon, monkeypatch):
    """(client signed in as a new real shop's owner, its pharmacy id)."""
    monkeypatch.setenv("APPLINK_MODE", "mock")
    for clear in (get_settings.cache_clear, auth_settings.cache_clear, client_factory.reset):
        clear()
    c = anon
    sign_in(c)
    shop = c.post("/api/v1/pharmacies", json={"name": "Shapla Pharmacy", "city": "Dhaka"}).json()
    c.headers["Authorization"] = f"Bearer {sign_in(c)}"  # a fresh token that carries the shop
    P = f"/api/v1/pharmacies/{shop['id']}"
    assert c.post(f"{P}/customers", json={"amount": 300, "since": "2026-11-01"}).status_code == 201
    yield c, shop["id"]
    for clear in (get_settings.cache_clear, auth_settings.cache_clear, client_factory.reset):
        clear()


def sign_in(c) -> str:
    ch = c.post("/api/v1/auth/otp/request", json={"phone": PHONE, "language": "en"}).json()
    r = c.post("/api/v1/auth/otp/verify", json={"challenge_id": ch["challenge_id"], "code": "123456", "device": DEVICE})
    assert r.status_code == 200, r.text
    token = r.json()["access_token"]
    c.headers["Authorization"] = f"Bearer {token}"
    return token


def jobs(api_db):
    api_db.commit()
    factory = sessionmaker(bind=api_db.get_bind(), expire_on_commit=False)
    while runner.run_due(factory, datetime(2100, 1, 1)):
        pass
    api_db.expire_all()


# --- Export ----------------------------------------------------------------------------------------------

def test_the_export_is_a_zip_without_families_numbers(owner, api_db):
    c, pid = owner
    started = c.post("/api/v1/me/export")
    assert started.status_code == 202
    eid = started.json()["export_id"]
    assert c.get(f"/api/v1/me/export/{eid}").json() == {"status": "building", "download_url": None}
    jobs(api_db)
    ready = c.get(f"/api/v1/me/export/{eid}").json()
    assert ready["status"] == "ready" and "/api/v1/me/export/" in ready["download_url"]
    path = ready["download_url"].removeprefix("http://testserver")
    r = c.get(path, headers={"Authorization": ""})  # the link alone is the key
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
    z = zipfile.ZipFile(io.BytesIO(r.content))
    names = set(z.namelist())
    assert {"pharmacy.csv", "patient_dues.csv", "README.txt"} <= names
    assert not {"family_contact.csv", "sms_message.csv", "stored_file.csv"} & names
    assert "Shapla Pharmacy" in z.read("pharmacy.csv").decode("utf-8-sig")
    assert "phone" not in z.read("patient_dues.csv").decode("utf-8-sig").splitlines()[0]


def test_the_link_is_the_owners_and_lasts_10_minutes(owner, api_db):
    c, pid = owner
    eid = c.post("/api/v1/me/export").json()["export_id"]
    jobs(api_db)
    e = api_db.get(m.DataExport, eid)
    stale = account.link_token(e, now=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=30))
    assert c.get(f"/api/v1/me/export/{eid}/file", params={"t": stale}).status_code == 404
    assert c.get(f"/api/v1/me/export/{eid}/file", params={"t": "forged"}).status_code == 404
    other = c.post("/api/v1/me/export").json()["export_id"]
    jobs(api_db)
    good_for_other = account.link_token(api_db.get(m.DataExport, other))
    assert c.get(f"/api/v1/me/export/{eid}/file", params={"t": good_for_other}).status_code == 404


def test_someone_elses_export_is_404(owner, owner_headers, api_db):
    c, pid = owner
    eid = c.post("/api/v1/me/export").json()["export_id"]
    demo = owner_headers(api_db, "green-life")
    assert c.get(f"/api/v1/me/export/{eid}", headers=demo).status_code == 404  # green-life's owner


# --- Delete ----------------------------------------------------------------------------------------------

def test_delete_ends_sessions_now_and_erases_after_7_days(owner, api_db):
    c, pid = owner
    assert c.post("/api/v1/me/delete", json={"confirm": "NO"}).status_code == 422
    r = c.post("/api/v1/me/delete", json={"confirm": "DELETE"})
    assert r.status_code == 202
    erase_on = date.fromisoformat(r.json()["erase_on"])
    assert c.get("/api/v1/me").status_code == 401  # signed out everywhere, at once
    owner_id = api_db.scalar(select(m.DeletionRequest.owner_id))

    assert account.due_for_erase(api_db, erase_on - timedelta(days=1)) == []
    for req in account.due_for_erase(api_db, erase_on):
        account.erase(api_db, req)
    api_db.commit()
    assert api_db.get(m.Pharmacy, pid) is None and api_db.get(m.Owner, owner_id) is None
    assert api_db.scalar(select(func.count()).select_from(m.PatientDue).where(m.PatientDue.pharmacy_id == pid)) == 0
    assert api_db.scalar(select(m.DeletionRequest.status)) == "erased"
    assert api_db.get(m.Pharmacy, "green-life") is not None  # nobody else's data moved


def test_signing_in_again_inside_the_window_keeps_everything(owner, api_db):
    c, pid = owner
    c.post("/api/v1/me/delete", json={"confirm": "DELETE"})
    sign_in(c)
    assert c.get("/api/v1/me").json()["pharmacy"]["id"] == pid
    assert c.get(f"/api/v1/pharmacies/{pid}/customers").status_code == 200
    api_db.expire_all()
    assert api_db.scalar(select(m.DeletionRequest.status)) == "cancelled"
    assert account.due_for_erase(api_db, date(2100, 1, 1)) == []


def test_the_demo_shop_cant_be_deleted(anon, owner_headers, api_db):
    r = anon.post("/api/v1/me/delete", json={"confirm": "DELETE"}, headers=owner_headers(api_db, "green-life"))
    assert r.status_code == 409
