"""The 285-game confirmation of #456, TextCraft with a clearer message, #427 and ScienceWorld in the preprint
(paper/preprint-1/scripts/confirm_games.py and other_tasks.py), and the length of the abstract.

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
        import confirm_games
        import other_tasks
        before = len(be.CHECKS)
        out = {**confirm_games.run(be), **other_tasks.run(be)}
        assert all(c["ok"] for c in be.CHECKS[before:]), [c for c in be.CHECKS[before:] if not c["ok"]]
        return out
    finally:
        sys.path.pop(0)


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
    body = re.sub(r"\s+", " ", body.replace("``", '"').replace("''", '"')).strip()
    assert "\\" not in body
    assert len(body) <= 1920, len(body)
