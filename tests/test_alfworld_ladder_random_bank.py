import importlib.util
import itertools
import pathlib

LADDER_DIR = pathlib.Path(__file__).resolve().parents[1] / "tools" / "alfworld_ladder"
SPEC = importlib.util.spec_from_file_location("ladder_random_bank_tests", LADDER_DIR / "random_bank.py")
random_bank = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(random_bank)


def test_candidate_sets_are_seeded_unique_and_cover_whole_small_bank():
    candidates = random_bank.seeded_candidate_indices(
        6, task="valid_seen/example/trial_1", seed=17, k=2, candidate_count=15
    )
    assert candidates == random_bank.seeded_candidate_indices(
        6, task="valid_seen/example/trial_1", seed=17, k=2, candidate_count=15
    )
    assert len(candidates) == 15
    assert all(len(set(candidate)) == 2 for candidate in candidates)
    assert {tuple(sorted(candidate)) for candidate in candidates} == set(itertools.combinations(range(6), 2))


def test_candidate_sample_changes_with_seed():
    first = random_bank.seeded_candidate_indices(
        12, task="train/example/trial_1", seed=1, k=2, candidate_count=20
    )
    second = random_bank.seeded_candidate_indices(
        12, task="train/example/trial_1", seed=2, k=2, candidate_count=20
    )
    assert first != second


def test_closest_length_positions_are_stable_and_nearest_first():
    assert random_bank.closest_length_positions([95, 101, 110, 99], 100, limit=2) == (1, 3)
    assert random_bank.closest_length_positions([], 100) == ()


def test_candidate_sampler_rejects_insufficient_bank_and_invalid_counts():
    try:
        random_bank.seeded_candidate_indices(1, task="task", seed=1, k=2)
    except ValueError as exc:
        assert "distinct entries" in str(exc)
    else:
        raise AssertionError("an undersized bank must fail closed")

    try:
        random_bank.seeded_candidate_indices(4, task="task", seed=1, candidate_count=0)
    except ValueError as exc:
        assert "candidate_count" in str(exc)
    else:
        raise AssertionError("a zero candidate count must be rejected")
