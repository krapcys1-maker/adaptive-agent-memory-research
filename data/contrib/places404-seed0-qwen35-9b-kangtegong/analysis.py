#!/usr/bin/env python3
"""#404 with seed 0 on Qwen3.5-9B: `rule_places` and `places_only` against the #399 run, descriptive only.

    python data/contrib/places404-seed0-qwen35-9b-kangtegong/analysis.py

Run it from the root of a checkout of `main` that has this folder. Standard library only. The plan of #404 decides
with seeds 1 and 2 (#447). It also says: "if the cards are free, I also run the two new arms with seed 0, for a
descriptive comparison with #399 only". This is that run. `none`, `placebo`, `type_rule` and `retrieved_task` come from
the #399 records (data/contrib/rulev2-qwen35-9b-kangtegong-b1-15/), made on the same machine three days earlier with
another start of the same server.

It prints the checks, the games won, the three contrasts of the plan computed on seed 0 alone (with the z of the plan,
but nothing here is a test), the splits by a right list, the sharper check the plan named for seed 0, `take` commands
for the target, and the answer format. Intervals are clustered by floor plan.
"""
import collections
import json
import math
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
HERE = os.path.join(ROOT, "data", "contrib", "places404-seed0-qwen35-9b-kangtegong")
BASE = os.path.join(ROOT, "data", "contrib", "rulev2-qwen35-9b-kangtegong-b1-15", "records.jsonl")
sys.path.insert(0, os.path.join(ROOT, "tools", "alfworld_ladder", "rule_v2", "src"))
import places_agent as P  # noqa: E402
import place_lists as PL  # noqa: E402

ARMS = ("none", "placebo", "type_rule", "retrieved_task", "places_only", "rule_places")
TAKE = re.compile(r"^take\s+([a-z][a-z0-9_-]*)\s+\d+\s+from\s+", re.I)


def read(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def task(unit):
    return unit.split("~", 1)[1]


def won(r, t):
    ws = r["metrics"]["won_step"]
    return ws is not None and ws <= t


def combo(score, weights, units, z):
    """Mean of sum(w * score[arm][game]) with the CR1 interval clustered by floor plan (places_agent.combo, not rounded)."""
    d = {u: sum(w * score[arm][u] for arm, w in weights.items()) for u in units}
    n = len(d)
    mean = sum(d.values()) / n
    g = collections.defaultdict(float)
    for u, v in d.items():
        g[P.floor_plan(u)] += v - mean
    k = len(g)
    se = math.sqrt(k / (k - 1) * sum(v * v for v in g.values())) / n
    return {"n": n, "diff": mean, "ci": [mean - z * se, mean + z * se]}


def fmt(c):
    return f"{c['diff']:+.3f} [{c['ci'][0]:+.3f}, {c['ci'][1]:+.3f}]"


def first_take(r):
    target = P.target_of(task(r["unit"]))
    for i, a in enumerate(r["actions"], 1):
        m = TAKE.match(a or "")
        if m and m.group(1).lower() == target.lower():
            return i
    return None


def main():
    new = read(os.path.join(HERE, "records.jsonl"))
    batch = read(os.path.join(HERE, "batch.jsonl"))
    base = [r for r in read(BASE) if r["arm"] in ARMS]

    print("== Checks")
    keys = [(r["unit"], r["arm"], int(r["seed"])) for r in new]
    print(f"records {len(new)}, distinct {len(set(keys))}, equal to the batch ({len(batch)} jobs): "
          f"{set(keys) == {(j['unit'], j['arm'], int(j['seed'])) for j in batch}}, "
          f"with an error: {sum('error' in r for r in new)}, seeds {sorted({int(r['seed']) for r in new})}")
    for k in ("model", "prompt", "max_steps", "t_star", "temperature", "history_length"):
        print(f"  {k}: this run {sorted({str(r['metrics'][k]) for r in new})}, "
              f"#399 {sorted({str(r['metrics'][k]) for r in base})}")
    lists = P.lists()
    same = sum(r["metrics"]["place_types"] == PL.places(lists, P.target_of(task(r["unit"]))) for r in new)
    print(f"place lists in the records equal data/place_lists.json: {same}/{len(new)}")
    print(f"largest |block length - retrieved_task length| / retrieved_task length: "
          f"{max(abs(r['metrics']['block_length_diff']) for r in new):.4f} (the plan allows 0.03)")
    print(f"#399 records used: {len(base)}, arms {sorted({r['arm'] for r in base})}, "
          f"seeds {sorted({int(r['seed']) for r in base})}")

    win = {T: collections.defaultdict(dict) for T in (20, 50)}
    for r in new + base:
        for T in win:
            win[T][r["arm"]][r["unit"]] = float(won(r, T))
    games = sorted(win[20]["rule_places"])
    assert all(sorted(win[20][a]) == games for a in ARMS)

    print(f"\n== Games won, of {len(games)} (20 steps; 50 steps in brackets)")
    for a in ARMS:
        src = "this run" if a in P.NEW else "#399"
        print(f"  {a:15s} {int(sum(win[20][a].values())):4d} ({int(sum(win[50][a].values())):4d})  {src}")

    print(f"\n== The three contrasts of the plan on seed 0 alone (z = {P.Z3}, as in the plan; descriptive)")
    readings = []
    for i, (name, w) in enumerate(P.TESTS):
        c, c50 = combo(win[20], w, games, P.Z3), combo(win[50], w, games, P.Z3)
        reading = P.sign(c["ci"]) if i < 2 else P.reading_357(c["ci"])
        readings.append(P.sign(c["ci"]))
        print(f"  {name:48s} {fmt(c)}  {reading:12s} at 50 steps {fmt(c50)}")
    print(f"  the outcome table of the plan would read: {P.outcome(readings[0], readings[1])}")
    for x, y in P.DESCRIPTIVE:
        print(f"  {x + ' - ' + y:48s} {fmt(combo(win[20], {x: 1.0, y: -1.0}, games, P.Z))} (95%)")

    with open(P.INITIAL_STATES, encoding="utf-8") as f:
        states = json.load(f)
    right = {u for u in games if set(PL.places(lists, states[task(u)]["target"])) & set(states[task(u)]["holding"])}
    print("\n== By the list (95%): it names a kind of place that holds the object at the start (right), or not, or there "
          "is no list (wrong or missing)")
    for label, gs in (("list right", [u for u in games if u in right]),
                      ("list wrong or missing", [u for u in games if u not in right])):
        for name, w in P.TESTS:
            print(f"  {label}, {name:46s} n {len(gs):3d}  {fmt(combo(win[20], w, gs, P.Z))}")

    wr = {u: v for (u, s), v in P.walkthrough_right(base, states).items() if s == 0}
    print("\n== The sharper check of the plan, seed 0 (95%): rule_places - retrieved_task where only the list or only "
          "the shown walkthroughs point to a right kind of place")
    for label, keep in (("list right, walkthroughs wrong", lambda u: u in right and not wr[u]),
                        ("list wrong or missing, walkthroughs right", lambda u: u not in right and wr[u])):
        gs = [u for u in games if keep(u)]
        c = combo(win[20], {"rule_places": 1.0, "retrieved_task": -1.0}, gs, P.Z)
        g_ = sum(win[20]["rule_places"][u] > win[20]["retrieved_task"][u] for u in gs)
        l_ = sum(win[20]["rule_places"][u] < win[20]["retrieved_task"][u] for u in gs)
        print(f"  {label:42s} n {len(gs):3d}  {fmt(c)}  games gained / lost {g_} / {l_}")

    print("\n== take commands for the target within 20 steps (the game can refuse one)")
    print("  arm | failed | failed, no take command for the target | take command by step 5")
    by = collections.defaultdict(list)
    for r in new + base:
        by[r["arm"]].append(r)
    for a in ARMS:
        rs = by[a]
        failed = [r for r in rs if not won(r, 20)]
        never = sum(1 for r in failed if (first_take(r) or 99) > 20)
        early = sum(1 for r in rs if (first_take(r) or 99) <= 5)
        print(f"  {a} | {len(failed)} | {never} | {early} / {len(rs)} = {early / len(rs):.3f}")

    print("\n== Answer format per step (cut off by the token limit; untagged and not cut off)")
    for a in ARMS:
        ms = [r["metrics"] for r in by[a]]
        steps = sum(m["steps"] for m in ms)
        print(f"  {a} | {sum(m['truncated'] for m in ms) / steps:.3f} | "
              f"{sum(m['untagged_not_truncated'] for m in ms) / steps:.4f}")


if __name__ == "__main__":
    main()
