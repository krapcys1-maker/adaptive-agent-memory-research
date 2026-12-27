"""The lesson-parts package: README, chart and other pages follow the data, and check.py notices wrong data."""
import copy
import hashlib
import importlib.util
import json
import re
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "data/lab/alfworld-lesson-parts-90-qwen3-4b"
LABEL = {"whole_note": "**whole note**", "with_the_game": "**with the game**", "with_the_task": "**with the task**", "labelled_advice": "**labelled advice**", "bare_advice": "**bare advice**", "control": "control"}


def load(name):
    spec = importlib.util.spec_from_file_location(f"lesson_parts_{name}", PACKAGE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = load("check")


def agent_without_bytecode():
    """This runs while pytest collects the tests, and the tests of the v6 folder allow no __pycache__ there."""
    before, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        return check.old.whole_games.first_move.agent()
    finally:
        sys.dont_write_bytecode = before


AGENT = agent_without_bytecode()


@pytest.fixture(scope="module")
def data():
    return check.load()


@pytest.fixture(scope="module")
def numbers(data):
    """Counted once: check.py compares the same numbers with numbers.txt."""
    kept, count, before, sys.dont_write_bytecode = [], check.numbers, sys.dont_write_bytecode, True
    check.numbers = lambda *a: kept.append(count(*a)) or kept[-1]
    try:
        check.main()
    finally:
        check.numbers, sys.dont_write_bytecode = count, before
    return kept[0]


@pytest.fixture(scope="module")
def readme():
    return " ".join((PACKAGE / "README.md").read_text(encoding="utf-8").split())


def drop_a_note(n):
    n["notes"]["bare_advice"].pop()


def another_place(n):
    n["notes"] = {v: [x.replace(f"the {n['object']} was at {n['current']}.", f"the {n['object']} was at toaster 9.") for x in lines] for v, lines in n["notes"].items()}


def two_versions_swapped(n):
    n["notes"]["with_the_game"], n["notes"]["with_the_task"] = n["notes"]["with_the_task"], n["notes"]["with_the_game"]


def other_lesson_name(n):
    n["lesson"] = {"cool-1": "cool-2", "cool-2": "cool-1"}[n["lesson"]]


@pytest.mark.parametrize("edit, message", [(drop_a_note, "versions in"), (another_place, "versions in"), (two_versions_swapped, "versions in"), (other_lesson_name, "game ")])
def test_check_notices_wrong_notes(data, edit, message):
    notes = copy.deepcopy(data[1])
    edit(notes[sorted(notes)[0]])
    with pytest.raises(SystemExit, match=message):
        check.check_notes(data[0], notes)


def cooling_that_did_not_happen(rows):
    r = next(r for r in rows if r["won"] and r["actions"][-1].startswith("move "))
    i = next(i for i, a in enumerate(r["actions"]) if (a or "").startswith("cool "))
    r["actions"][i], r["replies"][i] = "look", "You look around."


def loss_as_a_win(rows):
    next(r for r in rows if not r["won"])["won"] = True


def swap_versions(rows):
    a, b = [r for r in rows if r["task"] == rows[0]["task"] and r["repeat"] == 1 and r["version"] in ("with_the_task", "with_the_game")]
    a["version"], b["version"] = b["version"], a["version"]


def play_twice(rows):
    rows[3] = rows[2]


def play_missing(rows):
    rows.remove(max(rows, key=lambda r: r["order"]))


@pytest.mark.parametrize("edit, message", [(cooling_that_did_not_happen, "win or loss"), (loss_as_a_win, "win or loss"), (swap_versions, "prompt of"), (play_twice, "twice"), (play_missing, "plays missing")])
def test_check_notices_wrong_records(data, edit, message):
    games, notes, records, answers = data
    records = copy.deepcopy(records)
    edit(records)
    with pytest.raises(SystemExit, match=message):
        check.check_records(games, notes, records, answers, AGENT)


def test_check_notices_a_missing_answer(data):
    with pytest.raises(SystemExit, match="answers"):
        check.check_records(*data[:3], data[3][1:], AGENT)


def test_readings():
    cases = {(0.2, (0.01, 0.3), 12): "more", (-0.05, (-0.09, -0.01), 12): "fewer", (0.05, (-0.01, 0.09), 8): "no large difference", (0.05, (-0.01, 0.10), 8): "open",
             (-0.05, (-0.10, 0.02), 8): "open", (0.02, None, 3): "no large difference", (0.06, None, 4): "open", (0.02, None, 90): "open"}
    assert {k: check.verdict(*k) for k in cases} == cases
    assert [check.together(*x) for x in ((0.1, (0.01, 0.2), 9), (-0.1, (-0.2, -0.01), 9), (0.1, (-0.01, 0.2), 9), (0.02, None, 3), (0.25, None, 90))] == [True, True, False, False, True]


def test_the_wider_ends_of_both_ways():
    d = {f"train/pick_cool_then_place_in_recep-Mug-None-Shelf-{i % 12}/{i}": (i % 12 < 3) * 0.5 - (i % 7 == 0) * 0.25 for i in range(60)}
    a, b = (check.old.resample(d, 0.95, f) for f in (lambda t: t, check.room))
    assert check.interval(d, 0.95) == (min(a[0], b[0]), max(a[1], b[1])) and check.interval(dict.fromkeys(d, 0.0), 0.95) is None


def test_the_first_put():
    play = lambda *steps: check.first_put({"task": "train/pick_cool_then_place_in_recep-Mug-None-Cabinet-1/x", "actions": [a for a, _ in steps], "replies": [o for _, o in steps]})
    cool, put = ("cool mug 1 with fridge 1", "You cool the mug 1 using the fridge 1."), ("move mug 1 to cabinet 1", "You move the mug 1 to the cabinet 1.")
    assert (play(cool, put), play(put, cool, put), play(cool), play(("move mug 1 to shelf 1", "You move the mug 1 to the shelf 1."), cool, put)) == ("cooled", "uncooled", "never", "cooled")


signed = lambda x: f"{100 * x:+.1f}".replace("-", "−")
limits = lambda p: ", ".join(f"{100 * x:.1f}".replace("-", "−") for x in p)
cell = lambda a: f"{signed(a[0])} [{limits(a[1])}]"
TASK, GAME, NOTE = check.PLANNED


def test_readme_follows_the_numbers(numbers, readme):
    for v, a in numbers["table"].items():
        assert f"| {LABEL[v]} | {a['won']:.1f}% | {a['fridge']:.1f}% | {a['cooled_put']:.1f}% | {a['uncooled_put']:.1f}% | {a['never_put']:.1f}% |" in readme, v
        line = check.PARTS[v] + check.story.ADVICE if v != "control" else check.story.LINES[v]
        assert f"| {LABEL[v]} | {line.format(thing='mug', goal='sidetable')} |" in readme, v
        assert a["lesson_object"] < 1
    d = numbers["planned"]
    for name, label, b in ((TASK, "**the task line** (whole note and with the task − with the game and labelled advice)", "**"),
                           (GAME, "**the sentence about another game** (whole note and with the game − with the task and labelled advice)", "**"), (NOTE, 'the word "Note:" (labelled advice − bare advice)', "")):
        assert f"| {label} | {b}{signed(d[name][0])}{b} [{limits(d[name][1])}] | {check.verdict(*d[name])} |" in readme, name
    assert f"**{100 * d[GAME][0]:.1f} points** [{limits(d[GAME][1])}]" in readme and f"**{100 * d[TASK][0]:.1f} points** [{limits(d[TASK][1])}]" in readme
    x, p, n = numbers["together"]
    assert f"is {signed(x)} points [{limits(p)}] (95%)" in readme and not check.together(x, p, n)
    pairs, name = numbers["pairs"], {v: LABEL[v].strip("*") for v in LABEL}
    points = lambda x, y: f"{100 * pairs[x, y][0]:.1f}"
    assert f"the bare advice by {points('whole_note', 'bare_advice')} points [{limits(pairs['whole_note', 'bare_advice'][1])}] (14.1 in the last study), the whole note the control by {points('whole_note', 'control')} [{limits(pairs['whole_note', 'control'][1])}] (62.2), " \
           f"and the bare advice the control by {points('bare_advice', 'control')} [{limits(pairs['bare_advice', 'control'][1])}] (48.1)" in readme
    old = (ROOT / "data/lab/alfworld-lesson-story-90-qwen3-4b/README.md").read_text(encoding="utf-8")
    assert "**14.1 points** [5.2, 23.1]" in old and "by 62.2 points [55.2, 69.3]" in old and "by 48.1 points [40.7, 55.6]" in old
    said = {("whole_note", "bare_advice"), ("whole_note", "control"), ("bare_advice", "control"), ("labelled_advice", "bare_advice")}
    assert all(f"| {name[x]} − {name[y]} | {cell(a)} |" in readme for (x, y), a in pairs.items() if (x, y) not in said)


def test_the_parts_of_the_games(numbers, readme):
    row = lambda label, x: f"| {label} | " + " | ".join(cell(a) for a in x.values()) + " |" in readme
    assert row("all 90", numbers["planned"]) and row("without the 9 games that list the object in two places, one of them the goal", numbers["one_place"][1]) and numbers["one_place"][0] == 81
    assert row("wins that end with the cooling counted as lost", numbers["placed"][0])
    assert all(row(f"only the note about a {thing} ({numbers['lesson'][k][0]}), 95%", numbers["lesson"][k][2]) for k, thing in (("cool-1", "mug"), ("cool-2", "pot")))
    for part, words in (("room", "rooms"), ("kind of object", "kinds of object")):
        size, ranges = numbers["left_out"][part]
        assert f"| each of the {size} {words} left out in turn{' (one by one in `numbers.txt`)' if part == 'room' else ''} | " + " | ".join(f"{signed(a)} to {signed(b)}" for a, b in ranges.values()) + " |" in readme


def test_counts_in_the_readme(data, numbers, readme):
    games, notes, records, answers = data
    assert f"Of {sum(len(r['actions']) for r in records):,} answers {sum(r['invalid_answers'] for r in records):,} held no action" in readme
    assert f"(for {sum(a in (None, 'None') for r in records for a in r['actions']):,} of these our parser wrote " in readme and f"{sum(r['truncated_answers'] for r in records)} were cut" in readme
    odd, two = [r for r in records if r["won"] and not check.old.placed(r)], {t for t in notes if check.two_places(t, games[t])}
    assert f"In {len(odd)} wins the last action is the cooling itself. All are in {len({r['task'] for r in odd})} of the {len(two)} games" in readme and {r["task"] for r in odd} <= two and all(r["actions"][-1].startswith("cool ") for r in odd)
    count = lambda m: sum(a["moment"] == m for a in answers)
    assert f"({count('after_pickup'):,} plays)" in readme and f"({count('first_put'):,} plays)" in readme
    assert f"In {sum(' some ' in n['goal_in_game'] for n in notes.values())} of them the goal names the action, for example" in readme
    at = lambda n, words: next(i for i, x in enumerate(n["notes"]["control"]) if words in x)
    before = sum(at(n, "another game") < at(n, f"the {n['object']} was") for n in notes.values())
    assert f"just before it in {before} games, just after it in {len(notes) - before}" in readme and all(abs(at(n, "another game") - at(n, f"the {n['object']} was")) == 1 for n in notes.values())
    a = numbers["after"]
    of = lambda v: f"{a[v][1]} of {a[v][0]}"
    assert f"in {of('whole_note')} plays with the whole note and {of('with_the_game')} with the game, against {of('labelled_advice')} with the labelled advice and {of('bare_advice')} with the bare advice. With the task it is {of('with_the_task')}" in readme
    assert f"searched the {a['whole_note'][0] + a['with_the_game'][0]} answers" in readme and a["whole_note"][3] == a["with_the_game"][3] == 0 and "None has one of seven phrases" in readme and len(check.STORY_WORDS) == 7
    said = lambda v: f"{a[v][4]} of {a[v][0]}"
    assert f"finds {said('whole_note')} answers with the whole note, {said('with_the_task')} with the task and {said('with_the_game')} with the game" in readme
    lesson = {v: [r for r in records if r["version"] == v and any(re.match(rf"You pick up the {check.story.LESSONS[notes[r['task']]['lesson']][0]} ", o) for o in r["replies"])] for v in check.VERSIONS}
    took = [r for x in lesson.values() for r in x]
    assert len(took) == 7 and len({r["task"] for r in took}) == 1 and "Cup-None-DiningTable-4" in took[0]["task"] and sum(not r["won"] for r in took) == 6 and "lost six of the seven" in readme
    assert all(any(re.match(r"You cool the mug ", o) for o in r["replies"]) for r in took) and [len(lesson[v]) for v in ("whole_note", "with_the_task", "bare_advice")] == [3, 2, 2]


def test_quotes_are_in_the_plays_we_read(data, readme):
    ten = [json.loads(x) for x in (PACKAGE / "read-by-hand.jsonl").read_text(encoding="utf-8").splitlines()]
    key = lambda r: (r["task"], r["version"], r["repeat"])
    lost = {key(r) for r in data[2] if not r["won"]}
    assert len({key(x) for x in ten}) == 10 and all(key(x) in lost for x in ten) and all(sum(x["version"] == v for x in ten) == 2 for v in check.VERSIONS[:5])
    assert Counter(x["reading"] for x in ten) == {"cool as a description": 5, "puts it down first": 2, "washes it instead": 1, "takes another object": 1, "does not think of cooling": 1}
    text = {key(a): " ".join(a["answer"].split()) for a in data[3] if a["moment"] == "after_pickup"}
    five = [text[key(x)] for x in ten if x["reading"] == "cool as a description"]
    first, second = "since the pan was recently on the countertop", "it is reasonable to assume it is not hot"
    assert f'"{first} ... {second}"' in readme and any(first in x.lower() and second in x for x in five)
    assert '"That refers to a pot, not a mug."' in readme and any("That refers to a pot, not a mug." in x for x in five)
    quote = 'in a similar previous task (Day 4), it was noted: "always cool the pot in the fridge first'
    assert quote in readme and any(quote in x for k, x in text.items() if k[1] == "whole_note")


def test_chart_and_replay(numbers):
    chart = load("make_chart")
    for theme in chart.THEMES:
        assert (PACKAGE / f"chart-{theme}.svg").read_bytes() == chart.chart(theme, numbers["table"]).encode("utf-8")
    replay = (PACKAGE / "replay.txt").read_text(encoding="utf-8")
    assert "\nagree: 2160\ndiffer: 0\n" in replay and hashlib.sha256((PACKAGE / "records.jsonl").read_bytes()).hexdigest() in replay


def test_other_pages(numbers):
    t, d = numbers["table"], numbers["planned"]
    won = lambda v: f"{t[v]['won']:.1f}%"
    to = lambda a: f"{100 * a[0]:.1f} points, {limits(a[1]).replace(', ', ' to ')}"
    front = (ROOT / "README.md").read_text(encoding="utf-8")
    page = (ROOT / "docs/questions/outdated-memory.md").read_text(encoding="utf-8").split("## Which part of the story helps?")[1].split("\n## ")[0]
    for text in (front, page):
        assert f"({to(d[GAME])})" in text and f"({to(d[TASK])})" in text
    assert f"{won('whole_note')} of the plays with the whole note and {won('bare_advice')} with the bare advice" in front
    rows = [x.rsplit("| ", 1)[1].rstrip(" |") for x in page.splitlines() if x.startswith("| ") and x.endswith("% |")]
    assert rows == [won(v) for v in ("whole_note", "with_the_game", "with_the_task", "labelled_advice", "bare_advice", "control")]
    row = next(x for x in (ROOT / "data/lab/experiment-registry.csv").read_text(encoding="utf-8").splitlines() if x.startswith("ALFWORLD-LESSON-PARTS-90-QWEN3-4B,"))
    for name, short in ((TASK, "task line"), (GAME, "sentence about another game"), (NOTE, "word Note:")):
        assert f"{short} {100 * d[name][0]:+.1f} [{100 * d[name][1][0]:.1f},{100 * d[name][1][1]:.1f}]" in row
