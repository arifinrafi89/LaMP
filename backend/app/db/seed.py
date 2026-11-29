"""Load seed/green_life.json, and apply confirmed captures (invoices, sales pages)."""

import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import REPO_ROOT

from . import models as m

SEED_DIR = REPO_ROOT / "seed"
DEMO_CAPTURES = ["invoice_supplier_f", "invoice_supplier_h", "sales_page"]


def _d(s: str | date) -> date:
    return s if isinstance(s, date) else date.fromisoformat(s)


def _supplier(db: Session, pid: str, name: str) -> m.Supplier:
    sup = db.scalar(select(m.Supplier).where(m.Supplier.pharmacy_id == pid, m.Supplier.name == name))
    if sup is None:  # first invoice from a new supplier
        sup = m.Supplier(pharmacy_id=pid, name=name, verified=False, return_cutoff_days=30)
        db.add(sup)
        db.flush()
    return sup


def add_invoice(db: Session, pid: str, inv: dict, *, supplier_confirmed: bool,
                capture_id: str | None = None, payment: dict | None = None, add_stock: bool = False) -> m.Invoice:
    """Insert an invoice with its lines. `inv` uses ExtractionResult.invoice field names
    (supplier_name or supplier). With add_stock, each line also becomes a stock batch."""
    sup = _supplier(db, pid, inv.get("supplier_name") or inv["supplier"])
    row = m.Invoice(
        pharmacy_id=pid, supplier_id=sup.id, invoice_no=inv["invoice_no"],
        invoice_date=_d(inv["invoice_date"]), due_date=_d(inv["due_date"]), total=inv["total"],
        status="paid" if payment else "unpaid", supplier_confirmed=supplier_confirmed, capture_id=capture_id,
        lines=[m.InvoiceLine(product=l["product"], strength=l.get("strength"), pack=l.get("pack"),
                             batch_no=l["batch_no"], expiry_date=_d(l["expiry_date"]), qty=l["qty"],
                             unit_cost=l["unit_cost"], line_total=l["line_total"]) for l in inv["lines"]],
    )
    if payment:
        row.payments.append(m.Payment(amount=payment["amount"], paid_on=_d(payment["paid_on"])))
    db.add(row)
    if add_stock:
        for l in inv["lines"]:
            db.add(m.StockBatch(pharmacy_id=pid, supplier_id=sup.id, product=l["product"], batch_no=l["batch_no"],
                                expiry_date=_d(l["expiry_date"]), qty=l["qty"], unit_cost=l["unit_cost"]))
    db.flush()
    return row


def upsert_sales_days(db: Session, pid: str, days: list[dict]) -> None:
    """A sales-book page replaces any existing rows for the same dates."""
    for day in days:
        dt = _d(day["date"])
        row = db.scalar(select(m.SalesDay).where(m.SalesDay.pharmacy_id == pid, m.SalesDay.date == dt))
        if row is None:
            row = m.SalesDay(pharmacy_id=pid, date=dt)
            db.add(row)
        for f in ("cash_sales", "credit_sales", "dues_collected", "expenses"):
            setattr(row, f, day[f])
    db.flush()


def apply_extraction(db: Session, pid: str, extraction: dict, capture_id: str | None = None) -> None:
    """Save a confirmed capture: an invoice (plus its stock) or a sales page."""
    if extraction.get("invoice"):
        add_invoice(db, pid, extraction["invoice"], supplier_confirmed=False, capture_id=capture_id, add_stock=True)
    if extraction.get("sales_page"):
        upsert_sales_days(db, pid, extraction["sales_page"]["days"])


_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
SEED_AS_OF = date(2026, 10, 16)  # the seed's own "today" (the golden numbers' date)


def shift_dates(data, days: int):
    """A copy of a seed or capture document with every YYYY-MM-DD value moved by `days`."""
    if isinstance(data, dict):
        return {k: shift_dates(v, days) for k, v in data.items()}
    if isinstance(data, list):
        return [shift_dates(v, days) for v in data]
    if isinstance(data, str) and _ISO_DATE.fullmatch(data):
        return (date.fromisoformat(data) + timedelta(days=days)).isoformat()
    return data


def weeks_towards(today: date, base: date = SEED_AS_OF) -> int:
    """Whole weeks from the seed's date to `today` (rounded down), so a shifted demo shop
    keeps its weekdays: the Friday holiday and every figure stay the same."""
    return (today - base).days // 7


def _shift_day(day_of_month: int, shift_weeks: int) -> int:
    """A monthly cost (rent on the 1st) moves with the shop: its next date after the seed's
    "today" is shifted like every other date, and the new day of the month is kept. Without
    this, rent would fall on a different day of the story and the forecast would change."""
    if shift_weeks == 0:
        return day_of_month
    nxt = SEED_AS_OF.replace(day=day_of_month)
    if nxt < SEED_AS_OF:
        nxt = (nxt.replace(day=1) + timedelta(days=32)).replace(day=day_of_month)
    return (nxt + timedelta(weeks=shift_weeks)).day


def _read(path: Path, shift_weeks: int):
    return shift_dates(json.loads(path.read_text(encoding="utf-8")), 7 * shift_weeks)


def load_seed(db: Session, with_demo_captures: bool = False, path: Path | None = None,
              shift_weeks: int = 0) -> str:
    """Wipe every table and load the seed pharmacy. Returns the pharmacy id.

    Only for tests and the demo reset while Green Life is the only shop: it empties every
    table. A fresh database gets the demo shop from `add_demo_shop`, which wipes nothing. Re-seeding the demo shop alone, next to real shops, comes with
    the nightly demo reseed job (build plan 0.6).

    `shift_weeks` moves every date in the seed (as_of_date too) by whole weeks, so the demo
    shop can sit near today: `load_seed(db, shift_weeks=weeks_towards(dhaka_today()))`."""
    m.Base.metadata.drop_all(db.get_bind())
    m.Base.metadata.create_all(db.get_bind())
    return add_demo_shop(db, with_demo_captures, path, shift_weeks)


def add_demo_shop(db: Session, with_demo_captures: bool = False, path: Path | None = None,
                  shift_weeks: int = 0) -> str:
    """The seed's demo shop, added to a database that doesn't have it, wiping nothing. The
    server's first start on a fresh, migrated database uses this: `load_seed`'s wipe would run
    on a second connection while the caller's session still holds a read lock, and on
    PostgreSQL the DROP waits on it for ever. Returns the pharmacy id. Commits."""
    seed = _read(path or SEED_DIR / "green_life.json", shift_weeks)
    p = seed["pharmacy"]
    pid = p["id"]
    # Green Life is the demo shop (build plan 0.6): the only kind, with team_test, that keeps a fixed date.
    db.add(m.Pharmacy(id=pid, name=p["name"], city=p["city"], cash_on_hand=p["cash_on_hand"], settings=p["settings"],
                      kind=p.get("kind", "demo"), card_prefix=p.get("card_prefix", "GL"), setup_complete=True,
                      created_at=datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)))
    fill(db, seed, pid, with_demo_captures, shift_weeks)
    return pid


def fill(db: Session, seed: dict, pid: str, with_demo_captures: bool, shift_weeks: int = 0) -> None:
    """The seed's rows for the shop `pid`, whose pharmacy row exists and holds nothing else yet.
    The lenders are shared by every shop, so they are added only if missing. Commits."""
    for s in seed["suppliers"]:
        db.add(m.Supplier(pharmacy_id=pid, **s))
    db.flush()
    for inv in seed["invoices"]:
        add_invoice(db, pid, inv, supplier_confirmed=inv["supplier_confirmed"], payment=inv["payment"])
    upsert_sales_days(db, pid, seed["sales_days"])
    for e in seed["expense_schedule"]:
        db.add(m.ExpenseSchedule(pharmacy_id=pid, **(e | {"day_of_month": _shift_day(e["day_of_month"], shift_weeks)})))
    for b in seed["stock_batches"]:
        sup = _supplier(db, pid, b["supplier"])
        db.add(m.StockBatch(pharmacy_id=pid, supplier_id=sup.id, product=b["product"], batch_no=b["batch_no"],
                            expiry_date=_d(b["expiry_date"]), qty=b["qty"], unit_cost=b["unit_cost"]))
    for pd in seed["patient_dues"]:
        db.add(m.PatientDue(pharmacy_id=pid, label=pd["label"], amount=pd["amount"], since=_d(pd["since"]),
                            code=pd["code"]))
    for o in seed["planned_orders"]:
        sup = _supplier(db, pid, o["supplier"])
        db.add(m.PlannedOrder(id=o["id"], pharmacy_id=pid, supplier_id=sup.id, ref=o["ref"],
                              due_date=_d(o["due_date"]), status=o["status"],
                              lines=[m.PlannedOrderLine(product=l["product"], qty=l["qty"], unit_cost=l["unit_cost"],
                                                        expiry_date=_d(l["expiry_date"])) for l in o["lines"]]))
    for lender in seed["lenders"]:
        if db.get(m.Lender, lender["id"]) is not None:
            continue
        db.add(m.Lender(id=lender["id"], name=lender["name"], kind=lender["kind"],
                        api_key_sha256=lender.get("api_key_sha256"),
                        products=[m.LenderProduct(**pr) for pr in lender["products"]]))
    for line in seed.get("statement_lines", []):
        db.add(m.StatementLine(pharmacy_id=pid, date=_d(line["date"]), amount=line["amount"], payee=line["payee"],
                               ref=line["ref"]))
    db.flush()
    from app.engines.logbus import log, set_shop

    set_shop(db, pid)  # the seed's events are the demo shop's History
    log("T0", "DEV", "reset", db, pharmacy=pid, with_demo_captures=with_demo_captures)
    if with_demo_captures:
        for name in DEMO_CAPTURES:
            extraction = _read(SEED_DIR / "demo_captures" / f"{name}.json", shift_weeks)
            apply_extraction(db, pid, extraction, capture_id=f"demo-{name}")
            log("T1", "CAPTURE", "capture_confirmed", db, capture=f"demo-{name}", kind=extraction["kind"])
    _log_detections(db, pid)
    db.commit()


def _log_detections(db: Session, pid: str) -> None:
    """What the engines find in the fresh data, so the live log starts with it."""
    from app.engines import get_expiry, get_forecast
    from app.engines.logbus import log

    fc = get_forecast(db, pid)
    if fc.shortfalls:
        s = fc.shortfalls[0]
        log("T2", "FORECAST", "shortfall_detected", db, date=s.date, amount=s.amount, cause=s.cause)
    ex = get_expiry(db, pid)
    if ex.batches:
        log("T2", "EXPIRY", "batches_at_risk", db, batches=len(ex.batches), value=ex.at_risk_value,
            return_eligible=ex.return_eligible_value)
