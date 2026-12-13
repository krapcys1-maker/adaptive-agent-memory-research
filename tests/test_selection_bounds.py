from scripts import audit_selection_bounds as b
from scripts.openalex_memory_review import merge


def test_conflicting_cases_and_ties():
    pairs = {"a": (1, 0), "b": (0, 1), "c": (1, 1), "d": (0, 0)}
    assert b.bound(pairs, lambda _: 0) == dict(groups=1, mixed=1, wins=2, missed=1)
    assert b.bound(pairs, lambda g: g)["wins"] == 3


def test_public_selection_bounds():
    rows = b.report()
    assert rows["qwen/50"]["expert_only"] == 41
    assert rows["qwen/50"]["bare_only"] == 39
    for row in rows.values():
        upper = 300 - row["neither"]
        assert row["constant"]["wins"] <= row["type"]["wins"] <= upper
        assert row["goal"]["groups"] == 232
        assert len(row["cup_first_wins_expert_bare"]) == 3
        for key in ("constant", "type", "goal", "per_game"):
            assert row[key]["wins"] + row[key]["missed"] == upper


def test_openalex_provenance_without_network():
    work = dict(id="W1", title="Example", doi="https://doi.org/10.1/AB",
                is_retracted=False, publication_date="2026-01-01")
    rows = {}
    merge(rows, "a", [dict(work, is_retracted=True), work])
    merge(rows, "b", [dict(work, doi=work["doi"].lower()), dict(work, doi=None, id="W2")])
    assert len(rows) == 2
    assert rows[work["doi"].lower()][-1] == ["a:2", "b:1"]
    assert rows["w2"][-1] == ["b:2"]
