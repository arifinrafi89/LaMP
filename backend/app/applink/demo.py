"""The demo shop's drawn phone (build plan 5.7, 2.2; task A2.3). Demo and team-test shops only;
any other shop's owner gets 404.

    POST /api/v1/demo/sms         {text} -> {replies}: as if the drawn phone texted 21213
    GET  /api/v1/demo/sms/thread  every message to and from the drawn phone, oldest first
    POST /api/v1/demo/reset       the drawn phone starts again: no link, no thread, no limits

A text runs the real SMS command code (family/join.handle_text) for the drawn phone's
address, then the jobs it started (Banglalink's REGISTERED, the card SMS) run at once, so
the replies come back in the same answer. What the owner does in the app (a plan, a
receipt, a reminder) reaches the thread the same way any family's SMS would. The drawn
phone's number is made up and always goes to the mock (sms.client), even in production.

The reset clears only the drawn phone. Re-seeding the shop's own figures next to real
shops is the nightly demo reseed (A3.3).
"""
import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import Caller, not_found, require_any_owner
from app.applink import sms
from app.applink.family import join
from app.applink.models import (ApplinkConsent, DemoSms, FamilyContact, SmsInbound, SmsMessage, Subscriber,
                                SubscriptionEvent)
from app.db.models import Pharmacy
from app.db.session import get_db
from app.jobs import runner
from app.schemas.product import DemoMessage, DemoReply, DemoSmsIn, DemoSmsOut, DemoThreadOut

DEMO_SHOP_KINDS = frozenset({"demo", "team_test"})

router = APIRouter(prefix="/demo", tags=["demo"])


def demo_shop(caller: Caller = Depends(require_any_owner), db: Session = Depends(get_db)) -> Pharmacy:
    ph = db.get(Pharmacy, caller.pharmacy_id) if caller.pharmacy_id else None
    if ph is None or ph.deleted_at is not None or (ph.kind or "real") not in DEMO_SHOP_KINDS:
        raise not_found()
    return ph


def _thread(db: Session, pid: str):
    return select(DemoSms).where(or_(DemoSms.pharmacy_id == pid, DemoSms.pharmacy_id.is_(None)))


@router.post("/sms", response_model=DemoSmsOut)
def text_21213(body: DemoSmsIn, shop: Pharmacy = Depends(demo_shop), db: Session = Depends(get_db)):
    now = sms.utcnow()
    last = db.scalar(select(func.max(DemoSms.id))) or 0
    db.add(DemoSms(pharmacy_id=shop.id, direction="in", text=body.text.strip(), at=now))
    join.handle_text(db, "core", {"version": "1.0", "requestId": f"DEMO{uuid.uuid4().hex[:20].upper()}",
                                  "sourceAddress": sms.demo_address(), "message": body.text, "encoding": "0"}, now)
    db.commit()
    # The jobs this text started (REGISTERED, then the card SMS it queues), now rather than at
    # the loop's next pass. A few passes at most: each one can queue the next step.
    factory = sessionmaker(bind=db.get_bind(), expire_on_commit=False)
    for _ in range(5):
        if not runner.run_due(factory, now, kinds=("applink.", "family.")):
            break
    db.expire_all()
    out = db.scalars(_thread(db, shop.id).where(DemoSms.id > last, DemoSms.direction == "out").order_by(DemoSms.id))
    return DemoSmsOut(replies=[DemoReply(text=m.text) for m in out])


@router.get("/sms/thread", response_model=DemoThreadOut)
def thread(shop: Pharmacy = Depends(demo_shop), db: Session = Depends(get_db)):
    rows = db.scalars(_thread(db, shop.id).order_by(DemoSms.id))
    return DemoThreadOut(messages=[DemoMessage(direction=m.direction, text=m.text, at=m.at) for m in rows])


@router.post("/reset", status_code=204, response_class=Response)
def reset(shop: Pharmacy = Depends(demo_shop), db: Session = Depends(get_db)) -> Response:
    reset_phone(db, shop.id)
    db.commit()
    return Response(status_code=204)


def reset_phone(db: Session, pid: str) -> None:
    """Forget the drawn phone in this shop: its cards' links and consents, its SMS rows and
    limits, its thread; and its subscription, once no other shop's card uses it."""
    address = sms.demo_address()
    ref_hash = sms.hash_of(address)
    contacts = list(db.scalars(select(FamilyContact).where(FamilyContact.pharmacy_id == pid,
                                                           FamilyContact.ref_hash == ref_hash)))
    ids = [c.id for c in contacts]
    consents = [c.consent_id for c in contacts if c.consent_id]
    db.execute(delete(SmsMessage).where(or_(SmsMessage.recipient_hash == ref_hash, SmsMessage.contact_id.in_(ids))))
    db.execute(delete(FamilyContact).where(FamilyContact.id.in_(ids)))
    if consents:
        db.execute(delete(ApplinkConsent).where(ApplinkConsent.id.in_(consents)))
    db.execute(delete(SmsInbound).where(SmsInbound.source_hash == ref_hash))
    db.execute(delete(DemoSms).where(or_(DemoSms.pharmacy_id == pid, DemoSms.pharmacy_id.is_(None))))
    if db.scalar(select(FamilyContact.id).where(FamilyContact.ref_hash == ref_hash).limit(1)) is None:
        db.execute(delete(SubscriptionEvent).where(SubscriptionEvent.subscriber_ref == address))
        db.execute(delete(Subscriber).where(Subscriber.subscriber_ref == address))
    db.flush()
