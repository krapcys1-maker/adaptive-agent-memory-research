"""Section 6 numbers from the #466 package (PR #483) and the failure tags of the five other RULE-V2 runs (PR #487)
(paper/preprint-1/scripts/section6.py). The expected values are those in the two packages' output.txt."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def values():
    sys.path.insert(0, str(ROOT / "paper/preprint-1/scripts"))
    try:
        import build_evidence as be
        import section6
        before = len(be.CHECKS)
        out = section6.run(be)
        assert all(c["ok"] for c in be.CHECKS[before:]), [c for c in be.CHECKS[before:] if not c["ok"]]
        return out
    finally:
        sys.path.pop(0)


def test_untagged_answers_per_episode(values):
    assert [values[f"Fmt/four/{a}/untagged/ep"] for a in ("none", "placebo", "rt")] == ["0.44", "2.21", "1.35"]
    assert values["Fmt/nine/untagged/max/ep"] == "0.01"


def test_wasted_steps_estimate(values):
    assert [values[f"Waste/{k}"] for k in ("n", "lost", "gained", "net", "past", "past_lost", "share")] == [
        "1{,}607", "209", "153", "56", "20", "17", "36"]
    assert (values["Waste/games"], values["Waste/share/min"], values["Waste/share/max"]) == ("707", "24", "100")


def test_copied_refused_commands(values):
    assert (values["Copy/four/named/diff"], values["Copy/four/named/ci"]) == ("+2.08", "[+1.42, +2.75]")
    assert (values["Copy/four/exact/diff"], values["Copy/four/form/diff"]) == ("+1.28", "+1.71")
    assert (values["Copy/four/distinct/diff"], values["Copy/four/distinct/ci"]) == ("+0.05", "[-0.06, +0.15]")
    assert (values["Copy/four/share/none"], values["Copy/four/share/rt"]) == ("8.1", "30.3")
    assert (values["Copy/four/lamp"], values["Copy/four/lamp/of"]) == ("641", "4{,}507")
    assert (values["Copy/four/two/named/diff"], values["Copy/four/two/exact/diff"]) == ("+2.79", "+0.77")
    assert (values["Copy/four/refused/diff"], values["Copy/four/lamp/episodes"], values["Copy/four/episodes"]) == ("+3.41", "37", "900")
    assert (values["Copy/four/repeats"], values["Copy/four/repeats/exact"]) == ("3{,}471", "1{,}147")
    assert (values["Copy/four/two/exact/share"], values["Copy/four/two/form/share"]) == ("28", "42")
    assert (values["Copy/four/nolamp/named/diff"], values["Copy/four/nolamp/exact/diff"]) == ("+1.39", "+0.58")


def test_failure_tags_of_the_six_runs(values):
    assert (values["FailRep/20/rt-card/search/min"], values["FailRep/20/rt-card/search/max"]) == ("-0.177", "-0.107")
    assert (values["FailRep/four/rt-card/skipped/min"], values["FailRep/four/rt-card/skipped/max"]) == ("+0.027", "+0.037")
    assert (values["FailRep/nine/rt-card/skipped/min"], values["FailRep/nine/rt-card/skipped/max"]) == ("-0.033", "-0.003")
    assert (values["FailRep/four/50/rt-card/fail/zero"], values["FailRep/nine/50/rt-card/fail/zero"]) == ("2", "0")
    assert values["FailRep/four/0/20/rt-card/search/ci"] == "[-0.233, -0.113]"     # the same as fail/20/search/ci (#384)
