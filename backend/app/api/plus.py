"""LaMP Plus for the signed-in owner (build plan 2.2, 3.3; task A3.2), through the Applink
facade. Mounted on the owner router, so {pid} is the caller's own shop.

    GET  /pharmacies/{pid}/plus                                  -> PlusOut
    POST /pharmacies/{pid}/plus/subscribe {consent: {price_text, wording_version}} -> 202 PlusOut
    POST /pharmacies/{pid}/plus/otp       {otp}                  -> PlusOut
    POST /pharmacies/{pid}/plus/cancel                           -> PlusOut

The consent's words must be the current ones (`legal.PLUS_WORDING`, `PRICE_PLUS_TEXT`), or
422 `invalid`. Wrong and expired codes answer as at sign-in. Plus opens in the token at the
next refresh.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.applink import services
from app.db.models import Owner, Pharmacy
from app.db.session import get_db
from app.schemas.product import PlusOtpIn, PlusOut, PlusSubscribeIn

from .deps import Caller, require_owner
from .problems import ERRORS

router = APIRouter(responses=ERRORS)
P = "/pharmacies/{pid}/plus"


def _who(db: Session, caller: Caller) -> tuple[Owner, Pharmacy]:
    return db.get(Owner, caller.owner_id), db.get(Pharmacy, caller.pharmacy_id)


@router.get(P, response_model=PlusOut)
def status(pid: str, caller: Caller = Depends(require_owner), db: Session = Depends(get_db)):
    return services.plus_view(db, caller.owner_id)


@router.post(f"{P}/subscribe", response_model=PlusOut, status_code=202)
def subscribe(pid: str, body: PlusSubscribeIn, caller: Caller = Depends(require_owner),
              db: Session = Depends(get_db)):
    """The owner agreed to "LaMP Plus, BDT 50 a month + VAT": Banglalink texts a code from the
    Plus app (OTP_SENT). Already on, or waiting for Banglalink: nothing is sent."""
    owner, shop = _who(db, caller)
    out = services.start_plus(db, owner, shop, body.consent.price_text, body.consent.wording_version)
    db.commit()
    return out


@router.post(f"{P}/otp", response_model=PlusOut)
def code(pid: str, body: PlusOtpIn, caller: Caller = Depends(require_owner), db: Session = Depends(get_db)):
    owner, shop = _who(db, caller)
    out = services.submit_plus_otp(db, owner, shop, body.otp)
    db.commit()
    return out


@router.post(f"{P}/cancel", response_model=PlusOut)
def cancel(pid: str, caller: Caller = Depends(require_owner), db: Session = Depends(get_db)):
    owner, shop = _who(db, caller)
    out = services.stop_plus(db, owner, shop)
    db.commit()
    return out
