"""The old-lesson package: README, chart and other pages follow the data, and check.py notices wrong data."""
import copy
import hashlib
import importlib.util
import itertools
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "data/lab/alfworld-old-lesson-121-qwen3-4b"


def load(name):
    spec = importlib.util.spec_from_file_location(f"old_lesson_{name}", PACKAGE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = load("check")


def agent_without_bytecode():
    """This runs while pytest collects the tests, and the tests of the v6 folder allow no __pycache__ there."""
    before, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        return check.whole_games.first_move.agent()
    finally:
        sys.dont_write_bytecode = before


AGENT = agent_without_bytecode()


@pytest.fixture(scope="module")
def data():
    return check.load()


@pytest.fixture(scope="module")
def numbers(data):
    return check.numbers(data[1], data[2])


def test_check_passes(capsys):
    check.main()
    assert "OK: 121 sets of notes, 1210 first prompts" in capsys.readouterr().out


def drop_a_current_note(n):
    n["notes"]["deleted"].pop()


def old_place_that_is_true(n):
    x = next(x for x in n["notes"]["whole_history"] if "That day" in x)
    place = re.search(r" was at ([a-z]+ \d+)\.", x)[1]
    n["notes"]["whole_history"] = [y.replace(f"was at {place}. That day", f"was at {n['current']}. That day") for y in n["notes"]["whole_history"]]


def lesson_left_in_the_control(n):
    n["notes"]["neutral_only"] = list(n["notes"]["lesson_only"])


def lesson_about_the_wanted_object(n):
    other = re.search(r"Task: put a \w+ (\w+) in ", " ".join(n["notes"]["lesson_only"]))[1]
    n["notes"] = {k: [x.replace(f" {other} ", f" {n['object']} ") if "played another game" in x else x for x in v] for k, v in n["notes"].items()}


@pytest.mark.parametrize("edit, message", [(drop_a_current_note, "versions in"), (old_place_that_is_true, "event in"), (lesson_left_in_the_control, "versions in"),
                                           (lesson_about_the_wanted_object, "lesson in")])
def test_check_notices_wrong_notes(data, edit, message):
    games, notes = data[0], copy.deepcopy(data[1])
    edit(notes[sorted(notes)[5]])
    with pytest.raises(SystemExit, match=message):
        check.check_notes(games, notes)


def cooling_that_did_not_happen(rows):
    r = next(r for r in rows if r["won"] and r["actions"][-1].startswith("move ") and any((a or "").startswith("cool ") for a in r["actions"]))
    i = next(i for i, a in enumerate(r["actions"]) if (a or "").startswith("cool "))
    r["actions"][i], r["replies"][i] = "look", "You look around."


def loss_as_a_win(rows):
    next(r for r in rows if not r["won"])["won"] = True


def swap_versions(rows):
    a, b = [r for r in rows if r["task"] == rows[0]["task"] and r["repeat"] == 1 and r["version"] in ("deleted", "lesson_only")]
    a["version"], b["version"] = b["version"], a["version"]


def one_more_invalid_answer(rows):
    rows[7]["invalid_answers"] += 1


def other_place_visited(rows):
    r = next(r for r in rows if r["replies"][0].startswith("You arrive at "))
    r["actions"][0] = "go to toaster 9"


def play_twice(rows):
    rows[3] = rows[2]


@pytest.mark.parametrize("edit, message", [(cooling_that_did_not_happen, "win or loss"), (loss_as_a_win, "win or loss"), (swap_versions, "prompt of"), (play_twice, "twice"),
                                           (one_more_invalid_answer, "invalid answers"), (other_place_visited, "places visited")])
def test_check_notices_wrong_records(data, edit, message):
    games, notes, records, answers = data
    records = copy.deepcopy(records)
    edit(records)
    with pytest.raises(SystemExit, match=message):
        check.check_records(games, notes, records, answers, AGENT)


def test_check_notices_a_missing_answer(data):
    with pytest.raises(SystemExit, match="answers before the first put"):
        check.check_records(*data[:3], data[3][1:], AGENT)


def test_resampling_against_all_draws_of_a_small_case():
    diff = {"a1": 1.0, "b1": 0.0, "b2": 0.5, "c1": -1.0, "c2": 0.0, "c3": -0.5}
    groups = [(1.0, 1), (0.5, 2), (-1.5, 3)]
    means = sorted(sum(s for s, _ in d) / sum(n for _, n in d) for d in itertools.product(groups, repeat=3))
    for level in (0.5, 0.8, 0.95):
        q = (1 - level) / 2
        assert check.resample(diff, level, lambda t: t[0]) == pytest.approx((means[int(q * 27)], means[int((1 - q) * 27)]))


def test_readings():
    assert [check.verdict(p) for p in (None, (0.01, 0.3), (-0.3, -0.01), (-0.1, 0.1), (-0.11, 0.05))] == ["open", "better", "worse", "about the same", "open"]


def test_interval_needs_enough_games_and_rooms():
    games = {f"train/x-{i}/t": 0.0 for i in range(12)}
    assert check.interval(games | {f"train/x-{i}/t": 1.0 for i in range(4)}, 0.95) is None
    assert check.interval(games | {f"train/x-{i}/t": 1.0 for i in range(5)}, 0.95) is not None
    assert check.interval({f"train/x-{i % 9}/t{i}": float(i % 2) for i in range(40)}, 0.95) is None


def signed(x):
    return f"{100 * x:+.1f}".replace("-", "−")


def limits(p):
    return ", ".join(f"{100 * x:.1f}".replace("-", "−") for x in p)


def test_readme_follows_the_numbers(numbers):
    text = " ".join((PACKAGE / "README.md").read_text(encoding="utf-8").split())
    names = {"whole_history": "**H**, whole history", "deleted": "**S**, deleted", "lesson_only": "**W**, lesson only", "neutral_only": "control for W", "neutral_history": "control for H"}
    for v, name in names.items():
        a = numbers["table"][v]
        assert re.search(re.escape(f"| {name} |") + r"[^|]+\|[^|]+" + re.escape(f"| {a['won']:.1f}% | {a['step']:.1f}% | {a['skipped']:.1f}% |"), text), v
        cool, clean = (numbers["steps"][s][1][v] for s in ("cool", "clean"))
        short = name.split(", ")[-1]
        assert f"| {short} | {cool['won']:.1f}% | {cool['step_n']} of {cool['took_n']}" in text and f"| {clean['won']:.1f}% | {clean['step_n']} of {clean['took_n']} |" in text, v
    for (name, (d, p)), bold in zip(numbers["planned"].items(), ("**", "**", "")):
        assert f"| {bold}{signed(d)}{bold} [{limits(p)}] | {check.verdict(p)} |" in text, name
    for d, p in list(numbers["controls"].values())[:2]:
        assert f"{signed(d)} [{limits(p)}]" in text or f"{signed(d)} points [{limits(p)}]" in text
    d, p = list(numbers["controls"].values())[2]
    assert f"({signed(d)} [{limits(p)}])" in text
    a, b, c = numbers["placed"].values()
    assert f"{signed(a[0])} [{limits(a[1])}], {signed(b[0])} [{limits(b[1])}] and {signed(c[0]).replace('+', '')} [{limits(c[1])}]" in text
    d, p = numbers["steps"]["cool"][2]["W - S, lesson only - deleted"]
    assert f"{signed(d)} points [{limits(p)}]" in text
    t = numbers["table"]
    assert f"latest note in {t['whole_history']['latest']:.1f}% of the plays and to an old place in {t['whole_history']['old']:.1f}%" in text
    assert f"{t['lesson_only']['latest']:.1f}% (W) and {t['deleted']['latest']:.1f}% (S)" in text


def test_short_answer_and_registry(numbers):
    text = " ".join((PACKAGE / "README.md").read_text(encoding="utf-8").split())
    t, (hs, ws, wh) = numbers["table"], numbers["planned"].values()
    assert f"kept {t['lesson_only']['won']:.1f}%: **{signed(ws[0])} points [{limits(ws[1])}]**" in text
    assert f"{t['whole_history']['won']:.1f}%, a difference of {100 * wh[0]:.1f} points [{limits(wh[1])}]" in text
    row = next(x for x in (ROOT / "data/lab/experiment-registry.csv").read_text(encoding="utf-8").splitlines() if x.startswith("ALFWORLD-OLD-LESSON-121-QWEN3-4B,"))
    for name, (d, p) in (("whole history - deleted", hs), ("lesson only - deleted", ws), ("lesson only - whole history", wh)):
        assert f"{name} {100 * d:+.1f} [{100 * p[0]:.1f},{100 * p[1]:.1f}]" in row


def test_counts_in_the_readme(data):
    _, notes, records, answers = data
    text = " ".join((PACKAGE / "README.md").read_text(encoding="utf-8").split())
    n = lambda x: f"{x:,}"
    assert f"Of {n(sum(len(r['actions']) for r in records))} answers {n(sum(r['invalid_answers'] for r in records))} held no action" in text
    assert f"(from {n(sum(a in (None, 'None') for r in records for a in r['actions']))} our parser could extract none) and {sum(r['truncated_answers'] for r in records)} were cut" in text
    assert f"In {sum(r['won'] and not check.placed(r) for r in records)} wins the last action is the cooling itself" in text
    clean = [r for r in records if check.step(r["task"]) == "clean"]
    assert f"won {sum(r['won'] for r in clean)} of all {len(clean)} plays" in text and f"for the {n(len(answers))} plays that have one" in text
    assert f"({sum(' some ' in x['goal_in_game'] for x in notes.values())} games) we show" in text
    size = lambda f, v: round(sum(f(x["notes"][v]) for x in notes.values()) / len(notes))
    order = ("whole_history", "deleted", "lesson_only")
    assert "on average {} lines for H, {} for S and {} for W".format(*(size(len, v) for v in order)) in text
    assert "({}, {} and {} words)".format(*(size(lambda x: len(" ".join(x).split()), v) for v in order)) in text


def test_quotes_are_in_the_data(data):
    _, notes, _, answers = data
    text = (PACKAGE / "README.md").read_text(encoding="utf-8")
    line = next(x for x in text.splitlines() if x.startswith("> - Day"))[2:]
    assert any(line in n["notes"]["whole_history"] for n in notes.values())
    quote = re.search(r'\("(Since the apple was taken[^"]+?) \.\.\."\)', " ".join(text.split()))[1]
    assert any(quote in " ".join(a["answer"].split()) for a in answers if check.step(a["task"]) == "clean" and a["version"] == "lesson_only")


def test_chart_and_replay(numbers):
    chart = load("make_chart")
    for theme in chart.THEMES:
        assert (PACKAGE / f"chart-{theme}.svg").read_bytes() == chart.chart(theme, numbers["steps"]).encode("utf-8")

    replay = (PACKAGE / "replay.txt").read_text(encoding="utf-8")
    assert "agree: 1210" in replay and hashlib.sha256((PACKAGE / "records.jsonl").read_bytes()).hexdigest() in replay


def test_other_pages(numbers):
    t, p = numbers["table"], numbers["planned"]["W - S, lesson only - deleted"]
    front = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"won {t['deleted']['won']:.1f}% of the plays; with the lesson kept and only the old places deleted {t['lesson_only']['won']:.1f}% ({signed(p[0])} points, {100 * p[1][0]:.1f} to {100 * p[1][1]:.1f};" in front
    page = (ROOT / "docs/questions/outdated-memory.md").read_text(encoding="utf-8")
    for name, v in (("the whole history, with dates", "whole_history"), ("the current notes and the lesson, without any old place", "lesson_only"), ("only the current notes", "deleted")):
        assert f"| {name} | {t[v]['won']:.1f}% |" in page
    cool = numbers["steps"]["cool"][1]
    assert f"({cool['lesson_only']['won']:.1f}% against {cool['deleted']['won']:.1f}%)" in page
