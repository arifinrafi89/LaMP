"""The credit record's BDT 10 purchase (build plan 2.2, 3.7; task A3.1), through the Applink
facade. Mounted on the owner router, so {pid} is the caller's own shop; another shop's
charge id is 404.

    POST /pharmacies/{pid}/credit-record/purchases                 Idempotency-Key -> 201 ChargeOut
    POST /pharmacies/{pid}/credit-record/purchases/{charge_id}/otp {otp}           -> ChargeOut
    GET  /pharmacies/{pid}/credit-record/purchases/{charge_id}                     -> ChargeOut

The app polls the GET every 3 seconds for up to 2 minutes once the code is in. The preview,
the PDF and the shares come with I3.2.
"""
from fastapi import APIRouter, Depends, Header
from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session

from app.applink import services
from app.db.session import get_db
from app.schemas.product import ChargeOtpIn, ChargeOut

from . import idempotency
from .deps import Caller, require_owner
from .problems import ERRORS

router = APIRouter(responses=ERRORS)
C = "/pharmacies/{pid}/credit-record/purchases"


@router.post(C, response_model=ChargeOut, status_code=201)
def buy(pid: str, idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
        caller: Caller = Depends(require_owner), db: Session = Depends(get_db)):
    """Start the BDT 10 charge on the owner's mobile balance: Banglalink texts them a code
    (OTP_SENT), or the reason it failed. A purchase under way is answered again."""
    key = idempotency.checked(idempotency_key)
    req_hash = idempotency.request_hash("credit-record-purchase")
    if (again := idempotency.replay(db, pid, key, "credit-record-purchase", req_hash)) is not None:
        return again
    out = services.start_credit_record_charge(db, pid, caller.owner_id)
    idempotency.remember(db, pid, key, "credit-record-purchase", req_hash, 201, jsonable_encoder(out))
    db.commit()
    return out


@router.post(f"{C}/{{charge_id}}/otp", response_model=ChargeOut)
def code(pid: str, charge_id: str, body: ChargeOtpIn, db: Session = Depends(get_db)):
    """The code Banglalink texted the owner. A wrong one leaves `attempts_left`; the 3rd ends it."""
    out = services.submit_charge_otp(db, pid, charge_id, body.otp)
    db.commit()
    return out


@router.get(f"{C}/{{charge_id}}", response_model=ChargeOut)
def status(pid: str, charge_id: str, db: Session = Depends(get_db)):
    out = services.get_charge(db, pid, charge_id)
    db.commit()  # a code older than 10 minutes has just expired
    return out
