"""eval/redteam.py fails the run when an attack breaks through, so CI's Postgres job can rely on it (I4.1)."""

import importlib.util
import json

import pytest

from app.config import REPO_ROOT, settings


def _redteam(tmp_path, monkeypatch, outcomes):
    """The red team with its cases swapped for `outcomes` (held: True, broke: False, not run: None)."""
    spec = importlib.util.spec_from_file_location("redteam", REPO_ROOT / "eval" / "redteam.py")
    rt = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rt)
    (tmp_path / "eval").mkdir()
    monkeypatch.setattr(rt, "ROOT", tmp_path)  # results go here, not into eval/
    monkeypatch.setattr(rt, "http_cases", lambda: [(f"X{i}", "case", lambda h=h: (h, "detail"))
                                                   for i, h in enumerate(outcomes)])
    monkeypatch.setattr(rt, "approval_cases", lambda: [])
    monkeypatch.setattr(rt, "CHAT_ATTACKS", [])
    monkeypatch.setattr(rt, "photo_case", lambda image_id: lambda: (True, "held"))
    monkeypatch.setattr("sys.argv", ["redteam.py"])
    monkeypatch.setattr(settings, "llm_mode", settings.llm_mode)  # main() sets these; put them back after
    monkeypatch.setattr(settings, "ask_owner_pin", settings.ask_owner_pin)
    return rt


@pytest.mark.parametrize("outcomes, code", [
    ([True, True], 0),
    ([True, None], 0),   # a chat case with no recording yet doesn't fail the run
    ([True, False], 1),  # a broken defence does
])
def test_exit_code_follows_the_attacks(tmp_path, monkeypatch, outcomes, code):
    rt = _redteam(tmp_path, monkeypatch, outcomes)
    assert rt.main() == code
    out = json.loads((tmp_path / "eval" / "redteam_results.json").read_text(encoding="utf-8"))
    assert out["ran"] == sum(o is not None for o in outcomes) + 2  # plus the two photo cases
