"""paper/preprint-1/scripts/goal_wording.py: the goal-wording numbers of Section 5 (#516, #533)."""
import pathlib
import sys
import types

import pytest

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "paper" / "preprint-1" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import goal_wording as gw  # noqa: E402


def _be(checks):
    return types.SimpleNamespace(check=lambda name, ok, detail="": checks.append((name, ok)),
                                 f3=lambda x: f"{x:+.3f}", ci3=lambda c: f"[{c[0]:+.3f}, {c[1]:+.3f}]")


def test_all_checks_pass_on_the_package():
    checks = []
    out = gw.run(_be(checks))
    assert len(checks) == 13 and all(ok for _, ok in checks), [n for n, ok in checks if not ok]
    assert out["Word/n"] == "137" and out["Word/plays"] == "411"
    assert (out["WordFour/won50/named/none"], out["WordFour/won50/adj/none"]) == ("60.6", "11.9")
    assert (out["WordNine/won50/named/rt"], out["WordNine/won50/adj/rt"]) == ("74.9", "75.7")
    assert out["WordFour/wording/diff"] == "+0.487" and out["WordNine/more-placebo/diff"] == "+0.302"
    assert (out["WordFour/saved/named"], out["WordNine/saved/adj"]) == ("10.5", "69.3")
    assert out["WordFour/more-placebo/ci"] == "[+0.242, +0.453]" and out["WordNine/heat/ci"] == "[-0.060, +0.239]", "rounded once"
    assert out["WordFour/skipped/adj/none"] == "63.0" and out["WordNine/skipped/named/none"] == "24.6"


@pytest.mark.parametrize("name,old,new", [("report-qwen3-4b.json", "0.6058", "0.6158"), ("README.md", "**+27.0**", "**+28.0**")])
def test_a_changed_number_is_caught(monkeypatch, name, old, new):
    original = pathlib.Path.read_text

    def broken(self, *a, **k):
        text = original(self, *a, **k)
        if self.name == name and "goal-wording" in str(self):
            assert old in text
            return text.replace(old, new)
        return text

    monkeypatch.setattr(pathlib.Path, "read_text", broken)
    monkeypatch.setattr(pathlib.Path, "write_text", lambda self, *a, **k: None)
    checks = []
    gw.build(_be(checks))
    assert checks and not any(ok for _, ok in checks), "a failed check must reach the build"
