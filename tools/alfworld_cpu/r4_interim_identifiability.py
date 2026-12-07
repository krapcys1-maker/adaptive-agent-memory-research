"""Enumerate interim paired tables consistent with the final margins and recorded label."""

import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

SOURCES = {
    "v5b": {
        "knowledge.jsonl": "bf6a0d41a6b5814cd2afc56cc73f23f334b081911668f1ba3a98ac2fbea73bca",
        "per_unit.csv": "a7466cfd73fcfe0e64c157678d09903d7600d4fda45cccec12e3a0eb21c78471",
    },
    "v6": {
        "knowledge.jsonl": "8f88c6c5402c9c2b3ac08dd229ed701a4cc3f9d887df2760d39c569abf98b65d",
        "per_unit.csv": "ddb5669bf7e824df85e080c8754c424f350a82e5bd1b06a4d7ae4f79cc41fb8f",
    },
}
TARGET = "retrieved_task"
BASE = "placebo"
REPO = Path(__file__).resolve().parents[2]


def paired_tables(totals, n):
    """Yield every feasible (gain, loss) count exactly once."""
    for gains in range(min(n, totals[1]) + 1):
        for losses in range(min(n - gains, totals[-1]) + 1):
            if n - gains - losses <= totals[0]:
                yield gains, losses


def label(gains, losses, n, z, sesoi=0.12):
    delta = gains - losses
    mean = delta / n
    # Population variance of signed paired outcomes, divided by n.
    numerator = (gains + losses) * n - delta**2
    se = math.sqrt(numerator / n**3) if numerator else 1 / n
    lo, hi = mean - z * se, mean + z * se
    if lo >= sesoi:
        return "practical"
    if lo > 0:
        return "positive"
    if hi < 0:
        return "negative"
    if lo > -sesoi and hi < sesoi:
        return "equivalent"
    return "inconclusive"


def final_counts(path):
    arms = {arm: {} for arm in (TARGET, BASE)}
    with path.open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            if row["cycle"] != "1" or row["arm"] not in arms:
                continue
            arm = arms[row["arm"]]
            key = row["unit"], row["seed"]
            if key in arm or row["solved"] not in ("0", "1") or row["error"] != "0":
                raise ValueError(f"Invalid paired record for {key}")
            arm[key] = int(row["solved"])
    if not arms[BASE] or arms[BASE].keys() != arms[TARGET].keys():
        raise ValueError("Incomplete final pairs")
    if len({unit for unit, _ in arms[BASE]}) != len(arms[BASE]):
        raise ValueError("The audit expects one seed per unit")
    return Counter(arms[TARGET][key] - value for key, value in arms[BASE].items())


def summarize_look(totals, record):
    look = record["payload"]
    n, z = look["n"], look["z"]
    recorded = look["states"][TARGET]
    feasible = list(paired_tables(totals, n))
    # Exclude borderline labels that might change when the published z is unrounded.
    matching = [
        (g, l) for g, l in feasible
        if label(g, l, n, z - 0.00005) == recorded == label(g, l, n, z + 0.00005)
    ]
    if not matching:
        raise ValueError(f"No robust matching table for {record['id']}")
    by_effect = sorted(matching, key=lambda pair: (pair[0] - pair[1], pair))
    return {
        "decision": record["id"],
        "n": n,
        "z_printed": z,
        "label": recorded,
        "feasible_tables": len(feasible),
        "robust_matching_tables": len(matching),
        "witnesses": [
            {"gain": g, "loss": l, "ties": n - g - l, "difference_count": g - l}
            for g, l in (by_effect[0], by_effect[-1])
        ],
    }


def audit():
    results = {}
    for version, hashes in SOURCES.items():
        source = REPO / f"data/lab/autolab-alfworld-ladder-r4-{version}"
        for name, expected in hashes.items():
            if hashlib.sha256((source / name).read_bytes()).hexdigest() != expected:
                raise ValueError(f"Input hash does not match for {version}/{name}")
        totals = final_counts(source / "per_unit.csv")
        records = [
            json.loads(line)
            for line in (source / "knowledge.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        interim = [
            summarize_look(totals, record) for record in records
            if record["kind"] == "decision"
            and record["payload"].get("action") == "interim_look"
            and record["payload"]["n"] < sum(totals.values())
            and not record["payload"]["stop"]
        ]
        results[version] = {
            "final_n": sum(totals.values()),
            "final_paired_counts": {str(delta): totals[delta] for delta in (-1, 0, 1)},
            "looks": interim,
        }
    return results


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2))
