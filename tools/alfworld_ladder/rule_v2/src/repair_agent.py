"""The format repair of #466 on the RULE-V2 local-model runner, without editing any earlier file.

    python repair_agent.py run --format-repair 2 --batch batch.jsonl --out records.jsonl \\
        --data-root "$ALFWORLD_DATA/json_2.1.1" --prompt v6 [--parallel 16]
    python repair_agent.py batch ...      # and every other subcommand: rule_agent.py's, unchanged

`rule_agent.py` is loaded unchanged through `../../guarded_run.py`, with its three repairs (an outage is never a game
step, answers with several actions are counted, workers are restarted). The runner files are pinned by SHA-256
elsewhere, so the format repair is put on the loaded module as well:

- An answer without a complete action tag that was not cut off at the token limit (`untagged_not_truncated`) is asked
  again with the same prompt and a new seed, derived from the step's seed and the number of the attempt, at most N
  times (`--format-repair N`, 0 to 3). The first repair answer that is not such an answer is played, also when it is
  cut off: cut answers are part of the agent's budget and are never repaired. The step counts once either way.
- N = 0 runs the same code without any repair, so arms with and without repair go through the same path.
- The runner's own counters (`untagged_not_truncated`, `invalid_actions`, `truncated`, `tokens`) count the answers that
  were played, after repair. Each record adds `format_repair` (N), `untagged_before_repair` (the first answers),
  `repair_calls`, `repaired_steps` (repairs that gave an answer with a tag), `repair_first_answers` (step and text of
  every first answer that was repaired) and `repair_agent` (the SHA-256 of this file, first 12 characters). A repair
  counts in `repaired_steps` when the runner's own test (`classify_answer`) finds a complete tag in the answer played.
- A records file holds one setting: `run` refuses an `--out` with a record made with another N or another version of
  this file (another `repair_agent`).
- Every worker process has the repair. A forked worker gets a copy of it; a worker started with spawn or forkserver
  (Windows, macOS, and Linux from Python 3.14) sets it up again before its first episode.

Plan and decision rule: #466. Tests: tests/test_alfworld_ladder_rule_v2_repair.py.
"""
from __future__ import annotations

import hashlib
import json
import multiprocessing
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LADDER = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, LADDER)
import guarded_run as G  # noqa: E402

with open(os.path.abspath(__file__), "rb") as _f:
    DIGEST = hashlib.sha256(_f.read()).hexdigest()[:12]
MAX_REPAIR = 3
REPAIR = {"n": 0}
STATE: dict = {}
A = None            # the model module of the loaded runner (the V6 agent), set by setup()
INNER = None        # the call that repair_chat repeats: guarded_run's chat, set by setup()


def reset() -> None:
    STATE.update(steps=0, untagged_first=0, calls=0, repaired=0, first=[])


def repair_chat(prompt: str, seed: int) -> tuple:
    """One step's answer, with the format repair. Same signature and return value as the runner's chat."""
    STATE["steps"] += 1
    text, used, empty, finish = INNER(prompt, seed)
    c = A.classify_answer(text, finish)
    STATE["untagged_first"] += c["untagged_not_truncated"]
    if c["untagged_not_truncated"] and REPAIR["n"]:
        STATE["first"].append({"step": STATE["steps"], "answer": text})
        for k in range(1, REPAIR["n"] + 1):
            text, u, e, finish = INNER(prompt, A._h(seed, "repair", k) % (2 ** 31))
            used, empty = used + u, empty + e
            STATE["calls"] += 1
            if not A.classify_answer(text, finish)["untagged_not_truncated"]:
                STATE["repaired"] += not A.classify_answer(text, None)["untagged_not_truncated"]   # tag test only
                break
    return text, used, empty, finish


def episode(job: dict) -> dict:
    """guarded_run's episode, with the repair counts added to the record."""
    reset()
    rec = GUARDED_EPISODE(job)
    if "error" in rec:
        return rec
    m = rec["metrics"]
    if STATE["steps"] != m["steps"]:
        return {**{k: rec[k] for k in ("unit", "arm", "seed")},
                "error": f"{STATE['steps']} answered steps in {m['steps']} steps"}
    m.update(format_repair=REPAIR["n"], untagged_before_repair=STATE["untagged_first"], repair_calls=STATE["calls"],
             repaired_steps=STATE["repaired"], repair_first_answers=STATE["first"], repair_agent=DIGEST)
    return rec


GUARDED_EPISODE = None


def setup(n: int):
    """Load rule_agent.py through guarded_run and put the repair on it. Returns the loaded runner module."""
    global A, INNER, GUARDED_EPISODE
    if not 0 <= n <= MAX_REPAIR:
        raise ValueError(f"--format-repair must be 0 to {MAX_REPAIR}")
    REPAIR["n"] = n
    mod = G.load("rule_v2")
    A, INNER, GUARDED_EPISODE = G.LOADED["api"], G.chat, mod.episode
    A.chat, mod.episode, mod.Pool = repair_chat, episode, pool   # looked up at call time by rule_agent's episode and run
    reset()
    return mod


def _start_worker(n: int, name: str, initializer: str, initargs: tuple) -> None:
    if GUARDED_EPISODE is None:   # a worker started with spawn or forkserver has no repair yet; a forked one has it
        setup(n)
    G._start_worker(name, initializer, initargs)


def pool(processes: int, initializer, initargs: tuple = (), maxtasksperchild: int = G.EPISODES_PER_WORKER):
    """guarded_run's `Pool`, whose workers also set up the repair."""
    return multiprocessing.Pool(processes, _start_worker, (REPAIR["n"], G.LOADED["name"], initializer.__name__, initargs),
                                maxtasksperchild)


def same_setting(out: str, n: int) -> str | None:
    """Why --out cannot take more records with this setting, or None."""
    if not os.path.exists(out):
        return None
    for line in open(out, encoding="utf-8"):
        try:
            m = json.loads(line)["metrics"]
        except (ValueError, KeyError):
            continue
        if m.get("repair_agent") != DIGEST or m.get("format_repair") != n:
            return (f"{out} holds a record made with format_repair={m.get('format_repair')} "
                    f"(repair_agent {m.get('repair_agent')}), not {n} with this file ({DIGEST}); use a new file")
    return None


def main(argv: list | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    n = 0
    if argv and argv[0] == "run":
        if "--format-repair" not in argv:
            sys.exit("run needs --format-repair N (0 to 3)")
        i = argv.index("--format-repair")
        try:
            n = int(argv[i + 1])
        except (IndexError, ValueError):
            sys.exit("--format-repair needs a number from 0 to 3")
        del argv[i:i + 2]
        if not 0 <= n <= MAX_REPAIR:
            sys.exit(f"--format-repair must be 0 to {MAX_REPAIR}")
        if "--out" in argv:
            why = same_setting(argv[argv.index("--out") + 1], n)
            if why:
                sys.exit(why)
    mod = setup(n)
    sys.argv = [G.RUNNERS["rule_v2"], *argv]
    return mod.main() or 0


if __name__ == "__main__":
    sys.exit(main())
