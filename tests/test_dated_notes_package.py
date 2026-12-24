"""The dated-notes package: the chart and the README follow the data, and check.py notices wrong data."""
import importlib.util
import json
import re
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "data/lab/alfworld-dated-notes-217-qwen3-4b"


def load(name, folder=PACKAGE):
    spec = importlib.util.spec_from_file_location(f"dated_notes_{name}", folder / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def copy(tmp_path):
    folder = tmp_path / "a/b" / PACKAGE.name
    shutil.copytree(PACKAGE, folder, ignore=shutil.ignore_patterns("__pycache__"))
    module = load("check", folder)
    module.AGENT = load("check").AGENT
    return folder, module


def test_check_passes(copy):
    copy[1].main()


def change(path, old, new):
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


@pytest.mark.parametrize("name, old, new", [("per_play.csv", ",current,", ",old,"), ("per_play.csv", ",dated_mixed,", ",dated_newest_first,"),
                                            ("numbers.txt", "+71.1", "+71.2"), ("notes.jsonl", "- Day ", "- Day 1"),
                                            ("games.jsonl", "Your task is to: ", "Your task is to:  ")])
def test_check_notices_a_change(copy, name, old, new):
    change(copy[0] / name, old, new)
    with pytest.raises(SystemExit):
        copy[1].main()


def test_check_notices_an_old_place_that_holds_the_object(copy):
    path = copy[0] / "games.jsonl"
    games = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    note = next(n for n in map(json.loads, (copy[0] / "notes.jsonl").read_text(encoding="utf-8").splitlines()) if n["task"] == games[0]["task"])
    games[0]["where"][note["object"] + " 9"] = [note["old"][0]]
    path.write_text("".join(json.dumps(g) + "\n" for g in games), encoding="utf-8")
    with pytest.raises(SystemExit):
        copy[1].main()


def edit_note(folder, edit):
    path = folder / "notes.jsonl"
    notes = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    edit(next(n for n in notes if n["moves"] == 4))
    path.write_text("".join(json.dumps(n) + "\n" for n in notes), encoding="utf-8")


def test_check_notices_a_history_that_was_not_shown(copy):
    """Only the description of the history changes, not the prompt."""
    games, _, _ = copy[1].load()

    def edit(n):
        free = {p for a in games[n["task"]]["admissible"] if a.startswith("go to ") for p in [a[6:]]} - set(n["all_true_places"]) - set(n["old"])
        n["old"][0] = n["history"][0][1] = sorted(free)[0]
    edit_note(copy[0], edit)
    with pytest.raises(SystemExit, match="dated notes of the object"):
        copy[1].main()


def test_check_notices_a_missing_true_place(copy):
    edit_note(copy[0], lambda n: n["all_true_places"].append("shelf 99"))
    with pytest.raises(SystemExit, match="true places"):
        copy[1].main()


def test_no_notes_is_judged_against_both_histories():
    check = load("check")
    _, notes, plays = check.load()
    _, shares, _ = check.numbers(notes, plays, False)
    moved = sum(notes[t, 1]["current"] != notes[t, 4]["current"] for t, m in notes if m == 1 and "look_at_obj" not in t)
    assert (moved, round(1.8 * shares[1, "none"]["current"]), round(1.8 * shares[4, "none"]["current"])) == (45, 15, 9)


def test_chart_follows_the_data():
    chart = load("make_chart")
    for theme in chart.THEMES:
        assert (PACKAGE / f"chart-{theme}.svg").read_text(encoding="utf-8") == chart.chart(theme)


def test_readme_follows_the_data():
    check, readme = load("check"), (PACKAGE / "README.md").read_text(encoding="utf-8").replace("−", "-")
    _, notes, plays = check.load()
    _, shares, pairs = check.numbers(notes, plays, False)
    labels = ("no notes", "no dates, mixed", "no dates, oldest first", "no dates, newest first", "dates, mixed", "dates, oldest first", "dates, newest first",
              "only the current notes")
    for label, version in zip(labels, ("none", *check.VERSIONS), strict=True):
        one, four = shares[1, version], shares[4, version]
        old = "–" if version == "current_only" else f"{four['old']:.1f}%"
        assert f"| {label} | {one['current']:.1f}% | {four['current']:.1f}% | {old} | {four['other']:.1f}% |" in readme
    rows = re.findall(r"^\| \d\. .*?\| \**([+-][\d.]+)\** \[(-?[\d.]+), (-?[\d.]+)\] \| (difference|open|the same) \|$", readme, re.M)
    assert len(rows) == 4
    for (d, low, high, verdict), (name, _, _) in zip(rows, check.PAIRS, strict=True):
        a = pairs[4, name]
        assert (d, low, high) == (f"{a[0]:+.1f}", f"{a[1]:.1f}", f"{a[2]:.1f}")
        far = (a[1] > 0 or a[2] < 0) and abs(a[0]) >= 10
        assert verdict == ("difference" if far else "the same" if a[1] >= -10 and a[2] <= 10 else "open")
    assert (sum(int(r["answers"]) for r in plays), sum(int(r["invalid_answers"]) for r in plays), sum(int(r["truncated_answers"]) for r in plays)) == (4006, 160, 132)


def test_first_or_last_note():
    check, counts = load("check"), []
    _, notes, plays = check.load()
    for version in check.VERSIONS[:3]:
        n = 0
        for r in plays:
            if r["version"] == version and r["moves"] == "4" and "look_at_obj" not in r["task"]:
                note = notes[r["task"], 4]
                places = [x.split(" was at ")[1][:-1] for x in note["notes"][version] if x.startswith(f"- The {note['object']} was at ")]
                assert len(places) == 5
                n += r["went_to"] in (places[0], places[-1])
        counts.append(n)
    assert counts == [119, 127, 124]
