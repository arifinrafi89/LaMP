"""The four addresses Applink calls (build plan 2.3; task A2.1). Not part of the app's
contract, so they stay out of the OpenAPI schema.

    POST /applink/{app}/{secret}/sms/receive           a family's text to 21213
    POST /applink/{app}/{secret}/sms/report            a delivery report
    POST /applink/{app}/{secret}/subscription/notify   a subscription changed
    POST /applink/{app}/{secret}/caas/notify           a charge settled

`app` is core or plus, so each Applink app has its own set. What a call goes through:

1. **Is it Applink?** The path secret (APPLINK_CALLBACK_SECRET, compared in constant time;
   none set means callbacks are off) and, once Applink publishes its ranges, the source IP
   (APPLINK_CALLBACK_IPS; plan 12.2 Q9). Either wrong: 404, as if nothing were here.
2. **Is it sane?** A JSON object under 16 KB (413 above it, 400 if it isn't JSON).
3. **Is it ours?** The `applicationId` matches the app's, and a notification's `password`
   matches the app's password. Wrong, or a field we need is missing: acknowledged and
   dropped, so Applink doesn't retry it forever; the log says why.
4. **Stored, then answered.** The `password` is removed, the rest is sealed (AES-GCM, as the
   owner's number is) and queued as a job with the dedupe key from plan 2.3, then Applink
   gets `{"statusCode":"S1000","statusDetail":"Success"}`. A repeat is answered the same way
   and queued once. The work happens in the job, never in the request.

The subscription job updates the mirror (subscriptions.py); incoming texts go to
family/join.py and delivery reports to sms.py (A2.2). Charge notifications are handled from
A3.1: until then their job only notes the arrival (the sealed body stays in the job row).

In mock mode nothing calls these addresses, so `deliver_mock` puts the mock's own callbacks
through `queue`, the same path a real one takes after its checks.
Logs carry masked addresses only, never a password, a full number or a family's text.
"""
import hashlib
import hmac
import ipaddress
import json
import logging
from dataclasses import dataclass

from fastapi import APIRouter, Depends, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.problems import ApiProblem
from app.applink import subscriptions, tel
from app.applink.client.mock import MockClient
from app.applink.config import ApplinkSettings, get_settings
from app.auth import crypto
from app.auth.config import get_settings as auth_settings
from app.auth.ratelimit import client_ip
from app.db.session import get_db
from app.jobs.registry import enqueue_new, job

log = logging.getLogger("lamp.applink.callbacks")

MAX_BYTES = 16 * 1024
SEALED = "applink.callback"  # the seal's purpose: a body sealed here can't be read as anything else
ACK = {"statusCode": "S1000", "statusDetail": "Success"}


@dataclass(frozen=True)
class Kind:
    path: str
    job: str
    required: tuple[str, ...]
    key: tuple[str, ...]          # the dedupe key's fields (plan 2.3)
    app_id: bool = False          # the body carries applicationId
    password: bool = False        # the body carries the app's password
    address: str | None = None    # the field that holds a subscriber's address, for logs


KINDS = (
    Kind("sms/receive", "applink.sms_receive", ("applicationId", "sourceAddress", "message", "requestId"),
         ("requestId",), app_id=True, address="sourceAddress"),
    Kind("sms/report", "applink.sms_report", ("destinationAddress", "requestId", "deliveryStatus"),
         ("requestId", "deliveryStatus"), address="destinationAddress"),
    Kind("subscription/notify", "applink.subscription_notify", ("applicationId", "subscriberId", "status", "timeStamp"),
         ("subscriberId", "status", "timeStamp"), app_id=True, password=True, address="subscriberId"),
    Kind("caas/notify", "applink.caas_notify", ("externalTrxId", "statusCode"), ("externalTrxId", "statusCode")),
)

router = APIRouter(include_in_schema=False)


def _not_found() -> ApiProblem:
    return ApiProblem(404, "not_found", "Not found.")


def _same(given: str, expected: str) -> bool:
    return bool(expected) and hmac.compare_digest(given.encode(), expected.encode())


def _from_applink(request: Request, cfg: ApplinkSettings) -> bool:
    networks = cfg.callback_networks
    if networks is None:
        return True
    try:
        ip = ipaddress.ip_address(client_ip(request))
    except ValueError:
        return False
    return any(ip in net for net in networks)


async def _body(request: Request) -> bytes:
    length = request.headers.get("content-length", "")
    if length.isdigit() and int(length) > MAX_BYTES:
        raise ApiProblem(413, "invalid", "The body is too large.")
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > MAX_BYTES:
            raise ApiProblem(413, "invalid", "The body is too large.")
    return bytes(data)


def _why_not(kind: Kind, app: str, body: dict, password: object, cfg: ApplinkSettings) -> str | None:
    """Why this call isn't for us (it is then dropped), or None."""
    if any(not isinstance(body.get(f), str) or not body[f].strip() for f in kind.required):
        return "a required field is missing"
    creds = cfg.app(app)
    if kind.app_id and creds.app_id and not _same(body["applicationId"].strip(), creds.app_id):
        return "applicationId is another app's"
    expected = creds.password.get_secret_value()
    if kind.password and expected and not (isinstance(password, str) and _same(password, expected)):
        return "the password doesn't match"
    return None


def dedupe_key(app: str, kind: Kind, body: dict) -> str:
    """Keyed with PHONE_PEPPER, so a subscriber's address can't be read back from the job table."""
    natural = "\n".join(body[f].strip() for f in kind.key)
    pepper = auth_settings().secret("phone_pepper").encode()
    digest = hmac.new(pepper, f"{app}\n{kind.path}\n{natural}".encode(), hashlib.sha256).hexdigest()[:40]
    return f"applink:{app}:{kind.path}:{digest}"


def queue(db: Session, app: str, kind: Kind, body: dict) -> bool:
    """Queue a checked callback body (no password) as its job; False if it was a repeat."""
    key = dedupe_key(app, kind, body)
    payload = {"app": app, "key": key, "body": crypto.seal(json.dumps(body, sort_keys=True), purpose=SEALED)}
    _, new = enqueue_new(db, kind.job, payload, dedupe_key=key)
    return new


def _store(db: Session, app: str, kind: Kind, body: dict) -> bool:
    new = queue(db, app, kind, body)
    db.commit()
    return new


def deliver_mock(db: Session, client) -> int:
    """Queue what the mock would have posted back (mock mode and demo shops). The caller
    commits. Returns how many were queued."""
    if not isinstance(client, MockClient):
        return 0
    n = 0
    for app, path, body in client.drain():
        body = {k: v for k, v in body.items() if k != "password"}
        n += queue(db, app, next(k for k in KINDS if k.path == path), body)
    return n


def opened(payload: dict) -> dict:
    """The callback body a job was queued with."""
    return json.loads(crypto.unseal(payload["body"], purpose=SEALED))


def _route(kind: Kind):
    async def callback(app: str, secret: str, request: Request, db: Session = Depends(get_db)) -> JSONResponse:
        cfg = get_settings()
        if app not in ("core", "plus") or not _same(secret, cfg.callback_secret.get_secret_value()):
            raise _not_found()
        if not _from_applink(request, cfg):
            log.warning("callback %s/%s from an address not on APPLINK_CALLBACK_IPS", app, kind.path)
            raise _not_found()
        raw = await _body(request)
        try:
            body = json.loads(raw)
        except ValueError:
            body = None
        if not isinstance(body, dict):
            raise ApiProblem(400, "invalid", "The body must be a JSON object.")
        password = body.pop("password", None)  # never stored, never logged
        reason = _why_not(kind, app, body, password, cfg)
        where = tel.mask(body.get(kind.address)) if kind.address and isinstance(body.get(kind.address), str) else "-"
        if reason is not None:
            log.warning("callback %s/%s dropped (%s) for %s", app, kind.path, reason, where)
            return JSONResponse(ACK)
        new = await run_in_threadpool(_store, db, app, kind, body)
        log.info("callback %s/%s %s for %s", app, kind.path, "queued" if new else "repeat ignored", where)
        return JSONResponse(ACK)

    callback.__name__ = "applink_" + kind.path.replace("/", "_")
    router.add_api_route(f"/applink/{{app}}/{{secret}}/{kind.path}", callback, methods=["POST"])


for _kind in KINDS:
    _route(_kind)


# --- The jobs ---------------------------------------------------------------------------

@job("applink.subscription_notify", max_attempts=5)
def subscription_notify(db: Session, payload: dict) -> None:
    subscriptions.apply_notification(db, payload["app"], opened(payload), payload["key"])


@job("applink.caas_notify")
def caas_notify(db: Session, payload: dict) -> None:
    """A3.1 replaces this with the charge state machine."""
    log.info("callback caas/notify on %s arrived; handled from A3.1", payload.get("app"))


# applink.sms_receive is handled in family/join.py, applink.sms_report in sms.py.
