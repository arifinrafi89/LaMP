"""Loan applications are retired for real shops (build plan 2.2, I3.3): LaMP doesn't apply for
loans. A loan still shows in the funding plan with its cost, and a supplier saying no points
the owner to the credit record. With DEV_MODE (the demo, these tests' default) LaMP.ai's
simulated lenders keep working; each test here switches DEV_MODE off itself."""
from types import SimpleNamespace

import pytest

from app.agents import tools
from app.config import settings
from app.db import models as m
from app.engines import actions
from api_support import PIN

P = "/api/v1/pharmacies/green-life"
LOAN = {"kind": "loan_application", "payload": {"lender_id": "wallet-lender", "product_key": "wallet_loan",
                                                "amount": 8200}}


@pytest.fixture
def production(monkeypatch):
    def off():
        monkeypatch.setattr(settings, "dev_mode", False)
    return off


def test_a_loan_cant_be_proposed(client, production):
    production()
    r = client.post(f"{P}/actions", json=LOAN)
    assert r.status_code == 422 and "credit record" in r.json()["detail"]
    assert not [a for a in client.get(f"{P}/actions").json() if a["kind"] == "loan_application"]


def test_an_old_loan_proposal_fails_safely(client, production):
    a = client.post(f"{P}/actions", json=LOAN).json()  # made while the demo ran
    production()
    r = client.post(f"{P}/actions/{a['id']}/approve", json={"pin": PIN}).json()
    assert r["status"] == "failed" and r["result"]["reason"] == "retired"


def test_the_plan_still_shows_a_loan_with_its_cost(client, production):
    production()
    plan = client.post(f"{P}/funding-plan").json()
    assert any(s["action_kind"] == "loan_application" for s in plan["plan"]["steps"])


def test_a_supplier_saying_no_points_to_the_credit_record(client, api_db, production):
    ext = client.post(f"{P}/actions", json={"kind": "extension_request", "payload": {"amount": 8200}}).json()
    client.post(f"{P}/actions/{ext['id']}/approve")
    production()
    actions.supplier_reply(api_db, ext["id"], "declined")
    (f,) = api_db.query(m.FollowUp).filter_by(plan_action_id=ext["id"]).all()
    assert f.status == "fired" and f.fired_action_id is None
    assert not api_db.query(m.Action).filter_by(pharmacy_id="green-life", kind="loan_application").all()
    notes = [e for e in client.get(f"{P}/logs").json() if e["event"] == "notify"]
    assert "share your credit record" in notes[-1]["data"]["body"] and notes[-1]["data"]["link"] == "/credit-record"


def test_the_chat_cant_propose_one(client, api_db, production):
    production()
    ctx = SimpleNamespace(deps=tools.ChatDeps(db=api_db, pharmacy_id="green-life"))
    out = tools.propose_action(ctx, "loan_application", amount=8200)
    assert out["proposed"] is False and "credit record" in out["note"]
    assert not api_db.query(m.Action).filter_by(pharmacy_id="green-life", kind="loan_application").all()
