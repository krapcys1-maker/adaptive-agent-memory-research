#!/usr/bin/env python3
"""How often the format repair of #466 fails, on the pilot's records (standard library).

    python data/contrib/kangtegong-format-repair-pilot-2026-12/analysis.py

The rule fixed on #466 before the run: if answers without an action tag that were not cut off stay at or below 0.012
per step after repair (the rate without memory in RULE-V2's three seeds on Qwen3-4B), the repair stays as it is.
The pilot says nothing about format or memory: one arm (`placebo`), 30 games, seed 3. For comparison it prints the same
counts of RULE-V2's `placebo` arm on Qwen3-4B, seeds 0 to 2, which ran without repair.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
LIMIT = 0.012
R4B = "data/contrib/rulev2-qwen3-4b-krapcys1-maker"
EARLIER = [f"{R4B}-b1-15/records.jsonl", f"{R4B}-seeds-1-2/records-s1.jsonl", f"{R4B}-seeds-1-2/records-s2.jsonl"]


def rows(path):
    return [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]


def main():
    recs = rows(os.path.join(HERE, "records.jsonl"))
    assert len(recs) == 30 and {r["arm"] for r in recs} == {"placebo"} and {r["seed"] for r in recs} == {3}
    m = [r["metrics"] for r in recs]
    assert {x["format_repair"] for x in m} == {2}
    steps = sum(x["steps"] for x in m)
    before = sum(x["untagged_before_repair"] for x in m)
    after = sum(x["untagged_not_truncated"] for x in m)
    calls = sum(x["repair_calls"] for x in m)
    repaired = sum(x["repaired_steps"] for x in m)
    print(f"episodes: {len(recs)}, steps: {steps}, model calls for repair: {calls} ({calls / steps:.3f} per step)")
    print(f"answers without a tag, not cut off: {before} before repair ({before / steps:.3f} per step), "
          f"{after} after repair ({after / steps:.3f} per step)")
    print(f"steps that needed a repair: {before}; repaired with a tag: {repaired}; "
          f"not repaired: {before - repaired} ({(before - repaired) / max(1, before):.1%} of them)")
    print(f"after repair {after / steps:.3f} per step, limit {LIMIT}: "
          f"{'the repair stays as it is' if after / steps <= LIMIT else 'change the number of attempts and run the pilot again'}")
    print(f"described only: won within 20 steps {sum(r['solved'] for r in recs)} of 30, "
          f"within 50 steps {sum(bool(x['won']) for x in m)} of 30")
    old = [r["metrics"] for p in EARLIER for r in rows(os.path.join(ROOT, p)) if r["arm"] == "placebo"]
    s = sum(x["steps"] for x in old)
    u = sum(x["untagged_not_truncated"] for x in old)
    print(f"for comparison, RULE-V2 placebo on Qwen3-4B, seeds 0-2, no repair: {len(old)} episodes, "
          f"{u / s:.3f} answers without a tag per step")


if __name__ == "__main__":
    main()
