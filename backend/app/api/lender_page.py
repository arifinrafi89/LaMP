"""The lender's read-only page for a shared credit record (build plan 2.2; task I3.2), outside
/api/v1, the link the owner sends: `https://<PUBLIC_URL>/r/<token>`.

    GET /r/{token}       the record in plain words, and a link to its PDF
    GET /r/{token}/pdf   the PDF

No sign-in: the 256-bit token is the key, and only its hash is looked up. An unknown,
expired or revoked link answers the same 404 page, so a guess learns nothing. Every view
counts on the share and goes into the owner's History. The page holds the shop's payments to
its suppliers only, never a customer, and is neither cached nor indexed.
"""
from datetime import date
from html import escape

from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse, Response
from sqlalchemy.orm import Session

from app.db import models as m
from app.db.session import get_db
from app.engines import credit_record

router = APIRouter(include_in_schema=False)

_HEADERS = {
    "Cache-Control": "no-store",
    "X-Robots-Tag": "noindex, nofollow",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'",
}

_STYLE = """
body{font-family:system-ui,-apple-system,"Segoe UI",Roboto,"Noto Sans Bengali",sans-serif;margin:0;
background:#f6f7f8;color:#17202a;line-height:1.5}
main{max-width:720px;margin:0 auto;padding:24px 16px 48px}
h1{font-size:1.6rem;margin:0 0 4px}.muted{color:#5c6670;font-size:.9rem}
.card{background:#fff;border:1px solid #d6dbe0;border-radius:12px;padding:16px 20px;margin:16px 0}
.big{font-size:1.25rem;font-weight:600;margin:0}
table{width:100%;border-collapse:collapse;font-size:.9rem}th,td{text-align:left;padding:6px 8px;
border-bottom:1px solid #e6e9ec}th{font-weight:600}.late{color:#b3261e}
a.button{display:inline-block;background:#17202a;color:#fff;padding:10px 16px;border-radius:8px;
text-decoration:none;font-weight:600}
"""


def _day(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%b %Y}"


def _page(title: str, body: str, status: int = 200) -> HTMLResponse:
    html = (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<meta name="robots" content="noindex, nofollow"><title>{escape(title)}</title>'
            f"<style>{_STYLE}</style></head><body><main>{body}</main></body></html>")
    return HTMLResponse(html, status_code=status, headers=_HEADERS)


def _gone() -> HTMLResponse:
    return _page("Link not open", "<h1>This link isn't open</h1><p class=\"muted\">It may have expired, or the "
                 "shop turned it off. Ask the shop for a new link.</p>", status=404)


def _record_html(token: str, share: m.CreditShare, f: dict) -> str:
    shop = escape(f["shop_name"]) + (f", {escape(f['city'])}" if f.get("city") else "")
    months = f["months"]
    if f["bills_total"]:
        summary = (f'<p class="big">{f["paid_on_time"]} of {f["bills_total"]} supplier bills paid on time, over the '
                   f'last {months} month{"s" if months != 1 else ""}.</p>'
                   f'<p class="muted">{f["confirmed"]} of these bills were confirmed by the supplier. Bills from '
                   f'{_day(f["from"])} to {_day(f["as_of"])}.</p>')
    else:
        summary = '<p class="big">No supplier bills were paid in the last 3 months.</p>'
    rows = "".join(
        f'<tr><td>{escape(b["bill"])}</td><td>{escape(b["supplier"])}</td><td>{_day(b["due"])}</td>'
        f'<td>{_day(b["paid"])}</td><td{"" if b["on_time"] else " class=late"}>{"yes" if b["on_time"] else "late"}'
        f'</td><td>{"yes" if b["confirmed"] else "no"}</td></tr>' for b in f["bills"])
    table = (f'<div class="card"><table><thead><tr><th>Bill</th><th>Supplier</th><th>Due</th><th>Paid</th>'
             f'<th>On time</th><th>Confirmed</th></tr></thead><tbody>{rows}</tbody></table></div>') if rows else ""
    return (f'<p class="muted">LaMP credit record</p><h1>{shop}</h1>'
            f'<p class="muted">Made on {_day(f["as_of"])}. Shared with {escape(share.lender_name)} until '
            f'{share.expires_at.day} {share.expires_at:%b %Y}.</p>'
            f'<div class="card">{summary}<p><a class="button" href="/r/{escape(token)}/pdf">Download the PDF</a></p>'
            f"</div>{table}"
            '<p class="muted">LaMP made this record from the shop\'s own books: the supplier bills it photographed '
            "and the payments it recorded. A bill counts as on time when it was paid by its due date. It shows only "
            "the shop's payments to its suppliers and nothing about its customers. The shop chose to share it with "
            "you, and can turn this link off at any time.</p>")


@router.get("/r/{token}", response_class=HTMLResponse)
def page(token: str, db: Session = Depends(get_db)):
    found = credit_record.opened(db, token, "page")
    if found is None:
        return _gone()
    share, rec = found
    db.commit()
    return _page("Credit record", _record_html(token, share, rec.figures or {}))


@router.get("/r/{token}/pdf")
def pdf(token: str, db: Session = Depends(get_db)):
    found = credit_record.opened(db, token, "pdf")
    if found is None:
        return _gone()
    _, rec = found
    data = db.get(m.StoredFile, rec.file_id).content
    db.commit()
    headers = {k: v for k, v in _HEADERS.items() if k != "Content-Security-Policy"}  # a CSP breaks PDF viewers
    return Response(data, media_type="application/pdf", headers={
        **headers, "Content-Disposition": 'inline; filename="lamp-credit-record.pdf"'})
