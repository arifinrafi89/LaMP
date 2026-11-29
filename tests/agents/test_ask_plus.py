"""Ask is part of LaMP Plus, with a monthly allowance per shop (build plan 2.2, 6.4; task I3.1)."""
import asyncio
from datetime import date

import pytest
from sqlalchemy import select

from app.agents import llm, router
from app.db import models as m
from app.applink.models import Subscriber
from app.engines import usage
from chat_client import ask

BODY = {"trigger": "submit-message", "id": "c1",
        "messages": [{"id": "u0", "role": "user", "parts": [{"type": "text", "text": "How is my cash?"}]}]}


def _plus(db, status: str) -> None:
    row = db.scalar(select(Subscriber).where(Subscriber.app == "plus"))
    row.status = status
    db.commit()


def test_plus_asks(client):
    assert ask(client, "Will I be short of cash?")["text"]


@pytest.mark.parametrize("status", ["UNREGISTERED", "TEMPORARY_BLOCKED", "REG_PENDING"])
def test_without_plus_ask_is_locked(client, db, status):
    _plus(db, status)
    r = client.post("/api/v1/chat", json=BODY)
    assert r.status_code == 403 and r.json()["code"] == "plus_required"


def test_an_owner_who_never_started_plus_is_locked(client, db):
    db.delete(db.scalar(select(Subscriber).where(Subscriber.app == "plus")))
    db.commit()
    assert client.post("/api/v1/chat", json=BODY).json()["code"] == "plus_required"


def test_past_the_months_allowance_ask_waits_for_next_month(client, db):
    ph = db.get(m.Pharmacy, "green-life")
    ph.kind, ph.settings = "real", {k: v for k, v in (ph.settings or {}).items() if k != "as_of_date"}
    usage.record_ai(db, "green-life", "chat", 3, 1000, 500, usage.PLUS_ASK_USD)
    db.commit()
    r = client.post("/api/v1/chat", json=BODY)
    assert r.status_code == 403 and r.json()["code"] == "ai_budget_reached"
    assert date.fromisoformat(r.json()["resets_on"]) == usage.resets_on()


def test_the_demo_shop_has_no_monthly_cap(client, db):
    usage.record_ai(db, "green-life", "chat", 3, 1000, 500, 5.0)
    db.commit()
    assert ask(client, "Will I be short of cash?")["text"]


def test_live_calls_are_written_to_the_shops_usage(client, db, monkeypatch, tmp_path):
    monkeypatch.setattr(llm, "SPEND_LOG", tmp_path / "spend.log")

    async def events():
        yield "a"
        llm.record_spend("chat", "gpt-test", 1000, 200)  # what a live model call records
        yield "b"

    async def run():
        return [ev async for ev in router.metered(events(), db, "green-life")]

    assert asyncio.run(run()) == ["a", "b"]
    row = db.scalar(select(m.AiUsage).where(m.AiUsage.pharmacy_id == "green-life", m.AiUsage.component == "chat"))
    assert (row.calls, row.in_tokens, row.out_tokens) == (1, 1000, 200)
    assert row.cost_usd == pytest.approx(llm.cost_usd(1000, 200))


def test_replayed_answers_cost_nothing(client, db):
    ask(client, "Will I be short of cash?")
    assert db.scalar(select(m.AiUsage).where(m.AiUsage.component == "chat")) is None
