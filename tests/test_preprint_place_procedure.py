"""paper/preprint-1/scripts/place_procedure.py: the place-or-procedure numbers of Section 5 (#504, #507)."""
import json
import pathlib
import sys
import types

import pytest

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "paper" / "preprint-1" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import place_procedure as pp  # noqa: E402


def _be(checks):
    return types.SimpleNamespace(check=lambda name, ok, detail="": checks.append((name, ok)),
                                 f3=lambda x: f"{x:+.3f}", ci3=lambda c: f"[{c[0]:+.3f}, {c[1]:+.3f}]")


def test_all_checks_pass_on_the_package():
    checks = []
    out = pp.run(_be(checks))
    assert checks and all(ok for _, ok in checks), [n for n, ok in checks if not ok]
    assert out["PP/n"] == "134" and out["PP/plays"] == "402"
    assert out["PP/proc/diff"] == "+0.104" and out["PP/reading"] == "open"
    assert out["PP/won20/full"] == "351" and out["PP/won20/skeleton"] == "258"


@pytest.mark.parametrize("break_what", ["result", "readme"])
def test_a_changed_number_is_caught(monkeypatch, break_what):
    original = pathlib.Path.read_text

    def broken(self, *a, **k):
        text = original(self, *a, **k)
        if break_what == "result" and self.name == "result.json" and "place-or-procedure" in str(self):
            r = json.loads(text)
            r["main"]["PROC"]["mean"] += 0.01
            return json.dumps(r)
        if break_what == "readme" and self.name == "README.md" and "place-or-procedure" in str(self):
            return text.replace("**+10.4**", "**+11.4**")
        return text

    monkeypatch.setattr(pathlib.Path, "read_text", broken)
    checks = []
    pp.run(_be(checks))
    assert not all(ok for _, ok in checks)
