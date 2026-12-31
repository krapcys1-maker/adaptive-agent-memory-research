"""The package about old information in the newest note: README, chart and other pages follow the data, and check.py notices wrong data."""
import copy
import csv
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "data/lab/novel-memory-dated-notes-53-qwen3-4b"
SOURCE, OWN, CAREFUL = ("zrodlo", "zapisano"), ("obie_same", "zapisano"), ("obie_daty", "zapisano")


def load(name):
    spec = importlib.util.spec_from_file_location(f"old_news_{name}", PACKAGE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = load("check")


@pytest.fixture(scope="module")
def data():
    return check.load()


@pytest.fixture(scope="module")
def numbers(data):
    assert check.frozen_files() == 23
    made = check.numbers(data)
    assert check.text(made, data, check.check(data)) == (PACKAGE / "numbers.txt").read_text(encoding="utf-8")
    return made


def flat(path):
    return " ".join((ROOT / path).read_text(encoding="utf-8").split())


@pytest.fixture(scope="module")
def readme():
    return flat(PACKAGE.relative_to(ROOT) / "README.md")


def minus(text):
    return text.replace("-", "−")


def points(x):
    return minus(f"{x['mean']:+.1f}")


def span(x):
    return minus(f"[{x['low']:.1f}, {x['high']:.1f}]")


def test_the_tables(numbers, readme):
    titles = {"bez_dat": "nothing", "zapisano": "day written down (**written**, our baseline)", "mowi": "... and who said it", "zrodlo": "... and who said it and how they know (**source**)",
              "obie_same": "written, and month of the information, read by Qwen3-4B (**own month**)", "obie_daty": "written, and month of the information, set with care (**careful month**)",
              "bez_uwagi": "*for comparison:* written, but the misleading note is left out", "fragmenty": "*for comparison:* the passages of the book instead of notes"}
    for v, title in titles.items():
        x = numbers["level"][v]
        change = "" if x["change"]["good"] is None else f"{x['change']['good']:.1f}% "
        assert f"| {title} | " + " | ".join(f"{x['trap'][k]:.1f}%" for k in ("good", "value of the remark", "refusal")) + f" | {change}|" in readme, v
    more = numbers["more"][CAREFUL]
    for title, x, verdict in (("**Main 1:** source", numbers["main"][SOURCE], "open"), ("**Main 2:** own month", numbers["main"][OWN], "open"), ("Additional: careful month", more, "shown")):
        assert f"| {title} | **{points(x)}** {span(x)} | {x['holm']:.3f} | {verdict} | {points(x['price'])} {span(x['price'])} |" in readme
        assert (x["holm"] < .05) == (verdict == "shown")
    assert (more["better"], more["worse"]) == (9, 0) and "gained on 9 questions and lost on none; on the other 19 nothing changed" in readme
    for rule, title in (("always the last note", "always the last note"), ("the latest careful month", "the note with the latest careful month"), ("the latest month given by the model", "the note with the latest month as read by Qwen3-4B"),
                        ("the last note if its two careful months are the same, else the one before", "the last note if its careful month is the month of writing, else the one before")):
        a, b = (f"{v:.0f}%" if v == 100 else f"{v:.1f}%" for v in numbers["rules"][rule])
        assert f"| {title} | {a} | {b} |" in readme


def test_the_sentences_with_numbers(numbers, readme):
    source, more = numbers["main"][SOURCE]["price"], numbers["more"]
    assert f"cost **{-source['mean']:.1f} points** [{-source['high']:.1f}, {-source['low']:.1f}] where the last note was a real change" in readme
    swapped, early = more["zamienione", "obie_daty"], more["obie_opozn", "obie_daty"]
    assert f"{-swapped['mean']:.1f} points less often [{-swapped['high']:.1f}, {-swapped['low']:.1f}] (24 questions" in readme and swapped["questions"] == 24
    assert f"on all 28 it is {-numbers['swapped, all 28']['mean']:.1f}" in readme
    assert f"{-early['mean']:.1f} points less often [{-early['high']:.1f}, {-early['low']:.1f}]" in readme
    last_first, careful_first = more["zapisano_kol", "zapisano"]["price"], more["obie_kol", "obie_daty"]["price"]
    assert f"the careful month did better at a real change ({points(careful_first)} {span(careful_first)}); for written it is open ({points(last_first)} {span(last_first)})" in readme
    assert last_first["low"] < 0 < careful_first["low"]
    x = more["obie_same", "obie_daty"]
    assert f"Own month against careful month: {points(x)} {span(x)}, corrected p {x['holm']:.3f}, so open" in readme
    x = numbers["unkind"][CAREFUL]
    assert f"the difference would be {points(x)} {span(x)}" in readme
    old, plain = numbers["months"]["old remark"], numbers["months"]["ordinary note"]
    assert f"| ordinary note | {plain['answers']} | {plain['month of the chapter']} | |" in readme and f"| old remark in a trap | {old['answers']} | {old['month of the chapter']} | {old['before the change']} |" in readme
    true = numbers["months"]["true remark"]
    assert f"| true remark (a control, see below) | {true['answers']} | {true['month of the chapter']} | {true['before the change']} |" in readme
    shares = sorted(x["true remark"] for x in numbers["level"].values() if x["true remark"] is not None)
    assert len(shares) == 5 and f"It was right in {shares[0]:.1f}% to {shares[-1]:.1f}%" in readme
    assert f"asked for, {old['not in the form asked for']} of them for old remarks" in readme
    assert f"in only {old['before the change']} of {old['answers']} answers" in readme and sum(x["not in the form asked for"] for x in numbers["months"].values()) == 15
    parts = {k: v["pairs"][CAREFUL] for k, v in numbers["parts"].items()}
    assert f"{points(parts['hotel'])} {span(parts['hotel'])} in `hotel` and {points(parts['press'])} {span(parts['press'])} in `press`" in readme
    assert f"it was {points(parts['without the questions of the trial'])} {span(parts['without the questions of the trial'])}" in readme


def test_the_gain_can_be_plain_distrust(data, numbers):
    m = check.material(data)
    assert (m["different months, traps"], m["traps"], m["different months, changes"], m["changes"]) == (28, 28, 0, 25)
    assert m["swapped, oldest taken"] == m["swapped, three values"] == 60
    readme, page = flat(PACKAGE / "README.md"), flat("docs/questions/outdated-memory.md")
    assert "in 60 of 60 answers" in readme and "in all 28 traps and in none of the 25 real changes" in readme and "in all 28 traps and in none of the 25 real changes" in page
    x = numbers["parts"]["without the questions of the trial"]
    price = x["pairs"]["zrodlo", "zapisano"]["price"]
    who, day = x["level"]["mowi"]["change"]["good"], x["level"]["zapisano"]["change"]["good"]
    assert f"is {points(price)} {span(price)}, so it is no longer certain; with only the name of the speaker it stays {minus(f'{who - day:.1f}')} ({who:.1f}% right against {day:.1f}%)" in readme
    assert all("People can be mistaken or out of date." in x["prompt"] for x in data["asked"].values())


def test_the_example_is_a_real_one(data, numbers):
    raw = (PACKAGE / "README.md").read_text(encoding="utf-8")
    example = raw.split("```text\n")[1].split("```")[0].strip()
    found = [i for (i, n), x in data["asked"].items() if n == 0 and example in x["prompt"]]
    assert [data["about"][i]["wersja"] for i in found] == ["obie_daty"]
    where = data["about"][found[0]]["ksiazka"], data["about"][found[0]]["pytanie"]
    said = {v: {r["odpowiedz"].lower() for (i, _), r in data["answers"].items() if (data["about"][i]["ksiazka"], data["about"][i]["pytanie"]) == where and data["about"][i]["wersja"] == v and data["about"][i]["wydanie"] == "wrong"} for v in check.VERSIONS}
    assert said["zapisano"] == said["obie_daty"] == said["obie_same"] == {"q01: not known"} and all("mary" in a for a in said["bez_dat"])


def test_the_other_pages(numbers):
    source, own, careful = numbers["main"][SOURCE], numbers["main"][OWN], numbers["more"][CAREFUL]
    front = flat("README.md")
    for x, open_ in ((source, True), (own, True), (careful, False)):
        assert f"{points(x)} points ({minus(format(x['low'], '.1f'))} to {x['high']:.1f})" in front or f"({points(x)} points, {minus(format(x['low'], '.1f'))} to {x['high']:.1f})" in front
    assert f"right in {numbers['level']['zapisano']['trap']['good']:.1f}% of its answers" in front and f"cost {-source['price']['mean']:.1f} points where the newest note was a real change" in front
    with (ROOT / "data/lab/experiment-registry.csv").open(encoding="utf-8", newline="") as f:
        row = next(r for r in csv.DictReader(f) if r["experiment_id"] == "NOVEL-MEMORY-DATED-NOTES-53-QWEN3-4B")
    raw = lambda x: f"{x['mean']:+.1f} [{x['low']:.1f},{x['high']:.1f}]"  # noqa: E731
    assert row["result"] == (f"traps: source - written {raw(source)}; own month - written {raw(own)}; additional: careful month - written {raw(careful)} pp; "
                             f"real changes: {raw(source['price'])}; {raw(own['price'])}; {raw(careful['price'])} pp")
    assert PACKAGE.name in flat("llms.txt")
    page = flat("docs/questions/outdated-memory.md")
    for v, title in (("zapisano", "day written down"), ("zrodlo", "the same, who said it and how they know"), ("obie_same", "the same day, and the month of the information as the model read it"), ("obie_daty", "the same day, and that month set with care by a stronger model")):
        assert f"| {title} | {numbers['level'][v]['trap']['good']:.1f}% | {numbers['level'][v]['change']['good']:.1f}% |" in page
    for x in (source, own, careful):
        assert f"{points(x)} " in page and f"({minus(format(x['low'], '.1f'))} to {x['high']:.1f})" in page
    assert f"cost {-source['price']['mean']:.1f} points" in page and f"lost {-numbers['more']['obie_opozn', 'obie_daty']['mean']:.1f} points" in page and PACKAGE.name in page


def test_the_charts_follow_the_data(data):
    maker = load("make_chart")
    for name in maker.THEMES:
        assert (PACKAGE / f"chart-{name}.svg").read_text(encoding="utf-8") == maker.chart(name, maker.levels(data))


def first(table):
    return table[next(iter(table))]


def swap_a_copied_note(d):
    for (book, question, answer), x in d["grades"].items():
        story = d["notes"][book, question]
        if not x["graded_by_hand"] and check.plain(answer.split(": ", 1)[-1]) == check.plain(story["notes"][0]["fact"]):
            x["grade"] = "good" if x["grade"] == "stale" else "stale"
            return


@pytest.mark.parametrize("change, message", [
    (lambda d: d["answers"].popitem(), "the run is not complete"),
    (lambda d: d["months"].popitem(), "the run is not complete"),
    (lambda d: first(d["answers"]).update(pytanie_sha="0" * 64), "another prompt"),
    (lambda d: first(d["answers"]).update(odpowiedz="Q01: something else"), "an answer is not graded"),
    (lambda d: next(x for x in d["grades"].values() if x["graded_by_hand"]).update(grade="stale" if next(x for x in d["grades"].values() if x["graded_by_hand"])["grade"] != "stale" else "good"), "a grade given by hand was changed"),
    (swap_a_copied_note, "a copied note has the grade of another note"),
])
def test_wrong_data_is_noticed(data, change, message):
    broken = copy.deepcopy(data)
    change(broken)
    with pytest.raises(ValueError, match=message):
        check.check(broken)
