"""In-memory SQLite database with the seed pharmacy, for API tests."""

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.seed import load_seed
from app.db.session import get_db
from app.main import app

# SQLite in memory by default; set TEST_DATABASE_URL to run against PostgreSQL, e.g.
# postgresql+psycopg://lamp:lamp@localhost:5432/lamp_test
_url = os.environ.get("TEST_DATABASE_URL", "sqlite://")
engine = (create_engine(_url, connect_args={"check_same_thread": False}, poolclass=StaticPool)
          if _url.startswith("sqlite") else create_engine(_url))
TestSession = sessionmaker(bind=engine, expire_on_commit=False)


def _get_db():
    db = TestSession()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = _get_db



@pytest.fixture
def anon():
    """A fresh seed and a client that hasn't signed in."""
    with TestSession() as s:
        load_seed(s, with_demo_captures=True)
    return TestClient(app)


@pytest.fixture
def client(anon, owner_headers):
    """Signed in as the owner of green-life, on LaMP Plus (the same client as `anon`, now
    carrying the owner's bearer token). Lender calls pass headers=lender_headers(...)."""
    with TestSession() as s:
        on_plus(s)
        anon.headers.update(owner_headers(s))
    return anon


def on_plus(db, pid: str = "green-life") -> None:
    """Cash, Plan, Approvals and Ask are LaMP Plus screens: the shop's owner, REGISTERED on the
    Plus app (what the subscription notification would leave)."""
    from app.auth import signin

    signin.mirror(db, "plus", f"tel:MOCKPLUS-{pid}", "REGISTERED", signin.shop_owner(db, pid).id)
    db.commit()


@pytest.fixture
def api_db():
    """A session on the API tests' database."""
    with TestSession() as s:
        yield s


@pytest.fixture
def free_plan(client):
    """The `client`, back on the free plan: green-life's owner has no Plus mirror row."""
    from sqlalchemy import delete

    from app.applink.models import Subscriber

    with TestSession() as s:
        s.execute(delete(Subscriber).where(Subscriber.app == "plus"))
        s.commit()
    return client
