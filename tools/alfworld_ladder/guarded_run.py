"""Run a ladder runner with three repairs, without editing its file.

    python guarded_run.py v6 --batch batch.jsonl --out records.jsonl --data-root $ALFWORLD_DATA/json_2.1.1
    python guarded_run.py rule_v2 run --batch batch.jsonl --out records.jsonl --data-root $ALFWORLD_DATA/json_2.1.1

The first argument names the runner: `ladder` (agent.py), `v5b`, `v6`, `rule_v2` (rule_agent.py) or `stale`
(stale_agent.py). Everything after it goes to that runner unchanged. The runner files are pinned by SHA-256 in published
packages and in other instruments, so the repairs are put on the loaded module:

- An outage is never a game step. A runner tries an answer four times. When empty answers and server failures are mixed,
  it goes on with an empty action, and the outage becomes a lost game (found by @2018cx, #241). Here the episode ends as
  an error and gets no record. Four empty answers from a working server are the model's own and stay a step.
- `multi_action_answers` counts the answers with more than one complete <action> pair. The runner silently plays the last
  pair (found by @2018cx, #240), and it still does: what is played does not change. `multi_action_conflicts` counts the
  answers whose pairs differ.
- Each worker process is restarted after 20 episodes. TextWorld keeps a 34.7 MB library copy per loaded game until the
  process exits, which can fill the disk in a long run (found by @kangtegong, #388).

Prompts, seeds, memory blocks and scoring are the runner's. Each record names this file's digest in
`metrics.guarded_run`. `relevance_agent.py` has its own version of these repairs and is not run through this file.
"""
from __future__ import annotations

import hashlib
import importlib.util
import multiprocessing
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RUNNERS = {"ladder": "agent.py", "v5b": "v5b/src/agent.py", "v6": "v6/src/agent.py",
           "rule_v2": "rule_v2/src/rule_agent.py", "stale": "rule_v2/src/stale_agent.py"}
ATTEMPTS = 4                      # tries per answer in every runner's `chat`
EPISODES_PER_WORKER = 20
_PAIR = re.compile(r"<action>(.*?)</action>", re.S)
with open(os.path.abspath(__file__), "rb") as _f:
    DIGEST = hashlib.sha256(_f.read()).hexdigest()[:12]

LOADED: dict = {}                 # the one runner of this process: name, module, core, api, chat, episode
COUNT = {"multi": 0, "conflict": 0}


def load(name: str):
    """Load the runner and put the repairs on it. `core` is the module that plays episodes, `api` the one that calls the
    model: rule_agent.py calls the V6 `chat`, and stale_agent.py plays the episodes of rule_agent.py."""
    if LOADED:
        if LOADED["name"] != name:
            raise RuntimeError(f"this process already runs {LOADED['name']}")
        return LOADED["module"]
    spec = importlib.util.spec_from_file_location(f"guarded_{name}", os.path.join(HERE, *RUNNERS[name].split("/")))
    mod = importlib.util.module_from_spec(spec)
    old, sys.dont_write_bytecode = sys.dont_write_bytecode, True     # no __pycache__ in folders pinned file by file
    spec.loader.exec_module(mod)
    sys.dont_write_bytecode = old
    core = mod.R if name == "stale" else mod
    api = core.A if name in ("rule_v2", "stale") else core
    LOADED.update(name=name, module=mod, core=core, api=api, chat=api.chat, episode=core.episode)
    api.chat, core.episode, mod.Pool = chat, episode, pool
    return mod


def chat(prompt: str, seed: int) -> tuple:
    text, used, empty, finish = LOADED["chat"](prompt, seed)
    if not text.strip() and empty < ATTEMPTS:
        raise LOADED["api"].ServerError(f"no answer in {ATTEMPTS} tries: {empty} empty, {ATTEMPTS - empty} failed")
    pairs = {" ".join(x.split()).lower() for x in _PAIR.findall(text)}
    COUNT["multi"] += len(_PAIR.findall(text)) > 1
    COUNT["conflict"] += len(pairs) > 1
    return text, used, empty, finish


def episode(job: dict) -> dict:
    COUNT.update(multi=0, conflict=0)
    rec = LOADED["episode"](job)
    if "error" not in rec:
        rec["metrics"]["guarded_run"] = DIGEST
        if not rec["metrics"].get("scripted"):                       # scripted arms ask no model
            rec["metrics"].update(multi_action_answers=COUNT["multi"], multi_action_conflicts=COUNT["conflict"])
    return rec


def _start_worker(name: str, initializer: str, initargs: tuple) -> None:
    load(name)                    # a spawned worker starts without the runner, a forked one already has it
    getattr(LOADED["core"], initializer)(*initargs)


def pool(processes: int, initializer, initargs: tuple = (), maxtasksperchild: int = EPISODES_PER_WORKER):
    """The runner's `Pool`. The initializer travels by name, because a spawned worker cannot import the loaded runner."""
    return multiprocessing.Pool(processes, _start_worker, (LOADED["name"], initializer.__name__, initargs), maxtasksperchild)


def main(argv: list | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] not in RUNNERS:
        sys.exit(f"usage: guarded_run.py {{{','.join(RUNNERS)}}} <arguments of that runner>")
    sys.argv = [RUNNERS[argv[0]], *argv[1:]]
    return load(argv[0]).main() or 0


if __name__ == "__main__":
    sys.exit(main())
