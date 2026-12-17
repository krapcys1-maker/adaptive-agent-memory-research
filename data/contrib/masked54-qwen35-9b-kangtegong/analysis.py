#!/usr/bin/env python3
"""The small test proposed in the review of PR #446: `loc_masked` with seeds 1 and 2 on the 54 games whose place label
differs between the two seeds of #403, on Qwen3.5-9B.

    python data/contrib/masked54-qwen35-9b-kangtegong/analysis.py

Run it from the root of a checkout that has this folder and the #403 package next to it
(`rulev2-qwen35-9b-kangtegong-seeds-1-2`). Standard library only.

The rule was fixed in the review before the run: with the place visible (`retrieved_task` in #403), the first move goes
to a right kind of place in 31 of the 54 games in the seed whose walkthroughs point to a right place, and in 13 in the
other seed. If the named place steers the first move, this gap of 18 falls to 5 or less when the place is hidden. If it
stays at 12 or more, something else in the walkthroughs does it. Between 6 and 11 it is open.

"First move" is the first `go to` of the episode. It goes to a right kind of place if a receptacle of that type holds
an object of the target type at the start of the game (tools/alfworld_ladder/rule_v2/data/stale_initial_states.json).
"""
import collections
import csv
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
HERE = os.path.join(ROOT, "data", "contrib", "masked54-qwen35-9b-kangtegong")
BASE = os.path.join(ROOT, "data", "contrib", "rulev2-qwen35-9b-kangtegong-seeds-1-2")
RV2 = os.path.join(ROOT, "tools", "alfworld_ladder", "rule_v2")
sys.path.insert(0, os.path.join(RV2, "src"))
import stale_blocks as S  # noqa: E402

SEEDS = (1, 2)
ARMS = ("none", "placebo", "type_rule", "retrieved_task", "loc_masked")


def read(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def game(unit):
    return unit.split("~", 1)[1]


def labels(path):
    """game -> True if a walkthrough shown in that seed takes its object from a kind of place that holds the target."""
    hit = collections.defaultdict(int)
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            hit[game(r["unit"])] += int(r["P_holds_target"])
    return {g: h > 0 for g, h in hit.items()}


def first_go(r):
    for a in r["actions"]:
        if a and a.startswith("go to "):
            return a[len("go to "):]
    return None


def won(r, limit=20):
    ws = r["metrics"]["won_step"]
    return ws is not None and ws <= limit


def reading(gap):
    if gap <= 5:
        return "the named place steers the first move"
    if gap >= 12:
        return "something else in the walkthroughs does it"
    return "open"


def main():
    with open(os.path.join(RV2, "data", "stale_initial_states.json"), encoding="utf-8") as f:
        states = json.load(f)
    right = {s: labels(os.path.join(BASE, f"place_table_s{s}.csv")) for s in SEEDS}
    games = sorted(g for g in right[1] if right[1][g] != right[2][g])
    yes = {g: 1 if right[1][g] else 2 for g in games}     # the seed whose walkthroughs point to a right place
    recs = {}
    for s in SEEDS:
        for r in read(os.path.join(BASE, f"records-s{s}.jsonl")):
            recs[(game(r["unit"]), r["arm"], s)] = r
    new = read(os.path.join(HERE, "records.jsonl"))
    batch = read(os.path.join(HERE, "batch.jsonl"))
    for r in new:
        recs[(game(r["unit"]), r["arm"], int(r["seed"]))] = r

    print("== Checks")
    keys = [(r["unit"], r["arm"], int(r["seed"])) for r in new]
    print(f"records {len(new)}, distinct {len(set(keys))}, equal to the batch ({len(batch)} jobs): "
          f"{set(keys) == {(j['unit'], j['arm'], int(j['seed'])) for j in batch}}, "
          f"with an error: {sum('error' in r for r in new)}")
    print(f"games whose place label differs between seeds 1 and 2 in the #403 tables: {len(games)}; "
          f"the batch has exactly these games: {sorted({game(j['unit']) for j in batch}) == games}")
    for k in ("model", "prompt", "max_steps", "t_star", "temperature"):
        print(f"  {k}: {sorted({str(r['metrics'][k]) for r in new})}")
    same = sum(r["memory_sources"] == recs[(game(r["unit"]), "retrieved_task", int(r["seed"]))]["memory_sources"]
               for r in new)
    print(f"loc_masked shows the walkthroughs that retrieved_task showed in the same game and seed: {same}/{len(new)}")
    print(f"largest |block length - retrieved_task length| / retrieved_task length: "
          f"{max(abs(r['metrics']['block_length_diff']) for r in new):.4f} (tolerance 0.03)")

    def right_first(g, arm, s):
        place = first_go(recs[(g, arm, s)])
        return place is not None and bool(S.holds_target(states[g], S.rtype(place)))

    print(f"\n== The rule fixed in the review of #446: first move to a right kind of place, games of {len(games)}")
    print("arm | seed with a right place | other seed | gap | reading")
    for a in ARMS:
        r_ = sum(right_first(g, a, yes[g]) for g in games)
        o_ = sum(right_first(g, a, 3 - yes[g]) for g in games)
        tag = " (this run)" if a == "loc_masked" else " (#403)"
        print(f"{a}{tag} | {r_} | {o_} | {r_ - o_:+d}" + (f" | {reading(r_ - o_)}" if a == "loc_masked" else ""))

    print(f"\n== Descriptive: games won within 20 steps (50 in brackets), of {len(games)}")
    print("arm | seed with a right place | other seed")
    for a in ARMS:
        print(f"{a} | {sum(won(recs[(g, a, yes[g])]) for g in games)} "
              f"({sum(won(recs[(g, a, yes[g])], 50) for g in games)}) | "
              f"{sum(won(recs[(g, a, 3 - yes[g])]) for g in games)} "
              f"({sum(won(recs[(g, a, 3 - yes[g])], 50) for g in games)})")
    print("\n== Descriptive: the first move goes to a right kind of place in both seeds, in one, or in neither")
    print("arm | both | only the seed with a right place | only the other seed | neither")
    for a in ("retrieved_task", "loc_masked"):
        c = collections.Counter((right_first(g, a, yes[g]), right_first(g, a, 3 - yes[g])) for g in games)
        print(f"{a} | {c[(True, True)]} | {c[(True, False)]} | {c[(False, True)]} | {c[(False, False)]}")
    print(f"\n== Descriptive: answers per step on these {len(games)} games, both seeds (cut off by the token limit; "
          "untagged and not cut off)")
    for a in ARMS:
        ms = [recs[(g, a, s)]["metrics"] for g in games for s in SEEDS]
        steps = sum(m["steps"] for m in ms)
        print(f"{a} | {sum(m['truncated'] for m in ms) / steps:.3f} | "
              f"{sum(m['untagged_not_truncated'] for m in ms) / steps:.4f}")


if __name__ == "__main__":
    main()
