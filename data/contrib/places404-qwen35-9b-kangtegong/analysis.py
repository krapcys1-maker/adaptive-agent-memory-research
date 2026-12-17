#!/usr/bin/env python3
"""Analysis of the #404 run, "rule plus typical places", on Qwen3.5-9B with seeds 1 and 2.

    python data/contrib/places404-qwen35-9b-kangtegong/analysis.py

Run it from the root of a checkout that has this folder, the #403 package next to it
(`rulev2-qwen35-9b-kangtegong-seeds-1-2`) and the #404 runner `tools/alfworld_ladder/rule_v2/src/places_agent.py`.
Standard library only. It prints:

1. checks of the records;
2. the decision rule of the plan in #404: `summarize` of the merged runner (the function behind
   `places_agent.py summary`) is checked against `summary.json`, and the numbers are printed from the same formula
   before its rounding to 4 decimals, so that each is rounded once;
3. the same tests without the two games in which the environment reports a win that the task did not reach
   (`odd_win_game` in data/lab/alfworld-short-v1/per_unit.csv), as asked in #404, and without all six games with a
   win that ends on `clean`, `cool` or `heat` (found in the review of #447);
4. descriptive numbers that the plan lists: each seed alone, task types, 50 steps, the failure tags of #333,
   failed games with no `take` command for the target, the share with one within 5 steps, the drift check with its
   interval, and the answer format.

The `type_rule`, `retrieved_task`, `placebo` and `none` arms come from the #403 records of the same model and server.
Descriptive intervals are 95% and clustered by floor plan; they are not adjusted for the number of comparisons.
"""
import collections
import csv
import importlib.util
import json
import math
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


def combo(score, weights, units, z, cluster=None):
    """places_agent.combo without its rounding to 4 decimals, so that every printed number is rounded once."""
    cluster = cluster or P.floor_plan
    d = {u: sum(w * score[arm][u] for arm, w in weights.items()) for u in units}
    n = len(d)
    mean = sum(d.values()) / n
    g = collections.defaultdict(float)
    for u, v in d.items():
        g[cluster(u)] += v - mean
    k = len(g)
    se = math.sqrt(k / (k - 1) * sum(v * v for v in g.values())) / n
    return {"n": n, "clusters": k, "diff": mean, "se": se, "ci": [mean - z * se, mean + z * se]}


def same4(c, rounded):
    return round(c["diff"], 4) == rounded["diff"] and [round(x, 4) for x in c["ci"]] == rounded["ci"]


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
    score = {T: {a: {u: sum(win[T][a][(u, s_)] for s_ in SEEDS) / len(SEEDS) for u in games} for a in ARMS}
             for T in win}

    def tests(gs):
        out, readings = {}, []
        for i, (name, w) in enumerate(P.TESTS):
            c = combo(score[20], w, gs, P.Z3)
            c["reading"] = P.sign(c["ci"]) if i < 2 else P.reading_357(c["ci"])
            c["at_50"] = combo(score[50], w, gs, P.Z3)
            readings.append(P.sign(c["ci"]))
            out[name] = c
        return out, P.outcome(readings[0], readings[1])

    print(f"\n== Games won, out of {len(games)} games x {len(SEEDS)} seeds (20 steps; 50 steps in brackets)")
    for a in ARMS:
        n20 = sum(win[20][a][(u, s_)] for u in games for s_ in SEEDS)
        n50 = sum(win[50][a][(u, s_)] for u in games for s_ in SEEDS)
        per = " / ".join(str(sum(win[20][a][(u, s_)] for u in games)) for s_ in SEEDS)
        print(f"  {a:15s} {n20:4d} ({n50:4d})   per seed {per}")

    t_all, outcome = tests(games)
    print(f"\n== Decision rule of #404 (seeds averaged within each game; z = {P.Z3}, clustered by floor plan)")
    for name, c in t_all.items():
        print(f"  {name:48s} {fmt(c)}  {c['reading']:12s} at 50 steps {fmt(c['at_50'])}")
    print(f"  outcome: {outcome}")
    agree = outcome == s["outcome"] and all(
        same4(c, s["tests"][k]) and same4(c["at_50"], s["tests"][k]["at_50"]) and c["reading"] == s["tests"][k]["reading"]
        for k, c in t_all.items())
    print(f"  these numbers are summarize's before its rounding to 4 decimals (rounded, they are equal): {agree}")

    odd2 = sorted({row["game"] for row in csv.DictReader(open(ODD, encoding="utf-8")) if row["odd_win_game"] == "1"})
    odd_wins = collections.Counter(r["unit"] for src, recs in (("main", main_recs), ("base", base_recs)) for r in recs
                                   if (src == "main") == (r["arm"] in P.NEW) and won(r, 20)
                                   and r["actions"][r["metrics"]["won_step"] - 1].split()[0] in ("clean", "cool", "heat"))
    odd6 = sorted(task(u) for u in odd_wins)
    for label, odd in (("the 2 games marked odd_win_game in data/lab/alfworld-short-v1/per_unit.csv", odd2),
                       (f"the {len(odd6)} games with a win within 20 steps that ends on clean, cool or heat "
                        f"({sum(odd_wins.values())} such wins over all arms and both seeds)", odd6)):
        keep = [u for u in games if task(u) not in odd]
        t_k, out_k = tests(keep)
        print(f"\n== The same without {label}: {len(keep)} games")
        for g in odd:
            print(f"  left out: {g}")
        for name, c in t_k.items():
            print(f"  {name:48s} {fmt(c)}  {c['reading']}")
        print(f"  outcome: {out_k}")

    print("\n== Descriptive contrasts (95%)")
    for x, y in P.DESCRIPTIVE:
        c = combo(score[20], {x: 1.0, y: -1.0}, games, P.Z)
        assert same4(c, s["descriptive"][f"{x} - {y}"])
        print(f"  {x + ' - ' + y:48s} {fmt(c)}")

    print("\n== Splits (95%): the list names a kind of place that holds the object at the start (right), or it does not "
          "or there is no list (wrong or missing)")
    with open(P.INITIAL_STATES, encoding="utf-8") as f:
        states = json.load(f)
    lists = P.lists()
    right = {u for u in games if set(PL.places(lists, states[task(u)]["target"])) & set(states[task(u)]["holding"])}
    for label, key, gs in (("list right", "list right", [u for u in games if u in right]),
                           ("list wrong or missing", "list wrong", [u for u in games if u not in right])):
        for name, w in P.TESTS:
            c = combo(score[20], w, gs, P.Z)
            assert same4(c, s["splits"][key][name])
            print(f"  {label}, {name:46s} n {c['n']:3d}  {fmt(c)}")
    wr = P.walkthrough_right(base_recs, states)
    for s_ in SEEDS:
        one = {a: {u: float(win[20][a][(u, s_)]) for u in games} for a in ("rule_places", "retrieved_task")}
        for label, key, keep in (
                ("list right, walkthrough wrong", "list right, walkthrough wrong",
                 lambda u: u in right and not wr[(u, s_)]),
                ("list wrong or missing, walkthrough right", "list wrong, walkthrough right",
                 lambda u: u not in right and wr[(u, s_)])):
            gs = [u for u in games if keep(u)]
            c = combo(one, {"rule_places": 1.0, "retrieved_task": -1.0}, gs, P.Z)
            assert same4(c, s["splits"][f"seed {s_}: rule_places - retrieved_task, {key}"])
            print(f"  seed {s_}: rule_places - retrieved_task, {label:42s} n {c['n']:3d}  {fmt(c)}")

    print("\n== Each seed alone (95%)")
    for s_ in SEEDS:
        one = {a: {u: float(win[20][a][(u, s_)]) for u in games} for a in ARMS}
        for name, w in P.TESTS:
            print(f"  seed {s_}: {name:48s} {fmt(combo(one, w, games, P.Z))}")

    print("\n== Task types: share of games won (mean of the two seeds), and rule_places - type_rule (95%)")
    by_type = collections.defaultdict(list)
    for u in games:
        by_type[task_type(u)].append(u)
    print(f"  {'type':32s} {'n':>3s} " + " ".join(f"{a[:11]:>11s}" for a in ARMS) + "  rule_places - type_rule")
    for t, us in sorted(by_type.items()):
        rates = " ".join(f"{sum(score[20][a][u] for u in us) / len(us):11.3f}" for a in ARMS)
        c = combo(score[20], {"rule_places": 1.0, "type_rule": -1.0}, us, P.Z)
        print(f"  {t:32s} {len(us):3d} {rates}  {fmt(c)}")

    print("\n== Failure tags of #333 within 20 steps (tools/alfworld_cpu/failure_tags.py), per game and seed")
    print(f"  {'arm':15s} {'failed':>6s} " + " ".join(f"{t[:14]:>14s}" for t in TAGS)
          + "  failed, no take command for the target   take command for the target by step 5")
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
              + f"  {never:39d}   {early:4d} / {len(rs)} = {early / len(rs):.3f}")

    d = s["drift"]
    mine = {(r["unit"], int(r["seed"])): int(won(r, 20)) for r in main_recs if r["arm"] == "type_rule"}
    pairs = sorted(mine)
    dd = {k: mine[k] - int(win[20]["type_rule"][k]) for k in pairs}
    c = combo({"d": dd}, {"d": 1.0}, pairs, P.Z, cluster=lambda k: P.floor_plan(k[0]))
    kinds = collections.Counter(task_type(u) for u in {u for u, _ in pairs})
    print(f"\n== Drift check: type_rule on blocks {P.DRIFT_BLOCKS[0]} and {P.DRIFT_BLOCKS[1]}, seeds 1 and 2 "
          f"({d['episodes']} episodes, {d['games']} games: " + ", ".join(f"{n} {t}" for t, n in kinds.most_common()) + ")")
    print(f"  this batch {d['this_batch']:.4f}, #403 batch {d['base_batch']:.4f}, difference {fmt(c)} "
          f"(95%, game-seed pairs clustered by floor plan, {c['clusters']} plans); "
          f"games that changed {d['changed_games']}, game-seed pairs that changed {d['changed_game_seed_pairs']}")

    print("\n== Answer format per step")
    for a, f_ in sorted(s["format"].items()):
        print(f"  {a:15s} cut off {f_['truncated_per_step']:.4f}, untagged and not cut off "
              f"{f_['untagged_not_truncated_per_step']:.4f}, largest |length diff| {f_['block_length_diff_max_abs']:.4f}")

if __name__ == "__main__":
    main()
