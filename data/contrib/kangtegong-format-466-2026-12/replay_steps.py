#!/usr/bin/env python3
"""Replay every episode of the RULE-V2 repeats on both Qwen models on a CPU and record, for each step, whether the
command was admissible (#466, part 1). Needs ALFWorld 0.4.2 and TextWorld 1.7.0 with the ALFWorld game files.

    python data/contrib/kangtegong-format-466-2026-12/replay_steps.py --data-root "$ALFWORLD_DATA/json_2.1.1" \
        --out replay_steps.jsonl [--workers 6]

One line per episode: package, records file, line, unit, arm, seed, whether won, won_step and steps reproduce the
record, and steps = [[action, admissible], ...], admissible meaning that the command was in the environment's
admissible list before the step. "None" (no readable action) is never admissible. An existing --out is resumed. Each
worker restarts after 20 episodes, as in the packages' replay.py (TextWorld keeps a copy of its library per game).
`replay_steps.jsonl.gz` in this folder is this output on all 8,400 episodes, sorted, so that `copies.py` runs without
ALFWorld.
"""
import argparse
import json
import os
import sys
from multiprocessing import Pool

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))

PACKAGES = {
    "rulev2-qwen3-4b-krapcys1-maker-b1-15": ["records.jsonl"],
    "rulev2-qwen3-4b-krapcys1-maker-seeds-1-2": ["records-s1.jsonl", "records-s2.jsonl"],
    "rulev2-qwen35-9b-kangtegong-b1-15": ["records.jsonl"],
    "rulev2-qwen35-9b-kangtegong-seeds-1-2": ["records-s1.jsonl", "records-s2.jsonl"],
}


def play(job):
    root, pkg, name, i, r = job
    import textworld
    import textworld.gym
    from alfworld.agents.environment.alfred_tw_env import AlfredDemangler, AlfredInfos
    game = os.path.join(root, *r["unit"].split("~", 1)[1].split("/"), "game.tw-pddl")
    env_id = textworld.gym.register_game(game, textworld.EnvInfos(won=True, admissible_commands=True),
                                         max_episode_steps=r["metrics"]["max_steps"],
                                         wrappers=[AlfredDemangler(), AlfredInfos])
    env = textworld.gym.make(env_id)
    steps = []
    try:
        _o, info = env.reset()
        won_step, n = None, 0
        for a in r["actions"]:
            steps.append([a, a in set(info["admissible_commands"])])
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
    return {"package": pkg, "file": name, "line": i, "unit": r["unit"], "arm": r["arm"], "seed": r["seed"],
            "reproduces": ok, "steps": steps}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    jobs = []
    for pkg, files in PACKAGES.items():
        for f in files:
            for i, line in enumerate(open(os.path.join(ROOT, "data/contrib", pkg, f), encoding="utf-8")):
                jobs.append((a.data_root, pkg, f, i, json.loads(line)))
    if a.limit:
        jobs = jobs[:a.limit]
    done = set()
    if os.path.exists(a.out):
        for line in open(a.out, encoding="utf-8"):
            d = json.loads(line)
            done.add((d["package"], d["file"], d["line"]))
    jobs = [j for j in jobs if (j[1], j[2], j[3]) not in done]
    bad = 0
    with open(a.out, "a", encoding="utf-8") as out, Pool(a.workers, maxtasksperchild=20) as pool:
        for k, d in enumerate(pool.imap_unordered(play, jobs, chunksize=1), 1):
            out.write(json.dumps(d) + "\n")
            bad += not d["reproduces"]
            if k % 200 == 0:
                out.flush()
                print(f"{k}/{len(jobs)} done, {bad} not reproduced", flush=True)
    print(f"finished {len(jobs)} episodes, {bad} not reproduced")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
