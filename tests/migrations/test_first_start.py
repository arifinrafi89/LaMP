"""The server's first start on a fresh, migrated database (build plan 4.4, 10.3): it adds the demo
shop and wipes nothing. It used to call load_seed, whose DROP TABLEs ran on a second connection
while the first still held a read lock, so on PostgreSQL the first deploy hung for ever."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

import app.main as main
from app.db.models import Base

BACKEND = Path(__file__).resolve().parents[2] / "backend"


def test_a_fresh_database_gets_the_demo_shop_and_keeps_its_schema(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'first.db').as_posix()}"
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "heads")
    eng = create_engine(url)
    monkeypatch.setattr(main, "engine", eng)
    monkeypatch.setattr(main, "SessionLocal", sessionmaker(bind=eng, expire_on_commit=False))

    def no_wipe(*_a, **_k):
        raise AssertionError("the first start must not drop or create tables: migrations own the schema")

    monkeypatch.setattr(Base.metadata, "drop_all", no_wipe)
    monkeypatch.setattr(Base.metadata, "create_all", no_wipe)

    main._seed_if_empty()
    with eng.connect() as c:
        assert c.scalar(text("SELECT count(*) FROM pharmacy")) == 1
        assert c.scalar(text("SELECT kind FROM pharmacy")) == "demo"
        assert c.scalar(text("SELECT count(*) FROM supplier")) > 0
        heads = {r[0] for r in c.execute(text("SELECT version_num FROM alembic_version"))}
    assert len(heads) == 2  # core and applink, still at head
    assert "alembic_version" in inspect(eng).get_table_names()

    main._seed_if_empty()  # every later start: a shop exists, so nothing happens
    with eng.connect() as c:
        assert c.scalar(text("SELECT count(*) FROM pharmacy")) == 1
