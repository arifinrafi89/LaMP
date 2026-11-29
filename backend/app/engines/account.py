"""The owner's own data: export it, or delete the account (build plan 2.2, 13.3; flow step 17).

    start_export(db, owner)      a data_export row and the job that builds its zip
    build_export(db, export_id)  CSV of every table of the shop, plus the credit-record PDF
    request_delete(db, owner)    sessions end now; Banglalink stops; erased after 7 days
    undo_delete(db, owner)       signing in again inside the window keeps everything
    erase(db, request)           the 04:00 job: every row of the shop and the owner, gone

What an export leaves out: families' addresses and phone numbers (family_contact and its
SMS rows), sign-in secrets, tokens and anything sealed. Customers are their card codes and
labels ("Customer 004"), as in the app.
"""
import csv
import hashlib
import io
import secrets
import zipfile
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.api.problems import ApiProblem
from app.auth import crypto
from app.db import models as m

from . import logbus
from .common import dhaka_today

UNDO_DAYS = 7
LINK_MINUTES = 10
LINK_PURPOSE = "export.link"
# Never in an export: families' addresses and their SMS, files, retries and internal rows.
SKIP_TABLES = frozenset({"family_contact", "sms_message", "demo_sms", "stored_file", "idempotency_key",
                         "data_export", "support_report", "job", "rate_counter", "charge_event"})
SKIP_COLUMNS = frozenset({"ref_enc", "ref_hash", "phone_enc", "phone_hash", "token_enc", "token_hash",
                          "request_correlator_enc", "bytes", "settings", "api_key_sha256", "subscriber_ref"})


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


# --- Export ----------------------------------------------------------------------------------------------

def start_export(db: Session, owner: m.Owner) -> m.DataExport:
    from app.jobs.registry import enqueue

    if owner.pharmacy_id is None:
        raise ApiProblem(409, "invalid", "Set up your shop first: there's nothing to export yet.")
    e = m.DataExport(id="exp-" + secrets.token_hex(6), owner_id=owner.id, pharmacy_id=owner.pharmacy_id,
                     status="building", created_at=_now())
    db.add(e)
    db.flush()
    enqueue(db, "account.export", {"export_id": e.id}, dedupe_key=f"account.export:{e.id}")
    logbus.log("T1", "ACCOUNT", "export_started", db, pharmacy=e.pharmacy_id, export=e.id)
    return e


def _csv(rows: list[dict]) -> bytes:
    out = io.StringIO()
    if rows:
        w = csv.DictWriter(out, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return out.getvalue().encode("utf-8-sig")  # the BOM lets Excel show Bangla text


def zip_for(db: Session, pid: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        ph = db.get(m.Pharmacy, pid)
        z.writestr("pharmacy.csv", _csv([{"id": ph.id, "name": ph.name, "city": ph.city, "card_prefix": ph.card_prefix,
                                          "cash_on_hand": ph.cash_on_hand, "created_at": ph.created_at}]))
        for t in m.Base.metadata.sorted_tables:
            if "pharmacy_id" not in t.c or t.name in SKIP_TABLES or t.name in ("pharmacy", "owner"):
                continue
            cols = [c for c in t.c if c.name not in SKIP_COLUMNS]
            rows = [dict(r._mapping) for r in db.execute(select(*cols).where(t.c.pharmacy_id == pid))]
            if rows:
                z.writestr(f"{t.name}.csv", _csv(rows))
        rec = db.scalar(select(m.CreditRecord).where(m.CreditRecord.pharmacy_id == pid))
        if rec is not None and rec.file_id:
            z.writestr("credit-record.pdf", db.get(m.StoredFile, rec.file_id).content)
        z.writestr("README.txt", "Your LaMP data, one CSV file per kind of record. Families' phone numbers and "
                                 "addresses are not included.\n")
    return buf.getvalue()


def build_export(db: Session, export_id: str) -> None:
    e = db.get(m.DataExport, export_id)
    if e is None or e.status != "building":
        return
    data = zip_for(db, e.pharmacy_id)
    f = m.StoredFile(id="file-" + secrets.token_hex(8), pharmacy_id=e.pharmacy_id, kind="export",
                     mime="application/zip", size=len(data), sha256=hashlib.sha256(data).hexdigest(),
                     content=data, created_at=_now())
    db.add(f)
    db.flush()  # the file before the export that names it (Postgres checks the foreign key)
    e.file_id, e.status, e.ready_at = f.id, "ready", _now()
    logbus.log("T1", "ACCOUNT", "export_ready", db, pharmacy=e.pharmacy_id, export=e.id)


def link_token(e: m.DataExport, now: datetime | None = None) -> str:
    until = (now or _now()) + timedelta(minutes=LINK_MINUTES)
    return crypto.seal(f"{e.id}|{until.isoformat()}", purpose=LINK_PURPOSE)


def export_for_token(db: Session, token: str) -> m.DataExport | None:
    """The ready export a link names, or None for a link that's forged, garbled or past 10 minutes."""
    try:
        export_id, until = crypto.unseal(token, purpose=LINK_PURPOSE).split("|")
        if datetime.fromisoformat(until) < _now():
            return None
    except Exception:  # not one of ours
        return None
    e = db.get(m.DataExport, export_id)
    return e if e is not None and e.status == "ready" else None


# --- Delete ----------------------------------------------------------------------------------------------

def pending_delete(db: Session, owner_id: str) -> m.DeletionRequest | None:
    return db.scalar(select(m.DeletionRequest).where(m.DeletionRequest.owner_id == owner_id,
                                                     m.DeletionRequest.status == "pending"))


def request_delete(db: Session, owner: m.Owner) -> m.DeletionRequest:
    from app.applink import services
    from app.auth import sessions

    shop = db.get(m.Pharmacy, owner.pharmacy_id) if owner.pharmacy_id else None
    if shop is not None and shop.kind in ("demo", "team_test"):
        raise ApiProblem(409, "invalid", "The demo shop can't be deleted.")
    if (req := pending_delete(db, owner.id)) is not None:
        return req
    now = _now()
    req = m.DeletionRequest(id="del-" + secrets.token_hex(6), owner_id=owner.id,
                            pharmacy_id=shop.id if shop else None, status="pending", requested_at=now,
                            erase_on=dhaka_today() + timedelta(days=UNDO_DAYS))
    db.add(req)
    logbus.set_shop(db, req.pharmacy_id)
    logbus.log("T1", "ACCOUNT", "account_delete_requested", db, pharmacy=req.pharmacy_id,
               erase_on=req.erase_on.isoformat())
    services.on_owner_deleted(db, owner, shop)
    owner.deleted_at = now
    if shop is not None:
        shop.deleted_at = now
    sessions.end_all(db, owner.id, "account_deleted")
    db.flush()
    return req


def undo_delete(db: Session, owner: m.Owner) -> bool:
    """Called when a deleted owner signs in again: inside the window, the shop comes back.
    Families have to text LAMP again, since their SMS was stopped."""
    req = pending_delete(db, owner.id)
    if req is None:
        return False
    req.status, req.done_at = "cancelled", _now()
    shop = db.get(m.Pharmacy, req.pharmacy_id) if req.pharmacy_id else None
    if shop is not None:
        shop.deleted_at = None
    logbus.set_shop(db, req.pharmacy_id)
    logbus.log("T1", "ACCOUNT", "account_delete_cancelled", db, pharmacy=req.pharmacy_id)
    return True


def erase(db: Session, req: m.DeletionRequest) -> None:
    """Every row of the shop and of the owner. The request row stays, pointing at nothing, as
    the record that the erase was done."""
    from app.applink.models import ApplinkConsent, Subscriber, SubscriptionEvent
    from app.auth.models import AuthSession, OtpChallenge
    from app.db.reseed import wipe_shop

    owner = db.get(m.Owner, req.owner_id)
    pid = req.pharmacy_id
    codes = list(db.scalars(select(m.PatientDue.code).where(m.PatientDue.pharmacy_id == pid))) if pid else []
    refs = list(db.scalars(select(Subscriber.subscriber_ref).where(Subscriber.owner_id == req.owner_id)))
    if pid:
        wipe_shop(db, pid)
    db.execute(delete(ApplinkConsent).where(or_(
        (ApplinkConsent.subject == "owner") & (ApplinkConsent.subject_id == req.owner_id),
        (ApplinkConsent.subject == "family") & ApplinkConsent.subject_id.in_(codes or [""]))))
    if refs:
        db.execute(delete(SubscriptionEvent).where(SubscriptionEvent.subscriber_ref.in_(refs)))
    for model in (AuthSession, OtpChallenge, Subscriber, m.DataExport, m.SupportReport):
        db.execute(delete(model).where(model.owner_id == req.owner_id))
    if owner is not None:
        db.delete(owner)
        db.flush()
    if pid and (ph := db.get(m.Pharmacy, pid)) is not None:
        db.delete(ph)
    req.status, req.done_at, req.pharmacy_id = "erased", _now(), None
    db.flush()


def due_for_erase(db: Session, today: date | None = None) -> list[m.DeletionRequest]:
    return list(db.scalars(select(m.DeletionRequest).where(m.DeletionRequest.status == "pending",
                                                           m.DeletionRequest.erase_on <= (today or dhaka_today()))))
