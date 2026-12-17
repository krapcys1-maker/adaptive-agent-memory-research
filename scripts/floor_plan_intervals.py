"""Intervals of ALFWORLD-API-HAIKU-HARD-V1 with games grouped by floor plan (issue #343, item 1).

Run from the repository root, standard library only:

    python scripts/floor_plan_intervals.py            # print the table and the bootstrap check
    python scripts/floor_plan_intervals.py --check    # compare the table with the published addendum

The floor plan is the number that ends the game's folder name in per_unit.csv. The clustered standard error is the
usual one for a mean with clusters (CR1): sqrt(G / (G - 1) * sum over plans of (sum of d - mean)^2) / n.
"""
from __future__ import annotations

import csv
import hashlib
import math
import random
import re
import sys
from pathlib import Path
from statistics import NormalDist

ROOT = Path(__file__).resolve().parents[1]
ROWS = ROOT / "data/lab/autolab-alfworld-api-haiku-hard-v1/per_unit.csv"
ROWS_SHA256 = "5e7fd0c9e738f6d797a4806130a2fa426a0e4d891141864547a92c86fdbc4dd9"
ADDENDUM = ROOT / "docs/11-research-laboratory/errata/2026-12-16-alfworld-api-haiku-hard-v1-floor-plans.md"
PAIRS = [("experience_memory", "placebo"), ("retrieved_task", "placebo"), ("mismatched_type", "placebo"),
         ("experience_memory", "none"), ("retrieved_task", "none"), ("mismatched_type", "none"), ("placebo", "none")]
Z95 = NormalDist().inv_cdf(0.975)
Z_LAB = NormalDist().inv_cdf(1 - 0.05 / 3 / 2)  # the package divides 5% by its 3 primary comparisons
DRAWS, SEED = 20000, 20261216


def floor_plan(unit: str) -> str:
    found = re.search(r"-(\d+)/trial_[^/]+$", unit)
    if not found:
        raise ValueError(f"no floor plan in {unit}")
    return found.group(1)


def load(path: Path = ROWS) -> dict[str, dict[str, int]]:
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != ROWS_SHA256:
        raise ValueError(f"{path.name} is not the published file")
    games: dict[str, dict[str, int]] = {}
    for row in csv.DictReader(raw.decode("utf-8").splitlines()):
        arms = games.setdefault(row["unit"], {})
        if row["arm"] in arms:
            raise ValueError(f"duplicate row: {row['unit']} {row['arm']}")
        arms[row["arm"]] = int(row["solved"])
    names = {arm for pair in PAIRS for arm in pair}
    if len(games) != 300 or any(set(arms) != names for arms in games.values()):
        raise ValueError("expected 300 games with all five arms")
    return games


def compare(diffs: list[int], plans: list[str]) -> dict[str, float]:
    """Mean difference with its standard error, games as independent (unit) and grouped by floor plan (plan)."""
    n = len(diffs)
    mean = sum(diffs) / n
    unit = math.sqrt(sum((d - mean) ** 2 for d in diffs)) / n
    sums: dict[str, float] = {}
    for d, plan in zip(diffs, plans):
        sums[plan] = sums.get(plan, 0.0) + d - mean
    groups = len(sums)
    if groups < 2:
        raise ValueError("at least two floor plans are needed")
    plan = math.sqrt(groups / (groups - 1) * sum(s * s for s in sums.values())) / n
    return dict(mean=mean, unit=unit, plan=plan)


def bootstrap(diffs: list[int], plans: list[str], draws: int = DRAWS, seed: int = SEED) -> list[float]:
    """Sorted means of samples that draw whole floor plans with replacement."""
    groups: dict[str, list[int]] = {}
    for d, plan in zip(diffs, plans):
        groups.setdefault(plan, []).append(d)
    pairs = [(sum(g), len(g)) for _, g in sorted(groups.items())]
    rng = random.Random(seed)
    means = []
    for _ in range(draws):
        picked = [pairs[rng.randrange(len(pairs))] for _ in pairs]
        means.append(sum(s for s, _ in picked) / sum(c for _, c in picked))
    return sorted(means)


def percentile(values: list[float], q: float) -> float:
    at = q * (len(values) - 1)
    low = int(at)
    high = min(low + 1, len(values) - 1)
    return values[low] + (values[high] - values[low]) * (at - low)


def results() -> tuple[int, list[tuple[str, str, list[int], dict[str, float]]], list[str]]:
    games = load()
    units = sorted(games)
    plans = [floor_plan(u) for u in units]
    out = []
    for a, b in PAIRS:
        diffs = [games[u][a] - games[u][b] for u in units]
        out.append((a, b, diffs, compare(diffs, plans)))
    return len(set(plans)), out, plans


def points(x: float) -> str:
    return f"{100 * x:+.1f}".replace("-", "−")


def interval(mean: float, half: float) -> str:
    return f"[{points(mean - half)}, {points(mean + half)}]"


HEADER = ["| Comparison | Difference | 95%, games as independent | 95%, grouped by floor plan | Change in width "
          "| 98.3%, grouped by floor plan |", "|---|---:|---|---|---:|---|"]


def table(out) -> str:
    lines = list(HEADER)
    for a, b, _, r in out:
        change = f"{100 * (r['plan'] / r['unit'] - 1):+.0f}%".replace("-", "−")
        lines.append(f"| `{a}` − `{b}` | {points(r['mean'])} | {interval(r['mean'], Z95 * r['unit'])} | "
                     f"{interval(r['mean'], Z95 * r['plan'])} | {change} | {interval(r['mean'], Z_LAB * r['plan'])} |")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    count, out, plans = results()
    current = table(out)
    if argv == ["--check"]:
        text = ADDENDUM.read_text(encoding="utf-8")
        published = [block for block in text.split("\n\n") if block.startswith("|")]
        same = published == [current]
        print("the addendum matches per_unit.csv" if same else "the addendum differs, expected:\n" + current)
        return 0 if same else 1
    if argv:
        print(__doc__)
        return 2
    sizes = sorted(plans.count(p) for p in set(plans))
    print(f"{len(plans)} games, {count} floor plans, {sizes[0]} to {sizes[-1]} games per plan")
    print(current)
    print(f"Bootstrap over floor plans, {DRAWS} draws, seed {SEED}: 95% | 98.3%")
    for a, b, diffs, _ in out:
        means = bootstrap(diffs, plans)
        ends = [(percentile(means, p), percentile(means, 1 - p)) for p in (0.025, 0.05 / 3 / 2)]
        print(f"{a} − {b}: " + " | ".join(f"[{points(lo)}, {points(hi)}]" for lo, hi in ends))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main(sys.argv[1:]))
