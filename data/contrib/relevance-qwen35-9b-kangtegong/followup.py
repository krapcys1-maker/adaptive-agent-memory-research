#!/usr/bin/env python3
"""Three follow-ups from NIA's review of this package. Run from a checkout of `main` that has the #357 package
(80e179d or later), with this folder added:

    python followup.py --data-root $ALFWORLD_DATA/json_2.1.1 [--workers 6]

1. #357 (data/contrib/stale357-kangtegong-2026-12) on the same 300 games and the same retrieved walkthroughs, where only
   the place changes: `retrieved_task` - `loc_masked` in the games where a retrieved walkthrough names the right kind
   of place, minus the same in the other games. Computed by `relevance_analysis.place_hint_test`, the test of this
   package's report (95% floor-plan bootstrap, same seed).
2. `retrieved_task` - `random_same_type` on Qwen3-4B (data/lab/alfworld-relevance-v1/per_unit.csv) minus the same here,
   paired by game, with the floor-plan clustered interval of `relevance_analysis.clustered_se` (95%).
3. The heating and cooling games of the four arms, played again in ALFWorld on a CPU (no model): within 20 steps, an
   object of the target type picked up (the game answers "You pick up"), heated or cooled (the game answers "You heat"
   or "You cool" to that command for an object of the target type, and, as a second count, for an object of any type),
   and the game won.
"""
import argparse
import collections
import csv
import json
import os
import re
import sys
from multiprocessing import Pool

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "alfworld_ladder", "rule_v2", "src"))
import relevance_analysis as R  # noqa: E402

STALE = os.path.join(ROOT, "data", "contrib", "stale357-kangtegong-2026-12")
REL_4B = os.path.join(ROOT, "data", "lab", "alfworld-relevance-v1", "per_unit.csv")
ARMS = ("placebo", "random_other_type", "random_same_type", "retrieved_task")
TYPES = {"pick_cool_then_place_in_recep": "cool", "pick_heat_then_place_in_recep": "heat"}
T = 20
Z95 = 1.959964


def game(unit):
    return unit.split("~", 1)[1]


def won(records):
    out = collections.defaultdict(dict)
    for r in records:
        ws = r["metrics"]["won_step"]
        out[r["arm"]][game(r["unit"])] = int(ws is not None and ws <= T)
    return out


def read(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def place_split_357(right):
    print("== 1. #357, same games and walkthroughs: retrieved_task - loc_masked where a retrieved walkthrough names "
          "the right kind of place, minus the other games (95% floor-plan bootstrap)")
    print("model | right place | not right | difference of the two [95%]")
    for folder, name in (("qwen35-9b", "Qwen3.5-9B"), ("qwen3-4b", "Qwen3-4B")):
        w = won(read(os.path.join(STALE, folder, "records.jsonl")))
        games = sorted(w["retrieved_task"])
        d = {t: w["retrieved_task"][t] - w["loc_masked"][t] for t in games}
        yes = [d[t] for t in games if right[t]]
        no = [d[t] for t in games if not right[t]]
        test = R.place_hint_test({"retrieved_task": w["retrieved_task"], "random_same_type": w["loc_masked"]},
                                 {"retrieved_task": right})
        print(f"{name} | {sum(yes) / len(yes):+.3f} ({len(yes)}) | {sum(no) / len(no):+.3f} ({len(no)}) | "
              f"{test['difference']:+.3f} [{test['ci95'][0]:+.3f}, {test['ci95'][1]:+.3f}]")


def model_difference(w9):
    w4 = collections.defaultdict(dict)
    with open(REL_4B, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            w4[row["arm"]][row["task"]] = int(row["solved"] == "1")
    games = sorted(w9["retrieved_task"])
    assert set(games) == set(w4["retrieved_task"]), "the two runs must have the same games"
    gain = lambda w, t: w["retrieved_task"][t] - w["random_same_type"][t]  # noqa: E731
    d = {t: gain(w4, t) - gain(w9, t) for t in games}
    m, se = sum(d.values()) / len(d), R.clustered_se(d)
    print("\n== 2. retrieved_task - random_same_type on Qwen3-4B minus the same on Qwen3.5-9B, paired by game "
          "(95% floor-plan clustered)")
    print(f"Qwen3-4B {sum(gain(w4, t) for t in games) / len(games):+.3f} | Qwen3.5-9B "
          f"{sum(gain(w9, t) for t in games) / len(games):+.3f} | difference {m:+.3f} "
          f"[{m - Z95 * se:+.3f}, {m + Z95 * se:+.3f}] | {len(games)} games")


def play(job):
    root, r = job
    import textworld
    import textworld.gym
    from alfworld.agents.environment.alfred_tw_env import AlfredDemangler, AlfredInfos
    task = game(r["unit"])
    kind, target = R.task_type(task), task.split("/")[1].split("-")[1].lower()
    verb = TYPES[kind]
    env_id = textworld.gym.register_game(os.path.join(root, *task.split("/"), "game.tw-pddl"),
                                         textworld.EnvInfos(won=True), max_episode_steps=r["metrics"]["max_steps"],
                                         wrappers=[AlfredDemangler(), AlfredInfos])
    env = textworld.gym.make(env_id)
    picked = changed = changed_any = None
    take = re.compile(rf"^take {re.escape(target)} \d+ from ")
    use = re.compile(rf"^{verb} {re.escape(target)} \d+ with ")
    try:
        env.reset()
        for i, a in enumerate(r["actions"][:T], 1):
            o, _r, done, _info = env.step(a)
            if picked is None and take.match(a) and o.startswith("You pick up"):
                picked = i
            if o.startswith(f"You {verb}"):
                changed_any = changed_any or i
                if changed is None and use.match(a):
                    changed = i
            if done:
                break
    finally:
        env.close()
    ws = r["metrics"]["won_step"]
    return kind, r["arm"], picked is not None, changed is not None, changed_any is not None, ws is not None and ws <= T


def heat_cool(records, root, workers):
    jobs = [(root, r) for r in records if R.task_type(game(r["unit"])) in TYPES]
    count = collections.defaultdict(lambda: [0, 0, 0, 0, 0])
    with Pool(workers, maxtasksperchild=20) as pool:
        for kind, arm, *flags in pool.imap(play, jobs, chunksize=1):
            for k in (kind, "both"):
                c = count[(k, arm)]
                c[0] += 1
                for j, f in enumerate(flags, 1):
                    c[j] += f
    print(f"\n== 3. heating and cooling games, replayed: within {T} steps, target picked up, heated or cooled, won")
    print("games | arm | games | picked up | heated or cooled: the target type | any object | won")
    for k in ("pick_cool_then_place_in_recep", "pick_heat_then_place_in_recep", "both"):
        for arm in ARMS:
            print(f"{k} | {arm} | " + " | ".join(str(x) for x in count[(k, arm)]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", required=True)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    tab = R.table()
    records = read(os.path.join(HERE, "records.jsonl"))
    w9 = won(records)
    right = {t: int(tab[(t, "retrieved_task")]["place_right"]) > 0 for t in w9["retrieved_task"]}
    place_split_357(right)
    model_difference(w9)
    heat_cool(records, a.data_root, a.workers)
    return 0


if __name__ == "__main__":
    sys.exit(main())
