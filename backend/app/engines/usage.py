"""Scans and AI spend per shop and month (build plan 2.2, 6.4; task I2.3).

- **Scans:** the free plan reads 10 photos a month, LaMP Plus up to a fair-use 300; the demo
  and team-test shops have no count. Months are Dhaka months; a capture counts when it is
  made, whatever happens to it after.
- **AI spend:** every live model call a shop's request makes goes into `ai_usage` (one row
  per shop, month and component). Replayed answers cost nothing.

- **Ask's allowance (I3.1):** LaMP Plus gives USD 0.10 of Ask a Dhaka month (plan 6.4); the
  demo and team-test shops have no monthly cap. LLM_DAILY_BUDGET_USD stays the global daily
  breaker on every live call. For scans, the monthly count is the cap.
"""
from datetime import date, datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import models as m

from .common import DHAKA

FREE_SCANS = 10
PLUS_SCANS = 300
PLUS_ASK_USD = 0.10      # a Dhaka month of Ask on LaMP Plus (plan 6.4)
UNCOUNTED_KINDS = frozenset({"demo", "team_test"})


def dhaka_now() -> datetime:
    return datetime.now(DHAKA)


def month_of(now: datetime | None = None) -> str:
    return (now or dhaka_now()).strftime("%Y-%m")


def month_start_utc(now: datetime | None = None) -> datetime:
    """The first moment of this Dhaka month, as naive UTC (how created_at is stored)."""
    local = (now or dhaka_now()).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return local.astimezone(timezone.utc).replace(tzinfo=None)


def resets_on(now: datetime | None = None) -> date:
    d = (now or dhaka_now()).date()
    return date(d.year + (d.month == 12), d.month % 12 + 1, 1)


def scan_limit(ph: m.Pharmacy, plan: str) -> int | None:
    if (ph.kind or "real") in UNCOUNTED_KINDS:
        return None
    return PLUS_SCANS if plan == "plus" else FREE_SCANS


def scans_this_month(db: Session, pid: str, now: datetime | None = None) -> int:
    return db.scalar(select(func.count()).select_from(m.Capture).where(
        m.Capture.pharmacy_id == pid, m.Capture.created_at >= month_start_utc(now))) or 0


def record_ai(db: Session, pid: str, component: str, calls: int, in_tokens: int, out_tokens: int, usd: float,
              now: datetime | None = None) -> None:
    if not calls:
        return
    month = month_of(now)
    row = db.scalar(select(m.AiUsage).where(m.AiUsage.pharmacy_id == pid, m.AiUsage.month == month,
                                            m.AiUsage.component == component))
    if row is None:
        row = m.AiUsage(pharmacy_id=pid, month=month, component=component, calls=0, in_tokens=0, out_tokens=0,
                        cost_usd=0.0)
        db.add(row)
    row.calls += calls
    row.in_tokens += in_tokens
    row.out_tokens += out_tokens
    row.cost_usd = round(row.cost_usd + usd, 6)
    db.flush()


def ask_allowance_usd(ph: m.Pharmacy) -> float | None:
    """What a month of Ask may cost this shop; None: no monthly cap (demo and team-test)."""
    return None if (ph.kind or "real") in UNCOUNTED_KINDS else PLUS_ASK_USD


def spent_usd(db: Session, pid: str, component: str, now: datetime | None = None) -> float:
    return db.scalar(select(m.AiUsage.cost_usd).where(m.AiUsage.pharmacy_id == pid, m.AiUsage.month == month_of(now),
                                                      m.AiUsage.component == component)) or 0.0
