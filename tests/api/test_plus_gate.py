"""Cash, Plan and Approvals are LaMP Plus screens (build plan 2.2, D1): their routes answer
403 plus_required on the free plan, for every shop, demo included. The free screens and the
pause switch stay open."""
import pytest
from sqlalchemy import select

from app.applink.models import Subscriber

P = "/api/v1/pharmacies/green-life"
GATED = [("GET", "/forecast"), ("GET", "/orders"), ("GET", "/orders/o-x/trim"), ("POST", "/funding-plan"),
         ("GET", "/actions"), ("POST", "/actions"), ("POST", "/actions/act-x/approve"),
         ("POST", "/actions/act-x/reject"), ("GET", "/followups")]


@pytest.mark.parametrize("method,path", GATED)
def test_the_free_plan_gets_plus_required(free_plan, method, path):
    body = {"kind": "set_aside", "payload": {}} if path == "/actions" and method == "POST" else None
    r = free_plan.request(method, P + path, json=body)
    assert r.status_code == 403 and r.json()["code"] == "plus_required"


def test_free_screens_and_the_pause_switch_stay_open(free_plan):
    for path in ("/today", "/customers", "/expiry", "/credit-record", "/plus", "/pause"):
        assert free_plan.get(P + path).status_code == 200, path
    assert free_plan.post(f"{P}/pause", json={"paused": True}).status_code == 200


def test_plus_opens_them_and_a_blocked_renewal_locks_them_again(client, api_db):
    assert client.get(f"{P}/forecast").status_code == 200
    assert client.post(f"{P}/funding-plan").status_code == 200
    api_db.scalar(select(Subscriber).where(Subscriber.app == "plus")).status = "TEMPORARY_BLOCKED"
    api_db.commit()
    assert client.get(f"{P}/forecast").json()["code"] == "plus_required"
