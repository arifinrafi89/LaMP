"""The shop's credit record, bought for BDT 10 (build plan 2.2, 3.7, 4.2; task I3.2).

    preview(db, pid)                     the free preview: bills, on time, months
    on_paid(db, pid, charge_id)          the charge is PAID: the record and its PDF are made
    pdf(db, pid, charge_id)              the PDF's bytes (made now if on_paid couldn't)
    active_shares / share / revoke       one lender's link at a time, 7 days by default
    opened(db, token)                    the lender's page: the share, or None (404)

The figures come from the passport engine's 90 days of paid supplier bills. They are fixed
when the record is made, so the PDF and the lender's page always agree. Nothing here holds a
customer's name, a medicine or a phone number: only the shop's payments to its suppliers.
No Applink inside: the API asks applink.services whether the charge is PAID.
"""
import hashlib
import math
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.api.problems import ApiProblem
from app.auth import crypto
from app.db import models as m

from . import credit_pdf, logbus
from .common import as_of, get_pharmacy
from .passport import get_passport

WINDOW_MONTHS = 3            # the passport looks at 90 days
TOKEN_PURPOSE = "credit.share"
PDF_MIME = "application/pdf"


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def figures_for(db: Session, pid: str) -> dict:
    """What the record says today, from the passport engine, in plain words."""
    ph = get_pharmacy(db, pid)
    today = as_of(ph)
    p = get_passport(db, pid)
    bills = [{"bill": e.invoice_no, "supplier": e.supplier, "due": e.due_date.isoformat(),
              "paid": e.paid_on.isoformat(), "on_time": e.on_time, "confirmed": e.supplier_confirmed}
             for e in p.evidence]
    first = min((e.due_date for e in p.evidence), default=today)
    months = min(WINDOW_MONTHS, max(1, math.ceil((today - first).days / 30))) if bills else 0
    return {"shop_name": ph.name, "city": ph.city, "as_of": today.isoformat(), "from": first.isoformat(),
            "made_at": _now().isoformat(), "bills_total": p.invoices_total, "paid_on_time": p.paid_on_time,
            "confirmed": sum(b["confirmed"] for b in bills), "months": months, "bills": bills}


def preview(db: Session, pid: str) -> dict:
    f = figures_for(db, pid)
    return {"bills_total": f["bills_total"], "paid_on_time": f["paid_on_time"], "months": f["months"]}


def record_of(db: Session, pid: str) -> m.CreditRecord | None:
    return db.scalar(select(m.CreditRecord).where(m.CreditRecord.pharmacy_id == pid))


def _build(db: Session, rec: m.CreditRecord) -> None:
    figures = figures_for(db, rec.pharmacy_id)
    data = credit_pdf.build(figures, rec.id)
    f = m.StoredFile(id="file-" + secrets.token_hex(8), pharmacy_id=rec.pharmacy_id, kind="credit_pdf",
                     mime=PDF_MIME, size=len(data), sha256=hashlib.sha256(data).hexdigest(), content=data,
                     created_at=_now())
    db.add(f)
    db.flush()  # the file before the record that names it (Postgres checks the foreign key)
    rec.file_id, rec.figures, rec.built_at = f.id, figures, _now()
    db.flush()
    logbus.log("T1", "CREDIT", "credit_record_built", db, pharmacy=rec.pharmacy_id, record=rec.id,
               bills=figures["bills_total"], on_time=figures["paid_on_time"])


def ensure(db: Session, pid: str, charge_id: str) -> m.CreditRecord:
    """The shop's record, made if it doesn't exist yet, with its PDF built."""
    rec = record_of(db, pid)
    if rec is None:
        rec = m.CreditRecord(id="cr-" + secrets.token_hex(6), pharmacy_id=pid, charge_id=charge_id,
                             created_at=_now())
        db.add(rec)
        db.flush()
    if rec.file_id is None:
        _build(db, rec)
    return rec


def on_paid(db: Session, pid: str, charge_id: str) -> None:
    """Called in the charging notification's transaction once the BDT 10 is PAID. The record
    row is made there and then; if the PDF can't be drawn, the payment still stands, and the
    first `pdf()` call draws it."""
    rec = record_of(db, pid) or m.CreditRecord(id="cr-" + secrets.token_hex(6), pharmacy_id=pid,
                                                charge_id=charge_id, created_at=_now())
    db.add(rec)
    db.flush()
    if rec.file_id is not None:
        return
    try:
        with db.begin_nested():
            _build(db, rec)
    except Exception as exc:  # the money has moved: never undo PAID over a drawing problem
        logbus.log("T0", "CREDIT", "credit_record_build_failed", db, pharmacy=pid, record=rec.id,
                   error=type(exc).__name__)


def pdf(db: Session, pid: str, charge_id: str) -> bytes:
    rec = ensure(db, pid, charge_id)
    return db.get(m.StoredFile, rec.file_id).content


# --- Shares ----------------------------------------------------------------------------------------------

def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _is_active(s: m.CreditShare, now: datetime) -> bool:
    return s.revoked_at is None and s.expires_at > now


def link(s: m.CreditShare, base_url: str) -> str:
    return f"{base_url.rstrip('/')}/r/{crypto.unseal(s.token_enc, purpose=TOKEN_PURPOSE)}"


def view(s: m.CreditShare, base_url: str) -> dict:
    return {"id": s.id, "lender_name": s.lender_name, "url": link(s, base_url), "expires_at": s.expires_at,
            "views": s.views}


def active_shares(db: Session, pid: str, base_url: str) -> list[dict]:
    now = _now()
    rows = db.scalars(select(m.CreditShare).where(m.CreditShare.pharmacy_id == pid, m.CreditShare.revoked_at.is_(None),
                                                  m.CreditShare.expires_at > now)
                      .order_by(m.CreditShare.created_at.desc(), m.CreditShare.id))
    return [view(s, base_url) for s in rows]


def share(db: Session, pid: str, charge_id: str, lender_name: str, days: int, base_url: str) -> dict:
    """A link for one lender. While another link is open, 409 `share_active`: revoke it first."""
    if not lender_name.strip():
        raise ApiProblem(422, "invalid", "Write the lender's name.")
    rec = ensure(db, pid, charge_id)
    if active_shares(db, pid, base_url):
        raise ApiProblem(409, "share_active", "Your record is already shared. Turn that link off first.")
    token = secrets.token_urlsafe(32)
    now = _now()
    s = m.CreditShare(id="sh-" + secrets.token_hex(6), pharmacy_id=pid, record_id=rec.id, token_hash=_hash(token),
                      token_enc=crypto.seal(token, purpose=TOKEN_PURPOSE), lender_name=lender_name.strip(),
                      created_at=now, expires_at=now + timedelta(days=days), views=0)
    db.add(s)
    db.flush()
    logbus.log("T1", "CREDIT", "credit_record_shared", db, pharmacy=pid, share=s.id, lender=s.lender_name,
               expires_at=s.expires_at.isoformat())
    return view(s, base_url)


def revoke(db: Session, pid: str, share_id: str) -> None:
    """Turn a link off. Another shop's share is 404; one already off stays off."""
    s = db.get(m.CreditShare, share_id)
    if s is None or s.pharmacy_id != pid:
        raise ApiProblem(404, "not_found", "That link wasn't found.")
    if s.revoked_at is None:
        s.revoked_at = _now()
        logbus.log("T1", "CREDIT", "credit_record_share_revoked", db, pharmacy=pid, share=s.id, lender=s.lender_name)


def opened(db: Session, token: str, what: str) -> tuple[m.CreditShare, m.CreditRecord] | None:
    """The lender opened the link (`what`: page or pdf): the share and its record, with the view
    counted and written to the owner's History. None for an unknown, expired or revoked link."""
    if not token or len(token) > 128:
        return None
    s = db.scalar(select(m.CreditShare).where(m.CreditShare.token_hash == _hash(token)))
    now = _now()
    if s is None or not _is_active(s, now):
        return None
    rec = db.get(m.CreditRecord, s.record_id)
    if rec is None or rec.file_id is None:
        return None
    db.execute(update(m.CreditShare).where(m.CreditShare.id == s.id)
               .values(views=m.CreditShare.views + 1, last_viewed_at=now))
    db.refresh(s)
    logbus.log("T1", "CREDIT", "credit_record_viewed", db, pharmacy=s.pharmacy_id, share=s.id, lender=s.lender_name,
               what=what)
    return s, rec
