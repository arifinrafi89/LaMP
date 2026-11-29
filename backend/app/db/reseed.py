"""Put a demo shop's figures back, next to real shops (build plan 0.6; task A3.3, part 3).

`load_seed` empties every table, so it is only for tests and a fresh database. `reseed_shop`
deletes only that shop's own rows: every table with a `pharmacy_id`, the rows that hang off
them by foreign key (a charge's events), and the registry locks of its loan applications.
Then it loads the seed into the same shop. The shop's owner, their devices, the subscription
mirror and consents stay, so whoever is signed in stays signed in. Only the seed's own demo
shop can be reseeded (the seed's order ids are global keys): a real shop's books are never
touched.
"""
from datetime import datetime, timezone

from sqlalchemy import ColumnElement, delete, select
from sqlalchemy.orm import Session

from app.db import models as m
from app.db.seed import SEED_DIR, _read, fill

# The shop itself and who signs in to it; the record of an account's deletion; problem
# reports, which are the team's (an account's erase removes them by owner).
KEEP = frozenset({"pharmacy", "owner", "deletion_request", "support_report"})


def _shop_conditions(pid: str) -> dict[str, ColumnElement]:
    """For each table, the condition that picks this shop's rows (parents before children)."""
    conds: dict[str, ColumnElement] = {}
    for t in m.Base.metadata.sorted_tables:
        if t.name in KEEP:
            continue
        if "pharmacy_id" in t.c:
            conds[t.name] = t.c.pharmacy_id == pid
            continue
        for fk in t.foreign_keys:
            parent = fk.column.table
            if parent.name in conds:
                conds[t.name] = fk.parent.in_(select(fk.column).where(conds[parent.name]))
                break
    return conds


def wipe_shop(db: Session, pid: str) -> None:
    conds = _shop_conditions(pid)
    db.execute(delete(m.RegistryLock).where(m.RegistryLock.application_id.in_(
        select(m.Application.id).where(m.Application.pharmacy_id == pid))))
    for t in reversed(m.Base.metadata.sorted_tables):  # children first
        if t.name in conds:
            db.execute(t.delete().where(conds[t.name]))
    db.flush()


def reseed_shop(db: Session, pid: str, with_demo_captures: bool = False) -> str:
    """The demo shop `pid` as the seed has it, and nothing else changed. Commits."""
    ph = db.get(m.Pharmacy, pid)
    seed = _read(SEED_DIR / "green_life.json", 0)
    if ph is None or ph.kind != "demo" or seed["pharmacy"]["id"] != pid:
        raise ValueError(f"Only the seed's demo shop can be reseeded, not {pid!r}")
    wipe_shop(db, pid)
    p = seed["pharmacy"]
    ph.name, ph.city, ph.cash_on_hand, ph.settings = p["name"], p["city"], p["cash_on_hand"], p["settings"]
    ph.card_prefix, ph.setup_complete, ph.deleted_at = p.get("card_prefix", "GL"), True, None
    ph.created_at = ph.created_at or datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
    db.flush()
    fill(db, seed, pid, with_demo_captures)
    return pid


def demo_shop(db: Session) -> str | None:
    """The seed's demo shop, if this database has it."""
    pid = _read(SEED_DIR / "green_life.json", 0)["pharmacy"]["id"]
    ph = db.get(m.Pharmacy, pid)
    return pid if ph is not None and ph.kind == "demo" else None
