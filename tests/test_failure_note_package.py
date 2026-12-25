"""The failure-note package: README, chart and other pages follow the data, and check.py notices wrong numbers."""
import csv
import gzip
import importlib.util
import json
import re
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NAME = "alfworld-failure-note-179"
PACKAGE = ROOT / "data/lab" / NAME


def load(name, folder=PACKAGE):
    spec = importlib.util.spec_from_file_location(f"failure_note_{name}", folder / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = load("check")


@pytest.fixture(scope="module")
def tables():
    rows = list(csv.DictReader((PACKAGE / "per_episode.csv").open(encoding="utf-8", newline="")))
    return {m: [r for r in rows if r["model"] == m] for m in check.REPORTS}


@pytest.fixture
def copy(tmp_path):
    """The package and the check it uses, in the same places."""
    earlier = "alfworld-goal-wording-137"
    shutil.copytree(PACKAGE, tmp_path / NAME, ignore=shutil.ignore_patterns("__pycache__"))
    (tmp_path / earlier).mkdir()
    shutil.copy(PACKAGE.parent / earlier / "check.py", tmp_path / earlier)
    return tmp_path / NAME


def test_check_passes(capsys):
    check.main()
    assert "All recomputed numbers agree with the reports." in capsys.readouterr().out


@pytest.mark.parametrize("change, message", [({"won": "0", "won_step": "", "solved": "0"}, "won, solved and steps"), ({"won_step": "49", "solved": "0"}, "won, solved and steps"),
                                             ({"took_object": "1"}, "steps and actions"), ({"note": "cool-1"}, "two notes"), ({"tokens": "9999999"}, "tokens"), ({"truncated": "900"}, "answers")])
def test_check_notices_a_wrong_row(copy, change, message):
    path = copy / "per_episode.csv"
    lines = path.read_text(encoding="utf-8").splitlines()
    names = lines[0].split(",")
    i, row = next((i, r) for i, x in enumerate(lines) if (r := dict(zip(names, x.split(","), strict=True)))["won"] == "1" and r["arm"] == "note_fact" and "pick_clean" in r["task"] and int(r["took_object"] or 0) > 1)
    lines[i] = ",".join({**row, **change}[n] for n in names)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(SystemExit, match=message):
        load("check", copy).main()


def test_check_notices_other_actions(copy):
    path = copy / "actions.jsonl.gz"
    plays = [json.loads(x) for x in gzip.decompress(path.read_bytes()).decode("utf-8").splitlines()]
    play = next(p for p in plays if p["arm"] == "type_rule" and any((a or "").startswith("clean ") for a in p["actions"]))
    play["actions"] = ["look" if (a or "").startswith("clean ") else a for a in play["actions"]]
    path.write_bytes(gzip.compress("".join(json.dumps(p) + "\n" for p in plays).encode("utf-8")))
    with pytest.raises(SystemExit, match="steps and actions"):
        load("check", copy).main()


def test_check_notices_a_changed_report(copy):
    path = copy / "report-qwen35-9b.json"
    text, n = re.subn(r'"diff": -0\.0782', '"diff": -0.0882', path.read_text(encoding="utf-8"), count=1)
    assert n == 1
    path.write_text(text, encoding="utf-8")
    with pytest.raises(SystemExit, match="differs from the report"):
        load("check", copy).main()


def signed(x):
    return f"{100 * x:+.1f}".replace("-", "−")


def limits(c):
    return "[" + ", ".join(f"{100 * x:.1f}".replace("-", "−") for x in c["ci"]) + "]"


def claims(rows, level=check.LEVEL, limit=50):
    tab = check.table(rows, limit)
    out = [check.contrast(tab, check.minus(x, y), level) for _, x, y in check.CLAIMS]
    return [(signed(c["diff"]), limits(c), check.verdict(c, i)) for i, c in enumerate(out, 1)]


def test_readme_follows_the_data(tables):
    text = " ".join((PACKAGE / "README.md").read_text(encoding="utf-8").split())
    front = (ROOT / "README.md").read_text(encoding="utf-8")
    page = (ROOT / "docs/questions/own-experience.md").read_text(encoding="utf-8")
    for model, rows in tables.items():
        for limit in (20, 50):
            tab = check.table(rows, limit)
            row = " | ".join(f"{100 * check.share(tab, a):.1f}%" for a in check.ARMS)
            assert f"| {model}, {limit} steps | {row} |" in text
        cells = [f"{100 * check.share(tab, a):.1f}%" for a in check.ARMS]
        assert f"| {model} | {' | '.join(cells[:4])} |" in page
        assert f"{cells[1]} against {cells[0]} with {model}" in front and cells[3] in front
        of = check.groups(rows)
        for name in ("cleaning", "cooling"):
            part = {g: v for g, v in tab.items() if of[name](g)}
            assert f"| {model}, {name} | {len(part)} | " + " | ".join(f"{100 * check.share(part, a):.1f}%" for a in check.ARMS[:4]) + " |" in text
        for (d, ci, v), bold in zip(claims(rows), ("**", "**", "**" if model == "Qwen3-4B" else "")):
            assert f"{bold}{d}{bold} {ci}: {v}" in text, (model, d)
        for s in ("action_done", "put_down_without_seen_action"):
            assert " | ".join(f"{100 * sum(r[s] != '' for r in rows if r['arm'] == a) / 537:.1f}%" for a in check.ARMS[:4]) in text
        assert " ".join(json.loads((PACKAGE / check.REPORTS[model]).read_text(encoding="utf-8"))["what_we_write"].split()) in text.replace("> ", "")


def test_what_the_third_repeat_changed(tables):
    text = " ".join((PACKAGE / "README.md").read_text(encoding="utf-8").replace("**", "").split())
    nine = tables["Qwen3.5-9B"]
    for (d2, ci2, v2), (d3, ci3, v3) in zip(claims([r for r in nine if r["repeat"] != "3"]), claims(nine)):
        assert f"| {d2} {ci2}: {v2} | {d3} {ci3}: {v3} |" in text


def test_wins_after_the_mistake(tables):
    text = " ".join((PACKAGE / "README.md").read_text(encoding="utf-8").split())
    late = {(m, a): [r["won"] == "1" for r in rows if r["arm"] == a and r["put_down_without_seen_action"]] for m, rows in tables.items() for a in check.ARMS}
    fact, filler, small = late["Qwen3.5-9B", "note_fact"], late["Qwen3.5-9B", "placebo"], late["Qwen3-4B", "note_fact"]
    assert f"in {len(fact)} episodes and still won {sum(fact)} of them; with filler it won {sum(filler)} of {len(filler)}" in text
    assert f"with the fact {sum(small)} of {len(small)}" in text


def test_put_back_where_it_was_taken(tables):
    text = " ".join((PACKAGE / "README.md").read_text(encoding="utf-8").split())
    plays = map(json.loads, gzip.decompress((PACKAGE / "actions.jsonl.gz").read_bytes()).decode("utf-8").splitlines())
    actions = {(p["task"], str(p["repeat"]), p["arm"]): p["actions"] for p in plays if p["model"] == "Qwen3.5-9B"}
    back = {"note_fact": 0, "placebo": 0}
    for r in tables["Qwen3.5-9B"]:
        if r["arm"] in back and r["won"] == "1" and r["put_down_without_seen_action"]:
            done = actions[r["task"], r["repeat"], r["arm"]][:int(r["put_down_without_seen_action"])]
            thing, place = re.fullmatch(r"move (.+? \d+) to (.+)", done[-1]).groups()
            back[r["arm"]] += next(a for a in reversed(done) if a.startswith(f"take {thing} from ")) == f"take {thing} from {place}"
    assert f"In {back['note_fact']} of these 121 wins, and in {back['placebo']} of the 58" in text


def test_differences_by_repeat_and_answers(tables):
    text = " ".join((PACKAGE / "README.md").read_text(encoding="utf-8").split())
    nine = [check.table([r for r in tables["Qwen3.5-9B"] if r["repeat"] == n], 50) for n in "123"]
    assert "by {:.1f}, {:.1f} and {:.1f} points".format(*(100 * (check.share(t, "note_advice") - check.share(t, "note_fact")) for t in nine)) in text
    share = {(m, k): [100 * sum(int(r[k]) for r in rows if r["arm"] == a) / sum(int(r["steps"]) for r in rows if r["arm"] == a) for a in check.ARMS]
             for m, rows in tables.items() for k in ("invalid_actions", "truncated")}
    span = lambda m, k: f"{min(share[m, k]):.0f} to {max(share[m, k]):.0f}%"
    assert f"{span('Qwen3-4B', 'invalid_actions')} (4B) and {span('Qwen3.5-9B', 'invalid_actions')} (9B)" in text
    assert f"{span('Qwen3-4B', 'truncated')} and {span('Qwen3.5-9B', 'truncated')} were cut" in text
    assert max(max(v[:4]) - min(v[:4]) for v in share.values()) <= 5


def test_chart_follows_the_data():
    chart = load("make_chart")
    for theme in chart.THEMES:
        assert (PACKAGE / f"chart-{theme}.svg").read_bytes() == chart.chart(theme).encode("utf-8")
