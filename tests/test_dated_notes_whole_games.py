"""The whole-games package of the dated notes: chart and README follow the data, and check.py notices wrong data."""
import hashlib
import importlib.util
import json
import re
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "data/lab/alfworld-dated-notes-whole-games-180-qwen3-4b"


def load(name, folder=PACKAGE):
    spec = importlib.util.spec_from_file_location(f"dated_whole_{name}", folder / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def data():
    check = load("check")
    _, notes, records = check.load()
    return check, notes, records, check.numbers(notes, records)


def test_check_passes():
    load("check").main()


def heated_mug_only_looked_at(rows):
    """Still a win by its last action, but the mug was never heated."""
    r = next(r for r in rows if r["won"] and any((a or "").startswith("heat mug") for a in r["actions"]) and r["actions"][-1].startswith("move "))
    i = next(i for i, a in enumerate(r["actions"]) if a.startswith("heat mug"))
    r["actions"][i], r["replies"][i] = "look", "You look around."


def loss_with_the_object_put_down(rows):
    r = next(r for r in rows if not r["won"] and r["actions"][-1].startswith("move ") and r["replies"][-1].startswith("You move the "))
    r["won"] = True


def swap_last_replies(rows):
    wins = [r for r in rows if r["won"] and r["actions"][-1].startswith("move book 1 to ")]
    a, b = wins[0], next(r for r in wins if r["actions"][-1] != wins[0]["actions"][-1])
    a["replies"][-1], b["replies"][-1] = b["replies"][-1], a["replies"][-1]


def put_down_without_taking(rows):
    r = next(r for r in rows if r["won"] and sum(a.startswith("take ") and "You pick up" in o for a, o in zip(r["actions"], r["replies"])) == 1)
    i = next(i for i, o in enumerate(r["replies"]) if "You pick up" in o)
    r["replies"][i] = "Nothing happens."


def swap_version(rows):
    a, b = rows[2], rows[1]
    a["version"], b["version"] = b["version"], a["version"]


@pytest.mark.parametrize("edit, message", [
    (lambda rows: next(r for r in rows if r["won"]).update(won=False), "length of"),
    (lambda rows: next(r for r in rows if not r["won"]).update(won=True), "win or loss of"),
    (swap_version, "first prompt differs"),
    (heated_mug_only_looked_at, "win or loss of"),
    (loss_with_the_object_put_down, "win or loss of"),
    (swap_last_replies, "reply to"),
    (put_down_without_taking, "object in hand"),
    (lambda rows: rows[0].update(order=rows[1]["order"]), "order of"),
    (lambda rows: rows[0].pop("order"), "order of"),
    (lambda rows: rows.append(rows[0]), "number of rows"),
    (lambda rows: rows[0]["replies"].pop(), "length of"),
    (lambda rows: next(r for r in rows if (r["actions"][0] or "").startswith("go to ")).update(replies=["You arrive at nowhere 1."] * 20, actions=["go to shelf 1"] * 20, won=False), "reply in"),
])
def test_check_notices_a_change(tmp_path, edit, message):
    folder = tmp_path / PACKAGE.name
    folder.mkdir()
    for name in ("check.py", "numbers.txt"):
        shutil.copy(PACKAGE / name, folder)
    (tmp_path / "alfworld-dated-notes-217-qwen3-4b").mkdir()
    for path in (PACKAGE.parent / "alfworld-dated-notes-217-qwen3-4b").iterdir():
        if path.is_file():
            shutil.copy(path, tmp_path / "alfworld-dated-notes-217-qwen3-4b")
    rows = [json.loads(x) for x in (PACKAGE / "records.jsonl").read_text(encoding="utf-8").splitlines()]
    edit(rows)
    (folder / "records.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    check = load("check", folder)
    check.first_move.AGENT = load("check").first_move.AGENT
    with pytest.raises(SystemExit, match=message):
        check.main()


def test_chart_follows_the_data(data):
    chart = load("make_chart")
    for theme in chart.THEMES:
        assert (PACKAGE / f"chart-{theme}.svg").read_text(encoding="utf-8") == chart.chart(theme, data[3][0])


def test_readme_follows_the_data(data):
    check, _, records, (table, planned, other, parts) = data
    readme = (PACKAGE / "README.md").read_text(encoding="utf-8").replace("−", "-")
    labels = {"none": "no notes", "undated_mixed": "no dates, mixed", "dated_mixed": "dates, mixed", "current_only": "only the current notes"}
    for v, label in labels.items():
        a = table[v]
        assert f"| {label} | {a['won']:.1f}% | {a['first_current']:.1f}% | {a['took']:.1f}% | {a['median']} | {a['won_after']:.1f}% |" in readme
    rows = re.findall(r"^\| \d\. .*?\| \**([+-][\d.]+)\** \[(-?[\d.]+), (-?[\d.]+)\] \| (difference|open|about the same) \|$", readme, re.M)
    assert [r for r in rows] == [(f"{a[0]:+.1f}", f"{a[1]:.1f}", f"{a[2]:.1f}", check.verdict(*a[1:])) for a in planned.values()]
    for name in ("no such step", "step named as an action", "step named as an adjective"):
        n, won, pairs = parts["goal", name]
        d = pairs[check.PLANNED[0][0]]
        assert f"| {n} | " + " | ".join(f"{won[v]:.1f}%" for v in check.VERSIONS) + f" | {d[0]:+.1f} [{d[1]:.1f}, {d[2]:.1f}] |" in readme
    down = [other[f"{name}, only wins that end with putting it down"] for name, _, _ in check.PLANNED]
    assert "to {:+.1f} [{:.1f}, {:.1f}] and {:+.1f} [{:.1f}, {:.1f}].".format(*down[0], *down[1]) in readme
    assert sum(r["won"] and not check.placed(r) for r in records) == 26
    assert [sum(len(r["actions"]) for r in records), sum(r["invalid_answers"] for r in records), sum(r["truncated_answers"] for r in records),
            sum(a == "None" for r in records for a in r["actions"])] == [20144, 1921, 1006, 1160]


def test_replay_belongs_to_these_records():
    digest = hashlib.sha256((PACKAGE / "records.jsonl").read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    assert digest in (PACKAGE / "replay.txt").read_text(encoding="utf-8")
