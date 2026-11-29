"""The credit record once the BDT 10 is paid (build plan 2.2, 3.7; task I3.2): the free preview,
the PDF, one lender's link at a time, and the lender's page at /r/{token}. The seeded demo shop
pays through the mock's happy path, and the mock's charging notification settles it.
"""
import os
from datetime import datetime, timedelta

import pypdfium2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.applink.client import factory as client_factory
from app.applink.config import get_settings
from app.applink.models import Charge
from app.auth.config import get_settings as auth_settings
from app.config import settings
from app.db import models as m
from app.db.seed import load_seed
from app.db.session import get_db
from app.engines import credit_pdf, credit_record
from app.engines.passport import get_passport
from app.jobs import runner
from app.main import app

SECRET = "test-callback-secret-0123456789abcdef"  # test value
PID = "green-life"
R = f"/api/v1/pharmacies/{PID}/credit-record"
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


def run(factory):
    while runner.run_due(factory, datetime(2100, 1, 1)):
        pass


def bought(client, factory) -> str:
    c = client.post(f"{R}/purchases", headers={"Idempotency-Key": "buy-1"}).json()
    assert client.post(f"{R}/purchases/{c['charge_id']}/otp", json={"otp": "123456"}).json()["status"] == "VERIFYING"
    run(factory)
    assert client.get(f"{R}/purchases/{c['charge_id']}").json()["status"] == "PAID"
    return c["charge_id"]


def make_link(client, lender="Bogura Microfinance") -> dict:
    r = client.post(f"{R}/shares", json={"lender_name": lender, "expires_in_days": 7})
    assert r.status_code == 201, r.text
    return r.json()


def token_of(share: dict) -> str:
    return share["url"].rsplit("/r/", 1)[1]


def pdf_text(data: bytes) -> str:
    doc = pypdfium2.PdfDocument(data)
    return "\n".join(doc[i].get_textpage().get_text_range() for i in range(len(doc)))


def events(client) -> list[dict]:
    return client.get(f"/api/v1/pharmacies/{PID}/logs").json()


# --- Before buying ----------------------------------------------------------------------------------

def test_the_preview_is_free_and_comes_from_the_passport(client, factory):
    r = client.get(R)
    assert r.status_code == 200
    body = r.json()
    with factory() as db:
        p = get_passport(db, PID)
    assert (body["bills_total"], body["paid_on_time"]) == (p.invoices_total, p.paid_on_time)
    assert body["bills_total"] > 0 and 1 <= body["months"] <= 3
    assert body["purchased"] is False and body["shares"] == []


def test_the_pdf_and_links_wait_for_the_payment(client):
    for r in (client.get(f"{R}/pdf"), client.post(f"{R}/shares", json={"lender_name": "Bank"})):
        assert r.status_code == 409 and r.json()["code"] == "not_purchased"


# --- Paid ---------------------------------------------------------------------------------------------

def test_paying_makes_the_record_and_its_pdf(client, factory):
    charge_id = bought(client, factory)
    with factory() as db:
        rec = db.scalar(select(m.CreditRecord).where(m.CreditRecord.pharmacy_id == PID))
        f = db.get(m.StoredFile, rec.file_id)
        codes = [d.code for d in db.scalars(select(m.PatientDue).where(m.PatientDue.pharmacy_id == PID))]
        labels = [d.label for d in db.scalars(select(m.PatientDue).where(m.PatientDue.pharmacy_id == PID))]
    assert rec.charge_id == charge_id and rec.built_at is not None
    assert (f.kind, f.mime, f.pharmacy_id) == ("credit_pdf", "application/pdf", PID)
    assert {"credit_record_paid", "credit_record_built"} <= {e["event"] for e in events(client)}
    body = client.get(R).json()
    assert body["purchased"] is True and body["shares"] == []

    r = client.get(f"{R}/pdf")
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert r.content.startswith(b"%PDF") and r.headers["cache-control"] == "no-store"
    text = pdf_text(r.content)
    assert f"{body['paid_on_time']} of {body['bills_total']} supplier bills paid on time" in text
    assert "Green Life" in text
    assert codes and not any(c in text for c in codes)          # no card codes
    assert labels and not any(lb in text for lb in labels)      # no customer labels


def test_a_pdf_that_fails_to_draw_never_undoes_the_payment(client, factory, monkeypatch):
    def broken(*_a, **_k):
        raise RuntimeError("no ink")

    monkeypatch.setattr(credit_pdf, "build", broken)
    charge_id = bought(client, factory)
    with factory() as db:
        assert db.get(Charge, charge_id).status == "PAID"
        rec = db.scalar(select(m.CreditRecord).where(m.CreditRecord.pharmacy_id == PID))
        assert rec is not None and rec.file_id is None
    assert "credit_record_build_failed" in {e["event"] for e in events(client)}
    monkeypatch.undo()
    r = client.get(f"{R}/pdf")  # drawn on the first ask
    assert r.status_code == 200 and r.content.startswith(b"%PDF")


# --- One lender's link ------------------------------------------------------------------------------

def test_a_link_for_one_lender(client, factory):
    bought(client, factory)
    link = make_link(client)
    assert link["lender_name"] == "Bogura Microfinance" and link["views"] == 0
    assert link["url"].startswith("http://testserver/r/") and len(token_of(link)) >= 40
    expires = datetime.fromisoformat(link["expires_at"].replace("Z", "+00:00"))
    assert timedelta(days=6, hours=23) < expires - datetime.now(expires.tzinfo) <= timedelta(days=7)
    assert client.get(R).json()["shares"] == [link]  # the app can show the link again
    with factory() as db:
        s = db.get(m.CreditShare, link["id"])
        assert token_of(link) not in (s.token_hash, s.token_enc)  # only its hash and a sealed copy

    again = client.post(f"{R}/shares", json={"lender_name": "Another Bank"})
    assert again.status_code == 409 and again.json()["code"] == "share_active"
    assert "credit_record_shared" in {e["event"] for e in events(client)}


def test_the_lenders_page_counts_every_view(client, factory):
    bought(client, factory)
    link = make_link(client)
    lender = TestClient(app)  # no sign-in
    page = lender.get(f"/r/{token_of(link)}")
    assert page.status_code == 200 and page.headers["content-type"].startswith("text/html")
    for header, value in (("cache-control", "no-store"), ("x-robots-tag", "noindex, nofollow"),
                          ("referrer-policy", "no-referrer")):
        assert page.headers[header] == value
    preview = client.get(R).json()
    assert "Green Life" in page.text and "Bogura Microfinance" in page.text
    assert f"{preview['paid_on_time']} of {preview['bills_total']} supplier bills paid on time" in page.text
    assert f"/r/{token_of(link)}/pdf" in page.text

    pdf = lender.get(f"/r/{token_of(link)}/pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert client.get(R).json()["shares"][0]["views"] == 2
    viewed = [e for e in events(client) if e["event"] == "credit_record_viewed"]
    assert len(viewed) == 2


def test_the_page_escapes_what_the_owner_typed(client, factory):
    bought(client, factory)
    link = make_link(client, lender="<script>alert(1)</script>")
    page = TestClient(app).get(f"/r/{token_of(link)}")
    assert "<script>" not in page.text and "&lt;script&gt;" in page.text
    assert "default-src 'none'" in page.headers["content-security-policy"]


def test_a_revoked_link_closes_and_a_new_one_may_open(client, factory):
    bought(client, factory)
    link = make_link(client)
    assert client.delete(f"{R}/shares/{link['id']}").status_code == 204
    assert client.delete(f"{R}/shares/{link['id']}").status_code == 204  # already off: stays off
    lender = TestClient(app)
    assert lender.get(f"/r/{token_of(link)}").status_code == 404
    assert lender.get(f"/r/{token_of(link)}/pdf").status_code == 404
    assert client.get(R).json()["shares"] == []
    assert "credit_record_share_revoked" in {e["event"] for e in events(client)}
    assert make_link(client, "Second Bank")["id"] != link["id"]


def test_an_expired_link_closes(client, factory):
    bought(client, factory)
    link = make_link(client)
    with factory() as db:
        db.get(m.CreditShare, link["id"]).expires_at -= timedelta(days=8)
        db.commit()
    assert TestClient(app).get(f"/r/{token_of(link)}").status_code == 404
    assert client.get(R).json()["shares"] == []
    make_link(client, "Second Bank")  # nothing open any more


def test_a_guessed_link_learns_nothing(client):
    lender = TestClient(app)
    for token in ("x", "A" * 43, "A" * 400):
        r = lender.get(f"/r/{token}")
        assert r.status_code == 404 and "This link isn't open" in r.text


def test_a_blank_lender_name_is_refused(client, factory):
    bought(client, factory)
    assert client.post(f"{R}/shares", json={"lender_name": "   "}).status_code == 422
    assert client.post(f"{R}/shares", json={"lender_name": "Bank", "expires_in_days": 31}).status_code == 422


def test_an_unknown_share_is_404(client, factory):
    bought(client, factory)
    assert client.delete(f"{R}/shares/sh-nothere").status_code == 404


def test_links_use_the_public_address(client, factory, monkeypatch):
    bought(client, factory)
    monkeypatch.setattr(settings, "public_url", "https://lamp-api-k2xf.onrender.com/")
    assert make_link(client)["url"].startswith("https://lamp-api-k2xf.onrender.com/r/")


def test_a_bangla_name_still_draws():
    figures = {"shop_name": "সবুজ ফার্মেসি", "city": "বগুড়া", "as_of": "2026-11-29", "from": "2026-09-01",
               "made_at": "2026-11-29T10:00:00", "bills_total": 1, "paid_on_time": 1, "confirmed": 0, "months": 3,
               "bills": [{"bill": "B1", "supplier": "রহমান ড্রাগস", "due": "2026-10-01", "paid": "2026-09-30",
                          "on_time": True, "confirmed": False}]}
    text = pdf_text(credit_pdf.build(figures, "cr-test"))
    assert "(name in Bangla)" in text and "1 of 1 supplier bills paid on time" in text


def test_a_shop_with_no_paid_bills_gets_an_honest_record(factory):
    with factory() as db:
        for p in db.scalars(select(m.Payment)):
            db.delete(p)
        db.flush()
        f = credit_record.figures_for(db, PID)
        assert (f["bills_total"], f["months"], f["bills"]) == (0, 0, [])
        assert "No supplier bills were paid" in pdf_text(credit_pdf.build(f, "cr-test"))
