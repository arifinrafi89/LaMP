"""A family's text to 21213, and what Banglalink's answer means for their card (build plan
3.4 route 1, 3.5; task A2.2).

`handle_text` runs as the `applink.sms_receive` job, once per `requestId`:

    LAMP <code>   a phone not on the card        join: PENDING, consent (channel sms), subscribe
                  the phone already on the card  the balance (at most once a day)
                  while another phone has it     refused, "already on another phone"; the owner is told
                  a code that doesn't exist      "we couldn't find that card"; no reply from the 3rd in a day
    LAMP          a phone on one or more cards   the balance, one SMS per card, up to 3, once a day
    LAMP STOP     a linked phone                 STOPPED, and the core app unsubscribes it
    LAMP HELP, anything else                     the help text, at most once a day

A text can join, read a balance or stop. It never changes an amount or a plan, and a reply
never shows anything but the pharmacy's name and amounts.

`family_side` listens to the subscription mirror (subscriptions.on_change): REGISTERED or
TRIAL turns a PENDING card ON and queues the card SMS (08:00 if it's night); UNREGISTERED
stops every card of that phone. A phone that subscribed before texting a code gets one help
SMS (plan 3.4 step 5). PENDING with no REGISTERED for 48 hours counts as expired: the app
shows NONE and the family can text again.
"""
import logging
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.applink import callbacks, codes, sms, subscriptions
from app.applink.client.factory import client_for
from app.applink.config import get_settings
from app.applink.family import commands
from app.applink.models import ApplinkConsent, FamilyContact, SmsInbound, Subscriber
from app.auth import crypto
from app.auth.legal import FAMILY_WORDING
from app.db.models import PatientDue, Pharmacy
from app.engines import logbus, patients
from app.engines.common import as_of
from app.jobs.registry import enqueue, job

log = logging.getLogger("lamp.applink.family")

ADDRESS = "family.address"        # the seal's purpose for a family's address
PENDING_FOR = timedelta(hours=48)
MAX_CARDS = 5                     # one phone may follow up to 5 cards
WRONG_CODES = 3                   # from the 3rd wrong code in a day: no reply
BALANCE_CARDS = 3                 # "LAMP" alone: one balance per card, up to 3
LANG = "bn"                       # a family that joined by text gets Bangla


def live(c: FamilyContact, now: datetime) -> bool:
    """ON, or PENDING for less than 48 hours: the card is taken by this phone."""
    return c.sms_status == "ON" or (c.sms_status == "PENDING" and now - c.created_at < PENDING_FOR)


def app_status(c: FamilyContact | None, now: datetime) -> str:
    """What the owner's app shows for a card (SmsStatus)."""
    if c is None or (c.sms_status == "PENDING" and not live(c, now)):
        return "NONE"
    return c.sms_status


def latest(db: Session, card_code: str) -> FamilyContact | None:
    return db.scalar(select(FamilyContact).where(FamilyContact.card_code == card_code)
                     .order_by(FamilyContact.id.desc()))


def statuses(db: Session, pid: str, card_codes: list[str], now: datetime | None = None) -> dict[str, str]:
    """{card code: SmsStatus} for this shop's cards."""
    now = now or sms.utcnow()
    out = {code: "NONE" for code in card_codes}
    rows = db.scalars(select(FamilyContact).where(FamilyContact.pharmacy_id == pid,
                                                  FamilyContact.card_code.in_(card_codes))
                      .order_by(FamilyContact.id))
    for c in rows:  # the newest contact of each card wins
        out[c.card_code] = app_status(c, now)
    return out


def _contacts(db: Session, ref_hash: str, now: datetime) -> list[FamilyContact]:
    rows = db.scalars(select(FamilyContact).where(FamilyContact.ref_hash == ref_hash).order_by(FamilyContact.id))
    return [c for c in rows if live(c, now)]


def address_of(c: FamilyContact) -> str:
    return crypto.unseal(c.ref_enc, purpose=ADDRESS)


# --- Replies --------------------------------------------------------------------------------

def _reply(db: Session, address: str, kind: str, now: datetime, *, shop: Pharmacy | None = None,
           once: tuple[str, ...] | None = None, **fields) -> bool:
    """Answer the family's text at once; with `once`, not if one of those went today."""
    if once and sms.sent_today(db, sms.hash_of(address), once, now):
        return False
    sms.send(db, app="core", to=address, kind=kind, lang=LANG, shop=shop, now=now, **fields)
    return True


def _balance(db: Session, address: str, cards: list[PatientDue], now: datetime) -> bool:
    if sms.sent_today(db, sms.hash_of(address), ("balance",), now):
        return False
    for d in cards[:BALANCE_CARDS]:
        shop = db.get(Pharmacy, d.pharmacy_id)
        nxt = patients.next_part(d, as_of(shop))
        sms.send(db, app="core", to=address, kind="balance", lang=LANG, shop=shop, now=now, pharmacy=shop.name,
                 amount=d.amount, next_amount=nxt.amount if nxt else None, next_on=nxt.due_on if nxt else None)
    return True


# --- What a text asks for --------------------------------------------------------------------

def handle_text(db: Session, app: str, body: dict, now: datetime | None = None) -> SmsInbound | None:
    """One incoming text. None if this `requestId` was handled already."""
    request_id = body["requestId"].strip()
    if db.scalar(select(SmsInbound.id).where(SmsInbound.request_id == request_id)) is not None:
        return None
    now = now or sms.utcnow()
    address = body["sourceAddress"].strip()
    ref_hash = sms.hash_of(address)
    cmd = commands.parse(body.get("message"), keyword=get_settings().sms_keyword)
    inbound = SmsInbound(app=app, request_id=request_id, source_hash=ref_hash, command=cmd.kind,
                         card_code=cmd.code, outcome="replied", created_at=now)
    db.add(inbound)
    db.flush()
    if app != "core":  # families only ever text the free core app
        inbound.outcome = "ignored"
    elif cmd.kind == "code":
        inbound.outcome = _code(db, address, ref_hash, cmd.code, now)
    elif cmd.kind == "balance":
        cards = [db.scalar(select(PatientDue).where(PatientDue.code == c.card_code))
                 for c in _contacts(db, ref_hash, now) if c.sms_status == "ON"]
        cards = [d for d in cards if d is not None]
        if cards:
            inbound.outcome = "replied" if _balance(db, address, cards, now) else "limited"
        else:
            inbound.outcome = "replied" if _reply(db, address, "help", now, once=("help",)) else "limited"
    elif cmd.kind == "stop":
        inbound.outcome = _stop(db, address, ref_hash, now)
    else:  # help, unknown, and an OTP texted back (that subscribe method isn't built: plan 3.4)
        inbound.outcome = "replied" if _reply(db, address, "help", now, once=("help",)) else "limited"
    db.flush()
    return inbound


def _code(db: Session, address: str, ref_hash: str, code: str, now: datetime) -> str:
    d = db.scalar(select(PatientDue).where(PatientDue.code == code))
    if d is None:
        wrong = db.scalar(select(func.count()).select_from(SmsInbound).where(
            SmsInbound.source_hash == ref_hash, SmsInbound.command == "code",
            SmsInbound.outcome.in_(("not_found", "limited_not_found")), SmsInbound.created_at >= sms.day_start(now)))
        if wrong + 1 >= WRONG_CODES:
            return "limited_not_found"
        _reply(db, address, "not_found", now)
        return "not_found"
    shop = db.get(Pharmacy, d.pharmacy_id)
    on_card = [c for c in db.scalars(select(FamilyContact).where(FamilyContact.card_code == d.code)) if live(c, now)]
    mine = next((c for c in on_card if c.ref_hash == ref_hash), None)
    if mine is not None:
        if mine.sms_status == "ON":
            return "replied" if _balance(db, address, [d], now) else "limited"
        return "joined"  # still waiting for Banglalink; nothing to say yet
    if on_card:
        logbus.log("T1", "FAMILY", "family_join_refused", db, pharmacy=d.pharmacy_id, customer=d.label,
                   reason="another phone has this card")
        _reply(db, address, "taken", now, shop=shop, once=("taken",))
        return "refused"
    if len(_contacts(db, ref_hash, now)) >= MAX_CARDS:
        log.info("a phone already on %d cards tried to join another", MAX_CARDS)
        return "refused"
    _join(db, shop, d, address, ref_hash, now)
    return "joined"


def _join(db: Session, shop: Pharmacy, d: PatientDue, address: str, ref_hash: str, now: datetime) -> FamilyContact:
    consent = ApplinkConsent(subject="family", subject_id=d.code, purpose="family_sms", wording_version=FAMILY_WORDING,
                             price_text="Free", channel="sms", given_at=now)
    db.add(consent)
    db.flush()
    c = FamilyContact(pharmacy_id=shop.id, card_code=d.code, ref_hash=ref_hash,
                      ref_enc=crypto.seal(address, purpose=ADDRESS), join_route="text", sms_status="PENDING",
                      language=LANG, consent_id=consent.id, undeliverable_count=0, created_at=now, updated_at=now)
    db.add(c)
    db.flush()
    logbus.log("T1", "FAMILY", "family_joining", db, pharmacy=shop.id, customer=d.label)
    mirror = db.scalar(select(Subscriber).where(Subscriber.app == "core", Subscriber.subscriber_ref == address))
    if mirror is not None and mirror.status in codes.ACTIVE_STATUSES:
        turn_on(db, c, now)  # already subscribed (plan 3.4 step 5): no second subscribe
        return c
    client = client_for(shop.kind)
    reply = client.subscribe("core", address)
    callbacks.deliver_mock(db, client)
    if not reply.ok:
        c.sms_status, c.updated_at = "FAILED", now
        logbus.log("T1", "FAMILY", "family_join_failed", db, pharmacy=shop.id, customer=d.label,
                   code=reply.status_code or "no answer")
    return c


def _stop(db: Session, address: str, ref_hash: str, now: datetime) -> str:
    stopped = [c for c in _contacts(db, ref_hash, now)]
    for c in stopped:
        stop(db, c, now, reason="family texted STOP")
    known = stopped or db.scalar(select(Subscriber.id).where(Subscriber.app == "core",
                                                             Subscriber.subscriber_ref == address))
    if known:
        shop = db.get(Pharmacy, stopped[0].pharmacy_id) if stopped else None
        client = client_for(shop.kind if shop is not None else None)
        client.unsubscribe("core", address)  # Banglalink sends its own goodbye
        callbacks.deliver_mock(db, client)
    return "replied" if known else "ignored"


def stop(db: Session, c: FamilyContact, now: datetime, *, reason: str) -> None:
    c.sms_status, c.updated_at = "STOPPED", now
    if c.consent_id:
        consent = db.get(ApplinkConsent, c.consent_id)
        if consent is not None and consent.withdrawn_at is None:
            consent.withdrawn_at = now
    label = db.scalar(select(PatientDue.label).where(PatientDue.code == c.card_code))
    logbus.log("T1", "FAMILY", "family_sms_stopped", db, pharmacy=c.pharmacy_id, customer=label, reason=reason)


# --- Banglalink's answer -------------------------------------------------------------------------

def turn_on(db: Session, c: FamilyContact, now: datetime) -> None:
    c.sms_status, c.updated_at = "ON", now
    label = db.scalar(select(PatientDue.label).where(PatientDue.code == c.card_code))
    logbus.log("T1", "FAMILY", "family_sms_on", db, pharmacy=c.pharmacy_id, customer=label)
    enqueue(db, "family.card_sms", {"contact_id": c.id}, run_at=sms.send_at(now), dedupe_key=f"family.card_sms:{c.id}")


@subscriptions.on_change
def family_side(db: Session, row: Subscriber, old: str | None, new: str) -> None:
    if row.app != "core":
        return
    now = sms.utcnow()
    ref_hash = sms.hash_of(row.subscriber_ref)
    contacts = _contacts(db, ref_hash, now)
    if new in codes.ACTIVE_STATUSES:
        for c in contacts:
            if c.sms_status == "PENDING":
                turn_on(db, c, now)
        if not contacts and row.owner_id is None and old is None:
            # Subscribed before texting a code (plan 3.4 step 5): one help SMS, then the code links it.
            enqueue(db, "family.help_sms", {"subscriber_id": row.id}, run_at=sms.send_at(now),
                    dedupe_key=f"family.help_sms:{row.id}")
    elif new == "UNREGISTERED":
        for c in contacts:
            stop(db, c, now, reason="unsubscribed at Banglalink")


# --- The jobs ---------------------------------------------------------------------------------------

@job("applink.sms_receive")
def sms_receive(db: Session, payload: dict) -> None:
    handle_text(db, payload["app"], callbacks.opened(payload))


@job("family.card_sms")
def card_sms(db: Session, payload: dict) -> None:
    c = db.get(FamilyContact, payload["contact_id"])
    if c is None or c.sms_status != "ON":
        return
    d = db.scalar(select(PatientDue).where(PatientDue.code == c.card_code))
    shop = db.get(Pharmacy, c.pharmacy_id)
    if d is None or shop is None:
        return
    sms.send(db, app="core", to=address_of(c), kind="card", lang=c.language, shop=shop, contact=c,
             dedupe_key=f"card:{c.id}", pharmacy=shop.name, amount=d.amount, code=d.code)


@job("family.help_sms")
def help_sms(db: Session, payload: dict) -> None:
    row = db.get(Subscriber, payload["subscriber_id"])
    if row is None or row.status not in codes.ACTIVE_STATUSES:
        return
    if _contacts(db, sms.hash_of(row.subscriber_ref), sms.utcnow()):
        return  # the code arrived meanwhile
    sms.send(db, app="core", to=row.subscriber_ref, kind="help", lang=LANG, shop=None,
             dedupe_key=f"help_unlinked:{row.id}")
