"""Runner for the first-steps test: are two worked examples still needed after the first five steps of a game?
Plan, predictions and decision table: ../FIRST_STEPS_PLAN.md.

Arms, on the 300 RULE-V2 games, 50 steps each:

- `none`, `retrieved_task`: as in RULE-V2, in the relevance test and in the short-memory test;
- `retrieved_first5`: the same two examples in steps 1 to 5. From step 6 on, the prompt is that of `none`.

Round 1 plays every game once in all three arms and gives the answer. Round 2 repeats the two arms with examples, in the same
order of games, with new sampling seeds and as far as the time allows; it only adds an estimate. The rounds differ in the unit
prefix (`first1~`, `first2~`). To end a run by the clock, use `--max-hours` (counted anew at every start) or put a file
`records.jsonl.STOP` next to the records: the running games are finished, no new one starts.

Everything else is `relevance_agent.py`, loaded here as a private copy and not edited: its answers, errors, card, resuming,
status and replay. The model and the settings are fixed by the plan.

    python first_steps_agent.py batch --out batch.jsonl
    python first_steps_agent.py card --batch batch.jsonl --out card.json --max-steps 50
    python first_steps_agent.py run --batch batch.jsonl --card card.json --out records.jsonl --max-steps 50 \\
        --data-root $ALFWORLD_DATA/json_2.1.1                                      # the same command resumes
    python first_steps_agent.py status --batch batch.jsonl --records records.jsonl
    python first_steps_agent.py replay --records records.jsonl --data-root $ALFWORLD_DATA/json_2.1.1
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod            # worker processes look the functions up by module name
    spec.loader.exec_module(mod)
    return mod


M = _load("first_steps_relevance_agent", os.path.join(HERE, "relevance_agent.py"))
A, R = M.A, M.R

SHOWN = 5                              # the examples are in the prompt of this many steps
NEW, FULL, NONE = "retrieved_first5", "retrieved_task", "none"
ARMS = (NONE, NEW, FULL)
ROUNDS = {"first1~": ARMS, "first2~": (NEW, FULL)}
M.PROGRAM = "first-steps-v1"
M.ARMS = M.ALL_ARMS = ARMS
M.PINS = {**M.PINS, "rule_v2/src/relevance_agent.py": "688e5109b2e61d87d845829acb8ba1c31d21407d0f1c49536541918425fde727"}
SETTINGS = {"prompt": "v6", "max_steps": 50, "t_star": 20, "model": "Qwen/Qwen3-4B-Instruct-2507-FP8", "temperature": 0.7,
            "max_tokens": 2048, "min_tokens": 8}

# --- what is shown -------------------------------------------------------------------------------------------------
NOW: dict = {"step": 0, "with": None, "without": None}        # of the episode this process plays
CARD = {"sha256": None}
_SELECT, _CHAT = M.select, M.chat
_SETTINGS, _CARD, _RUN, _EPISODE, _REPLAY_ONE = M.settings, M.make_card, M.cmd_run, M.episode, M.replay_one


def select(task: str, goal: str, arm: str, seed: int, mode: str) -> dict:
    """relevance_agent.select. For the new arm it also notes the end of the prompt with and without the examples."""
    sel = _SELECT(task, goal, FULL if arm == NEW else arm, seed, mode)
    NOW.update(step=0)
    NOW["with"], NOW["without"] = (sel["suffix"], R.suffix(None, mode)) if arm == NEW else (None, None)
    return sel


def chat(prompt: str, seed: int) -> tuple:
    """One call per step. In the new arm the examples are cut out of the prompt from step SHOWN + 1 on."""
    NOW["step"] += 1
    if NOW["with"] is not None and NOW["step"] > SHOWN:
        if not prompt.endswith(NOW["with"]):
            raise RuntimeError("the prompt does not end with the examples")
        prompt = prompt[: -len(NOW["with"])] + NOW["without"]
    return _CHAT(prompt, seed)


# --- jobs ----------------------------------------------------------------------------------------------------------
def jobs_for(tasks: list, games: int | None = None) -> list:
    """Round 1, then round 2. The games are in one seeded random order, the arms of a game next to each other."""
    rng = random.Random(A._h(M.PROGRAM, "order"))
    tasks = list(tasks)
    rng.shuffle(tasks)
    out = []
    for prefix, arms in ROUNDS.items():
        for t in tasks[:games]:
            order = list(arms)
            rng.shuffle(order)
            out += [{"unit": prefix + t, "task": t, "arm": a, "seed": M.TABLE_SEED} for a in order]
    return out


def check_jobs(jobs: list) -> None:
    games, seen = set(R.units()), set()
    for j in jobs:
        if M.key(j) in seen:
            raise ValueError(f"duplicate job {M.key(j)}")
        seen.add(M.key(j))
        prefix = j["unit"].split("~")[0] + "~"
        if j["arm"] not in ROUNDS.get(prefix, ()) or j["task"] not in games or j["unit"] != prefix + j["task"] \
                or j["seed"] != M.TABLE_SEED:
            raise ValueError(f"jobs run {ROUNDS} on the 300 RULE-V2 games with seed {M.TABLE_SEED} only: {j}")


def cmd_batch(a) -> int:
    if a.arms != ",".join(ARMS):
        sys.exit("the plan fixes the arms")
    jobs = jobs_for(R.units(), a.games)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(j) + "\n" for j in jobs)
    print(f"{len(jobs)} jobs -> {a.out}, sha256 {R.sha256(a.out)}")
    return 0


# --- card, run, replay ---------------------------------------------------------------------------------------------
_CHECK = M.check_instrument


def check_instrument() -> str:
    """The pinned files (with relevance_agent.py) are checked there; the digest names this runner."""
    _CHECK()
    return R.sha256(os.path.abspath(__file__))[:12]


def settings(a) -> dict:
    got = _SETTINGS(a)
    if got != SETTINGS:
        sys.exit(f"the plan fixes {SETTINGS}, now {got}")
    return got


def make_card(a, runner: str) -> dict:
    return {**_CARD(a, runner), "runner_sha256": R.sha256(os.path.abspath(__file__)), "shown_steps": SHOWN}


def cmd_run(a) -> int:
    """Every record names the card it was made under, so two runs cannot be mixed. The full answers go next to the records."""
    if a.answers_dir:
        sys.exit("--answers-dir is fixed here: the answers are kept in <out>.answers")
    a.answers_dir, CARD["sha256"] = a.out + ".answers", R.sha256(a.card)
    if any(r["metrics"].get("card_sha256") != CARD["sha256"] for r in M.read_jsonl(a.out)):
        sys.exit(f"config error: {a.out} holds records made under another card; use a new file")
    return _RUN(a)


def episode(job: dict) -> dict:
    """relevance_agent.episode. `memory_steps` is the number of steps in which the agent saw the examples."""
    rec = _EPISODE(job)
    if "error" not in rec:
        n = rec["metrics"]["steps"]
        if NOW["step"] != n:
            return {**{k: rec[k] for k in ("unit", "arm", "seed")}, "kind": "episode",
                    "error": f"{NOW['step']} model calls in {n} steps"}
        rec["metrics"].update(card_sha256=CARD["sha256"],
                              memory_steps={NONE: 0, NEW: min(n, SHOWN), FULL: n}[rec["arm"]])
    return rec


def record_sha(record: dict) -> str:
    return hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()


def replay_one(job: tuple) -> dict:
    """The replay of one record, which names the record it was made from."""
    return {**_REPLAY_ONE(job), "record_sha256": record_sha(job[1])}


for f in (episode, replay_one):
    f.__module__ = M.__name__         # the pool looks them up there
M.settings, M.make_card, M.cmd_run, M.episode, M.replay_one = settings, make_card, cmd_run, episode, replay_one
M.cmd_batch, M.check_jobs, M.check_instrument = cmd_batch, check_jobs, check_instrument
R.select, A.chat = select, chat       # looked up by rule_agent.episode at call time, in this private copy only


if __name__ == "__main__":
    sys.exit(M.main())
