"""Runner for the confirmation on games we never used: ../CONFIRM_PLAN.md.

It is `relevance_agent.py` (unchanged: same prompt, samplers, error handling, card and replay) with another list of
games. Arms: `none`, `placebo`, `random_same_type`, `retrieved_task`. A game is played R times per arm; repeat r has the
unit prefix `cf<r>~`, which gives every answer another sampling seed. The shown walkthroughs are the same in each repeat.

    python confirm_agent.py pool --catalogue train.txt --used used.txt      # how the list of games was drawn
    python confirm_agent.py states --data-root $ALFWORLD_DATA/json_2.1.1    # goals and start places, CPU
    python confirm_agent.py blocks --tokenizer <model folder>/tokenizer.json --out ../data/confirm_blocks.csv
    python confirm_agent.py batch --repeats 3 --out batch.jsonl
    python confirm_agent.py card|run|status|replay ...                      # as in relevance_agent.py
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import importlib.util
import json
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
_spec = importlib.util.spec_from_file_location("confirm_relevance_agent", os.path.join(HERE, "relevance_agent.py"))
V = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = V                               # the worker pool finds `episode` by module name
_old, sys.dont_write_bytecode = sys.dont_write_bytecode, True
_spec.loader.exec_module(V)
sys.dont_write_bytecode = _old
R, A = V.R, V.A

PROGRAM = "confirm-v1"
ARMS = ("none", "placebo", "random_same_type", "retrieved_task")
GAMES = os.path.join(DATA, "confirm_games.json")          # [{task, goal, target, holding}], the frozen list
TABLE = os.path.join(DATA, "confirm_blocks.csv")
GAMES_SHA256 = "1d74f82738f7ef74212a74d84da2753f6c7397de9e0ff70cacde9dd4b5b3a52f"
TABLE_SHA256 = "8868270cbf343dd1bd385bcf6a86353394b1f4878fadd9af1d51bd184c082067"
RELEVANCE_SHA256 = "688e5109b2e61d87d845829acb8ba1c31d21407d0f1c49536541918425fde727"
POOL_SEED = "confirm-v1-pool"
SKIP_TYPES = ("look_at_obj_in_light",)                    # one unused goal and room only

_GAMES: list = []


def games() -> list:
    if not _GAMES:
        if R.sha256(GAMES) != GAMES_SHA256:
            raise ValueError(f"{GAMES} differs from its pinned sha256")
        _GAMES.extend(json.load(open(GAMES, encoding="utf-8")))
    return _GAMES


def units() -> list:
    return [g["task"] for g in games()]


def fam(task: str) -> str:
    return task.split("/")[-2]


def draw_pool(catalogue: list, used: set, taken: set) -> list:
    """One random unused game from every goal-and-room family that is neither in the bank nor among the 300 games."""
    by = collections.defaultdict(list)
    for t in catalogue:
        if t.split("/")[-1] not in used and fam(t) not in taken and fam(t).split("-")[0] not in SKIP_TYPES:
            by[fam(t)].append("train/" + "/".join(t.split("/")[-2:]))
    rng = random.Random(POOL_SEED)
    return [rng.choice(sorted(by[f])) for f in sorted(by)]


def cmd_pool(a) -> int:
    read = lambda p: [x.split()[0] for x in open(p, encoding="utf-8") if x.strip()]
    taken = {json.loads(x)["family"] for x in open(R.V6_BANK, encoding="utf-8") if x.strip()}
    taken |= {fam(t) for t in R_UNITS()}
    tasks = draw_pool(read(a.catalogue), set(read(a.used)), taken)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump([{"task": t} for t in tasks], f, indent=0)
    print(len(tasks), dict(collections.Counter(fam(t).split("-")[0] for t in tasks)))
    return 0


def both_places(pddl: str, target: str) -> bool:
    """Whether the start state lists one object of the goal's type in two receptacles. Such a game can report a win
    without the object being put down, so it is marked and the result is also shown without it."""
    init = pddl[pddl.find("(:init"):pddl.find("(:goal")]
    ot = dict(re.findall(r"\(objectType\s+([^\s()]+)\s+([^\s()]+)Type\s*\)", init))
    n = collections.defaultdict(set)
    for o, r in re.findall(r"\(inReceptacle\s+([^\s()]+)\s+([^\s()]+)\s*\)", init):
        if ot.get(o, "").lower() == target:
            n[o].add(r)
    return any(len(v) > 1 for v in n.values())


def cmd_states(a) -> int:
    """Add to every game its goal line, as the agent sees it, and the kinds of places that hold its object."""
    import textworld
    import textworld.gym
    from alfworld.agents.environment.alfred_tw_env import AlfredDemangler, AlfredInfos
    out = []
    for g in json.load(open(a.out, encoding="utf-8")):
        t = g["task"]
        path = os.path.join(a.data_root, *t.split("/"), "game.tw-pddl")
        env = textworld.gym.make(textworld.gym.register_game(path, textworld.EnvInfos(won=True), max_episode_steps=5,
                                                             wrappers=[AlfredDemangler(), AlfredInfos]))
        obs, _ = env.reset()
        env.close()
        pddl, target = json.load(open(path, encoding="utf-8"))["pddl_problem"], V.parts(t)["object"]
        out.append({"task": t, "goal": A.goal_of(obs), **V.S.initial_state(pddl, target),
                    "two_places": both_places(pddl, target)})
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=0)
    print(len(out), "games; without a goal:", sum(not g["goal"] for g in out), "; object in two places:",
          sum(g["two_places"] for g in out), "; sha256", R.sha256(a.out))
    return 0


def table_rows(seed: int = 0) -> list:
    """The rows of relevance_agent.table_rows for these games and the two walkthrough arms."""
    rows = []
    for g in games():
        task, goal = g["task"], g["goal"]
        ref, retrieved = A.choose_memory(task, goal, "retrieved_task", seed, A.BANK)
        n = A.count_tokens(A.MEMORY_WRAPPER.format(retrieved_exp=ref))
        shown = {"retrieved_task": (retrieved, n, n),
                 "random_same_type": V.draw(task, goal, "random_same_type", seed, A.BANK)}
        me = V.parts(task)
        for arm, (src, tokens, target) in shown.items():
            same = [sum(V.parts(s)[k] == me[k] for s in src) for k in ("type", "object", "destination", "floor_plan")]
            rows.append({**dict(zip(V.FIELDS, (task, arm, *src, tokens, target, f"{tokens / target - 1:.4f}", *same))),
                         **V.exposure(task, src, A.BANK)})
    return rows


def jobs_for(tasks: list, arms: list, repeats: int) -> list:
    """Repeat by repeat; in each, the games in a new random order and the four arms of a game next to each other, so a
    run that ends early still holds complete games in random order."""
    out = []
    for r in range(1, repeats + 1):
        rng = random.Random(A._h(PROGRAM, "order", r))
        order = list(tasks)
        rng.shuffle(order)
        for t in order:
            mine = list(arms)
            rng.shuffle(mine)
            out += [{"unit": f"cf{r}~{t}", "task": t, "arm": x, "seed": 0} for x in mine]
    return out


def check_jobs(jobs: list) -> None:
    ok, seen = set(units()), set()
    for j in jobs:
        if V.key(j) in seen:
            raise ValueError(f"duplicate job {V.key(j)}")
        seen.add(V.key(j))
        if (j["arm"] not in ARMS or j["task"] not in ok or j["seed"] != 0
                or not re.fullmatch(r"cf[1-9]~" + re.escape(j["task"]), j["unit"])):
            raise ValueError(f"jobs run {ARMS} on the confirmation games only: {j}")


def check_instrument() -> str:
    """The pins of the relevance run, its runner, and the digest of both runners together."""
    if R.sha256(os.path.join(HERE, "relevance_agent.py")) != RELEVANCE_SHA256:
        raise ValueError("relevance_agent.py differs from its pinned sha256")
    units()
    _CHECK()
    return hashlib.sha256((RELEVANCE_SHA256 + R.sha256(os.path.abspath(__file__))).encode()).hexdigest()[:12]


def cmd_batch(a) -> int:
    if not 1 <= a.repeats <= 9:
        sys.exit("--repeats must be 1 to 9")
    jobs = jobs_for(units(), list(ARMS), a.repeats)
    if a.games:
        jobs = jobs[: a.games * len(ARMS)]
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(j) + "\n" for j in jobs)
    print(f"{len(jobs)} jobs -> {a.out}, sha256 {R.sha256(a.out)}")
    return 0


# The relevance runner looks these up when it runs, in this private copy only.
R_UNITS, _CHECK, _LOAD = R.units, V.check_instrument, V.load_table
R.units = units
V.PROGRAM, V.TABLE, V.TABLE_SHA256, V.ALL_ARMS = PROGRAM, TABLE, TABLE_SHA256, ARMS
V.PINS = {**{k: v for k, v in V.PINS.items() if not k.endswith("relevance_blocks.csv")},
          "rule_v2/data/confirm_blocks.csv": TABLE_SHA256}
V.load_table = lambda path=TABLE: _LOAD(path)
V.check_jobs, V.check_instrument, V.table_rows = check_jobs, check_instrument, table_rows
V.RANDOM_ARMS = ("random_same_type",)
_make_card = V.make_card


def make_card(a, runner: str) -> dict:
    """The card of the relevance runner. If the server runs on another machine, this process sees neither its GPU nor
    its weight files: LADDER_SERVER_INFO names a JSON file made there with `gpu`, `model`, `revision` and `sha256`."""
    card = {**_make_card(a, runner), "confirm_agent_sha256": R.sha256(os.path.abspath(__file__)),
            "games_sha256": GAMES_SHA256}
    path = os.environ.get("LADDER_SERVER_INFO")
    if path:
        info = json.load(open(path, encoding="utf-8"))
        if info["model"] != A.CFG["model"] or not info["sha256"]:
            raise ValueError(f"{path} describes {info['model']}, the run uses {A.CFG['model']}")
        card.update(gpu=info["gpu"], server=info, weights={**(card["weights"] or {}), "sha256": info["sha256"],
                                                           "revision": [info["revision"]]})
    elif card["weights"] and "sha256" not in card["weights"]:
        raise ValueError("the server's model folder is not on this machine: set LADDER_SERVER_INFO")
    return card


V.make_card = make_card


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in ("pool", "states", "batch"):
        ap = argparse.ArgumentParser(description="confirmation on unused games")
        sub = ap.add_subparsers(dest="cmd", required=True)
        s = sub.add_parser("pool")
        s.add_argument("--catalogue", required=True)
        s.add_argument("--used", required=True)
        s.add_argument("--out", default=GAMES)
        s.set_defaults(f=cmd_pool)
        s = sub.add_parser("states")
        s.add_argument("--data-root", required=True)
        s.add_argument("--out", default=GAMES)
        s.set_defaults(f=cmd_states)
        s = sub.add_parser("batch")
        s.add_argument("--out", required=True)
        s.add_argument("--repeats", type=int, required=True)
        s.add_argument("--games", type=int, help="only the first N games of the order (technical test)")
        s.set_defaults(f=cmd_batch)
        a = ap.parse_args(argv)
        return a.f(a)
    if argv and argv[0] != "replay" and argv[0] != "status":
        V._STATES.update({g["task"]: {"target": g["target"], "holding": g["holding"]} for g in games()})
    if argv and argv[0] in ("run", "card") and "--max-steps" not in argv:
        argv += ["--max-steps", "50"]
    return V.main(argv)


if __name__ == "__main__":
    sys.exit(main())
