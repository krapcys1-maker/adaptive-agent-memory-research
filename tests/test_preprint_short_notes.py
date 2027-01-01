"""paper/preprint-1/scripts/short_notes.py: the numbers on the wording of a short note and on K1."""
import pathlib
import sys
import types

import pytest

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "paper" / "preprint-1" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import short_notes as sn  # noqa: E402


def _be(checks):
    return types.SimpleNamespace(check=lambda name, ok, detail="": checks.append((name, ok)),
                                 f3=lambda x: f"{x:+.3f}", ci3=lambda c: f"[{c[0]:+.3f}, {c[1]:+.3f}]")


def test_all_checks_pass_on_the_packages():
    checks = []
    out = sn.run(_be(checks))
    assert len(checks) == 29 and sum("lesson-condition" in n for n, _ in checks) == 3 and sum("lesson-parts" in n for n, _ in checks) == 3 and all(ok for _, ok in checks), [n for n, ok in checks if not ok]
    assert (out["Fail/n"], out["Fail/plays"], out["Lesson/n"], out["Lesson/plays"], out["Kone/plays"]) == ("179", "5{,}370", "50", "750", "444")
    assert [out[f"FailNine/won50/{a}"] for a in sn.ARMS.values()] == ["16.9", "50.3", "57.2", "58.1", "70.4"]
    assert (out["FailNine/af/diff"], out["FailNine/af/ci"]) == ("+0.078", "[+0.013, +0.143]")
    assert (out["FailNine/two/af/diff"], out["FailNine/two/af/ci"]) == ("+0.059", "[-0.012, +0.129]")
    assert [out[f"Lesson/won/{w}"] for w in sn.WORDINGS.values()] == ["2.0", "6.7", "12.0", "50.0", "0.0"]
    assert [out[f"Story/won/{s}"] for s in sn.PARTS.values()] == ["75.6", "76.7", "61.1", "61.5", "7.4", "13.3"]
    assert (out["Story/advice/diff"], out["Story/advice/ci"], out["Story/n"], out["Story/new"], out["Story/plays"]) == ("-0.141", "[-0.231, -0.052]", "90", "27", "1{,}620")
    assert (out["Story/whole-control/diff"], out["Story/whole-control/ci"]) == ("+0.622", "[+0.552, +0.693]")
    assert [out[f"Misfit/{k}/{s}"] for k in ("clean", "heat", "plain") for s in sn.APPLIES.values()] == ["97.2", "54.6", "9.7", "0.0", "37.1", "42.9", "42.2", "43.2", "100.0", "100.0", "97.9", "100.0"]
    assert (out["Misfit/clean/condition/diff"], out["Misfit/clean/condition/ci"], out["Misfit/heat/lesson/diff"], out["Misfit/heat/lesson/ci"]) == ("+0.426", "[+0.326, +0.556]", "-0.003", "[-0.088, +0.111]")
    assert (out["Misfit/heat/condition-control/ci"], out["Misfit/n"], out["Misfit/plays"], out["Misfit/twoplaces"]) == ("[-0.122, +0.000]", "302", "2{,}416", "22")
    assert (out["Misfit/shared"], out["Misfit/heat/condition-lesson/diff"], out["Misfit/heat/condition-lesson/ci"]) == ("58", "-0.058", "[-0.138, +0.010]")
    up, down, go = "You pick up the mug 1 from the shelf 1.", "You move the mug 1 to the shelf 2.", "You arrive at sinkbasin 1. On the sinkbasin 1, you see nothing."
    assert sn.needless([up, go], "mug") and sn.needless([up, "You clean the mug 1 using the sinkbasin 1."], "mug")
    assert not any(sn.needless(x, "mug") for x in ([go, up, down], [up, down, go], [up.replace("mug", "cup"), go], [go]))
    assert (out["Misfit/plates/n"], out["Misfit/plates/plays"], out["Misfit/noplates/diff"], out["Misfit/noplates/ci"]) == ("20", "160", "-0.004", "[-0.106, +0.119]")
    assert out["Story/shared"] == "63"  # Table 4 must not call the tests independent
    assert (out["Story/pot/noplace/ci"], out["Story/once/place/ci"]) == ("[-0.202, +0.000]", "[-0.144, -0.004]")  # an end at zero is not below zero
    assert (out["Lesson/named/general"], out["Lesson/named/both"]) == ("57", "8") and (out["FailFour/nomug/af/ci"], out["FailNine/nomug/af/ci"]) == ("[+0.000, +0.063]", "[-0.009, +0.130]")
    assert [out[f"Parts/won/{s}"] for s in sn.LINES.values()] == ["75.8", "70.8", "69.2", "61.1", "60.8", "12.8"]
    assert [out[f"Parts/{k}/ci"] for k in ("task", "game", "label", "once/task", "placed/task")] == ["[+0.003, +0.129]", "[+0.033, +0.132]", "[-0.089, +0.093]", "[-0.010, +0.131]", "[-0.006, +0.119]"]
    assert [out[f"Parts/{k}"] for k in ("reworded", "cooled", "cooled/games", "twoplaces", "once/n", "rooms", "mug", "pot")] == ["54", "74", "8", "9", "81", "24", "52", "38"]
    assert (out["Parts/once/label/ci"], out["Parts/pair/whole-game/ci"], out["Parts/pair/task-game/diff"]) == ("[-0.080, +0.102]", "[-0.016, +0.114]", "-0.017")
    assert [out[f"Cond/clean/{s}"] for s in sn.OPENINGS.values()] + [out["Cond/heat/condition"], out["Cond/heat/control"]] == ["95.4", "89.8", "76.4", "67.6", "51.4", "42.4", "46.6"]
    assert [out[f"Cond/{k}/ci"] for k in ("clean/condition-lesson", "clean/general-longer", "heat/condition-control", "away/condition-control")] == ["[+0.340, +0.557]", "[-0.014, +0.185]", "[-0.096, +0.010]", "[-0.131, -0.042]"]
    assert [out[f"Kone/{a}"] for a in ("none", "placebo", "random", "memory")] == ["32.9", "32.0", "34.9", "34.7"]


# A changed report file of the failure-note package is caught by tests/test_failure_note_package.py.
@pytest.mark.parametrize("part,folder,name,old,new", [
    (sn.failure_note, sn.FAIL, "README.md", "| 50.3% | 57.2% | 58.1% | 70.4% |", "| 51.3% | 57.2% | 58.1% | 70.4% |"), (sn.failure_note, sn.FAIL, "README.md", "\u22125.9 [\u221212.9, 1.2]", "\u22126.9 [\u221212.9, 1.2]"),
    (sn.lesson_wording, sn.LESSON, "README.md", "| 50.0% | 62.7%", "| 51.0% | 62.7%"),
    (sn.lesson_wording, sn.LESSON, "README.md", "**+48.0** [34.8", "**+49.0** [34.8"), (sn.lesson_story, sn.STORY, "README.md", "| 61.5% | 71.5%", "| 62.5% | 71.5%"), (sn.lesson_story, sn.STORY, "README.md", "**\u221214.1** [", "**\u221215.1** ["),
    (sn.lesson_story, sn.STORY, "README.md", "\u22129.6 [\u221221.1", "\u22128.6 [\u221221.1"), (sn.lesson_story, sn.STORY, "README.md", "\u22128.8 [\u221220.2, 0.0] | \u22129.6 [\u221221.1, 0.8]", "\u22129.6 [\u221221.1, 0.8] | \u22128.8 [\u221220.2, 0.0]"),
    (sn.lesson_story, sn.STORY, "README.md", "| **name only** | 7.4%", "| **advice only** | 7.4%"), (sn.lesson_story, sn.STORY, "README.md", "advice only beats the control by", "name only beats the control by"),
    (sn.lesson_misfit, sn.MISFIT, "README.md", "| 54.6% | 42.9% |", "| 54.6% | 43.9% |"), (sn.lesson_misfit, sn.MISFIT, "README.md", "**+42.6** [32.6", "**+43.6** [32.6"), (sn.lesson_misfit, sn.MISFIT, "README.md", "[\u22128.8, 11.1] |", "[\u22128.8, 10.1] |"),
    (sn.lesson_misfit, sn.MISFIT, "README.md", "| 49.6% |", "| 59.6% |"),
    (sn.lesson_misfit, sn.MISFIT, "README.md", "more wins in 19 games and fewer in 37", "more wins in 37 games and fewer in 19"), (sn.lesson_misfit, sn.MISFIT, "README.md", "It does: by 54.6", "It does: by 55.6"),
    (sn.lesson_parts, sn.REBUILT, "README.md", "| **with the task** | 69.2%", "| **with the task** | 70.2%"), (sn.lesson_parts, sn.REBUILT, "README.md", "**+6.5** [0.3", "**+6.5** [0.4"),
    (sn.lesson_parts, sn.REBUILT, "README.md", "+3.9 [\u22121.0, 9.2]", "+3.9 [\u22120.1, 9.2]"), (sn.lesson_parts, sn.REBUILT, "README.md", "+5.7 [\u22120.6", "+5.7 [\u22120.5"),
    (sn.lesson_condition, sn.CONDITION, "README.md", "| **general condition** | 76.4%", "| **general condition** | 77.4%"), (sn.lesson_condition, sn.CONDITION, "README.md", "**+22.2** [12.5", "**+22.2** [12.6"),
    (sn.lesson_condition, sn.CONDITION, "README.md", "\u22128.8 [\u221213.1, \u22124.2]", "\u22128.8 [\u221213.1, \u22123.2]"), (sn.lesson_condition, sn.CONDITION, "README.md", "| 46.6% |", "| 47.6% |"),
    (sn.lesson_wording, sn.LESSON, "README.md", "in 57 of 150", "in 58 of 150"), (sn.lesson_wording, sn.LESSON, "README.md", "+8.7 [1.3, 18.5] and", "+8.8 [1.3, 18.5] and"), (sn.lesson_wording, sn.LESSON, "README.md", "In 8 wins the last", "In 9 wins the last"), (sn.failure_note, sn.FAIL, "README.md", "\u22126.0 [", "\u22127.0 ["), (sn.failure_note, sn.FAIL, "README.md", "\u22121.0 [", "\u22121.1 ["), (sn.k1, sn.K1, "README.md", "P 32.0%", "P 33.0%"), (sn.k1, sn.K1, "README.md", "[-6.0; 11.4]", "[-5.0; 11.4]")])
def test_a_changed_number_is_caught(monkeypatch, part, folder, name, old, new):
    original = pathlib.Path.read_text

    def broken(self, *a, **k):
        text = original(self, *a, **k)
        if self.name == name and self.parent.name == folder.split("/")[-1]:
            assert old in text
            return text.replace(old, new)
        return text

    monkeypatch.setattr(pathlib.Path, "read_text", broken)
    checks = []
    part(_be(checks))
    assert sum(not ok for _, ok in checks) >= 1
