"""Runner for the one confirmation on ALFWorld `valid_unseen`: ../UNSEEN_PLAN.md.

It is `confirm_agent.py` (unchanged: same models, settings, card, error handling and replay) with the 134 games of
`valid_unseen` and one more arm, the task-type rule of RULE-V2 (`type_rule`). The prediction, the claims and this code
are fixed while the games are still closed.

    python unseen_agent.py unseal --approved "<who, when>" --data-root $ALFWORLD_DATA/json_2.1.1 --tokenizer <model folder>/tokenizer.json
    python unseen_agent.py batch --out batch.jsonl
    python unseen_agent.py card|run|status|replay ...                      # as in confirm_agent.py

`unseal` is the only command that opens the games before the run. It runs once, after the maintainer approved it, and
writes ../data/unseen_games.json and ../data/unseen_blocks.csv, from a clean checkout of origin/main only. Every attempt that
reaches the games leaves a line in ../data/unseen_attempts.jsonl. All three are committed before the first episode. No
other command works before that.
"""
from __future__ import annotations

import argparse
import collections
import glob
import hashlib
import importlib.util
import json
import os
import random
import re
import subprocess
import sys
from multiprocessing import get_context

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
_spec = importlib.util.spec_from_file_location("unseen_confirm_agent", os.path.join(HERE, "confirm_agent.py"))
C = importlib.util.module_from_spec(_spec)
_old, sys.dont_write_bytecode = sys.dont_write_bytecode, True
_spec.loader.exec_module(C)
sys.dont_write_bytecode = _old
V, R, A = C.V, C.R, C.A

PROGRAM = "unseen-v1"
ARMS = ("none", "placebo", "type_rule", "random_same_type", "retrieved_task")
SPLIT = "valid_unseen"
GAMES = os.path.join(DATA, "unseen_games.json")           # written by `unseal`
TABLE = os.path.join(DATA, "unseen_blocks.csv")           # written by `unseal`
ATTEMPTS = os.path.join(DATA, "unseen_attempts.jsonl")    # a line before and a line after every attempt to open the games
PREDICTION = os.path.join(DATA, "unseen_prediction.json")
PREDICTION_SHA256 = "c56874533e9455f2edbdc55545c5e1d43ef48d2248a9eafce2a886c418ec2f2a"
CONFIRM_SHA256 = "622e1182a43c80215861d99628abfa9714c55a6f8c5911cd28894d1319abd372"
TOKENIZER_SHA256 = "aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4"     # Qwen3-4B: it measures the pairs
# games per task type as published: ALFWorld paper (arXiv 2010.03768), Table 1, column "unseen"
PUBLISHED = {"pick_and_place_simple": 24, "look_at_obj_in_light": 18, "pick_clean_then_place_in_recep": 31,
             "pick_heat_then_place_in_recep": 23, "pick_cool_then_place_in_recep": 21, "pick_two_obj_and_place": 17}

# the plan and the analysis: their digests go into the list of games, and the reports refuse other versions
FIXED_FILES = ("UNSEEN_PLAN.md", "src/unseen_analysis.py", "src/confirm_analysis.py")

_DOC: dict = {}


def task_type(task: str) -> str:
    return task.split("/")[1].split("-")[0]


def room(task: str) -> str:
    return task.split("/")[1].rsplit("-", 1)[1]


def check_prediction() -> None:
    if R.sha256(PREDICTION) != PREDICTION_SHA256:
        raise ValueError(f"{PREDICTION} differs from its pinned sha256")


def opened() -> dict:
    """What `unseal` wrote. The digest of the list goes into the card; the list holds the digests of everything else."""
    if not _DOC:
        check_prediction()
        if not os.path.exists(GAMES):
            raise ValueError(f"{SPLIT} is still closed: {GAMES} does not exist")
        with open(GAMES, encoding="utf-8") as f:
            doc = json.load(f)
        if doc["prediction_sha256"] != PREDICTION_SHA256 or doc["blocks_sha256"] != R.sha256(TABLE):
            raise ValueError("the list of games belongs to another prediction or another table of shown pairs")
        C.GAMES_SHA256, C.FILES_SHA256 = R.sha256(GAMES), doc["files_sha256"]
        _DOC.update(doc)
    return _DOC


def games() -> list:
    return opened()["games"]


def file_digests() -> dict:
    return {f: R.sha256(os.path.join(os.path.dirname(HERE), *f.split("/"))) for f in FIXED_FILES}


def check_fixed_files() -> None:
    changed = [f for f, h in file_digests().items() if opened()["fixed_files_sha256"].get(f) != h]
    if changed:
        raise ValueError(f"changed since the games were opened: {changed}")


def check_instrument() -> str:
    """The pins of the earlier runners, the opened list, and the digest of all runners together."""
    if R.sha256(os.path.join(HERE, "confirm_agent.py")) != CONFIRM_SHA256:
        raise ValueError("confirm_agent.py differs from its pinned sha256")
    opened()
    return hashlib.sha256((_CHECK() + R.sha256(os.path.abspath(__file__))).encode()).hexdigest()[:12]


def jobs_for(tasks: list, arms: list, repeats: int = C.REPEATS) -> list:
    """As in confirm_agent.py: repeat by repeat, games in random order, the arms of a game next to each other."""
    out = []
    for r in range(1, repeats + 1):
        rng = random.Random(A._h(PROGRAM, "order", r))
        order = list(tasks)
        rng.shuffle(order)
        for t in order:
            mine = list(arms)
            rng.shuffle(mine)
            out += [{"unit": f"vu{r}~{t}", "task": t, "arm": x, "seed": 0} for x in mine]
    return out


def check_jobs(jobs: list) -> None:
    ok, seen = set(C.units()), set()
    for j in jobs:
        if V.key(j) in seen:
            raise ValueError(f"duplicate job {V.key(j)}")
        seen.add(V.key(j))
        if (j["arm"] not in ARMS or j["task"] not in ok or j["seed"] != 0
                or not re.fullmatch(r"vu[1-3]~" + re.escape(j["task"]), j["unit"])):
            raise ValueError(f"jobs run {ARMS} on the opened games only: {j}")


# confirm_agent.py and relevance_agent.py look these up when they run, in this private copy only
_CHECK = V.check_instrument
C.PROGRAM, C.ARMS, C.games, C.jobs_for, C.check_jobs = PROGRAM, ARMS, games, jobs_for, check_jobs
V.PROGRAM, V.ALL_ARMS, V.TABLE = PROGRAM, ARMS, TABLE
V.PINS = {k: v for k, v in V.PINS.items() if not k.endswith("confirm_blocks.csv")}       # this run has its own table
V.load_table = lambda path=TABLE: C._LOAD(path)
V.check_jobs, V.check_instrument = check_jobs, check_instrument


# --- opening the games, once --------------------------------------------------------------------------------------
def find_games(data_root: str) -> list:
    """Names only. The filter is the one of ALFWorld: no movable receptacles and no sliced objects."""
    out = [f"{SPLIT}/" + "/".join(p.replace(os.sep, "/").split("/")[-3:-1])
           for p in glob.glob(os.path.join(data_root, SPLIT, "*", "*", "game.tw-pddl"))]
    return sorted(t for t in out if "movable" not in t and "Sliced" not in t)


def read_game(data_root: str, task: str) -> dict:
    """The goal line, as the agent sees it, and the kinds of places that hold the goal's object at the start."""
    import textworld
    import textworld.gym
    from alfworld.agents.environment.alfred_tw_env import AlfredDemangler, AlfredInfos
    path = os.path.join(data_root, *task.split("/"), "game.tw-pddl")
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    env = textworld.gym.make(textworld.gym.register_game(path, textworld.EnvInfos(won=True), max_episode_steps=5,
                                                         wrappers=[AlfredDemangler(), AlfredInfos]))
    obs, _ = env.reset()
    env.close()
    target = V.parts(task)["object"]
    return {"task": task, "goal": A.goal_of(obs), **V.S.initial_state(doc["pddl_problem"], target),
            "two_places": C.both_places(doc["pddl_problem"], target), "solvable": doc.get("solvable") is True}


def check_games(found: list) -> None:
    """Stop before anything is written if a game cannot be played as the plan says."""
    rules = R.load_rules()
    known = {json.loads(x)["task"] for x in open(R.V6_BANK, encoding="utf-8") if x.strip()} | set(C.R_UNITS())
    with open(C.GAMES, encoding="utf-8") as f:
        known |= {g["task"] for g in json.load(f)}
    same = {room(g["task"]) for g in found} & {room(t) for t in known}
    if same:
        raise ValueError(f"rooms {sorted(same)} are also in the bank or in our earlier games")
    bad = [g["task"] for g in found if not g["goal"] or not g["solvable"]
           or R.rule_derive.classify(g["goal"], rules) != task_type(g["task"])]
    if bad:
        raise ValueError(f"no goal, not solvable, or a goal that no single rule matches: {bad}")


def merged_commit() -> str:
    """HEAD of this checkout, if nothing in it differs from a commit that is already in origin/main."""
    def git(*x):
        return subprocess.run(["git", "-C", HERE, *x], capture_output=True, text=True)
    head, state = git("rev-parse", "HEAD"), git("status", "--porcelain", "--untracked-files=all")
    if head.returncode or state.returncode:
        raise ValueError(f"git does not work here: {(head.stderr + state.stderr).strip()[:200]}")
    if state.stdout.strip():
        raise ValueError(f"the checkout has changes that are not committed: {state.stdout.strip()[:200]}")
    if git("merge-base", "--is-ancestor", "HEAD", "origin/main").returncode:
        raise ValueError(f"{head.stdout.strip()} is not in origin/main")
    return head.stdout.strip()


def log_attempt(**what) -> None:
    with open(ATTEMPTS, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps({"utc": V._now(), **what}) + "\n")


def cmd_unseal(a) -> int:
    """Open the games. A refusal before the first look at their names leaves no trace; from there on every attempt is
    logged. The log makes the checkout differ from origin/main, so a failed attempt is published before the next one."""
    check_prediction()
    if R.sha256(a.tokenizer) != TOKENIZER_SHA256:
        sys.exit("nothing opened: not the tokenizer of the plan")
    if os.path.exists(GAMES) or os.path.exists(TABLE):
        sys.exit("the games were opened before: the list is never made twice")
    try:
        commit = merged_commit()
    except ValueError as e:
        sys.exit(f"nothing opened: {e}")
    try:                                                 # before the first look: what is missing here costs nothing then
        import alfworld  # noqa: F401
        import textworld  # noqa: F401
        from tokenizers import Tokenizer
        tok, pool = Tokenizer.from_file(a.tokenizer), get_context("fork").Pool
    except (ImportError, ValueError) as e:
        sys.exit(f"nothing opened: this needs Linux or WSL with alfworld, textworld and tokenizers ({e})")
    log_attempt(event="start", approved=a.approved, commit=commit)
    try:
        code = open_games(a, tok, pool, commit)
    except BaseException as e:                           # also Ctrl-C and sys.exit: the log says how the attempt ended
        log_attempt(event="end", list_written=False, reason=f"{type(e).__name__}: {e}"[:500])
        raise
    log_attempt(event="end", list_written=True, games_sha256=R.sha256(GAMES))
    return code


def open_games(a, tok, pool, commit: str) -> int:
    """Their goals, start places and file digests, and the pairs of walkthroughs to be shown."""
    tasks = find_games(a.data_root)
    n = dict(collections.Counter(task_type(t) for t in tasks))
    if n != PUBLISHED:
        sys.exit(f"nothing opened: the names give {n}, the plan expects {PUBLISHED}")
    A.count_tokens = lambda text: len(tok.encode(text).ids)
    A.init("unused", R.V6_BANK, None)
    try:
        with pool(8, maxtasksperchild=V.EPISODES_PER_WORKER) as p:
            found = p.starmap(read_game, [(a.data_root, t) for t in tasks], chunksize=1)
        check_games(found)
    except ValueError as e:
        sys.exit(f"nothing written: {e}")
    _DOC.update(games=found)                                             # table_rows reads the list from here
    V._STATES.update({g["task"]: g for g in found})
    text = V.table_text(C.table_rows())
    files = hashlib.sha256()
    for t in tasks:
        files.update(R.sha256(os.path.join(a.data_root, *t.split("/"), "game.tw-pddl")).encode())
    with open(TABLE, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    with open(GAMES, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"approved": a.approved, "opened_utc": V._now(), "commit": commit, "fixed_files_sha256": file_digests(),
                   "prediction_sha256": PREDICTION_SHA256, "files_sha256": files.hexdigest(), "blocks_sha256": R.sha256(TABLE), "games": found}, f, indent=0)
    print(f"{len(found)} games, {len({V.family(t) for t in tasks})} goals and rooms, rooms "
          f"{dict(collections.Counter(map(room, tasks)))}, object in two places {sum(g['two_places'] for g in found)}")
    print(f"{GAMES} sha256 {R.sha256(GAMES)}\n{TABLE} sha256 {R.sha256(TABLE)}\ncommit both and {ATTEMPTS} before the first episode")
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in ("unseal", "batch", "card", "run", "status", "replay"):
        sys.exit("commands: unseal, batch, card, run, status, replay")
    if argv[0] == "unseal":
        s = argparse.ArgumentParser(prog="unseen_agent.py unseal")
        s.add_argument("--approved", required=True, help="who approved opening the games, and when")
        s.add_argument("--data-root", required=True)
        s.add_argument("--tokenizer", required=True, help="tokenizer.json of Qwen3-4B, as for confirm_blocks.csv")
        return cmd_unseal(s.parse_args(argv[1:]))
    try:
        opened()
    except ValueError as e:
        sys.exit(f"config error: {e}")
    return C.main(argv)


if __name__ == "__main__":
    sys.exit(main())
