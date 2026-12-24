"""The chart and the buttons at the top of the README come from the published plays, and the table shows the same numbers."""
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import make_front_chart as front  # noqa: E402


def test_the_files_are_current():
    for path, text in front.files().items():
        assert path.read_bytes() == text.encode("utf-8"), f"{path.name}: run python scripts/make_front_chart.py"


def test_the_table_shows_the_counted_shares():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert front.table() in readme, "copy the rows printed by python scripts/make_front_chart.py"
    for path in front.files():
        if path.name != "front-dark.svg":
            assert f'src="assets/promo/{path.name}"' in readme
    assert 'srcset="assets/promo/front-dark.svg"' in readme


def test_the_counts_match_the_package_text():
    """Wins within 20 steps as printed in the package README, written by the study's own check script."""
    got = front.shares("data/lab/alfworld-confirm-285-qwen35-9b/per_episode.csv", 285)
    assert [round(got[arm] * 855 / 100) for arm in front.ARMS] == [400, 416, 580, 649]


def test_a_missing_play_is_refused(monkeypatch):
    rows = [(f"g{i}", r, arm, 5.0) for i in range(2) for arm in front.ARMS for r in "123"]
    monkeypatch.setattr(front, "plays", lambda path: rows)
    assert front.shares("x", 2)["none"] == 100.0
    monkeypatch.setattr(front, "plays", lambda path: rows[1:])
    with pytest.raises(ValueError, match="5 plays"):
        front.shares("x", 2)
    twice = [rows[1], *rows[1:]]                       # a copy of repeat 2 in place of the missing repeat 1
    monkeypatch.setattr(front, "plays", lambda path: twice)
    with pytest.raises(ValueError, match="repeats 1 to 3"):
        front.shares("x", 2)
