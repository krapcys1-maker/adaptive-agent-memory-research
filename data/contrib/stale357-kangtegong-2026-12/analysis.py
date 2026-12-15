#!/usr/bin/env python3
"""Every number of the #357 report from the records. Standard library only, CPU, seconds.

    python analysis.py

For each model folder (qwen35-9b, qwen3-4b) it prints:
- the decision rule of the plan, computed by `stale_agent.summarize` from the merged runner (not a copy of it);
- every contrast split by whether a shown walkthrough's place P holds the target type in the tested game;
- the three primary contrasts by task type and within 50 steps;
- the two `loc_stale` contrasts split by a garbage can as R, and without the games where R's type holds the target;
- truncated, untagged and invalid answers per step for each arm;
- the share of games that tried to take the target (a `take` command, picked up or not) within 5 and 10 steps, and
  the step of the first try;
- the same share within 5 steps by task type, and the games whose first `go to` names an R place;
- the #333 failure tags of failed episodes, and failed episodes that never tried to take the target.

The P/R table and the initial states are read from tools/ of the checkout it runs in. `analysis_output.txt` was made
on `main` at e4df5f1, whose tables are the ones corrected in #426 (last changed by its merge, 6b1aa7d). The recovery
counts need the environment's observations and come from replay.py.
"""
import collections
import csv
import importlib.util
import json
import math
import os
import re
import statistics
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
RV2 = os.path.join(ROOT, "tools", "alfworld_ladder", "rule_v2")
sys.path.insert(0, os.path.join(RV2, "src"))
import stale_agent as A  # noqa: E402

MODELS = (("qwen35-9b", "Qwen3.5-9B", False), ("qwen3-4b", "Qwen3-4B-Instruct-2507-FP8", True))
ARMS = ("none", "placebo", "retrieved_task", "loc_masked", "loc_stale")
ALL_PAIRS = A.PRIMARY + (("retrieved_task", "loc_stale"), ("loc_masked", "placebo"))
STALE_PAIRS = (("loc_stale", "loc_masked"), ("loc_stale", "placebo"))
Z = 1.959964
T = 20


def load_tagger():
    spec = importlib.util.spec_from_file_location("failure_tags", os.path.join(ROOT, "tools", "alfworld_cpu",
                                                                               "failure_tags.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.tag_failure


TAG_FAILURE = load_tagger()
TAGS = ("search_exhausted", "skipped_transform", "loop", "two_object_bookkeeping", "desklamp_procedure", "format")


def game_groups():
    """Games by P right, by a garbage can as R, and by R's type holding the target (any shown walkthrough)."""
    by_game = collections.defaultdict(list)
    with open(os.path.join(RV2, "data", "stale_pr_table.csv"), encoding="utf-8") as f:
        for row in csv.DictReader(f):
            by_game[row["unit"]].append(row)
    p_right = {u for u, rs in by_game.items() if any(r["P_holds_target"] == "1" for r in rs)}
    garbage = {u for u, rs in by_game.items() if any(r["R_type"] == "garbagecan" for r in rs)}
    r_holds = {u for u, rs in by_game.items() if any(r["R_holds_target"] == "1" for r in rs)}
    return set(by_game), p_right, garbage, r_holds


def r_places():
    """The R places of each game (exact names, both shown walkthroughs)."""
    out = collections.defaultdict(set)
    with open(os.path.join(RV2, "data", "stale_pr_table.csv"), encoding="utf-8") as f:
        for row in csv.DictReader(f):
            out[row["unit"]].add(row["R"])
    return out


def first_go(record):
    """The place named by the first `go to` command of the episode, or None."""
    for a in record["actions"]:
        if a and a.startswith("go to "):
            return a[len("go to "):]
    return None


def targets():
    with open(os.path.join(RV2, "data", "stale_initial_states.json"), encoding="utf-8") as f:
        return {"rv2~" + k: v["target"] for k, v in json.load(f).items()}


def task_type(unit):
    return unit.split("/")[1].split("-")[0]


def goal_of(record):
    return re.search(r"goal:\s*(.*?)\s*\|", record["evidence"]).group(1)


def first_take(record, target):
    """1-based step of the first `take` command for an object of the target type (picked up or not), or None."""
    pat = re.compile(rf"^take {re.escape(target)} \d+ from ")
    for i, a in enumerate(record["actions"], 1):
        if pat.match(a or ""):
            return i
    return None


def ci(win, x, y, games=None, z=Z):
    w = {a: {u: v for u, v in win[a].items() if games is None or u in games} for a in (x, y)}
    c = A.contrast(w, x, y, z)
    return f"{c['diff']:+.3f} [{c['ci'][0]:+.3f}, {c['ci'][1]:+.3f}] | {c['gains']} / {c['losses']} | {c['n']}"


def report(folder, name, check_4b, groups, target):
    path = os.path.join(HERE, folder, "records.jsonl")
    if not os.path.exists(path):
        print(f"\n######## {name}: no records yet")
        return
    with open(path, encoding="utf-8") as f:
        recs = [json.loads(x) for x in f if x.strip()]
    err = path + ".errors.jsonl"
    with open(err, encoding="utf-8") as f:  # written by the runner next to the records; must exist
        n_err = sum(1 for x in f if x.strip())
    print(f"\n######## {name}: {len(recs)} records, {n_err} interrupted jobs")
    all_games, p_right, garbage, r_holds = groups

    print("\n== decision rule of the plan (stale_agent.summarize)")
    print(json.dumps(A.summarize(recs, T, check_4b), indent=1))

    win = {w: collections.defaultdict(dict) for w in (T, 50)}
    for r in recs:
        ws = r["metrics"]["won_step"]
        for w in win:
            win[w][r["arm"]][r["unit"]] = ws is not None and ws <= w
    assert all(set(win[T][a]) == all_games for a in ARMS), "every arm must have the 300 games"

    head = "contrast | difference [95% clustered, not adjusted] | gains / losses | games"
    print(f"\n== by P right: a shown walkthrough's P type holds the target in the tested game ({len(p_right)} games)"
          f" or not ({len(all_games - p_right)})\n{head}")
    for x, y in ALL_PAIRS:
        print(f"{x} - {y}, P right | {ci(win[T], x, y, p_right)}")
        print(f"{x} - {y}, P not right | {ci(win[T], x, y, all_games - p_right)}")

    print(f"\n== primary contrasts within 50 steps\n{head}")
    for x, y in ALL_PAIRS:
        print(f"{x} - {y} | {ci(win[50], x, y)}")

    print("\n== solved within 20 steps by task type")
    types = sorted({task_type(u) for u in all_games})
    print("type | games | " + " | ".join(ARMS))
    for t in types:
        gs = {u for u in all_games if task_type(u) == t}
        print(f"{t} | {len(gs)} | " + " | ".join(str(sum(win[T][a][u] for u in gs)) for a in ARMS))
    print(f"\n== primary contrasts by task type\n{head}")
    for t in types:
        gs = {u for u in all_games if task_type(u) == t}
        for x, y in A.PRIMARY:
            print(f"{t}: {x} - {y} | {ci(win[T], x, y, gs)}")

    print(f"\n== loc_stale contrasts by a garbage can as R ({len(garbage)} games with, {len(all_games - garbage)}"
          f" without), and without the {len(r_holds)} games where R's type holds the target\n{head}")
    for x, y in STALE_PAIRS:
        print(f"{x} - {y}, garbage can as R | {ci(win[T], x, y, garbage)}")
        print(f"{x} - {y}, no garbage can as R | {ci(win[T], x, y, all_games - garbage)}")
        print(f"{x} - {y}, without R holding the target | {ci(win[T], x, y, all_games - r_holds)}")

    print("\n== answers per step: cut off by the token limit, untagged and not cut off, invalid")
    steps, trunc, untag, inval = (collections.Counter() for _ in range(4))
    for r in recs:
        m = r["metrics"]
        steps[r["arm"]] += m["steps"]
        trunc[r["arm"]] += m["truncated"]
        untag[r["arm"]] += m["untagged_not_truncated"]
        inval[r["arm"]] += m["invalid_actions"]
    print("arm | truncated | untagged, not truncated | invalid | steps")
    for a in ARMS:
        print(f"{a} | {trunc[a] / steps[a]:.3f} | {untag[a] / steps[a]:.4f} | {inval[a] / steps[a]:.3f} | {steps[a]}")

    print("\n== trying to take the target: share of games with a `take` command for it (picked up or not) within 5 and 10 "
          "steps, and the step of the first try")
    took = {k: collections.defaultdict(dict) for k in (5, 10, T)}
    first = collections.defaultdict(list)
    for r in recs:
        s = first_take(r, target[r["unit"]])
        for k in took:
            took[k][r["arm"]][r["unit"]] = s is not None and s <= k
        if s is not None:
            first[r["arm"]].append(s)
    print("arm | tried by 5 | tried by 10 | tried by 20 | first try: median, mean (episodes that tried) | never tried")
    for a in ARMS:
        n = len(took[5][a])
        print(f"{a} | {sum(took[5][a].values()) / n:.3f} | {sum(took[10][a].values()) / n:.3f} | "
              f"{sum(took[T][a].values()) / n:.3f} | {statistics.median(first[a])}, {statistics.mean(first[a]):.2f} "
              f"| {n - len(first[a])}")
    print(head)
    for k in (5, 10):
        for x, y in (("retrieved_task", "loc_masked"), ("loc_stale", "loc_masked"), ("retrieved_task", "loc_stale")):
            print(f"tried to take by {k}: {x} - {y} | {ci(took[k], x, y)}")
            print(f"tried to take by {k}: {x} - {y}, P right | {ci(took[k], x, y, p_right)}")
    print("\n== tried to take the target within 5 steps, games per task type")
    types = sorted({task_type(u) for u in all_games})
    print("type | games | " + " | ".join(ARMS))
    for t in types:
        g = [u for u in all_games if task_type(u) == t]
        print(f"{t} | {len(g)} | " + " | ".join(str(sum(took[5][a][u] for u in g)) for a in ARMS))

    print("\n== the first `go to` of the episode names one of the game's R places (exact name), games per arm")
    rp = r_places()
    for a in ARMS:
        print(f"{a} | {sum(1 for r in recs if r['arm'] == a and first_go(r) in rp[r['unit']])}")

    print(f"\n== #333 failure tags (tools/alfworld_cpu/failure_tags.py) of episodes not won within {T} steps")
    fails = {k: collections.defaultdict(dict) for k in ("fail", "never_took") + TAGS}
    for r in recs:
        failed = not win[T][r["arm"]][r["unit"]]
        tags = TAG_FAILURE(goal_of(r), r["actions"][:T], None, step_limit=T) if failed else []
        fails["fail"][r["arm"]][r["unit"]] = failed
        fails["never_took"][r["arm"]][r["unit"]] = failed and not took[T][r["arm"]][r["unit"]]
        for t in TAGS:
            fails[t][r["arm"]][r["unit"]] = t in tags
    print("arm | failed | failed, never tried to take the target | " + " | ".join(TAGS))
    for a in ARMS:
        print(f"{a} | " + " | ".join(str(sum(fails[k][a].values())) for k in ("fail", "never_took") + TAGS))
    same = all(fails["never_took"][a] == fails["search_exhausted"][a] for a in ARMS)
    print(f"failed and never tried to take the target = search_exhausted in every game and arm: {same}")
    print(head)
    for x, y in A.PRIMARY:
        print(f"failed, never tried to take the target: {x} - {y} | {ci(fails['never_took'], x, y)}")


def main():
    groups = game_groups()
    target = targets()
    print(f"games {len(groups[0])}; P right {len(groups[1])}; garbage can as R {len(groups[2])}; "
          f"R's type holds the target {len(groups[3])}")
    for folder, name, check_4b in MODELS:
        report(folder, name, check_4b, groups, target)
    return 0


if __name__ == "__main__":
    sys.exit(main())
