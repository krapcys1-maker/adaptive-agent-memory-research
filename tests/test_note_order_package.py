"""The note-order package: README, chart and other pages follow the data, and check.py notices wrong data."""
import csv
import gzip
import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "data/lab/alfworld-note-order-180-qwen3-4b"


def load(name):
    spec = importlib.util.spec_from_file_location(f"note_order_{name}", PACKAGE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = load("check")


@pytest.fixture(scope="module")
def data():
    return check.load()


def test_check_passes(data):
    check.check(*data)
    assert (PACKAGE / "numbers.txt").read_text(encoding="utf-8") == check.numbers(*data[1:])


def test_the_program_of_the_run_gives_the_same_report(data, tmp_path):
    spec = importlib.util.spec_from_file_location("dated_notes_first_move", ROOT / "tools/alfworld_ladder/dated_notes/first_move.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    out = tmp_path / "plays.jsonl"
    out.write_text("".join(json.dumps({**p, "settings": {}}) + "\n" for p in data[2]), encoding="utf-8")
    found = re.findall(r"([+-]\d+\.\d) \[([+-]\d+\.\d), ([+-]\d+\.\d)\]", "\n".join(tool.report(out)))
    assert len(found) == 7 and found == re.findall(r"([+-]\d+\.\d) \[([+-]\d+\.\d), ([+-]\d+\.\d)\]", check.numbers(*data[1:]))


def first(plays, version, result):
    return next(p for p in plays if p["version"] == version and p["result"] == result)


def other_place(plays):
    p = first(plays, "undated_mixed", "old")
    p["result"] = "current"


def swap_versions(plays):
    a, b = [p for p in plays if p["task"] == plays[0]["task"] and p["repeat"] == 1 and p["version"] in ("latest_marked_mixed", "undated_mixed")]
    a["version"], b["version"] = b["version"], a["version"]


def other_answer(plays):
    p = first(plays, "dated_mixed", "current")
    p["answers"][-1]["text"] = "<action>look</action>"


@pytest.mark.parametrize("edit, message", [
    (other_place, "result of"), (swap_versions, "prompt of"), (other_answer, "answer of"),
    (lambda plays: plays[0]["answers"][0].update(seed=1), "answer of"),
    (lambda plays: plays.append(plays[0]), "plays missing or twice"),
    (lambda plays: plays[0].update(order=plays[1]["order"]), "order"),
    (lambda plays: first(plays, "dated_mixed", "current").update(went_to="nowhere 1"), "place of"),
])
def test_check_notices_a_change(data, edit, message):
    plays = json.loads(json.dumps(data[2]))
    edit(plays)
    with pytest.raises(SystemExit, match=message):
        check.check(data[0], data[1], plays)


def test_known_versions_have_the_prompts_of_the_first_study(data):
    with (ROOT / "data/lab/alfworld-dated-notes-217-qwen3-4b/per_play.csv").open(encoding="utf-8", newline="") as f:
        before = {(r["task"], r["version"]): r["first_prompt_sha256"] for r in csv.DictReader(f) if r["moves"] == "4"}
    known = [p for p in data[2] if p["version"] in ("undated_mixed", "undated_oldest_first", "dated_mixed", "dated_oldest_first")]
    assert len(known) == 1440 and all(before[p["task"], p["version"]] == p["first_prompt_sha256"] for p in known)
    assert len({p["first_prompt_sha256"] for p in data[2]}) == 1440


def test_chart_follows_the_data():
    chart = load("make_chart")
    for theme in chart.THEMES:
        assert (PACKAGE / f"chart-{theme}.svg").read_text(encoding="utf-8") == chart.chart(theme)


def test_readme_follows_the_data(data):
    _, notes, plays = data
    readme, text = (PACKAGE / "README.md").read_text(encoding="utf-8").replace("−", "-"), check.numbers(notes, plays)
    label = {"undated_mixed": "no dates, mixed", "undated_oldest_first": "no dates, oldest first", "order_said_oldest_first": "no dates, oldest first, and it says so",
             "order_said_newest_first": "no dates, newest first, and it says so", "latest_marked_mixed": 'no dates, mixed, "(latest note)" on one note',
             "dated_mixed": "dates, mixed", "dated_oldest_first": "dates, oldest first", "dated_mixed_no_warning": "dates, mixed, no warning that notes can be out of date"}
    share = {}
    for v, name in label.items():
        c, o, e, lo, hi = re.search(rf"^{v} +current +([\d.]+) old +([\d.]+) other +([\d.]+) none +0\.0 \| current \[([\d.]+), ([\d.]+)\]", text, re.M).groups()
        assert f"| {name} | {c}% | {lo} to {hi} | {o}% | {e}% |" in readme
        share[v] = c
    for v, name in {**label, "latest_marked_mixed": "no dates, mixed, latest note marked", "dated_mixed_no_warning": "dates, mixed, no warning"}.items():
        assert re.search(rf"^\| {name} \| \**\d+%\** \| \**{share[v]}%\** \|$", readme, re.M), v
    found = re.findall(r"^\| \d\. .*?\| \**([+-][\d.]+)\** \[(-?[\d.]+), (-?[\d.]+)\] \| (difference|open|the same) \|$", readme, re.M)
    wanted = re.findall(r"^\d\. .*?([+-][\d.]+) \[([+-][\d.]+), ([+-][\d.]+)\]  (.+)$", text, re.M)
    assert len(found) == 4 and [(a, float(b), float(c), d) for a, b, c, d in found] == [(a, float(b), float(c), d) for a, b, c, d in wanted]
    for a, b, c in re.findall(r"^(?:dates - no|order said:|latest note marked - no).*?([+-][\d.]+) \[([+-][\d.]+), ([+-][\d.]+)\]$", text, re.M):
        assert f"{a} [{b.lstrip('+')}, {c.lstrip('+')}]" in readme
    for v, name in (("order_said_oldest_first", "oldest first"), ("order_said_newest_first", "newest first")):
        assert f"| {name}, and it says so | " + " | ".join(map(str, check.visited(notes, plays, v))) + " |" in readme
    answers = [x for p in plays for x in p["answers"]]
    assert (len(answers), sum(not x["valid"] for x in answers), sum(x["finish"] == "length" for x in answers)) == (3571, 231, 202)
    assert "115 plays went to the place of the oldest note, the last in the list; in 94 of them" in text
    for page in ("README.md", "docs/questions/outdated-memory.md"):
        page = (ROOT / page).read_text(encoding="utf-8")
        assert all(f"{share[v]}%" in page for v in ("undated_oldest_first", "order_said_oldest_first", "order_said_newest_first", "dated_oldest_first"))


def test_the_quoted_answer_is_there(data):
    quote = "Since the notes are listed from newest to oldest, the most recent valid location is drawer 10. The next most recent is drawer 8, then drawer 5, then sidetable 1, then bed 1."
    assert sum(quote in p["answers"][-1]["text"] for p in data[2] if p["version"] == "order_said_newest_first" and p["result"] == "old") == 1


def test_the_archive_has_no_date_inside():
    assert gzip.compress(gzip.decompress((PACKAGE / "plays.jsonl.gz").read_bytes()), 9, mtime=0)[4:8] == (PACKAGE / "plays.jsonl.gz").read_bytes()[4:8] == bytes(4)
