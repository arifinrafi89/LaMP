"""The credit record (build plan 2.2, 3.7; tasks A3.1 and I3.2). Mounted on the owner router,
so {pid} is the caller's own shop; another shop's charge or share id is 404.

    GET    /pharmacies/{pid}/credit-record                     -> CreditRecordOut (the free preview)
    POST   /pharmacies/{pid}/credit-record/purchases           Idempotency-Key -> 201 ChargeOut
    POST   /pharmacies/{pid}/credit-record/purchases/{id}/otp  {otp}           -> ChargeOut
    GET    /pharmacies/{pid}/credit-record/purchases/{id}                      -> ChargeOut
    GET    /pharmacies/{pid}/credit-record/pdf                 the PDF, once PAID
    POST   /pharmacies/{pid}/credit-record/shares              {lender_name, expires_in_days} -> 201
    DELETE /pharmacies/{pid}/credit-record/shares/{share_id}   -> 204

The app polls the purchase's GET every 3 seconds for up to 2 minutes once the code is in.
The PDF and the shares answer 409 `not_purchased` until the BDT 10 is PAID. The lender's
page, `/r/{token}`, is in `lender_page.py`.
"""
from fastapi import APIRouter, Depends, Header, Request, Response
from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session

from app.applink import services
from app.config import settings
from app.db.session import get_db
from app.engines import credit_record
from app.schemas.product import ChargeOtpIn, ChargeOut, CreditRecordOut, CreditShareOut, ShareIn

from . import idempotency
from .deps import Caller, require_owner
from .problems import ERRORS, ApiProblem

router = APIRouter(responses=ERRORS)
R = "/pharmacies/{pid}/credit-record"
C = f"{R}/purchases"


def base_url(request: Request) -> str:
    """Where lenders open links: PUBLIC_URL, else the address this request came in on."""
    return settings.public_url or str(request.base_url)


def _paid_charge(db: Session, pid: str) -> str:
    charge_id = services.paid_credit_charge(db, pid)
    if charge_id is None:
        raise ApiProblem(409, "not_purchased", "Buy the credit record first (BDT 10).")
    return charge_id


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


@router.get(R, response_model=CreditRecordOut)
def preview(pid: str, request: Request, db: Session = Depends(get_db)):
    """How the shop has paid its suppliers over the last 3 months, free; once bought, the
    open link to a lender (at most one)."""
    out = credit_record.preview(db, pid)
    purchased = services.credit_record_paid(db, pid)
    shares = credit_record.active_shares(db, pid, base_url(request)) if purchased else []
    return {**out, "purchased": purchased, "shares": shares}


@router.get(f"{R}/pdf", response_class=Response,
            responses={200: {"content": {"application/pdf": {}}, "description": "The credit record's PDF"}})
def pdf(pid: str, db: Session = Depends(get_db)):
    data = credit_record.pdf(db, pid, _paid_charge(db, pid))
    db.commit()  # the PDF is drawn here if on_paid couldn't
    return Response(data, media_type="application/pdf", headers={
        "Content-Disposition": 'attachment; filename="lamp-credit-record.pdf"', "Cache-Control": "no-store"})


@router.post(f"{R}/shares", response_model=CreditShareOut, status_code=201)
def share(pid: str, body: ShareIn, request: Request, db: Session = Depends(get_db)):
    """A link for one lender, open for `expires_in_days`. 409 `share_active` while another is open."""
    out = credit_record.share(db, pid, _paid_charge(db, pid), body.lender_name, body.expires_in_days,
                              base_url(request))
    db.commit()
    return out


@router.delete(f"{R}/shares/{{share_id}}", status_code=204)
def revoke(pid: str, share_id: str, db: Session = Depends(get_db)):
    credit_record.revoke(db, pid, share_id)
    db.commit()
    return Response(status_code=204)
