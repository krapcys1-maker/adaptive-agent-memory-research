#!/usr/bin/env python3
"""Failure tags on the RULE-V2 repeats that kangtegong-failure-tags-2026-12 did not tag: Qwen3.5-9B seed 0 (#399) and
seeds 1 and 2 (#446), and Qwen3-4B seeds 1 and 2 (#403). Standard library only.

    python data/contrib/kangtegong-failure-tags-repeats-2026-12/failure_analysis.py

The functions of data/contrib/kangtegong-failure-tags-2026-12/failure_analysis.py (the merged tagger
tools/alfworld_cpu/failure_tags.py, the windows, the floor-plan-clustered intervals) are loaded from that file and used
unchanged; that package is not edited. Each seed is a separate run of the same 300 games, so it is tagged on its own.
The last table puts the six runs side by side, with Qwen3-4B seed 0 recomputed by the same functions.
"""
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
spec = importlib.util.spec_from_file_location(
    "failure_analysis_384", os.path.join(ROOT, "data", "contrib", "kangtegong-failure-tags-2026-12", "failure_analysis.py"))
FA = importlib.util.module_from_spec(spec)
spec.loader.exec_module(FA)
C = os.path.join(ROOT, "data", "contrib")
RUNS = [("Qwen3-4B seed 0 (in kangtegong-failure-tags-2026-12)", f"{C}/rulev2-qwen3-4b-krapcys1-maker-b1-15/records.jsonl", False),
        ("Qwen3-4B seed 1 (#403)", f"{C}/rulev2-qwen3-4b-krapcys1-maker-seeds-1-2/records-s1.jsonl", True),
        ("Qwen3-4B seed 2 (#403)", f"{C}/rulev2-qwen3-4b-krapcys1-maker-seeds-1-2/records-s2.jsonl", True),
        ("Qwen3.5-9B seed 0 (#399)", f"{C}/rulev2-qwen35-9b-kangtegong-b1-15/records.jsonl", True),
        ("Qwen3.5-9B seed 1 (#446)", f"{C}/rulev2-qwen35-9b-kangtegong-seeds-1-2/records-s1.jsonl", True),
        ("Qwen3.5-9B seed 2 (#446)", f"{C}/rulev2-qwen35-9b-kangtegong-seeds-1-2/records-s2.jsonl", True)]
TAGS = ("fail", "search_exhausted", "skipped_transform", "two_object_bookkeeping")
PAIRS = (("retrieved_task", "type_rule"), ("retrieved_task", "none"), ("type_rule", "none"), ("placebo", "none"))


def report(name, recs):
    print(f"\n######## {name}: {len(recs)} records")
    for w in (20, 50):
        ind, arms = FA.indicators(recs, w)
        FA.table(ind, arms, f"{name}, within {w} steps")
        print(f"\n== {name}, within {w} steps: paired differences in the share of games failing (with the tag), "
              f"clustered 95% interval | games more / fewer")
        for t in TAGS:
            for x, y in PAIRS:
                if ind[t][x] and ind[t][y]:
                    print(f"{t} | {x} - {y} | {FA.contrast(ind[t][x], ind[t][y])}")
        if w == 20:
            FA.by_type(ind, arms, f"{name}, within 20 steps")
            FA.gains(ind, "retrieved_task", "type_rule")


def summary(runs):
    print("\n######## The six runs side by side: retrieved_task - type_rule, clustered 95% interval")
    print("run | window | failed | failed without picking up the target | failed after skipping a transform | "
          "games only retrieved_task won: type_rule episode without a pickup")
    for name, recs in runs:
        for w in (20, 50):
            ind, _ = FA.indicators(recs, w)
            cells = [FA.contrast(ind[t]["retrieved_task"], ind[t]["type_rule"]).split(" | ")[0]
                     for t in ("fail", "search_exhausted", "skipped_transform")]
            won = [u for u in ind["fail"]["retrieved_task"]
                   if not ind["fail"]["retrieved_task"][u] and ind["fail"]["type_rule"][u]]
            print(f"{name.split(' (')[0]} | {w} | " + " | ".join(cells)
                  + f" | {sum(ind['search_exhausted']['type_rule'][u] for u in won)} of {len(won)}")


def main():
    runs = [(name, FA.rows(path)) for name, path, _ in RUNS]
    for (name, recs), (_n, _p, new) in zip(runs, RUNS):
        if new:
            report(name, recs)
    summary(runs)


if __name__ == "__main__":
    main()
