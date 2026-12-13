#!/usr/bin/env python3
"""Registered target-clustered analysis of the two compound TextCraft programs (standard library only).

Run from the repository root:

    python paper/preprint-1/scripts/textcraft_cluster.py

Inputs: data/lab/<package>/per_unit.csv (outcomes, frozen) and paper/preprint-1/data/textcraft_unit_targets.csv
(anonymised targets of every unit). Output: paper/preprint-1/derived/textcraft_cluster.json.

Each unit asks for two target items and a target is used in up to 10 units, so units are not independent. Both programs
registered, as binding for every label (knowledge.jsonl, program object, provenance.analysis.dependence), a bootstrap
over targets with product weights: 2000 resamples, percentile interval, seed 20261208. In one resample the G targets are
drawn G times with replacement; a unit's weight is the product of the numbers of times its two targets were drawn.
"""
from __future__ import annotations

import csv
import json
import math
import os
import random

PAPER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.abspath(os.path.join(PAPER, "..", ".."))
MAP = os.path.join(PAPER, "data", "textcraft_unit_targets.csv")
OUT = os.path.join(PAPER, "derived", "textcraft_cluster.json")

REPS, SEED = 2000, 20261208      # registered
SESOI, NI_MARGIN = 0.12, 0.05    # registered
OTHER_SEEDS = range(60)          # sensitivity to the random seed, not registered
Z95 = 1.959964

# source_sha256: the laboratory's unit file the map was made from, as pinned in the package's knowledge.jsonl.
PROGRAMS = {
    "TCB": dict(program="TEXTCRAFT-API-HAIKU-COMPOUND-V1B", package="autolab-textcraft-api-haiku-compound-v1b",
                memory="experience_memory",
                source_sha256="618050ac8f5321d1600b4d34b590473a9e616e5a7481f6e2246d51f95efbe585"),
    "TCS": dict(program="TEXTCRAFT-API-HAIKU-RT-SWAP-V1", package="autolab-textcraft-api-haiku-rt-swap-v1",
                memory="retrieved_task",
                source_sha256="e9730a1aa274aca83f0ff8f12244efb0bc1241fb2c31e37a6a794b086e08f8fc"),
}


def load_targets() -> dict:
    """{program: {unit: (target, target)}}; unit ids without the '<hash>~' prefix of per_unit.csv."""
    out: dict = {}
    with open(MAP, encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            units = out.setdefault(r["program"], {})
            if r["unit"] in units:
                raise ValueError(f"duplicate unit in the target map: {r['program']} {r['unit']}")
            units[r["unit"]] = (r["target_1"], r["target_2"])
    return out


def load_outcomes(package: str, memory: str):
    solved: dict = {}
    leaked = set()
    with open(os.path.join(REPO, "data", "lab", package, "per_unit.csv"), encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            unit = r["unit"].split("~", 1)[1]
            solved.setdefault(unit, {})[r["arm"]] = int(r["solved"])
            if r["arm"] == memory and int(r["target_in_shown_tree"] or 0) > 0:
                leaked.add(unit)
    return solved, leaked


def percentile(values: list, q: float) -> float:
    i = q * (len(values) - 1)
    lo = int(i)
    hi = min(lo + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (i - lo)


def cluster_interval(diffs: dict, targets: dict, reps: int = REPS, seed: int = SEED) -> list:
    groups = sorted({t for u in diffs for t in targets[u]})
    index = {t: i for i, t in enumerate(groups)}
    rows = [(index[targets[u][0]], index[targets[u][1]], d) for u, d in diffs.items()]
    rng = random.Random(seed)
    means = []
    while len(means) < reps:
        count = [0] * len(groups)
        for _ in groups:
            count[rng.randrange(len(groups))] += 1
        num = den = 0
        for i, j, d in rows:
            w = count[i] * count[j]
            num += w * d
            den += w
        if den:
            means.append(num / den)
    means.sort()
    return [round(percentile(means, 0.025), 8), round(percentile(means, 0.975), 8)]


def label(placebo: list, none: list, wrong: list) -> str:
    """The registered rule for a program whose unit-level label is positive or practical."""
    if none[0] <= -NI_MARGIN:
        return "inconclusive"
    if placebo[0] <= 0 or wrong[0] <= 0:
        return "dependence-sensitive"
    return "practical" if placebo[0] >= SESOI else "positive"


def analyse(key: str, targets: dict) -> dict:
    p = PROGRAMS[key]
    solved, leaked = load_outcomes(p["package"], p["memory"])
    unit_targets = targets[p["program"]]
    if set(unit_targets) != set(solved):
        raise ValueError(f"{p['program']}: the target map and per_unit.csv do not list the same units")
    uses: dict = {}
    for pair in unit_targets.values():
        for t in pair:
            uses[t] = uses.get(t, 0) + 1
    mem = p["memory"]
    pairs = [(mem, "placebo"), (mem, "none"), (mem, "mismatched_target"), ("mismatched_target", "placebo"),
             ("placebo", "none")]
    out = dict(p, n_units=len(solved), n_targets=len(uses), units_per_target=[min(uses.values()), max(uses.values())],
               leaked_units=len(leaked), sets={})
    sets = {"all": sorted(solved)}
    if leaked:  # registered rule B1: also without the units whose shown walkthrough contains a target's full solution
        sets["no_leak"] = sorted(set(solved) - leaked)
    for name, units in sets.items():
        res = {}
        for a, b in pairs:
            diffs = {u: solved[u][a] - solved[u][b] for u in units}
            n = len(diffs)
            m = sum(diffs.values()) / n
            se = math.sqrt(sum((d - m) ** 2 for d in diffs.values()) / n / n)
            res[f"{a}-{b}"] = dict(n=n, diff=m, wald95=[m - Z95 * se, m + Z95 * se],
                                   cluster95=cluster_interval(diffs, unit_targets))
        out["sets"][name] = dict(n_units=len(units), contrasts=res,
                                 label=label(*(res[f"{mem}-{b}"]["cluster95"]
                                               for b in ("placebo", "none", "mismatched_target"))))
    diffs = {u: solved[u][mem] - solved[u]["placebo"] for u in sets["all"]}
    lows = [cluster_interval(diffs, unit_targets, seed=s)[0] for s in OTHER_SEEDS]
    out["seed_sensitivity"] = dict(contrast=f"{mem}-placebo", seeds=len(lows), lower_min=min(lows), lower_max=max(lows),
                                   at_least_sesoi=sum(x >= SESOI for x in lows))
    return out


def run(write: bool = True) -> dict:
    targets = load_targets()
    result = {"generated_by": "paper/preprint-1/scripts/textcraft_cluster.py",
              "method": {"resamples": REPS, "seed": SEED, "interval": "95% percentile", "clusters": "targets",
                         "weights": "product of the draw counts of the unit's two targets", "sesoi": SESOI,
                         "non_inferiority_margin": NI_MARGIN},
              "programs": {k: analyse(k, targets) for k in PROGRAMS}}
    if write:
        with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(result, indent=1) + "\n")
    return result


def main():
    for p in run()["programs"].values():
        print(f"{p['program']}: {p['n_units']} units, {p['n_targets']} targets, {p['leaked_units']} units with leakage")
        for name, s in p["sets"].items():
            print(f"  {name} (n={s['n_units']}): label {s['label']}")
            for k, c in s["contrasts"].items():
                print(f"    {k:38s} {c['diff']:+.4f}  clustered [{c['cluster95'][0]:+.4f}, {c['cluster95'][1]:+.4f}]"
                      f"  unit-level [{c['wald95'][0]:+.4f}, {c['wald95'][1]:+.4f}]")
        s = p["seed_sensitivity"]
        print(f"  lower bound of {s['contrast']} over {s['seeds']} other seeds: {s['lower_min']:+.4f} to "
              f"{s['lower_max']:+.4f}; at least {SESOI} in {s['at_least_sesoi']}")


if __name__ == "__main__":
    main()
