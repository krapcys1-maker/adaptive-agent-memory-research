"""Runner of F2-1 ALFWORLD-API-HAIKU-REP-T20-V1: one batch of (unit, task, arm, seed) jobs -> one JSONL of records.

The episode is study A's (``agent.episode``, the same code object: V6 game loop, HARD + action-only prompts, Haiku
through ``anthropic_client``, ``won`` / ``won_step``, solved = won within T*), run with this study's arm catalogue
(``rep_arms``: none / placebo / retrieved_task / type_only / entity_only on the V5B bank) and this study's episode
length: the function is rebound to a copy of ``agent``'s namespace in which ``arms`` is ``rep_arms`` (as study C does).

- T* = 20 (``--t-star 20``) from the pinned base evidence (``--base-evidence base/base_t20.json``, ``rep_base``:
  SELFBANK-BUILD c1, none, the same games, 216/350 = 0.617 won within 20 steps) instead of a pilot result.
- Episodes run to ``--max-steps`` (30; the prompt never mentions a limit, so the prefix up to step 20 is the episode a
  50-step run would have); ``metrics.max_steps`` = 30 and ``metrics.solved_30`` (descriptive bridge to study A).
- Every record gets ``metrics.stage`` = ``rep-t20``.

    python -X utf8 -m alfworld_api.rep_agent --model claude-haiku-5-5 --batch jobs.jsonl --out out.jsonl \
        --t-star 20 --max-steps 30 --base-evidence base/base_t20.json [--parallel 8]

Environment and exit codes: as ``agent`` (lab contract card API-1; 0 done, 2 configuration, 3 batch cap, 4 halt).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import types
from concurrent.futures import ThreadPoolExecutor, as_completed

from . import agent, rep_arms, rep_base, rep_units
from . import anthropic_client as ac
from .envproxy import EnvProxy
from .v6 import init

MODEL = agent.MODEL
EXIT_CONFIG, EXIT_CAP, EXIT_HALT = agent.EXIT_CONFIG, agent.EXIT_CAP, agent.EXIT_HALT
STAGE = "rep-t20"
T_STAR = rep_base.T_STAR
MAX_STEPS = rep_base.MAX_STEPS
_NS = dict(vars(agent))
_NS["arms"] = rep_arms
# A's episode code, unchanged, looking up ``arms.select`` in this study's catalogue
episode = types.FunctionType(agent.episode.__code__, _NS, "episode", agent.episode.__defaults__,
                             agent.episode.__closure__)


def make_context(t_star, max_steps, base_evidence) -> agent.Context:
    probs = rep_units.all_problems()
    if probs:
        raise ValueError(f"F2-1 unit list fails its checks: {probs[:3]}")
    if t_star != T_STAR or max_steps != MAX_STEPS or not base_evidence:
        raise ValueError(f"F2-1 runs with --t-star {T_STAR} --max-steps {MAX_STEPS} --base-evidence <file>")
    rep_base.load_result(base_evidence)
    return agent.Context(False, T_STAR, rep_units.EXPERIMENT, rep_units.load(), rep_arms.ARMS, max_steps=MAX_STEPS)


def main(argv: list[str] | None = None, environ=None, env_factory=None) -> int:
    environ = os.environ if environ is None else environ
    agent._touch_spend(environ)
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--model", required=True)
    ap.add_argument("--batch", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--t-star", type=int)
    ap.add_argument("--max-steps", type=int)
    ap.add_argument("--base-evidence")
    ap.add_argument("--parallel", type=int, default=agent.DEFAULT_PARALLEL)
    a = ap.parse_args(argv)
    key = environ.get(ac.KEY_ENV, "")

    def say(msg: str, err: bool = False) -> None:
        print(msg.replace(key, "<key>") if key else msg, file=sys.stderr if err else sys.stdout, flush=True)

    if a.model != MODEL:
        say(f"config error: --model {a.model!r} is not this instrument's model {MODEL!r}", True)
        return EXIT_CONFIG
    if not 1 <= a.parallel <= agent.MAX_PARALLEL:
        say(f"config error: --parallel must be 1..{agent.MAX_PARALLEL}", True)
        return EXIT_CONFIG
    try:
        client = ac.from_env(a.model, environ)
    except ac.ConfigError as e:
        say(f"config error: {e}", True)
        return EXIT_CONFIG
    try:
        ctx = make_context(a.t_star, a.max_steps, a.base_evidence)
        jobs = [json.loads(x) for x in open(a.batch, encoding="utf-8") if x.strip()]
        for j in jobs:
            agent.check_job(j, ctx)
        if len({(j["unit"], j["arm"], j["seed"]) for j in jobs}) != len(jobs):
            raise ValueError("duplicate (unit, arm, seed) in the batch")
        init()
        rep_arms.load_bank()
    except (ValueError, OSError, RuntimeError, KeyError) as e:
        say(f"config error: {e}", True)
        return EXIT_CONFIG
    agent._below_normal()
    local = threading.local()
    proxies: list = []
    plock = threading.Lock()
    factory = env_factory or EnvProxy

    def run(job):
        if not hasattr(local, "env"):
            local.env = factory()
            with plock:
                proxies.append(local.env)
        if client.spend.halted:
            return {"unit": job["unit"], "arm": job["arm"], "seed": job["seed"], "error": "batch halted", "stop": True}
        r = episode(job, ctx, client, local.env)
        if "error" not in r:
            r["metrics"] = agent.fit_metrics({**r["metrics"], "stage": STAGE})
        return r

    ok = errors = 0
    lock = threading.Lock()
    try:
        with ThreadPoolExecutor(a.parallel) as pool, open(a.out, "a", encoding="utf-8") as f:
            for fut in as_completed([pool.submit(run, j) for j in jobs]):
                r = fut.result()
                with lock:
                    if "error" in r:
                        errors += 1
                        say(f"episode error {json.dumps(r)}", True)
                        continue
                    f.write(json.dumps(r) + "\n")
                    f.flush()
                    os.fsync(f.fileno())
                    ok += 1
    finally:
        for p in proxies:
            p.close()
    sp = client.spend
    say(json.dumps({"stage": STAGE, "records": ok, "errors": errors, "spent_usd": round(sp.spent, 6),
                    "cap_usd": sp.cap, "spend_lines": sp.lines, "halted": sp.halted}))
    if sp.halted:
        return EXIT_CAP if sp.halted.startswith("batch cap") else EXIT_HALT
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
