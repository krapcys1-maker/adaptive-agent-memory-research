"""The numbers of ../PLAN.md, from the two published runs with Qwen3-4B. CPU only, no model, a few seconds.

    python syntax_forecast.py --recipes DIR

1. What the two runs say about memory, filler and unrelated examples on the same 300 games.
2. The standard error to expect from eight chunks. The two runs are two plays of each game, like chunks 1-4 and 5-8. So
   their error, with games grouped by raw materials, is scaled from 300 to 508 games. It is also scaled from
   "memory - filler" to "memory - unrelated examples", the published pair that is closest to "memory - hint".
3. The chance of each answer of the decision table for a given true difference.
"""
from __future__ import annotations

import argparse
import csv
import statistics
from collections import defaultdict
from math import erf, sqrt
from pathlib import Path

import syntax_agent as S
import textcraft as T

LAB = Path(__file__).resolve().parents[3] / "data" / "lab"
RUNS = (LAB / "textcraft-loop-v1" / "per_unit.csv", LAB / "autolab-textcraft-m5-em7" / "per_unit.csv")
MEMORY, FILLER, UNRELATED, NOTHING = "experience_memory", "placebo", "mismatched_target", "none"


def load(path: Path) -> dict:
    """{item: {condition: won}}"""
    out: dict = defaultdict(dict)
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            out[r["unit"].split("/")[1].replace("_", " ")][r["arm"]] = int(float(r["solved"]))
    return dict(out)


def below(x: float, mean: float, se: float) -> float:
    return 0.5 * (1 + erf((x - mean) / se / sqrt(2)))


def chances(true: float, se: float) -> dict:
    """The chance of each row of the decision table, by counting over a fine grid of estimates."""
    out, half, step = defaultdict(float), 1.97 * se, se / 200
    for i in range(-1200, 1200):
        est = true + i * step
        p = below(est + step, true, se) - below(est, true, se)
        out[S.reading(est + step / 2, est + step / 2 - half, est + step / 2 + half)[0].split(":")[0]] += p
    return out


def main(argv=None) -> dict:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--recipes", required=True)
    study = S.Study(T.load_world(p.parse_args(argv).recipes))
    loop, em7 = map(load, RUNS)
    games, group = sorted(loop), study.world.materials
    assert set(loop) == set(em7) and len(games) == 300

    def both(x: str, y: str) -> dict:
        return S.interval([(group(g), run[g][x] - run[g][y]) for run in (loop, em7) for g in games])
    print("Solved, of 300:", {c: [sum(run[g][c] for g in games) for run in (loop, em7) if c in run[games[0]]]
                              for c in (NOTHING, FILLER, UNRELATED, MEMORY)})
    for x, y in ((MEMORY, FILLER), (FILLER, NOTHING)):
        print(f"both runs, {x} - {y}:", S.rounded(both(x, y)))
    for x, y in ((MEMORY, UNRELATED), (UNRELATED, FILLER)):
        print(f"second run only, {x} - {y}:", S.rounded(S.interval([(group(g), em7[g][x] - em7[g][y]) for g in games])))
    lo, hi = both(MEMORY, FILLER)["ci95"]
    spread = [statistics.pvariance([run[g][x] - run[g][y] for g in games])
              for run, x, y in ((loop, MEMORY, FILLER), (em7, MEMORY, FILLER), (em7, MEMORY, UNRELATED))]
    se = (hi - lo) / 2 / 1.97 * sqrt(len(games) / len(study.rest)) * sqrt(spread[2] / statistics.mean(spread[:2]))
    groups = {group(t) for t in study.rest}
    print(f"\nEight chunks: {2 * len(study.rest)} pairs, {len(study.rest)} games, {len(groups)} groups of raw materials")
    print(f"expected standard error {100 * se:.2f} points, so an interval of about +-{197 * se:.1f} points")
    out = {}
    for factor in (1, 1.5):
        print(f"\nChance of each answer if the standard error is {factor} x {100 * se:.2f} points")
        for true in (-0.02, 0, 0.01, 0.02, 0.04, 0.05, 0.06, 0.08, 0.127):
            out[factor, true] = c = chances(true, factor * se)
            print(f"  true lead of memory {100 * true:+5.1f}:", {k: round(v, 2) for k, v in c.items() if v >= 0.005})
    return out


if __name__ == "__main__":
    main()
