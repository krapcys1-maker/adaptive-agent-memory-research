"""Recompute the tables of this folder from per_episode.csv. Standard library only:

    python data/lab/scienceworld-walkthrough-haiku-v1/check.py

Unit: a variation, played once in each condition. The interval resamples variations within each task (paired
bootstrap, 20,000 draws, seed 0), as in the frozen analysis of the run."""
import csv
import random
from collections import Counter, defaultdict
from math import comb
from pathlib import Path

HERE = Path(__file__).resolve().parent


def fail(msg):
    raise SystemExit(f"check failed: {msg}")


def main():
    rows = list(csv.DictReader(open(HERE / "per_episode.csv", encoding="utf-8", newline="")))
    pair = defaultdict(dict)
    for r in rows:
        key = (r["task"], int(r["variation"]))
        if r["condition"] in pair[key]:
            fail(f"two rows for {key} {r['condition']}")
        if r["solved"] != str(int(r["score"] == "100")):
            fail(f"solved must mean score 100: {key}")
        pair[key][r["condition"]] = r
    if len(pair) != 72 or any(set(v) != {"none", "walkthrough"} for v in pair.values()):
        fail("72 variations, each in both conditions")
    by_task = defaultdict(set)
    for key, v in pair.items():
        a, b = v["none"], v["walkthrough"]
        for col in ("task_id", "walkthrough_variation", "walkthrough_actions", "gold_steps"):
            if a[col] != b[col]:
                fail(f"{col} differs between the two conditions of {key}")
        by_task[key[0]].add((a["walkthrough_variation"], a["walkthrough_actions"]))
    if any(len(w) != 1 for w in by_task.values()):
        fail("each task must use one walkthrough for all its variations")

    for cond in ("none", "walkthrough"):
        sel = [r for r in rows if r["condition"] == cond]
        print(f"{cond:12s} solved {sum(int(r['solved']) for r in sel)} of 72, mean score "
              f"{sum(int(r['score']) for r in sel) / 72:.1f}, turns {sum(int(r['turns']) for r in sel)}, "
              f"malformed {sum(int(r['malformed']) for r in sel)}")

    d = {k: int(v["walkthrough"]["solved"]) - int(v["none"]["solved"]) for k, v in pair.items()}
    gained, lost = sum(x == 1 for x in d.values()), sum(x == -1 for x in d.values())
    n = gained + lost
    p = min(1.0, 2 * sum(comb(n, i) for i in range(min(gained, lost) + 1)) / 2 ** n)
    print(f"\nwalkthrough - none: {sum(d.values()) / 72:+.4f}; gained {gained}, lost {lost}, exact two-sided p {p:.4f}")

    by = defaultdict(list)
    for k, x in d.items():
        by[k[0]].append(x)
    rng = random.Random(0)
    draws = []
    for _ in range(20000):
        total = 0
        for xs in by.values():
            total += sum(rng.choice(xs) for _ in xs)
        draws.append(total / 72)
    draws.sort()
    print(f"paired bootstrap within task, 95%: [{draws[499]:+.4f}, {draws[19499]:+.4f}]")

    print("\nby task: solved without -> with, of variations")
    for task in sorted(by):
        sel = [v for k, v in pair.items() if k[0] == task]
        print(f"  {task}: {sum(int(v['none']['solved']) for v in sel)} -> "
              f"{sum(int(v['walkthrough']['solved']) for v in sel)} of {len(sel)}"
              f" (walkthrough from train variation {sel[0]['walkthrough']['walkthrough_variation']})")


if __name__ == "__main__":
    main()
