"""Customers (build plan 2.2 "Customers", 3.4; task I2.2): the owner's list with each card's
join text, adding a card, a sale, a payment, and the plan set with the family at the counter.

Mounted on the owner router in routes.py, so {pid} is already the caller's own shop; a card
code of another shop is 404. Amounts only: there is no name field. The family's SMS (the
counter route, stopping, "Remind" and the receipt after a payment) goes through the Applink
facade (app/applink/services.py, A2.2): nothing here touches Applink itself.
"""
import uuid


from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.applink import services
from app.db.session import get_db
from app.engines import get_pharmacy, patients
from app.schemas import PatientCardOut
from app.schemas.product import (CustomerBalance, CustomerCreate, CustomerCreated, CustomerMoneyIn, CustomerPhoneIn,
                                 CustomerPlanIn, CustomerRow, SmsStatusOut)

from . import idempotency
from .problems import ERRORS

router = APIRouter(responses=ERRORS)
C = "/pharmacies/{pid}/customers"


@router.get(C, response_model=list[CustomerRow])
def list_customers(pid: str, db: Session = Depends(get_db)):
    """Every customer card, oldest debt first, with its SMS status, join text and trust."""
    return patients.rows_for_owner(db, pid)


@router.post(C, response_model=CustomerCreated, status_code=201)
def add_customer(pid: str, body: CustomerCreate, idempotency_key: str | None = idempotency.header(),
                 db: Session = Depends(get_db)):
    """A new card, `{amount, since}` → its code, label and the text the family sends to join."""
    def work():
        d = patients.new_card(db, get_pharmacy(db, pid), body.amount, body.since)
        return CustomerCreated(code=d.code, label=d.label, join=patients.join_text(d.code))

    out = idempotency.once(db, pid, idempotency_key, "customers", body, work)
    db.commit()
    return out


@router.post(f"{C}/{{code}}/sales", response_model=CustomerBalance, status_code=201)
def add_sale(pid: str, code: str, body: CustomerMoneyIn, idempotency_key: str | None = idempotency.header(),
             db: Session = Depends(get_db)):
    out = idempotency.once(db, pid, idempotency_key, f"customers/{code}/sales", body,
                           lambda: patients.record(db, pid, code, "sale", body.amount, body.on, None))
    db.commit()
    return out


@router.post(f"{C}/{{code}}/payments", response_model=CustomerBalance, status_code=201)
def add_payment(pid: str, code: str, body: CustomerMoneyIn, idempotency_key: str | None = idempotency.header(),
                db: Session = Depends(get_db)):
    def work():
        out = patients.record(db, pid, code, "payment", body.amount, body.on, body.method or "cash")
        services.send_payment_receipt(db, pid, code, body.amount, out.amount, body.on, ref=uuid.uuid4().hex)
        return out

    out = idempotency.once(db, pid, idempotency_key, f"customers/{code}/payments", body, work)
    db.commit()
    return out


@router.put(f"{C}/{{code}}/plan", response_model=PatientCardOut)
def set_plan(pid: str, code: str, body: CustomerPlanIn, db: Session = Depends(get_db)):
    """The owner sets the plan with the family at the counter: the same engine as the card."""
    d = patients.shop_card(db, pid, code)
    out = patients.set_plan(db, d.code, body.parts, body.first_on, by="owner")
    db.commit()
    return out


@router.post(f"{C}/{{code}}/phone", response_model=SmsStatusOut, status_code=202)
def add_phone(pid: str, code: str, body: CustomerPhoneIn, db: Session = Depends(get_db)):
    """The counter route (plan 3.4 route 2): the owner types the family's number after reading
    the consent aloud. 403 `join_by_text` while Applink masks numbers, which is today."""
    status = services.start_family_opt_in(db, pid, code, body.phone, body.language, body.consent.wording_version)
    db.commit()
    return SmsStatusOut(sms_status=status)


@router.delete(f"{C}/{{code}}/phone", response_model=SmsStatusOut)
def stop_phone(pid: str, code: str, db: Session = Depends(get_db)):
    """The owner's "Stop SMS" for this card, whichever way the family joined."""
    status = services.stop_family_sms(db, pid, code)
    db.commit()
    return SmsStatusOut(sms_status=status)


@router.post(f"{C}/{{code}}/remind", response_model=SmsStatusOut, status_code=202)
def remind(pid: str, code: str, db: Session = Depends(get_db)):
    """The owner's "Remind": the next plan part, at most once a day (429 after that); at 08:00
    if it's night. 409 if the family doesn't get SMS or has no plan."""
    status = services.send_reminder_now(db, pid, code)
    db.commit()
    return SmsStatusOut(sms_status=status)
