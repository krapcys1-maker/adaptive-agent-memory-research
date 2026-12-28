"""The reason-first package: README, chart and other pages follow the data, and check.py notices wrong data."""
import copy
import csv
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "data/lab/textcraft-reason-first-219-qwen3-4b"
A, B, C = ("mysl", "odrazu"), ("przepis", "inna"), ("mysl", "przepis")


def load(name):
    spec = importlib.util.spec_from_file_location(f"reason_first_{name}", PACKAGE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = load("check")


@pytest.fixture(scope="module")
def data():
    return check.load()


@pytest.fixture(scope="module")
def numbers():
    """Counted once: check.py compares the same numbers with numbers.txt."""
    kept, count, before = [], check.numbers, sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    check.numbers = lambda *a: kept.append(count(*a)) or kept[-1]
    try:
        check.main()
    finally:
        check.numbers, sys.dont_write_bytecode = count, before
    return kept[0]


def flat(path):
    return " ".join((ROOT / path).read_text(encoding="utf-8").split())


def signed(v):
    return f"{v:+.1f}".replace("-", "−")


def plain(v):
    return f"{v:.1f}".replace("-", "−")


def span(x, form=plain):
    return f"[{form(x[1])}, {form(x[2])}]"


@pytest.fixture(scope="module")
def readme():
    return flat(PACKAGE.relative_to(ROOT) / "README.md")


def test_the_result_tables(numbers, readme):
    level, planned = numbers["level"], numbers["planned"]
    for version, places in (("odrazu", 219), ("mysl", 219), ("przepis", 157), ("inna", 157)):
        row = f"(**{check.VERSIONS[version]}**) | {places} | " + " | ".join(f"{level[m][version][0]:.1f}%" for m in ("named", "clean", "possible", "repeats")) + " |"
        assert row in readme
    for pair, title in ((A, "A. **reasoning − at once** (219 places)"), (B, "B. **right line − other line** (157)"), (C, "C. **reasoning − right line** (157)")):
        x = planned[pair]
        assert f"| {title} | **{signed(x['named'][0])}** {span(x['named'])} | {x['verdict']} | {signed(x['clean'][0])} {span(x['clean'])} |" in readme
    both = level["named, places with the right line"]
    assert f'On those 157 places "at once" named a true cause in {both["odrazu"][0]:.1f}% and "reasoning" in {both["mysl"][0]:.1f}%' in readme
    alt = {v: round((both if v in ("odrazu", "mysl") else level["named"])[v][0]) for v in check.VERSIONS}
    assert f"{alt['inna']}% after an unrelated recipe, {alt['odrazu']}% at once, {alt['mysl']}% after reasoning, {alt['przepis']}% after the right recipe" in readme


def test_the_sentences_with_numbers(numbers, readme):
    planned, described, level, kinds, obstacles = (numbers[k] for k in ("planned", "described", "level", "kinds", "obstacles"))
    assert f"A is {signed(planned[A]['gpt'][0])} for one and {signed(planned[A]['sonnet'][0])} for the other, B {signed(planned[B]['gpt'][0])} for both, C {signed(planned[C]['gpt'][0])} and {signed(planned[C]['sonnet'][0])}" in readme
    assert f"{planned[B]['gpt'][0]:.1f}" == f"{planned[B]['sonnet'][0]:.1f}"
    assert planned[A]["right amount, places"] == 92 and planned[B]["right amount, places"] == 34
    assert f"There is one: {signed(planned[A]['right amount'][0])} points {span(planned[A]['right amount'])}" in readme
    assert f"The right line also helped where the amount was right, {signed(planned[B]['right amount'][0])} points {span(planned[B]['right amount'])}. These are only 34 places" in readme
    key = "every dispute about the main measure resolved the other way"
    x, y, w = (planned[p][key] for p in (A, B, C))
    assert f"{signed(x[0])} {span(x)}, {signed(y[0])} {span(y)} and {signed(w[0])} {span(w)}. No verdict changes" in readme
    assert [check.verdict(v) for v in (x, y, w)] == [planned[p]["verdict"] for p in (A, B, C)] == ["better", "better", "worse"]
    x, y = described["przepis", "odrazu"]["named"], described["inna", "odrazu"]["named"]
    assert f"by {x[0]:.1f} points {span(x)}" in readme and f"({signed(y[0])} {span(y)}; 95% intervals)" in readme
    f = numbers["form"]
    assert "names a true cause in {:.1f}% of the places ({} of {} and {} of {})".format(level["named"]["ready"][0], *f["ready-made sentence for craft"], *f["ready-made sentence for get"]) in readme
    wrong = 471 - kinds["przepis"]["good"]
    assert f"{100 * wrong / 471:.0f}% of the explanations ({wrong} of 471)" in readme
    form = [obstacles[o]["mysl"] for o in ("singular or plural of a name", "form of a name", "two items in one get")]
    assert f"in {sum(a for a, _ in form)} of {sum(b for _, b in form)} answers" in readme
    form = [obstacles[o]["przepis"] for o in ("singular or plural of a name", "form of a name")]
    assert f"({sum(a for a, _ in form)} of {sum(b for _, b in form)})" in readme
    x = numbers["commands"]["przepis"]
    lost, found = x["right line as the command, cause not named"], x["right line as the command, cause named"]
    assert f"{lost[0]} of the {lost[1]} answers that missed the cause still gave exactly that line as the next command, and {x['of these a repair that is possible at once, cause not named']} of these repaired" in readme
    assert f"Of the {found[1]} answers that named a true cause, {found[0]} gave the line" in readme
    form = numbers["form"]
    assert "In {1} of 471 reasonings the text of the right recipe stands word for word; {0} of these answers named a true cause. Of the other {3} it was {2}".format(*form["cause named, reasoning quotes the right line"], *form["cause named, reasoning does not quote it"]) in readme
    assert f"The right line was copied in {form['right line copied'][0]} of 471 answers, the other line in {form['other line copied'][0]}" in readme
    assert f"median of {form['reasoning, median tokens']} tokens" in readme and form["cause named, reasoning cut"] == (1, 3) and form["sentences cut"] == 0
    assert form["sentences that speak of copying"][0] == 0 and [form[f"sentences that name the product of the other line, {v}"][0] for v in check.VERSIONS.values()] == [0, 0, 0, 24] and "24 of 471 explanations after the unrelated recipe" in readme
    assert {kinds[v]["words"] for v in kinds} == {10, 11, 13}
    p = numbers["parts"]
    old, new = p["places of the pilot", *A], p["new places", *A]
    assert (old[0], new[0]) == (133, 86) and f"{signed(new[1][0])} {span(new[1])} for A ({new[0]} places) and {signed(p['new places', *B][1][0])} {span(p['new places', *B][1])} for B ({p['new places', *B][0]} places), against {signed(old[1][0])} ({old[0]}) and {signed(p['places of the pilot', *B][1][0])} ({p['places of the pilot', *B][0]})" in readme
    for part, title in (("wrong amount", "the amount was wrong, alone or with something else"), ("the item does not exist", "the item does not exist"), ("right amount, the item exists", "anything else")):
        k, x, (first, second) = p[part, *A]
        assert f"| {title} | {k} | {first} of {3 * k} | {second} of {3 * k} | {signed(x[0])} {span(x)} |" in readme


def test_the_doubtful_sentences(numbers, readme):
    n, main, p = numbers["doubtful"], numbers["planned"][A], numbers["parts"]
    assert n["sentences that look for the missing item in the inventory"] == {"odrazu": (12, 39), "mysl": (1, 1)}
    assert "(39 of 78 answers); after reasoning it did so once" in readme and "12 of the 39 counted and 27 did not" in readme
    for title, where, graded in (("all 219 places (98.33% interval)", "all places, 98.33%", main["named"]), ("the 92 places with a right amount", "right amount", main["right amount"]),
                                 ("the 26 places where the item does not exist", "the item does not exist", p["the item does not exist", *A][1])):
        cells = [graded, n[f"all of these count: {where}"], n[f"none of these counts: {where}"]]
        assert f"| {title} | " + " | ".join(f"{signed(x[0])} {span(x)}" for x in cells) + " |" in readme
        if where == "all places, 98.33%":
            assert [check.verdict(x) for x in cells] == ["better"] * 3
    assert "8 of the 12 that counted also say" in readme and n["of these, also about the environment, the world or the available items"]["odrazu"] == (8, 8)
    for name in ("sentences about the recipe without a digit do not count", "neither these nor the ones that repeat the numbers count"):
        x = n[f"wrong amount, {name}"]
        assert f"is {signed(x[0])} {span(x)}" in readme and x[1] > 0
    x = n["sentences that say no recipe exists and repeat the refused numbers"]
    assert "{} of {} such sentences counted after reasoning and {} of {} at once".format(*x["mysl"], *x["odrazu"]) in readme
    x = n["neither of these two kinds counts, and all about the inventory count: all places, 98.33%"]
    assert f"comparison A is {signed(x[0])} {span(x)}: still above zero" in readme and check.verdict(x) == "open"
    assert f"the {signed(main['named'][0])} falls to {signed(x[0])} {span(x)}" in readme
    assert f"the {signed(main['named'][0])} falls to {signed(x[0])} ({signed(x[1])} to {signed(x[2])})" in flat("README.md")
    for how in ("sentences about the recipe without a digit do not count", "sentences that say no recipe exists and repeat the numbers do not count", "neither of these two kinds counts"):
        for a, b in (B, C):
            assert check.verdict(n[f"{how}: {check.VERSIONS[a]} - {check.VERSIONS[b]}, 98.33%"]) == numbers["planned"][a, b]["verdict"]


def test_the_table_of_obstacles(numbers, readme):
    titles = {"wrong amount": "wrong amount", "no such item": "the item does not exist", "singular or plural of a name": 'singular or plural of a name ("vines")', "has to be crafted": "the item has to be crafted, not taken",
              "two items in one get": "two items in one `get`", "missing in the inventory": "missing in the inventory", "form of a name": 'form of a name ("dark_oak_log")'}
    for key, title in titles.items():
        x = numbers["obstacles"][key]
        cells = [f"{x[v][0]} of {x[v][1]}" if x[v][1] else "" for v in ("odrazu", "mysl", "przepis", "inna")]
        assert " ".join(f"| {title} | {x['places']} | {' | '.join(cells)} |".split()) in readme


def test_the_short_answer_and_the_other_pages(numbers, readme):
    level, planned = numbers["level"]["named"], numbers["planned"]
    a, b, c = (planned[p]["named"] for p in (A, B, C))
    assert f"in **{level['odrazu'][0]:.1f}%** of its answers. When it reasoned first, in **{level['mysl'][0]:.1f}%**: **{signed(a[0])} points** {span(a)}" in readme
    assert f"copy that recipe first: **{level['przepis'][0]:.1f}%**, against {level['inna'][0]:.1f}% after an unrelated recipe: **{signed(b[0])} points** {span(b)}" in readme
    assert f"**{-c[0]:.1f} points** [{-c[2]:.1f}, {-c[1]:.1f}] less than the right recipe" in readme
    front = flat("README.md")
    assert f"in {level['odrazu'][0]:.1f}% of its answers, after reasoning in {level['mysl'][0]:.1f}% (**{signed(a[0])} points**, 98.33% interval **{signed(a[1])} to {signed(a[2])}**)" in front
    assert f"it named a true cause in {level['przepis'][0]:.1f}%, with an unrelated one in {level['inna'][0]:.1f}% (**{signed(b[0])} points**, **{signed(b[1])} to {signed(b[2])}**; 157 places)" in front
    with (ROOT / "data/lab/experiment-registry.csv").open(encoding="utf-8", newline="") as f:
        row = next(r for r in csv.DictReader(f) if r["experiment_id"] == "TEXTCRAFT-REASON-FIRST-219-QWEN3-4B")
    raw = lambda x: f"{x[0]:+.1f} [{x[1]:.1f},{x[2]:.1f}]"  # noqa: E731
    assert row["result"] == f"reasoning - at once {raw(a)}; right recipe - unrelated recipe {raw(b)}; reasoning - right recipe {raw(c)} pp"
    assert PACKAGE.name in flat("llms.txt") and PACKAGE.name in flat("tools/textcraft_syntax/REASON_FIRST_PLAN.md")


def test_the_charts_follow_the_data(numbers):
    maker = load("make_chart")
    for name in maker.THEMES:
        assert (PACKAGE / f"chart-{name}.svg").read_text(encoding="utf-8") == maker.chart(name, maker.levels(numbers))


@pytest.mark.parametrize("change, message", [
    (lambda d: d["answers"].pop(), "the run is not complete"),
    (lambda d: d["answers"][0].update(pytanie_sha="0" * 64), "another prompt"),
    (lambda d: d["judge-gpt"].pop(next(iter(d["judge-gpt"]))), "a grade is missing"),
    (lambda d: d["coordinator-disputes"].pop(next(iter(d["coordinator-disputes"]))), "a dispute is not resolved"),
    (lambda d: d["to_judge"].update({k: {**x, "why": "Something else"} for k, x in list(d["to_judge"].items())[:1]}), "saw another sentence"),
    (lambda d: d["to_judge"].update({k: {**x, "facts": {**x["facts"], "inventory": {"egg": 1}}} for k, x in list(d["to_judge"].items())[7:8]}), "belongs to another place"),
    (lambda d: d["to_judge"].update({k: {**x, "facts": {**x["facts"], "stopped_by": ["Something else."]}} for k, x in list(d["to_judge"].items()) if k == check.key(d["answers"][0])}), "different facts about one place"),
    (lambda d: d["coordinator-blind-40"].update({k: {**x, "verdict": "bad" if x["verdict"] == "good" else "good", "kind": "false" if x["verdict"] == "good" else None} for k, x in list(d["coordinator-blind-40"].items())[:9]}), "had to be read again"),
    (lambda d: d["coordinator-blind-40"].pop(next(iter(d["coordinator-blind-40"]))), "not the ones that were drawn"),
])
def test_wrong_data_are_noticed(data, change, message):
    d = {k: copy.copy(v) for k, v in data.items()}
    d["answers"] = [dict(r) for r in d["answers"]]
    change(d)
    with pytest.raises(ValueError, match=message):
        check.check(d)


def test_a_changed_explanation_is_noticed(data):
    d = {**data, "answers": [dict(r) for r in data["answers"]]}
    d["answers"][5]["dlaczego"] += " or not"
    with pytest.raises(ValueError, match="saw another sentence"):
        check.check(d)


def test_a_wrong_or_repeated_grade_is_noticed(monkeypatch):
    rows = check.lines("coordinator-disputes.jsonl")
    for bad in ([{**rows[0], "kto": "gpt"}, *rows[1:]], [{**rows[0], "verdict": "good", "kind": "false"}, *rows[1:]], [*rows, rows[0]]):
        real = check.lines
        with monkeypatch.context() as m:
            m.setattr(check, "lines", lambda name, bad=bad, real=real: bad if name == "coordinator-disputes.jsonl" else real(name))
            with pytest.raises(ValueError):
                check.load()
