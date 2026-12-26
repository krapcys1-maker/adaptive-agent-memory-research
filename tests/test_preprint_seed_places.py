"""Two more seeds of #403 on both Qwen models, the 54 games of #448 and #404 on both Qwen models (paper/preprint-1/scripts/seed_places.py).

The expected values are the ones in the package READMEs of PR #446, #447, #448 and #476 and in
data/lab/alfworld-short-v1/README.md.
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
        import seed_places
        before = len(be.CHECKS)
        out = seed_places.run(be)
        assert all(c["ok"] for c in be.CHECKS[before:]), [c for c in be.CHECKS[before:] if not c["ok"]]
        return out
    finally:
        sys.path.pop(0)


def test_two_tests_of_403(values):
    assert (values["RuleSeeds/t1/diff"], values["RuleSeeds/t1/ci"]) == ("+0.157", "[+0.100, +0.213]")
    assert (values["RuleSeeds/t2/diff"], values["RuleSeeds/t2/ci"]) == ("+0.195", "[+0.076, +0.315]")
    assert (values["RuleSeeds/t2/literal/diff"], values["RuleSeeds/t2/literal/ci"]) == ("+0.181", "[+0.043, +0.318]")
    assert (values["RuleSeeds/T50/diff"], values["RuleSeeds/T50/ci"]) == ("+0.092", "[+0.052, +0.132]")


def test_wins_and_agreement_of_403(values):
    wins = {s: tuple(values[f"RuleSeeds/s{s}/won/{a}"] for a in ("none", "placebo", "typerule", "retrievedtask"))
            for s in (0, 1, 2)}
    assert wins == {0: ("109", "121", "158", "199"), 1: ("119", "115", "162", "215"), 2: ("126", "118", "167", "208")}
    assert (values["RuleSeeds/right/s1"], values["RuleSeeds/right/s2"]) == ("182", "182")
    assert values["RuleSeeds/disc/n"] == "54"
    assert (values["RuleSeeds/agree3/typerule"], values["RuleSeeds/agree3/retrievedtask"]) == ("219", "218")


def test_403_on_qwen3_4b(values):
    assert (values["RuleSeedsFour/t1/diff"], values["RuleSeedsFour/t1/ci"]) == ("+0.130", "[+0.072, +0.188]")
    assert (values["RuleSeedsFour/t2/diff"], values["RuleSeedsFour/t2/ci"]) == ("+0.277", "[+0.172, +0.382]")
    assert (values["RuleSeedsFour/t2/literal/diff"], values["RuleSeedsFour/t2/literal/ci"]) == ("+0.333", "[+0.212, +0.454]")
    assert (values["RuleSeedsFour/T50/diff"], values["RuleSeedsFour/T50/ci"]) == ("+0.042", "[-0.008, +0.092]")
    wins = {s: tuple(values[f"RuleSeedsFour/s{s}/won/{a}"] for a in ("none", "placebo", "typerule", "retrievedtask"))
            for s in (0, 1, 2)}
    assert wins == {0: ("79", "72", "95", "142"), 1: ("76", "73", "100", "138"), 2: ("77", "75", "99", "139")}
    assert (values["RuleSeedsFour/untagged/typerule"], values["RuleSeedsFour/untagged/retrievedtask"]) == ("0.107", "0.047")


def test_first_moves_of_448(values):
    got = {k: values[f"Masked/{k}"] for k in ("first/retrievedtask/yes", "first/retrievedtask/no",
                                               "first/locmasked/yes", "first/locmasked/no")}
    assert got == {"first/retrievedtask/yes": "31", "first/retrievedtask/no": "13",
                   "first/locmasked/yes": "21", "first/locmasked/no": "24"}
    assert values["Masked/reading"] == "the named place steers the first move"


def test_seed_zero_of_404(values):
    assert [values[f"PlacesZero/won/{a}"] for a in ("typerule", "retrievedtask", "placesonly", "ruleplaces")] \
        == ["158", "199", "130", "198"]
    assert (values["PlacesZero/t2/diff"], values["PlacesZero/t2/ci"]) == ("+0.065", "[+0.002, +0.128]")


def test_places_on_qwen35_9b(values):
    assert [values[f"PlacesNine/won/{a}"] for a in ("placebo", "typerule", "retrievedtask", "placesonly", "ruleplaces")] \
        == ["233", "329", "423", "269", "395"]
    expected = {1: ("+0.110", "[+0.049, +0.171]", "positive"), 2: ("+0.032", "[-0.014, +0.078]", "inconclusive"),
                3: ("+0.210", "[+0.135, +0.285]", "positive")}
    for i, row in expected.items():
        assert tuple(values[f"PlacesNine/t{i}/{k}"] for k in ("diff", "ci", "reading")) == row
    assert (values["PlacesNine/drift/games"], values["PlacesNine/drift/diff"], values["PlacesNine/drift/ci"]) == (
        "40", "+0.025", "[-0.066, +0.116]")
    assert (values["PlacesNine/heat/ruleplaces"], values["PlacesNine/heat/retrievedtask"]) == ("25", "50")
    assert (values["PlacesNine/list/no/diff"], values["PlacesNine/list/no/ci"]) == ("-0.062", "[-0.156, +0.032]")


def test_places_on_qwen3_4b(values):
    assert [values[f"ShortFour/won/{k}"] for k in ("none", "rule", "ruleplaces", "retrievedtask")] == [
        "80", "99", "153", "143"]
    assert (values["ShortFour/t1/diff"], values["ShortFour/t1/ci"], values["ShortFour/t1/wl"]) == (
        "+0.180", "[+0.116, +0.244]", "64/10")
    assert (values["ShortFour/t2/diff"], values["ShortFour/t2/ci"], values["ShortFour/t2/wl"]) == (
        "+0.053", "[-0.016, +0.123]", "49/33")
    assert (values["ShortFour/list/yes/n"], values["ShortFour/list/no/n"]) == ("235", "65")
