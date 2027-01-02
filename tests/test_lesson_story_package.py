"""The lesson-story package: README, chart and other pages follow the data, and check.py notices wrong data."""
import copy
import hashlib
import importlib.util
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "data/lab/alfworld-lesson-story-90-qwen3-4b"
LABEL = {"whole_note": "**whole note**", "from_a_win": "**from a won game**", "without_fridge": "**without the fridge**", "advice_only": "**advice only**", "name_only": "**name only**", "control": "control"}


def load(name):
    spec = importlib.util.spec_from_file_location(f"lesson_story_{name}", PACKAGE / f"{name}.py")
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
    return check.numbers(*data)


@pytest.fixture(scope="module")
def readme():
    return " ".join((PACKAGE / "README.md").read_text(encoding="utf-8").split())


def test_check_passes(capsys):
    check.main()
    assert "OK: 90 sets of notes, 1620 first prompts" in capsys.readouterr().out


def drop_a_note(n):
    n["notes"]["advice_only"].pop()


def wrong_place(n):
    n["notes"] = {v: [x.replace(f"the {n['object']} was at {n['current']}.", f"the {n['object']} was at toaster 9.") for x in lines] for v, lines in n["notes"].items()}


def two_versions_the_same(n):
    n["notes"]["from_a_win"] = list(n["notes"]["whole_note"])


def fridge_in_another_note(n):
    n["notes"] = {v: [re.sub(r"was at [a-z]+ \d+\.", "was at fridge 1.", x) if i == 0 else x for i, x in enumerate(lines)] for v, lines in n["notes"].items()}


def lesson_about_the_wanted_object(n):
    other = re.search(r"Task: put a cool (\w+) in ", " ".join(n["notes"]["control"]))[1]
    n["notes"] = {k: [x.replace(f" {other} ", f" {n['object']} ") if "another game" in x or "always" in x else x for x in v] for k, v in n["notes"].items()}


def other_lesson_name(n):
    n["lesson"] = {"cool-1": "cool-2", "cool-2": "cool-1"}[n["lesson"]]


def another_day(n):
    n["event_day"] += 1


@pytest.mark.parametrize("edit, message", [(other_lesson_name, "event in"), (another_day, "event in"), (drop_a_note, "versions in"), (wrong_place, "places in"), (two_versions_the_same, "versions in"), (fridge_in_another_note, "places in"),
                                           (lesson_about_the_wanted_object, "event in")])
def test_check_notices_wrong_notes(data, edit, message):
    games, notes = data[0], copy.deepcopy(data[1])
    task = next(t for t in sorted(notes) if "played another game" not in notes[t]["notes"]["control"][0])
    edit(notes[task])
    with pytest.raises(SystemExit, match=message):
        check.check_notes(games, notes)


def cooling_that_did_not_happen(rows):
    r = next(r for r in rows if r["won"] and r["actions"][-1].startswith("move "))
    i = next(i for i, a in enumerate(r["actions"]) if (a or "").startswith("cool "))
    r["actions"][i], r["replies"][i] = "look", "You look around."


def loss_as_a_win(rows):
    next(r for r in rows if not r["won"])["won"] = True


def swap_versions(rows):
    a, b = [r for r in rows if r["task"] == rows[0]["task"] and r["repeat"] == 1 and r["version"] in ("whole_note", "control")]
    a["version"], b["version"] = b["version"], a["version"]


def one_more_invalid_answer(rows):
    rows[7]["invalid_answers"] += 1


def play_twice(rows):
    rows[3] = rows[2]


@pytest.mark.parametrize("edit, message", [(cooling_that_did_not_happen, "win or loss"), (loss_as_a_win, "win or loss"), (swap_versions, "prompt of"), (play_twice, "twice"),
                                           (one_more_invalid_answer, "invalid answers")])
def test_check_notices_wrong_records(data, edit, message):
    games, notes, records, answers = data
    records = copy.deepcopy(records)
    edit(records)
    with pytest.raises(SystemExit, match=message):
        check.check_records(games, notes, records, answers, AGENT)


def test_check_notices_a_missing_answer(data):
    with pytest.raises(SystemExit, match="answers"):
        check.check_records(*data[:3], data[3][1:], AGENT)


def test_check_notices_answers_of_another_play(data):
    answers = copy.deepcopy(data[3])
    actions = {(r["task"], r["version"], r["repeat"]): r["actions"] for r in data[2]}
    does = lambda a: actions[a["task"], a["version"], a["repeat"]][a["action_number"] - 1]
    a = answers[0]
    b = next(x for x in answers if does(x) not in (None, "None") and does(x) not in " ".join(a["answer"].lower().split()))
    a["answer"], b["answer"] = b["answer"], a["answer"]
    with pytest.raises(SystemExit, match="without its action"):
        check.check_records(*data[:3], answers, AGENT)


def test_check_notices_notes_unlike_the_earlier_study(data):
    notes = copy.deepcopy(data[1])
    n = next(n for n in notes.values() if not n["new_game"])
    i = next(i for i, x in enumerate(n["notes"]["control"]) if "another game" not in x)
    n["notes"] = {v: [re.sub(r"Day \d+", "Day 2", x) if j == i else x for j, x in enumerate(lines)] for v, lines in n["notes"].items()}
    with pytest.raises(SystemExit, match="not the notes of the earlier study"):
        check.check_notes(data[0], notes)


def test_readings():
    cases = {(0.2, (0.01, 0.3), 12): "more", (-0.05, (-0.09, -0.01), 12): "fewer", (0.05, (-0.01, 0.12), 8): "no large difference", (0.05, (-0.01, 0.15), 8): "open",
             (-0.05, (-0.15, 0.02), 8): "open", (0.02, None, 3): "no large difference", (0.06, None, 4): "open", (0.02, None, 90): "open"}
    assert {k: check.verdict(*k) for k in cases} == cases


signed = lambda x: f"{100 * x:+.1f}".replace("-", "−")
limits = lambda p: ", ".join(f"{100 * x:.1f}".replace("-", "−") for x in p)
turned = lambda p: ", ".join(f"{-100 * x:.1f}" for x in reversed(p))


def test_readme_follows_the_numbers(numbers, readme, data):
    for v, a in numbers["table"].items():
        assert f"| {LABEL[v]} | {a['won']:.1f}% | {a['fridge']:.1f}% | {a['cooled']:.1f}% | {a['skipped']:.1f}% |" in readme, v
        assert f"| {LABEL[v]} | {check.LINES[v].format(thing='mug', goal='sidetable')} |" in readme, v
    rows = {"name only - control": ("name only − control", ""), "without fridge - whole note": ("without the fridge − whole note", "**"),
            "advice only - whole note": ("advice only − whole note", "**"), "from a win - whole note": ("from a won game − whole note", "")}
    for k, (name, b) in rows.items():
        d, p, n = numbers["planned"][k]
        assert f"| {b}{name}{b} | {b}{signed(d)}{b} [{limits(p)}] | {check.verdict(d, p, n)} |" in readme, k
    d, p, _ = numbers["planned"]["advice only - whole note"]
    assert f"**{-100 * d:.1f} points** [{turned(p)}]" in readme
    d, p, _ = numbers["planned"]["without fridge - whole note"]
    assert f"**{-100 * d:.1f} points** [{turned(p)}]" in readme
    d, p, _ = numbers["condition"]
    assert f"It does: by {100 * d:.1f} points [{limits(p)}] (95%)" in readme and p[0] > check.LIMIT
    d, p, _ = numbers["planned"]["from a win - whole note"]
    assert f"({signed(d)} points for solved, {limits(p).replace(', ', ' to ')})" in readme
    a, b, c = (numbers["described"][k] for k in ("advice only - control", "without fridge - control", "from a win - control"))
    assert f"by {100 * a[0]:.1f} points [{limits(a[1])}], the note without the fridge by {100 * b[0]:.1f} [{limits(b[1])}], the note from a won game by {100 * c[0]:.1f} [{limits(c[1])}]" in readme
    listed = lambda x: "{}, {}, {} and {}".format(*(f"{signed(d)} [{limits(p)}]" for d, p, _ in x.values()))
    assert f"the four planned differences are {listed(numbers['placed'])}." in readme
    assert f"Without the 9 games they are {listed(numbers['groups']['games with one starting place'][2])}." in readme and numbers["groups"]["games with one starting place"][0] == 81


def test_the_parts_of_the_games(numbers, readme):
    cells = lambda x: " | ".join(signed(d) for d, *_ in x.values())
    g = numbers["groups"]
    assert f"| all 90 | {cells(numbers['planned'])} |" in readme
    assert f"| only the note about a mug ({g['note: cool-1'][0]}) | {cells(g['note: cool-1'][2])} |" in readme
    pot = [f"{signed(d)}" + (f" [{limits(p)}]" if i in (1, 2) else "") for i, (d, p, _) in enumerate(g["note: cool-2"][2].values())]
    assert f"| only the note about a pot ({g['note: cool-2'][0]}) | {' | '.join(pot)} |" in readme
    assert f"| the {g['games: new'][0]} new games | {cells(g['games: new'][2])} |" in readme
    old = g["games: of the study on old memories"]
    assert f"| the {old[0]} games of the study on old memories | {cells(old[2])} |" in readme
    for name in ("room", "kind of object"):
        size, ranges = numbers["without one " + name]
        assert f"| each of the {size} {name.replace('kind', 'kinds') if ' ' in name else name + 's'} left out in turn | " + " | ".join(f"{signed(a)} to {signed(b)}" for a, b in ranges.values()) + " |" in readme


def test_counts_in_the_readme(data, numbers, readme):
    games, notes, records, answers = data
    assert f"Of {sum(len(r['actions']) for r in records):,} answers {sum(r['invalid_answers'] for r in records):,} held no action" in readme
    assert f"(from {sum(a in (None, 'None') for r in records for a in r['actions']):,} our parser could extract none) and {sum(r['truncated_answers'] for r in records)} were cut" in readme
    odd = [r for r in records if r["won"] and not check.placed(r)]
    two = {t for t in notes if check.two_places(t, games[t])}
    won_without_putting = {r["task"] for r in odd}
    assert f"In {len(odd)} wins the last action is the cooling itself. All are in {len(won_without_putting)} of the {len(two)} games" in readme and won_without_putting <= two and all(r["actions"][-1].startswith("cool ") for r in odd)
    count = lambda m: sum(a["moment"] == m for a in answers)
    assert f"({count('after_pickup'):,} plays)" in readme and f"({count('first_put'):,} plays)" in readme
    assert f"({sum(' some ' in n['goal_in_game'] for n in notes.values())} games) we show" in readme
    assert sorted({len(n["notes"]["control"]) - 1 for n in notes.values()}) == [9, 12] and sum(len(n["notes"]["control"]) == 10 for n in notes.values()) == 1
    washed = {}
    for v in ("without_fridge", "whole_note"):
        rows = [r for r in records if r["version"] == v]
        washed[v] = sum(any(re.match(rf"You clean the {check.names(r['task'])[0]} ", o) for o in r["replies"]) and not check.course(r)["cooled"] for r in rows)
    assert f"in {washed['without_fridge']} plays it washed the object in the sink and never cooled it, against {washed['whole_note']} with the whole note" in readme
    assert "in {} of {} plays with the advice only, and in {} of {} with the whole note".format(*numbers["quotes"]["advice_only"], *numbers["quotes"]["whole_note"]) in readme
    words = lambda v: len(check.LINES[v].split())
    assert f"{words('whole_note') - words('advice_only')} words shorter" in readme


def test_quote_is_in_the_data(data, readme):
    quote = "This is specific to a mug and a sidetable, not a pan or stoveburner."
    assert quote in readme and any(quote in " ".join(a["answer"].split()) for a in data[3] if a["version"] == "whole_note")


def test_chart_and_replay(numbers):
    chart = load("make_chart")
    for theme in chart.THEMES:
        assert (PACKAGE / f"chart-{theme}.svg").read_bytes() == chart.chart(theme, numbers["table"]).encode("utf-8")
    replay = (PACKAGE / "replay.txt").read_text(encoding="utf-8")
    assert "\nagree: 1620\ndiffer: 0\n" in replay and hashlib.sha256((PACKAGE / "records.jsonl").read_bytes()).hexdigest() in replay


def test_other_pages(numbers):
    t, (d, p, _) = numbers["table"], numbers["planned"]["advice only - whole note"]
    won = lambda v: f"{t[v]['won']:.1f}%"
    front = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"won {won('whole_note')} of the plays with a note about a lost game" in front and f"{won('advice_only')} with that advice alone ({-100 * d:.1f} points fewer, {turned(p).replace(', ', ' to ')}) and {won('control')} with" in front
    e, q, _ = numbers["planned"]["from a win - whole note"]
    same = f"{signed(e)}, {limits(q).replace(', ', ' to ')})"
    assert same in front
    page = (ROOT / "docs/questions/outdated-memory.md").read_text(encoding="utf-8").split("## Keep only the advice, or the whole note?")[1]
    rows = [x.rsplit("| ", 1)[1].rstrip(" |") for x in page.split("## ")[0].splitlines() if x.startswith("| ") and x.endswith("% |")]
    assert rows == [won(v) for v in ("whole_note", "from_a_win", "without_fridge", "advice_only", "name_only", "control")]
    assert f"the whole note was {-100 * d:.1f} points better ({turned(p).replace(', ', ' to ')})" in page
    d, p, _ = numbers["planned"]["without fridge - whole note"]
    assert f'dropping "in the fridge" cost {-100 * d:.1f} points ({turned(p).replace(", ", " to ")})' in page and same.replace(",", " points,", 1) in page
    pot = numbers["groups"]["note: cool-2"][2]
    assert "({:.1f} and {:.1f} points)".format(*(-100 * pot[k][0] for k in ("without fridge - whole note", "advice only - whole note"))) in page
    row = next(x for x in (ROOT / "data/lab/experiment-registry.csv").read_text(encoding="utf-8").splitlines() if x.startswith("ALFWORLD-LESSON-STORY-90-QWEN3-4B,"))
    for name, (d, p, _) in numbers["planned"].items():
        assert f"{name} {100 * d:+.1f} [{100 * p[0]:.1f},{100 * p[1]:.1f}]" in row
