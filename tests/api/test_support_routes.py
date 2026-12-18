"""/app/config, /usage, /support/reports and /telemetry/events (build plan 2.2, 4.2, 13.5;
flow step 17, part 1)."""
from datetime import date

from sqlalchemy import select

from app.auth import signin
from app.config import settings
from app.db import models as m
from app.engines import usage

P = "/api/v1/pharmacies/green-life"


def test_app_config_needs_no_sign_in(anon, monkeypatch):
    monkeypatch.setattr(settings, "app_min_version", "0.2.0")
    monkeypatch.setattr(settings, "app_flags", {"ask_tools": True})
    r = anon.get("/api/v1/app/config")
    assert r.status_code == 200
    assert r.json() == {"min_version": "0.2.0", "latest_version": settings.app_latest_version,
                        "play_url": settings.play_url, "maintenance": False, "flags": {"ask_tools": True},
                        "test_code": "123456"}  # tests run the Applink mock
    assert "bd.lamp.shop" in settings.play_url  # the app's applicationId


def test_app_config_gives_the_test_code_only_while_applink_is_the_mock(anon, monkeypatch):
    from types import SimpleNamespace

    from app.api import support

    for mode, code in (("mock", "123456"), ("sandbox", None), ("live", None)):
        monkeypatch.setattr(support, "applink_settings", lambda mode=mode: SimpleNamespace(mode=mode))
        assert anon.get("/api/v1/app/config").json()["test_code"] == code, mode


def test_usage_on_the_free_plan(client, free_plan, api_db):
    usage.record_ai(api_db, "green-life", "extraction", 1, 100, 10, 0.005)
    api_db.commit()
    r = client.get(f"{P}/usage").json()
    assert r["plan"] == "free" and r["scans_limit"] is None  # the demo shop's scans aren't counted
    assert r["ai_used_bdt"] == round(0.005 * settings.usd_to_bdt, 2)
    assert r["ai_budget_bdt"] == round(0.01 * settings.usd_to_bdt, 2)
    assert date.fromisoformat(r["resets_on"]) == usage.resets_on()


def test_usage_on_plus_for_a_real_shop(client, api_db):
    ph = api_db.get(m.Pharmacy, "green-life")
    ph.kind, ph.settings = "real", {k: v for k, v in (ph.settings or {}).items() if k != "as_of_date"}
    signin.mirror(api_db, "plus", "tel:MOCKPLUS-usage", "REGISTERED", signin.shop_owner(api_db, "green-life").id)
    api_db.commit()
    r = client.get(f"{P}/usage").json()
    assert (r["plan"], r["scans_limit"]) == ("plus", usage.PLUS_SCANS)
    assert r["ai_budget_bdt"] == round(usage.PLUS_ASK_USD * settings.usd_to_bdt, 2)


def test_a_report_from_a_signed_in_owner_names_the_shop(client, api_db):
    r = client.post("/api/v1/support/reports", json={"category": "bug", "message": "The scan button froze",
                                                     "screen": "scan", "app_version": "0.1.0"})
    assert r.status_code == 201
    rep = api_db.get(m.SupportReport, r.json()["report_id"])
    assert (rep.pharmacy_id, rep.category, rep.screen, rep.status) == ("green-life", "bug", "scan", "open")
    events = client.get(f"{P}/logs").json()
    logged = [e for e in events if e["event"] == "support_report"]
    assert logged and "froze" not in str(events)  # the message itself is never logged


def test_a_report_without_sign_in_or_with_a_stale_token_is_kept(anon, api_db):
    r = anon.post("/api/v1/support/reports", json={"category": "question", "message": "How do I start?"})
    assert r.status_code == 201
    r2 = anon.post("/api/v1/support/reports", json={"category": "other", "message": "x"},
                   headers={"Authorization": "Bearer stale"})
    assert r2.status_code == 201
    assert api_db.get(m.SupportReport, r2.json()["report_id"]).pharmacy_id is None


def test_reports_are_limited_per_address(anon):
    codes = [anon.post("/api/v1/support/reports", json={"category": "idea", "message": f"idea {i}"}).status_code
             for i in range(6)]
    assert codes == [201] * 5 + [429]


def test_telemetry_keeps_only_counts(anon, api_db):
    r = anon.post("/api/v1/telemetry/events", headers={"X-App-Version": "0.1.0"}, json={"events": [
        {"name": "scan.opened", "screen": "scan", "at": "2026-11-29T04:00:00Z"},
        {"name": "scan.opened", "screen": "scan", "at": "2026-11-29T04:01:00Z"},
        {"name": "Customer 004 paid", "screen": "customers", "at": "2026-11-29T04:02:00Z"},  # free text: dropped
    ]})
    assert r.status_code == 204
    rows = api_db.scalars(select(m.TelemetryDaily)).all()
    assert [(t.name, t.screen, t.app_version, t.count) for t in rows] == [("scan.opened", "scan", "0.1.0", 2)]
    anon.post("/api/v1/telemetry/events", headers={"X-App-Version": "0.1.0"},
              json={"events": [{"name": "scan.opened", "screen": "scan", "at": "2026-11-29T05:00:00Z"}]})
    api_db.expire_all()
    assert api_db.scalar(select(m.TelemetryDaily.count)) == 3
