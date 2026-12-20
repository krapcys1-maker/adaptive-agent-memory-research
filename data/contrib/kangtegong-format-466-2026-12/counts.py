#!/usr/bin/env python3
"""Answers without an action tag, cut answers and refused commands per condition, per episode and per step, in the
public per-episode files of the Qwen ALFWorld runs (#466, part 1). Standard library only.

    python data/contrib/kangtegong-format-466-2026-12/counts.py

Untagged: an answer without an action tag that was not cut (`untagged_not_truncated`). Cut: an answer stopped at the
token limit (`truncated`). Refused: an answer the runner did not play, because it had no readable command or a command
outside the admissible list (`invalid_actions`). It includes the untagged answers and the cut answers without a
complete admissible command; a cut answer that already had one is played and not refused. The 285-game runs have no
untagged counter, and #409 stops at 20 steps and has no arm without memory.
"""
import collections
import csv
import json
import os

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
LAB, CONTRIB = "data/lab", "data/contrib"
R4B = f"{CONTRIB}/rulev2-qwen3-4b-krapcys1-maker"
R9B = f"{CONTRIB}/rulev2-qwen35-9b-kangtegong"
RUNS = [  # (name, steps, [files]); a .jsonl file is a RULE-V2 records file
    ("V5B, Qwen3-4B", 50, [f"{LAB}/autolab-alfworld-ladder-r4-v5b/per_unit.csv"]),
    ("V6, Qwen3-4B", 50, [f"{LAB}/autolab-alfworld-ladder-r4-v6/per_unit.csv"]),
    ("W2, Qwen3-4B", 50, [f"{LAB}/autolab-alfworld-ladder-r4-v6-w2/per_unit.csv"]),
    ("#409, Qwen3-4B", 20, [f"{LAB}/alfworld-relevance-v1/per_unit.csv"]),
    ("285 games, Qwen3-4B", 50, [f"{LAB}/alfworld-confirm-285-qwen3-4b/per_episode.csv"]),
    ("285 games, Qwen3.5-9B", 50, [f"{LAB}/alfworld-confirm-285-qwen35-9b/per_episode.csv"]),
    ("RULE-V2, Qwen3-4B, seeds 0-2", 50, [f"{R4B}-b1-15/records.jsonl", f"{R4B}-seeds-1-2/records-s1.jsonl",
                                          f"{R4B}-seeds-1-2/records-s2.jsonl"]),
    ("RULE-V2, Qwen3.5-9B, seeds 0-2", 50, [f"{R9B}-b1-15/records.jsonl", f"{R9B}-seeds-1-2/records-s1.jsonl",
                                            f"{R9B}-seeds-1-2/records-s2.jsonl"]),
]
ORDER = ("none", "placebo", "retrieved_task", "experience_memory", "mismatched_type", "random_other_type",
         "random_same_type", "retrieved_self", "type_rule", "type_rule_bare", "retrieved_steps", "retrieved_plan")


def rows(path):
    """(arm, steps, untagged or None, cut, refused) per episode."""
    p = os.path.join(ROOT, path)
    if path.endswith(".jsonl"):
        for line in open(p, encoding="utf-8"):
            r = json.loads(line)
            m = r["metrics"]
            yield r["arm"], m["steps"], m["untagged_not_truncated"], m["truncated"], m["invalid_actions"]
    else:
        for r in csv.DictReader(open(p, encoding="utf-8", newline="")):
            u = r.get("untagged_not_truncated")
            yield (r["arm"], float(r["steps"]), None if u is None else float(u), float(r["truncated"]),
                   float(r["invalid_actions"]))


def both(x, n, steps):
    return "–" if x is None else f"{x / n:.2f} / {x / steps:.3f}"


def main():
    print("| run | steps | condition | episodes | steps per episode | untagged: per episode / per step | "
          "cut: per episode / per step | refused: per episode / per step |")
    print("|---|---:|---|---:|---:|---:|---:|---:|")
    for name, limit, files in RUNS:
        t = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0])
        for f in files:
            for arm, steps, u, cut, ref in rows(f):
                c = t[arm]
                c[0] += 1
                c[1] += steps
                c[2] = None if u is None or c[2] is None else c[2] + u
                c[3] += cut
                c[4] += ref
        for arm in sorted(t, key=ORDER.index):
            n, steps, u, cut, ref = t[arm]
            print(f"| {name} | {limit} | {arm} | {n:,} | {steps / n:.1f} | {both(u, n, steps)} | {both(cut, n, steps)} | "
                  f"{both(ref, n, steps)} |")


if __name__ == "__main__":
    main()
