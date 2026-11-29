"""Chat tests: in-memory SQLite with the golden-number pharmacy, and the chat forced into
replay mode with an empty recordings folder, so no test ever calls OpenAI."""

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agents import chat, llm
from app.db.seed import load_seed
from app.db.session import get_db
from app.main import app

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


@pytest.fixture(autouse=True)
def replay_only(monkeypatch, tmp_path):
    monkeypatch.setattr(chat.settings, "llm_mode", "replay")
    monkeypatch.setattr(chat.settings, "openai_api_key", "")
    monkeypatch.setattr(chat, "REPLAY_DIR", tmp_path / "replay")
    monkeypatch.setattr(chat, "OFFLINE_SCRIPT", True)
    monkeypatch.setattr(llm, "SPEND_LOG", tmp_path / "spend.log")


def on_plus(db, pid: str = "green-life") -> None:
    """Ask is part of LaMP Plus (I3.1): the shop's owner, REGISTERED on the Plus app."""
    from app.auth import signin

    signin.mirror(db, "plus", f"tel:MOCKPLUS-{pid}", "REGISTERED", signin.shop_owner(db, pid).id)
    db.commit()


@pytest.fixture
def client(owner_headers):
    previous = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _get_db
    with TestSession() as s:
        load_seed(s, with_demo_captures=True)
    with TestSession() as s:
        on_plus(s)
        c = TestClient(app, headers=owner_headers(s))  # signed in as green-life's owner, on LaMP Plus
    yield c
    if previous is None:
        app.dependency_overrides.pop(get_db, None)
    else:
        app.dependency_overrides[get_db] = previous


@pytest.fixture
def db():
    with TestSession() as s:
        yield s
