"""The floor-plan addendum of ALFWORLD-API-HAIKU-HARD-V1 (issue #343) is computed by scripts/floor_plan_intervals.py."""
from __future__ import annotations

import importlib.util
import math
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("floor_plan_intervals", ROOT / "scripts" / "floor_plan_intervals.py")
FPI = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(FPI)


def test_addendum_matches_the_published_rows():
    assert FPI.main(["--check"]) == 0


def test_unit_level_interval_is_the_one_in_the_package():
    package = (FPI.ROWS.parent / "README.md").read_text(encoding="utf-8")
    _, out, _ = FPI.results()
    for a, b, _, r in out:
        half = FPI.Z_LAB * r["unit"]
        assert f"{r['mean']:+.3f} | [{r['mean'] - half:+.3f}, {r['mean'] + half:+.3f}]" in package, (a, b)


def test_one_game_per_plan_gives_the_independent_interval():
    diffs = [1, 0, -1, 1, 1, 0, 0, 1]
    r = FPI.compare(diffs, [str(i) for i in range(len(diffs))])
    assert r["plan"] == pytest.approx(r["unit"] * math.sqrt(8 / 7))


def test_identical_games_in_a_plan_widen_the_interval():
    # two copies of each plan's result carry no new information
    single = FPI.compare([1, 0, -1, 1], list("abcd"))
    double = FPI.compare([1, 1, 0, 0, -1, -1, 1, 1], list("aabbccdd"))
    assert double["plan"] == pytest.approx(single["plan"])
    assert double["plan"] > double["unit"]


def test_bootstrap_agrees_with_the_table():
    _, out, plans = FPI.results()
    for a, b, diffs, r in out:
        means = FPI.bootstrap(diffs, plans)
        for z, tail in ((FPI.Z95, 0.025), (FPI.Z_LAB, 0.05 / 3 / 2)):
            assert abs(FPI.percentile(means, tail) - (r["mean"] - z * r["plan"])) < 0.0035, (a, b)
            assert abs(FPI.percentile(means, 1 - tail) - (r["mean"] + z * r["plan"])) < 0.0035, (a, b)


def test_bad_unit_and_changed_file_are_rejected(tmp_path):
    with pytest.raises(ValueError):
        FPI.floor_plan("abc~train/pick_and_place_simple-Candle-None-Dresser/trial_T1")
    changed = tmp_path / "per_unit.csv"
    changed.write_bytes(FPI.ROWS.read_bytes().replace(b",1,", b",0,", 1))
    with pytest.raises(ValueError):
        FPI.load(changed)
