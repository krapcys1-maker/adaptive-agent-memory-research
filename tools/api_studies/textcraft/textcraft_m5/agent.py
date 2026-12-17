"""TextCraft M5 agent: one batch of (unit, arm, seed) jobs -> one JSONL of results, against a local vLLM server.

Model: Qwen/Qwen3-4B-Instruct-2507-FP8 (local vLLM, no paid API). Sampling as the ALFWorld ladder envelope (V5B/V6/W2):
temperature 0.7, max_tokens 2048, min_tokens 8, format reminder in every arm, at most 50 steps, history of the last
50 (observation, action) pairs, k = 2, request seed = sha256(unit, arm, seed, step).

Prompt of every step = TextCraft base prompt (with history) + ``experience_memory.prompt_suffix(block)``, the
suffix obtained from the package API anew at every step. The block is compared once with the instrument's own
rendering (``instrument_render``); at every step the package suffix is compared byte for byte with the instrument's
suffix (``instrument_render.suffix``) and the prompt sent must equal base + instrument suffix. The base prompt (task,
history, observation) is the agent's own and common to both sides by construction: ``prompt_parity_steps`` counts
the steps at which the PACKAGE PART was recomputed and checked, not independent checks of the base. A difference at
ANY step ends the episode as an error (``PromptParityError``); the lab retries it and a second failure stops the
measurement. A parity failure is never recorded as a result.

Before the first step the block is checked against its arm contract (``arms.BLOCK_CONTRACTS`` /
``CONTROL_BLOCK_CONTRACTS``); a breach is an error (``ContractError``), never a result. Every record carries the
version and the tree digest of the experience_memory package it ran with (``textcraft_m5.EM_MANIFEST``).

    python -m textcraft_m5.agent --batch jobs.jsonl --out out.jsonl --data-dir <pool dir> --recipes <minecraft dir> \
        --measured-units instrument/measured_units.json
    python -m textcraft_m5.agent --length-check instrument/length_check.json --data-dir ... --recipes ...
        (CPU, tokenizer only; also writes instrument/measured_units.json, exclusion rule X of arms.py)

Lab copy 2026-12-02 (manual assembly, owner order; base = commit 8c50988, K0P lessons added):
- arms none / placebo / experience_memory (mismatched_target is not in the catalogue, arms.ARMS);
- parser rule fixed before the data (B127 option A, as K0P): ONE tolerant tag rule for every arm (``action`` in any
  letter case or ``acción``/``accion``, opening and closing tags may differ, spaces inside the brackets). The format
  counters stay STRICT (``untagged_not_truncated``, ``invalid_no_action_tag``, ``tag_variant_*``);
  ``tolerant_recovered`` counts the steps the tolerant rule recovered;
- every step without a strict ``<action>`` pair or with an action the environment rejects is classified by
  ``action_tag.py`` (copy of the coordinator's module, B127): exact counters ``tag_variant_<variant>`` in metrics and the
  FULL answer in a side file ``runs/invalid_responses/<arm>/<sha256(unit)[:16]>-s<seed>.json`` (file name and sha256
  in metrics); ``no_think_answers`` = steps whose answer has no ``<think>``;
- pilot mode (``--pilot``): only the pool's pilot units and only the arm ``none`` are accepted, records carry
  ``metrics.pilot = true``; without ``--pilot`` a pilot unit is refused (the lab's batch carries no pilot flag);
- revision 3 (coordinator, calibration): the program's units are ALL measured TEST units of the pool (main 200 +
  reserve 105, split order) that pass rule X (``instrument/measured_units.json``: ``units.json`` minus
  rule X); any other unit is refused;
- ``package_execution`` {name, version, commit, artifact_sha256, calls, arm} in every experience_memory record;
- an episode longer than ``TEXTCRAFT_EPISODE_TIMEOUT`` (5400 s) is an error (retried by the lab), never a result.
"""
from __future__ import annotations

import argparse
import functools
import json
import os
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import experience_memory as em

from . import EM_MANIFEST, action_tag
from . import instrument_render as ir
from .arms import ARMS, CONTROL_ARMS, LENGTH_CHECK_SEEDS, ContractError, Instrument, block_contract, check_contract
from .env import Task, TextCraftEnv
from .pins import sha256
from .pool import load_pool

ROOT_DIR = Path(__file__).resolve().parents[1]
RUNS_DIR = Path(os.environ.get("TEXTCRAFT_RUNS_DIR") or (ROOT_DIR / "runs"))
PILOT_ARMS = ("none",)
METRICS_MAX_BYTES = 3800          # the lab keeps at most 4000 bytes of metrics per record (measure.MAX_METRICS_BYTES)
from .recipes import World, load_recipes, recipes_digest

CFG = {
    "base_url": os.environ.get("TEXTCRAFT_VLLM", "http://127.0.0.1:8001"),
    "model": os.environ.get("TEXTCRAFT_MODEL", "Qwen/Qwen3-4B-Instruct-2507-FP8"),
    "temperature": 0.7,
    "max_tokens": 2048,
    "min_tokens": 8,
    "format_reminder": True,
    "max_steps": 50,
    "history_length": 50,
    "k": 2,
}

COMMANDS_LINE = ("Your admissible actions are commands of these forms: 'get <count> <item>' (raw items only), "
                 "'craft <count> <item> using <count> <ingredient>, <count> <ingredient>' (a crafting command, or a "
                 "whole multiple of one) and 'inventory'.")
TEMPLATE_NO_HIS = """
You are an expert agent playing TextCraft, a text game in which you craft Minecraft items.
Your current observation is: {current_observation}
""" + COMMANDS_LINE + "\n"
TEMPLATE = """
You are an expert agent playing TextCraft, a text game in which you craft Minecraft items. Your task is to: {task_description}
Prior to this step, you have already taken {step_count} step(s). Below are the most recent {history_length} observations and the corresponding actions you took: {action_history}
You are now at step {current_step} and your current observation is: {current_observation}
""" + COMMANDS_LINE + "\n"


class PromptParityError(RuntimeError):
    """The package prompt differs from the instrument's own rendering: the episode is an error, never a result."""


class ServerError(RuntimeError):
    """The model server failed on every attempt: the episode is an error (the lab retries it)."""


def base_prompt(task: Task, hist: list[tuple[str, str]], cur: str) -> str:
    if not hist:
        return TEMPLATE_NO_HIS.format(current_observation=cur)
    recent = hist[-CFG["history_length"]:]
    start = len(hist) - len(recent)
    ah = "\n".join(f"[Observation {start + j + 1}: '{o}', Action {start + j + 1}: '{a}']" for j, (o, a) in enumerate(recent))
    return TEMPLATE.format(task_description=task.goal, step_count=len(hist), history_length=len(recent),
                           action_history=ah, current_step=len(hist) + 1, current_observation=cur)


def classify_answer(text: str, finish_reason) -> dict:
    """V6 counters: truncated = stopped at max_tokens; untagged_not_truncated = no complete <action> pair otherwise."""
    truncated = finish_reason == "length"
    untagged = re.search(r"<action>(.*?)</action>", text, re.S) is None
    return {"truncated": int(truncated), "untagged_not_truncated": int(untagged and not truncated)}


# B127 option A (as K0P), fixed before the data: one tolerant tag rule for every arm.
TOLERANT_TAG = re.compile(r"<\s{0,8}(?:action|acci[oóòöôό]n)\s{0,8}>(.*?)<\s{0,8}/\s{0,8}(?:action|acci[oóòöôό]n)\s{0,8}>",
                          re.S | re.I)
STRICT_TAG = re.compile(r"<action>(.*?)</action>", re.S)


def parse_action(text: str) -> tuple[str, bool]:
    """The last tolerant tag pair (quotes stripped) and whether a STRICT ``<action>...</action>`` pair exists;
    ``("None", ...)`` without any tag pair."""
    m = TOLERANT_TAG.findall(text)
    a = m[-1].strip().strip("'\"").strip() if m else ""
    return (a if a else "None"), STRICT_TAG.search(text) is not None


def request_seed(unit: str, arm: str, seed: int, step: int) -> int:
    return em.stable_hash(unit, arm, seed, step) % (2 ** 31)


def _post(path: str, body: dict, timeout: int) -> dict:
    req = urllib.request.Request(CFG["base_url"] + path, method="POST", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def vllm_chat(prompt: str, seed: int) -> tuple[str, int, int, str | None]:
    """(text, tokens, empty_retries, finish_reason); empty answers retried with a new seed (as V5B/V6)."""
    body = {"model": CFG["model"], "messages": [{"role": "user", "content": prompt}],
            "temperature": CFG["temperature"], "max_tokens": CFG["max_tokens"], "min_tokens": CFG["min_tokens"],
            "seed": seed}
    empty, last_exc = 0, None
    for attempt in range(4):
        try:
            j = _post("/v1/chat/completions", body, 600)
            text = j["choices"][0]["message"]["content"] or ""
            if text.strip():
                return (text, j["usage"]["prompt_tokens"] + j["usage"]["completion_tokens"], empty,
                        j["choices"][0].get("finish_reason"))
            empty += 1
            body["seed"] = seed + 7919 * (attempt + 1)
        except Exception as e:  # noqa: BLE001 - any server failure is retried, then raised as ServerError
            last_exc = e
            time.sleep(5 * (attempt + 1))
    if empty == 0:
        raise ServerError(f"model server failed 4 times: {last_exc!r}"[:200])
    return "", 0, empty, None


@functools.lru_cache(maxsize=200_000)
def vllm_count_tokens(text: str) -> int:
    """Token count with the model's own tokenizer (vLLM ``/tokenize``), as every lab length match."""
    return int(_post("/tokenize", {"model": CFG["model"], "prompt": text}, 60)["count"])


@dataclass
class Context:
    world: World
    inst: Instrument
    tasks: dict[str, Task]
    test_units: frozenset[str]
    pilot_units: frozenset[str]
    oracle: dict[str, em.Trajectory]
    pilot_mode: bool = False


def load_context(data_dir: str | Path, recipes_dir: str | Path, count_tokens: Callable[[str], int], *,
                 measured_units: str | Path | None = None, pilot_mode: bool = False) -> Context:
    """The pool, the recipe world (its digest must equal the pool manifest's) and the instrument. With
    ``measured_units`` (written by the length check) only those test units are accepted; every one of them must be a
    test unit of the pool."""
    lp = load_pool(data_dir)
    digest = recipes_digest(recipes_dir)
    if lp.manifest.get("recipes_sha256") != digest:
        raise ValueError(f"recipe set digest {digest[:12]} differs from the pool manifest")
    world = World(load_recipes(recipes_dir))
    test = lp.test
    if measured_units is not None:
        ids = [u["unit"] for u in json.loads(Path(measured_units).read_text(encoding="utf-8"))]
        pool_ids = {t.unit for t in lp.test}
        unknown = [u for u in ids if u not in pool_ids]
        if unknown or len(set(ids)) != len(ids):
            raise ValueError(f"measured units are not distinct test units of the pool: {unknown[:3]}")
        keep = set(ids)
        test = [t for t in lp.test if t.unit in keep]
    ctx = make_context(world, lp.bank, test, lp.pilot, lp.pilot_walkthroughs, count_tokens)
    ctx.pilot_mode = bool(pilot_mode)
    return ctx


def write_length_check(report: dict, out: str | Path, data_dir: str | Path) -> dict:
    """Write the length check and ``measured_units.json`` (next to it: the pool's TEST units minus the excluded
    ones, in split order), bound to the pool by sha256. Refuses a report that does not cover every test unit."""
    out, d = Path(out), Path(data_dir)
    units = json.loads((d / "units.json").read_text(encoding="utf-8"))
    if sorted(report["checked_units"]) != sorted(u["unit"] for u in units):
        raise ValueError("the length check does not cover exactly the pool's test units")
    excluded = report["excluded_units"]
    measured = [u for u in units if u["unit"] not in excluded]
    out.parent.mkdir(parents=True, exist_ok=True)
    mpath = out.parent / "measured_units.json"
    mpath.write_text(json.dumps(measured, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    manifest = json.loads((d / "pool_manifest.json").read_text(encoding="utf-8"))
    rep = {**report, "pool_manifest_sha256": sha256(d / "pool_manifest.json"),
           "units_sha256": sha256(d / "units.json"), "units_file": "units.json",
           "recipes_sha256": manifest.get("recipes_sha256"), "measured_units_file": mpath.name,
           "measured_units_sha256": sha256(mpath), "n_measured": len(measured),
           "em_version": EM_MANIFEST["version"], "em_tree_sha256": EM_MANIFEST["tree_sha256"]}
    out.write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return rep


def make_context(world: World, bank: em.ExperienceBank, test: list[Task], pilot: list[Task],
                 oracle: dict[str, em.Trajectory], count_tokens: Callable[[str], int]) -> Context:
    tasks = {t.unit: t for t in test + pilot}
    if len(tasks) != len(test) + len(pilot):
        raise ValueError("a unit is both a test and a pilot unit")
    return Context(world=world, inst=Instrument(world, bank, count_tokens, k=CFG["k"]), tasks=tasks,
                   test_units=frozenset(t.unit for t in test), pilot_units=frozenset(t.unit for t in pilot),
                   oracle=dict(oracle))


def check_job(job: dict, ctx: Context) -> None:
    """Refuse a job outside the design (raises ValueError): unknown unit or arm, control arms off the pilot, a seed
    that is not a non-negative integer."""
    unit, arm, seed = lab_task(job.get("unit")), job.get("arm"), job.get("seed")
    if not isinstance(seed, int) or isinstance(seed, bool) or seed < 0:
        raise ValueError(f"job seed must be a non-negative integer, got {seed!r}")
    if unit not in ctx.tasks:
        raise ValueError(f"unknown unit {unit!r}")
    if job.get("control") == "positive":
        if arm not in CONTROL_ARMS + ("placebo",):
            raise ValueError(f"arm {arm} is not allowed in a positive-control job")
        if unit not in ctx.pilot_units or unit not in ctx.oracle:
            raise ValueError(f"positive-control job on a unit without a pilot walkthrough: {unit}")
    elif arm not in ARMS:
        raise ValueError(f"unknown arm {arm}; control arms need control=positive")
    elif ctx.pilot_mode:
        if unit not in ctx.pilot_units:
            raise ValueError(f"pilot mode: {unit} is not a pilot unit")
        if arm not in PILOT_ARMS:
            raise ValueError(f"pilot mode: arm {arm} is not a pilot arm {PILOT_ARMS}")
    elif unit not in ctx.test_units:
        raise ValueError(f"{unit} is not a measured test unit (pilot units need --pilot)")


def _evidence(task: Task, won: bool, hist: list, cur: str) -> str:
    obs_after = [h[0] for h in hist[1:]] + [cur]
    last = " ; ".join(f"{a} -> {' '.join(o.split())[:60]}" for o, a in list(zip(obs_after, [h[1] for h in hist]))[-4:])
    return f"goal: {task.goal} | won: {won} | last: {last}"[:500]


def scripted_episode(job: dict, ctx: Context, task: Task, t0: float) -> dict:
    """Rung 0 of the positive control, no model: the unit's expert actions, or 'inventory' every step."""
    env = TextCraftEnv(ctx.world, task, max_steps=CFG["max_steps"])
    env.reset()
    actions = ([s.action for s in ctx.oracle[task.unit].steps] if job["arm"] == "scripted_expert"
               else ["inventory"] * CFG["max_steps"])
    won, done_steps = False, 0
    for a in actions[:CFG["max_steps"]]:
        _o, _r, done, info = env.step(a)
        done_steps += 1
        won = won or bool(info["won"])
        if done:
            break
    return {"unit": task.unit, "arm": job["arm"], "seed": int(job["seed"]), "solved": won, "control": "positive",
            "memory_sources": [], "actions": actions[:done_steps],
            "metrics": {"memory_tokens": 0, "steps": done_steps, "scripted": True,
                        "seconds": round(time.time() - t0, 1)},
            "evidence": f"goal: {task.goal} | won: {won} | scripted {job['arm']}"}


def lab_task(unit):
    """The task key of a lab unit id: '<hash>~textcraft/<item>' -> 'textcraft/<item>' (as
    ``aamr_coord.autolab.measure.task_of``); a bare id is returned unchanged."""
    return unit.split("~", 1)[1] if isinstance(unit, str) and "~" in unit else unit


def episode(job: dict, ctx: Context, chat: Callable[[str, int], tuple] = vllm_chat) -> dict:
    """One episode -> one record, or ``{"error": ...}``. The episode runs on the task key (the request seed and
    the response log use it, as in the pilot); the record keeps the lab's unit id so the lab can match it."""
    rec = _episode({**job, "unit": lab_task(job.get("unit"))}, ctx, chat)
    if isinstance(rec, dict) and "unit" in rec:
        rec["unit"] = job.get("unit")
    return rec


def _episode(job: dict, ctx: Context, chat: Callable[[str, int], tuple] = vllm_chat) -> dict:
    """One episode -> one record, or ``{"error": ...}`` (never a fake result)."""
    t0 = time.time()
    unit, arm, seed = job.get("unit"), job.get("arm"), job.get("seed")
    try:
        check_job(job, ctx)
        task = ctx.tasks[unit]
        control = job.get("control") == "positive"
        if arm in ("scripted_expert", "scripted_null"):
            return scripted_episode(job, ctx, task, t0)
        choice = ctx.inst.choose(task, arm, seed, control=control, oracle=ctx.oracle.get(unit) if control else None)
        if not choice.parity_ok:
            raise PromptParityError(f"{unit} {arm}: package block differs from the instrument rendering")
        bm = ctx.inst.block_metrics(choice)
        breach = check_contract(bm, block_contract(arm, control))
        if breach:
            raise ContractError(f"{unit} {arm} seed {seed}: {'; '.join(breach)}")
        suffix_inst = ir.suffix(choice.instrument_text, CFG["format_reminder"])
        env = TextCraftEnv(ctx.world, task, max_steps=CFG["max_steps"])
        cur, info = env.reset()
        hist: list[tuple[str, str]] = []
        tokens = invalid = no_tag = empty_retries = truncated = untagged_nt = parity_checked = 0
        no_think = recovered = strict_rejected = pkg_calls = 0
        rlog = action_tag.ResponseLog()
        won, bad = False, []
        limit = float(os.environ.get("TEXTCRAFT_EPISODE_TIMEOUT", "5400"))
        for step in range(CFG["max_steps"]):
            if time.time() - t0 > limit:
                raise TimeoutError(f"episode over {limit:.0f} s at step {step}")
            base = base_prompt(task, hist, cur)
            suffix_pkg = em.prompt_suffix(choice.block, format_reminder=CFG["format_reminder"])  # package API, per step
            if suffix_pkg != suffix_inst:
                raise PromptParityError(f"{unit} {arm}: step {step} package suffix differs from the instrument's")
            prompt = base + suffix_pkg
            if prompt != base + suffix_inst or not prompt.endswith(suffix_inst):
                raise PromptParityError(f"{unit} {arm}: step {step} prompt differs from the instrument rendering")
            parity_checked += 1
            pkg_calls += 1
            text, used, n_empty, finish = chat(prompt, request_seed(unit, arm, seed, step))
            tokens += used
            empty_retries += n_empty
            c = classify_answer(text, finish)
            truncated += c["truncated"]
            untagged_nt += c["untagged_not_truncated"]
            no_think += "<think>" not in text
            action, strict_tagged = parse_action(text)
            no_tag += not strict_tagged
            recovered += (not strict_tagged) and action != "None"
            hist.append((cur, action))
            cur, _r, done, info = env.step(action)
            if not info["valid"]:
                invalid += 1
                if len(bad) < 3:
                    bad.append(text[-160:])
            if not strict_tagged or not info["valid"]:
                # every step without a strict pair or with a rejected action: exact tag variant + the full answer
                strict_rejected += 1
                rlog.add(text, len(hist), finish)
            won = won or bool(info["won"])
            if done:
                break
        extra = {"control": "positive"} if control else {}
        metrics = {**bm, "memory_similarity": ctx.inst.memory_similarity(task, choice.sources),
                   "prompt_parity_failures": 0, "prompt_parity_steps": parity_checked,
                   "tokens": tokens, "steps": len(hist), "invalid_actions": invalid,
                   "invalid_no_action_tag": no_tag, "truncated": truncated,
                   "untagged_not_truncated": untagged_nt, "empty_retries": empty_retries,
                   "no_think_answers": no_think, "tolerant_recovered": recovered,
                   "strict_rejected_steps": strict_rejected,
                   **save_invalid_responses(unit, arm, seed, rlog),
                   "invalid_samples": bad, "depth": task.depth, "seconds": round(time.time() - t0, 1),
                   "temperature": CFG["temperature"], "max_tokens": CFG["max_tokens"],
                   "min_tokens": CFG["min_tokens"], "format_reminder": CFG["format_reminder"],
                   "max_steps": CFG["max_steps"], "k": CFG["k"], "model": CFG["model"],
                   "parser": "b127-option-a", "em_version": EM_MANIFEST["version"],
                   "em_tree_sha256": EM_MANIFEST["tree_sha256"]}
        if ctx.pilot_mode:
            metrics["pilot"] = True
        rec = {"unit": unit, "arm": arm, "seed": seed, "solved": won, **extra,
               "memory_sources": choice.sources, "actions": [a for _o, a in hist],
               "metrics": fit_metrics(metrics), "evidence": _evidence(task, won, hist, cur)}
        if arm == "experience_memory" and not control:
            # package API calls of the episode: for_task (1) + prompt_suffix at every step
            rec["package_execution"] = package_execution(1 + pkg_calls, arm)
        return rec
    except Exception as e:  # noqa: BLE001 - a missing result is retried by the lab; never a fake 'solved'
        return {"unit": unit, "arm": arm, "seed": seed, "error": repr(e)[:300]}


def package_execution(calls: int, arm: str) -> dict:
    cert = EM_MANIFEST.get("parity_cert") or {}
    return {"name": "experience_memory", "version": EM_MANIFEST["version"], "commit": cert.get("commit"),
            "artifact_sha256": EM_MANIFEST["tree_sha256"], "calls": int(calls), "arm": arm}


def fit_metrics(metrics: dict) -> dict:
    """Metrics within the lab's per-record limit: ``invalid_samples`` (the full answers are in the side file) is
    shortened first, then dropped, and the cut is marked; counters are never dropped here."""
    def size(m: dict) -> int:
        return len(json.dumps(m))
    if size(metrics) <= METRICS_MAX_BYTES:
        return metrics
    m = dict(metrics)
    m["invalid_samples"] = [s[-60:] for s in m.get("invalid_samples") or []]
    m["invalid_samples_cut"] = True
    if size(m) > METRICS_MAX_BYTES:
        m["invalid_samples"] = []
    return m


def save_invalid_responses(unit: str, arm: str, seed: int, rlog) -> dict:
    """Counters ``tag_variant_*`` (exact) for metrics, and the full answers (action_tag.ResponseLog limits) in
    RUNS_DIR/invalid_responses/<arm>/<sha256(unit)[:16]>-s<seed>.json, replaced atomically (a retried episode leaves
    one file). Returns the metrics to add (file name relative to the instrument root, its sha256, counts)."""
    import hashlib
    m = rlog.metrics()
    responses = m.pop("invalid_responses")
    out = dict(m)
    out["invalid_responses_saved"] = len(responses)
    out["invalid_responses_file"], out["invalid_responses_sha256"] = None, None
    if not responses:
        return out
    rel = f"invalid_responses/{arm}/{hashlib.sha256(str(unit).encode()).hexdigest()[:16]}-s{seed}.json"
    data = json.dumps({"unit": unit, "arm": arm, "seed": seed, "responses": responses},
                      ensure_ascii=False, indent=0).encode("utf-8")
    path = RUNS_DIR / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.tmp{os.getpid()}")
    with open(tmp, "wb") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)
    out["invalid_responses_file"] = "runs/" + rel
    out["invalid_responses_sha256"] = hashlib.sha256(data).hexdigest()
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--batch")
    ap.add_argument("--out")
    ap.add_argument("--length-check", help="write the CPU length check of all test units here (and "
                                           "measured_units.json next to it) and exit")
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--recipes", required=True)
    ap.add_argument("--measured-units", help="instrument/measured_units.json (required for a batch)")
    ap.add_argument("--parallel", type=int, default=24)
    ap.add_argument("--pilot", action="store_true", help="pilot mode: pilot units, arm none only")
    a = ap.parse_args(argv)
    if a.length_check:
        ctx = load_context(a.data_dir, a.recipes, vllm_count_tokens)  # every test unit of the pool
        test = [ctx.tasks[u] for u in sorted(ctx.test_units)]
        pilot = [ctx.tasks[u] for u in sorted(ctx.pilot_units)]
        rep = ctx.inst.length_check(test, LENGTH_CHECK_SEEDS, pilot=pilot, oracle=ctx.oracle)
        rep = write_length_check(rep, a.length_check, a.data_dir)
        print(json.dumps({"summary": rep["summary"], "n_measured": rep["n_measured"],
                          "n_excluded": rep["n_excluded"], "problems": len(rep["problems"])}))
        return 1 if rep["problems"] else 0
    if not (a.batch and a.out and (a.measured_units or a.pilot)):
        ap.error("--batch, --out and --measured-units (or --pilot) are required unless --length-check is given")
    ctx = load_context(a.data_dir, a.recipes, vllm_count_tokens,
                       measured_units=None if a.pilot else a.measured_units, pilot_mode=a.pilot)
    jobs = [json.loads(x) for x in open(a.batch, encoding="utf-8") if x.strip()]
    for j in jobs:
        try:
            check_job(j, ctx)
        except ValueError as e:
            sys.exit(str(e))
    with ThreadPoolExecutor(a.parallel) as pool, open(a.out, "a", encoding="utf-8") as f:
        # written as each episode ends (not in batch order): a killed batch leaves every finished result for salvage
        for fut in as_completed([pool.submit(episode, j, ctx) for j in jobs]):
            r = fut.result()
            if "error" in r:
                print("episode error", r, file=sys.stderr, flush=True)
                continue
            f.write(json.dumps(r) + "\n")
            f.flush()
            os.fsync(f.fileno())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
