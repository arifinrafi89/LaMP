"""Safe retries (build plan 2.1; task I2.3). A POST the app may retry carries an
`Idempotency-Key` (a UUID). Within 48 hours, the same key with the same body gets the first
answer again, without doing the work twice; the same key with a different body is 422.
Keys belong to one shop: another shop's key is just a new key.

    hit = idempotency.replay(db, pid, key, route, request_hash)   # None, or the stored answer
    ...do the work...
    idempotency.remember(db, pid, key, route, request_hash, 200, answer)

or, for a route whose body is a model: the work runs once, and a retry gets its answer.

    def add_payment(pid, code, body, idempotency_key: str | None = idempotency.header(), db=...):
        out = idempotency.once(db, pid, idempotency_key, f"customers/{code}/payments", body, lambda: ...)
        db.commit()
        return out
"""
import hashlib
import json
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import Header
from fastapi.encoders import jsonable_encoder

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.problems import ApiProblem
from app.db.models import IdempotencyKey

WINDOW = timedelta(hours=48)
MAX_KEY = 100


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def checked(key: str | None) -> str | None:
    if key is None:
        return None
    key = key.strip()
    if not key or len(key) > MAX_KEY or not key.isprintable():
        raise ApiProblem(422, "invalid", "The Idempotency-Key header isn't valid.")
    return key


def request_hash(*parts: bytes | str) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p.encode() if isinstance(p, str) else p)
        h.update(b"\0")
    return h.hexdigest()


def replay(db: Session, pid: str, key: str | None, route: str, req_hash: str) -> dict | None:
    if key is None:
        return None
    row = db.scalar(select(IdempotencyKey).where(IdempotencyKey.pharmacy_id == pid, IdempotencyKey.key == key,
                                                 IdempotencyKey.created_at >= _now() - WINDOW))
    if row is None:
        return None
    if row.route != route or row.request_hash != req_hash:
        raise ApiProblem(422, "invalid", "This Idempotency-Key was already used for a different request.")
    return row.response


def remember(db: Session, pid: str, key: str | None, route: str, req_hash: str, status: int, response: dict) -> None:
    """Keep the answer. A key that has expired is replaced; old keys of this shop are pruned."""
    if key is None:
        return
    now = _now()
    db.execute(delete(IdempotencyKey).where(IdempotencyKey.pharmacy_id == pid, IdempotencyKey.created_at < now - WINDOW))
    try:
        with db.begin_nested():
            db.add(IdempotencyKey(pharmacy_id=pid, key=key, route=route, request_hash=req_hash, status_code=status,
                                  response=response, created_at=now))
            db.flush()
    except IntegrityError:  # the same retry raced this one and won: its answer stands
        pass


def header():
    """The `Idempotency-Key` header parameter, for a route's signature."""
    return Header(default=None, alias="Idempotency-Key",
                  description="A UUID from the app: a retry with it gets the first answer.")


def once(db: Session, pid: str, key: str | None, route: str, body: Any, work: Callable[[], Any],
         status: int = 201) -> Any:
    """Run `work` once per key: a retry with the same key and body gets the first answer, a
    different body 422. Without a key, `work` simply runs. The caller commits."""
    key = checked(key)
    req_hash = request_hash(route, json.dumps(jsonable_encoder(body), sort_keys=True, default=str))
    if (again := replay(db, pid, key, route, req_hash)) is not None:
        return again
    out = work()
    remember(db, pid, key, route, req_hash, status, jsonable_encoder(out))
    return out
