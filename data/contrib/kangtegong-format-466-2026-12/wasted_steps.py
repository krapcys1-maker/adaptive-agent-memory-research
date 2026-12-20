#!/usr/bin/env python3
"""How much of Qwen3-4B's placebo harm could the extra wasted steps explain? (#466, part 1; standard library)

    python data/contrib/kangtegong-format-466-2026-12/wasted_steps.py

A wasted step is an untagged or a cut answer. For each game, w is the placebo episode's wasted steps minus those of the
episode without memory, at least 0. If those steps had only been lost, a win without memory at step s would have come
at s + w and would be lost if s + w > 50. The games lost this way are the most this direct cost can explain. Paired by
game (RULE-V2: by game and seed). Runs with 50 steps and both counters.
"""
import collections
import csv
import json
import os

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
R4B = "data/contrib/rulev2-qwen3-4b-krapcys1-maker"
CSV = [("V5B", "data/lab/autolab-alfworld-ladder-r4-v5b/per_unit.csv"),
       ("V6", "data/lab/autolab-alfworld-ladder-r4-v6/per_unit.csv"),
       ("W2", "data/lab/autolab-alfworld-ladder-r4-v6-w2/per_unit.csv")]
JSONL = [("RULE-V2 seed 0", [f"{R4B}-b1-15/records.jsonl"]),
         ("RULE-V2 seeds 1-2", [f"{R4B}-seeds-1-2/records-s1.jsonl", f"{R4B}-seeds-1-2/records-s2.jsonl"])]


def runs():
    for name, path in CSV:
        yield name, [(r["unit"], r["arm"], int(r["solved"]), int(r["steps"]),
                      int(r["untagged_not_truncated"]) + int(r["truncated"]))
                     for r in csv.DictReader(open(os.path.join(ROOT, path), encoding="utf-8", newline=""))
                     if r["arm"] in ("none", "placebo")]
    for name, files in JSONL:
        out = []
        for f in files:
            for line in open(os.path.join(ROOT, f), encoding="utf-8"):
                r = json.loads(line)
                if r["arm"] in ("none", "placebo"):
                    m = r["metrics"]
                    out.append((f"{r['unit']}|{r['seed']}", r["arm"], int(m["won"]), m["steps"],
                                m["untagged_not_truncated"] + m["truncated"]))
        yield name, out


def main():
    print("| run | games | placebo − none | extra wasted steps per game | games the extra steps could cost | share |")
    print("|---|---:|---:|---:|---:|---:|")
    tot = collections.Counter()
    for name, rows in runs():
        g = collections.defaultdict(dict)
        for unit, arm, won, steps, wasted in rows:
            g[unit][arm] = (won, steps, wasted)
        g = [v for v in g.values() if len(v) == 2]
        n, diff = len(g), sum(v["placebo"][0] - v["none"][0] for v in g)
        extra = [max(0, v["placebo"][2] - v["none"][2]) for v in g]
        cost = sum(1 for v, w in zip(g, extra) if v["none"][0] and v["none"][1] + w > 50)
        tot.update(n=n, diff=diff, cost=cost, extra=sum(extra))
        print(f"| {name} | {n} | {diff / n:+.3f} ({diff:+d} games) | {sum(extra) / n:.2f} | {cost} | {cost / n:.3f} |")
    print(f"| all | {tot['n']} | {tot['diff'] / tot['n']:+.3f} ({tot['diff']:+d} games) | {tot['extra'] / tot['n']:.2f} | "
          f"{tot['cost']} | {tot['cost'] / tot['n']:.3f} |")


if __name__ == "__main__":
    main()
