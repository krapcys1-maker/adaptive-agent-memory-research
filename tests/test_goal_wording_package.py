"""The goal-wording package: the chart follows the data, and check.py notices wrong numbers."""
import importlib.util
import re
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "data/lab/alfworld-goal-wording-137"


def load(name, folder=PACKAGE):
    spec = importlib.util.spec_from_file_location(f"goal_wording_{name}", folder / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def copy(tmp_path):
    folder = tmp_path / PACKAGE.name
    shutil.copytree(PACKAGE, folder, ignore=shutil.ignore_patterns("__pycache__"))
    module = load("check", folder)
    module.EARLIER = PACKAGE.parent / "alfworld-confirm-285-qwen35-9b" / "per_episode.csv"
    return folder, module


def test_check_passes(copy):
    copy[1].main()


def edit_row(folder, **change):
    """Change the first won episode with examples."""
    path = folder / "per_episode.csv"
    lines = path.read_text(encoding="utf-8").splitlines()
    names = lines[0].split(",")
    for i, line in enumerate(lines[1:], 1):
        row = dict(zip(names, line.split(","), strict=True))
        if row["won"] == "1" and row["arm"] == "retrieved_task":
            lines[i] = ",".join({**row, **change}[n] for n in names)
            break
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


@pytest.mark.parametrize("change", [{"won": "0", "won_step": "", "solved": "0"}, {"won_step": "49", "solved": "0"}, {"took_object": "500"},
                                    {"source_1": "x"}, {"tokens": "9999999"}, {"truncated": "900"}])
def test_check_notices_a_wrong_row(copy, change):
    edit_row(copy[0], **change)
    with pytest.raises(SystemExit):
        copy[1].main()


def test_check_notices_a_cut_interval(copy):
    path = copy[0] / "report-qwen35-9b.json"
    text = path.read_text(encoding="utf-8")
    new, n = re.subn(r"0\.1747,\s*0\.3509", "0.1747", text, count=1)
    assert n == 1
    path.write_text(new, encoding="utf-8")
    with pytest.raises(SystemExit):
        copy[1].main()


def test_chart_follows_the_data():
    chart = load("make_chart")
    for theme in chart.THEMES:
        assert (PACKAGE / f"chart-{theme}.svg").read_text(encoding="utf-8") == chart.chart(theme)


def test_later_wins_named_in_the_readme():
    """check.py only prints these two counts, because the reports do not have them."""
    rows = list(load("check").csv.DictReader((PACKAGE / "per_episode.csv").open(encoding="utf-8", newline="")))
    readme = (PACKAGE / "README.md").read_text(encoding="utf-8")
    for model, seen, won in (("Qwen3-4B", 259, 13), ("Qwen3.5-9B", 273, 54)):
        early = [r for r in rows if (r["model"], r["wording"], r["arm"]) == (model, "adjective", "none") and r["put_down_without_seen_action"]]
        assert (len(early), sum(r["won"] == "1" for r in early)) == (seen, won)
        assert f"{won} of {seen}" in readme
