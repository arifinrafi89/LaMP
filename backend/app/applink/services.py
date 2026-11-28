"""The Applink facade the core calls (build plan 1.4 A; tasks A2.2, A2.3, A3.1, A3.2).

Core code (engines, routes) talks to Applink only through here: no client, no table of
ours, no Applink rule leaks out. Built so far:

    family_join_text(code)              -> JoinText  {text: "LAMP GL7KQM4XPA", to: "21213"}
    family_join_routes()                -> set of "text" | "counter" (FAMILY_JOIN_ROUTES)
    family_sms_statuses(db, pid, codes) -> {code: NONE | PENDING | ON | STOPPED | FAILED}

The counter route, stopping from the app, receipts and "Remind" come next (A2.2 part 2b),
then the plan SMS (A2.3), the credit record (A3.1) and LaMP Plus (A3.2).
"""
from sqlalchemy.orm import Session

from app.applink.config import get_settings
from app.applink.family import join
from app.schemas.product import JoinText


def family_join_text(code: str) -> JoinText:
    return JoinText(text="LAMP " + code.replace("-", ""), to=get_settings().sms_shortcode)


def family_join_routes() -> set[str]:
    return set(get_settings().join_routes)


def family_sms_statuses(db: Session, pid: str, codes: list[str]) -> dict[str, str]:
    return join.statuses(db, pid, codes)
