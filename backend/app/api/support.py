"""Versions, usage, support and telemetry (build plan 2.2, 4.2, 13.5; flow step 17, part 1).

    GET  /app/config                 no sign-in: versions, the Play link, maintenance, flags
    GET  /pharmacies/{pid}/usage     the shop's plan, scans this month and Ask's allowance
    POST /support/reports            a problem reported from Help; signed in or not
    POST /telemetry/events           counts of screens and actions; no personal data

Support and telemetry take no sign-in, so they are limited per IP address. A report's
message is kept for the team and never logged. Telemetry keeps only the event name, its
screen, the app version, the day and a count: no shop, no person, no free text.
"""
import re
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.applink.client.mock import OTP as MOCK_CODE
from app.applink.config import get_settings as applink_settings
from app.auth import ratelimit, sessions
from app.auth.ratelimit import Limit
from app.config import settings
from app.db import models as m
from app.db.session import get_db
from app.engines import usage
from app.engines.common import dhaka_today
from app.schemas.product import AppConfigOut, SupportReportIn, SupportReportOut, TelemetryIn, UsageOut

from .deps import Caller, require_owner, signed_in_owner
from .problems import ERRORS, ApiProblem

router = APIRouter(responses=ERRORS)        # public
owner_router = APIRouter(responses=ERRORS)  # mounted on the owner router

REPORTS_PER_IP_HOUR = Limit("support:ip:hour", 5, timedelta(hours=1))
TELEMETRY_PER_IP_HOUR = Limit("telemetry:ip:hour", 120, timedelta(hours=1))
FREE_AI_USD = 0.01  # plan 6.4: the free plan's AI allowance a month
_NAME = re.compile(r"^[a-z][a-z0-9_.-]{0,47}$")  # event and screen names: words the app chose, never text


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def _version(request: Request) -> str:
    v = (request.headers.get("x-app-version") or "").strip()
    return v[:20] if re.fullmatch(r"[0-9A-Za-z.+-]{1,20}", v) else ""


@router.get("/app/config", response_model=AppConfigOut)
def app_config() -> AppConfigOut:
    return AppConfigOut(min_version=settings.app_min_version, latest_version=settings.app_latest_version,
                        play_url=settings.play_url, maintenance=settings.maintenance, flags=dict(settings.app_flags),
                        test_code=MOCK_CODE if applink_settings().mode == "mock" else None)


@owner_router.get("/pharmacies/{pid}/usage", response_model=UsageOut)
def shop_usage(pid: str, caller: Caller = Depends(require_owner), db: Session = Depends(get_db)) -> UsageOut:
    ph = db.get(m.Pharmacy, pid)
    plan = sessions.plan_of(db, db.get(m.Owner, caller.owner_id))
    allowance = (usage.ask_allowance_usd(ph) or usage.PLUS_ASK_USD) if plan == "plus" else FREE_AI_USD
    spent = sum(usage.spent_usd(db, pid, c) for c in ("chat", "extraction"))
    return UsageOut(plan=plan, scans_used=usage.scans_this_month(db, pid), scans_limit=usage.scan_limit(ph, plan),
                    ai_used_bdt=round(spent * settings.usd_to_bdt, 2),
                    ai_budget_bdt=round(allowance * settings.usd_to_bdt, 2), resets_on=usage.resets_on())


def _who(request: Request, db: Session) -> tuple[str | None, str | None]:
    """(shop, owner) of a signed-in caller; a report never fails over a stale token."""
    if not request.headers.get("authorization"):
        return None, None
    try:
        me = signed_in_owner(request, db)
    except ApiProblem:
        return None, None
    return me.pharmacy_id, me.owner_id


@router.post("/support/reports", response_model=SupportReportOut, status_code=201)
def report(body: SupportReportIn, request: Request, db: Session = Depends(get_db)) -> SupportReportOut:
    ratelimit.hit(db, REPORTS_PER_IP_HOUR, ratelimit.ip_hash(request))
    pid, owner_id = _who(request, db)
    r = m.SupportReport(id="rep-" + secrets.token_hex(6), pharmacy_id=pid, owner_id=owner_id,
                        category=body.category, message=body.message.strip(),
                        screen=body.screen if body.screen and _NAME.match(body.screen) else None,
                        app_version=body.app_version[:20] if body.app_version else _version(request) or None,
                        created_at=_now())
    db.add(r)
    from app.engines import logbus

    logbus.set_shop(db, pid)
    logbus.log("T1", "SUPPORT", "support_report", db, pharmacy=pid, report=r.id, category=r.category)
    logbus.notify("admin", "New problem report", f"{r.category} report {r.id}", None, db)
    db.commit()
    return SupportReportOut(report_id=r.id)


@router.post("/telemetry/events", status_code=204)
def telemetry(body: TelemetryIn, request: Request, db: Session = Depends(get_db)) -> Response:
    ratelimit.hit(db, TELEMETRY_PER_IP_HOUR, ratelimit.ip_hash(request))
    version = _version(request)
    counts: dict[tuple, int] = {}
    for e in body.events:
        if not _NAME.match(e.name) or (e.screen and not _NAME.match(e.screen)):
            continue  # not one of the app's own names: dropped, never stored
        key = (dhaka_today(), e.name, e.screen or "", version)
        counts[key] = counts.get(key, 0) + 1
    for (day, name, screen, v), n in counts.items():
        row = db.scalar(select(m.TelemetryDaily).where(m.TelemetryDaily.day == day, m.TelemetryDaily.name == name,
                                                       m.TelemetryDaily.screen == screen,
                                                       m.TelemetryDaily.app_version == v))
        if row is None:
            row = m.TelemetryDaily(day=day, name=name, screen=screen, app_version=v, count=0)
            db.add(row)
        row.count += n
    db.commit()
    return Response(status_code=204)
