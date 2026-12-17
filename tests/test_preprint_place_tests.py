"""The place test of #357 and the relevance test of #409 on both Qwen models (paper/preprint-1/scripts/place_tests.py).

The expected values are the ones reported in the two packages and checked again in the reviews of PR #445.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def values():
    sys.path.insert(0, str(ROOT / "paper/preprint-1/scripts"))
    try:
        import build_evidence as be
        import place_tests
        before = len(be.CHECKS)
        out = place_tests.run(be, {"split/place/yes/n": "184"})
        assert all(c["ok"] for c in be.CHECKS[before:]), [c for c in be.CHECKS[before:] if not c["ok"]]
        return out
    finally:
        sys.path.pop(0)


def test_planned_comparisons_of_357(values):
    expected = {
        "StaleFour": {"rt-masked": ("+0.130", "[+0.063, +0.197]", "60/21", "positive"),
                      "stale-masked": ("-0.007", "[-0.064, +0.051]", "23/25", "equivalent"),
                      "stale-placebo": ("+0.083", "[+0.023, +0.144]", "40/15", "positive")},
        "StaleNine": {"rt-masked": ("+0.053", "[-0.012, +0.119]", "42/26", "equivalent"),
                      "stale-masked": ("-0.153", "[-0.220, -0.087]", "18/64", "negative"),
                      "stale-placebo": ("+0.113", "[+0.045, +0.181]", "60/26", "positive")}}
    for model, rows in expected.items():
        for name, row in rows.items():
            got = tuple(values[f"{model}/{name}/{k}"] for k in ("diff", "ci", "wl", "reading"))
            assert got == row, (model, name)


def test_wrong_place_at_50_steps_and_against_no_memory(values):
    assert values["StaleNine/T50/stale-placebo/diff"] == "+0.130"
    assert values["StaleNine/T50/stale-none/diff"] == "+0.150"
    assert (values["StaleFour/T50/stale-placebo/diff"], values["StaleFour/T50/stale-placebo/ci"]) == (
        "+0.053", "[-0.026, +0.133]")
    assert (values["StaleFour/T50/stale-none/diff"], values["StaleFour/T50/stale-none/ci"]) == (
        "+0.017", "[-0.060, +0.093]")


def test_length_matched_check(values):
    assert values["StaleNine/lenmatch/dropped"] == "4"
    assert (values["StaleNine/lenmatch/rt-masked/diff"], values["StaleNine/lenmatch/rt-masked/ci"]) == (
        "+0.061", "[-0.003, +0.125]")


def test_place_split_and_model_differences(values):
    assert (values["StaleNine/place/yes/n"], values["StaleNine/place/no/n"]) == ("184", "116")
    assert (values["StaleNine/rt-masked/gap/diff"], values["StaleNine/rt-masked/gap/ci"]) == (
        "+0.129", "[+0.033, +0.223]")
    assert (values["models/stale/stale-masked/diff"], values["models/stale/stale-masked/ci"]) == (
        "+0.147", "[+0.085, +0.208]")
    assert (values["models/rel/rt-same/diff"], values["models/rel/rt-same/ci"]) == ("+0.100", "[+0.034, +0.166]")
    for k in ("StaleFour", "StaleNine"):
        assert values[f"{k}/masked/firstR"] == "8"
    assert (values["StaleNine/stale/firstR"], values["StaleFour/stale/firstR"]) == ("170", "110")
    assert (values["StaleNine/stale/back"], values["StaleFour/stale/back"]) == ("128", "68")


def test_relevance_409(values):
    assert (values["RelFour/rt-same/diff"], values["RelFour/rt-same/ci"]) == ("+0.120", "[+0.051, +0.187]")
    assert (values["RelNine/rt-same/diff"], values["RelNine/rt-same/ci"]) == ("+0.020", "[-0.052, +0.092]")
    assert (values["RelFour/same-other/diff"], values["RelNine/same-other/diff"]) == ("+0.103", "+0.243")
    assert (values["RelFour/other-placebo/diff"], values["RelNine/other-placebo/diff"]) == ("-0.010", "+0.033")
    assert (values["RelNine/rt-same/gap/diff"], values["RelNine/rt-same/gap/ci"]) == ("+0.243", "[+0.126, +0.361]")
    assert (values["RelFour/rt-same/gap/diff"], values["RelFour/rt-same/gap/ci"]) == ("+0.153", "[+0.053, +0.249]")


def test_heating_and_cooling(values):
    got = {k: values[f"RelNine/hc/{k}"] for k in ("n", "pick/other", "pick/same", "did/other", "did/same",
                                                   "won/other", "won/same", "both/n", "both/won/other",
                                                   "both/won/same")}
    assert got == {"n": "98", "pick/other": "65", "pick/same": "65", "did/other": "4", "did/same": "50",
                   "won/other": "3", "won/same": "49", "both/n": "52", "both/won/other": "2", "both/won/same": "39"}
