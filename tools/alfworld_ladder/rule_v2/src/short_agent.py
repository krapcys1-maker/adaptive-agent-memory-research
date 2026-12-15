"""Runner for the short-memory test: can a rule and one sentence about usual places replace two worked examples?
Plan, predictions and decision table: ../SHORT_PLAN.md.

Arms, played in one interleaved run on the 300 RULE-V2 games, 50 steps each:

- `none`, `type_rule_bare`, `retrieved_task`: as in RULE-V2 and in the relevance test;
- `rule_places_bare`: the block of `type_rule_bare` plus the place sentence of #404 (@kangtegong), word for word. No
  filler. The two games whose object the bank never takes get no sentence, so they show the rule alone.

Everything else is `relevance_agent.py`, loaded here as a private copy and not edited: its answers, errors, card, resuming,
status and replay. The episodes get their own unit prefix and so their own sampling seeds.

    python short_agent.py batch --out batch.jsonl
    python short_agent.py card --batch batch.jsonl --out card.json --max-steps 50
    python short_agent.py run --batch batch.jsonl --card card.json --out records.jsonl --max-steps 50 \\
        --data-root $ALFWORLD_DATA/json_2.1.1                                      # the same command resumes
    python short_agent.py status --batch batch.jsonl --records records.jsonl
    python short_agent.py replay --records records.jsonl --data-root $ALFWORLD_DATA/json_2.1.1
"""
from __future__ import annotations

import importlib.util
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


M = _load("short_relevance_agent", os.path.join(HERE, "relevance_agent.py"))
P = _load("short_place_lists", os.path.join(HERE, "place_lists.py"))
A, R, S = M.A, M.R, M.S

NEW = "rule_places_bare"
ARMS = ("none", "type_rule_bare", NEW, "retrieved_task")
PREFIX = "short1~"
M.PROGRAM = "short-v1"
M.ARMS = M.ALL_ARMS = ARMS
M.PINS = {**M.PINS,
          "rule_v2/src/relevance_agent.py": "688e5109b2e61d87d845829acb8ba1c31d21407d0f1c49536541918425fde727",
          "rule_v2/src/place_lists.py": "77e2f163f1e25e480b93387ad3cf7a71719f783b96c700f8195a568ed221dc95",
          "rule_v2/data/place_lists.json": "8f45689c30932363df447b628b27454dc284553f2a9a81bd35afa019792a9f9a"}
LISTS = P.load()
_SELECT = M.select


def object_of(task: str) -> str:
    return S.target_and_dest(task)[0]


def select(task: str, goal: str, arm: str, seed: int, mode: str) -> dict:
    """relevance_agent.select, plus the rule with the place sentence."""
    sel = _SELECT(task, goal, "type_rule_bare" if arm == NEW else arm, seed, mode)
    if arm != NEW:
        return sel
    sentence = P.sentence(LISTS, object_of(task))
    sel["metrics"]["place_types"] = P.places(LISTS, object_of(task))
    if sentence is None:
        return sel
    rule = A.wrap([R.STATE["rules"][sel["metrics"]["rule_type"]]["text"]])
    if sel["block"] != rule:
        raise RuntimeError("type_rule_bare is not the rule alone")
    sel["block"] = A.wrap([R.STATE["rules"][sel["metrics"]["rule_type"]]["text"] + "\n" + sentence])
    sel["suffix"] = R.suffix(sel["block"], mode)
    sel["memory_tokens"] = A.count_tokens(sel["suffix"])
    sel["metrics"]["content_tokens"] = A.count_tokens(sel["block"])
    return sel


def jobs_for(tasks: list, arms: list, seed: int = M.TABLE_SEED) -> list:
    """The order of `relevance_agent.jobs_for` (games in a seeded random order, arms of a game together), own prefix."""
    rng = random.Random(A._h(M.PROGRAM, "order"))
    tasks = list(tasks)
    rng.shuffle(tasks)
    out = []
    for t in tasks:
        order = list(arms)
        rng.shuffle(order)
        out += [{"unit": PREFIX + t, "task": t, "arm": a, "seed": seed} for a in order]
    return out


def check_jobs(jobs: list) -> None:
    games, seen = set(R.units()), set()
    for j in jobs:
        if M.key(j) in seen:
            raise ValueError(f"duplicate job {M.key(j)}")
        seen.add(M.key(j))
        if j["arm"] not in ARMS or j["task"] not in games or j["unit"] != PREFIX + j["task"] or j["seed"] != M.TABLE_SEED:
            raise ValueError(f"jobs run {ARMS} on the 300 RULE-V2 games with seed {M.TABLE_SEED} only: {j}")


_CHECK = M.check_instrument


def check_instrument() -> str:
    """The pinned files (with relevance_agent.py) are checked there; the digest names this runner."""
    _CHECK()
    return R.sha256(os.path.abspath(__file__))[:12]


_SETTINGS, _CARD = M.settings, M.make_card


def settings(a) -> dict:
    if (a.max_steps, a.t_star, a.prompt) != (50, 20, "v6"):
        sys.exit("the plan fixes --max-steps 50, --t-star 20 and --prompt v6")
    return _SETTINGS(a)


def make_card(a, runner: str) -> dict:
    return {**_CARD(a, runner), "runner_sha256": R.sha256(os.path.abspath(__file__))}


M.settings, M.make_card = settings, make_card
M.jobs_for, M.check_jobs, M.check_instrument = jobs_for, check_jobs, check_instrument
R.select = select                 # looked up by rule_agent.episode at call time, in this private copy only


if __name__ == "__main__":
    sys.exit(M.main())
