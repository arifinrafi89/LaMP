"""Approvals for a real shop (build plan 2.2, I3.3): LaMP drafts the request for more days and
the owner sends it from their own phone; LaMP.ai's simulated lenders, their consents and the
demo controls aren't mounted in production."""
import json
import os
import subprocess
import sys
from pathlib import Path

from app.db import models as m

P = "/api/v1/pharmacies/green-life"
BACKEND = Path(__file__).resolve().parents[2] / "backend"


def test_approving_more_days_drafts_the_message_for_the_owner_to_send(client, api_db):
    a = client.post(f"{P}/actions", json={"kind": "extension_request", "payload": {"amount": 8200}}).json()
    r = client.post(f"{P}/actions/{a['id']}/approve").json()
    res = r["result"]
    order = api_db.get(m.PlannedOrder, res["order_id"])
    assert res["status"] == "awaiting_supplier"
    assert res["supplier_phone"] == order.supplier.phone
    en, bn = res["share_text_en"], res["share_text_bn"]
    assert order.supplier.name in en and "Green Life" in en and order.ref in en
    assert "BDT 8,200" in en and "20 days later" in en
    assert "৳৮,২০০" in bn and "২০ দিন" in bn and order.ref in bn
    codes = [d.code for d in api_db.query(m.PatientDue).filter_by(pharmacy_id="green-life")]
    labels = [d.label for d in api_db.query(m.PatientDue).filter_by(pharmacy_id="green-life")]
    assert not any(x in en + bn for x in codes + labels)  # nothing about the shop's customers


def test_a_request_never_asks_for_more_than_the_order(client, api_db):
    a = client.post(f"{P}/actions", json={"kind": "extension_request", "payload": {"amount": 10_000_000}}).json()
    res = client.post(f"{P}/actions/{a['id']}/approve").json()["result"]
    total = api_db.get(m.PlannedOrder, res["order_id"]).total
    assert f"BDT {total:,.0f}" in res["share_text_en"]


_ROUTES = """
import json
from app.main import app

def walk(routes):
    for r in routes:
        if type(r).__name__ == "_IncludedRouter":
            yield from walk(r.effective_candidates())
        elif hasattr(r, "path"):
            yield r.path

print(json.dumps(sorted(set(walk(app.routes)))))
"""


def _paths(dev_mode: str) -> list[str]:
    env = {**os.environ, "DEV_MODE": dev_mode, "REGISTRY_KEY": "x" * 40, "TEST_DATABASE_URL": "",
           "DATABASE_URL": "sqlite://"}
    out = subprocess.run([sys.executable, "-c", _ROUTES], cwd=BACKEND, env=env, capture_output=True, text=True,
                         timeout=120, check=True)
    return json.loads(out.stdout.strip().splitlines()[-1])


def test_simulated_lenders_and_demo_controls_arent_mounted_in_production():
    def demo_only(paths):
        return [p for p in paths if p.startswith(("/api/v1/dev/", "/api/v1/lenders"))
                or p.startswith("/api/v1/pharmacies/{pid}/consents")]

    assert demo_only(_paths("false")) == []
    on = demo_only(_paths("true"))
    assert "/api/v1/lenders" in on and "/api/v1/dev/reset" in on and "/api/v1/pharmacies/{pid}/consents" in on
