"""The package on "when" in front of a lesson: README, charts and other pages follow the data, and check.py notices wrong data."""
import copy
import csv
import importlib.util
from pathlib import Path

import pytest

pytest.importorskip("numpy")
ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "data/lab/alfworld-lesson-when-300-qwen3-4b"
NAME = {"when": "**when**", "words": "**words of the task**", "neutral": "**neutral opening**", "lesson": "lesson alone", "control": "control, no lesson"}


def load(name):
    spec = importlib.util.spec_from_file_location(f"lesson_when_{name}", PACKAGE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = load("check")


@pytest.fixture(scope="module")
def data():
    return check.load()


@pytest.fixture(scope="module")
def numbers(data):
    made = check.numbers(data, check.check(data))
    assert check.text(made) == (PACKAGE / "numbers.txt").read_text(encoding="utf-8")
    return made


def flat(path):
    return " ".join((ROOT / path).read_text(encoding="utf-8").split())


@pytest.fixture(scope="module")
def readme():
    return flat(PACKAGE.relative_to(ROOT) / "README.md")


def points(x, bold=False):
    d = f"{x['mean']:+.1f}"
    return (f"**{d}**" if bold else d).replace("-", "−") + f" [{x['low']:.1f}, {x['high']:.1f}]".replace("-", "−")


def to(x):
    return f"{x['low']:.1f} to {x['high']:.1f}".replace("-", "−")


def test_the_tables(numbers, readme):
    for (kind, lesson, version), x in numbers["table"].items():
        start = f"| {NAME[version]} |" if kind == "cleaning" else f"| {'cleaning' if lesson == 'clean' else 'cooling'} | {NAME[version]} |"
        assert f"{start} {x['won']} of {x['plays']} ({100 * x['won'] / x['plays']:.1f}%) | {x['ready']} | {x['not ready']} | {x['never']} |" in readme
    one, two, three = numbers["planned"].values()
    assert [check.verdict(x) for x in (one, two, three)] == ["more", "open", "open"]
    assert f"| 1. **fits: when − neutral opening** | {points(one, True)} | more |" in readme
    assert f"| 2. does not fit: when − neutral opening, mean of both lessons | {points(two)} | open |" in readme
    assert f"| 3. fits: when − words of the task | {points(three)} | open |" in readme
    for k, x in numbers["described"].items():
        row = k.replace(" - ", " − ").replace("words", "words of the task").replace("neutral", "neutral opening")
        row = row[:-6] + "lesson alone" if row.endswith("lesson") else row.replace(": lesson −", ": lesson alone −")
        assert f"| {row} | {points(x)} |" in readme


def test_the_parts(numbers, readme):
    planned, parts, left = numbers["planned"], numbers["parts"], numbers["left"]
    rows = {"only games with no record of this model playing them": "only games with no record of this model playing them", "without games of an earlier study with rules": "without the games of RULE-V2", "without games with such an object listed at the goal": "without games with such an object listed at the goal",
            "without the 12 games that list the same mug at the goal too": "without the 12 games that list the same mug at the goal too",
            "after the run: without all 23 games that list the same mug in two places": "without all 23 games that list the same mug in two places"}
    for title, name in rows.items():
        x = [parts[k, name] for k in planned]
        assert f"| {title} ({', '.join(str(y['games']) for y in x)}) | " + " | ".join(map(points, x)) + " |" in readme
    for i in (1, 2, 3):
        x = [parts[k, f"wording {i}"] for k in planned]
        assert {y["games"] for y in x} == {50} and f"| wording {i} (50 each) | " + " | ".join(map(points, x)) + " |" in readme
    assert "| each room left out in turn | " + " | ".join(f"{x['low']:+.1f} to {x['high']:+.1f}".replace("-", "−") for x in left.values()) + " |" in readme
    assert all(x["verdicts"] == [check.verdict(planned[k])] for k, x in left.items())


def test_the_sentences_with_numbers(data, numbers, readme):
    table, planned = numbers["table"], list(numbers["planned"].values())
    assert f"more than {numbers['share needed']:.1f}% of the tasks" in readme and f"worst loss that the interval allows, {-planned[1]['low']:.1f}" in readme
    cool = {v: table["heating", "cool", v] for v in ("when", "neutral", "control")}
    assert "in {} of 300 plays with \"when\", in {} of 300 with the neutral opening and in {} of 150".format(*(x["fridge"] for x in cool.values())) in readme
    assert "in {} of 300 plays (43%) with \"when\", {} of 300 (51%) with the neutral opening and {} of 150 (55%)".format(*(x["step"] for x in cool.values())) in readme
    assert "{:.1f}% and {:.1f}% against {:.1f}%".format(*(100 * x["cut"] / x["answers"] for x in cool.values())) in readme
    twice = [g for g in data["games"] if g["same_object_in_two_places"]]
    at_goal = {g["task"] for g in twice if g["same_object_listed_at_goal"]}
    assert at_goal == {g["task"] for g in twice if "-CoffeeMachine-" in g["task"]}
    assert (len(at_goal), len(twice) - len(at_goal)) == (12, 11) and "12 such games" in readme and "11 more" in readme
    wins = [p for p in data["plays"] if p["won"] and not p["replies"][-1].startswith("You move")]
    assert len(wins) == 45 and sum(p["task"] not in at_goal for p in wins) == 3 and "three of the 45 wins" in readme
    assert numbers["ends"] == {"put": 1484, "listed": 42, "put before": 3}
    assert points(numbers["losses"]) == "−10.8 [−26.2, 4.1]" and "the drop was 10.8 points larger" in readme and "(−26.2 to 4.1)" in readme
    assert f"it would be {numbers['share needed, low gain']:.0f}%" in readme
    tasks = {k: {g["task"].split("/")[1] for g in data["games"] if g["kind"] == k} for k in check.PLAYS}
    assert [len(x) for x in tasks.values()] == [134, 94] and "134 and 94 different tasks" in readme
    places = [len(n) - 1 for g in data["games"] for n in g["notes"].values()]
    assert (min(places), max(places)) == (9, 12)
    for version in ("when", "words", "neutral"):
        assert f"| {NAME[version]} | " + " | ".join(x.format("clean").strip() for x in check.OPENING[version]) + " |" in readme
        assert {len(x.split()) for x in check.OPENING[version]} == {8}
    assert all(x in readme for x in check.LESSON.values())


def test_the_other_pages(numbers):
    one, two, three = numbers["planned"].values()
    won = {k[2]: f"{100 * x['won'] / x['plays']:.1f}%" for k, x in numbers["table"].items() if k[0] == "cleaning"}
    for page in ("README.md", "docs/questions/outdated-memory.md"):
        text = flat(page)
        assert PACKAGE.name in text and all(won[v] in text for v in ("when", "words", "neutral"))
        for x in (one, two, three):
            assert f"{x['mean']:+.1f}".replace("-", "−") in text and to(x) in text
    with (ROOT / "data/lab/experiment-registry.csv").open(encoding="utf-8", newline="") as f:
        row = next(r for r in csv.DictReader(f) if r["experiment_id"] == "ALFWORLD-LESSON-WHEN-300-QWEN3-4B")
    raw = lambda x: f"{x['mean']:+.1f} [{x['low']:.1f},{x['high']:.1f}]"  # noqa: E731
    assert row["result"] == f"fits: when - neutral {raw(one)}; does not fit: when - neutral {raw(two)}; fits: when - words {raw(three)} pp"
    assert (ROOT / row["artifact_path"]).is_file() and (ROOT / row["manifest_path"]).is_file() and PACKAGE.name in flat("llms.txt")


def test_the_charts_follow_the_data(data):
    maker = load("make_chart")
    for name in maker.THEMES:
        assert (PACKAGE / f"chart-{name}.svg").read_text(encoding="utf-8") == maker.chart(name, maker.won(data))


def replace_note(d, old, new):
    g = d["games"][0]
    g["notes"] = {v: [x.replace(old, new) for x in n] if v == "clean:when" else n for v, n in g["notes"].items()}


def heating_win(d, listed):
    """A win that ends with the heating, in a game that lists the mug at the goal from the start, or in another one."""
    games = {g["task"] for g in d["games"] if g["same_object_listed_at_goal"]}
    return next(p for p in d["plays"] if p["won"] and p["replies"][-1].startswith("You heat") and (p["task"] in games) == listed)


def taken_from_the_goal(d):
    """The mug that the game lists at the goal is taken from there, so heating it does not reach the goal."""
    p = heating_win(d, True)
    i = max(i for i, x in enumerate(p["replies"]) if x.startswith("You pick up the mug"))
    place = p["actions"][i].split(" from ")[1]
    p["replies"][i], p["actions"][i] = (x.replace(place, "coffeemachine 1") for x in (p["replies"][i], p["actions"][i]))


def no_full_stop(d):
    p = next(p for p in d["plays"] if p["won"] and p["replies"][-1].startswith("You move"))
    p["replies"][-1], p["actions"][-1] = p["replies"][-1].rstrip("."), "look"


def lesson_twice(d):
    for n in d["games"][0]["notes"].values():
        line = next(x for x in n if "another game" in x)
        n[next(i for i, x in enumerate(n) if x != line)] = line


def another_mug(d):
    """In a win that ends with the heating, the cold mug put at the goal before becomes another mug."""
    p = heating_win(d, False)
    i = next(i for i, x in enumerate(p["replies"]) if x.startswith("You move the mug 1"))
    p["replies"][i], p["actions"][i] = (x.replace("mug 1", "mug 9") for x in (p["replies"][i], p["actions"][i]))


@pytest.mark.parametrize("change, message", [
    (lambda d: d["plays"].pop(), "the run is not complete"),
    (lambda d: d["plays"].append(d["plays"][0]), "the run is not complete"),
    (lambda d: next(p for p in d["plays"] if not p["won"]).update(won=True), "a win or loss does not follow"),
    (lambda d: next(p for p in d["plays"] if p["won"] and len(p["actions"]) == 20).update(won=False), "a win or loss does not follow"),
    (lambda d: next(p for p in d["plays"] if p["won"] and len(p["actions"]) < 20).update(won=False), "a wrong length"),
    (lambda d: d["plays"][0].update(run="0" * 16), "a play of another run"),
    (lambda d: replace_note(d, "object only counts", "object counts"), "not the one of the README"),
    (lambda d: replace_note(d, "was at", "is at"), "differ in more than"),
    (lambda d: replace_note(d, next(x for x in d["games"][0]["notes"]["clean:when"] if "another game" in x).split(":")[0], "- Day 31"), "differ in more than"),
    (lambda d: d["games"][0]["notes"]["clean:when"].reverse(), "differ in more than"),
    (another_mug, "does not follow"),
    (taken_from_the_goal, "does not follow"),
    (no_full_stop, "an unknown reply"),
    (lesson_twice, "not one line about a lost game"),
    (lambda d: d["plays"][0]["replies"].__setitem__(0, "Nothing happens. On the shelf 9, you see a mug 1, and a fork 1."), "does not answer|does not name"),
    (lambda d: d["plays"][0]["actions"].__setitem__(0, "look"), "does not answer the action"),
    (lambda d: d["plays"][0].update(cut_answers=21), "impossible counts"),
    (lambda d: d["games"][0].update(wording=d["games"][0]["wording"] % 3 + 1), "not the one of the README"),
])
def test_wrong_data_is_noticed(data, change, message):
    broken = copy.deepcopy(data)
    change(broken)
    with pytest.raises(ValueError, match=message):
        check.check(broken)
