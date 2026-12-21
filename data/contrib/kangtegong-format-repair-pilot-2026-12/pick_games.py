#!/usr/bin/env python3
"""The 30 games of the #466 repair pilot: from the 300 RULE-V2 games, the five per task type with the lowest sha256 of
the game id, as fixed on #466 before the run. Prints the batch (arm placebo, seed 3) that the run used.

    python data/contrib/kangtegong-format-repair-pilot-2026-12/pick_games.py > batch.jsonl
"""
import collections
import hashlib
import json
import os

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
UNITS = os.path.join(ROOT, "tools", "alfworld_ladder", "rule_v2", "data", "units.json")


def pick() -> list:
    by = collections.defaultdict(list)
    for t in json.load(open(UNITS, encoding="utf-8")):
        by[t.split("/")[1].split("-")[0]].append(t)
    return [t for typ in sorted(by) for t in sorted(by[typ], key=lambda t: hashlib.sha256(t.encode()).hexdigest())[:5]]


if __name__ == "__main__":
    for t in pick():
        print(json.dumps({"unit": f"rv2~{t}", "task": t, "arm": "placebo", "seed": 3}))
