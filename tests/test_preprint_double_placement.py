"""Appendix B2 without the games whose target object starts in two places."""
import importlib.util
import math
from collections import defaultdict
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "paper/preprint-1/scripts/double_placement.py"
spec = importlib.util.spec_from_file_location("double_placement", SCRIPT)
dp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dp)


@pytest.fixture(scope="module")
def runs():
    return dp.load_runs()


def regression(runs, games, left, right):
    """Slope on a heating dummy with CR1 errors by floor plan, written without the pooling code of the script."""
    ds = defaultdict(list)
    for panel in runs.values():
        for game, arms in panel.items():
            if game not in games:
                ds[game].append(sum(s * (arms[a] is not None and arms[a] <= 20) for s, a in ((1, left), (-1, right))))
    rows = [(g.split("/")[1].rsplit("-", 1)[1], "pick_heat" in g, sum(v) / len(v)) for g, v in ds.items()]
    n, share, mean = len(rows), sum(h for _, h, _ in rows) / len(rows), sum(y for *_, y in rows) / len(rows)
    ss = n * share * (1 - share)
    slope = sum((h - share) * (y - mean) for _, h, y in rows) / ss
    scores = defaultdict(float)
    for plan, h, y in rows:
        scores[plan] += (h - share) * (y - mean - (h - share) * slope)
    g = len(scores)
    se = math.sqrt(g / (g - 1) * sum(v * v for v in scores.values())) / ss
    return slope, slope - 1.96 * se, slope + 1.96 * se


def test_contrasts_without_the_listed_games(runs):
    games = {r["game"] for r in dp.read_list()}
    assert len(games) == 17
    full, kept = dp.audit.pool(runs), dp.pool_without(runs, games)
    for left, right in (("placebo", "none"), ("retrieved_task", "placebo"), ("retrieved_task", "none")):
        for result, dropped in ((full, set()), (kept, games)):
            row = result[f"gap/{left}-{right}"]
            assert row["n"] == 600 - len(dropped)
            assert (row["diff"], row["low"], row["high"]) == pytest.approx(regression(runs, dropped, left, right))
    # What the text of Appendix B2 says in words.
    pn, ep, en = "gap/placebo-none", "gap/retrieved_task-placebo", "gap/retrieved_task-none"
    assert abs(full[pn]["diff"] - kept[pn]["diff"]) < .001 and kept[pn]["high"] < 0
    assert full[ep]["low"] < 0 < kept[ep]["low"]
    assert full[en]["high"] < 0 < kept[en]["high"]


def test_list_for_all_programs():
    rows = dp.read_list(dp.LIST_ALL)
    assert len(rows) == len({r["game"] for r in rows}) == 32 and len(dp.train_games()) == 1163
    short = {r["game"]: {k: r[k] for k in dp.FIELDS} for r in rows}
    assert all(short[r["game"]] == r for r in dp.read_list())
    others = [r["programs"] for r in rows if r["game"] not in {x["game"] for x in dp.read_list()}]
    assert {p: others.count(p) for p in set(others)} == {
        "ALFWORLD-LADDER-R4-V4": 12, "ALFWORLD-LADDER-R4-V6-W2": 2, "ALFWORLD-LADDER-R4-K0P": 1}


@pytest.mark.parametrize("path", [dp.LIST, dp.LIST_ALL])
def test_list_agrees_with_the_game_names(path):
    for row in dp.read_list(path):
        _, obj, _, receptacle, _ = row["game"].split("/")[1].split("-")
        types = row["receptacles"].split("+")
        assert row["object"] == obj and receptacle in types and len(types) > 1


def problem(*receptacles, goal="CoffeeMachineType"):
    facts = " ".join(f"(inReceptacle Mug_bar_1 {r}_1)" for r in receptacles)
    types = " ".join(f"(receptacleType {r}_1 {r}Type)" for r in receptacles)
    return (f"(:init {facts} {types} (objectType Mug_bar_1 MugType)) (:goal (and (inReceptacle ?o ?r) "
            f"(objectType ?o MugType) (receptacleType ?r {goal})))")


def test_rule_needs_two_places_and_the_goal_among_them():
    assert dp.places(problem("CounterTop", "CoffeeMachine")) == {"Mug_bar_1": ["CoffeeMachine", "CounterTop"]}
    assert not dp.places(problem("CoffeeMachine"))
    assert not dp.places(problem("CounterTop", "CoffeeMachine", goal="ShelfType"))
