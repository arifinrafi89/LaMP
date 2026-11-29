"""Plan 9.3 item 3, the child ids: every owner route that takes an id besides the shop's is
called with A's token, A's shop and B's id (capture, action, order, card code, purchase,
share, consent, supplier). It must answer 404, or 403 where the route refuses everyone the
same way (the counter route while masking is on), with nothing of B's in the body."""
import re
from datetime import datetime, timezone

from app.applink.models import Charge
from app.auth import signin
from app.db import models as m
from app.engines import credit_record
from app.engines.lenders import grant_consent
from app.schemas import ConsentIn
from tenancy_support import A, B, B_MARKERS
from test_tenancy_routes import all_routes, built, classify

NOW = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
BODIES = {
    "sales": {"amount": 10, "on": "2026-10-16"},
    "payments": {"amount": 10, "on": "2026-10-16", "method": "cash"},
    "plan": {"parts": 2, "first_on": "2026-10-20"},
    "phone": {"phone": "01912345699", "language": "bn",
              "consent": {"agreed": True, "wording_version": "family-sms-2026-11-28"}},
    "otp": {"otp": "123456"},
    "confirm": {},
    "approve": {"pin": "2468"},
    "{sid}": {"name": "Renamed", "payment_days": 30},
}


def b_ids(db, ids: dict) -> dict:
    """One of each kind of B's child ids."""
    db.add(m.Capture(id="cap-bravo1", pharmacy_id=B, kind="invoice", status="needs_review",
                     extraction={"supplier": "Bravo X", "lines": []}, created_at=NOW))
    owner = signin.shop_owner(db, B)
    db.add(Charge(id="chg-bravo", pharmacy_id=B, owner_id=owner.id, product="credit_record", amount=10,
                  external_trx_id="LMP-BRAVO-1", status="OTP_SENT", otp_attempts=0, otp_sent_at=NOW,
                  created_at=NOW, updated_at=NOW))
    db.flush()
    share = credit_record.share(db, B, "chg-bravo", "Bravo Bank", 7, "http://testserver")
    consent = grant_consent(db, B, ConsentIn(lender_id="wallet-lender", scopes=["passport.summary"]))
    supplier = db.query(m.Supplier).filter_by(pharmacy_id=B).first()
    db.commit()
    return {"cid": "cap-bravo1", "aid": ids["action"], "oid": ids["orders"][0], "code": ids["codes"][0],
            "charge_id": "chg-bravo", "share_id": share["id"], "consent_id": str(consent.id), "sid": str(supplier.id)}


def test_as_token_with_bs_child_ids_is_404_everywhere(two_shops, tenancy_db):
    client, ids = two_shops
    theirs = b_ids(tenancy_db, ids)
    wrong, tried = [], 0
    for method, path, route in all_routes():
        names = [n for n in re.findall(r"{(\w+)}", path) if n != "pid"]
        if classify(path) != "owner" or not built(route) or not names:
            continue
        url = re.sub(r"\{(\w+)\}", lambda mt: A if mt.group(1) == "pid" else theirs[mt.group(1)], path)
        body = BODIES.get(path.rstrip("/").rsplit("/", 1)[-1], {}) if method in ("POST", "PUT", "PATCH") else None
        r = client.request(method, url, json=body)
        tried += 1
        allowed = {404} | ({403} if path.endswith("/phone") else set())
        if r.status_code not in allowed or any(mk in r.text for mk in B_MARKERS + ("Bravo",)):
            wrong.append((method, path, r.status_code, r.text[:120]))
    assert wrong == [] and tried >= 15
