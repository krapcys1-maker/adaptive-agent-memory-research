"""The next-game package: README, chart and other pages follow the data, and check.py notices wrong data."""
import copy
import csv
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "data/lab/textcraft-next-game-76-qwen3-4b"


def load(name):
    spec = importlib.util.spec_from_file_location(f"next_game_{name}", PACKAGE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = load("check")


@pytest.fixture(scope="module")
def data():
    return check.load()


@pytest.fixture(scope="module")
def numbers(data):
    check.frozen_files()
    made = check.numbers(data, check.check(data))
    assert check.text(made) == (PACKAGE / "numbers.txt").read_text(encoding="utf-8")
    return made


def flat(path):
    return " ".join((ROOT / path).read_text(encoding="utf-8").split())


@pytest.fixture(scope="module")
def readme():
    return flat(PACKAGE.relative_to(ROOT) / "README.md")


def minus(text):
    return text.replace("-", "−")


def difference(x, scale=100):
    return minus(f"{scale * x['mean']:+.1f}"), minus(f"[{scale * x['low']:.1f}, {scale * x['high']:.1f}]")


def test_the_tables(numbers, readme):
    for v, x in numbers["level"].items():
        assert f"| {check.VERSIONS[v]} | {x['won']} ({100 * x['won'] / 228:.1f}%) | {x['wrong'] / 228:.1f} | {100 * x['cut'] / x['steps']:.1f}% |" in readme
    main = numbers["main"]
    assert "| 1 | **Main:** true cause − neutral, games won | **{}** {} |".format(*difference(main)) + f" {main['p']:.3f} | | not shown |" in readme
    assert min(main["low"], main["source low"]) < 0 < min(main["high"], main["source high"])
    for group, (a, b, what), x in [(g, k, x) for g, name in ((2, "second"), (3, "third")) for k, x in numbers[name].items()]:
        d, i = difference(x, 100 if what == "won" else 1)
        verdict = "shown" if check.shown(x) else "not shown"
        p = f"{x['p']:.4f}" if x["p"] < .001 else f"{x['p']:.3f}"
        d = f"**{d}**" if verdict == "shown" else d
        title = f"{check.VERSIONS[a]} − {check.VERSIONS[b]}, " + ("games won" if what == "won" else "wrong amounts per game")
        assert f"| {group} | {title} | {d} {i} | {p} | {x['holm']:.3f} | {verdict} |" in readme


def test_the_sentences_with_numbers(numbers, readme):
    level = numbers["level"]
    for v, name in (("regula", "rule"), ("prawdziwa", "true cause"), ("obojetna", "neutral"), ("falszywa", "false cause")):
        assert "{} {}".format(*difference(numbers["described"][v, "brak", "won"])) in readme.split("Against no note")[1].split("##")[0], name
    again = [round(100 * x["again"] / x["wrong"]) for x in level.values()]
    assert f"{min(again)}% to {max(again)}% repeat" in readme
    chinese = {v: x["chinese"] for v, x in level.items()}
    assert chinese.pop("falszywa") == 36 and "36 of its 228 first answers" in readme and (min(chinese.values()), max(chinese.values())) == (0, 3)
    assert "{} {}".format(*difference(numbers["without 8"])) in readme
    assert list(numbers["interrupted"].values()) == [1, 3, 5, 3, 4] and "1, 3, 5, 3 and 4 in the order of the table" in readme
    assert f"p is {numbers['all seven']['regula', 'obojetna', 'won']:.3f}" in readme
    cut = [round(100 * x["cut"] / x["steps"]) for x in level.values()]
    assert f"{cut[0]}% of the steps without a note and in {min(cut[1:])}% to {max(cut[1:])}% with one" in readme and cut.index(max(cut)) == 3


def test_one_command_was_sent_37_times(data, readme):
    most = max(sum(s["wrong_amount"] and s["command"] == c for s in g["steps"]) for g in data["games"] if g["version"] == "regula" and not g["won"] for c in {s["command"] for s in g["steps"]})
    assert most == 37 and "was sent 37 times" in readme


def test_the_notes_in_the_readme_are_the_ones_that_were_used(data, readme):
    notes = data["tasks"][0]["notatki"]
    assert " ".join("\n".join(notes["regula"].split("\n")[:3]).split()) in readme
    for v, note in notes.items():
        assert f'| **{check.VERSIONS[v]}** | "{note.split(chr(10))[3]}" |' in readme


def test_the_other_pages(numbers, readme):
    level, main, rule, false = numbers["level"], numbers["main"], numbers["third"]["regula", "obojetna", "won"], numbers["third"]["falszywa", "obojetna", "won"]
    share = {v: f"{100 * x['won'] / 228:.1f}%" for v, x in level.items()}
    assert f"won **{share['prawdziwa']}** of its games, with the neutral sentence **{share['obojetna']}**" in readme and f"The bare rule won **{share['regula']}**" in readme
    front = flat("README.md")
    to = lambda x: minus(f"{100 * x['low']:+.1f} to {100 * x['high']:+.1f}")  # noqa: E731
    assert f"won {share['prawdziwa']} of its games, with a neutral sentence {share['obojetna']} (**{difference(main)[0]} points**, 95% interval **{to(main)}**)" in front
    assert f"won {share['regula']} (**{difference(rule)[0]} points** over the neutral sentence, **{to(rule)}**)" in front
    assert f"({difference(false)[0]}, {to(false)})" in front
    with (ROOT / "data/lab/experiment-registry.csv").open(encoding="utf-8", newline="") as f:
        row = next(r for r in csv.DictReader(f) if r["experiment_id"] == "TEXTCRAFT-NEXT-GAME-76-QWEN3-4B")
    raw = lambda x: f"{100 * x['mean']:+.1f} [{100 * x['low']:.1f},{100 * x['high']:.1f}]"  # noqa: E731
    second = numbers["second"]
    assert row["result"] == (f"true cause - neutral {raw(main)}; rule - neutral {raw(rule)}; true cause - rule {raw(second['prawdziwa', 'regula', 'won'])}; "
                             f"true cause - false cause {raw(second['prawdziwa', 'falszywa', 'won'])}; false cause - neutral {raw(false)} pp")
    assert PACKAGE.name in flat("llms.txt") and PACKAGE.name in flat("tools/textcraft_syntax/NEXT_GAME_PLAN.md")


def test_the_charts_follow_the_data(data):
    maker = load("make_chart")
    for name in maker.THEMES:
        assert (PACKAGE / f"chart-{name}.svg").read_text(encoding="utf-8") == maker.chart(name, maker.won(data))


@pytest.mark.parametrize("change, message", [
    (lambda d: d["games"].pop(), "the run is not complete"),
    (lambda d: d["games"].append(d["games"][0]), "the run is not complete"),
    (lambda d: d["games"][0].update(won=not d["games"][0]["won"]), "does not follow from the last reply"),
    (lambda d: d["games"][0].update(run="0" * 16), "a game of another run"),
    (lambda d: next(s for s in d["games"][0]["steps"] if s["accepted"]).update(wrong_amount=True), "an accepted command"),
    (lambda d: d["tasks"][0]["notatki"].update(regula="Note\nother\nlines\nrule"), "the notes differ"),
    (lambda d: d.update(starts=d["starts"][:900]), "a game without a start"),
])
def test_wrong_data_is_noticed(data, change, message):
    broken = copy.deepcopy(data)
    change(broken)
    with pytest.raises(ValueError, match=message):
        check.check(broken)
