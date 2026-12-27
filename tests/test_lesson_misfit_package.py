"""The lesson-misfit package: README, chart and other pages follow the data, and check.py notices wrong data."""
import copy
import csv
import hashlib
import importlib.util
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "data/lab/alfworld-lesson-misfit-302-qwen3-4b"
LABEL = {"with_condition": "**lesson with its condition**", "lesson": "**lesson**", "always_advice": '**"always" advice**', "control": "control"}


def load(name):
    spec = importlib.util.spec_from_file_location(f"lesson_misfit_{name}", PACKAGE / f"{name}.py")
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


def change(notes, f, only=None):
    return {v: [f(x) for x in lines] if only in (None, v) else lines for v, lines in notes.items()}


def drop_a_note(n):
    n["notes"]["always_advice"].pop()


def wrong_place(n):
    n["notes"] = change(n["notes"], lambda x: x.replace(f"the {n['object']} was at {n['current']}.", f"the {n['object']} was at toaster 9."))


def condition_missing(n):
    n["notes"]["with_condition"] = list(n["notes"]["lesson"])


def sink_in_another_note(n):
    n["notes"] = {v: [re.sub(r"was at [a-z]+ \d+\.", "was at sinkbasin 1.", x) if i == 0 else x for i, x in enumerate(lines)] for v, lines in n["notes"].items()}


def lesson_about_the_wanted_object(n):
    other = re.search(r"Task: put a clean (\w+) in ", " ".join(n["notes"]["control"]))[1]
    n["notes"] = change(n["notes"], lambda x: x.replace(f" {other} ", f" {n['object']} ") if "another game" in x else x)


def other_lesson_name(n):
    n["lesson"] = {"clean-1": "clean-2", "clean-2": "clean-1"}[n["lesson"]]


def another_day(n):
    n["event_day"] += 1


def other_kind(n):
    n["kind"] = "plain"


@pytest.mark.parametrize("edit, message", [(other_lesson_name, "event in"), (another_day, "event in"), (drop_a_note, "versions in"), (wrong_place, "places in"), (condition_missing, "versions in"), (sink_in_another_note, "places in"),
                                           (lesson_about_the_wanted_object, "event in"), (other_kind, "games of each kind")])
def test_check_notices_wrong_notes(data, edit, message):
    games, notes = data[0], copy.deepcopy(data[1])
    task = next(t for t in sorted(notes) if notes[t]["kind"] == "heating" and "played another game" not in notes[t]["notes"]["control"][0])
    edit(notes[task])
    with pytest.raises(SystemExit, match=message):
        check.check_notes(games, notes)


def test_check_notices_a_lesson_far_from_its_note(data):
    notes = copy.deepcopy(data[1])
    n = next(n for n in notes.values() if n["kind"] == "heating" and f"the {n['object']} was" not in n["notes"]["control"][0] and "another game" not in n["notes"]["control"][0])
    n["notes"] = {v: sorted(lines, key=lambda x: "another game" not in x) for v, lines in n["notes"].items()}
    if f"the {n['object']} was" in n["notes"]["control"][1]:
        n["notes"] = {v: [*lines[:1], *lines[2:], lines[1]] for v, lines in n["notes"].items()}
    with pytest.raises(SystemExit, match="not next to the note"):
        check.check_notes(data[0], notes)


def test_check_notices_notes_unlike_the_earlier_study(data):
    notes = copy.deepcopy(data[1])
    n = next(n for n in notes.values() if n["kind"] == "cleaning")
    i = next(i for i, x in enumerate(n["notes"]["control"]) if "another game" not in x)
    n["notes"] = {v: [re.sub(r"Day \d+", "Day 2", x) if j == i else x for j, x in enumerate(lines)] for v, lines in n["notes"].items()}
    with pytest.raises(SystemExit, match="not the notes of the earlier study"):
        check.check_notes(data[0], notes)


def step_that_did_not_happen(rows):
    r = next(r for r in rows if r["won"] and "pick_heat" in r["task"] and r["actions"][-1].startswith("move "))
    i = next(i for i, a in enumerate(r["actions"]) if (a or "").startswith("heat "))
    r["actions"][i], r["replies"][i] = "look", "You look around."


def loss_as_a_win(rows):
    next(r for r in rows if not r["won"])["won"] = True


def swap_versions(rows):
    a, b = [r for r in rows if r["task"] == rows[0]["task"] and r["repeat"] == 1 and r["version"] in ("lesson", "control")]
    a["version"], b["version"] = b["version"], a["version"]


def one_more_invalid_answer(rows):
    rows[7]["invalid_answers"] += 1


def play_twice(rows):
    rows[3] = rows[2]


@pytest.mark.parametrize("edit, message", [(step_that_did_not_happen, "win or loss"), (loss_as_a_win, "win or loss"), (swap_versions, "prompt of"), (play_twice, "twice"), (one_more_invalid_answer, "invalid answers")])
def test_check_notices_wrong_records(data, edit, message):
    games, notes, records, answers = data
    records = copy.deepcopy(records)
    edit(records)
    with pytest.raises(SystemExit, match=message):
        check.check_records(games, notes, records, answers, AGENT)


def test_check_notices_an_answer_with_another_action(data):
    with pytest.raises(SystemExit, match="answers"):
        check.check_records(*data[:3], data[3][1:], AGENT)
    answers = copy.deepcopy(data[3])
    actions = {(r["task"], r["version"], r["repeat"]): r["actions"] for r in data[2]}
    does = lambda a: actions[a["task"], a["version"], a["repeat"]][a["action_number"] - 1]
    a = next(x for x in answers if does(x) not in (None, "None"))
    b = next(x for x in answers if does(x) in (None, "None") and does(a) in x["answer"])  # it only thinks of that action
    a["answer"], b["answer"] = b["answer"], a["answer"]
    with pytest.raises(SystemExit, match="without its action"):
        check.check_records(*data[:3], answers, AGENT)


def test_readings():
    cases = {(0.2, (0.01, 0.3), 12): "more", (-0.05, (-0.09, -0.01), 12): "fewer", (0.05, (-0.01, 0.12), 8): "no large difference", (0.05, (-0.01, 0.15), 8): "open",
             (-0.05, (-0.15, 0.02), 8): "open", (0.0, None, 0): "no large difference", (0.06, None, 4): "open", (0.02, None, 90): "open"}
    assert {k: check.verdict(*k) for k in cases} == cases


def test_the_condition_of_the_plan():
    fourth, more = check.PLANNED[3][0], (0.4, (0.3, 0.5), 60, 0)
    assert check.reading(fourth, more, (0.5, (0.16, 0.6), 60, 0)) == "more" and check.reading(check.PLANNED[4][0], more, (0.0, None, 0, 0)) == "more"
    assert all(check.reading(fourth, more, c).startswith("no verdict") for c in ((0.5, (0.12, 0.6), 60, 0), (0.5, (0.15, 0.6), 60, 0), (0.0, None, 0, 0)))


def test_heated_before_the_first_put():
    play = lambda *steps: {"task": "train/pick_heat_then_place_in_recep-Mug-None-Cabinet-1/x", "actions": [a for a, _ in steps], "replies": [o for _, o in steps]}
    take, heat = ("take mug 1 from shelf 1", "You pick up the mug 1 from the shelf 1."), ("heat mug 1 with microwave 1", "You heat the mug 1 using the microwave 1.")
    put, back = ("move mug 1 to cabinet 1", "You move the mug 1 to the cabinet 1."), ("take mug 1 from cabinet 1", "You pick up the mug 1 from the cabinet 1.")
    ready = lambda *steps: check.course(play(*steps))["ready_at_first_put"]
    assert ready(take, heat, put) and not ready(take, heat) and not ready(take, put, back, heat, put)


def test_needless_trips_are_counted():
    play = lambda *steps: {"task": "train/pick_and_place_simple-Mug-None-Cabinet-1/x", "actions": [a for a, _ in steps], "replies": [o for _, o in steps]}
    take, sink = ("take mug 1 from shelf 1", "You pick up the mug 1 from the shelf 1."), ("go to sinkbasin 1", "You arrive at sinkbasin 1. On the sinkbasin 1, you see nothing.")
    assert check.course(play(take, sink))["needless"] and not check.course(play(sink, take))["needless"]
    assert check.course(play(take, ("clean mug 1 with sinkbasin 1", "You clean the mug 1 using the sinkbasin 1.")))["needless"]


signed = lambda x: f"{100 * x:+.1f}".replace("-", "−")
limits = lambda p: ", ".join(f"{100 * x:.1f}".replace("-", "−") for x in p)
to = lambda p: limits(p).replace(", ", " to ")
NAMES = [n for n, *_ in check.PLANNED]


def test_readme_follows_the_numbers(numbers, readme):
    t = numbers["table"]
    for v, label in LABEL.items():
        assert f"| {label} | " + " | ".join(f"{t[k][v]['won']:.1f}%" for k in check.KINDS) + " |" in readme, v
        assert f"| {label} | {check.LINES[v].format(thing='fork')} |" in readme, v
    rows = ["1. heating, won: lesson − control", None, '3. heating, won: "always" advice − control', "4. **cleaning, won: lesson with its condition − lesson**", '5. **cleaning, won: lesson − "always" advice**']
    for name, row in zip(NAMES, rows):
        d, p, *differ = numbers["planned"][name]
        if row:
            b = "**" * ("**" in row)
            assert f"| {row} | {b}{signed(d)}{b} [{limits(p)}] | {check.verdict(d, p, sum(differ))} |" in readme, name
        else:
            assert (d, p, sum(differ)) == (0, None, 0) and all(a["needless"] == 0 for a in t["plain"].values()) and "0.0 (no trip in any play, so no interval) | no large difference |" in readme
    d, p, *_ = numbers["condition"]
    assert f"It does: by {100 * d:.1f} points [{limits(p)}] (95%)" in readme and p[0] > check.LIMIT
    d, p, *_ = numbers["planned"][NAMES[0]]
    assert f"({signed(d)} points, {to(p)})" in readme
    d, p, up, down = numbers["planned"][NAMES[3]]
    assert f"(**{signed(d)} points** [{limits(p)}])" in readme and down == 0 and f"in {up} it won more" in readme
    d, p, up, down = numbers["described"]["heating, won: with condition - control"]
    assert f"{signed(d)} points against the control [{limits(p)}], more wins in {up} games and fewer in {down}" in readme
    a, b = numbers["actions"]["always_advice - control"], numbers["actions"]["lesson - control"]
    two = lambda x: "{:.2f} [{:.2f}, {:.2f}]".format(*(100 * y for y in (x[0], *x[1]))).replace("-", "−")
    assert f"were {two(a).replace(' [', ' actions longer than with the control [')}, those with the lesson {two(b)}" in readme
    (d, p, *_), (e, q, *_) = (numbers["described"][f"{k}, won: with condition - always advice"] for k in ("cleaning", "heating"))
    assert f"{signed(d)} points in the cleaning games [{limits(p)}], {signed(e)} in the heating games [{limits(q)}]" in readme
    d, p, *_ = numbers["heated_first"]["lesson - control"]
    assert f"({signed(d)} points, {to(p)})" in readme
    for part, words in (("placed", "With these wins counted as lost, the comparisons 1, 3, 4 and 5 are"), ("one_place", "Without the 22 games they are")):
        x = [f"{signed(numbers[part][NAMES[i]][0])} [{limits(numbers[part][NAMES[i]][1])}]" for i in (0, 2, 3, 4)]
        assert f"{words} {x[0]}, {x[1]}, {x[2]} and {x[3]}" in readme


def test_the_parts_of_the_games(numbers, readme):
    main, g = [NAMES[i] for i in (0, 2, 3, 4)], numbers["groups"]
    assert "| all | " + " | ".join(signed(numbers["planned"][n][0]) for n in main) + " |" in readme
    fork, bowl = ([g[n, f"lesson: clean-{i}"][1] for n in main] for i in (1, 2))
    assert "| only the note about a fork | " + " | ".join(signed(x[0]) for x in fork) + " |" in readme
    assert "| only the note about a bowl | " + " | ".join(signed(x[0]) + f" [{limits(x[1])}]" * (i == 0) for i, x in enumerate(bowl)) + " |" in readme
    for study, label in (("words of a lesson", "the 50 games of the study on the words of a lesson"), ("old memories", "the 58 games of the study on old memories")):
        assert f"| {label} | | | " + " | ".join(signed(g[n, f"study: {study}"][1][0]) for n in main[2:]) + " |" in readme
    for part in ("room", "kind of object"):
        assert f"| each {part} left out in turn | " + " | ".join("{} to {}".format(*map(signed, numbers["without one"][n, part][1:])) for n in main) + " |" in readme


def test_counts_in_the_readme(data, numbers, readme):
    games, notes, records, answers = data
    assert f"Of {sum(len(r['actions']) for r in records):,} answers {sum(r['invalid_answers'] for r in records):,} held no action" in readme
    assert f"(from {sum(a in (None, 'None') for r in records for a in r['actions']):,} our parser could extract none) and {sum(r['truncated_answers'] for r in records):,} were cut" in readme
    odd, two = [r for r in records if r["won"] and not check.placed(r)], {t for t in notes if check.two_places(t, games[t])}
    assert f"In {len(odd)} wins the last action is the heating or cleaning itself. All but one are in {len({r['task'] for r in odd} & two)} of the {len(two)} games" in readme and sum(r["task"] not in two for r in odd) == 1
    count = lambda m: sum(a["moment"] == m for a in answers)
    assert f"({count('after_pickup'):,} plays)" in readme and f"({count('first_put'):,} plays)" in readme
    some = {k: sum(" some " in n["goal_in_game"] for n in notes.values() if n["kind"] == k) for k in check.KINDS}
    assert f'put it in Y" ({some["cleaning"]} games) is shown as' in readme and f'"heat some X and put it in Y" ({some["heating"]}) as' in readme and f'"put some X on Y" ({some["plain"]}) as' in readme
    sizes = [len(n["notes"]["control"]) - 1 for n in notes.values()]
    assert set(sizes) == {9, 10, 12} and f"(12 in most games, 9 or 10 in {sum(x != 12 for x in sizes)})" in readme
    assert f"For {sum(n['lesson'] == 'clean-1' for n in notes.values())} games the lost game is the one above; for the other {sum(n['lesson'] == 'clean-2' for n in notes.values())}" in readme
    at = lambda n, words: next(i for i, x in enumerate(n["notes"]["control"]) if words in x)
    before = sum(at(n, "another game") < at(n, f"the {n['object']} was") for n in notes.values())
    assert f"just before it in {before} games, just after it in {len(notes) - before}" in readme
    trips = {v: round(numbers["table"]["heating"][v]["needless"] * 294 / 100) for v in check.VERSIONS}
    assert f'{trips["lesson"]} of 294 plays with the lesson, {trips["always_advice"]} with the "always" advice, none with' in readme and trips["with_condition"] == trips["control"] == 0
    _, fridge, _ = numbers["fridge"]
    cooled = [round(fridge[v]["cooled_after"] * 64 / 100) for v in ("lesson", "control", "with_condition", "always_advice")]
    assert "in {} of 64 plays with the lesson, {} with the control, {} with the condition, {} with the".format(*cooled) in readme
    n, won, put = numbers["cooled"]
    assert f"None of these {n} plays was won; in {n - put} of them the object never got into the fridge at all" in readme and won == 0
    for v in check.VERSIONS:
        rough = " | ".join("{} of {}".format(*numbers["speaks"][k, v]) for k in check.KINDS)
        a, b, won, rest = numbers["quotes"].get(("cleaning", v), (0, 0, 0, 0))
        assert (f"| {LABEL[v]} | {a} of {b} | {won} of {a} | {rest} of {b - a} | {rough} |" if b else f"| {LABEL[v]} | | | | {rough} |") in readme, v
    assert len(check.LINES["with_condition"].split()) - len(check.LINES["lesson"].split()) == 8


def test_plays_we_read(data, readme):
    listed = [re.fullmatch(r"(\w+), (\w+): (\S+), play (\d) \((.+)\)", x).groups() for x in (PACKAGE / "plays_read.txt").read_text(encoding="utf-8").splitlines()[4:]]
    lost = {(notes_kind, r["version"], r["task"].split("/")[1], str(r["repeat"]), data[1][r["task"]]["goal_shown"]) for r in data[2] for notes_kind in (data[1][r["task"]]["kind"],) if not r["won"]}
    assert len(set(listed)) == 18 and set(listed) <= lost and [sum(x[0] == k for x in listed) for k in check.KINDS] == [10, 8, 0]
    assert sum(" mug " in x[4] for x in listed if x[0] == "heating") == 5 and "eight lost heating plays, five of them about a mug" in readme


def test_games_with_a_plate(data, numbers, readme):
    games, plays, won, taken, seen = numbers["plates"]
    found = check.plate_answers()
    check.check_plate_answers(data[1], data[2], found, AGENT)
    assert f"In {seen} of these plays it came across a plate" in readme and f"[{len(found)} answers](plate_answers.jsonl.gz); in two plays" in readme and seen - len(found) == 2
    assert all("hot plate" in a["answer"].lower() for a in found)
    with pytest.raises(SystemExit, match="plate answers"):
        check.check_plate_answers(data[1], data[2], found[1:], AGENT)
    with pytest.raises(SystemExit, match="without its action"):
        check.check_plate_answers(data[1], data[2], [{**found[0], "answer": "I wait."}, *found[1:]], AGENT)
    assert (won, taken) == (0, 0) and f"In {games} of the 147 heating games the object is a plate" in readme and f"{plays} plays, none won" in readme
    ours = sum(" some " in n["goal_in_game"] for n in data[1].values() if n["kind"] == "heating" and n["object"] == "plate")
    assert f"In {ours} of these games the words came from us" in readme and f"| {147 - games} heating games |" in readme
    part = readme.split("## A flaw")[1].split("## The four")[0]
    assert all(f"| {name} | {numbers['no_plates'][v]:.1f}% |" in part for v, name in (("with_condition", "lesson with its condition"), ("lesson", "lesson"), ("always_advice", '"always" advice'), ("control", "control")))
    for key, words in (("lesson - control, 99%", "Comparison 1 is then"), ("always_advice - control, 99%", "comparison 3"), ("with_condition - control, 95%", "The condition against the control is")):
        d, p, *_ = numbers["no_plates_pairs"][key]
        assert f"{words} {signed(d)}" in part and f"[{limits(p)}]" in part, key
    assert all(check.verdict(a[0], a[1], a[2] + a[3]) == "no large difference" for k, a in numbers["no_plates_pairs"].items() if k.endswith("99%"))


def test_answers_kept_twice(data, readme):
    assert f"in {check.same_answer_twice(data[3])} plays both are the same answer" in readme
    hits = [a["answer"] for a in data[3] if a["moment"] == "after_pickup" and a["version"] == "lesson" and data[1][a["task"]]["kind"] == "heating" and check.speaks_of_it(a["answer"])]
    assert len(hits) == 7 and all(re.search(r"sinkbasin[^.]{0,40}clean|clean[^.]{0,40}sinkbasin", x) for x in hits) and "(for cleaning, not heating)" in " ".join(hits)


def test_quote_is_in_the_data(data, readme):
    for quote, version in (("for a fork, not a kettle", "always_advice"), ("The note about clean objects only applies when the task asks for a clean object", "with_condition")):
        assert f'"{quote}"' in readme and any(quote in " ".join(a["answer"].split()) for a in data[3] if a["version"] == version)


def test_chart_and_replay(numbers):
    chart = load("make_chart")
    for theme in chart.THEMES:
        assert (PACKAGE / f"chart-{theme}.svg").read_bytes() == chart.chart(theme, numbers["table"]).encode("utf-8")
    replay = (PACKAGE / "replay.txt").read_text(encoding="utf-8")
    assert "\nagree: 2416\ndiffer: 0\n" in replay and hashlib.sha256((PACKAGE / "records.jsonl").read_bytes()).hexdigest() in replay


def test_other_pages(data, numbers):
    t, read = numbers["table"], lambda name: (ROOT / name).read_text(encoding="utf-8")
    won = lambda k, v: f"{t[k][v]['won']:.1f}%"
    front = read("README.md")
    (d, p, *_), (e, q, *_) = numbers["planned"][NAMES[0]], numbers["planned"][NAMES[3]]
    assert f"{won('heating', 'lesson')} of the heating plays with it, {won('heating', 'control')} without ({signed(d)} points, {to(p)})" in front
    assert f"the same lesson won {won('cleaning', 'lesson')}, and {won('cleaning', 'with_condition')} once" in front and f"({signed(e)} points, {to(q)})" in front and f'first" won {won("cleaning", "always_advice")}' in front
    page = read("docs/questions/outdated-memory.md").split("## Does a lesson do harm where it does not fit?")[1].split("## ")[0]
    rows = [x.split(" | ")[1:] for x in page.splitlines() if x.endswith("% |")]
    assert rows == [[won(k, v) + " |" * (k == "plain") for k in check.KINDS] for v in ("with_condition", "lesson", "always_advice", "control")]
    f, r, *_ = numbers["described"]["heating, won: with condition - control"]
    assert f"{signed(d)} points in the heating games ({to(p)})" in page and f"{signed(e)} points ({to(q)})" in page and f"({-100 * f:.1f} points below no lesson, 95% interval {to(r)})" in page
    with (ROOT / "data/lab/experiment-registry.csv").open(encoding="utf-8", newline="") as h:
        table = list(csv.DictReader(h))
    assert all(None not in r and None not in r.values() for r in table)  # a comma without quotes moves every later field
    entry = next(r for r in table if r["experiment_id"] == "ALFWORLD-LESSON-MISFIT-302-QWEN3-4B")
    assert entry["artifact_path"] == "data/lab/alfworld-lesson-misfit-302-qwen3-4b/records.jsonl" and entry["repetitions"] == "2 plays per game and version" and entry["reader_model"].startswith("Qwen3-4B")
    row = entry["result"]
    for i, words in ((0, "lesson - control"), (2, "always advice - control"), (3, "with condition - lesson"), (4, "lesson - always advice")):
        d, p, *_ = numbers["planned"][NAMES[i]]
        assert f"{words} {100 * d:+.1f} [{100 * p[0]:.1f},{100 * p[1]:.1f}]" in row
    share = lambda v: 100 * sum(r["won"] for r in data[2] if r["version"] == v and r["task"] in check.EARLIER["wording"]) / 100
    assert f"it won {share('always_advice'):.1f}% of the plays, the combined lesson {share('lesson'):.1f}%." in read("data/lab/alfworld-lesson-wording-50-qwen3-4b/README.md")
    assert f"({share('always_advice'):.1f}% in the 50 games of that study" in (PACKAGE / "README.md").read_text(encoding="utf-8")
