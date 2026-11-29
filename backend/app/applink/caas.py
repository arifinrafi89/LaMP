"""The BDT 10 credit record, charged to the owner's mobile balance through CaaS (build plan 3.7;
task A3.1). The core calls this through services.py.

    CREATED      -> GEN_SENT       the debit call starts (externalTrxId saved and committed first)
    GEN_SENT     -> OTP_SENT       P1003 or S1000: Banglalink texts the owner a code
                 -> FAILED         E1326 (not enough balance), E1308, E1317, or any other refusal
                 -> UNKNOWN        no answer: never a second debit; the notification decides
    OTP_SENT     -> VERIFYING      the owner typed the code
                 -> EXPIRED        10 minutes passed, or E1851 (nothing was charged)
    VERIFYING    -> OTP_SENT       E1850, a wrong code: up to 3 tries on the same reference
                 -> EXPIRED        the 3rd wrong code
                 -> AWAIT_RESULT   S1000: the charging notification settles it
                 -> FAILED         E1326, E1308
    AWAIT_RESULT, UNKNOWN          only the notification decides: PAID if S1000 and paidAmount
                                   >= the amount; PARTIAL if less was paid (team review); FAILED
                                   otherwise. No notification in 30 minutes: the team is alerted.
    PAID                           on_paid(): the record and its PDF are made, the owner is told

A new purchase starts only after FAILED or EXPIRED (no money moved); while one is under way
the same charge is answered again. The app sees six states (`public_status`).
"""
import logging
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.problems import ApiProblem
from app.applink import callbacks, sms
from app.applink.config import get_settings
from app.applink.models import Charge, ChargeEvent
from app.auth import crypto
from app.db.models import Owner, Pharmacy
from app.engines import credit_record, logbus
from app.jobs.registry import job

log = logging.getLogger("lamp.applink.caas")

PRODUCT = "credit_record"
CORRELATOR = "caas.correlator"   # the seal's purpose
OTP_LIFETIME = timedelta(minutes=10)
MAX_OTP_TRIES = 3
ALERT_AFTER = timedelta(minutes=30)
DEMO_PAYER = "01999990030"       # the demo shop's owner has no number: the mock's happy path
_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
FAILS_ON_DEBIT = {"E1326", "E1308", "E1317"}
OPEN = {"CREATED", "GEN_SENT", "OTP_SENT", "VERIFYING", "AWAIT_RESULT", "UNKNOWN", "PARTIAL"}
_PUBLIC = {"OTP_SENT": "OTP_SENT", "VERIFYING": "VERIFYING", "AWAIT_RESULT": "VERIFYING", "PAID": "PAID",
           "FAILED": "FAILED", "EXPIRED": "EXPIRED"}
_REASONS = {"E1326": "not_enough_balance", "E1308": "charge_refused", "E1317": "not_allowed",
            "E1343": "not_on_test_list"}


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def public_status(c: Charge) -> str:
    return _PUBLIC.get(c.status, "UNKNOWN")


def attempts_left(c: Charge) -> int | None:
    return max(0, MAX_OTP_TRIES - (c.otp_attempts or 0)) if c.status == "OTP_SENT" else None


def view(c: Charge) -> dict:
    return {"charge_id": c.id, "status": public_status(c), "amount": float(c.amount),
            "attempts_left": attempts_left(c), "reason": c.reason if c.status == "FAILED" else None}


def _move(db: Session, c: Charge, to: str, code: str | None = None, reason: str | None = None) -> None:
    db.add(ChargeEvent(charge_id=c.id, from_status=c.status, to_status=to, code=code, at=_now()))
    c.status, c.updated_at = to, _now()
    if code is not None:
        c.last_code = code
    if reason is not None:
        c.reason = reason
    db.flush()


def _payer(db: Session, shop: Pharmacy, owner: Owner) -> str:
    if owner.subscriber_ref:
        return owner.subscriber_ref
    if shop.kind == "demo":
        return sms.client("demo").address("core", DEMO_PAYER)
    raise ApiProblem(409, "charge_failed", "Sign in again with your Banglalink number to buy the credit record.")


def _trx_id(now: datetime) -> str:
    return f"LMP-{now:%Y%m%d}-" + "".join(secrets.choice(_ALPHABET) for _ in range(6))


def latest(db: Session, pid: str) -> Charge | None:
    return db.scalar(select(Charge).where(Charge.pharmacy_id == pid, Charge.product == PRODUCT)
                     .order_by(Charge.created_at.desc(), Charge.id.desc()))


def _expire_if_stale(db: Session, c: Charge, now: datetime) -> None:
    if c.status == "OTP_SENT" and c.otp_sent_at and now - c.otp_sent_at > OTP_LIFETIME:
        _move(db, c, "EXPIRED", reason="code_expired")
    elif c.status in ("AWAIT_RESULT", "UNKNOWN") and c.alerted_at is None and now - c.updated_at > ALERT_AFTER:
        c.alerted_at = now
        log.error("charge %s has had no charging notification for 30 minutes (status %s): check it", c.id, c.status)
        logbus.log("T0", "CAAS", "charge_unsettled", db, pharmacy=c.pharmacy_id, charge=c.id, status=c.status)


def start(db: Session, pid: str, owner_id: str) -> Charge:
    """A new BDT 10 purchase, or the one already under way. 409 once the record is bought."""
    now = _now()
    last = latest(db, pid)
    if last is not None:
        _expire_if_stale(db, last, now)
        if last.status == "PAID":
            raise ApiProblem(409, "invalid", "You've already bought this shop's credit record.")
        if last.status in OPEN:
            return last
    shop, owner = db.get(Pharmacy, pid), db.get(Owner, owner_id)
    payer = _payer(db, shop, owner)
    c = Charge(id=f"chg-{secrets.token_hex(8)}", pharmacy_id=pid, owner_id=owner_id, product=PRODUCT,
               amount=get_settings().price_credit_record, external_trx_id=_trx_id(now), status="CREATED",
               otp_attempts=0, created_at=now, updated_at=now)
    db.add(c)
    db.flush()
    logbus.log("T1", "CAAS", "charge_started", db, pharmacy=pid, charge=c.id, amount=float(c.amount))
    db.commit()  # the externalTrxId is saved before the first call (plan 3.7)
    _move(db, c, "GEN_SENT")
    client = sms.client(shop.kind, payer)
    reply = client.caas_debit("core", c.external_trx_id, payer)
    if reply.timed_out or reply.status_code is None:
        _move(db, c, "UNKNOWN", code=None)
    elif reply.status_code in ("P1003", "S1000"):
        c.request_correlator_enc = crypto.seal(str(reply.get("requestCorrelator") or ""), purpose=CORRELATOR)
        c.internal_trx_id = reply.get("internalTrxId")
        c.otp_sent_at = _now()
        _move(db, c, "OTP_SENT", code=reply.status_code)
    else:
        _move(db, c, "FAILED", code=reply.status_code, reason=_REASONS.get(reply.status_code, "charge_refused"))
        logbus.log("T1", "CAAS", "charge_failed", db, pharmacy=pid, charge=c.id, code=reply.status_code)
    callbacks.deliver_mock(db, client)
    return c


def mine(db: Session, pid: str, charge_id: str) -> Charge:
    c = db.get(Charge, charge_id)
    if c is None or c.pharmacy_id != pid:
        raise ApiProblem(404, "not_found", "Not found.")
    return c


def get(db: Session, pid: str, charge_id: str) -> Charge:
    c = mine(db, pid, charge_id)
    _expire_if_stale(db, c, _now())
    return c


def submit_otp(db: Session, pid: str, charge_id: str, otp: str) -> Charge:
    c = mine(db, pid, charge_id)
    now = _now()
    _expire_if_stale(db, c, now)
    if c.status != "OTP_SENT":
        return c  # nothing to verify any more: the app shows where it stands
    code = otp.strip()
    if not code.isdigit() or not 4 <= len(code) <= 8:
        return _wrong(db, c, None)  # counts as wrong without asking Applink
    _move(db, c, "VERIFYING")
    shop, owner = db.get(Pharmacy, pid), db.get(Owner, c.owner_id)
    payer = _payer(db, shop, owner)
    client = sms.client(shop.kind, payer)
    reply = client.caas_verify("core", crypto.unseal(c.request_correlator_enc, purpose=CORRELATOR), code, payer)
    if reply.timed_out or reply.status_code is None:
        _move(db, c, "UNKNOWN")  # the code may have gone through: the notification decides
    elif reply.status_code == "S1000":
        _move(db, c, "AWAIT_RESULT", code="S1000")
    elif reply.status_code == "E1850":
        _wrong(db, c, "E1850")  # back to OTP_SENT, on the same reference
    elif reply.status_code == "E1851":
        _move(db, c, "EXPIRED", code="E1851", reason="code_expired")
    else:
        _move(db, c, "FAILED", code=reply.status_code, reason=_REASONS.get(reply.status_code, "charge_refused"))
        logbus.log("T1", "CAAS", "charge_failed", db, pharmacy=pid, charge=c.id, code=reply.status_code)
    callbacks.deliver_mock(db, client)
    return c


def _wrong(db: Session, c: Charge, code: str | None) -> Charge:
    c.otp_attempts = (c.otp_attempts or 0) + 1
    if c.otp_attempts >= MAX_OTP_TRIES:
        _move(db, c, "EXPIRED", code=code, reason="too_many_wrong_codes")
    else:
        _move(db, c, "OTP_SENT", code=code)
    return c


def _money(raw) -> Decimal | None:
    try:
        return Decimal(str(raw).strip()) if raw not in (None, "") else None
    except InvalidOperation:
        return None


def on_notification(db: Session, app: str, body: dict) -> Charge | None:
    """The charging notification: the only word on whether money moved."""
    c = db.scalar(select(Charge).where(Charge.external_trx_id == body["externalTrxId"].strip()))
    if c is None:
        log.warning("charging notification on %s for a charge we don't know", app)
        return None
    paid = _money(body.get("paidAmount")) or Decimal("0")
    c.paid_amount, c.balance_due = paid, _money(body.get("balanceDue"))
    c.internal_trx_id = c.internal_trx_id or body.get("internalTrxId")
    code = body.get("statusCode", "").strip()
    if c.status == "PAID":
        if code != "S1000":
            log.error("charge %s is PAID but a later notification says %s: check it", c.id, code)
        return c
    if code == "S1000" and paid >= c.amount:
        if c.status in ("FAILED", "EXPIRED"):
            log.error("charge %s was %s, but the notification says it was paid", c.id, c.status)
        _move(db, c, "PAID", code=code)
        on_paid(db, c)
    elif code == "S1000" and paid > 0:
        _move(db, c, "PARTIAL", code=code, reason="paid_less")
        log.error("charge %s: paid %s of %s, for the team to review", c.id, paid, c.amount)
    else:
        _move(db, c, "FAILED", code=code or None, reason=_REASONS.get(code, "charge_refused"))
        logbus.log("T1", "CAAS", "charge_failed", db, pharmacy=c.pharmacy_id, charge=c.id, code=code)
    return c


def on_paid(db: Session, c: Charge) -> None:
    """The credit record is bought: the core makes it and its PDF, and sharing opens (I3.2)."""
    credit_record.on_paid(db, c.pharmacy_id, c.id)
    logbus.log("T1", "CAAS", "credit_record_paid", db, pharmacy=c.pharmacy_id, charge=c.id, amount=float(c.amount))
    logbus.notify("owner", "Your credit record is ready", "BDT 10 was paid from your mobile balance.",
                  link="/credit-record", db=db)


@job("applink.caas_notify", max_attempts=5)
def caas_notify(db: Session, payload: dict) -> None:
    on_notification(db, payload["app"], callbacks.opened(payload))


def sweep(db: Session, now: datetime | None = None) -> int:
    """Every few minutes (A3.3): a code nobody typed expires after 10 minutes, and a charge with
    no charging notification for 30 minutes alerts the team once, even when no app is polling.
    Returns how many charges it looked at."""
    now = now or _now()
    stuck = list(db.scalars(select(Charge).where(Charge.status.in_(("OTP_SENT", "AWAIT_RESULT", "UNKNOWN")))))
    for c in stuck:
        logbus.set_shop(db, c.pharmacy_id)
        _expire_if_stale(db, c, now)
    return len(stuck)


def is_paid(c: Charge | None) -> bool:
    return c is not None and c.status == "PAID"

