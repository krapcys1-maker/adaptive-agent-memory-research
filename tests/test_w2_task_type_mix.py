"""scripts/w2_task_type_mix.py reproduces the published effects and the numbers of the W2 task-mix note."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("w2_task_type_mix", ROOT / "scripts" / "w2_task_type_mix.py")
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)


def test_numbers_of_the_note():
    r = M.analyse()
    assert r["mix"] == {"pick_two_obj_and_place": 122, "pick_and_place_simple": 54, "pick_clean_then_place_in_recep": 30}
    assert round(r["w2"]["effect"], 6) == 0.043689                     # published primary of the W2 package
    assert round(r["earlier"]["V6"]["published"], 3) == 0.130
    assert round(r["earlier"]["V5B"]["published"], 6) == 0.169154
    note = (ROOT / "docs/11-research-laboratory/2026-12-13-w2-task-type-mix.md").read_text(encoding="utf-8")

    def f(x):
        return f"{x:+.3f}".replace("-", "−")
    for e in r["earlier"].values():
        assert f"{f(e['reweighted'])} [{f(e['ci'][0])}, {f(e['ci'][1])}]" in note
        assert f"{f(e['w2_minus'])} [{f(e['w2_minus_ci'][0])}, {f(e['w2_minus_ci'][1])}]" in note
    for name, types in r["by_type"].items():
        row = next(x for x in note.splitlines() if x.startswith(f"| {name.split(' ')[0]} | ") and " of " in x)
        for n, gains, losses in types.values():
            assert f"{gains} / {losses} of {n}" in row


def test_weighted_mean():
    assert M.weighted({"a": [1, 0], "b": [0, -1]}, {"a": 3, "b": 1}) == (3 * 0.5 - 0.5) / 4
