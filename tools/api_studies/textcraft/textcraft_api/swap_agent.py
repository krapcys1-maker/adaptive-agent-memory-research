"""TEXTCRAFT-API-HAIKU-RT-SWAP agent on the Anthropic API: one batch of (unit, arm, seed) jobs -> one JSONL of results.

Study B's runner (``compound_agent``: EM7's episode ``textcraft_m5.agent.episode`` with the API chat of the 8.12 fix,
``make_compound_chat``, the same client, prompt edit, parser, counters, metrics limit) with three changes:

- data: the SWAPPED pool (``--data-dir data_swap``: bank = expert walkthroughs of EM7's test + pilot targets) and the
  swap units (``--units data_swap/compound/units_<set>.json``: targets from EM7's bank side, ``swap_units``);
- arms: ``swap_arms`` (``retrieved_task`` = B's experience_memory code path renamed, B's placebo and
  mismatched_target on the swapped bank); stage ``p1`` / ``p2`` (pilot) ``none`` + ``placebo``, ``main`` the four;
  ``retrieved_task`` records carry ``package_execution`` (the package API calls: for_task + prompt_suffix per step,
  as EM7 writes it for experience_memory);
- horizon: the environment is ``swap_units.SwapEnv`` (ends at ``horizon`` = ceil(2.0 x expert path); the prompt never
  states a limit). The record's ``solved`` is the PRIMARY score: every target in the inventory at a step <= the unit's
  ``budget`` (ceil(1.25 x expert path), B's score). Extra metrics: ``solved_horizon`` (won by the horizon),
  ``won_step``, ``horizon``, ``horizon_factor``, ``targets_done_at_budget``; ``max_steps`` = the horizon (the episode's
  step limit), ``budget`` = the primary limit.

    python -m textcraft_api.swap_agent --model claude-haiku-5-5 --batch jobs.jsonl --out out.jsonl \
        --data-dir data_swap --recipes <TextCraft dir> --units data_swap/compound/units_<set>.json

Environment and exit codes: as ``textcraft_api.agent`` (lab contract API-1).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from textcraft_m5 import agent as m5
from textcraft_m5.env import TextCraftEnv
from textcraft_m5.pool import load_pool
from textcraft_m5.recipes import World, load_recipes, recipes_digest

from . import anthropic_client as ac
from . import compound_agent as ca
from . import swap_arms as SA
from . import swap_units as U
from . import tokenizer
from .agent import DEFAULT_PARALLEL, EXIT_CAP, EXIT_CONFIG, EXIT_HALT, MODEL, Meter

STAGE_ARMS = {"p1": ("none", "placebo"), "p2": ("none", "placebo"), "main": SA.ARMS}
MAX_PARALLEL = ca.MAX_PARALLEL
_EM7_ENV = TextCraftEnv
_tls = threading.local()


def env_factory(world, task, max_steps: int = 50):
    """The environment EM7's episode builds: ``SwapEnv`` for a swap unit, EM7's otherwise."""
    if isinstance(task, U.SwapTask):
        env = U.SwapEnv(world, task)
        _tls.env = env
        return env
    return _EM7_ENV(world, task, max_steps=max_steps)


def configure_swap(max_tokens: int = ac.MAX_TOKENS) -> dict:
    cfg = ca.configure_compound(max_tokens)          # B's settings (step cap, max_tokens, API metadata)
    cfg.update(max_steps=U.GEN["step_cap"])
    m5.TextCraftEnv = env_factory
    SA.register_arm()
    return cfg


def load_context(data_dir: str | Path, recipes: str | Path, units_path: str | Path, count_tokens):
    """(context, units header): the swapped pool, the recipe world, the swap units (rebuilt and checked)."""
    lp = load_pool(data_dir)
    digest = recipes_digest(recipes)
    if lp.manifest.get("recipes_sha256") != digest:
        raise ValueError(f"recipe set digest {digest[:12]} differs from the pool manifest")
    world = World(load_recipes(recipes))
    header, tasks = U.load_units(units_path, world)
    if header.get("recipes_sha256") != digest:
        raise ValueError("units file built from another recipe set")
    if header.get("stage") not in STAGE_ARMS:
        raise ValueError(f"units file stage {header.get('stage')!r} unknown")
    allowed = set(U.compound_targets(world, lp))
    for t in tasks:
        bad = [x for x in t.targets if x not in allowed]
        if bad:
            raise ValueError(f"{t.unit}: targets outside the depth-3/4 test side of the swapped pool: {bad}")
        if not t.budget <= t.horizon <= U.GEN["step_cap"]:
            raise ValueError(f"{t.unit}: budget {t.budget} / horizon {t.horizon} / step cap {U.GEN['step_cap']}")
    inst = SA.SwapInstrument(world, lp.bank, count_tokens, k=m5.CFG["k"])
    ctx = m5.Context(world=world, inst=inst, tasks={t.unit: t for t in tasks},
                     test_units=frozenset(t.unit for t in tasks), pilot_units=frozenset(), oracle={})
    return ctx, header


def check_job(job: dict, ctx: m5.Context, stage: str) -> None:
    arm = job.get("arm")
    if arm not in STAGE_ARMS[stage]:
        raise ValueError(f"stage {stage}: arm {arm!r} not in {STAGE_ARMS[stage]}")
    if job.get("control") is not None:
        raise ValueError("swap units have no positive-control jobs")
    m5.check_job({**job, "unit": m5.lab_task(job.get("unit"))}, ctx)


def finish(rec: dict, task: U.SwapTask, env: U.SwapEnv, stage: str, set_name: str, meter_metrics: dict) -> dict:
    """The primary score and the swap metrics on EM7's record (module docstring)."""
    won = bool(rec["solved"])
    if won != (env.won_step is not None):
        raise RuntimeError("episode result and environment disagree")
    solved = won and env.won_step <= task.budget
    rec["solved"] = solved
    head = f"goal: {task.goal} | won: {won}"
    ev = str(rec.get("evidence") or "")
    if ev.startswith(head):
        rec["evidence"] = (f"goal: {task.goal} | solved (all targets by step {task.budget}): {solved} | won at step "
                           f"{env.won_step} (horizon {task.horizon})" + ev[len(head):])[:500]
    if rec.get("arm") == SA.TREATMENT:
        rec["package_execution"] = m5.package_execution(1 + int(rec["metrics"]["prompt_parity_steps"]), SA.TREATMENT)
    extra = {"compound": True, "swap": True, "stage": stage, "set": set_name, "rung": task.rung,
             "budget": task.budget, "horizon": task.horizon, "max_steps": task.horizon,
             "step_cap": m5.CFG["max_steps"], "budget_factor": task.budget_factor,
             "horizon_factor": task.horizon_factor, "expert_steps": task.expert_total,
             "n_targets": len(task.targets), "targets_done": env.targets_done(),
             "targets_done_at_budget": env.targets_at_budget, "solved_horizon": won, "won_step": env.won_step,
             "pilot": stage != "main"}
    rec["metrics"] = m5.fit_metrics({**rec["metrics"], **meter_metrics, **extra})
    return rec


def episode(job: dict, ctx: m5.Context, client: ac.Client, stage: str, set_name: str) -> dict:
    meter = Meter()
    _tls.env = None
    try:
        check_job(job, ctx, stage)
    except ValueError as e:
        return {"unit": job.get("unit"), "arm": job.get("arm"), "seed": job.get("seed"), "error": repr(e)[:300]}
    rec = m5.episode(job, ctx, chat=ca.make_compound_chat(client, meter))
    if "error" in rec:
        rec["error"] = client.spend.scrub(str(rec["error"]))
        return rec
    task = ctx.tasks[m5.lab_task(job.get("unit"))]
    env = getattr(_tls, "env", None)
    if not isinstance(env, U.SwapEnv) or env.task is not task:
        return {"unit": job.get("unit"), "arm": job.get("arm"), "seed": job.get("seed"),
                "error": "swap environment not used by the episode"}
    try:
        return finish(rec, task, env, stage, set_name, meter.metrics())
    except (RuntimeError, KeyError, ValueError) as e:
        return {"unit": job.get("unit"), "arm": job.get("arm"), "seed": job.get("seed"), "error": repr(e)[:300]}


def main(argv: list[str] | None = None, environ=None) -> int:
    environ = os.environ if environ is None else environ
    from .agent import _touch_spend
    _touch_spend(environ)
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--model", required=True)
    ap.add_argument("--batch", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--data-dir", required=True, help="data_swap (the swapped pool)")
    ap.add_argument("--recipes", required=True)
    ap.add_argument("--units", required=True, help="data_swap/compound/units_<set>.json")
    ap.add_argument("--max-tokens", type=int, default=ac.MAX_TOKENS)
    ap.add_argument("--parallel", type=int, default=int(environ.get("TEXTCRAFT_PARALLEL") or DEFAULT_PARALLEL),
                    help=f"episodes at once, clamped to 1..{MAX_PARALLEL}")
    a = ap.parse_args(argv)
    key = environ.get(ac.KEY_ENV, "")

    def say(msg: str, err: bool = False) -> None:
        print(msg.replace(key, "<key>") if key else msg, file=sys.stderr if err else sys.stdout, flush=True)

    if a.model != MODEL:
        say(f"config error: --model {a.model!r} is not this instrument's model {MODEL!r}", True)
        return EXIT_CONFIG
    if a.max_tokens not in ca.MAX_TOKENS_ALLOWED:
        say(f"config error: --max-tokens {a.max_tokens} not in {ca.MAX_TOKENS_ALLOWED}", True)
        return EXIT_CONFIG
    try:
        client = ac.from_env(a.model, environ)
    except ac.ConfigError as e:
        say(f"config error: {e}", True)
        return EXIT_CONFIG
    client.max_tokens = a.max_tokens
    configure_swap(a.max_tokens)
    try:
        ctx, header = load_context(a.data_dir, a.recipes, a.units, tokenizer.count_tokens)
        stage, set_name = header["stage"], header["set"]
        jobs = [json.loads(x) for x in open(a.batch, encoding="utf-8") if x.strip()]
        for j in jobs:
            check_job(j, ctx, stage)
    except (ValueError, OSError, RuntimeError, KeyError) as e:
        say(f"config error: {e}", True)
        return EXIT_CONFIG
    ok = errors = 0
    lock = threading.Lock()
    with ThreadPoolExecutor(min(MAX_PARALLEL, max(1, a.parallel))) as pool, open(a.out, "a", encoding="utf-8") as f:
        for fut in as_completed([pool.submit(episode, j, ctx, client, stage, set_name) for j in jobs]):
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
    sp = client.spend
    say(json.dumps({"records": ok, "errors": errors, "spent_usd": round(sp.spent, 6), "cap_usd": sp.cap,
                    "spend_lines": sp.lines, "halted": sp.halted}))
    if sp.halted:
        return EXIT_CAP if sp.halted.startswith("batch cap") else EXIT_HALT
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
