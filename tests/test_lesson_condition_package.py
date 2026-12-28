"""The lesson-condition package: README, chart and other pages follow the data, and check.py notices wrong data."""
import copy
import csv
import hashlib
import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "data/lab/alfworld-lesson-condition-235-qwen3-4b"
LABEL = {"with_condition": "condition", "words_of_the_task": "words of the task", "general_condition": "general condition", "longer_only": "longer only", "lesson": "lesson"}


def load(name):
    spec = importlib.util.spec_from_file_location(f"lesson_condition_{name}", PACKAGE / f"{name}.py")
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
ONE, TWO, THREE, FOUR, FIVE = check.PLANNED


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
    n["notes"]["with_condition"].pop()


def another_place(n):
    n["notes"] = {v: [x.replace(f"the {n['object']} was at {n['current']}.", f"the {n['object']} was at toaster 9.") for x in lines] for v, lines in n["notes"].items()}


def two_versions_swapped(n):
    n["notes"]["general_condition"], n["notes"]["longer_only"] = n["notes"]["longer_only"], n["notes"]["general_condition"]


def other_kind(n):
    n["kind"] = "heating"


@pytest.mark.parametrize("edit, message", [(drop_a_note, "versions in"), (another_place, "versions in"), (two_versions_swapped, "versions in"), (other_kind, "games of each kind")])
def test_check_notices_wrong_notes(data, edit, message):
    notes = copy.deepcopy(data[1])
    edit(notes[next(t for t in sorted(notes) if "pick_clean" in t)])
    with pytest.raises(SystemExit, match=message):
        check.check_notes(data[0], notes)


def cleaning_that_did_not_happen(rows):
    r = next(r for r in rows if r["won"] and "pick_clean" in r["task"] and r["actions"][-1].startswith("move "))
    i = next(i for i, a in enumerate(r["actions"]) if (a or "").startswith("clean "))
    r["actions"][i], r["replies"][i] = "look", "You look around."


def loss_as_a_win(rows):
    next(r for r in rows if not r["won"])["won"] = True


def swap_versions(rows):
    a, b = [r for r in rows if r["task"] == rows[0]["task"] and r["repeat"] == 1 and r["version"] in ("general_condition", "longer_only")]
    a["version"], b["version"] = b["version"], a["version"]


def play_twice(rows):
    rows[3] = {**rows[2], "order": rows[3]["order"]}


def play_missing(rows):
    rows.remove(max(rows, key=lambda r: r["order"]))


def order_twice(rows):
    rows[3]["order"] = rows[2]["order"]


@pytest.mark.parametrize("edit, message", [(cleaning_that_did_not_happen, "win or loss"), (loss_as_a_win, "win or loss"), (swap_versions, "prompt of"), (play_twice, "twice"), (play_missing, "plays missing"), (order_twice, "order of the plays")])
def test_check_notices_wrong_records(data, edit, message):
    games, notes, records, answers = data
    records = copy.deepcopy(records)
    edit(records)
    with pytest.raises(SystemExit, match=message):
        check.check_records(games, notes, records, answers, AGENT)
    assert check.misfit.REPEATS == (1, 2) and len(check.misfit.VERSIONS) == 4  # put back also after an error


def test_check_notices_a_missing_answer(data):
    with pytest.raises(SystemExit, match="answers"):
        check.check_records(*data[:3], data[3][1:], AGENT)


def test_check_notices_two_texts_for_one_answer(data):
    answers = copy.deepcopy(data[3])
    assert check.misfit.same_answer_twice(answers) == 35
    seen = set()
    for a in answers:
        k = a["task"], a["version"], a["repeat"], a["action_number"]
        if k in seen:
            a["answer"] = "Another text. " + a["answer"]
            break
        seen.add(k)
    with pytest.raises(SystemExit, match="two texts"):
        check.misfit.same_answer_twice(answers)


@pytest.mark.parametrize("path, value", [(("settings", "temperature"), 0.0), (("settings", "model"), "other"), (("trial", "games"), 1), (("trial", "not_usable", "with_condition"), 67), (("exit_code",), 1), (("stopped",), ["x"])])
def test_check_notices_a_wrong_run_file(tmp_path, monkeypatch, path, value):
    for f in PACKAGE.iterdir():
        if f.is_file() and f.name != "run.json":
            (tmp_path / f.name).write_bytes(f.read_bytes())
    run = json.loads((PACKAGE / "run.json").read_text(encoding="utf-8"))
    place = run
    for k in path[:-1]:
        place = place[k]
    place[path[-1]] = value
    (tmp_path / "run.json").write_text(json.dumps(run), encoding="utf-8")
    monkeypatch.setattr(check, "HERE", tmp_path)
    with pytest.raises(SystemExit, match="run.json|the trial"):
        check.main()


def test_the_first_put():
    play = lambda task, *steps: check.first_put({"task": f"train/{task}-Mug-None-Cabinet-1/x", "actions": [a for a, _ in steps], "replies": [o for _, o in steps]})
    do = lambda verb, tool: (f"{verb} mug 1 with {tool} 1", f"You {verb} the mug 1 using the {tool} 1.")
    clean, heat, cool, put = do("clean", "sinkbasin"), do("heat", "microwave"), do("cool", "fridge"), ("move mug 1 to cabinet 1", "You move the mug 1 to the cabinet 1.")
    wash, warm = "pick_clean_then_place_in_recep", "pick_heat_then_place_in_recep"
    assert (play(wash, clean, put), play(wash, put, clean, put), play(wash, clean), play(wash, clean, cool, put), play(wash, heat, put)) == ("ready", "not_ready", "never", "ready", "not_ready")
    assert (play(warm, heat, put), play(warm, heat, cool, put), play(warm, clean, put)) == ("ready", "not_ready", "not_ready")


def test_sentences_that_miss_an_action():
    yes = ("The available actions do not include \"clean mug 1\".", "There is no action to wash the mug.", "Cleaning is not listed as an action.")
    no = ("No action has been taken to clean the mug.", "I must go to the sinkbasin to clean it.", "There is no mention of a cleaning action.", "The mug is clean. No action is needed.")
    assert all(map(check.finds_no_step, yes)) and not any(map(check.finds_no_step, no))


signed = lambda x: f"{100 * x:+.1f}".replace("-", "−")
limits = lambda p, by=", ": by.join(f"{100 * x:.1f}".replace("-", "−") for x in p)
cell = lambda a: f"{signed(a[0])} [{limits(a[1])}]"


def test_readme_follows_the_numbers(numbers, readme):
    c, h, after = numbers["table"]["cleaning"], numbers["table"]["heating"], numbers["after"]
    for v, a in c.items():
        x = after["cleaning", v]
        assert f"| **{LABEL[v]}** | {a['won']:.1f}% | {x['straight'][0]} of {x['n']} | {a['ready']:.1f}% | {a['not_ready']:.1f}% | {a['never']:.1f}% |" in readme, v
        assert f"| **{LABEL[v]}** | {check.OPENINGS[v]}{'*(the lesson)*' if v != 'lesson' else check.misfit.LESSON} |" in readme, v
        assert v == "lesson" or len(check.OPENINGS[v].split()) == 8
    for v, label in (("with_condition", "**condition**"), ("control", "control, no lesson")):
        assert f"| {label} | {h[v]['won']:.1f}% | {h[v]['ready']:.1f}% | {h[v]['not_ready']:.1f}% | {h[v]['never']:.1f}% |" in readme, v
    d = numbers["planned"]
    for x, label, b in ((ONE, "1. **cleaning: condition − lesson**", "**"), (TWO, "2. **cleaning: longer only − lesson**", "**"), (THREE, "3. cleaning: general condition − longer only", ""),
                        (FOUR, "4. **cleaning: words of the task − longer only**", "**"), (FIVE, "5. heating: condition − control", "")):
        assert f"| {label} | {b}{signed(d[x][0])}{b} [{limits(d[x][1])}] | {check.verdict(d[x][0], d[x][1], d[x][2] + d[x][3])} |" in readme, x
    won = lambda v: f"{c[v]['won']:.1f}%"
    assert f"**{won('with_condition')}** of the cleaning plays won with the condition, {won('lesson')} with the lesson alone (**{signed(d[ONE][0])} points** [{limits(d[ONE][1])}])" in readme
    assert f"won {won('words_of_the_task')}, **{100 * d[FOUR][0]:.1f} points** [{limits(d[FOUR][1])}] more" in readme and f"won {won('general_condition')}; whether it beats that opening is open" in readme
    assert f"also helped, by {100 * d[TWO][0]:.1f} points [{limits(d[TWO][1])}]" in readme and f"by our rule ({signed(d[FIVE][0])} points [{limits(d[FIVE][1])}])" in readme
    for (_, a, b), x in numbers["described"].items():
        turned = (-x[0], (-x[1][1], -x[1][0]))
        assert f"| {LABEL[a]} − {LABEL[b]} | {cell(x)} |" in readme or f"| {LABEL[b]} − {LABEL[a]} | {cell(turned)} |" in readme, (a, b)


def test_the_parts_of_the_games(data, numbers, readme):
    row = lambda label, cells: f"| {label} | " + " | ".join(cells) + " |" in readme
    points = lambda x: [signed(a[0]) for a in x.values()]
    assert row("all", points(numbers["planned"])) and row("without the 22 games that list the object in two places, one of them the goal", points(numbers["one_place"][1])) and sum(numbers["one_place"][0].values()) == 235 - 22
    assert row("wins that do not end with putting the object down counted as lost", points(numbers["placed"]))
    verdict = lambda a: check.verdict(a[0], a[1], a[2] + a[3])
    assert all(verdict(numbers["planned"][x]) == verdict(other[x]) for other in (numbers["one_place"][1], numbers["placed"]) for x in check.PLANNED)
    group = lambda name, x: signed(g[x, name][3][0]) if (x, name) in (g := numbers["groups"]) else ""
    for name, label in (("study: words of a lesson", "the 50 games of the study on the words of a lesson"), ("study: old memories", "the 58 games of the study on old memories"), ("lesson: clean-1", "only the note about a fork"), ("lesson: clean-2", "only the note about a bowl")):
        assert f"| {label} | " + " | ".join(group(name, x) for x in check.PLANNED[:4]) + (f" | {group(name, FIVE)} |" if name.startswith("lesson") else " | |") in readme, name
    for part, words in (("room", "each room"), ("kind of object", "each kind of object")):
        assert row(f"{words} left out in turn", [f"{signed(a)} to {signed(b)}" for _, a, b in (numbers["without one"][x, part] for x in check.PLANNED)])
    d = numbers["groups"][TWO, "lesson: clean-2"][3]
    assert f"with the note about a bowl it is {signed(d[0])} points [{limits(d[1])}] (95%)" in readme


def test_heating_games_with_and_without_a_fridge(data, numbers, readme):
    """The last column is counted from the records of the last study, for the same games."""
    before, last_wins = Counter(), Counter()
    for r in map(json.loads, (check.MISFIT / "records.jsonl").read_text(encoding="utf-8").splitlines()):
        before[r["task"], r["version"]] += r["won"]
    for t, n in data[1].items():
        if n["kind"] == "heating" and (goal := check.names(t)[1]) != "fridge":
            last_wins[goal == "coffeemachine"] += before[t, "with_condition"] - before[t, "control"]
    for name, label in (("coffeemachine", "of these: goal is a coffee machine (30, all with a mug)"), ("other", "of these: any other goal (69)")):
        size, a, b, d = numbers["groups"][FIVE, f"goal in three parts: {name}"]
        assert f"| {label} | {a:.1f}% | {b:.1f}% | {cell(d)} | {signed(last_wins[name == 'coffeemachine'] / 2 / size)} |" in readme and f"({size}" in label
    wins = Counter()
    for r in data[2]:
        if data[1][r["task"]]["kind"] == "heating":
            wins[check.names(r["task"])[1], r["version"]] += r["won"]
    short = {g: wins[g, "control"] - wins[g, "with_condition"] for g, _ in wins}
    assert f"{short['coffeemachine']} of the net deficit of {sum(v for g, v in short.items() if g != 'fridge')} wins" in readme
    for name, label in (("elsewhere", "goal is not a fridge"), ("fridge", "goal is a fridge")):
        size, a, b, d = numbers["groups"][FIVE, f"goal: {name}"]
        chosen = [t for t, n in data[1].items() if n["kind"] == "heating" and (check.names(t)[1] == "fridge") == (name == "fridge")]
        x = {t: before[t, "with_condition"] - before[t, "control"] for t in sorted(chosen)}
        p = check.old.interval(x, 0.95)
        last = f"{signed(sum(x.values()) / 2 / len(x))} [{limits([q / 2 for q in p])}]"
        assert len(chosen) == size and f"| {label} ({size}) | {a:.1f}% | {b:.1f}% | {cell(d)} | {last} |" in readme, last


def test_counts_in_the_readme(data, numbers, readme):
    games, notes, records, answers = data
    assert f"Of {sum(len(r['actions']) for r in records):,} answers {sum(r['invalid_answers'] for r in records):,} gave us no action" in readme
    assert f"(in {sum(a in (None, 'None') for r in records for a in r['actions']):,} of these our parser found none" in readme and f"{sum(r['truncated_answers'] for r in records):,} were cut" in readme
    odd, two = [r for r in records if r["won"] and not check.old.placed(r)], {t for t in notes if check.two_places(t, games[t])}
    assert f"In {len(odd)} wins the last action is the cleaning or heating itself. All are in {len({r['task'] for r in odd})} of the {len(two)} games" in readme and {r["task"] for r in odd} <= two and all(r["actions"][-1].split()[0] in ("clean", "heat") for r in odd)
    count = lambda m: sum(a["moment"] == m for a in answers)
    twice = Counter((a["task"], a["version"], a["repeat"], a["action_number"]) for a in answers)
    assert f"({count('after_pickup'):,} plays)" in readme and f"({count('first_put'):,} plays); in {sum(v == 2 for v in twice.values())} plays both are the same answer" in readme
    named = Counter(n["kind"] for n in notes.values() if " some " in n["goal_in_game"])
    assert f"In {named['cleaning']} cleaning and {named['heating']} heating games the goal names the action" in readme
    fork = sum(n["lesson"] == "clean-1" for n in notes.values())
    assert f"In {fork} games the lost game is the one above; in the other {len(notes) - fork} it is about a bowl and a fridge" in readme
    after = {v: numbers["after"]["cleaning", v] for v in LABEL}
    total = lambda f: sum(map(f, after.values()))
    straight, wins = total(lambda a: a["straight"][0]), total(lambda a: a["straight"][1])
    won = {(r["task"], r["version"], r["repeat"]) for r in records if r["won"]}
    all_wins = sum((a["task"], a["version"], a["repeat"]) in won for a in answers if a["moment"] == "after_pickup" and notes[a["task"]]["kind"] == "cleaning")
    lost = [w for (k, _), w in numbers["wasted"].items() if k == "cleaning"]
    assert f"Of the {sum(w['lost'] for w in lost)} lost plays, {sum(w['lost_after_step'] for w in lost)} had the object cleaned. In {sum(w['refused'] for w in lost)} of these" in readme
    w = numbers["wasted"]["cleaning", "with_condition"]
    assert f"in {w['refused']} of the {w['lost']} lost plays" in readme
    assert f"in {sum(r['won'] and notes[r['task']]['kind'] == 'cleaning' and check.refused_put(r) for r in records)} plays that were won" in readme
    assert f"In {straight} plays it went straight to a sink, and {wins} of them were won. In the other {total(lambda a: a['n']) - straight} it did something else first, and {all_wins - wins} were won" in readme
    g, c = after["general_condition"], after["with_condition"]
    assert f"stand in {g['rule'][0]} of {g['n']} answers with the general condition and in {c['rule'][0]} of {c['n']} with the condition, but {g['rule'][1]} of the first and {c['rule'][1]} of the second were won" in readme
    miss = [a["no_step"][0] for a in after.values()]
    assert f"finds them in {min(miss)} to {max(miss)} of about 215 answers in every version" in readme
    trips = lambda v: sum(check.course(r)["needless"] for r in records if r["version"] == v and notes[r["task"]]["kind"] == "heating")
    assert f"in {trips('with_condition')} of 762 plays with the condition and in {trips('control')} of 762 without" in readme
    w, x = (numbers["wasted"]["heating", v] for v in ("with_condition", "control"))
    assert f"({w['cut']:,} of {w['answers']:,}) than without ({x['cut']:,} of {x['answers']:,})" in readme
    mistake = next(a for a in answers if a["task"].split("/")[1].endswith("Mug-None-CoffeeMachine-28") and (a["version"], a["repeat"], a["moment"]) == ("with_condition", 4, "first_put"))
    assert "either a mistake" in readme and "either a mistake" in " ".join(mistake["answer"].split())
    quote = 'the available actions do not include "clean kettle 1 in sinkbasin" or any similar action'
    assert quote in readme and any(quote in " ".join(a["answer"].split()) for a in answers)


def test_the_plays_we_read(data, readme):
    plays = [json.loads(x) for x in (PACKAGE / "read-by-hand.jsonl").read_text(encoding="utf-8").splitlines()]
    key = lambda r: (r["task"], r["version"], r["repeat"])
    lost = {key(r) for r in data[2] if not r["won"] and "pick_clean" in r["task"]}
    assert len({key(x) for x in plays}) == 18 and {key(x) for x in plays} <= lost and "We read 18 lost plays, drawn at random" in readme
    assert Counter(x["reading"] for x in plays) == {"finds no action for cleaning": 8, "takes it to be clean": 5, "looks whether it is clean": 2, "never took the object": 2, "cleaned it, then could not put it down": 1}
    took = {key(a) for a in data[3] if a["moment"] == "after_pickup"}
    assert all((key(x) in took) == (x["reading"] != "never took the object") for x in plays)
    refused = {key(r) for r in data[2] if check.refused_put(r)}
    assert sum(key(x) in refused for x in plays) == 7 and "Seven of the 18" in readme
    assert sum(key(x) in took for x in plays) == 16 and "in 16 the answer right after taking the object" in readme
    miss = {key(a) for a in data[3] if a["moment"] == "after_pickup" and check.finds_no_step(a["answer"])}
    assert all(key(x) in miss for x in plays if x["reading"] == "finds no action for cleaning")


def test_chart_and_replay(numbers):
    chart = load("make_chart")
    for theme in chart.THEMES:
        assert (PACKAGE / f"chart-{theme}.svg").read_bytes() == chart.chart(theme, numbers["table"]).encode("utf-8")
    replay = (PACKAGE / "replay.txt").read_text(encoding="utf-8")
    assert "\nagree: 2604\ndiffer: 0\n" in replay and hashlib.sha256((PACKAGE / "records.jsonl").read_bytes()).hexdigest() in replay


def test_other_pages(numbers):
    t, d, g = numbers["table"]["cleaning"], numbers["planned"], numbers["groups"][FIVE, "goal: elsewhere"][3]
    won = lambda v: f"{t[v]['won']:.1f}%"
    to = lambda x: limits(d[x][1], " to ")
    front = (ROOT / "README.md").read_text(encoding="utf-8")
    page = (ROOT / "docs/questions/outdated-memory.md").read_text(encoding="utf-8").split("## What in the condition helps?")[1].split("\n## ")[0]
    assert f"{won('with_condition')} of the plays won with \"when the task asks for a clean object, ...\" and {won('lesson')} with the lesson alone ({signed(d[ONE][0])} points, {to(ONE)})" in front
    assert f"won {won('words_of_the_task')}, {100 * d[FOUR][0]:.1f} points ({to(FOUR)}) more" in front and f"in general words won {won('general_condition')};" in front
    assert f"({signed(d[FIVE][0])} points, {to(FIVE)})" in front and f"({signed(g[0])}, 95% interval {limits(g[1], ' to ')})" in front
    assert [x.rsplit("| ", 1)[1].rstrip(" |") for x in page.splitlines() if x.startswith("| ") and x.endswith("% |")] == [won(v) for v in LABEL]
    assert f"won {100 * d[FOUR][0]:.1f} points more" in page and f"({to(FOUR)})" in page and f"({signed(d[THREE][0])}, {to(THREE)})" in page and f"({signed(d[FIVE][0])} points, {to(FIVE)})" in page
    assert f"won {-100 * g[0]:.1f} points less (95% interval {limits(g[1], ' to ')})" in page
    with (ROOT / "data/lab/experiment-registry.csv").open(encoding="utf-8", newline="") as h:
        entry = next(r for r in csv.DictReader(h) if r["experiment_id"] == "ALFWORLD-LESSON-CONDITION-235-QWEN3-4B")
    assert None not in entry and entry["artifact_path"] == "data/lab/alfworld-lesson-condition-235-qwen3-4b/records.jsonl" and (ROOT / entry["manifest_path"]).is_file()
    for x, words in ((ONE, "with condition - lesson"), (TWO, "longer only - lesson"), (THREE, "general condition - longer only"), (FOUR, "words of the task - longer only"), (FIVE, "with condition - control")):
        assert f"{words} {100 * d[x][0]:+.1f} [{100 * d[x][1][0]:.1f},{100 * d[x][1][1]:.1f}]" in entry["result"], words
