"""The owner's own data (build plan 2.2, 13.3; flow step 17, part 2).

    POST /me/export                      -> 202 {export_id}; a job builds the zip
    GET  /me/export/{export_id}          -> {status, download_url}: the link lasts 10 minutes
    GET  /me/export/{export_id}/file?t=  the zip itself; the sealed link is the key
    POST /me/delete {confirm: "DELETE"}  -> 202 {erase_on}

Deleting ends every session at once, stops the families' SMS and LaMP Plus at Banglalink,
and erases everything at 04:00 Dhaka once `erase_on` comes (7 days). Signing in again
before then keeps the account.
"""
from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.db import models as m
from app.db.session import get_db
from app.engines import account, logbus
from app.jobs.registry import job
from app.jobs.scheduler import daily
from app.schemas.product import DeleteIn, DeleteOut, ExportOut, ExportStarted

from .deps import Caller, not_found, require_any_owner
from .problems import ERRORS

router = APIRouter(responses=ERRORS)

daily("account.erase", "04:00")


@router.post("/me/export", response_model=ExportStarted, status_code=202)
def export(caller: Caller = Depends(require_any_owner), db: Session = Depends(get_db)) -> ExportStarted:
    e = account.start_export(db, db.get(m.Owner, caller.owner_id))
    db.commit()
    return ExportStarted(export_id=e.id)


@router.get("/me/export/{export_id}", response_model=ExportOut)
def export_status(export_id: str, request: Request, caller: Caller = Depends(require_any_owner),
                  db: Session = Depends(get_db)) -> ExportOut:
    e = db.get(m.DataExport, export_id)
    if e is None or e.owner_id != caller.owner_id:
        raise not_found()
    if e.status != "ready":
        return ExportOut(status=e.status)
    url = f"{str(request.base_url).rstrip('/')}/api/v1/me/export/{e.id}/file?t={account.link_token(e)}"
    return ExportOut(status="ready", download_url=url)


@router.get("/me/export/{export_id}/file", include_in_schema=False)
def export_file(export_id: str, t: str = Query(default=""), db: Session = Depends(get_db)) -> Response:
    e = account.export_for_token(db, t)
    if e is None or e.id != export_id:
        raise not_found()
    data = db.get(m.StoredFile, e.file_id).content
    return Response(data, media_type="application/zip", headers={
        "Content-Disposition": 'attachment; filename="lamp-data.zip"', "Cache-Control": "no-store",
        "Referrer-Policy": "no-referrer"})


@router.post("/me/delete", response_model=DeleteOut, status_code=202)
def delete_account(body: DeleteIn, caller: Caller = Depends(require_any_owner),
                   db: Session = Depends(get_db)) -> DeleteOut:
    req = account.request_delete(db, db.get(m.Owner, caller.owner_id))
    db.commit()
    return DeleteOut(erase_on=req.erase_on)


@job("account.export")
def build(db: Session, payload: dict) -> None:
    account.build_export(db, payload["export_id"])


@job("account.erase")
def erase_due(db: Session, payload: dict) -> None:
    """Each account whose 7 days are up, gone."""
    for req in account.due_for_erase(db):
        account.erase(db, req)
        logbus.log("T0", "ACCOUNT", "account_erased", db, request=req.id)
