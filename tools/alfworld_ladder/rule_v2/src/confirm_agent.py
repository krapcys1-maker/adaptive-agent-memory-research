"""Runner for the confirmation on games we never used: ../CONFIRM_PLAN.md.

It is `relevance_agent.py` (unchanged: same prompt, samplers, error handling, card and replay) with another list of
games. Arms: `none`, `placebo`, `random_same_type`, `retrieved_task`. A game is played three times per arm; repeat r has
the unit prefix `cf<r>~`, which gives every answer another sampling seed. The shown walkthroughs stay the same.

    python confirm_agent.py pool --out games.json                           # how the list of games was drawn
    python confirm_agent.py states --out games.json --data-root $ALFWORLD_DATA/json_2.1.1    # goals and start places
    python confirm_agent.py blocks --tokenizer <model folder>/tokenizer.json --out ../data/confirm_blocks.csv
    python confirm_agent.py batch --out batch.jsonl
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
UNUSED = os.path.join(DATA, "confirm_unused.txt")         # train games that no study of ours played, showed or reserved
REPEATS = 3
VLLM = "0.33.0"
FILES_SHA256 = "c3abcf9076e3c8a90f528362fa1fa1705f392addc63eff239db1b84ea553f7df"  # the 285 game files: another ALFWorld archive is refused
FIXED = {"prompt": "v6", "t_star": 20, "max_steps": 50, "temperature": 0.7, "max_tokens": 2048, "min_tokens": 8}
# the two models of the plan: revision, digests of the weight files, and what the server must have been started with
MODELS = {
    "Qwen/Qwen3-4B-Instruct-2507-FP8": {
        "revision": "8591804019c8b22094c3b5b4454e0edc05dffc98",
        "sha256": {"model.safetensors": "b6154d74332140fd6dfbfbe70bbb3650dd6955861132bd59dda6789e6322b485"},
        "server_args": {}},
    "Qwen/Qwen3.5-9B": {
        "revision": "c202236235762e1c871ad0ccb60c8ee5ba337b9a",
        "sha256": {
            "model.safetensors-00001-of-00004.safetensors":
                "db6f444b43d318c92f360a13a25561a6a65b10c0631b8ed305a426dbaa6c380e",
            "model.safetensors-00002-of-00004.safetensors":
                "31c7d7e2dd5d207840b31cc59083c8f4c4718959149e0358c0364052bb9a0330",
            "model.safetensors-00003-of-00004.safetensors":
                "7ec36ba3a4176a44c3c0876ad80c56a2f70c84bf008d82e9501df642f17dadec",
            "model.safetensors-00004-of-00004.safetensors":
                "b62b0c4cd7e44edee103ee8f4fe225f246d5e768e07bfd5f25b63a8aa1fdd0c6"},
        "server_args": {"--max-model-len": "16384", "--default-chat-template-kwargs": '{"enable_thinking": false}'}},
}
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


def draw_pool(unused: list, taken: set) -> list:
    """One random unused game from every goal-and-room family that is neither in the bank nor among the 300 games."""
    by = collections.defaultdict(list)
    for t in unused:
        if not re.fullmatch(r"[a-z_]+-[A-Za-z]+-[A-Za-z]+-[A-Za-z]+-\d+/trial_T\d+_\d+_\d+", t):
            raise ValueError(f"not a game: {t}")
        if fam(t) not in taken and fam(t).split("-")[0] not in SKIP_TYPES:
            by[fam(t)].append("train/" + t)
    rng = random.Random(POOL_SEED)
    return [rng.choice(sorted(by[f])) for f in sorted(by)]


def pool() -> list:
    taken = {json.loads(x)["family"] for x in open(R.V6_BANK, encoding="utf-8") if x.strip()}
    return draw_pool(open(UNUSED, encoding="utf-8").read().split(), taken | {fam(t) for t in R_UNITS()})


def cmd_pool(a) -> int:
    tasks = pool()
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


def jobs_for(tasks: list, arms: list, repeats: int = REPEATS) -> list:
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
                or not re.fullmatch(r"cf[1-3]~" + re.escape(j["task"]), j["unit"])):
            raise ValueError(f"jobs run {ARMS} on the confirmation games only: {j}")


def check_instrument() -> str:
    """The pins of the relevance run, its runner, and the digest of both runners together."""
    if R.sha256(os.path.join(HERE, "relevance_agent.py")) != RELEVANCE_SHA256:
        raise ValueError("relevance_agent.py differs from its pinned sha256")
    units()
    _CHECK()
    return hashlib.sha256((RELEVANCE_SHA256 + R.sha256(os.path.abspath(__file__))).encode()).hexdigest()[:12]


def batch_text(jobs: list) -> str:
    return "".join(json.dumps(j) + "\n" for j in jobs)


def cmd_batch(a) -> int:
    jobs = jobs_for(units(), list(ARMS))
    if a.games is not None:
        if not 1 <= a.games <= len(units()):
            sys.exit(f"--games must be 1 to {len(units())}")
        jobs = jobs[: a.games * len(ARMS)]
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(batch_text(jobs))
    print(f"{len(jobs)} jobs -> {a.out}, sha256 {R.sha256(a.out)}")
    return 0


def record_digest(rec: dict) -> str:
    return hashlib.sha256(json.dumps(rec, sort_keys=True).encode()).hexdigest()


def check_files(data_root: str) -> None:
    h = hashlib.sha256()
    for t in units():
        h.update(R.sha256(os.path.join(data_root, *t.split("/"), "game.tw-pddl")).encode())
    if h.hexdigest() != FILES_SHA256:
        raise ValueError(f"the game files in {data_root} are not the ones of the plan ({h.hexdigest()})")


def cmd_run(a) -> int:
    """The unchanged run, for one process at a time and one card per set of output files: the records, the errors and
    the log of starts belong to the card whose digest is in <out>.card."""
    import fcntl
    try:
        check_files(a.data_root)
        lock = open(a.out + ".lock", "w")                       # released when this process ends
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        mine, mark = R.sha256(a.card), a.out + ".card"
        if os.path.exists(mark):
            if open(mark, encoding="utf-8").read().strip() != mine:
                raise ValueError(f"{a.out} belongs to another card: use a new file")
        elif any(os.path.exists(a.out + x) for x in V.LOGS):
            raise ValueError(f"{a.out} or its logs exist without their card: use a new file")
        else:
            with open(mark, "w", encoding="utf-8") as f:
                f.write(mine + "\n")
    except BlockingIOError:
        sys.exit(f"config error: another process is writing {a.out}")
    except (ValueError, OSError) as e:
        sys.exit(f"config error: {e}")
    return _RUN(a)


def cmd_replay(a) -> int:
    """The unchanged replay; then every line gets the digest of the record it belongs to."""
    check_files(a.data_root)
    before, path = [record_digest(r) for r in V.read_jsonl(a.records)], a.records + ".replay.jsonl"
    code, recs = _REPLAY(a), V.read_jsonl(a.records)
    if [record_digest(r) for r in recs] != before:
        raise ValueError("the records changed during the replay")
    done = V.read_jsonl(path)
    if [(r["unit"], r["arm"]) for r in recs] != [(r["unit"], r["arm"]) for r in done]:
        raise ValueError("the replay does not follow the records")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps({**d, "record_sha256": record_digest(r)}) + "\n" for d, r in zip(done, recs))
    return code


# The relevance runner looks these up when it runs, in this private copy only.
R_UNITS, _CHECK, _LOAD, _REPLAY, _RUN = R.units, V.check_instrument, V.load_table, V.cmd_replay, V.cmd_run
R.units = units
V.PROGRAM, V.TABLE, V.TABLE_SHA256, V.ALL_ARMS = PROGRAM, TABLE, TABLE_SHA256, ARMS
V.PINS = {**{k: v for k, v in V.PINS.items() if not k.endswith("relevance_blocks.csv")},
          "rule_v2/data/confirm_blocks.csv": TABLE_SHA256}
V.load_table = lambda path=TABLE: _LOAD(path)
V.check_jobs, V.check_instrument, V.table_rows = check_jobs, check_instrument, table_rows
V.RANDOM_ARMS = ("random_same_type",)
V.cmd_replay, V.cmd_run = cmd_replay, cmd_run
_make_card, _check_card = V.make_card, V.check_card


def make_card(a, runner: str) -> dict:
    """The card of the relevance runner, for one of the two models of the plan and its fixed settings only. If the
    server runs on another machine, this process sees neither its GPU nor its weight files: LADDER_SERVER_INFO names a
    JSON file written there from the live server, with `gpu`, `gpu_id`, `model`, `revision`, `sha256`, `args` and
    `versions`. It has to be written again before every start."""
    model = A.CFG["model"]
    if model not in MODELS:
        raise ValueError(f"the plan has no model {model}")
    want, now = MODELS[model], V.settings(a)
    if {k: now[k] for k in FIXED} != FIXED:
        raise ValueError(f"the plan fixes {FIXED}, this run has {now}")
    if os.environ.get("LADDER_EPISODE_TIMEOUT"):
        raise ValueError("unset LADDER_EPISODE_TIMEOUT: a short limit would remove long, mostly lost games")
    card = {**_make_card(a, runner), "confirm_agent_sha256": R.sha256(os.path.abspath(__file__)),
            "games_sha256": GAMES_SHA256, "server": None}
    if card["served_models"] != [model]:
        raise ValueError(f"the server offers {card['served_models']}, not {model}")
    if card["vllm_version"] != VLLM:
        raise ValueError(f"the plan fixes vLLM {VLLM}, the server has {card['vllm_version']}")
    path = os.environ.get("LADDER_SERVER_INFO")
    if path:
        info = json.load(open(path, encoding="utf-8"))
        if info["model"] != model:
            raise ValueError(f"{path} describes {info['model']}, the run uses {model}")
        seen = (card["weights"] or {}).get("sha256")
        if seen and seen != info["sha256"]:
            raise ValueError(f"{path} is out of date: the model files here have other digests")
        card.update(gpu=info["gpu"], server={k: info[k] for k in ("gpu", "gpu_id", "args", "versions")},
                    weights={**(card["weights"] or {}), "sha256": info["sha256"], "revision": [info["revision"]]})
        args = info["args"]
        for flag, value in want["server_args"].items():
            if [args[i + 1:i + 2] for i, x in enumerate(args) if x == flag] != [[value]]:
                raise ValueError(f"the server must be started with {flag} {value} once")
        if [x for x in args if x.startswith(("--quantization", "-q", "--dtype"))]:
            raise ValueError("the plan uses the precision stored in the model: no --dtype, no --quantization")
    elif want["server_args"]:
        raise ValueError(f"{model} needs LADDER_SERVER_INFO, so that the way the server was started is checked")
    w = card["weights"] or {}
    if w.get("sha256") != want["sha256"] or w.get("revision") != [want["revision"]]:
        raise ValueError(f"the weights are not the ones of the plan: {w}")
    return card


def check_card(a, runner: str) -> None:
    """As in the relevance runner, and the same GPU and server settings when a run is resumed."""
    _check_card(a, runner)
    with open(a.card, encoding="utf-8") as f:
        card = json.load(f)
    now = V.make_card(a, runner)
    for k in ("gpu", "server", "confirm_agent_sha256", "games_sha256"):
        if card.get(k) != now[k]:
            raise ValueError(f"{k} differs from {a.card}: it has {card.get(k)}, now {now[k]}")


V.make_card, V.check_card = make_card, check_card


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in ("pool", "states", "batch"):
        ap = argparse.ArgumentParser(description="confirmation on unused games")
        sub = ap.add_subparsers(dest="cmd", required=True)
        s = sub.add_parser("pool")
        s.add_argument("--out", required=True)
        s.set_defaults(f=cmd_pool)
        s = sub.add_parser("states")
        s.add_argument("--data-root", required=True)
        s.add_argument("--out", required=True, help="the file `pool` wrote; compare the result with the frozen list")
        s.set_defaults(f=cmd_states)
        s = sub.add_parser("batch")
        s.add_argument("--out", required=True)
        s.add_argument("--games", type=int, help="only the first N games of the order (technical test)")
        s.set_defaults(f=cmd_batch)
        a = ap.parse_args(argv)
        return a.f(a)
    if argv and argv[0] != "replay" and argv[0] != "status":
        V._STATES.update({g["task"]: {"target": g["target"], "holding": g["holding"]} for g in games()})
    if argv and argv[0] in ("run", "card") and not any(x.startswith("--max") and "steps" in x for x in argv):
        argv += ["--max-steps", "50"]
    return V.main(argv)


if __name__ == "__main__":
    sys.exit(main())
