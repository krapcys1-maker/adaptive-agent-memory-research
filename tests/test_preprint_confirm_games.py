"""The 285-game confirmation of #456, TextCraft with a clearer message, #427 and ScienceWorld in the preprint
(paper/preprint-1/scripts/confirm_games.py, confirm_format.py and other_tasks.py), and the length of the abstract.

The expected values are the ones in the READMEs of the packages.
"""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "paper/preprint-1"


@pytest.fixture(scope="module")
def values():
    sys.path.insert(0, str(PAPER / "scripts"))
    try:
        import build_evidence as be
        import confirm_format
        import confirm_games
        import other_tasks
        before = len(be.CHECKS)
        out = {**confirm_games.run(be), **confirm_format.run(be), **other_tasks.run(be)}
        assert all(c["ok"] for c in be.CHECKS[before:]), [c for c in be.CHECKS[before:] if not c["ok"]]
        return out
    finally:
        sys.path.pop(0)


def test_the_lead_falls_between_the_two_step_limits(values):
    """Expected values from a separate program that reads only per_episode.csv."""
    assert (values["ConfFour/fall/diff"], values["ConfFour/fall/ci"]) == ("+0.088", "[+0.046, +0.130]")
    assert (values["ConfNine/fall/diff"], values["ConfNine/fall/ci"]) == ("+0.077", "[+0.035, +0.120]")


def test_four_claims_on_both_models(values):
    expected = {"ConfFour": ("+0.195 [+0.135, +0.255]", "+0.207 [+0.148, +0.266]", "+0.147 [+0.088, +0.206]",
                             "+0.108 [+0.049, +0.167]"),
                "ConfNine": ("+0.291 [+0.222, +0.361]", "+0.273 [+0.198, +0.347]", "+0.081 [+0.024, +0.138]",
                             "+0.214 [+0.138, +0.290]")}
    for model, rows in expected.items():
        for i, row in enumerate(rows, 1):
            assert f"{values[f'{model}/t{i}/diff']} {values[f'{model}/t{i}/ci']}" == row
            assert values[f"{model}/t{i}/verdict"] == "confirmed"


def test_wins_of_855(values):
    wins = {m: [tuple(int(values[f"{m}/won{lim}/{a}"]) for a in ("none", "placebo", "same", "rt")) for lim in (20, 50)]
            for m in ("ConfFour", "ConfNine")}
    assert wins == {"ConfFour": [(293, 283, 334, 460), (504, 490, 525, 596)],
                    "ConfNine": [(400, 416, 580, 649), (555, 558, 724, 738)]}
    assert values["ConfFour/plays"] == "855"


def test_weak_points_of_claim_three(values):
    assert (values["ConfNine/t3/copiedlost/diff"], values["ConfNine/t3/copiedlost/ci"]) == ("+0.048", "[-0.010, +0.106]")
    assert (values["ConfNine/rt-same/50/diff"], values["ConfNine/rt-same/50/ci"]) == ("+0.016", "[-0.017, +0.050]")
    assert (values["Conf/bankrooms/games"], values["Conf/pairs/rt/samepair"]) == ("269", "149")


def test_clearer_message(values):
    got = [values[f"Clear/{m}/{a}"] for m in ("old", "clear") for a in ("none", "placebo", "memory")]
    assert got == ["191.5", "201.5", "242", "230", "242", "271"]
    assert (values["Clear/memory-placebo/diff"], values["Clear/memory-placebo/ci"]) == ("+0.097", "[+0.053, +0.140]")
    assert [values[f"Clear/{k}"] for k in ("replayed", "tasks", "kept/n", "kept/lead", "lead")] == ["276", "137", "180", "15", "29"]


def test_one_sentence_about_commands(values):
    assert [values[f"Syntax/won/{a}"] for a in ("none", "placebo", "hint", "memory")] == ["836", "823", "892", "902"]
    assert values["Syntax/memory-hint/diff"] == "+0.010"
    assert (values["Syntax/tune/won"], values["Syntax/tune/n"]) == ("77", "80")


def test_scienceworld(values):
    assert [values[f"Science/{k}"] for k in ("won/none", "won/walkthrough", "n", "diff", "ci", "wl", "p")] == [
        "44", "57", "72", "+0.181", "[+0.069, +0.292]", "17/4", "0.007"]


def test_abstract_fits_arxiv():
    macros = dict(re.findall(r"csname ev@(.+?)\\endcsname\{(.*)\}",
                             (PAPER / "manuscript/generated/macros.tex").read_text(encoding="utf-8")))
    tex = (PAPER / "manuscript/sections/00_abstract.tex").read_text(encoding="utf-8")
    body = tex.split(r"\begin{abstract}")[1].split(r"\end{abstract}")[0]
    body = re.sub(r"\\ev\{(.+?)\}", lambda m: macros[m.group(1)], body)
    body = body.replace(r"\%", "%")  # the web form of arXiv takes a plain percent sign
    body = re.sub(r"\s+", " ", body.replace("``", '"').replace("''", '"')).strip()
    assert "\\" not in body
    assert len(body) <= 1920, len(body)


def test_claims_without_a_shown_example_of_the_same_task(values):
    """The same split stands in the READMEs of the two packages (149 and 136 games)."""
    assert (values["Conf/pairs/rt/samepair"], values["Conf/pairs/rt/othergoal"]) == ("149", "136")
    expected = {"ConfFour": ("+0.157 [+0.075, +0.239]", "+0.184 [+0.108, +0.259]", "+0.125 [+0.049, +0.201]", "+0.078 [-0.007, +0.164]"),
                "ConfNine": ("+0.287 [+0.192, +0.382]", "+0.275 [+0.168, +0.381]", "+0.066 [-0.004, +0.137]", "+0.201 [+0.104, +0.298]")}
    for model, rows in expected.items():
        assert tuple(f"{values[f'{model}/t{i}/samepair/no/diff']} {values[f'{model}/t{i}/samepair/no/ci']}" for i in range(1, 5)) == rows


def test_answers_without_a_tag(values):
    four, nine = ([values[f"{m}/format/untagged/{a}"] for a in ("none", "placebo", "same", "rt")] for m in ("ConfFour", "ConfNine"))
    assert four == ["0.014", "0.071", "0.065", "0.065"] and nine == ["0.000"] * 4
    got = {m: [values[f"{m}/format/untagged/{d}/balanced"] for d in ("rt-placebo", "rt-none")] for m in ("ConfFour", "ConfNine")}
    assert got == {"ConfFour": ["yes", "no"], "ConfNine": ["yes", "yes"]}
    assert max(int(values[f"ConfNine/format/untagged/{a}/n"]) for a in ("none", "placebo", "same", "rt")) < 10


def test_format_table_uses_the_published_counters(values):
    """Cut-off and invalid answers per step equal the percentages computed from the packages alone."""
    for m in ("ConfFour", "ConfNine"):
        for name in ("cut", "invalid"):
            for a in ("none", "placebo", "same", "rt"):
                assert abs(100 * float(values[f"{m}/format/{name}/{a}"]) - float(values[f"{m}/{name}/{a}"])) <= 0.051


def test_the_two_groups_and_their_difference(values):
    got = {k: f"{values[f'{k}/diff']} {values[f'{k}/ci']}" for k in (
        "ConfFour/t1/samepair/yes", "ConfNine/t3/samepair/yes", "ConfFour/t4/samepair/gap", "ConfNine/t3/samepair/gap")}
    assert list(got.values()) == ["+0.230 [+0.143, +0.318]", "+0.094 [+0.005, +0.183]", "+0.056 [-0.035, +0.146]",
                                  "+0.028 [-0.060, +0.116]"]
    assert (values["ConfFour/t4/samepair/no/ci95"], values["ConfNine/t3/samepair/no/ci95"]) == (
        "[+0.012, +0.145]", "[+0.011, +0.121]")
    assert values["Conf/pairs/rt/samepairothertype"] == "40"


class Two:
    """Stands in for the package's check.py: every quantile is 2."""

    @staticmethod
    def t_quantile(p, df):
        return 2.0


GAMES = ["train/a-b-None-c-1/t1", "train/a-b-None-c-1/t2", "train/a-b-None-c-2/t3"]


def test_the_interval_of_a_pooled_rate_difference(monkeypatch):
    """By hand: the two games in room 1 lean the same way, so grouping by room gives the wider interval."""
    monkeypatch.syspath_prepend(str(PAPER / "scripts"))
    import confirm_format

    count = dict(zip(GAMES, ({"x": 2, "y": 0}, {"x": 2, "y": 0}, {"x": 2, "y": 0})))
    steps = dict(zip(GAMES, ({"x": 10, "y": 10}, {"x": 10, "y": 10}, {"x": 40, "y": 10})))
    diff, ci = confirm_format.rate_difference(Two, count, steps, "x", "y")
    # rate 6/60; parts (2 - 1) / 60 twice in room 1 and (2 - 4) / 60 in room 2; rooms: +-1/30
    # games: 2 * sqrt(3/2 * 6/3600) = 0.1; rooms: 2 * sqrt(2/1 * 2/900) = 0.1333
    assert diff == pytest.approx(0.1)
    assert ci == pytest.approx([0.1 - 0.4 / 3, 0.1 + 0.4 / 3])


def test_the_difference_between_two_groups_of_games(monkeypatch):
    monkeypatch.syspath_prepend(str(PAPER / "scripts"))
    import confirm_games

    d = [1.0, 0.0, 0.0, 0.0]
    games = [*GAMES, "train/a-b-None-c-3/t4"]
    tab = {g: {"x": v, "y": 0.0} for g, v in zip(games, d)}
    diff, ci = confirm_games.part_difference(Two, tab, "x", "y", {games[0], games[2]})
    # means 0.5 and 0; shares +0.25 (room 1) and -0.25 (room 2); games: 2 * sqrt(4/3 * 0.125); rooms: 2 * sqrt(3/2 * 0.125)
    assert diff == pytest.approx(0.5)
    assert ci == pytest.approx([0.5 - 0.75 ** 0.5, 0.5 + 0.75 ** 0.5])
