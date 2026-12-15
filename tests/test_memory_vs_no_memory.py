"""README table "The same games against no memory": recomputed from the published per-game files."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("memory_vs_no_memory", ROOT / "scripts" / "memory_vs_no_memory.py")
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


def test_rt_swap_is_counted_to_the_end_of_the_game():
    games = MOD.outcomes("autolab-textcraft-api-haiku-rt-swap-v1", True)
    won = {arm: [game[arm]["won"] for game in games.values()] for arm in ("retrieved_task", "none")}
    assert (sum(won["retrieved_task"]), sum(won["none"])) == (238, 232)
    pairs = list(zip(won["retrieved_task"], won["none"], strict=True))
    assert (pairs.count((True, False)), pairs.count((False, True))) == (7, 1)


def test_readme_shows_the_recomputed_table(capsys):
    MOD.main()
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    block = readme.split("### The same games against no memory\n\n", 1)[1].split("\n\n", 1)[0]
    assert len(block.splitlines()) == 2 + 9
    assert capsys.readouterr().out.strip() == block


def test_a_package_with_two_seeds_is_refused(monkeypatch):
    monkeypatch.setattr(MOD, "LAB", ROOT / "tests" / "fixtures")
    with pytest.raises(ValueError, match="one row per game"):
        MOD.outcomes("autolab-synthetic-two-seeds", False)
