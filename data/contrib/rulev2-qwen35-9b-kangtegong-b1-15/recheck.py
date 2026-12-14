#!/usr/bin/env python3
"""Recompute the results of this package from records.jsonl. Standard library only, CPU, a few seconds.

    python recheck.py

Prints completeness, solve rates and the paired contrasts with three 95% intervals: plain (Wald), Wald clustered by
floor plan (games in the same simulated room are not independent), and the clustered one widened for the four
registered comparisons (Bonferroni). Every number in README.md comes from this output. Adapted from the recheck.py of
the Qwen3-4B package (rulev2-qwen3-4b-krapcys1-maker-b1-15): the same comparisons, plus the two HARD-mode record sets.
"""
import collections
import json
import math
import os
from statistics import NormalDist

HERE = os.path.dirname(os.path.abspath(__file__))
T_STAR = 20
ARMS = ("none", "placebo", "type_rule", "type_rule_bare", "retrieved_self", "retrieved_task")
REGISTERED = (("retrieved_task", "type_rule"), ("type_rule_bare", "none"), ("retrieved_self", "retrieved_task"),
              ("retrieved_task", "placebo"))
OTHER = (("retrieved_task", "type_rule_bare"), ("type_rule", "none"), ("retrieved_self", "placebo"),
         ("retrieved_self", "none"), ("retrieved_task", "none"), ("placebo", "none"))


def rows(name):
    return [json.loads(x) for x in open(os.path.join(HERE, name), encoding="utf-8")]


def floor_plan(unit):
    return unit.split("/")[1].rsplit("-", 1)[1]


def task_type(unit):
    return unit.split("/")[1].split("-")[0]


def contrast(win, x, y, z):
    """Difference, plain SE and CR1 floor-plan-clustered SE of the paired differences."""
    d = {u: win[x][u] - win[y][u] for u in win[x]}
    n, mean = len(d), sum(d.values()) / len(d)
    se = math.sqrt(sum((v - mean) ** 2 for v in d.values()) / (n - 1) / n)
    g = collections.defaultdict(float)
    for u, v in d.items():
        g[floor_plan(u)] += v - mean
    k = len(g)
    cse = math.sqrt(k / (k - 1) * sum(v * v for v in g.values())) / n
    f = lambda s, q: f"[{mean - q * s:+.3f}, {mean + q * s:+.3f}]"
    v = list(d.values())
    return f"{mean:+.3f} | {f(se, 1.959964)} | {f(cse, 1.959964)} | {f(cse, z)} | {v.count(1)} / {v.count(-1)} | {k}"


def report(recs, title, limit=T_STAR):
    win = {a: {} for a in ARMS}
    for r in recs:
        m = r["metrics"]
        assert r["unit"] not in win[r["arm"]], "duplicate record"
        win[r["arm"]][r["unit"]] = int(m["won"] and m["won_step"] <= limit)
    assert len({frozenset(w) for w in win.values()}) == 1, "arms do not share the same games"
    print(f"\n== {title}: {len(recs)} records, {len(win['none'])} games per arm")
    for a in ARMS:
        print(f"{a}: {sum(win[a].values())}/{len(win[a])} = {sum(win[a].values()) / len(win[a]):.3f}")
    z = NormalDist().inv_cdf(1 - 0.05 / 2 / len(REGISTERED))
    print("comparison | diff | 95% plain | 95% clustered | 95% clustered, adjusted (4) | gains / losses | floor plans")
    for x, y in REGISTERED + OTHER:
        tag = "" if (x, y) in REGISTERED and limit == T_STAR else " (descriptive)"
        print(f"{x} - {y}{tag} | {contrast(win, x, y, z)}")
    return win


def main():
    recs = rows("records.jsonl")
    win = report(recs, "all 15 blocks")
    report(recs, "all 15 blocks, won within 50 steps", limit=50)
    print("\n== answers per step without an action tag, not cut off by the token limit")
    for a in ARMS:
        ms = [r["metrics"] for r in recs if r["arm"] == a]
        print(f"{a}: {sum(m['untagged_not_truncated'] for m in ms) / sum(m['steps'] for m in ms):.3f}")
    print("\n== solved by task type")
    types = collections.Counter(task_type(u) for u in win["none"])
    print("type | games | " + " | ".join(ARMS))
    for t, n in sorted(types.items()):
        print(f"{t} | {n} | " + " | ".join(str(sum(v for u, v in win[a].items() if task_type(u) == t)) for a in ARMS))
    b = rows("build_records.jsonl")
    print(f"\n== stage 1 (self bank): {len(b)} games, won {sum(r['metrics']['won'] for r in b)}, within {T_STAR} steps "
          f"{sum(bool(r['metrics']['won'] and r['metrics']['won_step'] <= T_STAR) for r in b) / len(b):.3f}")
    for name, what in (("hard_block1_records.jsonl", "block 1, arm none"), ("hard_build_records.jsonl", "stage 1")):
        h = rows(name)
        w20 = sum(bool(r["metrics"]["won"] and r["metrics"]["won_step"] <= T_STAR) for r in h)
        inv = sum(r["metrics"]["invalid_actions"] for r in h) / sum(r["metrics"]["steps"] for r in h)
        print(f"== --prompt hard, {what}: {len(h)} games, won {sum(r['metrics']['won'] for r in h)}, within {T_STAR} "
              f"steps {w20} ({w20 / len(h):.3f}); invalid actions per step {inv:.3f}")
    print("== block lengths against retrieved_task, largest relative difference per arm")
    for a in ARMS:
        d = [abs(r["metrics"]["block_length_diff"]) for r in recs
             if r["arm"] == a and r["metrics"].get("block_length_diff") is not None]
        print(f"{a}: {max(d) if d else None}")
    sec = sum(r["metrics"]["seconds"] for r in recs) / len(recs)
    print(f"== mean wall time of one episode with 32 in parallel: {sec / 60:.1f} min")


if __name__ == "__main__":
    main()
