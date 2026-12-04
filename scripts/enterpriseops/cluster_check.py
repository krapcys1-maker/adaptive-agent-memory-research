"""Reproduce the clustered interval from aggregate counts, without model or gym calls."""

from collections import Counter, defaultdict
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys


def convolve(left, right):
    counts = Counter()
    for (a, n), x in left.items():
        for (b, m), y in right.items():
            counts[a + b, n + m] += x * y
    return counts


def exact_stratified_interval(strata):
    """Enumerate the probability mass of sampling each domain's clusters with replacement."""
    distribution = Counter({(0, 0): 1})
    for groups in strata:
        choices = Counter((item["gains"] - item["losses"], item["n"]) for item in groups)
        for _ in groups:
            distribution = convolve(distribution, choices)
    histogram = Counter()
    for (delta, n), count in distribution.items():
        histogram[Fraction(100 * delta, n)] += count
    values = sorted(histogram.items())
    mass = sum(histogram.values())
    quantiles = []
    for fraction in (Fraction(1, 40), Fraction(39, 40)):
        running = 0
        for value, count in values:
            running += count
            if running >= mass * fraction:
                quantiles.append(float(value))
                break
    return quantiles


def build_cluster_counts(path):
    raw = path.read_bytes()
    by_task = defaultdict(dict)
    for line in raw.splitlines():
        row = json.loads(line)
        if row["error"] is None and type(row["solved"]) is bool:
            block = by_task[row["unit"]]
            if row["arm"] in block:
                raise ValueError("Duplicate arm for one task")
            block[row["arm"]] = row
    complete = [b for b in by_task.values() if set(b) == {"none", "retrieved", "mismatched"}]
    report = {"episode_rows_sha256": hashlib.sha256(raw).hexdigest(),
              "complete_tasks": len(complete), "contrasts": {}}
    for arm, control in (("retrieved", "mismatched"), ("retrieved", "none"), ("mismatched", "none")):
        blocks = defaultdict(lambda: defaultdict(Counter))
        for task in complete:
            a, b = task[arm], task[control]
            if (a["domain"], a["seed_sha256"]) != (b["domain"], b["seed_sha256"]):
                raise ValueError("Paired episodes have different starting states")
            row = blocks[a["domain"]][a["seed_sha256"]]
            delta = int(a["solved"]) - int(b["solved"])
            row.update(n=1, gains=int(delta == 1), losses=int(delta == -1))
        strata = {
            domain: {seed: dict(item) for seed, item in sorted(seeds.items())}
            for domain, seeds in sorted(blocks.items())
        }
        report["contrasts"][f"{arm}_minus_{control}"] = {
            "domain_seed_counts": strata,
            "exact_cluster_ci_pp": exact_stratified_interval(
                [list(seeds.values()) for seeds in strata.values()]
            ),
        }
    return report


if __name__ == "__main__":
    path = Path(sys.argv[1])
    if path.suffix == ".jsonl":
        print(json.dumps(build_cluster_counts(path), indent=2))
    else:
        stored = json.loads(path.read_bytes())
        for name, result in stored["contrasts"].items():
            groups = result["domain_seed_counts"].values()
            observed = exact_stratified_interval([list(seeds.values()) for seeds in groups])
            assert observed == result["exact_cluster_ci_pp"], name
            print(f"{name}: {observed}")
