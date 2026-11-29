"""The judges' demo shop on Render shows the proposal's figures (plan 10.5, 11.1, 11.2).

The golden numbers (docs/GOLDEN_NUMBERS.md: "Short BDT 19,000 on 26 Oct") are the seed plus
its three confirmed demo captures. The server loads those captures into the demo shop only
when DEMO_RESET_WITH_CAPTURES is true: at the first start, at "Reset demo" and at the nightly
reseed. Without it the demo shows BDT 14,380, and the proposal and the video disagree with it.
deploy/smoke-image.sh checks the same figure on the built image.
"""

import re
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.seed import load_seed
from app.engines import get_forecast

RENDER_YAML = Path(__file__).resolve().parents[2] / "render.yaml"


def _render_env() -> dict[str, str]:
    """The plain `value:` settings of render.yaml's envVars (secrets are `sync: false`)."""
    text = RENDER_YAML.read_text(encoding="utf-8")
    pairs = re.findall(r"- key: (\w+)\s*\n\s*value: \"?([^\"\s#]*)\"?", text)
    return dict(pairs)


def test_render_loads_the_demo_captures():
    env = _render_env()
    assert env.get("DEMO_ENABLED") == "true"
    assert env.get("DEMO_RESET_WITH_CAPTURES") == "true", (
        "the judges' demo would show 'Short BDT 14,380', not the proposal's BDT 19,000")


def _short_day(with_demo_captures: bool) -> dict:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    with sessionmaker(bind=engine)() as s:
        load_seed(s, with_demo_captures=with_demo_captures)
        first = get_forecast(s, "green-life").shortfalls[0]
    return {"date": first.date.isoformat(), "amount": first.amount}


def test_the_captures_make_the_golden_short_day():
    assert _short_day(True) == {"date": "2026-10-26", "amount": 19_000}
    assert _short_day(False) == {"date": "2026-10-26", "amount": 14_380}
