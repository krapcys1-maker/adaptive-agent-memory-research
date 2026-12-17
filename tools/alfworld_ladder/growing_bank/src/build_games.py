"""Builds ../data/games.json: the games the streams may draw from, and the 300 held-out games.

    python build_games.py --data-root $ALFWORLD_DATA/json_2.1.1 --out ../data/games.json

CPU only, needs ALFWorld. You do not need to run this: the file is in the repository and the runner pins its SHA-256.

- `heldout`: the 300 RULE-V2 games (../../rule_v2/data/units.json).
- `stream`: the 350 V6 bank games, plus one game of every `train` family that V6 uses nowhere (bank, test or pilot).
  In such a family the game with the lowest SHA-256 of "growing-bank-v1|game|<task>" is taken.
So no stream game shares a family with a held-out game, and the streams hold one game per family.

Each game has its goal text, the SHA-256 of its `game.tw-pddl`, and `holding`: the receptacle types that hold an object
of the goal's object type at the start (read from the game's PDDL problem, as in the #357 test). `holding` is used only
by the analysis. The agent never sees it.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from multiprocessing import Pool

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "rule_v2", "src"))
import rule_agent as R  # noqa: E402
import stale_blocks as S  # noqa: E402


def family(task: str) -> str:
    return task.split("/")[1]


def describe(job: tuple) -> dict:
    import textworld
    import textworld.gym
    from alfworld.agents.environment.alfred_tw_env import AlfredDemangler
    root, task = job
    path = os.path.join(root, *task.split("/"), "game.tw-pddl")
    raw = open(path, "rb").read()
    env = textworld.gym.make(textworld.gym.register_game(path, textworld.EnvInfos(), max_episode_steps=1,
                                                         wrappers=[AlfredDemangler()]))
    try:
        obs, _ = env.reset()
    finally:
        env.close()
    state = S.initial_state(json.loads(raw)["pddl_problem"], S.target_and_dest(task)[0])
    return {"task": task, "goal": R.A.goal_of(obs), "sha256": hashlib.sha256(raw).hexdigest(),
            "holding": state["holding"]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args(argv)
    v6 = json.load(open(os.path.join(R.LADDER, "v6", "data", "families.json"), encoding="utf-8"))
    used, best = set(v6.values()), {}
    for fam in sorted(os.listdir(os.path.join(a.data_root, "train"))):
        for trial in sorted(os.listdir(os.path.join(a.data_root, "train", fam))):
            task = f"train/{fam}/{trial}"
            if fam in used or not os.path.exists(os.path.join(a.data_root, *task.split("/"), "game.tw-pddl")):
                continue
            key = hashlib.sha256(f"growing-bank-v1|game|{task}".encode()).hexdigest()
            best[fam] = min(best.get(fam, (key, task)), (key, task))
    stream = sorted(R.build_tasks() + [t for _, t in best.values()])
    heldout = R.units()
    with Pool(a.workers, maxtasksperchild=20) as pool:
        rows = pool.map(describe, [(a.data_root, t) for t in stream + heldout], chunksize=1)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write('{"stream": [\n' + ",\n".join(json.dumps(r) for r in rows[:len(stream)]))
        f.write('\n],\n"heldout": [\n' + ",\n".join(json.dumps(r) for r in rows[len(stream):]) + "\n]}\n")
    print(f"{len(stream)} stream games, {len(heldout)} held-out games -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
