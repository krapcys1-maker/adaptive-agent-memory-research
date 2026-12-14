#!/usr/bin/env python3
"""CPU replay of every recorded action sequence (no model, no GPU).

    python replay.py --data-root $ALFWORLD_DATA/json_2.1.1 [--workers 6]

Plays the actions of records.jsonl, build_records.jsonl, hard_block1_records.jsonl and hard_build_records.jsonl again
in ALFWorld 0.4.2 / TextWorld 1.7.0 and compares `won`, the winning step and the number of steps with the record.
Exit 1 on any mismatch. Each worker process is restarted after 20 episodes: TextWorld's planner keeps a 34.7 MB copy
of its library for every loaded game until the process exits, so long-lived workers fill the disk (see the #365
re-check). Adapted from the replay.py of the Qwen3-4B package.
"""
import argparse
import json
import os
import sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = ("records.jsonl", "build_records.jsonl", "hard_block1_records.jsonl", "hard_build_records.jsonl")


def play(job):
    root, name, i, r = job
    import textworld
    import textworld.gym
    from alfworld.agents.environment.alfred_tw_env import AlfredDemangler, AlfredInfos
    game = os.path.join(root, *r["unit"].split("~", 1)[1].split("/"), "game.tw-pddl")
    env_id = textworld.gym.register_game(game, textworld.EnvInfos(won=True, admissible_commands=True),
                                         max_episode_steps=r["metrics"]["max_steps"],
                                         wrappers=[AlfredDemangler(), AlfredInfos])
    env = textworld.gym.make(env_id)
    try:
        env.reset()
        won_step, n = None, 0
        for a in r["actions"]:
            _o, _r, done, info = env.step(a)
            n += 1
            if info["won"] and won_step is None:
                won_step = n
            if done:
                break
    finally:
        env.close()
    m = r["metrics"]
    ok = (won_step is not None) == bool(m["won"]) and won_step == m["won_step"] and n == len(r["actions"]) == m["steps"]
    return name, i, ok, (r["unit"], r["arm"], won_step, n, m["won_step"], m["steps"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", required=True)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    jobs = [(a.data_root, f, i, json.loads(line)) for f in FILES
            for i, line in enumerate(open(os.path.join(HERE, f), encoding="utf-8"))]
    tot, bad = {}, []
    with Pool(a.workers, maxtasksperchild=20) as pool:
        for name, i, ok, info in pool.imap(play, jobs, chunksize=1):
            t = tot.setdefault(name, [0, 0])
            t[0] += 1
            t[1] += ok
            if not ok:
                bad.append((name, i, info))
    for name, (n, good) in tot.items():
        print(f"{name}: {good}/{n} episodes reproduce won, won_step and steps")
    for b in bad[:20]:
        print("mismatch", b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
