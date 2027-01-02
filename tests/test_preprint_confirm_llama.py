"""paper/preprint-1/scripts/confirm_llama.py: the Llama numbers of Section 5 (#463, #494, #506)."""
import json
import pathlib
import sys
import types

import pytest

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "paper" / "preprint-1" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import confirm_llama as cl  # noqa: E402


def _run():
    checks = []
    be = types.SimpleNamespace(check=lambda name, ok, detail="": checks.append((name, ok)),
                               f3=lambda x: f"{x:+.3f}", ci3=lambda c: f"[{c[0]:+.3f}, {c[1]:+.3f}]")
    return cl.run(be), [name for name, ok in checks if not ok], len(checks)


def test_all_checks_pass_on_the_package():
    out, failed, n = _run()
    assert n and not failed, failed
    assert [out[f"ConfLlama/won20/{a}"] for a in ("none", "placebo", "same", "rt")] == ["190", "167", "187", "267"]
    assert [out[f"ConfLlama/samepair/{p}/n"] for p in ("yes", "no")] == ["149", "136"]
    assert out["ConfLlama/t1/samepair/no/ci"].startswith("[-") and out["ConfLlama/redrawn"] == "144"


@pytest.mark.parametrize("old, new, expected", [
    ("+6.4 `[\u22121.1, +13.9]`", "+7.4 `[\u22121.1, +13.9]`", "same goal"),
    ("2.8% (`placebo`)", "3.8% (`placebo`)", "untagged"),
    ("`267/855`", "`268/855`", "wins in the text"),
])
def test_a_changed_readme_is_caught(monkeypatch, old, new, expected):
    original = pathlib.Path.read_text

    def broken(self, *a, **k):
        text = original(self, *a, **k)
        if self.name == "README.md" and "hoyant" in str(self):
            assert old in " ".join(text.split())
            return " ".join(text.split()).replace(old, new)
        return text

    monkeypatch.setattr(pathlib.Path, "read_text", broken)
    _, failed, _ = _run()
    assert len(failed) == 1 and expected in failed[0], failed


def test_a_changed_report_is_caught(monkeypatch):
    original = pathlib.Path.read_text

    def broken(self, *a, **k):
        text = original(self, *a, **k)
        if self.name == "report.json" and "hoyant" in str(self):
            r = json.loads(text)
            r["claims"][0]["diff"] += 0.01
            return json.dumps(r)
        return text

    monkeypatch.setattr(pathlib.Path, "read_text", broken)
    _, failed, _ = _run()
    assert any("four claims, their" in name for name in failed), failed
