from pathlib import Path
import runpy

import pytest

pytest.importorskip("numpy")

ROOT = Path(__file__).resolve().parents[1]
MODULE = runpy.run_path(str(ROOT / "scripts" / "alfworld_memory_gate" / "replay.py"))
Case = MODULE["Case"]


def case(unit, study, floor, best, tokens=160):
    return Case(study, unit, "simple", floor, best, best, tokens, 0, 1)


def test_scoring_excludes_both_the_study_and_the_floor_partition():
    plan = {"folds": 5, "split_salt": "test-floor"}
    fold_for = MODULE["fold_for"]
    scored_floor = 7
    held = fold_for(scored_floor, plan)
    other = next(f for f in range(8, 100) if fold_for(f, plan) != held)
    cases = [
        case("score", "held", scored_floor, 1),
        case("same_room", "source", scored_floor, 0.5),
        case("same_study", "held", other, 0.5),
        case("fit", "source", other, 0.5),
    ]
    train, test = MODULE["split_cases"](cases, "held", held, plan)
    assert [c.unit for c in train] == ["fit"]
    assert [c.unit for c in test] == ["score"]


def test_policy_and_random_reference_reserve_the_same_number_of_notes_in_every_cell():
    plan = {"memory_token_bin": 128, "tie_salt": "test-tie"}
    cases = [
        case("cutoff", "v6", 1, 1, 130),
        case("preferred", "v6", 2, 0.5, 180),
        case("different_size", "v6", 3, 0.5, 390),
    ]
    selected, cells = MODULE["allocate"](cases, {"cutoff": 0.1, "preferred": 0.9,
                                                "different_size": 0.9}, plan)
    assert selected["ridge"] == {"preferred": 1, "cutoff": 0, "different_size": 0}
    for group in cells.values():
        for policy in selected.values():
            assert sum(policy[c.unit] for c in group) == sum(c.exact for c in group)


def test_grouped_interval_when_every_floor_has_the_same_mean():
    cases = [case("a", "v5b", 1, 0.5), case("b", "v6", 1, 0.6),
             case("c", "v6-w2", 2, 0.7)]
    limits = MODULE["cluster_interval"](cases, [-0.01, -0.03, -0.02],
                                         {"bootstrap_samples": 50, "bootstrap_seed": 1})
    assert limits == pytest.approx([-2.0, -2.0])
