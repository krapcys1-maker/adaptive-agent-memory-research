"""ALFWorld API agent (ALFWORLD-API-HAIKU-HARD): one batch of (unit, task, arm, seed) jobs -> one JSONL of records.

Windows Python runs the agent (model calls, prompts, arms, parser, records); the ALFWorld game runs on the CPU in WSL
(``env_server.py`` through ``envproxy``; one server per worker thread, ``nice -n 10``). No model server, no GPU.

The game loop is V6's (``instr/src/agent.py`` ``episode``): the same step templates, history (50), parser
(``parse_action``: last <action>...</action>, matched case-insensitively to the game's admissible commands; anything
else is sent to the game as typed and counted invalid), counters (``classify_answer``: ``truncated``,
``untagged_not_truncated``; ``invalid_actions``, ``invalid_no_action_tag``, ``empty_retries``) and 50 steps. Changed
against V6 (every arm alike): HARD mode + the ANT-CEIL-2 action-only suffix (``prompts``); the model is Claude Haiku 5.5
through ``anthropic_client`` (thinking disabled, effort medium, max_tokens 2048, API default sampling, no seed); the
blocks are counted with the local Qwen3 tokenizer (same counts as V6's vLLM ``/tokenize``).

Answers: an empty answer or a refusal (``stop_reason: refusal``, partial text discarded) is asked again, at most
``MAX_ANSWERS`` answers per step (counted in ``empty_retries``; refusals also in ``api_refusals`` and
``api_refusal_categories`` by ``stop_details.category``). A step whose every answer was refused or empty sends "None"
to the game (counted untagged, as V6's empty answer).

Outcome: every episode runs to 50 steps (or until won); ``metrics.won`` / ``won_step`` (1-based step of the win) /
``solved_50``; ``solved`` = won within ``T*`` steps (``metrics.t_star``; the prompt never mentions a limit, so the
prefix up to T* is the same episode). Pilot (``--pilot``): pilot units, arms none/placebo, T* = 50. Main:
``--t-star N --pilot-result <file>`` (the GO result of the pilot rule in force, which must name the same T*; since
revision v2 of 8.12 that is pilot/pilot_rule_v2.json and its result pilot/pilot_result-v2-<sha12>.json, T* = 20).

    python -X utf8 -m alfworld_api.agent --model claude-haiku-5-5 --batch jobs.jsonl --out out.jsonl \
        (--pilot | --t-star N --pilot-result pilot/pilot_result-v2-<sha12>.json) [--parallel 8]

Environment (lab contract, ``anthropic_client``): ANTHROPIC_API_KEY, AAMR_API_MODEL, AAMR_USD_CAP_BATCH,
AAMR_SPEND_FILE (created before anything else). Exit codes: 0 batch done; 2 bad configuration or job (no call made);
3 the batch cap stopped the batch; 4 contract halt. Episode errors are not records (the lab retries them).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from . import anthropic_client as ac
from . import arms, prompts, tokenizer, units
from .envproxy import EnvProxy
from .v6 import A, init

MODEL = "claude-haiku-5-5"
MAX_ANSWERS = 4
MAX_PARALLEL = 8                      # owner rule: at most 8 parallel loops
DEFAULT_PARALLEL = 8
MAX_STEPS = 50
HISTORY = 50
PILOT_T_STAR = 50
T_GRID = (12, 15, 20, 25, 30, 40, 50)
EPISODE_LIMIT_S = 5400.0
MAX_METRICS_BYTES = 3900              # the lab keeps metrics up to 4000 bytes (measure.MAX_METRICS_BYTES)
EXIT_CONFIG, EXIT_CAP, EXIT_HALT = 2, 3, 4
ROOT = Path(__file__).resolve().parents[1]


class Meter:
    """API counters of one episode."""

    def __init__(self) -> None:
        self.answers = self.attempts = self.http_429 = self.tin = self.tout = 0
        self.usd = 0.0
        self.step0: int | None = None
        self.stops: Counter = Counter()
        self.refusal_categories: Counter = Counter()
        self.models: set[str] = set()

    def add(self, a: ac.Answer) -> None:
        self.answers += 1
        self.attempts += a.attempts
        self.http_429 += a.http_429
        self.tin += a.input_tokens
        self.tout += a.output_tokens
        self.usd += a.usd
        self.stops[str(a.stop_reason)] += 1
        if a.stop_reason == "refusal":
            self.refusal_categories[str(a.refusal_category or "unknown")[:40]] += 1
        self.models.add(a.model)
        if self.step0 is None:
            self.step0 = a.input_tokens

    def metrics(self) -> dict:
        return {"api_model": ",".join(sorted(self.models)) or None, "api_answers": self.answers,
                "api_attempts": self.attempts, "api_http_429": self.http_429, "api_input_tokens": self.tin,
                "api_output_tokens": self.tout, "api_usd": round(self.usd, 6), "api_step0_input_tokens": self.step0,
                "api_stop_reasons": dict(sorted(self.stops.items())), "api_refusals": self.stops.get("refusal", 0),
                "api_refusal_categories": dict(sorted(self.refusal_categories.items())),
                "thinking": ac.THINKING["type"], "effort": ac.EFFORT, "api_version": ac.API_VERSION,
                "seed_used": False, "sampling": "API default (no temperature/top_p/top_k sent)",
                "count_tokenizer": f"qwen3-local {tokenizer.TOKENIZER_SHA256[:12]}"}


def make_chat(client: ac.Client, meter: Meter):
    """chat(prompt) -> (text, empty_retries, finish_reason). Empty or refused answers are asked again (bounded)."""
    def chat(prompt: str):
        empty = 0
        for _ in range(MAX_ANSWERS):
            a = client.ask(prompt)            # BudgetStop / ContractHalt / TransientError -> episode error
            meter.add(a)
            if a.stop_reason != "refusal" and a.text.strip():
                return a.text, empty, ("length" if a.stop_reason == "max_tokens" else a.stop_reason)
            empty += 1
        return "", empty, None
    return chat


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def fit_metrics(m: dict) -> dict:
    """Keep the metrics under the lab's size limit: shorten, then drop the invalid-answer samples, then the per-step
    reference hashes (never a counter)."""
    m = dict(m)
    if len(json.dumps(m)) > MAX_METRICS_BYTES:
        m["invalid_samples"] = [s[-80:] for s in m.get("invalid_samples") or []]
    for k in ("invalid_samples", "reference_prompt_sha256", "prompt_sha256", "api_refusal_categories"):
        if len(json.dumps(m)) <= MAX_METRICS_BYTES:
            break
        m[k] = [] if k == "invalid_samples" else ({} if k == "api_refusal_categories" else None)
    return m


class Context:
    def __init__(self, pilot: bool, t_star: int, experiment: str, tasks: list[str], arm_set: tuple):
        self.pilot, self.t_star, self.experiment = pilot, int(t_star), experiment
        self.tasks, self.task_set, self.arms = list(tasks), set(tasks), tuple(arm_set)


def check_job(job: dict, ctx: Context) -> None:
    """Refuse (ValueError) any job outside this program: unit, task, arm, seed."""
    if not isinstance(job, dict):
        raise ValueError("job is not an object")
    unit, task, arm, seed = job.get("unit"), job.get("task"), job.get("arm"), job.get("seed")
    if not isinstance(unit, str) or not isinstance(task, str):
        raise ValueError(f"job without unit/task: {job!r}"[:200])
    if units.task_of(unit) != task:
        raise ValueError(f"{unit}: unit id does not end with its task")
    if "~" in unit and unit != units.lab_unit_id(ctx.experiment, task):
        raise ValueError(f"{unit}: not a unit id of experiment {ctx.experiment}")
    if task.split("/")[0] != "train":
        raise ValueError(f"{task}: refusing a game outside train (valid_unseen is never used)")
    if task not in ctx.task_set:
        raise ValueError(f"{task}: not a {'pilot' if ctx.pilot else 'main'} unit of this instrument")
    if arm not in ctx.arms:
        raise ValueError(f"arm {arm!r} is not in this program's catalogue {ctx.arms}")
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
        raise ValueError(f"seed {seed!r} is not a non-negative integer")


def episode(job: dict, ctx: Context, client: ac.Client, env) -> dict:
    """One episode -> one record, or {"error": ...} (never a fake result)."""
    meter = Meter()
    t0 = time.time()
    unit, task, arm, seed = job["unit"], job["task"], job["arm"], int(job["seed"])
    try:
        r = env.reset(task)
        obs = r["obs"]
        tail = obs.split("\n\n", 1)[-1]
        obs0 = tail if "Your task is to" in tail else obs
        goal = A.goal_of(obs)
        if not goal:
            raise RuntimeError("no goal line in the first observation")
        sel = arms.select(task, goal, arm, seed)
        chat = make_chat(client, meter)
        adm = list(r["admissible"])
        hist, cur, won, won_step = [], obs0, False, None
        invalid = no_tag = empty_retries = truncated = untagged_nt = 0
        bad_samples, sent_h, ref_h = [], [], []
        for step in range(MAX_STEPS):
            if time.time() - t0 > EPISODE_LIMIT_S:
                raise TimeoutError(f"episode over {EPISODE_LIMIT_S:.0f} s at step {step}")
            base = prompts.base_prompt(step, goal, hist, cur, HISTORY)
            prompt = base + sel["suffix"]
            sent_h.append(_sha(prompt))
            ref_h.append(_sha(base + sel["ref_suffix"]))
            text, n_empty, finish = chat(prompt)
            empty_retries += n_empty
            c = A.classify_answer(text, finish)
            truncated += c["truncated"]
            untagged_nt += c["untagged_not_truncated"]
            action, ok = A.parse_action(text, adm)
            invalid += (not ok)
            if not ok:
                no_tag += ("<action>" not in text)
                if len(bad_samples) < 3:
                    bad_samples.append(client.spend.scrub(text[-160:]))
            hist.append((cur, action))
            st = env.step(action)
            cur, adm = st["obs"], list(st["admissible"])
            if st["won"] and not won:
                won, won_step = True, len(hist)
            if st["done"]:
                break
        parity = {"reference_arm": sel["reference_arm"], "prompt_sha256": sent_h[0] if sent_h else None,
                  "reference_prompt_sha256": ref_h[0] if ref_h else None,
                  "prompts_sha256": _sha("".join(sent_h)) if sent_h else None,
                  "prompt_parity_steps": len(sent_h),
                  "prompt_parity_mismatch_steps": sum(a != b for a, b in zip(sent_h, ref_h)) + abs(len(sent_h) - len(ref_h))}
        solved = bool(won and won_step <= ctx.t_star)
        m = {"won": won, "won_step": won_step, "solved_50": bool(won and won_step <= MAX_STEPS), "t_star": ctx.t_star,
             "pilot": ctx.pilot, "memory_tokens": sel["memory_tokens"], "tokens": meter.tin + meter.tout,
             "steps": len(hist), "invalid_actions": invalid, "invalid_no_action_tag": no_tag, "truncated": truncated,
             "untagged_not_truncated": untagged_nt, **A.similarity_metrics(goal, sel["sources"], A.BANK),
             **sel["metrics"], "invalid_samples": bad_samples, "empty_retries": empty_retries,
             "seconds": round(time.time() - t0, 1), "max_tokens": ac.MAX_TOKENS, "max_steps": MAX_STEPS,
             "history_length": HISTORY, "model": MODEL, "mode": prompts.MODE, "suffix": prompts.SUFFIX_ID,
             **parity, **meter.metrics()}
        rec = {"unit": unit, "arm": arm, "seed": seed, "solved": solved, "memory_sources": sel["sources"],
               "actions": [client.spend.scrub(a) for _, a in hist], "metrics": fit_metrics(m),
               "evidence": client.spend.scrub(
                   f"goal: {goal} | won: {won} at {won_step} | last: " +
                   " ; ".join(f"{a} -> {' '.join(o.split())[:60]}" for o, a in
                              list(zip([h[0] for h in hist[1:]] + [cur], [h[1] for h in hist]))[-4:]))[:500]}
        if sel["package"] is not None:
            rec["package_execution"] = sel["package"]
        return rec
    except (ac.BudgetStop, ac.ContractHalt) as e:
        return {"unit": unit, "arm": arm, "seed": seed, "error": client.spend.scrub(f"{type(e).__name__}: {e}")[:300],
                "stop": True}
    except Exception as e:  # noqa: BLE001 - a missing result: the lab retries; never a fake 'solved'
        return {"unit": unit, "arm": arm, "seed": seed, "error": client.spend.scrub(repr(e))[:300]}


PILOT_RULE_V1, PILOT_RULE_V2 = "pilot/pilot_rule.json", "pilot/pilot_rule_v2.json"
# revision v2 (8.12, T* = 20): the keys a revision may change; every other key must equal rule v1's
PILOT_REVISABLE = frozenset({"schema", "revision", "revises", "written_at", "written_before", "written_after", "source",
                             "ceiling", "go_if", "why_0_70", "why", "evidence", "evaluator", "bound_sha256"})


def pilot_rule_file(root: Path = ROOT) -> Path:
    """The pilot rule in force: the revision pilot/pilot_rule_v2.json when it exists (rule v1, pilot/pilot_rule.json,
    stays frozen and is then superseded), else rule v1."""
    v2 = Path(root) / PILOT_RULE_V2
    return v2 if v2.is_file() else Path(root) / PILOT_RULE_V1


def pilot_rule_v2_problems(root: Path = ROOT) -> list[str]:
    """Empty unless pilot/pilot_rule_v2.json exists and is not a clean revision of the frozen rule v1: it must name rule
    v1 by sha256, change only PILOT_REVISABLE keys, and its bound files must be unchanged."""
    root = Path(root)
    v1p, v2p = root / PILOT_RULE_V1, root / PILOT_RULE_V2
    if not v2p.is_file():
        return []
    v1, v2 = json.loads(v1p.read_text(encoding="utf-8")), json.loads(v2p.read_text(encoding="utf-8"))
    p = []
    rev = v2.get("revises") if isinstance(v2.get("revises"), dict) else {}
    if v2.get("revision") != 2 or rev.get("file") != PILOT_RULE_V1 or rev.get("sha256") != units.sha256(v1p):
        p.append("pilot/pilot_rule_v2.json does not revise the frozen pilot/pilot_rule.json (revision 2, sha256)")
    fixed = sorted(k for k in set(v1) | set(v2) if v1.get(k) != v2.get(k) and k not in PILOT_REVISABLE)
    if fixed:
        p.append(f"pilot/pilot_rule_v2.json changes keys a revision may not change: {fixed}")
    for rel, want in (v2.get("bound_sha256") or {}).items():
        f = root / rel
        if not f.is_file() or units.sha256(f) != want:
            p.append(f"{rel} changed after pilot/pilot_rule_v2.json was written")
    return p


def t_star_from_curve(res: dict, rule: dict) -> int | None:
    """T* that ``rule`` gives for the curve recorded in a pilot result (None = NO-GO): r(T) must be the mean of the
    two arms, T* = the largest T with r(T) <= ceiling, r(T*) >= min_r_at_t_star, both arms inside arm_band at T*."""
    grid = [int(t) for t in rule["t_grid"]]
    try:
        pa = res["per_arm"]
        r = {T: float(res["r"][str(T)]) for T in grid}
        arm = {a: {T: float(pa[a][str(T)]) for T in grid} for a in ("none", "placebo")}
    except (KeyError, TypeError, ValueError):
        return None
    if any(r[T] != round((arm["none"][T] + arm["placebo"][T]) / 2, 4) for T in grid):
        return None
    if r[grid[0]] > rule["ceiling"] or r[grid[-1]] < rule["floor"]:
        return None
    t = max(T for T in grid if r[T] <= rule["ceiling"])
    lo, hi = rule["arm_band"]
    if r[t] < rule["min_r_at_t_star"] or not all(lo <= arm[a][t] <= hi for a in arm):
        return None
    return t


def load_pilot_result(path: str | Path, t_star: int, root: Path = ROOT) -> dict:
    """The pilot's GO result must exist, name this model and the same T*, and be evaluated under the pilot rule in force
    (``pilot_rule_file``). Under revision v2 also: the revision is clean, the file is pilot_result-v2-<records sha12>.json
    and its T* is the one rule v2 gives for its own curve (ValueError otherwise)."""
    res = json.loads(Path(path).read_text(encoding="utf-8"))
    if res.get("decision") != "GO" or res.get("model") != MODEL or res.get("t_star") != t_star:
        raise ValueError(f"pilot result {path} is not GO for {MODEL} with T* = {t_star}")
    rule_f = pilot_rule_file(root)
    if res.get("rule_sha256") != units.sha256(rule_f):
        raise ValueError(f"pilot result was evaluated under another pilot rule file (in force: {rule_f.name})")
    if rule_f.name == Path(PILOT_RULE_V2).name:
        probs = pilot_rule_v2_problems(root)
        if probs:
            raise ValueError(f"pilot rule revision v2 fails: {probs[:2]}")
        if Path(path).name != f"pilot_result-v2-{str(res.get('records_sha256'))[:12]}.json":
            raise ValueError(f"pilot result {Path(path).name} is not the rule v2 result file of its records")
        if t_star_from_curve(res, json.loads(rule_f.read_text(encoding="utf-8"))) != t_star:
            raise ValueError(f"pilot result's curve does not give T* = {t_star} under pilot rule v2")
    return res


def _touch_spend(environ) -> None:
    p = environ.get(ac.SPEND_ENV, "")
    if p and Path(p).is_absolute():
        Path(p).parent.mkdir(parents=True, exist_ok=True)
        Path(p).open("a", encoding="utf-8").close()


def _below_normal() -> None:
    """Low CPU priority for this process (Windows BELOW_NORMAL; no-op elsewhere)."""
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
        except Exception:  # noqa: BLE001
            pass


def make_context(pilot: bool, t_star: int | None, pilot_result: str | None) -> Context:
    pilot_tasks, main_tasks = units.load()
    probs = units.problems(pilot_tasks, main_tasks)
    if probs:
        raise ValueError(f"unit lists fail their checks: {probs[:3]}")
    if pilot:
        if t_star not in (None, PILOT_T_STAR) or pilot_result:
            raise ValueError("--pilot runs with T* = 50 and without --pilot-result")
        return Context(True, PILOT_T_STAR, units.PILOT_EXPERIMENT, pilot_tasks, arms.PILOT_ARMS)
    if t_star not in T_GRID or not pilot_result:
        raise ValueError(f"main runs need --t-star in {T_GRID} and --pilot-result")
    load_pilot_result(pilot_result, t_star)
    return Context(False, t_star, units.EXPERIMENT, main_tasks, arms.ARMS)


def main(argv: list[str] | None = None, environ=None, env_factory=None) -> int:
    environ = os.environ if environ is None else environ
    _touch_spend(environ)
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--model", required=True)
    ap.add_argument("--batch", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--pilot", action="store_true")
    ap.add_argument("--t-star", type=int)
    ap.add_argument("--pilot-result")
    ap.add_argument("--parallel", type=int, default=DEFAULT_PARALLEL)
    a = ap.parse_args(argv)
    key = environ.get(ac.KEY_ENV, "")

    def say(msg: str, err: bool = False) -> None:
        print(msg.replace(key, "<key>") if key else msg, file=sys.stderr if err else sys.stdout, flush=True)

    if a.model != MODEL:
        say(f"config error: --model {a.model!r} is not this instrument's model {MODEL!r}", True)
        return EXIT_CONFIG
    if not 1 <= a.parallel <= MAX_PARALLEL:
        say(f"config error: --parallel must be 1..{MAX_PARALLEL}", True)
        return EXIT_CONFIG
    try:
        client = ac.from_env(a.model, environ)
    except ac.ConfigError as e:
        say(f"config error: {e}", True)
        return EXIT_CONFIG
    try:
        ctx = make_context(a.pilot, a.t_star, a.pilot_result)
        jobs = [json.loads(x) for x in open(a.batch, encoding="utf-8") if x.strip()]
        for j in jobs:
            check_job(j, ctx)
        if len({(j["unit"], j["arm"], j["seed"]) for j in jobs}) != len(jobs):
            raise ValueError("duplicate (unit, arm, seed) in the batch")
        init()
        if any(j["arm"] == arms.PACKAGE_ARM for j in jobs):
            arms.init_package(ctx.tasks)
    except (ValueError, OSError, RuntimeError, KeyError) as e:
        say(f"config error: {e}", True)
        return EXIT_CONFIG
    _below_normal()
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
        return episode(job, ctx, client, local.env)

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
    say(json.dumps({"records": ok, "errors": errors, "spent_usd": round(sp.spent, 6), "cap_usd": sp.cap,
                    "spend_lines": sp.lines, "halted": sp.halted}))
    if sp.halted:
        return EXIT_CAP if sp.halted.startswith("batch cap") else EXIT_HALT
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
