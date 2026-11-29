"""Daily jobs at a Dhaka time (build plan D6, 1.4 C; task A1.3). A3.3 adds the jobs
themselves (the 8 AM brief, reminders at 10:00, the nightly reconcile, the demo reseed).

    daily("brief.morning", "08:00")
    every("caas.sweep", minutes=5)

`tick(db, now)` queues each daily job whose time has come today in Asia/Dhaka, once per
day (dedupe key "<kind>:<date>"), and each `every` job once per slot of its minutes (dedupe
key "<kind>:<slot start>"). The loop calls it every few seconds and the GitHub Actions
tick calls it as a backstop: a job missed while the service slept still runs that day.
"""
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone

from sqlalchemy.orm import Session

from app.engines.common import DHAKA

from .registry import enqueue_new


@dataclass(frozen=True)
class Daily:
    kind: str
    at: time  # Asia/Dhaka


@dataclass(frozen=True)
class Every:
    kind: str
    minutes: int


SCHEDULE: list[Daily | Every] = []


def _add(entry: Daily | Every) -> None:
    if any(d.kind == entry.kind for d in SCHEDULE):
        raise ValueError(f"{entry.kind!r} is already scheduled")
    SCHEDULE.append(entry)


def daily(kind: str, at: str) -> Daily:
    """Run `kind` every day at `at` ("HH:MM", Dhaka time)."""
    entry = Daily(kind, time.fromisoformat(at))
    _add(entry)
    return entry


def every(kind: str, minutes: int) -> Every:
    """Run `kind` once in every slot of `minutes` (slots start at whole multiples, UTC)."""
    if not 1 <= minutes <= 720:
        raise ValueError("every() takes 1 to 720 minutes")
    entry = Every(kind, minutes)
    _add(entry)
    return entry


def tick(db: Session, now: datetime) -> int:
    """Queue today's daily jobs that are due; returns how many were newly queued. `now` is UTC
    (naive or aware)."""
    utc = now if now.tzinfo else now.replace(tzinfo=timezone.utc)
    local = utc.astimezone(DHAKA)
    queued = 0
    for d in SCHEDULE:
        if isinstance(d, Every):
            naive = utc.replace(tzinfo=None, second=0, microsecond=0)
            start = naive - timedelta(minutes=(naive.hour * 60 + naive.minute) % d.minutes)
            _, new = enqueue_new(db, d.kind, {"at": start.isoformat()}, run_at=utc.replace(tzinfo=None),
                                 dedupe_key=f"{d.kind}:{start.isoformat()}")
            queued += new
        elif local.time() >= d.at:
            day = local.date().isoformat()
            _, new = enqueue_new(db, d.kind, {"on": day}, run_at=utc.replace(tzinfo=None),
                                 dedupe_key=f"{d.kind}:{day}")
            queued += new
    return queued
