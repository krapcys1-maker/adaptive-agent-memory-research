"""Runner of ALFWORLD-API-HAIKU-RULE-V1: one batch of (unit, task, arm, seed) jobs -> one JSONL of records.

The episode is study A's (``agent.episode``, the same code object as in A and C: V6 game loop, HARD + action-only
prompts, Haiku through ``anthropic_client``, 50 steps, ``won`` / ``won_step`` / ``solved_50``, solved = won within
T*), run with this study's arm catalogue: the function is rebound to a copy of ``agent``'s namespace in which ``arms``
is ``rule_arms`` (as study C does with ``selfbank_arms``). Episodes therefore run exactly as in C.

Configuration (refused with exit 2 and no call otherwise):
- ``--t-star 20 --pilot-result pilot/pilot_result-v2-<sha12>.json --self-build selfbank/build-<sha12>/build_result.json``:
  C's stage-2 checks unchanged (``selfbank_agent.make_context``: A's pilot GO result under pilot rule v2, the GO self
  bank build, the self-bank rule revision v2 and its ceiling guard at T* = 20); the games are C's stage-2 games
  (= A's 300 main games). T* must be 20.
- ``--type-rules rule/type_rules.json``: the frozen rules, sha256 = ``rule_arms.RULES_SHA256``.
Every record gets ``metrics.stage`` = ``rule-v1`` and ``metrics.solved_30`` (won within 30 steps, descriptive).

    python -X utf8 -m alfworld_api.rule_agent --model claude-haiku-5-5 --batch jobs.jsonl --out out.jsonl \
        --t-star 20 --pilot-result pilot/pilot_result-v2-be655487766a.json \
        --self-build selfbank/build-47fc9b14ec39/build_result.json --type-rules rule/type_rules.json [--parallel 8]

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

from . import agent, rule_arms, selfbank_agent, units
from . import anthropic_client as ac
from .envproxy import EnvProxy
from .v6 import init

MODEL = agent.MODEL
EXIT_CONFIG, EXIT_CAP, EXIT_HALT = agent.EXIT_CONFIG, agent.EXIT_CAP, agent.EXIT_HALT
PROGRAM = "ALFWORLD-API-HAIKU-RULE-V1"
EXPERIMENT = "alfworld-api-haiku-rule-v1"
STAGE = "rule-v1"
T_STAR = 20
_NS = dict(vars(agent))
_NS["arms"] = rule_arms
# A's episode code, unchanged, looking up ``arms.select`` in this study's catalogue
episode = types.FunctionType(agent.episode.__code__, _NS, "episode", agent.episode.__defaults__,
                             agent.episode.__closure__)


def make_context(t_star, pilot_result, self_build, type_rules) -> agent.Context:
    if t_star != T_STAR or not pilot_result or not self_build or not type_rules:
        raise ValueError(f"{PROGRAM} runs with --t-star {T_STAR} --pilot-result <A v2 result> --self-build "
                         "<build_result.json> --type-rules <rules>")
    c_ctx, _ = selfbank_agent.make_context(False, t_star, pilot_result, self_build)    # C's stage-2 checks
    _, main_ = units.load()
    if c_ctx.tasks != main_:
        raise ValueError("C's stage-2 games are not A's 300 main games")
    rule_arms.load_rules(type_rules)
    return agent.Context(False, T_STAR, EXPERIMENT, c_ctx.tasks, rule_arms.ARMS)


def finish(r: dict) -> dict:
    m = r["metrics"]
    return agent.fit_metrics({**m, "stage": STAGE,
                              "solved_30": bool(m.get("won") and m.get("won_step") is not None
                                                and m["won_step"] <= 30)})


def main(argv: list[str] | None = None, environ=None, env_factory=None) -> int:
    environ = os.environ if environ is None else environ
    agent._touch_spend(environ)
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--model", required=True)
    ap.add_argument("--batch", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--t-star", type=int)
    ap.add_argument("--pilot-result")
    ap.add_argument("--self-build")
    ap.add_argument("--type-rules")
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
        ctx = make_context(a.t_star, a.pilot_result, a.self_build, a.type_rules)
        jobs = [json.loads(x) for x in open(a.batch, encoding="utf-8") if x.strip()]
        for j in jobs:
            agent.check_job(j, ctx)
        if len({(j["unit"], j["arm"], j["seed"]) for j in jobs}) != len(jobs):
            raise ValueError("duplicate (unit, arm, seed) in the batch")
        init()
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
            r["metrics"] = finish(r)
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
