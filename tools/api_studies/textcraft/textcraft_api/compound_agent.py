"""Compound TextCraft agent on the Anthropic API: one batch of (unit, arm, seed) jobs -> one JSONL of results.

The episode is EM7's (``textcraft_m5.agent.episode``: prompt parity at every step, arm contracts, the B127 parser,
every format counter) with the API model call of the 8.12 fix (``textcraft_api.agent.make_chat``: native adaptive
thinking, the one-line prompt edit ``API_PROMPT_EDIT``, refusals re-asked; ``make_compound_chat`` differs only in
tagging an answer stopped at ``max_tokens`` as truncated even when its text is empty). Unchanged here: blocks,
the base prompt, the format reminder, the ``<action>`` contract, the parser and the API client. New:

- the units are compound units (``compound.CompoundTask``) read from one units file (``--units``); every unit is
  rebuilt from its id at load and must equal the file; its targets must be depth-3/4 TEST targets of the pool;
- the environment is ``compound.MultiGoalEnv`` (win = every target in the inventory, done at the unit's budget).
  ``textcraft_m5.agent`` builds its environment through the module name ``TextCraftEnv``; this process rebinds that
  name to a factory that returns ``MultiGoalEnv`` for a compound unit and EM7's ``TextCraftEnv`` for anything else
  (``textcraft_m5/agent.py`` itself is unchanged, byte for byte EM7's). EM7's loop runs at most
  ``CFG["max_steps"]`` = ``compound.GEN["step_cap"]`` steps; the environment ends the episode at the unit's budget;
- the arms of a stage: ``s1`` / ``x`` (calibration) ``none`` only, ``s2`` ``none`` + ``placebo``, ``main`` the four
  EM7 arms. The instrument is ``compound.CompoundInstrument`` (EM7's arms, the unit tree = the union of the targets');
- extra metrics: ``compound``, ``stage``, ``set``, ``rung``, ``budget`` (also written as ``max_steps``), ``step_cap``,
  ``budget_factor``, ``expert_steps``, ``n_targets``, ``targets_done`` (targets in the inventory at the end), ``pilot``.

    python -m textcraft_api.compound_agent --model claude-haiku-5-5 --batch jobs.jsonl --out out.jsonl \
        --data-dir data --recipes <TextCraft dir> --units data/compound/units_<set>.json [--max-tokens 2048|4096]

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
from textcraft_m5.arms import ARMS
from textcraft_m5.env import TextCraftEnv
from textcraft_m5.pool import load_pool
from textcraft_m5.recipes import World, load_recipes, recipes_digest

from . import anthropic_client as ac
from . import compound as C
from . import tokenizer
from .agent import (DEFAULT_PARALLEL, EXIT_CAP, EXIT_CONFIG, EXIT_HALT, MAX_ANSWERS, MODEL, Meter, api_prompt,
                    configure)

STAGE_ARMS = {"s1": ("none",), "x": ("none",), "s2": ("none", "placebo"), "main": tuple(ARMS)}
MAX_TOKENS_ALLOWED = (2048, 4096)          # 4096 only as the rule's explicit change (truncated > 2% in stage 2)
MAX_PARALLEL = 8                           # as instrument A: at most 8 episodes at once (review m3)
_EM7_ENV = TextCraftEnv
_tls = threading.local()


def env_factory(world, task, max_steps: int = 50):
    """The environment EM7's episode builds: ``MultiGoalEnv`` for a compound unit, EM7's otherwise."""
    if isinstance(task, C.CompoundTask):
        env = C.MultiGoalEnv(world, task)
        _tls.env = env
        return env
    return _EM7_ENV(world, task, max_steps=max_steps)


def make_compound_chat(client: ac.Client, meter: Meter):
    """``agent.make_chat`` of the 8.12 fix (unchanged there: the same prompt edit, the same re-asking) with ONE
    difference (review B-2, 2026-12-08): an answer that stopped at ``max_tokens`` ends the step at once with finish
    ``"length"`` even when its text is empty (adaptive thinking used the whole budget). EM7 then counts it as
    ``truncated`` (not ``untagged_not_truncated``, not an empty retry), and ``api_stop_reasons["max_tokens"]`` carries
    it into the rule's truncation share. Any other empty answer or refusal is asked again, at most MAX_ANSWERS."""
    def chat(prompt: str, _seed: int):
        sent = api_prompt(prompt)
        empty = 0
        for _ in range(MAX_ANSWERS):
            a = client.ask(sent)              # BudgetStop / ContractHalt / TransientError -> episode error
            meter.add(a)
            if a.stop_reason == "max_tokens":
                return a.text, a.input_tokens + a.output_tokens, empty, "length"
            if a.stop_reason != "refusal" and a.text.strip():
                return a.text, a.input_tokens + a.output_tokens, empty, a.stop_reason
            empty += 1
        return "", 0, empty, None
    return chat


def configure_compound(max_tokens: int = ac.MAX_TOKENS) -> dict:
    if max_tokens not in MAX_TOKENS_ALLOWED:
        raise ValueError(f"max_tokens {max_tokens} not in {MAX_TOKENS_ALLOWED}")
    cfg = configure()
    cfg.update(max_steps=C.GEN["step_cap"], max_tokens=max_tokens)
    m5.TextCraftEnv = env_factory
    return cfg


def load_context(data_dir: str | Path, recipes: str | Path, units_path: str | Path, count_tokens):
    """(context, units header). The EM7 pool (bank held out against every test and pilot target), the recipe world
    (digest = pool manifest), the compound units (rebuilt and checked)."""
    lp = load_pool(data_dir)
    digest = recipes_digest(recipes)
    if lp.manifest.get("recipes_sha256") != digest:
        raise ValueError(f"recipe set digest {digest[:12]} differs from the pool manifest")
    world = World(load_recipes(recipes))
    header, tasks = C.load_units(units_path, world)
    if header.get("recipes_sha256") != digest:
        raise ValueError("units file built from another recipe set")
    if header.get("stage") not in STAGE_ARMS:
        raise ValueError(f"units file stage {header.get('stage')!r} unknown")
    test_t = {t.target for t in lp.test}
    bank_t = {b.metadata["target"] for b in lp.bank}
    for t in tasks:
        bad = [x for x in t.targets if x not in test_t or x in bank_t or world.depth[x] not in C.GEN["depths"]]
        if bad:
            raise ValueError(f"{t.unit}: targets outside the depth-3/4 test pool: {bad}")
        if t.budget > C.GEN["step_cap"]:
            raise ValueError(f"{t.unit}: budget {t.budget} above the step cap {C.GEN['step_cap']}")
    inst = C.CompoundInstrument(world, lp.bank, count_tokens, k=m5.CFG["k"])
    ctx = m5.Context(world=world, inst=inst, tasks={t.unit: t for t in tasks},
                     test_units=frozenset(t.unit for t in tasks), pilot_units=frozenset(), oracle={})
    return ctx, header


def check_job(job: dict, ctx: m5.Context, stage: str) -> None:
    arm = job.get("arm")
    if arm not in STAGE_ARMS[stage]:
        raise ValueError(f"stage {stage}: arm {arm!r} not in {STAGE_ARMS[stage]}")
    if job.get("control") is not None:
        raise ValueError("compound units have no positive-control jobs")
    m5.check_job({**job, "unit": m5.lab_task(job.get("unit"))}, ctx)


def episode(job: dict, ctx: m5.Context, client: ac.Client, stage: str, set_name: str) -> dict:
    meter = Meter()
    _tls.env = None
    try:
        check_job(job, ctx, stage)
    except ValueError as e:
        return {"unit": job.get("unit"), "arm": job.get("arm"), "seed": job.get("seed"), "error": repr(e)[:300]}
    rec = m5.episode(job, ctx, chat=make_compound_chat(client, meter))
    if "error" in rec:
        rec["error"] = client.spend.scrub(str(rec["error"]))
        return rec
    task = ctx.tasks[m5.lab_task(job.get("unit"))]
    env = getattr(_tls, "env", None)
    if not isinstance(env, C.MultiGoalEnv) or env.task is not task:
        return {"unit": job.get("unit"), "arm": job.get("arm"), "seed": job.get("seed"),
                "error": "compound environment not used by the episode"}
    extra = {"compound": True, "stage": stage, "set": set_name, "rung": task.rung, "budget": task.budget,
             "max_steps": task.budget, "step_cap": m5.CFG["max_steps"], "budget_factor": task.budget_factor,
             "expert_steps": task.expert_total, "n_targets": len(task.targets), "targets_done": env.targets_done(),
             "pilot": stage != "main"}
    rec["metrics"] = m5.fit_metrics({**rec["metrics"], **meter.metrics(), **extra})
    return rec


def main(argv: list[str] | None = None, environ=None) -> int:
    environ = os.environ if environ is None else environ
    from .agent import _touch_spend
    _touch_spend(environ)
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--model", required=True)
    ap.add_argument("--batch", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--recipes", required=True)
    ap.add_argument("--units", required=True, help="data/compound/units_<set>.json")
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
    if a.max_tokens not in MAX_TOKENS_ALLOWED:
        say(f"config error: --max-tokens {a.max_tokens} not in {MAX_TOKENS_ALLOWED}", True)
        return EXIT_CONFIG
    try:
        client = ac.from_env(a.model, environ)
    except ac.ConfigError as e:
        say(f"config error: {e}", True)
        return EXIT_CONFIG
    client.max_tokens = a.max_tokens
    configure_compound(a.max_tokens)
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
