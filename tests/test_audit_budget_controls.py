"""Cross-check public counts and fail closed on broken pairing."""
import pytest

from scripts import audit_budget_controls as audit


@pytest.fixture(scope="module")
def result():
    return audit.report()


def test_pooled_unique_games_and_comparator_identity(result):
    for group, n, floors in [("heat", 99, 26), ("other", 501, 105)]:
        row = result["pooled"]
        pn = row[group + "/placebo-none"]
        rp = row[group + "/retrieved_task-placebo"]
        rn = row[group + "/retrieved_task-none"]
        assert (pn["n"], pn["floors"]) == (n, floors)
        assert rn["diff"] == pytest.approx(rp["diff"] + pn["diff"])
    assert row["heat/placebo-none"]["diff"] == pytest.approx((-9/3 - 13/3 - 9/3 - 14) / 99)
    assert row["heat/retrieved_task-none"]["diff"] == pytest.approx((3/3 + 7/3 + 4/3 - 4) / 99)


def test_heating_gap_equals_the_contributed_check(result):
    """Same numbers as data/contrib/kangtegong-heating-baseline-2026-12, written separately."""
    want = {"placebo-none": (-.250, -.345, -.154), "retrieved_task-placebo": (.119, -.007, .245),
            "retrieved_task-none": (-.131, -.246, -.016)}
    for name, values in want.items():
        row = result["pooled"]["gap/" + name]
        assert (row["diff"], row["low"], row["high"]) == pytest.approx(values, abs=6e-4)
        assert row["n"] == 600


def test_late_wins_are_not_early_failures_forever(result):
    h = result["haiku"]
    assert h["transitions"]["retrieved_task"] == dict(only=56, caught=33, still_missing=23)
    assert h["transitions"]["none"]["only"] == 19
    assert h["steps"]["retrieved_self"]["common_n"] == 137
    assert h["none_at_limit"] == 45
    for name, loss in (("haiku", 21), ("qwen", 38)):
        stats = result[name]
        assert stats["change"]["type_rule_bare"]["diff"] == pytest.approx(loss / 300)
        for curve in stats["curve"].values():
            assert len(curve) == 50 and sorted(curve) == curve
    assert result["textcraft"]["curve"]["retrieved_task"] == [49, 190, 223, 234, 238]
    assert result["textcraft"]["curve"]["placebo"] == [19, 130, 181, 212, 227]


def test_round_before_aggregating_and_validate_panel():
    rows = [dict(unit="a~task", arm=a, solved=1, won_step=7, steps=7, expert_steps=5,
                 horizon=10, budget=7, api_step0_input_tokens=20) for a in audit.ARMS[audit.TC]]
    panel, experts, _ = audit.parse(audit.TC, rows, 1)
    assert audit.textcraft(panel, experts)["curve"]["none"] == [0, 1, 1, 1, 1]
    for bad in [rows[:-1], rows + rows[:1], [dict(rows[0], solved=0)] + rows[1:],
                [dict(rows[0], budget=6)] + rows[1:], [dict(rows[0], won_step=None)] + rows[1:]]:
        with pytest.raises(ValueError):
            audit.parse(audit.TC, bad, 1)


def test_cluster_groups_games_by_floor():
    c = audit.cluster({"train/a-3/x": 1, "train/b-3/y": 1, "train/c-4/z": -1, "train/d-4/w": -1})
    assert c == dict(n=4, floors=2, diff=0, low=-1.96, high=1.96)
