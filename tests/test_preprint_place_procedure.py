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


def test_where_the_gain_is():
    """Expected values from a separate program (numpy and scipy), and the same in the recount of #584."""
    out = pp.run(_be([]))
    want = {"kitchen": ("77", "+0.147", "[+0.072, +0.222]", "+0.355", "[+0.232, +0.478]"),
            "others": ("57", "+0.047", "[-0.008, +0.102]", "+0.064", "[-0.050, +0.179]"),
            "extra": ("75", "+0.169", "[+0.094, +0.243]", "+0.351", "[+0.221, +0.481]")}
    for part, values in want.items():
        assert tuple(out[f"PP/{part}/{k}"] for k in ("n", "proc/diff", "proc/ci", "full-skel/diff", "full-skel/ci")) == values
    assert (out["PP/kitchen/place/diff"], out["PP/kitchen/place/ci"]) == ("+0.113", "[+0.005, +0.220]")
    assert (out["PP/others/place/diff"], out["PP/others/place/ci"]) == ("+0.000", "[-0.073, +0.073]")
    assert out["PP/noextra/n"] == "59" and out["PP/noextra/proc/diff"] == "+0.023" and out["PP/noextra/proc/ci"].startswith("[-0.0")
    assert (out["PP/sources"], out["PP/sources/shared"], out["PP/linked/n"]) == ("141", "29", "20")
    assert out["PP/linked/proc/ci"] == "[+0.018, +0.191]" and out["PP/full-skel/ci"] == "[+0.138, +0.324]"


def test_the_reading_is_the_same_at_a_strict_split_of_the_error():
    """Appendix M says so: three contrasts at 98.3% instead of the 97.5% of the plan. Only full - places_only stays above zero."""
    check = _package_check()
    won, plays = pp.raw_wins(20)
    games = sorted(won["full"])
    pg = {g: {arm: won[arm][g] / 3 for arm in won} for g in games}
    assert len(games) == 134 and plays["full"] == 402
    low = {k: check.contrast(pg, *arms, 1 - 0.05 / 3)["low"]
           for k, arms in {"place": ("full", "masked"), "proc": ("full", "places_only"), "dom": ("masked", "places_only")}.items()}
    assert low["proc"] > 0 and low["place"] < 0 and low["dom"] < 0


def _package_check():
    import importlib.util
    spec = importlib.util.spec_from_file_location("pp_package_check", pp.ROOT / pp.PKG / "check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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
