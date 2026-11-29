"""The Applink facade the core calls (build plan 1.4 A; tasks A2.2, A2.3, A3.1, A3.2).

Core code (engines, routes) talks to Applink only through here: no client, no table of
ours, no Applink rule leaks out. Built so far:

    family_join_text(code)                     -> JoinText  {text: "LAMP GL7KQM4XPA", to: "21213"}
    family_join_routes()                       -> set of "text" | "counter" (FAMILY_JOIN_ROUTES)
    family_sms_statuses(db, pid, codes)        -> {code: NONE | PENDING | ON | STOPPED | FAILED}
    start_family_opt_in(db, pid, code, phone, language, wording_version) -> SmsStatus
                                                  the counter route (plan 3.4 route 2): only
                                                  while masking is off; 403 join_by_text otherwise
    stop_family_sms(db, pid, code, reason)     -> SmsStatus  the owner's "Stop SMS"
    send_reminder_now(db, pid, code)           -> SmsStatus  the owner's "Remind": the next plan
                                                  part, at most once a day, 08:00 if it's night
    send_payment_receipt(db, pid, code, amount, balance, paid_on)
                                                  queued after a payment, if the family is ON
    send_plan_sms(db, card)                       queued when the owner or the family sets the
                                                  parts (patients.set_plan), if the family is ON

    start_credit_record_charge(db, pid, owner_id) -> ChargeOut dict   the BDT 10 debit (caas.py)
    submit_charge_otp(db, pid, charge_id, otp)    -> ChargeOut dict
    get_charge(db, pid, charge_id)                -> ChargeOut dict
    credit_record_paid(db, pid)                   -> bool
    paid_credit_charge(db, pid)                   -> the PAID charge's id, or None

    plus_status(db, owner_id)                     -> NONE | OTP_SENT | PENDING | ACTIVE | BLOCKED | STOPPED
    start_plus(db, owner, shop, price_text, wording_version) -> PlusOut dict   the code on the Plus app
    submit_plus_otp(db, owner, shop, otp)         -> PlusOut dict
    stop_plus(db, owner, shop)                    -> PlusOut dict
"""
import logging
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.problems import ApiProblem
from app.applink import caas, callbacks, codes, plus, sms, tel
from app.applink.client.factory import client_for
from app.applink.config import get_settings
from app.applink.family import join
from app.applink.models import ApplinkConsent, FamilyContact, Subscriber
from app.auth import crypto
from app.auth.legal import FAMILY_WORDING
from app.db.models import Pharmacy
from app.engines import logbus, patients
from app.engines.common import as_of
from app.jobs.registry import enqueue, job
from app.schemas.product import JoinText

PHONE = "family.phone"  # the seal's purpose for a number typed at the counter


def family_join_text(code: str) -> JoinText:
    return JoinText(text="LAMP " + code.replace("-", ""), to=get_settings().sms_shortcode)


def family_join_routes() -> set[str]:
    return set(get_settings().join_routes)


def family_sms_statuses(db: Session, pid: str, codes_: list[str]) -> dict[str, str]:
    return join.statuses(db, pid, codes_)


def _live(db: Session, code: str) -> FamilyContact | None:
    c = join.latest(db, code)
    return c if c is not None and join.live(c, sms.utcnow()) else None


# --- The counter route (plan 3.4 route 2) ---------------------------------------------------------

def start_family_opt_in(db: Session, pid: str, code: str, phone: str, language: str, wording_version: str) -> str:
    """The owner types the family's number after reading the consent aloud and they agreed."""
    if "counter" not in family_join_routes():
        raise ApiProblem(403, "join_by_text", "The family joins by texting the code on their bill.")
    if wording_version != FAMILY_WORDING:
        raise ApiProblem(422, "invalid", "The consent wording has changed; read the new one to the family.")
    try:
        address = tel.to_tel(phone)
    except ValueError:
        raise ApiProblem(422, "invalid", "That doesn't look like a mobile number.") from None
    if not tel.is_banglalink(address):
        raise ApiProblem(422, "not_banglalink", "Use a Banglalink number (019 or 014).")
    d = patients.shop_card(db, pid, code)
    now = sms.utcnow()
    ref_hash = sms.hash_of(address)
    current = _live(db, d.code)
    if current is not None:
        if current.ref_hash == ref_hash:
            return current.sms_status
        raise ApiProblem(409, "invalid", "This card already gets SMS on another phone. Stop that first.")
    if len(join._contacts(db, ref_hash, now)) >= join.MAX_CARDS:
        raise ApiProblem(409, "invalid", "This phone already gets SMS for 5 cards.")
    consent = ApplinkConsent(subject="family", subject_id=d.code, purpose="family_sms", wording_version=wording_version,
                             price_text="Free", channel="counter", given_at=now)
    db.add(consent)
    db.flush()
    c = FamilyContact(pharmacy_id=pid, card_code=d.code, ref_hash=ref_hash,
                      ref_enc=crypto.seal(address, purpose=join.ADDRESS), join_route="counter",
                      phone_hash=crypto.phone_hash(address), phone_enc=crypto.seal(address, purpose=PHONE),
                      sms_status="PENDING", language=language if language in ("en", "bn") else "bn",
                      consent_id=consent.id, undeliverable_count=0, created_at=now, updated_at=now)
    db.add(c)
    db.flush()
    logbus.log("T1", "FAMILY", "family_joining", db, pharmacy=pid, customer=d.label, route="counter")
    mirror = db.scalar(select(Subscriber).where(Subscriber.app == "core", Subscriber.subscriber_ref == address))
    if mirror is not None and mirror.status in codes.ACTIVE_STATUSES:
        join.turn_on(db, c, now)
        return c.sms_status
    shop = db.get(Pharmacy, pid)
    client = client_for(shop.kind)
    reply = client.subscribe("core", address)
    callbacks.deliver_mock(db, client)
    if not reply.ok:
        c.sms_status, c.updated_at = "FAILED", now
        logbus.log("T1", "FAMILY", "family_join_failed", db, pharmacy=pid, customer=d.label,
                   code=reply.status_code or "no answer")
    return c.sms_status


def stop_family_sms(db: Session, pid: str, code: str, reason: str = "the pharmacy stopped it") -> str:
    """Stop this card's SMS. Unsubscribes the phone too, unless it still follows other cards."""
    d = patients.shop_card(db, pid, code)
    c = _live(db, d.code)
    if c is None:
        return join.statuses(db, pid, [d.code])[d.code]
    now = sms.utcnow()
    join.stop(db, c, now, reason=reason)
    if not join._contacts(db, c.ref_hash, now):
        client = sms.client(db.get(Pharmacy, pid).kind, join.address_of(c))
        client.unsubscribe("core", join.address_of(c))
        callbacks.deliver_mock(db, client)
    return "STOPPED"


# --- Reminders and receipts --------------------------------------------------------------------------

def _on(db: Session, pid: str, code: str):
    d = patients.shop_card(db, pid, code)
    c = _live(db, d.code)
    if c is None or c.sms_status != "ON":
        raise ApiProblem(409, "invalid", "This family doesn't get SMS yet.")
    return d, c


def send_reminder_now(db: Session, pid: str, code: str) -> str:
    """The owner tapped "Remind": the next part of the plan, at most once a day per family."""
    d, c = _on(db, pid, code)
    shop = db.get(Pharmacy, pid)
    today = as_of(shop)
    nxt = patients.next_part(d, today)
    if nxt is None:
        raise ApiProblem(409, "invalid", "This customer has no plan part to remind about.")
    now = sms.utcnow()
    if sms.sent_today(db, c.ref_hash, ("reminder",), now) or _queued(db, c.id, today):
        raise ApiProblem(429, "rate_limited", "This family already got a reminder today.",
                         retry_after=int((sms.day_start(now) - now).total_seconds()) + 86400)
    plan = patients._plan(d)
    enqueue(db, "family.reminder", {"contact_id": c.id, "n": nxt.n, "of": plan.parts, "amount": nxt.amount,
                                    "due_on": nxt.due_on.isoformat()},
            run_at=sms.send_at(now, join.address_of(c)), dedupe_key=_reminder_key(c.id, today))
    logbus.log("T1", "FAMILY", "reminder_queued", db, pharmacy=pid, customer=d.label, part=nxt.n)
    return c.sms_status


def reminder_key(contact_id: int, today: date) -> str:
    """One reminder a family a day: the owner's Remind and the 10:00 job share this key."""
    return f"family.reminder:{contact_id}:{today.isoformat()}"


_reminder_key = reminder_key


def _queued(db: Session, contact_id: int, today: date) -> bool:
    from app.jobs.models import Job

    return db.scalar(select(Job.id).where(Job.dedupe_key == _reminder_key(contact_id, today))) is not None


def send_payment_receipt(db: Session, pid: str, code: str, amount: float, balance: float, paid_on: date,
                         ref: str) -> bool:
    """After a payment at the counter: the receipt SMS, if the family is ON. `ref` makes it once."""
    d = patients.shop_card(db, pid, code)
    c = _live(db, d.code)
    if c is None or c.sms_status != "ON":
        return False
    enqueue(db, "family.receipt", {"contact_id": c.id, "amount": amount, "balance": balance,
                                   "paid_on": paid_on.isoformat()},
            run_at=sms.send_at(sms.utcnow(), join.address_of(c)), dedupe_key=f"family.receipt:{ref}")
    return True


def send_plan_sms(db: Session, d) -> bool:
    """The plan just set on this card (`PatientDue`), to the family if they're ON. The same plan
    set twice is texted once."""
    c = _live(db, d.code)
    if c is None or c.sms_status != "ON" or not d.plan_parts or not d.plan_first_on:
        return False
    first = patients.schedule(d.amount, d.plan_parts, d.plan_first_on)[0]
    enqueue(db, "family.plan_sms", {"contact_id": c.id, "parts": d.plan_parts, "part_amount": first.amount,
                                    "first_on": d.plan_first_on.isoformat()},
            run_at=sms.send_at(sms.utcnow(), join.address_of(c)),
            dedupe_key=f"family.plan_sms:{c.id}:{d.plan_parts}:{d.plan_first_on.isoformat()}:{d.amount:.2f}")
    return True


def _contact_and_shop(db: Session, contact_id: int):
    c = db.get(FamilyContact, contact_id)
    if c is None or c.sms_status != "ON":
        return None, None
    return c, db.get(Pharmacy, c.pharmacy_id)


@job("family.reminder")
def reminder_sms(db: Session, payload: dict) -> None:
    c, shop = _contact_and_shop(db, payload["contact_id"])
    if c is None:
        return
    sms.send(db, app="core", to=join.address_of(c), kind="reminder", lang=c.language, shop=shop, contact=c,
             dedupe_key=f"reminder:{c.id}:{payload['due_on']}:{payload['n']}", pharmacy=shop.name, n=payload["n"],
             of=payload["of"], amount=payload["amount"], due_on=date.fromisoformat(payload["due_on"]))


@job("family.receipt")
def receipt_sms(db: Session, payload: dict) -> None:
    c, shop = _contact_and_shop(db, payload["contact_id"])
    if c is None:
        return
    sms.send(db, app="core", to=join.address_of(c), kind="receipt", lang=c.language, shop=shop, contact=c,
             pharmacy=shop.name, paid=payload["amount"], paid_on=date.fromisoformat(payload["paid_on"]),
             balance=payload["balance"])


@job("family.plan_sms")
def plan_sms(db: Session, payload: dict) -> None:
    c, shop = _contact_and_shop(db, payload["contact_id"])
    if c is None:
        return
    sms.send(db, app="core", to=join.address_of(c), kind="plan", lang=c.language, shop=shop, contact=c,
             pharmacy=shop.name, parts=payload["parts"], part_amount=payload["part_amount"],
             first_on=date.fromisoformat(payload["first_on"]))


# --- The credit record's BDT 10 (plan 3.7; A3.1) -----------------------------------------------------

def start_credit_record_charge(db: Session, pid: str, owner_id: str) -> dict:
    return caas.view(caas.start(db, pid, owner_id))


def submit_charge_otp(db: Session, pid: str, charge_id: str, otp: str) -> dict:
    return caas.view(caas.submit_otp(db, pid, charge_id, otp))


def get_charge(db: Session, pid: str, charge_id: str) -> dict:
    return caas.view(caas.get(db, pid, charge_id))


def credit_record_paid(db: Session, pid: str) -> bool:
    return caas.is_paid(caas.latest(db, pid))


def paid_credit_charge(db: Session, pid: str) -> str | None:
    """The id of the shop's PAID credit-record charge, or None while it isn't bought."""
    c = caas.latest(db, pid)
    return c.id if caas.is_paid(c) else None


def plus_status(db: Session, owner_id: str) -> str:
    return plus.status_of(db, owner_id)


def plus_view(db: Session, owner_id: str) -> dict:
    return plus.view(db, owner_id)


def start_plus(db: Session, owner, shop, price_text: str, wording_version: str) -> dict:
    return plus.start(db, owner, shop, price_text, wording_version)


def submit_plus_otp(db: Session, owner, shop, code: str) -> dict:
    return plus.confirm(db, owner, shop, code)


def stop_plus(db: Session, owner, shop) -> dict:
    return plus.cancel(db, owner, shop)


def on_owner_deleted(db: Session, owner, shop) -> None:
    """The owner asked to delete their account (plan 1.4 A, 13.3): their families stop getting
    SMS (each phone is unsubscribed unless it follows another shop's card), LaMP Plus is
    cancelled, and the owner's core subscription ends. Best effort: a refusal is logged and
    never raised, since the account closes either way."""
    if shop is not None:
        for c in list(db.scalars(select(FamilyContact).where(FamilyContact.pharmacy_id == shop.id,
                                                             FamilyContact.sms_status.in_(("ON", "PENDING"))))):
            try:
                stop_family_sms(db, shop.id, c.card_code, "the pharmacy closed its LaMP account")
            except ApiProblem:
                _log.warning("account deletion: a family's SMS couldn't be stopped")
    try:
        plus.cancel(db, owner, shop)
    except ApiProblem:
        _log.warning("account deletion: LaMP Plus couldn't be cancelled at Banglalink")
    if owner.subscriber_ref:
        reply = sms.client(shop.kind if shop else None).unsubscribe("core", owner.subscriber_ref)
        if reply.timed_out or not reply.ok:
            _log.warning("account deletion: the core unsubscribe answered %s", reply.status_code or "nothing")


_log = logging.getLogger("lamp.applink.services")
