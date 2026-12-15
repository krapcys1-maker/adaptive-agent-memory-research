#!/usr/bin/env python3
"""Repeat check against #399: the same model, checkpoint, server flags and 300 games, seed 0.

    python compare_399.py

The report's own repeat check compares with two Qwen3-4B runs, which does not apply to this model (#409). This one
uses the report's functions (wins within 20 steps, the paired interval at 95%, the same "differs" rule) with the
records of #399 instead. Standard library only.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools", "alfworld_ladder", "rule_v2", "src"))
import relevance_analysis as R  # noqa: E402

OLD = os.path.join(REPO, "data", "contrib", "rulev2-qwen35-9b-kangtegong-b1-15", "records.jsonl")


def main():
    new = R.wins(R.rows(os.path.join(HERE, "records.jsonl")), R.T_STAR)
    old = R.wins(R.rows(OLD), R.T_STAR)
    print(f"won within {R.T_STAR} steps, this run against #399 (Qwen3.5-9B, seed 0), paired by game")
    for a in ("placebo", "retrieved_task"):
        c = R.contrast(new[a], old[a], R.Z95)
        changed = (c["gains"] + c["losses"]) / c["n"]
        print(f"{a}: {sum(new[a].values())} against {sum(old[a][t] for t in new[a])} of {c['n']}; "
              f"{c['diff']:+.3f} [{c['ci'][0]:+.3f}, {c['ci'][1]:+.3f}] gains/losses {c['gains']}/{c['losses']}, "
              f"games changed {changed:.3f}; {R.reading(c['ci'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
