"""REST endpoints (docs/PLAN.md section 4.1). Thin: all logic is in app.engines."""

import asyncio
import hashlib
import importlib
import json
import math
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Body, Depends, File, Form, Header, HTTPException, Response, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.responses import PlainTextResponse, StreamingResponse
from sqlalchemy import select, text
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.orm import Session, sessionmaker

from app import engines
from app.config import settings
from app.db import models as m
from app.db.seed import apply_extraction, load_seed
from app.db.session import get_db
from app.engines import actions as action_engine
from app.engines import auth, catalogue, followups, patients, policy, usage, value, wallet
from app.engines.common import as_of
from app.engines import logbus
from app.schemas import (
    AccountOut,
    AccountsOut,
    ActionOut,
    ActionProposal,
    ApprovalIn,
    Alert,
    ApplicationOut,
    CaptureConfirm,
    CaptureOut,
    CatalogueOut,
    ConsentIn,
    ConsentOut,
    ConsentPreview,
    DuesOut,
    ExpiryOut,
    ExtractionResult,
    FollowUpOut,
    ForecastOut,
    FundingNeed,
    FundingPlanOut,
    FundingRequest,
    LenderOut,
    LogEvent,
    OrderOut,
    PassportOut,
    PatientCardOut,
    PatientPlanIn,
    PauseIn,
    PauseOut,
    PolicyOut,
    PharmacyOut,
    ShelfLifeCreditOut,
    SupplierReply,
    TrimOut,
    ValueOut,
    VerifyOut,
)

from app.api.problems import ApiProblem
from app.auth import sessions

from . import examples as ex
from . import idempotency
from . import account, credit_record, customers, me, money, plus, setup, shop, support
from .deps import Caller, dev_only, require_lender, require_owner, require_plus

router = APIRouter()   # public: health, owner unlock, lender catalogue
owner = APIRouter()    # /pharmacies/{pid}/*: owner session for that pharmacy
lender = APIRouter()   # /lenders/{lid}/*: that lender's key
dev = APIRouter()      # /dev/*: only with DEV_MODE=true
# LaMP.ai's simulated lenders: the lender catalogue and the owner's consents for them. Like
# /lenders/{lid}/* and /dev/*, mounted only with DEV_MODE=true (build plan 2.2, I3.3): in
# production the credit record's share link replaces them until a real lender signs up.
lenders_demo = APIRouter()
PLUS = [Depends(require_plus)]  # Cash, Plan and Approvals: LaMP Plus screens (plan 2.2)
consents_demo = APIRouter()  # /pharmacies/{pid}/consents*: mounted on the owner router


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.get("/ready")
def ready(response: Response, db: Session = Depends(get_db)) -> dict:
    """Ready to serve (build plan 2.2, 13.2): the database answers, its migrations are at head,
    and the job loop made a pass in the last 2 minutes. 503 if any one isn't."""
    from app.jobs import runner as job_runner

    checks = {"database": _database_answers(db), "migrations": _migrations_at_head(db),
              "jobs": job_runner.healthy()}
    ok = all(checks.values())
    response.status_code = 200 if ok else 503
    return {"status": "ok" if ok else "not_ready", **checks}


def _database_answers(db: Session) -> bool:
    try:
        db.execute(text("SELECT 1"))
        return True
    except Exception:
        db.rollback()
        return False


@lru_cache
def _migration_heads() -> frozenset[str]:
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    backend = Path(__file__).resolve().parents[2]
    return frozenset(ScriptDirectory.from_config(Config(str(backend / "alembic.ini"))).get_heads())


def _migrations_at_head(db: Session) -> bool:
    try:
        current = set(db.scalars(text("SELECT version_num FROM alembic_version")))
    except Exception:
        db.rollback()
        return False
    return current == set(_migration_heads())


# --- Demo controls ------------------------------------------------------------------

@dev.post("/dev/reset")
def dev_reset(with_demo_captures: bool | None = None, db: Session = Depends(get_db)) -> dict:
    """Wipe everything and reload the seed (plus the three demo captures if asked; when not
    given, DEMO_RESET_WITH_CAPTURES decides)."""
    if with_demo_captures is None:
        with_demo_captures = settings.demo_reset_with_captures
    pid = reset_demo(db, with_demo_captures)
    return {"status": "ok", "pharmacy_id": pid, "with_demo_captures": with_demo_captures}


def reset_demo(db: Session, with_demo_captures: bool) -> str:
    """Reload the seed, keeping everyone signed in: owners, their sessions, the subscription
    mirror and consents are put back. Used by /dev/reset and the auto-reset (DEV_MODE only)."""
    kept = _snapshot(db)
    # End this read transaction: on PostgreSQL its locks would block the DROP TABLE that
    # load_seed runs on another connection.
    db.rollback()
    pid = load_seed(db, with_demo_captures=with_demo_captures)
    shops = set(db.scalars(select(m.Pharmacy.id)))
    for table, rows in kept:
        for row in rows:
            if table.name == "owner" and row.get("pharmacy_id") not in shops:
                row["pharmacy_id"] = None
            db.execute(table.insert().values(**row))
    db.commit()
    return pid


# Sign-in state that a demo reset must not wipe, parents first.
_KEPT_TABLES = ("owner", "auth_session", "subscriber", "applink_consent")


def _snapshot(db: Session) -> list:
    out = []
    for name in _KEPT_TABLES:
        table = m.Base.metadata.tables.get(name)
        if table is None:
            continue
        try:
            out.append((table, [dict(r._mapping) for r in db.execute(table.select())]))
        except (OperationalError, ProgrammingError):  # brand-new database: no tables yet
            db.rollback()
            out.append((table, []))
    return out


@dev.post("/dev/simulate/supplier-reply", response_model=ActionOut)
def simulate_supplier_reply(body: SupplierReply, db: Session = Depends(get_db)):
    """Demo only: the supplier answers an extension request."""
    return engines.supplier_reply(db, body.action_id, body.resolved())


# --- The loan-approval PIN (LaMP.ai's; retired with loan applications in I3.3) ------------

def _refuse_if_locked(ph) -> None:
    until = auth.locked_until(ph)
    if until:
        minutes = max(1, math.ceil((until - auth._now()).total_seconds() / 60))
        raise HTTPException(429, f"Too many wrong PINs. Try again in {minutes} minute{'s' if minutes > 1 else ''}.")


# --- Customer cards (public: the code on the customer's slip is the key) ------------------

@router.get("/cards/{code}", response_model=PatientCardOut)
def get_customer_card(code: str, response: Response, db: Session = Depends(get_db)):
    """What one customer owes this pharmacy, and the ways they can pay it back."""
    response.headers["Cache-Control"] = "no-store"
    return patients.get_card(db, code)


@router.post("/cards/{code}/plan", response_model=PatientCardOut)
def set_customer_plan(code: str, body: PatientPlanIn, response: Response, db: Session = Depends(get_db)):
    """The customer promises to pay in 1, 2 or 4 weekly parts. A promise only: no money moves."""
    out = patients.set_plan(db, code, body.parts, body.first_on)
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return out


@owner.get("/pharmacies/{pid}", response_model=PharmacyOut)
def get_pharmacy(pid: str, db: Session = Depends(get_db)):
    return shop.pharmacy_out(engines.get_pharmacy(db, pid))


# --- Captures -------------------------------------------------------------------------

async def _extract(image: bytes | list[bytes], kind: str, db: Session, today=None) -> dict:
    """Read the photo with the extractor (it falls back to the example draft for an
    unrecorded photo in replay mode). A refused live call is a 503."""
    try:
        extraction = importlib.import_module("app.agents.extraction")
        from app.agents import llm
    except ImportError:
        return ex.fallback_extraction(kind)
    try:
        result = await extraction.extract(image, kind, db=db, today=today)
    except llm.BudgetExceeded:
        raise HTTPException(503, "LaMP can't read new photos right now. Try again later.")
    return ExtractionResult.model_validate(result).model_dump(mode="json")


def _capture_out(cap: m.Capture) -> dict:
    return {"id": cap.id, "kind": cap.kind, "status": cap.status, "image_url": None, "extraction": cap.extraction}


MAX_UPLOAD = 8 * 1024 * 1024     # 413 above it (build plan 2.2)
MAX_STORED = 2 * 1024 * 1024     # a stored_file is at most 2 MB (4.2)


def _stored_photo(data: bytes) -> tuple[bytes, str] | None:
    """The bill as kept: rotated, shrunk to 1,600 px and re-encoded, which drops its metadata
    (GPS, camera). A PDF's first page, rendered the same way. None if it can't be read."""
    from app.agents import llm

    try:
        out = llm.pdf_pages(data)[0] if llm.is_pdf(data) else llm.preprocess_image(data)
    except Exception:  # an unreadable file is still read by the extractor's own fallback
        return None
    return (out, "image/jpeg") if len(out) <= MAX_STORED else None


@owner.post("/pharmacies/{pid}/captures", response_model=CaptureOut)
async def create_capture(pid: str, file: UploadFile = File(...),
                         kind: Literal["invoice", "sales_page"] = Form(...),
                         idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
                         caller: Caller = Depends(require_owner), db: Session = Depends(get_db)):
    """Read a bill or a sales-book page (build plan 2.2, I2.3): 413 over 8 MB; the same
    `Idempotency-Key` with the same photo gets the first answer again; the free plan reads 10
    a month (403 `scan_limit_reached`, with `resets_on`); the photo is kept in `stored_file`
    and the AI cost in `ai_usage`."""
    ph = engines.get_pharmacy(db, pid)
    from app.agents import llm

    raw = await file.read(MAX_UPLOAD + 1)
    if len(raw) > MAX_UPLOAD:
        raise ApiProblem(413, "invalid", "That file is over 8 MB. Take the photo again, or send a smaller file.")
    key = idempotency.checked(idempotency_key)
    image_sha = hashlib.sha256(raw).hexdigest()
    req_hash = idempotency.request_hash("captures", kind, image_sha)
    if (again := idempotency.replay(db, pid, key, "captures", req_hash)) is not None:
        return again
    owner_row = db.get(m.Owner, caller.owner_id) if caller.owner_id else None
    limit = usage.scan_limit(ph, sessions.plan_of(db, owner_row) if owner_row else "free")
    if limit is not None and usage.scans_this_month(db, pid) >= limit:
        raise ApiProblem(403, "scan_limit_reached", f"You've used this month's {limit} scans.",
                         resets_on=usage.resets_on())

    data: bytes | list[bytes] = raw
    if llm.is_pdf(raw):  # a PDF goes in as one image per page (the first three pages)
        try:
            pages = llm.pdf_pages(raw)
        except llm.BadDocument:
            raise HTTPException(400, "LaMP couldn't open this PDF. If it has a password, remove it and try again.")
        data = pages[0] if len(pages) == 1 else pages
    with llm.meter() as spent:
        extraction = await _extract(data, kind, db, today=as_of(ph))
    now = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
    photo = _stored_photo(raw)
    stored = None
    if photo is not None:
        stored = m.StoredFile(id=f"file-{uuid.uuid4().hex}", pharmacy_id=pid, kind="bill_photo", mime=photo[1],
                              size=len(photo[0]), sha256=hashlib.sha256(photo[0]).hexdigest(), content=photo[0],
                              created_at=now)
        db.add(stored)
        db.flush()  # before the capture that points at it: no relationship() orders the two inserts
    cap = m.Capture(id=f"cap-{uuid.uuid4().hex[:12]}", pharmacy_id=pid, kind=kind, status="needs_review",
                    extraction=extraction, created_at=now, file_id=stored.id if stored else None,
                    image_sha256=image_sha, idempotency_key=key, cost_usd=round(spent.usd, 6))
    db.add(cap)
    db.flush()
    usage.record_ai(db, pid, "extraction", spent.calls, spent.in_tokens, spent.out_tokens, spent.usd)
    suspicious = extraction.get("suspicious_text") or []
    engines.log("T1", "CAPTURE", "capture_created", db, capture=cap.id, kind=kind,
                model=extraction.get("model"), mode=extraction.get("mode"))
    if suspicious:
        engines.log("T1", "CAPTURE", "suspicious_text_flagged", db, capture=cap.id, count=len(suspicious))
        logbus.notify("owner", "A photo had hidden instructions",
                      f"LaMP ignored {len(suspicious)} line{'s' if len(suspicious) > 1 else ''} in this "
                      f"{'invoice' if kind == 'invoice' else 'sales book page'} that gave it orders. Nothing was done. "
                      "Check the photo before you save it.", f"/capture?id={cap.id}", db)
    out = _capture_out(cap)
    idempotency.remember(db, pid, key, "captures", req_hash, 200, jsonable_encoder(out))
    db.commit()
    return out


def _get_capture(db: Session, pid: str, cid: str) -> m.Capture:
    cap = db.get(m.Capture, cid)
    if cap is None or cap.pharmacy_id != pid:
        raise HTTPException(404, "That photo wasn't found. Take it again.")
    return cap


@owner.get("/pharmacies/{pid}/captures/{cid}", response_model=CaptureOut)
def get_capture(pid: str, cid: str, db: Session = Depends(get_db)):
    if cid == ex.CAPTURE_INVOICE["id"] and engines.get_pharmacy(db, pid).kind == "demo":
        return ex.CAPTURE_INVOICE  # the demo shop's worked example; no other shop has it
    return _capture_out(_get_capture(db, pid, cid))


@owner.post("/pharmacies/{pid}/captures/{cid}/confirm", response_model=CaptureOut)
def confirm_capture(pid: str, cid: str, body: CaptureConfirm, idempotency_key: str | None = idempotency.header(),
                    db: Session = Depends(get_db)):
    """Save the owner-corrected draft as an invoice (plus stock) or as sales days. A retry with
    the same Idempotency-Key gets the first answer instead of 409."""
    out = idempotency.once(db, pid, idempotency_key, f"captures/{cid}/confirm", body,
                           lambda: _confirm(db, pid, cid, body), status=200)
    db.commit()
    return out


def _confirm(db: Session, pid: str, cid: str, body: CaptureConfirm) -> dict:
    cap = _get_capture(db, pid, cid)
    if cap.status == "confirmed":
        raise HTTPException(409, "This photo is already saved.")
    extraction = dict(cap.extraction)
    if body.invoice:
        extraction["invoice"] = body.invoice.model_dump(mode="json")
    if body.sales_page:
        extraction["sales_page"] = body.sales_page.model_dump(mode="json")
    # Save only the part that matches what was photographed.
    extraction["sales_page" if cap.kind == "invoice" else "invoice"] = None
    if not extraction.get(cap.kind):
        raise HTTPException(422, "Nothing to save: LaMP found nothing on this photo.")
    apply_extraction(db, pid, extraction, capture_id=cid)
    cap.extraction, cap.status = extraction, "confirmed"
    engines.log("T1", "CAPTURE", "capture_confirmed", db, capture=cid, kind=cap.kind)
    fc = engines.get_forecast(db, pid)
    first = fc.shortfalls[0] if fc.shortfalls else None
    engines.log("T2", "FORECAST", "forecast_updated", db, first_shortfall_date=first.date if first else None,
                first_shortfall=first.amount if first else 0)
    return _capture_out(cap)


# --- Read views (engines) ---------------------------------------------------------------

@owner.get("/pharmacies/{pid}/accounts", response_model=AccountsOut)
def get_accounts(pid: str, period_days: int = 30, db: Session = Depends(get_db)):
    return engines.get_accounts(db, pid, period_days)


@owner.get("/pharmacies/{pid}/account", response_model=AccountOut)
def get_account(pid: str, db: Session = Depends(get_db)):
    """Sandbox wallet balance and transactions, and the statement matched to the books."""
    return wallet.get_account(db, pid)


@owner.get("/pharmacies/{pid}/value", response_model=ValueOut)
def get_value(pid: str, db: Session = Depends(get_db)):
    """What the approved actions saved or recovered, each with its basis and counterfactual."""
    return value.get_value(db, pid)


@owner.get("/pharmacies/{pid}/dues", response_model=DuesOut)
def get_dues(pid: str, db: Session = Depends(get_db)):
    return engines.get_dues(db, pid)


@owner.get("/pharmacies/{pid}/forecast", response_model=ForecastOut, dependencies=PLUS)
def get_forecast(pid: str, days: int = 30, db: Session = Depends(get_db)):
    return engines.get_forecast(db, pid, days)


@owner.get("/pharmacies/{pid}/alerts", response_model=list[Alert])
def get_alerts(pid: str, db: Session = Depends(get_db)):
    return engines.get_alerts(db, pid)


@owner.get("/pharmacies/{pid}/expiry", response_model=ExpiryOut)
def get_expiry(pid: str, horizon_days: int = 60, db: Session = Depends(get_db)):
    return engines.get_expiry(db, pid, horizon_days)


@owner.get("/pharmacies/{pid}/orders", response_model=list[OrderOut], dependencies=PLUS)
def list_orders(pid: str, db: Session = Depends(get_db)):
    return engines.list_orders(db, pid)


@owner.get("/pharmacies/{pid}/orders/{oid}/trim", response_model=TrimOut, dependencies=PLUS)
def get_trim(pid: str, oid: str, db: Session = Depends(get_db)):
    return engines.get_trim(db, pid, oid)


@owner.post("/pharmacies/{pid}/funding-plan", response_model=FundingPlanOut, dependencies=PLUS)
def funding_plan(pid: str, body: FundingRequest | None = Body(default=None), db: Session = Depends(get_db)):
    if body is None or (body.amount is None and body.needed_by is None):
        return engines.get_funding_plan(db, pid)
    default = engines.get_funding_plan(db, pid).need
    need = FundingNeed(amount=default.amount if body.amount is None else body.amount,
                       needed_by=body.needed_by or default.needed_by)
    return engines.get_funding_plan(db, pid, need)


@owner.get("/pharmacies/{pid}/financing-catalogue", response_model=CatalogueOut)
def financing_catalogue(pid: str, db: Session = Depends(get_db)):
    """Sourced Bangladeshi financing archetypes matched to the need: N matched, K eligible,
    cheapest first, with the reason each other option doesn't fit."""
    return catalogue.get_catalogue(db, pid)


@owner.get("/pharmacies/{pid}/passport", response_model=PassportOut)
def get_passport(pid: str, db: Session = Depends(get_db)):
    return engines.get_passport(db, pid)


@owner.get("/pharmacies/{pid}/shelf-life-credit", response_model=ShelfLifeCreditOut)
def get_shelf_life_credit(pid: str, db: Session = Depends(get_db)):
    """What a purpose-blind lender would finance vs what LaMP finances once stock that
    won't sell before expiry is left out."""
    return engines.get_shelf_life_credit(db, pid)


# --- Actions: only this approve endpoint can approve ------------------------------------

@owner.get("/pharmacies/{pid}/actions", response_model=list[ActionOut], dependencies=PLUS)
def list_actions(pid: str, db: Session = Depends(get_db)):
    return engines.list_actions(db, pid)


@owner.post("/pharmacies/{pid}/actions", response_model=ActionOut, dependencies=PLUS)
def propose_action(pid: str, proposal: ActionProposal, db: Session = Depends(get_db)):
    """Over HTTP the caller is always the owner: `proposed_by` in the body is ignored.
    The chat proposes in-process as "agent", the follow-up runner as "lamp-scheduler"."""
    return engines.propose_action(db, pid, proposal.model_copy(update={"proposed_by": None}), "owner")


@owner.post("/pharmacies/{pid}/actions/{aid}/approve", response_model=ActionOut, dependencies=PLUS)
def approve_action(pid: str, aid: str, body: ApprovalIn | None = Body(default=None), db: Session = Depends(get_db)):
    """Loan applications (Tier 3) re-ask the owner PIN: re-authentication at approval."""
    a = action_engine.get_action(db, pid, aid)
    if action_engine.requires_pin(a.kind):
        ph = engines.get_pharmacy(db, pid)
        _refuse_if_locked(ph)
        if not auth.check_pin(db, ph, body.pin if body else None):
            engines.log("T3", "ACTIONS", "approval_pin_rejected", db, action=aid, kind=a.kind)
            db.commit()
            raise HTTPException(401, "That PIN isn't right. Try again.")
    return action_engine.execute_owner_approval(db, pid, aid)


@owner.post("/pharmacies/{pid}/actions/{aid}/reject", response_model=ActionOut, dependencies=PLUS)
def reject_action(pid: str, aid: str, db: Session = Depends(get_db)):
    return engines.reject_action(db, pid, aid)


@owner.get("/pharmacies/{pid}/followups", response_model=list[FollowUpOut], dependencies=PLUS)
def list_followups(pid: str, db: Session = Depends(get_db)):
    """The approved plan's conditional steps and whether they have fired."""
    engines.get_pharmacy(db, pid)
    return followups.list_followups(db, pid)


@owner.get("/pharmacies/{pid}/policy", response_model=PolicyOut)
def get_policy(pid: str, db: Session = Depends(get_db)):
    """The rules LaMP enforces: Pause, the PIN at loan approval, and the borrowing ceiling
    with its published source."""
    return policy.get_policy(db, pid)


@owner.get("/pharmacies/{pid}/pause", response_model=PauseOut)
def get_pause(pid: str, db: Session = Depends(get_db)):
    return policy.get_pause(db, pid)


@owner.post("/pharmacies/{pid}/pause", response_model=PauseOut)
def set_pause(pid: str, body: PauseIn, db: Session = Depends(get_db)):
    """Pause LaMP: the copilot and the scheduler can't propose, and their proposals can't
    be approved, until the owner resumes it."""
    return policy.set_pause(db, pid, body.paused)


# --- Consents and lenders ---------------------------------------------------------------

@consents_demo.get("/pharmacies/{pid}/consents", response_model=list[ConsentOut])
def list_consents(pid: str, db: Session = Depends(get_db)):
    return engines.list_consents(db, pid)


@consents_demo.get("/pharmacies/{pid}/consents/preview", response_model=ConsentPreview)
def consent_preview(pid: str, lender_id: str, scopes: str = "passport.summary", db: Session = Depends(get_db)):
    """What this lender would see with these scopes (comma-separated), before sharing."""
    from app.engines.lenders import consent_preview as preview

    return preview(db, pid, lender_id, [s for s in scopes.split(",") if s])


@consents_demo.post("/pharmacies/{pid}/consents", response_model=ConsentOut)
def grant_consent(pid: str, body: ConsentIn, db: Session = Depends(get_db)):
    return engines.grant_consent(db, pid, body)


@consents_demo.delete("/pharmacies/{pid}/consents/{consent_id}")
def revoke_consent(pid: str, consent_id: str, db: Session = Depends(get_db)) -> dict:
    return engines.revoke_consent(db, pid, consent_id)


@lenders_demo.get("/lenders", response_model=list[LenderOut])
def list_lenders(db: Session = Depends(get_db)):
    return engines.list_lenders(db)


@lender.get("/lenders/{lid}/applications", response_model=list[ApplicationOut])
def lender_inbox(lid: str, db: Session = Depends(get_db)):
    return engines.inbox(db, lid)


@lender.post("/lenders/{lid}/applications/{appid}/decide", response_model=ApplicationOut)
def decide_application(lid: str, appid: str, db: Session = Depends(get_db)):
    return engines.decide(db, lid, appid)


# --- Audit log ----------------------------------------------------------------------------

# History (build plan 2.2): each shop's own events and its own hash chain (flow step 5).

@owner.get("/pharmacies/{pid}/logs", response_model=list[LogEvent])
def get_logs(pid: str, since: str | None = None, db: Session = Depends(get_db)):
    """The shop's events, or those after `since` (a log id like lg-12, or an ISO timestamp)."""
    return logbus.events(db, pid, since)


@owner.get("/pharmacies/{pid}/logs/export", response_class=PlainTextResponse)
def export_logs(pid: str, format: Literal["text", "jsonl"] = "text", db: Session = Depends(get_db)) -> str:
    """The shop's History, one event per line: readable text (the sandbox execution trace), or
    JSONL with every field and both hashes, which scripts/verify_trace.py can re-check."""
    evs = logbus.events(db, pid)
    if format == "jsonl":
        prevs = [logbus.GENESIS] + [e.hash for e in evs[:-1]]
        return "".join(json.dumps(logbus.as_record(e, p), ensure_ascii=False) + "\n" for e, p in zip(evs, prevs))
    return "\n".join(logbus.as_text(e) for e in evs) + "\n"


@owner.get("/pharmacies/{pid}/logs/verify", response_model=VerifyOut)
def verify_logs(pid: str, db: Session = Depends(get_db)):
    """Recompute the shop's hash chain: intact, number of events, and the head hash."""
    return logbus.verify(db, pid)


@owner.get("/pharmacies/{pid}/logs/stream")
async def stream_logs(pid: str, once: bool = False, db: Session = Depends(get_db)):
    """Server-Sent Events: the shop's past events, then new ones as they happen.
    `once=true` sends the backlog and closes (for tests). After /dev/reset the log ids restart
    at lg-1, so the stream closes; the browser's EventSource reconnects and gets the new log."""
    factory = sessionmaker(bind=db.get_bind())
    # End the sign-in check's read transaction now. Held open for the whole stream, its locks
    # would block the DROP TABLE of a demo reset on PostgreSQL.
    db.close()

    async def gen():
        last = 0
        while True:
            with factory() as s:
                batch = logbus.events(s, pid, after_id=last)
                reset = not batch and last and s.get(m.AuditLog, last) is None
            if reset:
                return
            for e in batch:
                last = int(e.id[3:])
                yield f"id: {e.id}\ndata: {json.dumps(e.model_dump(mode='json'))}\n\n"
            if once:
                return
            yield ": keepalive\n\n"
            await asyncio.sleep(1)

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# The I2.2 modules: each group of routes in its own file.
router.include_router(me.router)            # /me, POST /pharmacies: the signed-in owner
owner.include_router(shop.router)           # PATCH /pharmacies/{pid}, setup/complete
owner.include_router(setup.router)          # suppliers, opening, stock batches, expenses
owner.include_router(money.router)          # /today, payments, sales days
owner.include_router(customers.router)      # customers: list, add, sales, payments, plan
owner.include_router(credit_record.router)  # the credit record: BDT 10, PDF, shares (A3.1, I3.2)
owner.include_router(plus.router)           # LaMP Plus: consent, the Plus app's code, cancel (A3.2)
owner.include_router(support.owner_router)  # /usage (flow step 17)
router.include_router(support.router)        # /app/config, /support/reports, /telemetry/events
router.include_router(account.router)        # /me/export, /me/delete (flow step 17)

if settings.dev_mode:  # not mounted at all in production (I3.3); dev_only still checks each call
    owner.include_router(consents_demo)
    router.include_router(lenders_demo)
    router.include_router(lender, dependencies=[Depends(require_lender), Depends(dev_only)])
    router.include_router(dev, dependencies=[Depends(dev_only)])
router.include_router(owner, dependencies=[Depends(require_owner)])
