#!/usr/bin/env python3
"""Analysis of the #404 run, "rule plus typical places", on Qwen3.5-9B with seeds 1 and 2.

    python data/contrib/places404-qwen35-9b-kangtegong/analysis.py

Run it from the root of a checkout that has this folder, the #403 package next to it
(`rulev2-qwen35-9b-kangtegong-seeds-1-2`) and the #404 runner `tools/alfworld_ladder/rule_v2/src/places_agent.py`.
Standard library only. It prints:

1. checks of the records;
2. the decision rule of the plan in #404, from `summarize` of the merged runner (the function behind
   `places_agent.py summary`), and whether it equals `summary.json`;
3. the same tests without the two games in which the environment reports a win that the task did not reach
   (`odd_win_game` in data/lab/alfworld-short-v1/per_unit.csv), as asked in #404;
4. descriptive numbers that the plan lists: each seed alone, task types, 50 steps, the failure tags of #333,
   failed games that never took the target, the share that took it within 5 steps, the drift check and the answer
   format.

The `type_rule`, `retrieved_task`, `placebo` and `none` arms come from the #403 records of the same model and server.
Descriptive intervals are 95% and clustered by floor plan; they are not adjusted for the number of comparisons.
"""
import collections
import csv
import importlib.util
import json
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
HERE = os.path.join(ROOT, "data", "contrib", "places404-qwen35-9b-kangtegong")
BASE = os.path.join(ROOT, "data", "contrib", "rulev2-qwen35-9b-kangtegong-seeds-1-2")
ODD = os.path.join(ROOT, "data", "lab", "alfworld-short-v1", "per_unit.csv")
sys.path.insert(0, os.path.join(ROOT, "tools", "alfworld_ladder", "rule_v2", "src"))
import places_agent as P  # noqa: E402
import place_lists as PL  # noqa: E402

SEEDS = P.SEEDS
ARMS = ("none", "placebo", "type_rule", "retrieved_task", "places_only", "rule_places")
TAKE = re.compile(r"^take\s+([a-z][a-z0-9_-]*)\s+\d+\s+from\s+", re.I)


def load_tagger():
    spec = importlib.util.spec_from_file_location("failure_tags",
                                                  os.path.join(ROOT, "tools", "alfworld_cpu", "failure_tags.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.tag_failure


TAG_FAILURE = load_tagger()
TAGS = ("format", "skipped_transform", "desklamp_procedure", "search_exhausted", "two_object_bookkeeping", "loop")


def read(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def task(unit):
    return unit.split("~", 1)[1]


def task_type(unit):
    return task(unit).split("/")[1].split("-")[0]


def goal_of(r):
    found = re.search(r"goal:\s*(.*?)\s*\|", r["evidence"])
    if not found:
        raise ValueError(f"no goal in the evidence of {r['unit']}")
    return found.group(1)


def won(r, t):
    ws = r["metrics"]["won_step"]
    return ws is not None and ws <= t


def fmt(c):
    return f"{c['diff']:+.3f} [{c['ci'][0]:+.3f}, {c['ci'][1]:+.3f}]"


def first_take(r):
    """Step (1-based) of the first `take` of the task's object type, or None."""
    target = P.target_of(task(r["unit"]))
    for i, a in enumerate(r["actions"], 1):
        m = TAKE.match(a or "")
        if m and m.group(1).lower() == target.lower():
            return i
    return None


def main():
    main_recs = read(os.path.join(HERE, "records.jsonl"))
    base_recs = read(os.path.join(BASE, "records-s1.jsonl")) + read(os.path.join(BASE, "records-s2.jsonl"))
    batch = read(os.path.join(HERE, "batch.jsonl"))

    print("== Checks")
    keys = [(r["unit"], r["arm"], int(r["seed"])) for r in main_recs]
    bkeys = {(j["unit"], j["arm"], int(j["seed"])) for j in batch}
    print(f"records {len(main_recs)}, distinct {len(set(keys))}, equal to the batch ({len(batch)} jobs): "
          f"{set(keys) == bkeys}, with an error: {sum('error' in r for r in main_recs)}")
    for k in ("model", "prompt", "max_steps", "t_star", "temperature", "history_length"):
        print(f"  {k}: {sorted({str(r['metrics'][k]) for r in main_recs})}")
    new = [r for r in main_recs if r["arm"] in P.NEW]
    lists = P.lists()
    same = sum(r["metrics"]["place_types"] == PL.places(lists, P.target_of(task(r["unit"]))) for r in new)
    print(f"place lists in the records equal data/place_lists.json: {same}/{len(new)}")
    print(f"games without a list (no sentence shown): "
          f"{len({r['unit'] for r in new if not r['metrics']['place_types']})}")
    print(f"largest |block length - retrieved_task length| / retrieved_task length: "
          f"{max(abs(r['metrics']['block_length_diff']) for r in main_recs):.4f} (the plan allows 0.03)")
    print(f"base records (#403, seeds 1 and 2): {len(base_recs)}, arms {sorted({r['arm'] for r in base_recs})}")

    s = P.summarize(main_recs, base_recs)
    with open(os.path.join(HERE, "summary.json"), encoding="utf-8") as f:
        print(f"summarize(...) equals summary.json: {s == json.load(f)}")

    # wins per arm, game and seed: the two new arms from this run, the rest from #403
    win = {T: collections.defaultdict(dict) for T in (20, 50)}
    for src, recs in (("main", main_recs), ("base", base_recs)):
        for r in recs:
            if (src == "main") != (r["arm"] in P.NEW):
                continue
            for T in win:
                win[T][r["arm"]][(r["unit"], int(r["seed"]))] = won(r, T)
    games = sorted({u for u, _ in win[20]["rule_places"]})

    print(f"\n== Games won, out of {len(games)} games x {len(SEEDS)} seeds (20 steps; 50 steps in brackets)")
    for a in ARMS:
        n20 = sum(win[20][a][(u, s_)] for u in games for s_ in SEEDS)
        n50 = sum(win[50][a][(u, s_)] for u in games for s_ in SEEDS)
        per = " / ".join(str(sum(win[20][a][(u, s_)] for u in games)) for s_ in SEEDS)
        print(f"  {a:15s} {n20:4d} ({n50:4d})   per seed {per}")

    print(f"\n== Decision rule of #404 (seeds averaged within each game; z = {P.Z3}, clustered by floor plan)")
    for name, c in s["tests"].items():
        print(f"  {name:48s} {fmt(c)}  {c['reading']:12s} at 50 steps {fmt(c['at_50'])}")
    print(f"  outcome: {s['outcome']}")

    odd = sorted({row["game"] for row in csv.DictReader(open(ODD, encoding="utf-8")) if row["odd_win_game"] == "1"})
    keep = [u for u in games if task(u) not in odd]
    s2 = P.summarize([r for r in main_recs if task(r["unit"]) not in odd],
                     [r for r in base_recs if task(r["unit"]) not in odd])
    print(f"\n== The same without the {len(games) - len(keep)} games marked odd_win_game ({len(keep)} games)")
    for g in odd:
        print(f"  left out: {g}")
    for name, c in s2["tests"].items():
        print(f"  {name:48s} {fmt(c)}  {c['reading']}")
    print(f"  outcome: {s2['outcome']}")

    print("\n== Descriptive contrasts (95%)")
    for name, c in s["descriptive"].items():
        print(f"  {name:48s} {fmt(c)}")

    print("\n== Splits (95%)")
    for name, c in s["splits"].items():
        if "seed" in name:
            print(f"  {name:70s} n {c['n']:3d}  {fmt(c)}")
        else:
            for t, cc in c.items():
                print(f"  {name}, {t:46s} n {cc['n']:3d}  {fmt(cc)}")

    print("\n== Each seed alone (95%)")
    for s_ in SEEDS:
        one = {a: {u: float(win[20][a][(u, s_)]) for u in games} for a in ARMS}
        for name, w in P.TESTS:
            print(f"  seed {s_}: {name:48s} {fmt(P.combo(one, w, games, P.Z))}")

    print("\n== Task types: share of games won (mean of the two seeds), and rule_places - type_rule (95%)")
    score = {a: {u: sum(win[20][a][(u, s_)] for s_ in SEEDS) / len(SEEDS) for u in games} for a in ARMS}
    by_type = collections.defaultdict(list)
    for u in games:
        by_type[task_type(u)].append(u)
    print(f"  {'type':32s} {'n':>3s} " + " ".join(f"{a[:11]:>11s}" for a in ARMS) + "  rule_places - type_rule")
    for t, us in sorted(by_type.items()):
        rates = " ".join(f"{sum(score[a][u] for u in us) / len(us):11.3f}" for a in ARMS)
        c = P.combo(score, {"rule_places": 1.0, "type_rule": -1.0}, us, P.Z)
        print(f"  {t:32s} {len(us):3d} {rates}  {fmt(c)}")

    print("\n== Failure tags of #333 within 20 steps (tools/alfworld_cpu/failure_tags.py), per game and seed")
    print(f"  {'arm':15s} {'failed':>6s} " + " ".join(f"{t[:14]:>14s}" for t in TAGS)
          + "  failed, never took the target   took the target by step 5")
    recs_by_arm = collections.defaultdict(list)
    for src, recs in (("main", main_recs), ("base", base_recs)):
        for r in recs:
            if (src == "main") == (r["arm"] in P.NEW):
                recs_by_arm[r["arm"]].append(r)
    for a in ARMS:
        rs = recs_by_arm[a]
        failed = [r for r in rs if not won(r, 20)]
        tags = collections.Counter(t for r in failed
                                   for t in TAG_FAILURE(goal_of(r), r["actions"][:20], None, step_limit=20))
        never = sum(1 for r in failed if (first_take(r) or 99) > 20)
        early = sum(1 for r in rs if (first_take(r) or 99) <= 5)
        print(f"  {a:15s} {len(failed):6d} " + " ".join(f"{tags[t]:14d}" for t in TAGS)
              + f"  {never:30d}   {early:4d} / {len(rs)} = {early / len(rs):.3f}")

    d = s["drift"]
    print(f"\n== Drift check: type_rule on blocks {P.DRIFT_BLOCKS[0]} and {P.DRIFT_BLOCKS[1]}, seeds 1 and 2 "
          f"({d['episodes']} episodes, {d['games']} games)")
    print(f"  this batch {d['this_batch']:.4f}, #403 batch {d['base_batch']:.4f}, difference {d['diff']:+.4f}; "
          f"games that changed {d['changed_games']}, game-seed pairs that changed {d['changed_game_seed_pairs']}")

    print("\n== Answer format per step")
    for a, f_ in sorted(s["format"].items()):
        print(f"  {a:15s} cut off {f_['truncated_per_step']:.4f}, untagged and not cut off "
              f"{f_['untagged_not_truncated_per_step']:.4f}, largest |length diff| {f_['block_length_diff_max_abs']:.4f}")


if __name__ == "__main__":
    main()
