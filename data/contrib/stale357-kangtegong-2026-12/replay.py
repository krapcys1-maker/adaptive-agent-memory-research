#!/usr/bin/env python3
"""CPU replay of every recorded action sequence (no model, no GPU), and the recovery counts of the plan.

    python replay.py --data-root $ALFWORLD_DATA/json_2.1.1 [--workers 6]

Plays the actions of <model>/records.jsonl again in ALFWorld 0.4.2 / TextWorld 1.7.0 and compares `won`, the winning
step and the number of steps with the record. Exit 1 on any mismatch. Each worker process is restarted after 20
episodes, because TextWorld's planner keeps a 34.7 MB copy of its library for every loaded game until the process
exits (see the #365 re-check).

Recovery, from the plan: in `retrieved_task` and `loc_stale` episodes, take the first time the agent arrives at a place
the block named for the object (P for `retrieved_task`, R for `loc_stale`, by exact name) before it has picked up an
object of the target type, and the observation lists no object of that type. The agent's next command is scored as
one of:
- `go to` another place;
- `open` of that place when the observation says it is closed (the object may still be inside);
- a command already given at that place (including `go to` the same place);
- another command at the same place;
- no command: the answer was cut off or had no action tag (the runner records it as `None`).
Only those episodes are counted.
"""
import argparse
import collections
import csv
import json
import os
import re
import sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
RV2 = os.path.join(ROOT, "tools", "alfworld_ladder", "rule_v2")
MODELS = ("qwen35-9b", "qwen3-4b")
RECOVERY_ARMS = {"retrieved_task": "P", "loc_stale": "R"}


def named_places():
    out = collections.defaultdict(lambda: {"P": set(), "R": set()})
    with open(os.path.join(RV2, "data", "stale_pr_table.csv"), encoding="utf-8") as f:
        for row in csv.DictReader(f):
            out[row["unit"]]["P"].add(row["P"])
            out[row["unit"]]["R"].add(row["R"])
    return {u: v for u, v in out.items()}


def recovery(actions, observations, places, target):
    """Score the command after the first arrival at a named place without a visible object of the target type."""
    seen = re.compile(rf"\b{re.escape(target)} \d+\b")
    took = re.compile(rf"^take {re.escape(target)} \d+ from ")
    here, given = None, collections.defaultdict(set)
    for i, (a, o) in enumerate(zip(actions, observations)):
        if took.match(a) and o.startswith("You pick up"):
            return None
        if a.startswith("go to ") and o.startswith("You arrive at"):
            here = a[len("go to "):]
            if here in places and not seen.search(o):
                if i + 1 == len(actions):
                    return "no next command"
                nxt = actions[i + 1]
                if nxt == "None":
                    return "no command in the answer"
                if nxt == a or nxt in given[here]:
                    return "repeats a command given there"
                if nxt.startswith("go to "):
                    return "go to another place"
                if nxt == f"open {here}" and f"The {here} is closed" in o:
                    return "opens it, closed"
                return "another command at the same place"
        if here is not None:
            given[here].add(a)
    return None


def play(job):
    root, model, i, r, places, target = job
    import textworld
    import textworld.gym
    from alfworld.agents.environment.alfred_tw_env import AlfredDemangler, AlfredInfos
    game = os.path.join(root, *r["unit"].split("~", 1)[1].split("/"), "game.tw-pddl")
    env_id = textworld.gym.register_game(game, textworld.EnvInfos(won=True, admissible_commands=True),
                                         max_episode_steps=r["metrics"]["max_steps"],
                                         wrappers=[AlfredDemangler(), AlfredInfos])
    env = textworld.gym.make(env_id)
    obs = []
    try:
        env.reset()
        won_step, n = None, 0
        for a in r["actions"]:
            o, _r, done, info = env.step(a)
            obs.append(o)
            n += 1
            if info["won"] and won_step is None:
                won_step = n
            if done:
                break
    finally:
        env.close()
    m = r["metrics"]
    ok = (won_step is not None) == bool(m["won"]) and won_step == m["won_step"] and n == len(r["actions"]) == m["steps"]
    rec = None
    if r["arm"] in RECOVERY_ARMS:
        rec = recovery(r["actions"], obs, places[RECOVERY_ARMS[r["arm"]]], target)
    return model, i, r["arm"], ok, rec, (r["unit"], r["arm"], won_step, n, m["won_step"], m["steps"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", required=True)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    places = named_places()
    with open(os.path.join(RV2, "data", "stale_initial_states.json"), encoding="utf-8") as f:
        target = {"rv2~" + k: v["target"] for k, v in json.load(f).items()}
    empty = {"P": set(), "R": set()}
    jobs = []
    for model in MODELS:
        path = os.path.join(HERE, model, "records.jsonl")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                for i, line in enumerate(f):
                    r = json.loads(line)
                    jobs.append((a.data_root, model, i, r, places.get(r["unit"], empty), target[r["unit"]]))
    tot, bad = {}, []
    rec = collections.defaultdict(collections.Counter)
    with Pool(a.workers, maxtasksperchild=20) as pool:
        for model, i, arm, ok, r, info in pool.imap(play, jobs, chunksize=1):
            t = tot.setdefault(model, [0, 0])
            t[0] += 1
            t[1] += ok
            if not ok:
                bad.append((model, i, info))
            if arm in RECOVERY_ARMS:
                rec[(model, arm)][r or "not counted"] += 1
    for model, (n, good) in tot.items():
        print(f"{model}: {good}/{n} episodes reproduce won, won_step and steps")
    for b in bad[:20]:
        print("mismatch", b)
    kinds = ("go to another place", "opens it, closed", "another command at the same place",
             "repeats a command given there", "no command in the answer", "no next command", "not counted")
    print("\n== recovery after the first arrival at a named place without the target in view")
    print("model | arm | " + " | ".join(kinds))
    for (model, arm), c in sorted(rec.items()):
        print(f"{model} | {arm} | " + " | ".join(str(c[k]) for k in kinds))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
