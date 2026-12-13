#!/usr/bin/env python3
"""Is the small V6-W2 result what the earlier per-type effects predict for its mix of task types?

Post hoc and descriptive: no new measurement, no model call, no registered verdict changes. Reads the published
``per_unit.csv`` files in ``data/lab`` and prints the tables of
``docs/11-research-laboratory/2026-12-13-w2-task-type-mix.md``. Standard library only; writes nothing.

Per game d = solved(memory arm) - solved(placebo). V6 and V5B type means are weighted by the W2 mix. Intervals are 95%
percentile bootstraps (games resampled within each type, 2000 replicates, seed 20261116).
"""

from __future__ import annotations

import csv
import random
import re
from pathlib import Path

LAB = Path(__file__).resolve().parents[1] / "data" / "lab"
W2 = ("autolab-alfworld-ladder-r4-v6-w2", "experience_memory")
EARLIER = {"V6": ("autolab-alfworld-ladder-r4-v6", "retrieved_task"),
           "V5B": ("autolab-alfworld-ladder-r4-v5b", "retrieved_task")}
OTHERS = {"V3": ("autolab-alfworld-ladder-r4-v3", "retrieved_task"),
          "V4": ("autolab-alfworld-ladder-r4-v4", "retrieved_task"),
          "HARD-V1 (Haiku 5.5)": ("autolab-alfworld-api-haiku-hard-v1", "retrieved_task"),
          "REP-T20-V1B (Haiku 5.5)": ("autolab-alfworld-api-haiku-rep-t20-v1b", "retrieved_task"),
          "RULE-V2 (Haiku 5.5)": ("autolab-alfworld-api-haiku-rule-v2", "retrieved_task"),
          "SELFBANK-V1 (Haiku 5.5)": ("autolab-alfworld-api-haiku-selfbank-v1", "retrieved_task")}
TYPES = ("pick_two_obj_and_place", "pick_and_place_simple", "pick_clean_then_place_in_recep",
         "pick_heat_then_place_in_recep", "pick_cool_then_place_in_recep", "look_at_obj_in_light")
BOOT_N, BOOT_SEED = 2000, 20261116
_TYPE = re.compile(r"(?:^|[/~])(" + "|".join(TYPES) + r")-")


def differences(package: str, arm: str, placebo: str = "placebo") -> dict[str, list[int]]:
    """Paired solved differences by task type; every game must have both arms exactly once."""
    solved: dict[tuple[str, str], dict[str, int]] = {}
    with (LAB / package / "per_unit.csv").open(encoding="utf-8-sig", newline="") as src:
        for row in csv.DictReader(src):
            if row["arm"] in (arm, placebo):
                game = solved.setdefault((row["unit"], row["seed"]), {})
                if row["arm"] in game:
                    raise ValueError(f"{package}: duplicate row {row['unit']} {row['arm']}")
                game[row["arm"]] = {"1": 1, "true": 1, "0": 0, "false": 0}[row["solved"].strip().lower()]
    out: dict[str, list[int]] = {}
    for (unit, _), game in sorted(solved.items()):
        if len(game) != 2:
            raise ValueError(f"{package}: {unit} lacks an arm")
        found = _TYPE.search(unit)
        if not found:
            raise ValueError(f"{package}: no task type in {unit}")
        out.setdefault(found.group(1), []).append(game[arm] - game[placebo])
    return out


def weighted(by_type: dict[str, list[int]], mix: dict[str, int]) -> float:
    return sum(n * sum(by_type[t]) / len(by_type[t]) for t, n in mix.items()) / sum(mix.values())


def replicates(by_type: dict[str, list[int]], mix: dict[str, int], rng: random.Random) -> list[float]:
    return [weighted({t: rng.choices(by_type[t], k=len(by_type[t])) for t in mix}, mix) for _ in range(BOOT_N)]


def interval(values: list[float]) -> tuple[float, float]:
    ordered = sorted(values)
    return ordered[int(0.025 * len(ordered))], ordered[int(0.975 * len(ordered)) - 1]


def analyse() -> dict:
    w2 = differences(*W2)
    mix = {t: len(w2[t]) for t in TYPES if t in w2}
    rng = random.Random(BOOT_SEED)
    w2_reps = replicates(w2, mix, rng)
    out = {"mix": mix, "w2": {"effect": weighted(w2, mix), "ci": interval(w2_reps)}, "earlier": {}, "by_type": {}}
    for name, source in EARLIER.items():
        d = differences(*source)
        reps = replicates(d, mix, rng)
        own = {t: len(v) for t, v in d.items()}
        out["earlier"][name] = {
            "published": weighted(d, own), "reweighted": weighted(d, mix), "ci": interval(reps),
            "w2_minus": weighted(w2, mix) - weighted(d, mix),
            "w2_minus_ci": interval([a - b for a, b in zip(w2_reps, reps)])}
    for name, source in {**OTHERS, **EARLIER, "V6-W2": W2}.items():
        out["by_type"][name] = {t: (len(v), v.count(1), v.count(-1)) for t, v in differences(*source).items()}
    return out


def main() -> None:
    r = analyse()
    print("W2 mix:", ", ".join(f"{t} {n}" for t, n in r["mix"].items()))
    print(f"W2 measured: {r['w2']['effect']:+.3f} [{r['w2']['ci'][0]:+.3f}, {r['w2']['ci'][1]:+.3f}]")
    for name, e in r["earlier"].items():
        print(f"{name}: own mix {e['published']:+.3f}; at the W2 mix {e['reweighted']:+.3f} "
              f"[{e['ci'][0]:+.3f}, {e['ci'][1]:+.3f}]; W2 minus this {e['w2_minus']:+.3f} "
              f"[{e['w2_minus_ci'][0]:+.3f}, {e['w2_minus_ci'][1]:+.3f}]")
    print("\n| study | " + " | ".join(TYPES) + " |\n|---|" + "---:|" * len(TYPES))
    for name, types in r["by_type"].items():
        cells = []
        for t in TYPES:
            n, gains, losses = types.get(t, (0, 0, 0))
            cells.append(f"{gains} / {losses} of {n}" if n else "not in pool")
        print(f"| {name} | " + " | ".join(cells) + " |")


if __name__ == "__main__":
    main()
