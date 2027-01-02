"""The valid_unseen confirmation of #477/#499 and the two pilots in the preprint
(paper/preprint-1/scripts/unseen_games.py and pilots.py).

The expected values are the ones in the READMEs of the packages and were also recomputed from per_episode.csv.
"""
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
        import pilots
        import unseen_games
        before = len(be.CHECKS)
        out = {**unseen_games.run(be), **pilots.run(be)}
        assert all(c["ok"] for c in be.CHECKS[before:]), [c for c in be.CHECKS[before:] if not c["ok"]]
        return out
    finally:
        sys.path.pop(0)


def test_five_claims_on_both_models(values):
    expected = {"UnsFour": (("+0.206 [+0.091, +0.321]", "confirmed", "54/12"), ("+0.241 [+0.135, +0.348]", "confirmed", "56/10"),
                            ("+0.124 [+0.019, +0.230]", "confirmed", "43/19"), ("+0.139 [+0.035, +0.243]", "confirmed", "47/19"),
                            ("+0.067 [-0.057, +0.191]", "open", "36/24")),
                "UnsNine": (("+0.299 [+0.173, +0.424]", "confirmed", "65/9"), ("+0.313 [+0.195, +0.432]", "confirmed", "67/7"),
                            ("+0.062 [-0.023, +0.148]", "open", "39/24"), ("+0.236 [+0.095, +0.377]", "confirmed", "47/9"),
                            ("+0.134 [+0.026, +0.242]", "confirmed", "43/14"))}
    for model, rows in expected.items():
        for i, row in enumerate(rows, 1):
            got = (f"{values[f'{model}/c{i}/diff']} {values[f'{model}/c{i}/ci']}", values[f"{model}/c{i}/verdict"], values[f"{model}/c{i}/wl"])
            assert got == row
    assert values["Uns/confirmed"] == "8" and values["Uns/roomgrouped"] == "4"


def test_wins_of_402_plays(values):
    wins = {m: [tuple(int(values[f"{m}/won{lim}/{a}"]) for a in ("none", "placebo", "rule", "same", "rt")) for lim in (20, 50)]
            for m in ("UnsFour", "UnsNine")}
    assert wins == {"UnsFour": [(116, 102, 172, 149, 199), (213, 208, 287, 235, 269)],
                    "UnsNine": [(150, 144, 216, 245, 270), (226, 215, 298, 304, 321)]}
    assert values["UnsFour/plays"] == "402" and values["UnsFour/n"] == "134"


def test_kitchen_carries_claim_four_of_the_larger_model(values):
    assert values["UnsNine/c4/room/kitchen"] == "+0.394" and values["UnsNine/c4/room/bedroom"] == "+0.000"
    assert (values["UnsNine/c4/others/diff"], values["UnsNine/c4/others/ci"]) == ("+0.023", "[-0.029, +0.076]")
    assert (values["UnsNine/c4/kitchenextra"], values["UnsNine/c4/extra"], values["UnsNine/c4/roommean"]) == ("91", "95", "+0.110")
    assert (values["UnsFour/rt-rule/50/diff"], values["UnsFour/rt-rule/50/ci"]) == ("-0.045", "[-0.118, +0.028]")


def test_prediction_holds_in_the_narrow_sense(values):
    assert (values["Uns/pred/diff"], values["Uns/pred/ci"]) == ("+0.200", "[+0.060, +0.339]")
    assert (values["Uns/pred/needed"], values["Uns/pred/other"], values["Uns/pred/kitchens"]) == ("44", "90", "1")
    assert (values["Uns/pred/rt50/diff"], values["Uns/pred/50/ci"]) == ("+0.019", "[-0.106, +0.144]")
    assert values["Uns/pred/same/share"] == "79"


def test_place_split_without_negative_zero(values):
    assert values["UnsFour/place/none/n"] == "36" and values["UnsFour/place/some/n"] == "98"
    assert values["UnsFour/place/none/rt-same"] == "+0.000"
    assert (values["UnsNine/place/none/rt-same"], values["UnsNine/place/some/rt-rule"]) == ("-0.065", "+0.170")


def test_format_repair_pilot(values):
    assert (values["Repair/n"], values["Repair/steps"], values["Repair/before"], values["Repair/after"]) == ("30", "1{,}030", "59", "1")
    assert (values["Repair/rate/before"], values["Repair/rate/after"], values["Repair/calls"]) == ("0.057", "0.001", "63")


def test_scienceworld_pilot(values):
    assert [values[f"SciPilot/solved/{a}"] for a in ("none", "placebo", "mismatched", "rt")] == ["4", "4", "2", "4"]
    assert (values["SciPilot/episodes"], values["SciPilot/wl"]) == ("120", "3/3")
