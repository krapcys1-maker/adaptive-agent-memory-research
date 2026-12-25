"""paper/preprint-1/scripts/dated_notes.py: the numbers on notes that go out of date in Appendix C."""
import pathlib
import sys
import types

import pytest

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "paper" / "preprint-1" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import dated_notes as dn  # noqa: E402


def _be(checks):
    return types.SimpleNamespace(check=lambda name, ok, detail="": checks.append((name, ok)),
                                 f3=lambda x: f"{x:+.3f}", ci3=lambda c: f"[{c[0]:+.3f}, {c[1]:+.3f}]")


def test_all_checks_pass_on_the_packages():
    checks = []
    out = dn.run(_be(checks))
    assert len(checks) == 12 and all(ok for _, ok in checks), [n for n, ok in checks if not ok]
    assert (out["Dated/n"], out["Dated/plays"]) == ("180", "1{,}440")
    assert (out["Dated/first/undated"], out["Dated/first/dated"], out["Dated/first/diff"], out["Dated/first/ci"]) == ("15.6", "86.7", "+0.711", "[+0.622, +0.793]")
    assert [out[f"Dated/won/{v}"] for v in ("none", "undated", "dated", "current")] == ["34.2", "53.1", "59.7", "60.6"]
    assert (out["Dated/won/diff"], out["Dated/won/ci"], out["Dated/only/diff"], out["Dated/only/ci"]) == ("+0.067", "[+0.022, +0.114]", "+0.008", "[-0.033, +0.046]")
    assert [out[f"Dated/order/{v}"] for v in ("plain", "said", "dated", "newest", "diff", "ci")] == ["24.7", "81.4", "90.3", "51.1", "+0.567", "[+0.494, +0.639]"]
    assert out["Dated/orderplays"] == "2{,}880"
    assert [out[f"Dated/old/{v}"] for v in ("n", "plays", "history", "deleted", "lesson")] == ["121", "1{,}210", "39.7", "7.4", "41.3"]
    assert [out[f"Dated/old/{v}"] for v in ("cool/lesson", "cool/deleted", "clean/lesson", "clean/history")] == ["77.8", "14.3", "1.7", "0.0"]
    assert [out[f"Dated/old/{v}"] for v in ("ls/diff", "ls/ci", "lh/diff", "lh/ci", "lc/diff", "lc/ci")] == ["+0.339", "[+0.256, +0.426]", "+0.017", "[-0.041, +0.074]", "+0.372", "[+0.298, +0.450]"]


@pytest.mark.parametrize("folder,name,old,new", [(dn.WHOLE, "README.md", "**+6.7** [2.2", "**+6.8** [2.2"), (dn.WHOLE, "numbers.txt", "+6.7", "+6.8"),
                                                 (dn.FIRST, "README.md", "it did in 86.7%", "it did in 87.7%"),
                                                 (dn.ORDER, "README.md", "| 81.4% | 76.9", "| 82.4% | 76.9"), (dn.ORDER, "README.md", "**+56.7** [49.4", "**+57.7** [49.4"),
                                                 (dn.ORDER, "numbers.txt", "+56.7", "+57.7")])
def test_a_changed_number_is_caught(monkeypatch, folder, name, old, new):
    original = pathlib.Path.read_text

    def broken(self, *a, **k):
        text = original(self, *a, **k)
        if self.name == name and self.parent.name == folder.split("/")[-1]:
            assert old in text
            return text.replace(old, new)
        return text

    monkeypatch.setattr(pathlib.Path, "read_text", broken)
    monkeypatch.setattr(pathlib.Path, "write_text", lambda self, *a, **k: None)
    monkeypatch.setattr(dn, "old_lesson", lambda be: {})  # it has its own test below
    checks = []
    dn.build(_be(checks))
    assert checks and not any(ok for _, ok in checks), "a failed check must reach the build"


@pytest.mark.parametrize("name,old,new,failed", [("README.md", "| 41.3% | 45.5%", "| 42.3% | 45.5%", 1), ("README.md", "**+33.9** [25.6", "**+34.9** [25.6", 1),
                                                 ("numbers.txt", "+33.9", "+34.9", 1)])
def test_a_changed_number_of_the_fourth_run_is_caught(monkeypatch, name, old, new, failed):
    original = pathlib.Path.read_text

    def broken(self, *a, **k):
        text = original(self, *a, **k)
        if self.name == name and self.parent.name == dn.OLD.split("/")[-1]:
            assert old in text
            return text.replace(old, new)
        return text

    monkeypatch.setattr(pathlib.Path, "read_text", broken)
    checks = []
    dn.old_lesson(_be(checks))
    assert len(checks) == 3 and sum(not ok for _, ok in checks) == failed
