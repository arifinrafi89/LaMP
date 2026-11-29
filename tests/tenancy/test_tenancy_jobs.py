"""Plan 9.3 item 6, callbacks and jobs: a family's text with B's card code links only B's card
and writes nothing of A's; the 8 AM job sends each owner only their own shop's figures."""
from datetime import date, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.applink import daily
from app.applink.client import factory as client_factory
from app.applink.config import get_settings
from app.applink.family import join
from app.applink.models import FamilyContact
from app.auth import signin
from app.db import models as m
from app.jobs import runner
from tenancy_support import A, B


@pytest.fixture
def mock_mode(monkeypatch):
    monkeypatch.setenv("APPLINK_MODE", "mock")
    get_settings.cache_clear()
    client_factory.reset()
    yield client_factory.client_for("demo")
    get_settings.cache_clear()
    client_factory.reset()


def run(db):
    db.commit()
    factory = sessionmaker(bind=db.get_bind(), expire_on_commit=False)
    while runner.run_due(factory, datetime(2100, 1, 1)):
        pass
    db.expire_all()


def test_a_text_with_bs_code_links_only_bs_card(two_shops, tenancy_db, mock_mode):
    _, ids = two_shops
    code = ids["codes"][0]
    body = mock_mode.incoming_sms("core", "01912345690", "LAMP " + code.replace("-", ""))
    join.handle_text(tenancy_db, "core", body)
    run(tenancy_db)
    rows = tenancy_db.scalars(select(FamilyContact)).all()
    assert [(c.pharmacy_id, c.card_code) for c in rows] == [(B, code)]
    a_codes = {d.code for d in tenancy_db.query(m.PatientDue).filter_by(pharmacy_id=A)}
    assert not a_codes & {c.card_code for c in rows}


def test_the_8am_sms_goes_to_each_owner_with_their_own_figures(two_shops, tenancy_db, mock_mode):
    refs = {}
    for pid, number in ((A, "01912345691"), (B, "01912345692")):
        ph = tenancy_db.get(m.Pharmacy, pid)
        ph.kind, ph.settings = "real", {k: v for k, v in (ph.settings or {}).items() if k != "as_of_date"}
        owner = signin.shop_owner(tenancy_db, pid)
        owner.subscriber_ref = refs[pid] = mock_mode.address("core", number)
    tenancy_db.commit()
    on = date(2026, 12, 1)
    daily.morning(tenancy_db, {"on": on.isoformat()})
    run(tenancy_db)
    # the mock keeps only an address's last 4 characters in what it logs
    sent = {body["destinationAddresses"][0][-4:]: body["message"] for _, path, body in mock_mode.sent
            if path == "/sms/send"}
    assert set(sent) == {refs[A][-4:], refs[B][-4:]}
    from app.applink import sms
    from app.applink.models import SmsMessage
    from app.engines import brief

    rows = tenancy_db.scalars(select(SmsMessage).where(SmsMessage.template == "brief")).all()
    assert {(r.pharmacy_id, r.recipient_hash) for r in rows} == {(A, sms.hash_of(refs[A])), (B, sms.hash_of(refs[B]))}
    for pid in (A, B):
        cash = brief.daily_brief(tenancy_db, pid, on).cash_now
        assert f"{cash:,.0f}" in sent[refs[pid][-4:]]
    assert sent[refs[A][-4:]] != sent[refs[B][-4:]]  # B has 1,111 more cash
