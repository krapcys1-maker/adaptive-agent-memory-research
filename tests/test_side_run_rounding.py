"""Rounding sweep over the November 2026 side-run documents (erratum of 2026-12-01, reported in PR #283).

Recomputes, from data/lab/side-runs-2026-11/*.csv and the packages' per_unit.csv, every paired contrast printed in the V6
and V5B addenda and the side-studies note: n, gains / losses, the difference, the exact two-sided McNemar p, the Holm
adjustment and the Newcombe (method 10) interval. Each printed value must equal the exact value rounded once, half up,
at the printed precision, and must appear in the document. Exact values use fractions where they are rational."""

from __future__ import annotations

import csv
import math
import re
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from math import comb
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "data" / "lab"
RUNS = LAB / "side-runs-2026-11"
DOCS = ROOT / "docs" / "11-research-laboratory"
V6A = DOCS / "errata" / "2026-11-23-alfworld-ladder-r4-v6-seed1-and-d8-addendum.md"
V5A = DOCS / "errata" / "2026-11-23-alfworld-ladder-r4-v5b-seed1-addendum.md"
V5SEC = DOCS / "errata" / "2026-11-19-alfworld-ladder-r4-v5b-secondary-contrast.md"
SIDE = DOCS / "side-studies-2026-11.md"
ERRATUM = DOCS / "errata" / "2026-12-01-alfworld-ladder-r4-v6-d8-addendum-rounding.md"
TRANSFORM = ("pick_clean", "pick_cool", "pick_heat")
Z = 1.959963984540054


def _package(name: str) -> dict:
    out: dict = {}
    with (LAB / name / "per_unit.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["seed"] == "0":
                out[(r["unit"], r["arm"])] = int(r["solved"])
    return out


def _table(name: str, drop_excluded: bool = False) -> dict:
    out: dict = {}
    with (RUNS / name).open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if drop_excluded and r.get("excluded_by_length_rule") == "1":
                continue
            out[(r["unit"], r["arm"])] = int(r["solved"])
    return out


def _units(sol: dict, part: str = "all") -> list:
    us = sorted({u for u, _ in sol})
    is_transform = lambda u: u.split("~", 1)[1].split("/")[1].startswith(TRANSFORM)  # noqa: E731
    if part == "transform":
        return [u for u in us if is_transform(u)]
    if part == "other":
        return [u for u in us if not is_transform(u)]
    return us


def _wilson(x: int, n: int) -> tuple:
    p = x / n
    den = 1 + Z * Z / n
    c = (p + Z * Z / (2 * n)) / den
    h = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / den
    return c - h, c + h


def _pair(sol: dict, us: list, a_arm: str, b_arm: str) -> dict:
    us = [u for u in us if (u, a_arm) in sol and (u, b_arm) in sol]
    n = len(us)
    a = sum(1 for u in us if sol[(u, a_arm)] and sol[(u, b_arm)])
    b = sum(1 for u in us if sol[(u, a_arm)] and not sol[(u, b_arm)])
    c = sum(1 for u in us if sol[(u, b_arm)] and not sol[(u, a_arm)])
    d = n - a - b - c
    k = b + c
    p = min(Fraction(1), Fraction(2 * sum(comb(k, i) for i in range(min(b, c) + 1)), 2 ** k)) if k else Fraction(1)
    # Newcombe (1998), method 10: Wilson bounds per arm, correlation with max(AD - BC - N/2, 0) when AD > BC
    p1, p2 = (a + b) / n, (a + c) / n
    (l1, u1), (l2, u2) = _wilson(a + b, n), _wilson(a + c, n)
    num, den = a * d - b * c, (a + b) * (c + d) * (a + c) * (b + d)
    phi = (max(num - n / 2, 0) if num > 0 else num) / math.sqrt(den) if den else 0.0
    delta = p1 - p2
    lo = delta - math.sqrt(max(0.0, (p1 - l1) ** 2 - 2 * phi * (p1 - l1) * (u2 - p2) + (u2 - p2) ** 2))
    hi = delta + math.sqrt(max(0.0, (u1 - p1) ** 2 - 2 * phi * (u1 - p1) * (p2 - l2) + (p2 - l2) ** 2))
    return {"n": n, "g": b, "l": c, "diff": Fraction(b - c, n), "p": p, "ci": (lo, hi)}


def _exact(x) -> Decimal:
    if isinstance(x, Fraction):
        return Decimal(x.numerator) / Decimal(x.denominator)
    return Decimal(repr(float(x)))


def _once(printed: str, exact) -> str:
    """The exact value rounded once, half up, at the precision of `printed` (fixed or scientific notation)."""
    s = printed.replace("−", "-").lstrip("+")
    if "e" in s:
        mantissa, _ = s.split("e")
        digits = len(mantissa.lstrip("-").replace(".", "").lstrip("0")) or 1
        return f"{float(exact):.{digits - 1}e}"
    places = len(s.split(".")[1]) if "." in s else 0
    v = _exact(exact).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    return f"{v:+f}" if printed[:1] in "+−-" else f"{v:f}"


def _same(printed: str, exact) -> bool:
    return Decimal(_once(printed, exact).replace("−", "-")) == Decimal(printed.replace("−", "-"))


def _holm(ps: list) -> list:
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    out, run = [0.0] * len(ps), 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - rank) * float(ps[i])))
        out[i] = run
    return out


V6 = _package("autolab-alfworld-ladder-r4-v6")
V5 = _package("autolab-alfworld-ladder-r4-v5b")
V6S1, V5S1 = _table("v6-seed1.csv"), _table("v5b-seed1.csv")
D8V6 = {**V6, **_table("d8-v6.csv")}
D8V5 = {**V5, **_table("d8-v5b-pilot.csv")}
DS1, DS1Q = _table("ds-hard-1.csv"), _table("ds-hard-1.csv", drop_excluded=True)
DS2, NF = _table("ds-hard-2.csv"), _table("nemo-floor.csv")
N1, N1Q = _table("nemo-1.csv"), _table("nemo-1.csv", drop_excluded=True)
N1_REST = [u for u in _units(N1) if u not in {u for u, _ in _table("nemo-1-pilot-r3.csv")}]
D8_PILOT = _units(_table("d8-v5b-pilot.csv"))

# (document, data, games, arm A, arm B, n, printed difference, gains / losses or None, printed p or None,
#  printed interval or None, the text that must appear in the document)
CONTRASTS = [
    (V6A, V6, _units(V6S1), "retrieved_task", "placebo", 300, "+0.130", "72 / 33", "0.0002", None, "| +0.130 | 72 / 33 | 0.0002 |"),
    (V6A, V6S1, _units(V6S1), "retrieved_task", "placebo", 300, "+0.157", "78 / 31", "7.7e-06", None, "| +0.157 | 78 / 31 | 7.7e-06 |"),
    (V6A, V6, _units(V6S1, "transform"), "retrieved_task", "placebo", 151, "+0.245", "50 / 13", "3.0e-06", None, "| +0.245 | 50 / 13 | 3.0e-06 |"),
    (V6A, V6S1, _units(V6S1, "transform"), "retrieved_task", "placebo", 151, "+0.272", "53 / 12", "2.8e-07", None, "| +0.272 | 53 / 12 | 2.8e-07 |"),
    (V6A, V6, _units(V6S1, "other"), "retrieved_task", "placebo", 149, "+0.013", "22 / 20", "0.88", None, "| +0.013 | 22 / 20 | 0.88 |"),
    (V6A, V6S1, _units(V6S1, "other"), "retrieved_task", "placebo", 149, "+0.040", "25 / 19", "0.45", None, "| +0.040 | 25 / 19 | 0.45 |"),
    (V6A, D8V6, _units(V6, "transform"), "d8_instruction", "none", 151, "+0.066", "29 / 19", "0.19", ("−0.024", "+0.154"),
     "+0.066 (29 / 19, p = 0.19) | [−0.024, +0.154]"),
    (V6A, D8V6, _units(V6, "transform"), "retrieved_task", "d8_instruction", 151, "+0.152", "40 / 17", "0.0032", ("+0.055", "+0.245"),
     "+0.152 (40 / 17, p = 0.0032) | [+0.055, +0.245]"),
    (V6A, D8V6, _units(V6, "other"), "d8_instruction", "none", 149, "−0.107", "13 / 29", "0.020", ("−0.190", "−0.022"),
     "−0.107 (13 / 29, p = 0.020) | [−0.190, −0.022]"),
    (V6A, D8V6, _units(V6, "other"), "retrieved_task", "d8_instruction", 149, "+0.034", "20 / 15", "0.50", ("−0.045", "+0.111"),
     "+0.034 (20 / 15, p = 0.50; descriptive) | [−0.045, +0.111]"),
    (V6A, V6, _units(V6, "transform"), "retrieved_task", "none", 151, "+0.219", "44 / 11", None, None, "`retrieved_task − none` +0.219 (44 / 11)"),
    (V6A, V6, _units(V6, "other"), "placebo", "none", 149, "−0.087", "12 / 25", "0.047", ("−0.165", "−0.007"),
     "−0.087 (12 / 25, p = 0.047), interval [−0.165, −0.007]"),
    (V6A, D8V6, _units(V6, "other"), "d8_instruction", "placebo", 149, "−0.020", "16 / 19", "0.74", ("−0.098", "+0.058"),
     "−0.020 (16 / 19, p = 0.74), interval [−0.098, +0.058]"),
    (V6A, D8V6, _units(V6, "transform"), "d8_instruction", "placebo", 151, "+0.093", "31 / 17", "0.059", ("+0.003", "+0.180"),
     "+0.093 (31 / 17, p = 0.059), interval [+0.003, +0.180]"),
    (V6A, V6, _units(V6, "transform"), "placebo", "none", 151, "−0.026", "13 / 17", None, None,
     "the filler is −0.026 against `none` on these games (13 / 17)"),
    (V6A, D8V5, D8_PILOT, "d8_instruction", "none", 114, "+0.140", "25 / 9", "0.009", ("+0.041", "+0.235"),
     "+0.140 (25 / 9, p = 0.009, interval [+0.041, +0.235])"),
    (V6A, D8V5, D8_PILOT, "retrieved_task", "d8_instruction", 114, "+0.061", "24 / 17", "0.35", ("−0.049", "+0.169"),
     "+0.061 (24 / 17, p = 0.35, interval [−0.049, +0.169])"),
    (V5A, V5, _units(V5S1), "retrieved_task", "none", 201, "+0.109", "48 / 26", "0.014", None, "| +0.109 | 48 / 26 | 0.014 |"),
    (V5A, V5S1, _units(V5S1), "retrieved_task", "none", 201, "+0.174", "55 / 20", "6.5e-05", None, "| +0.174 | 55 / 20 | 6.5e-05 |"),
    (V5A, V5, _units(V5S1, "transform"), "retrieved_task", "none", 114, "+0.202", "36 / 13", "0.0014", None, "| +0.202 | 36 / 13 | 0.0014 |"),
    (V5A, V5S1, _units(V5S1, "transform"), "retrieved_task", "none", 114, "+0.211", "36 / 12", "0.0007", None, "| +0.211 | 36 / 12 | 0.0007 |"),
    (V5A, V5, _units(V5S1, "other"), "retrieved_task", "none", 87, "−0.011", "12 / 13", "1.0", None, "| −0.011 | 12 / 13 | 1.0 |"),
    (V5A, V5S1, _units(V5S1, "other"), "retrieved_task", "none", 87, "+0.126", "19 / 8", "0.052", None, "| +0.126 | 19 / 8 | 0.052 |"),
    (V5SEC, V5, _units(V5), "retrieved_task", "mismatched_type", 201, "+0.154", "55 / 24", None, None, "| 201 | 55 / 24 | +0.154 |"),
    (SIDE, DS1, _units(DS1), "retrieved_task", "placebo", 193, "+0.218", "43 / 1", None, ("+0.158", "+0.282"), "| 193 | +0.218 | [+0.158, +0.282] | 43 / 1 |"),
    (SIDE, DS1Q, _units(DS1), "retrieved_task", "mismatched_type", 189, "+0.159", "32 / 2", None, ("+0.103", "+0.220"), "| 189 | +0.159 | [+0.103, +0.220] | 32 / 2 |"),
    (SIDE, DS1Q, _units(DS1), "mismatched_type", "none", 189, "+0.063", "21 / 9", "0.043", ("+0.006", "+0.121"),
     "| 189 | +0.063 | [+0.006, +0.121] | 21 / 9 | 0.043 (uncorrected) |"),
    (SIDE, DS1, _units(DS1), "retrieved_task", "none", 194, "+0.222", "44 / 1", None, ("+0.162", "+0.286"), "| 194 | +0.222 | [+0.162, +0.286] | 44 / 1 |"),
    (SIDE, DS1, _units(DS1), "placebo", "none", 193, "+0.005", "13 / 12", None, ("−0.047", "+0.057"), "| 193 | +0.005 | [−0.047, +0.057] | 13 / 12 |"),
    (SIDE, DS1, _units(DS1, "transform"), "retrieved_task", "placebo", 95, "+0.368", None, None, None, "| 95 / 98 | +0.368 / +0.071;"),
    (SIDE, DS1, _units(DS1, "other"), "retrieved_task", "placebo", 98, "+0.071", None, None, None, "| 95 / 98 | +0.368 / +0.071;"),
    (SIDE, DS2, _units(DS2), "retrieved_plan", "placebo", 100, "+0.130", "15 / 2", None, ("+0.051", "+0.213"), "| 100 | +0.130 | [+0.051, +0.213] | 15 / 2 |"),
    (SIDE, DS2, _units(DS2), "retrieved_steps", "placebo", 100, "+0.150", "18 / 3", None, ("+0.062", "+0.240"), "| 100 | +0.150 | [+0.062, +0.240] | 18 / 3 |"),
    (SIDE, DS2, _units(DS2), "retrieved_task", "placebo", 100, "+0.190", "21 / 2", "6.6e-05", ("+0.101", "+0.283"),
     "| 100 | +0.190 | [+0.101, +0.283] | 21 / 2 | 6.6e-05 |"),
    (SIDE, DS2, _units(DS2), "retrieved_plan", "retrieved_steps", 100, "−0.020", "3 / 5", "0.73", ("−0.086", "+0.043"),
     "| 100 | −0.020 | [−0.086, +0.043] | 3 / 5 | 0.73 |"),
    (SIDE, DS2, _units(DS2), "retrieved_plan", "retrieved_task", 100, "−0.060", "1 / 7", "0.070", ("−0.129", "−0.001"),
     "| 100 | −0.060 | [−0.129, −0.001] | 1 / 7 | 0.070 |"),
    (SIDE, DS2, _units(DS2), "retrieved_steps", "retrieved_task", 100, "−0.040", "0 / 4", "0.13", ("−0.098", "+0.007"),
     "| 100 | −0.040 | [−0.098, +0.007] | 0 / 4 | 0.13 |"),
    (SIDE, DS2, _units(DS2, "transform"), "retrieved_plan", "placebo", 50, "+0.20", None, None, None, "P1 +0.20 / +0.06;"),
    (SIDE, DS2, _units(DS2, "other"), "retrieved_plan", "placebo", 50, "+0.06", None, None, None, "P1 +0.20 / +0.06;"),
    (SIDE, DS2, _units(DS2, "transform"), "retrieved_steps", "placebo", 50, "+0.24", None, None, None, "P2 +0.24 / +0.06;"),
    (SIDE, DS2, _units(DS2, "other"), "retrieved_steps", "placebo", 50, "+0.06", None, None, None, "P2 +0.24 / +0.06;"),
    (SIDE, DS2, _units(DS2, "transform"), "retrieved_plan", "retrieved_steps", 50, "−0.04", None, None, None, "S1 −0.04 / 0.00 |"),
    (SIDE, DS2, _units(DS2, "other"), "retrieved_plan", "retrieved_steps", 50, "0.00", None, None, None, "S1 −0.04 / 0.00 |"),
    (SIDE, NF, _units(NF), "retrieved_task", "placebo", 100, "+0.200", "20 / 0", "1.9e-06", ("+0.122", "+0.289"),
     "| 100 | +0.200 | [+0.122, +0.289] | 20 / 0 | 1.9e-06 |"),
    (SIDE, NF, _units(NF), "retrieved_task", "none", 100, "+0.210", "21 / 0", "9.5e-07", ("+0.130", "+0.301"),
     "| 100 | +0.210 | [+0.130, +0.301] | 21 / 0 | 9.5e-07 |"),
    (SIDE, NF, _units(NF), "placebo", "none", 100, "+0.010", "2 / 1", None, ("−0.037", "+0.061"), "| 100 | +0.010 | [−0.037, +0.061] | 2 / 1 |"),
    (SIDE, N1, _units(N1), "retrieved_task", "placebo", 200, "+0.130", "44 / 18", None, ("+0.054", "+0.205"), "| 200 | +0.130 | [+0.054, +0.205] | 44 / 18 |"),
    (SIDE, N1Q, _units(N1), "retrieved_task", "mismatched_type", 196, "+0.082", "37 / 21", None, ("+0.005", "+0.157"),
     "| 196 | +0.082 | [+0.005, +0.157] | 37 / 21 |"),
    (SIDE, N1Q, _units(N1), "mismatched_type", "none", 196, "+0.041", "26 / 18", "0.29", ("−0.026", "+0.108"),
     "| 196 | +0.041 | [−0.026, +0.108] | 26 / 18 | 0.29 (uncorrected) |"),
    (SIDE, N1, _units(N1), "retrieved_task", "none", 200, "+0.115", "39 / 16", "0.0027", ("+0.043", "+0.186"),
     "| 200 | +0.115 | [+0.043, +0.186] | 39 / 16 | 0.0027 |"),
    (SIDE, N1, _units(N1, "transform"), "retrieved_task", "placebo", 100, "+0.210", None, None, None, "| 100 / 100 | +0.210 / +0.050;"),
    (SIDE, N1, _units(N1, "other"), "retrieved_task", "placebo", 100, "+0.050", None, None, None, "| 100 / 100 | +0.210 / +0.050;"),
    (SIDE, N1, N1_REST, "retrieved_task", "placebo", 180, "+0.139", None, "0.0013", ("+0.058", "+0.218"),
     "| 180 | +0.139 | [+0.058, +0.218] | — | 0.0013 (uncorrected) |"),
    (SIDE, N1Q, N1_REST, "retrieved_task", "mismatched_type", 176, "+0.091", None, "0.040", ("+0.009", "+0.171"),
     "| 176 | +0.091 | [+0.009, +0.171] | — | 0.040 (uncorrected) |"),
]


def _flat(path: Path) -> str:
    return re.sub(r"\s+", " ", path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("row", CONTRASTS, ids=lambda r: f"{r[0].stem[:24]}:{r[10][:40]}")
def test_every_printed_contrast_is_the_exact_value_rounded_once(row):
    doc, sol, us, a_arm, b_arm, n, diff, gl, p, ci, needle = row
    assert needle in _flat(doc), needle
    r = _pair(sol, us, a_arm, b_arm)
    assert r["n"] == n
    if gl is not None:
        assert f"{r['g']} / {r['l']}" == gl
    assert _same(diff, r["diff"]), (diff, _once(diff, r["diff"]))
    if p is not None:
        assert _same(p, r["p"]), (p, _once(p, r["p"]))
    if ci is not None:
        assert _same(ci[0], r["ci"][0]) and _same(ci[1], r["ci"][1]), (ci, r["ci"])


def test_holm_adjusted_primaries():
    side = _flat(SIDE)
    for sol_a, sol_b, us, (a1, b1), (a2, b2), printed in (
        (DS1, DS1Q, _units(DS1), ("retrieved_task", "placebo"), ("retrieved_task", "mismatched_type"), ("1.0e-11", "6.9e-08")),
        (DS2, DS2, _units(DS2), ("retrieved_plan", "placebo"), ("retrieved_steps", "placebo"), ("0.0030", "0.0030")),
        (N1, N1Q, _units(N1), ("retrieved_task", "placebo"), ("retrieved_task", "mismatched_type"), ("0.0026", "0.048")),
    ):
        holm = _holm([_pair(sol_a, us, a1, b1)["p"], _pair(sol_b, us, a2, b2)["p"]])
        for value, text in zip(holm, printed):
            assert _same(text, value), (text, value)
            assert f"{text} (Holm)" in side


def test_same_game_shifts_between_ds_hard_runs():
    shared = sorted(set(_units(DS1)) & set(_units(DS2)))
    assert len(shared) == 99
    for arm, diff, gl in (("retrieved_task", "−0.030", "1 / 4"), ("placebo", "−0.010", "7 / 8")):
        up = sum(1 for u in shared if DS2[(u, arm)] and not DS1[(u, arm)])
        down = sum(1 for u in shared if DS1[(u, arm)] and not DS2[(u, arm)])
        assert f"{up} / {down}" == gl and _same(diff, Fraction(up - down, len(shared)))
        assert f"{diff} ({gl})" in _flat(SIDE)


def test_d8_solve_rates():
    text = V6A.read_text(encoding="utf-8")
    rate = lambda us, arm: Fraction(sum(D8V6[(u, arm)] for u in us), len(us))  # noqa: E731
    for part, n in (("transform", 151), ("other", 149)):
        us = _units(V6, part)
        row = f"| {part} | {n} | " + " | ".join(_once("0.000", rate(us, a)) for a in ("d8_instruction", "none", "retrieved_task")) + " |"
        assert row in text, row
    other = _units(V6, "other")
    for arm, printed in (("none", "0.638"), ("placebo", "0.550"), ("d8_instruction", "0.530"), ("retrieved_task", "0.564"),
                         ("retrieved_steps", "0.577"), ("retrieved_plan", "0.671")):
        assert _once(printed, rate(other, arm)) == printed and printed in text, arm


def test_the_corrected_values_and_the_erratum():
    add, err = _flat(V6A), _flat(ERRATUM)
    assert "17, p = 0.060)" not in add and "the filler is −0.027" not in add
    assert "first printed as p = 0.060 and −0.027" in add
    assert "2026-12-01-alfworld-ladder-r4-v6-d8-addendum-rounding.md" in add
    for needle in ("#283", "@Yusyer174", "| 0.060 | 0.059 |", "| −0.027 | −0.026 |", "disagree at the margin",
                   "tests/test_side_run_rounding.py"):
        assert needle in err, needle
    assert f"{len(CONTRASTS)} contrasts" in err
    assert _once("0.000", _pair(D8V6, _units(V6, "transform"), "d8_instruction", "placebo")["p"]) == "0.059"
    assert _once("−0.000", Fraction(13 - 17, 151)) == "−0.026".replace("−", "-")
