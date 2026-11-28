"""Safe retries on the money POSTs (build plan 2.1 "Safe retries"): the app sends an
Idempotency-Key, and a retry with the same key and body records nothing twice and gets the
first answer; the same key with a different body, or on another route, is 422."""
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app.db import models as m
from app.db.seed import SEED_AS_OF

P = "/api/v1/pharmacies/green-life"
TODAY = SEED_AS_OF.isoformat()
INVOICE = 45  # unpaid in the seed


def k(n: int) -> dict:
    return {"Idempotency-Key": f"5f0c2b9e-0000-4000-8000-{n:012d}"}


def rows(api_db, model, *where) -> int:
    api_db.expire_all()
    return api_db.scalar(select(func.count()).select_from(model).where(*where)) or 0


def a_card(api_db) -> m.PatientDue:
    return api_db.scalar(select(m.PatientDue).where(m.PatientDue.pharmacy_id == "green-life",
                                                    m.PatientDue.amount > 500).order_by(m.PatientDue.id))


# (path, body, the table that must get exactly one row)
CASES = [
    ("/payments", {"invoice_id": INVOICE, "amount": 1000, "paid_on": TODAY, "method": "cash"}, m.Payment),
    ("/suppliers", {"name": "Retry Pharma"}, m.Supplier),
    ("/expenses", [{"category": "Retry rent", "amount": 1000, "day_of_month": 3}], m.ExpenseSchedule),
    ("/stock-batches", [{"product": "Retrycin", "batch_no": "RT-1", "expiry_date": "2027-06-30", "qty": 5,
                         "unit_cost": 2, "supplier_id": 1}], m.StockBatch),
    ("/customers", {"amount": 700, "since": TODAY}, m.PatientDue),
]


@pytest.mark.parametrize("path,body,table", CASES, ids=[c[0] for c in CASES])
def test_a_retry_records_nothing_twice(client, api_db, path, body, table):
    before = rows(api_db, table)
    first = client.post(P + path, json=body, headers=k(1))
    assert first.status_code == 201, first.text
    again = client.post(P + path, json=body, headers=k(1))
    assert again.status_code == 201 and again.json() == first.json()
    assert rows(api_db, table) == before + 1
    assert client.post(P + path, json=body).status_code == 201  # no key: a second, deliberate entry
    assert rows(api_db, table) == before + 2


def test_a_customers_payment_is_taken_off_once(client, api_db):
    d = a_card(api_db)
    body = {"amount": 200, "on": TODAY}
    first = client.post(f"{P}/customers/{d.code}/payments", json=body, headers=k(2)).json()
    again = client.post(f"{P}/customers/{d.code}/payments", json=body, headers=k(2)).json()
    assert first == again and first["amount"] == round(d.amount - 200, 2)
    assert rows(api_db, m.PatientLedger, m.PatientLedger.code == d.code, m.PatientLedger.kind == "payment") == 1


def test_a_customers_sale_is_added_once(client, api_db):
    d = a_card(api_db)
    for _ in range(3):
        r = client.post(f"{P}/customers/{d.code}/sales", json={"amount": 50, "on": TODAY}, headers=k(3))
    assert r.json()["amount"] == round(d.amount + 50, 2)


def test_a_sales_day_and_the_opening_are_kept_once(client, api_db):
    day = {"date": (SEED_AS_OF - timedelta(days=1)).isoformat(), "cash_sales": 5000, "credit_sales": 0,
           "dues_collected": 0, "expenses": 0}
    for _ in range(2):
        assert client.post(f"{P}/sales-days", json=day, headers=k(4)).status_code == 201
        assert client.post(f"{P}/opening", json={"cash_on_hand": 9000, "as_of": TODAY}, headers=k(5)).status_code == 200


def test_the_same_key_with_another_body_or_route_is_422(client, api_db):
    d = a_card(api_db)
    assert client.post(f"{P}/customers/{d.code}/sales", json={"amount": 50, "on": TODAY}, headers=k(6)).status_code == 201
    r = client.post(f"{P}/customers/{d.code}/sales", json={"amount": 60, "on": TODAY}, headers=k(6))
    assert r.status_code == 422 and r.json()["code"] == "invalid"
    assert client.post(f"{P}/customers/{d.code}/payments", json={"amount": 50, "on": TODAY},
                       headers=k(6)).status_code == 422
    assert client.post(f"{P}/suppliers", json={"name": "Other"}, headers=k(6)).status_code == 422


def test_a_refused_entry_isnt_remembered(client, api_db):
    d = a_card(api_db)
    too_much = {"amount": d.amount + 1, "on": TODAY}
    assert client.post(f"{P}/customers/{d.code}/payments", json=too_much, headers=k(7)).status_code == 422
    assert rows(api_db, m.IdempotencyKey) == 0  # a refusal is not an answer to replay: the fixed entry goes through
    ok = {"amount": 10, "on": TODAY}
    assert client.post(f"{P}/customers/{d.code}/payments", json=ok, headers=k(7)).status_code == 201


def test_confirming_a_photo_again_with_its_key_gets_the_first_answer(client):
    from pathlib import Path

    photo = (Path(__file__).resolve().parents[2] / "seed" / "images" / "invoice_supplier_f.jpg").read_bytes()
    cap = client.post(f"{P}/captures", files={"file": ("b.jpg", photo, "image/jpeg")}, data={"kind": "invoice"}).json()
    first = client.post(f"{P}/captures/{cap['id']}/confirm", json={}, headers=k(8))
    again = client.post(f"{P}/captures/{cap['id']}/confirm", json={}, headers=k(8))
    assert first.status_code == again.status_code == 200 and first.json() == again.json()
    assert client.post(f"{P}/captures/{cap['id']}/confirm", json={}).status_code == 409  # without the key, as before
