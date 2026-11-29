"""Capture changes (build plan 2.2, 4.2, 6.4; task I2.3): the 8 MB limit, the Idempotency-Key,
the free plan's 10 scans a month, the photo kept in stored_file without its metadata, and
the AI cost in ai_usage. Replay mode: the demo photos read from their recordings."""
import hashlib
import io
from datetime import datetime, timedelta, timezone

import pytest
from PIL import Image
from sqlalchemy import func, select

from app.agents import llm
from app.applink.models import Subscriber
from app.auth import signin
from app.config import REPO_ROOT
from app.db import models as m
from app.engines import usage

P = "/api/v1/pharmacies/green-life"
PHOTO = (REPO_ROOT / "seed" / "images" / "invoice_supplier_f.jpg").read_bytes()


@pytest.fixture(autouse=True)
def replay(monkeypatch, tmp_path):
    monkeypatch.setattr(llm.settings, "llm_mode", "replay")
    monkeypatch.setattr(llm, "SPEND_LOG", tmp_path / "spend.log")  # never the repo's own log


def post(client, data=PHOTO, key=None, kind="invoice", name="bill.jpg"):
    headers = {"Idempotency-Key": key} if key else {}
    return client.post(f"{P}/captures", files={"file": (name, data, "image/jpeg")}, data={"kind": kind},
                       headers=headers)


def count(api_db, model) -> int:
    api_db.expire_all()
    return api_db.scalar(select(func.count()).select_from(model)) or 0


def real_shop(api_db):
    ph = api_db.get(m.Pharmacy, "green-life")
    ph.kind, ph.settings = "real", {k: v for k, v in (ph.settings or {}).items() if k != "as_of_date"}
    api_db.commit()


def fill_month(api_db, n, when=None):
    when = when or datetime.now(timezone.utc).replace(tzinfo=None)
    for i in range(n):
        api_db.add(m.Capture(id=f"cap-old-{i}-{when:%m}", pharmacy_id="green-life", kind="invoice",
                             status="confirmed", extraction={}, created_at=when))
    api_db.commit()


# --- The photo is kept, without its metadata ------------------------------------------------------

def test_the_photo_is_kept_in_the_database(client, api_db):
    r = post(client)
    assert r.status_code == 200, r.text
    cap = api_db.get(m.Capture, r.json()["id"])
    assert cap.image_sha256 == hashlib.sha256(PHOTO).hexdigest() and cap.cost_usd == 0.0
    f = api_db.get(m.StoredFile, cap.file_id)
    assert (f.pharmacy_id, f.kind, f.mime) == ("green-life", "bill_photo", "image/jpeg")
    assert 0 < f.size == len(f.content) <= 2 * 1024 * 1024 and f.sha256 == hashlib.sha256(f.content).hexdigest()
    with Image.open(io.BytesIO(f.content)) as im:
        assert max(im.size) <= llm.MAX_SIDE


def test_the_kept_photo_loses_its_metadata(client, api_db):
    exif = Image.Exif()
    exif[0x010F] = "SecretCam"   # Make
    exif[0x8825] = {2: (23.0, 48.0, 0.0)}  # a GPS block
    buf = io.BytesIO()
    Image.new("RGB", (2400, 1800), "white").save(buf, "JPEG", exif=exif)
    assert b"SecretCam" in buf.getvalue()
    r = post(client, buf.getvalue())
    f = api_db.get(m.StoredFile, api_db.get(m.Capture, r.json()["id"]).file_id)
    assert b"SecretCam" not in f.content
    with Image.open(io.BytesIO(f.content)) as im:
        assert not im.getexif() and max(im.size) == llm.MAX_SIDE


def test_capture_ids_are_random_not_a_count(client):
    a, b = post(client).json()["id"], post(client, PHOTO + b"\0").json()["id"]
    assert a != b and a.startswith("cap-") and len(a) == 16 and not a[4:].isdigit()


# --- 8 MB ---------------------------------------------------------------------------------------------

def test_over_8_mb_is_413_and_nothing_is_kept(client, api_db):
    before = count(api_db, m.Capture)
    r = post(client, b"\xff" * (8 * 1024 * 1024 + 1))
    assert r.status_code == 413 and r.json()["code"] == "invalid"
    assert count(api_db, m.Capture) == before and count(api_db, m.StoredFile) == 0


# --- Idempotency-Key ------------------------------------------------------------------------------------

def test_a_retry_with_the_same_key_gets_the_first_answer(client, api_db):
    first = post(client, key="2b1f6c8e-0000-4000-8000-000000000001")
    again = post(client, key="2b1f6c8e-0000-4000-8000-000000000001")
    assert again.status_code == 200 and again.json() == first.json()
    assert count(api_db, m.StoredFile) == 1
    assert api_db.scalar(select(func.count()).select_from(m.Capture)
                         .where(m.Capture.idempotency_key == "2b1f6c8e-0000-4000-8000-000000000001")) == 1


def test_the_same_key_with_another_photo_is_422(client):
    post(client, key="key-1")
    r = post(client, PHOTO + b"another", key="key-1")
    assert r.status_code == 422 and r.json()["code"] == "invalid"
    assert post(client, key="key-1", kind="sales_page").status_code == 422  # another kind too


def test_a_retry_doesnt_count_as_another_scan(client, free_plan, api_db):
    real_shop(api_db)
    fill_month(api_db, 9)
    assert post(client, key="last-one").status_code == 200
    assert post(client, key="last-one").status_code == 200  # the 10th, retried
    assert post(client).json()["code"] == "scan_limit_reached"


@pytest.mark.parametrize("key", ["", " ", "x" * 101, "bad\x07key"])
def test_a_bad_key_is_422(client, key):
    r = post(client, key=key) if key.strip() else client.post(
        f"{P}/captures", files={"file": ("b.jpg", PHOTO, "image/jpeg")}, data={"kind": "invoice"},
        headers={"Idempotency-Key": key})
    assert r.status_code == 422


def test_an_old_key_is_forgotten_after_48_hours(client, api_db):
    post(client, key="old-key")
    row = api_db.scalar(select(m.IdempotencyKey).where(m.IdempotencyKey.key == "old-key"))
    row.created_at -= timedelta(hours=49)
    api_db.commit()
    r = post(client, PHOTO + b"new", key="old-key")
    assert r.status_code == 200  # a new request, not a conflict
    api_db.expire_all()
    assert api_db.scalar(select(func.count()).select_from(m.IdempotencyKey)
                         .where(m.IdempotencyKey.key == "old-key")) == 1


# --- The free plan's 10 scans a month ---------------------------------------------------------------

def test_the_free_plan_reads_10_a_month(client, free_plan, api_db):
    real_shop(api_db)
    fill_month(api_db, 10)
    r = post(client)
    assert r.status_code == 403 and r.json()["code"] == "scan_limit_reached"
    assert r.json()["resets_on"] == usage.resets_on().isoformat()
    assert usage.resets_on().day == 1 and usage.resets_on() > datetime.now(usage.DHAKA).date()


def test_last_months_scans_dont_count(client, api_db):
    real_shop(api_db)
    fill_month(api_db, 10, when=usage.month_start_utc() - timedelta(minutes=1))
    assert post(client).status_code == 200


def test_plus_reads_up_to_300(client, api_db):
    real_shop(api_db)
    owner = signin.shop_owner(api_db, "green-life")
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    api_db.add(Subscriber(app="plus", subscriber_ref="tel:MASKPLUSI23", owner_id=owner.id, status="REGISTERED",
                          created_at=now, updated_at=now))
    api_db.commit()
    fill_month(api_db, 10)
    assert post(client).status_code == 200
    assert usage.scan_limit(api_db.get(m.Pharmacy, "green-life"), "plus") == 300


def test_the_demo_shop_has_no_count(client, api_db):
    fill_month(api_db, 12)
    assert post(client).status_code == 200


# --- AI spend in ai_usage --------------------------------------------------------------------------------

def test_the_meter_counts_live_calls_only_inside_its_block():
    llm.record_spend("extraction", "test-model", 1000, 100)  # outside: not counted anywhere
    with llm.meter() as spent:
        llm.record_spend("extraction", "test-model", 1000, 100)
        llm.record_spend("extraction", "test-model", 2000, 0)
    assert (spent.calls, spent.in_tokens, spent.out_tokens) == (2, 3000, 100) and spent.usd > 0


def test_a_live_reading_is_charged_to_the_shop(client, api_db, monkeypatch):
    from app.api import examples as ex
    from app.api import routes

    async def live_extract(data, kind, db, today=None):
        llm.record_spend("extraction", "test-model", 1500, 400)
        return ex.fallback_extraction(kind)

    monkeypatch.setattr(routes, "_extract", live_extract)
    for _ in range(2):
        r = post(client, PHOTO + bytes([_]))
        assert r.status_code == 200, r.text
    api_db.expire_all()
    row = api_db.scalar(select(m.AiUsage).where(m.AiUsage.pharmacy_id == "green-life"))
    assert (row.month, row.component, row.calls, row.in_tokens, row.out_tokens) == (
        usage.month_of(), "extraction", 2, 3000, 800)
    assert row.cost_usd == pytest.approx(2 * llm.cost_usd(1500, 400), abs=1e-6)
    assert api_db.get(m.Capture, r.json()["id"]).cost_usd == pytest.approx(llm.cost_usd(1500, 400), abs=1e-6)


def test_a_replayed_reading_costs_nothing(client, api_db):
    post(client)
    assert count(api_db, m.AiUsage) == 0


def test_a_dhaka_month_starts_at_midnight_in_dhaka():
    late_nov_30 = datetime(2026, 11, 30, 23, 30, tzinfo=usage.DHAKA)
    assert usage.month_of(late_nov_30) == "2026-11"
    assert usage.month_start_utc(late_nov_30) == datetime(2026, 10, 31, 18, 0)
    assert usage.resets_on(late_nov_30).isoformat() == "2026-12-01"
    assert usage.resets_on(datetime(2026, 12, 5, tzinfo=usage.DHAKA)).isoformat() == "2027-01-01"
