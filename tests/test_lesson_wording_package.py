"""The lesson-wording package: README, chart and other pages follow the data, and check.py notices wrong data."""
import copy
import hashlib
import importlib.util
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "data/lab/alfworld-lesson-wording-50-qwen3-4b"


def load(name):
    spec = importlib.util.spec_from_file_location(f"lesson_wording_{name}", PACKAGE / f"{name}.py")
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
    return check.numbers(data[1], data[2])


@pytest.fixture(scope="module")
def readme():
    return " ".join((PACKAGE / "README.md").read_text(encoding="utf-8").split())


def test_check_passes(capsys):
    check.main()
    assert "OK: 50 sets of notes, 750 first prompts" in capsys.readouterr().out


def drop_a_note(n):
    n["notes"]["general"].pop()


def wrong_place(n):
    n["notes"] = {v: [x.replace(f"the {n['object']} was at {n['current']}.", f"the {n['object']} was at toaster 9.") for x in lines] for v, lines in n["notes"].items()}


def two_versions_the_same(n):
    n["notes"]["correcting"] = list(n["notes"]["specific"])


def lesson_about_the_wanted_object(n):
    other = re.search(r"Task: put a clean (\w+) in ", " ".join(n["notes"]["specific"]))[1]
    n["notes"] = {k: [x.replace(f" {other} ", f" {n['object']} ") if "played another game" in x else x for x in v] for k, v in n["notes"].items()}


@pytest.mark.parametrize("edit, message", [(drop_a_note, "versions in"), (wrong_place, "places in"), (two_versions_the_same, "versions in"), (lesson_about_the_wanted_object, "event in")])
def test_check_notices_wrong_notes(data, edit, message):
    games, notes = data[0], copy.deepcopy(data[1])
    edit(notes[sorted(notes)[5]])
    with pytest.raises(SystemExit, match=message):
        check.check_notes(games, notes)


def cleaning_that_did_not_happen(rows):
    r = next(r for r in rows if r["won"] and r["actions"][-1].startswith("move "))
    i = next(i for i, a in enumerate(r["actions"]) if (a or "").startswith("clean "))
    r["actions"][i], r["replies"][i] = "look", "You look around."


def loss_as_a_win(rows):
    next(r for r in rows if not r["won"])["won"] = True


def swap_versions(rows):
    a, b = [r for r in rows if r["task"] == rows[0]["task"] and r["repeat"] == 1 and r["version"] in ("specific", "general_and_correcting")]
    a["version"], b["version"] = b["version"], a["version"]


def one_more_invalid_answer(rows):
    rows[7]["invalid_answers"] += 1


def play_twice(rows):
    rows[3] = rows[2]


@pytest.mark.parametrize("edit, message", [(cleaning_that_did_not_happen, "win or loss"), (loss_as_a_win, "win or loss"), (swap_versions, "prompt of"), (play_twice, "twice"),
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


def test_readings():
    cases = {(0.10, (0.01, 0.3), 12): "helps", (0.09, (0.01, 0.3), 12): "open", (0.05, (-0.01, 0.12), 8): "does not help", (0.05, (0.01, 0.12), 8): "does not help",
             (-0.2, (-0.3, -0.1), 9): "does worse", (0.05, (-0.1, 0.2), 9): "open", (0.02, None, 3): "does not help", (0.06, None, 4): "open"}
    assert {k: check.verdict(*k) for k in cases} == cases


def signed(x):
    return f"{100 * x:+.1f}".replace("-", "−")


def limits(p):
    return ", ".join(f"{100 * x:.1f}".replace("-", "−") for x in p)


def test_readme_follows_the_numbers(numbers, readme, data):
    sentences = {v: check.SENTENCES[v][0].format(thing="object" if check.SENTENCES[v][1] else "fork", goal="sidetable") for v in check.VERSIONS}
    for v, a in numbers["table"].items():
        name = "control" if v == "control" else f"**{v.replace('_', ' ')}**"
        assert f"| {name} | {sentences[v]} | {a['won']:.1f}% | {a['sink']:.1f}% | {a['step']:.1f}% | {a['skipped']:.1f}% |" in readme, v
    for (v, _, _), bold in zip((p[1:] + ("",) for p in check.PLANNED), ("", "", "**")):
        d, p, n = numbers["planned"][f"{v} - specific"]
        assert f"| {bold}{v.replace('_', ' ')}{bold} | {bold}{signed(d)}{bold} [{limits(p)}] | {check.verdict(d, p, n)} |" in readme, v
    general, correcting, both = numbers["planned"].values()
    assert f"**{numbers['table']['general_and_correcting']['won']:.1f}%: {signed(both[0])} points [{limits(both[1])}]**" in readme
    assert f"{signed(general[0])} points for general words, {signed(correcting[0])} for the correction" in readme
    a, b = (numbers["described"][k] for k in ("both - general", "both - correcting"))
    assert f"{signed(a[0])} points [{limits(a[1])}] over general and {signed(b[0])} [{limits(b[1])}] over correcting" in readme
    a, b, c = numbers["placed"].values()
    assert f"{signed(a[0])} [{limits(a[1])}], {signed(b[0])} [{limits(b[1])}] and {signed(c[0])} [{limits(c[1])}]" in readme
    assert f"it is {signed(b[0])} [{limits(b[1])}], which the plan would call {check.verdict(*b)}" in readme
    won = {(r["task"], r["version"], r["repeat"]): r["won"] for r in data[2]}
    better = [sum(won[t, "general_and_correcting", p] - won[t, "specific", p] for p in (1, 2, 3)) for t in data[1]]
    assert f"{sum(x > 0 for x in better)} of 50 games went better with it and none worse" in readme and min(better) == 0
    sets = [numbers["groups"]["lesson", f"clean-{i}"] for i in (1, 2)]
    assert "({} and {} games; the combined version won {:.1f}% and {:.1f}%)".format(*(s[0] for s in sets), *(s[1]["general_and_correcting"] for s in sets)) in readme


def test_counts_in_the_readme(data, readme):
    _, notes, records, answers = data
    assert f"Of {sum(len(r['actions']) for r in records):,} answers {sum(r['invalid_answers'] for r in records):,} held no action" in readme
    assert f"(from {sum(a in (None, 'None') for r in records for a in r['actions'])} our parser could extract none) and {sum(r['truncated_answers'] for r in records)} were cut" in readme
    share = {}
    for v in check.VERSIONS:
        rows = [r for r in records if r["version"] == v]
        share[v] = [100 * sum(r[k] for r in rows) / sum(len(r["actions"]) for r in rows) for k in ("invalid_answers", "truncated_answers")]
    both = share["general_and_correcting"]
    assert "highest share of both ({:.1f}% and {:.1f}%)".format(*both) in readme and all(both[i] == max(s[i] for s in share.values()) for i in (0, 1))
    odd = [r for r in records if r["won"] and not check.placed(r)]
    assert f"In {len(odd)} wins the last action is the cleaning itself. In two of the rooms" in readme and len({r["task"] for r in odd}) == 2
    count = lambda m: sum(a["moment"] == m for a in answers)
    assert f"(all {count('after_pickup')} plays)" in readme and f"({count('first_put')} plays)" in readme
    assert f"({sum(' some ' in n['goal_in_game'] for n in notes.values())} games) we show" in readme
    assert f"from {len({t.rsplit('/', 1)[0].rsplit('-', 1)[1] for t in notes})} rooms" in readme
    assert round(sum(len(n["notes"]["specific"]) for n in notes.values()) / 50) == 12


def test_quotes_are_in_the_data(data, readme):
    line = next(x for x in (PACKAGE / "README.md").read_text(encoding="utf-8").splitlines() if x.startswith("> - Day"))[2:]
    assert any(line in n["notes"]["specific"] for n in data[1].values())
    for quote in ("cleanliness is determined by action", "However, for the ladle, there is no such rule mentioned."):
        assert quote in readme and any(quote in " ".join(a["answer"].split()) for a in data[3] if a["version"] == "correcting")


def test_chart_and_replay(numbers):
    chart = load("make_chart")
    for theme in chart.THEMES:
        assert (PACKAGE / f"chart-{theme}.svg").read_bytes() == chart.chart(theme, numbers["table"]).encode("utf-8")
    replay = (PACKAGE / "replay.txt").read_text(encoding="utf-8")
    assert "agree: 750" in replay and hashlib.sha256((PACKAGE / "records.jsonl").read_bytes()).hexdigest() in replay


def test_other_pages(numbers):
    t, d, p = numbers["table"], *numbers["planned"]["general_and_correcting - specific"][:2]
    front = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"won {t['specific']['won']:.1f}% of the plays with the lesson" in front and f"it won {t['general_and_correcting']['won']:.1f}% ({signed(d)} points, {100 * p[0]:.1f} to {100 * p[1]:.1f};" in front
    page = (ROOT / "docs/questions/outdated-memory.md").read_text(encoding="utf-8")
    for v in check.VERSIONS[:4]:
        sentence = check.SENTENCES[v][0].format(thing="object" if check.SENTENCES[v][1] else "fork", goal="sidetable").rstrip(".")
        assert f"| {sentence} | {t[v]['won']:.1f}% |" in page
    row = next(x for x in (ROOT / "data/lab/experiment-registry.csv").read_text(encoding="utf-8").splitlines() if x.startswith("ALFWORLD-LESSON-WORDING-50-QWEN3-4B,"))
    for name, (d, p, _) in numbers["planned"].items():
        assert f"{name.replace('_', ' ')} {100 * d:+.1f} [{100 * p[0]:.1f},{100 * p[1]:.1f}]" in row
