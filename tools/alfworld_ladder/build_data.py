"""Build the task list, the family map and the expert bank for the ALFWorld ladder approach.

Runs inside WSL with the ALFWorld venv:
    .venv/bin/python build_data.py --data-root ~/test-a-feasibility/alfworld_data/json_2.1.1 \
        --out data --per-type 120 --workers 6

Outputs:
- units.json: the 140 valid_seen games, ids "valid_seen/<task dir>/<trial>", sorted.
- bank.jsonl: replayed planner walkthroughs of a seeded sample of train games (per-type quota),
  with every family that also occurs among the units removed.
- families.json: {task id: family} for every unit and every bank entry. Family = the task directory
  (task type, objects, receptacle, scene), so two trials of the same task are one family.
- data_manifest.json: counts and seeds.
valid_unseen is never read.

Frozen valid_seen blocks for volunteer cells (rung 0 of issue #172), a separate mode that replays nothing and needs
only the game files (no alfworld import):
    python3 build_data.py --data-root ~/test-a-feasibility/alfworld_data/json_2.1.1 \
        --valid-seen-pools contrib/pools.json
writes the pool "valid_seen" into that pools file (other pools are kept byte for byte) and the SHA-256 of every
valid_seen game.tw-pddl into contrib/archive_manifest_reference_valid_seen.json next to it. The 140 games are dealt
into 7 blocks of 20 by valid_seen_blocks(): per task type in TYPES order, the sorted ids shuffled with
random.Random(VALID_SEEN_BLOCK_SEED), then game i goes to block i % 7, so every block has 2 or 3 games of each type.
The pool records games_sha256 (sha256 of json.dumps(sorted(games)), the formula of a card's block_games_sha256) and
blocks_sha256 (sha256 of the block dict, sorted keys, no whitespace), which binds the order and the assignment.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import random
from multiprocessing import Pool

TYPES = ["pick_and_place_simple", "look_at_obj_in_light", "pick_clean_then_place_in_recep",
         "pick_heat_then_place_in_recep", "pick_cool_then_place_in_recep", "pick_two_obj_and_place"]


# Frozen valid_seen blocks (see the module docstring). Changing any of these changes every block: never do it for a
# pool that cells have used; add a new pool instead.
VALID_SEEN_POOL = "valid_seen"
VALID_SEEN_BLOCK_SEED = 0
VALID_SEEN_N_BLOCKS = 7
VALID_SEEN_BLOCK_SIZE = 20
VALID_SEEN_MANIFEST = "archive_manifest_reference_valid_seen.json"


def task_id(split: str, game_dir: str, root: str) -> str:
    return split + "/" + os.path.relpath(game_dir, os.path.join(root, split)).replace(os.sep, "/")


def family_of(tid: str) -> str:
    return tid.split("/")[1]


def ttype_of(tid: str) -> str:
    return family_of(tid).split("-")[0]


def replay(args):
    game_file, tid = args
    import textworld
    import textworld.gym
    from alfworld.agents.environment.alfred_tw_env import AlfredDemangler, AlfredInfos
    infos = textworld.EnvInfos(won=True, admissible_commands=True, extras=["walkthrough"])
    env_id = textworld.gym.register_game(game_file, infos, max_episode_steps=60,
                                         wrappers=[AlfredDemangler(), AlfredInfos])
    env = textworld.gym.make(env_id)
    try:
        obs, info = env.reset()
        steps, won, adm = [], False, True
        for a in info["extra.walkthrough"]:
            adm &= a in info["admissible_commands"]
            o, _, done, info = env.step(a)
            steps.append({"action": a, "observation": o})
            won = won or bool(info["won"])
            if done:
                break
        return {"task": tid, "family": family_of(tid), "type": ttype_of(tid),
                "initial_observation": obs, "steps": steps, "won": won, "all_admissible": adm}
    finally:
        env.close()


def canonical_sha256(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def valid_seen_blocks(units: list, seed: int = VALID_SEEN_BLOCK_SEED, n_blocks: int = VALID_SEEN_N_BLOCKS,
                      size: int = VALID_SEEN_BLOCK_SIZE) -> dict:
    """Deal the valid_seen games into n_blocks frozen blocks of size games, type-stratified and deterministic.

    The result depends only on the set of ids and the seed, not on the order they are given in. Raises ValueError
    unless there are exactly n_blocks * size distinct valid_seen ids of the six known task types.
    """
    units = sorted(set(units))
    if len(units) != n_blocks * size:
        raise ValueError(f"expected {n_blocks * size} distinct valid_seen games, got {len(units)}")
    if any(not u.startswith("valid_seen/") for u in units):
        raise ValueError("a game is outside valid_seen (valid_unseen and train are never blocked here)")
    if any(ttype_of(u) not in TYPES for u in units):
        raise ValueError("a game has an unknown task type")
    rng = random.Random(seed)
    order = []
    for ty in TYPES:
        same = [u for u in units if ttype_of(u) == ty]
        rng.shuffle(same)
        order += same
    blocks = {f"B{i:02d}": [] for i in range(n_blocks)}
    for i, g in enumerate(order):
        blocks[f"B{i % n_blocks:02d}"].append(g)
    return blocks


def valid_seen_pool(units: list, seed: int = VALID_SEEN_BLOCK_SEED) -> dict:
    """The pools.json entry for the frozen valid_seen blocks."""
    blocks = valid_seen_blocks(units, seed)
    games = sorted(g for b in blocks.values() for g in b)
    return {
        "description": ("the 140 public ALFWorld valid_seen games in 7 frozen blocks of 20 (rung 0 of issue #172: "
                        "the no-memory arm on a volunteer's machine, `placebo_check.py prepare --pool valid_seen "
                        "--none-only`). Dealt by build_data.py valid_seen_blocks: per task type, sorted ids shuffled "
                        f"with random.Random({seed}), game i to block i % 7. These are the lab's V1-V3 unit games, "
                        "not held out from them. valid_unseen is never used"),
        "split": "valid_seen", "type_balanced": True, "seed": seed,
        "games_sha256": hashlib.sha256(json.dumps(games).encode()).hexdigest(),
        "blocks_sha256": canonical_sha256(blocks),
        "blocks": blocks,
    }


def write_valid_seen_pools(root: str, pools_path: str, seed: int = VALID_SEEN_BLOCK_SEED) -> dict:
    """Write the valid_seen pool into pools_path and the game.tw-pddl manifest of its games next to it."""
    units = sorted(task_id("valid_seen", os.path.dirname(g), root)
                   for g in glob.glob(os.path.join(root, "valid_seen", "*", "*", "game.tw-pddl")))
    entry = valid_seen_pool(units, seed)
    digests = {}
    for u in units:
        with open(os.path.join(root, *u.split("/"), "game.tw-pddl"), "rb") as f:
            digests[u] = hashlib.sha256(f.read()).hexdigest()
    with open(pools_path, encoding="utf-8") as f:
        pools = json.load(f)
    pools[VALID_SEEN_POOL] = entry
    with open(pools_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(pools, indent=1))
    manifest = {
        "_comment": ("Trusted SHA-256 of game.tw-pddl for every game of the valid_seen pool in pools.json, written by "
                     "build_data.py --valid-seen-pools from the lab's reference copy (the same json_2.1.2_tw-pddl.zip "
                     "extraction whose train games match archive_manifest_reference.json). It supplements that "
                     "manifest for the reference profile; placebo_check.py pins the canonical digest of `games` "
                     "(sorted keys, no whitespace); never edit."),
        "profile": "reference", "archive": "json_2.1.2_tw-pddl.zip", "file": "game.tw-pddl",
        "games": digests, "games_canonical_sha256": canonical_sha256(digests),
    }
    with open(os.path.join(os.path.dirname(os.path.abspath(pools_path)), VALID_SEEN_MANIFEST), "w",
              encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(manifest, indent=1, sort_keys=True))
    return {"pool": VALID_SEEN_POOL, "games": len(units), "blocks": len(entry["blocks"]),
            "games_sha256": entry["games_sha256"], "blocks_sha256": entry["blocks_sha256"],
            "manifest_games_canonical_sha256": manifest["games_canonical_sha256"], "valid_unseen_read": False}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", required=True)
    ap.add_argument("--out", help="output folder of units, bank and families (required unless --valid-seen-pools)")
    ap.add_argument("--valid-seen-pools", metavar="POOLS_JSON",
                    help="only write the frozen valid_seen blocks into this pools file (and the game manifest "
                         "next to it); no bank replay")
    ap.add_argument("--per-type", type=int, default=120)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    root = os.path.expanduser(a.data_root)
    if a.valid_seen_pools:
        print(json.dumps(write_valid_seen_pools(root, a.valid_seen_pools)))
        return
    if not a.out:
        ap.error("--out is required unless --valid-seen-pools is given")

    units = sorted(task_id("valid_seen", os.path.dirname(g), root)
                   for g in glob.glob(os.path.join(root, "valid_seen", "*", "*", "game.tw-pddl")))
    unit_fams = {family_of(u) for u in units}

    train = sorted(task_id("train", os.path.dirname(g), root)
                   for g in glob.glob(os.path.join(root, "train", "*", "*", "game.tw-pddl")))
    excluded_twins = sorted({family_of(t) for t in train} & unit_fams)
    rng = random.Random(a.seed)
    chosen = []
    for ty in TYPES:
        pool = [t for t in train if ttype_of(t) == ty and family_of(t) not in unit_fams]
        # at most one trial per family, so the bank is not dominated by a few tasks
        seen, uniq = set(), []
        for t in rng.sample(pool, len(pool)):
            if family_of(t) not in seen:
                seen.add(family_of(t))
                uniq.append(t)
        chosen += uniq[: a.per_type]

    jobs = [(os.path.join(root, *t.split("/"), "game.tw-pddl"), t) for t in chosen]
    # a worker is restarted after 5 chunks of 4 games: TextWorld keeps a 34.7 MB library copy per loaded game until it exits
    with Pool(a.workers, maxtasksperchild=5) as p:
        bank = p.map(replay, jobs, chunksize=4)
    bad = [b["task"] for b in bank if not (b["won"] and b["all_admissible"])]
    bank = [b for b in bank if b["won"] and b["all_admissible"]]

    os.makedirs(a.out, exist_ok=True)
    json.dump(units, open(os.path.join(a.out, "units.json"), "w"), indent=0)
    with open(os.path.join(a.out, "bank.jsonl"), "w", encoding="utf-8") as f:
        for b in bank:
            f.write(json.dumps(b) + "\n")
    fams = {u: family_of(u) for u in units}
    fams.update({b["task"]: b["family"] for b in bank})
    json.dump(fams, open(os.path.join(a.out, "families.json"), "w"), indent=0, sort_keys=True)
    from collections import Counter
    man = {"units": len(units), "unit_types": Counter(ttype_of(u) for u in units),
           "bank": len(bank), "bank_types": Counter(b["type"] for b in bank),
           "bank_replay_failed": bad, "train_families_also_in_units_excluded": len(excluded_twins),
           "per_type": a.per_type, "seed": a.seed, "valid_unseen_read": False}
    json.dump(man, open(os.path.join(a.out, "data_manifest.json"), "w"), indent=1)
    print(json.dumps(man))


if __name__ == "__main__":
    main()
