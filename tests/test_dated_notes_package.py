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


def test_chart_follows_the_data():
    chart = load("make_chart")
    for theme in chart.THEMES:
        assert (PACKAGE / f"chart-{theme}.svg").read_text(encoding="utf-8") == chart.chart(theme)


def test_readme_follows_the_data():
    check, readme = load("check"), (PACKAGE / "README.md").read_text(encoding="utf-8").replace("−", "-")
    _, _, plays = check.load()
    _, shares, pairs = check.numbers(plays, False)
    labels = ("no dates, mixed", "no dates, oldest first", "no dates, newest first", "dates, mixed", "dates, oldest first", "dates, newest first",
              "only the current notes")
    for label, version in zip(labels, check.VERSIONS, strict=True):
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
