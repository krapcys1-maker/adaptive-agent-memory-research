#!/usr/bin/env python3
"""Every number of the #357 report from the records. Standard library only, CPU, seconds.

    python analysis.py

For each model folder (qwen35-9b, qwen3-4b) it prints:
- the decision rule of the plan, computed by `stale_agent.summarize` from the merged runner (not a copy of it);
- every contrast split by whether a shown walkthrough's place P holds the target type in the tested game;
- the three primary contrasts by task type and within 50 steps;
- the two `loc_stale` contrasts split by a garbage can as R, and without the games where R's type holds the target;
- truncated, untagged and invalid answers per step for each arm;
- the share of games where the target was picked up (the game answers "You pick up" to a `take` of the target type)
  within 5, 10 and 20 steps, the step of the first pickup, and the games with a `take` command within 5 steps;
- the same share within 5 steps by task type, and the games whose first `go to` names an R place;
- in `loc_stale`, the games where the agent goes back to an R the game has shown without the target;
- the #333 failure tags of failed episodes, and failed episodes that never tried to take or never picked up the target.
Then, across the two models, the games both win with the place hidden; and, for Qwen3-4B, the games where
`retrieved_task` beats `loc_masked` here and beats `random_same_type` in the #409 Qwen3-4B run.

The P/R table and the initial states are read from tools/ of the checkout it runs in, the #409 Qwen3-4B table from
data/lab/alfworld-relevance-v1/per_unit.csv. `analysis_output.txt` was made on `main` at e4df5f1, whose tables are the
ones corrected in #426 (last changed by its merge, 6b1aa7d). The pickups and the returns need the game's answers and
are read from replay_episodes.jsonl, written by replay.py, which also prints the recovery counts.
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
EPISODES = os.path.join(HERE, "replay_episodes.jsonl")
REL409_4B = os.path.join(ROOT, "data", "lab", "alfworld-relevance-v1", "per_unit.csv")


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


def load_episodes():
    """replay_episodes.jsonl by (model folder, line of the record); written by replay.py, must exist."""
    with open(EPISODES, encoding="utf-8") as f:
        return {(e["model"], e["line"]): e for e in map(json.loads, f)}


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


def report(folder, name, check_4b, groups, target, episodes):
    path = os.path.join(HERE, folder, "records.jsonl")
    with open(path, encoding="utf-8") as f:
        recs = [json.loads(x) for x in f if x.strip()]
    ep = [episodes[(folder, i)] for i in range(len(recs))]
    assert all((e["unit"], e["arm"]) == (r["unit"], r["arm"]) for r, e in zip(recs, ep)), "replay_episodes.jsonl"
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

    print("\n== picking up the target: share of games where the game answers \"You pick up\" to a `take` of the target "
          "type within 5, 10 and 20 steps (from replay_episodes.jsonl), and the step of the first pickup")
    picked = {k: collections.defaultdict(dict) for k in (5, 10, T)}
    tried = {k: collections.defaultdict(dict) for k in (5, T)}
    first = collections.defaultdict(list)
    for r, e in zip(recs, ep):
        s, c = e["picked_up_step"], first_take(r, target[r["unit"]])
        for k in picked:
            picked[k][r["arm"]][r["unit"]] = s is not None and s <= k
        for k in tried:
            tried[k][r["arm"]][r["unit"]] = c is not None and c <= k
        if s is not None:
            first[r["arm"]].append(s)
    print("arm | picked up by 5 | by 10 | by 20 | first pickup: median, mean (episodes with one) | never picked up | "
          "games by 5: a `take` command for the target, picked up")
    for a in ARMS:
        n = len(picked[5][a])
        print(f"{a} | {sum(picked[5][a].values()) / n:.3f} | {sum(picked[10][a].values()) / n:.3f} | "
              f"{sum(picked[T][a].values()) / n:.3f} | "
              f"{statistics.median(first[a]):.1f}, {statistics.mean(first[a]):.2f} | {n - len(first[a])} | "
              f"{sum(tried[5][a].values())}, {sum(picked[5][a].values())}")
    print(head)
    for k in (5, 10):
        for x, y in (("retrieved_task", "loc_masked"), ("loc_stale", "loc_masked"), ("retrieved_task", "loc_stale")):
            print(f"picked up by {k}: {x} - {y} | {ci(picked[k], x, y)}")
            print(f"picked up by {k}: {x} - {y}, P right | {ci(picked[k], x, y, p_right)}")
    print("\n== picked up the target within 5 steps, games per task type")
    types = sorted({task_type(u) for u in all_games})
    print("type | games | " + " | ".join(ARMS))
    for t in types:
        g = [u for u in all_games if task_type(u) == t]
        print(f"{t} | {len(g)} | " + " | ".join(str(sum(picked[5][a][u] for u in g)) for a in ARMS))

    print("\n== the first `go to` of the episode names one of the game's R places (exact name), games per arm")
    rp = r_places()
    for a in ARMS:
        print(f"{a} | {sum(1 for r in recs if r['arm'] == a and first_go(r) in rp[r['unit']])}")

    print(f"\n== loc_stale, first {T} steps and before the pickup (from replay_episodes.jsonl): the game listed what "
          "is at an R without the target, and the agent then went to that R again or gave a `take` of the target "
          "from it")
    print("games | count | R shown without the target | went back or tried there")
    stale = {r["unit"]: e for r, e in zip(recs, ep) if r["arm"] == "loc_stale"}
    parts = (("loc_stale lost, loc_masked won", False, True), ("both won", True, True),
             ("loc_stale won, loc_masked lost", True, False), ("both lost", False, False))
    for label, s_won, m_won in parts:
        g = [u for u in all_games if win[T]["loc_stale"][u] == s_won and win[T]["loc_masked"][u] == m_won]
        print(f"{label} | {len(g)} | {sum(stale[u]['empty_r_shown'] for u in g)} | "
              f"{sum(stale[u]['back_to_empty_r'] for u in g)}")
    print(f"all | {len(stale)} | {sum(e['empty_r_shown'] for e in stale.values())} | "
          f"{sum(e['back_to_empty_r'] for e in stale.values())}")

    print(f"\n== #333 failure tags (tools/alfworld_cpu/failure_tags.py) of episodes not won within {T} steps; the tags "
          "read the commands only")
    keys = ("fail", "never_tried", "never_picked") + TAGS
    fails = {k: collections.defaultdict(dict) for k in keys}
    for r in recs:
        failed = not win[T][r["arm"]][r["unit"]]
        tags = TAG_FAILURE(goal_of(r), r["actions"][:T], None, step_limit=T) if failed else []
        fails["fail"][r["arm"]][r["unit"]] = failed
        fails["never_tried"][r["arm"]][r["unit"]] = failed and not tried[T][r["arm"]][r["unit"]]
        fails["never_picked"][r["arm"]][r["unit"]] = failed and not picked[T][r["arm"]][r["unit"]]
        for t in TAGS:
            fails[t][r["arm"]][r["unit"]] = t in tags
    print(f"arm | failed | failed, no `take` command for the target within {T} | failed, target not picked up within "
          f"{T} | " + " | ".join(TAGS))
    for a in ARMS:
        print(f"{a} | " + " | ".join(str(sum(fails[k][a].values())) for k in keys))
    same = all(fails["never_tried"][a] == fails["search_exhausted"][a] for a in ARMS)
    print(f"failed with no `take` command for the target within {T} = search_exhausted in every game and arm: {same}")
    print(head)
    for x, y in A.PRIMARY:
        print(f"failed, target not picked up within {T}: {x} - {y} | {ci(fails['never_picked'], x, y)}")
    return win[T], recs


def both_win_hidden(wins):
    """The games both models win with the place hidden, and what the wrong place costs there and elsewhere."""
    a, b = (wins[folder]["loc_masked"] for folder, _, _ in MODELS)
    both = {u for u in a if a[u] and b[u]}
    print(f"\n######## both models\n\n== the {len(both)} games both models win with the place hidden (loc_masked), "
          "and the other games")
    print("model | loc_stale lost in these games | other games: loc_masked won | loc_stale gains / losses against "
          "loc_masked")
    for folder, name, _ in MODELS:
        w = wins[folder]
        rest = set(w["loc_masked"]) - both
        gains = sum(1 for u in rest if w["loc_stale"][u] and not w["loc_masked"][u])
        losses = sum(1 for u in rest if not w["loc_stale"][u] and w["loc_masked"][u])
        print(f"{name} | {sum(1 for u in both if not w['loc_stale'][u])} | {len(rest)}: "
              f"{sum(w['loc_masked'][u] for u in rest)} | {gains} / {losses}")


def overlap_409(win, recs):
    """Qwen3-4B: games where retrieved_task beats loc_masked here and beats random_same_type in #409."""
    s, shown = collections.defaultdict(dict), {}
    with open(REL409_4B, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            u = "rv2~" + row["task"]
            s[row["arm"]][u] = row["solved"] == "1"
            if row["arm"] == "retrieved_task":
                shown[u] = sorted((row["source_1"], row["source_2"]))
    same = sum(1 for r in recs if r["arm"] == "retrieved_task" and sorted(r["memory_sources"]) == shown[r["unit"]])
    here = {u for u in win["retrieved_task"] if win["retrieved_task"][u] and not win["loc_masked"][u]}
    there = {u for u in s["retrieved_task"] if s["retrieved_task"][u] and not s["random_same_type"][u]}
    print("\n== Qwen3-4B: games where retrieved_task wins and the other arm does not, here (loc_masked) and in #409 "
          "(random_same_type, data/lab/alfworld-relevance-v1/per_unit.csv)")
    print(f"same two walkthroughs shown in retrieved_task: {same} of {len(shown)} games")
    print(f"here {len(here)} | #409 {len(there)} | in both {len(here & there)}")


def main():
    groups = game_groups()
    target = targets()
    episodes = load_episodes()
    print(f"games {len(groups[0])}; P right {len(groups[1])}; garbage can as R {len(groups[2])}; "
          f"R's type holds the target {len(groups[3])}")
    wins, records = {}, {}
    for folder, name, check_4b in MODELS:
        wins[folder], records[folder] = report(folder, name, check_4b, groups, target, episodes)
    both_win_hidden(wins)
    overlap_409(wins["qwen3-4b"], records["qwen3-4b"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
