"""Runner of study C (ALFWORLD-API-HAIKU-SELFBANK): one batch of (unit, task, arm, seed) jobs -> one JSONL of records.

The episode is A's (``agent.episode``, the same code object: V6 game loop, HARD + action-only prompts, Haiku through
``anthropic_client``, 50 steps, ``won`` / ``won_step`` / ``solved_50``, solved = won within T*), run with this study's
arm catalogue: the function is rebound to a copy of ``agent``'s namespace in which ``arms`` is ``selfbank_arms`` (A's
module is not changed; A's own runner keeps its five arms). Every record gets ``metrics.stage``.

Stage 1 (``--build``): job ALFWORLD-API-HAIKU-SELFBANK-BUILD, the 350 V6 bank games (``selfbank/build_units.json``), arm
``none``, seed 0, T* = 50 (stage = selfbank-build).
Stage 2 (``--t-star N --pilot-result <A pilot GO result> --self-build <build_result.json>``): program
ALFWORLD-API-HAIKU-SELFBANK-V1, the stage-2 games and self bank named by the GO build result (sha256 checked), arms
none / placebo / retrieved_task / retrieved_self (stage = selfbank-v1). Revision v2 (8.12): when
selfbank/selfbank_rule_v2.json exists, T* must be its ceiling T* (20, from A's pilot result under pilot rule v2) and
the GO ceiling guard at that T* (selfbank/ceiling_v2-<records sha12>.json, naming this build result and this pilot
result by sha256) must exist; the build itself stays under the frozen rule v1.

    python -X utf8 -m alfworld_api.selfbank_agent --model claude-haiku-5-5 --batch jobs.jsonl --out out.jsonl \
        (--build | --t-star 20 --pilot-result pilot/pilot_result-v2-<sha12>.json --self-build selfbank/build-<sha12>/build_result.json) [--parallel 8]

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
from pathlib import Path

from . import agent, selfbank, selfbank_arms, units
from . import anthropic_client as ac
from .envproxy import EnvProxy
from .v6 import init

MODEL = agent.MODEL
EXIT_CONFIG, EXIT_CAP, EXIT_HALT = agent.EXIT_CONFIG, agent.EXIT_CAP, agent.EXIT_HALT
_NS = dict(vars(agent))
_NS["arms"] = selfbank_arms
# A's episode code, unchanged, looking up ``arms.select`` in this study's catalogue
episode = types.FunctionType(agent.episode.__code__, _NS, "episode", agent.episode.__defaults__,
                             agent.episode.__closure__)


def load_build_result(path, root: Path = selfbank.ROOT) -> tuple[dict, Path, list[str]]:
    """The GO build result: same rule, this model; its self bank (sha256 checked, loaded) and stage-2 games."""
    p = Path(path)
    res = json.loads(p.read_text(encoding="utf-8"))
    if res.get("decision") != "GO" or res.get("model") != MODEL:
        raise ValueError(f"build result {path} is not GO for {MODEL}")
    if res.get("rule_sha256") != selfbank.sha256(selfbank.RULE_FILE):
        raise ValueError("build result was evaluated under another self-bank rule file")
    bank_f, units_f = p.parent / res["self_bank_file"], p.parent / res["stage2_units_file"]
    if selfbank.sha256(bank_f) != res["self_bank_sha256"] or selfbank.sha256(units_f) != res["stage2_units_sha256"]:
        raise ValueError("self bank or stage-2 unit list differs from the build result")
    stage2 = json.loads(units_f.read_text(encoding="utf-8"))
    _, main_ = units.load()
    if not stage2 or any(t not in main_ for t in stage2) or stage2 != [t for t in main_ if t in set(stage2)]:
        raise ValueError("stage-2 games are not an ordered subset of A's 300 main games")
    selfbank_arms.load_self_bank(bank_f, res["self_bank_sha256"])
    return res, bank_f, stage2


SELF_RULE_V1, SELF_RULE_V2 = "selfbank/selfbank_rule.json", "selfbank/selfbank_rule_v2.json"
SELF_REVISABLE = frozenset({"schema", "revision", "revises", "written_at", "written_before", "written_after", "source",
                            "ceiling", "stage2", "why", "evidence", "evaluator", "bound_sha256"})
CEILING_REVISABLE = frozenset({"t_star", "t_star_source", "a_pilot_rule"})


def self_rule_v2(root: Path = selfbank.ROOT) -> dict | None:
    """None without a revision; else the clean revision v2 of the frozen self-bank rule (ValueError otherwise): it names
    rule v1 by sha256, changes only SELF_REVISABLE keys (in ``ceiling`` only T*, its source and A's pilot rule), its
    T* is in the grid, A's pilot rule v2 is in force and is the one it names, and its bound files are unchanged."""
    root = Path(root)
    v1p, v2p = root / SELF_RULE_V1, root / SELF_RULE_V2
    if not v2p.is_file():
        return None
    v1, v2 = json.loads(v1p.read_text(encoding="utf-8")), json.loads(v2p.read_text(encoding="utf-8"))
    p = []
    rev = v2.get("revises") if isinstance(v2.get("revises"), dict) else {}
    if v2.get("revision") != 2 or rev.get("file") != SELF_RULE_V1 or rev.get("sha256") != selfbank.sha256(v1p):
        p.append("selfbank_rule_v2.json does not revise the frozen selfbank_rule.json (revision 2, sha256)")
    fixed = sorted(k for k in set(v1) | set(v2) if v1.get(k) != v2.get(k) and k not in SELF_REVISABLE)
    c1, c2 = v1.get("ceiling") or {}, v2.get("ceiling") or {}
    fixed += sorted(f"ceiling.{k}" for k in set(c1) | set(c2) if c1.get(k) != c2.get(k) and k not in CEILING_REVISABLE)
    if fixed:
        p.append(f"selfbank_rule_v2.json changes keys a revision may not change: {fixed}")
    if c2.get("t_star") not in agent.T_GRID:
        p.append("selfbank_rule_v2.json: ceiling T* outside the grid")
    apr, a_f = c2.get("a_pilot_rule") or {}, agent.pilot_rule_file(root)
    if a_f.name != Path(agent.PILOT_RULE_V2).name or apr.get("file") != agent.PILOT_RULE_V2             or apr.get("sha256") != selfbank.sha256(a_f):
        p.append("selfbank_rule_v2.json does not name A's pilot rule v2 in force (file, sha256)")
    for rel, want in (v2.get("bound_sha256") or {}).items():
        if not (root / rel).is_file() or selfbank.sha256(root / rel) != want:
            p.append(f"{rel} changed after selfbank_rule_v2.json was written")
    if p:
        raise ValueError(f"self-bank rule revision v2 fails: {p[:2]}")
    return v2


def ceiling_v2_file(root: Path, records_sha256: str) -> Path:
    return Path(root) / "selfbank" / f"ceiling_v2-{records_sha256[:12]}.json"


def load_ceiling_v2(root: Path, build_result, res: dict, t_star: int, pilot_result, rule2: dict) -> dict:
    """The GO ceiling guard of revision v2 for this build, this T* and this A pilot result (ValueError otherwise)."""
    if rule2["ceiling"]["t_star"] != t_star:
        raise ValueError(f"T* = {t_star} is not the ceiling T* of selfbank_rule_v2.json ({rule2['ceiling']['t_star']})")
    f = ceiling_v2_file(root, res["records_sha256"])
    if not f.is_file():
        raise ValueError(f"{f.name} missing (ceiling guard of revision v2)")
    c = json.loads(f.read_text(encoding="utf-8"))
    if c.get("decision") != "GO" or c.get("rule_sha256") != selfbank.sha256(Path(root) / SELF_RULE_V2)             or (c.get("ceiling") or {}).get("t_star") != t_star or c.get("records_sha256") != res["records_sha256"]             or c.get("build_result_sha256") != selfbank.sha256(build_result)             or (c.get("a_pilot_result") or {}).get("sha256") != selfbank.sha256(pilot_result):
        raise ValueError(f"{f.name} is not the GO ceiling guard of this build, T* and pilot result under rule v2")
    return c


def make_context(build: bool, t_star, pilot_result, self_build) -> tuple[agent.Context, str]:
    probs = selfbank.problems(selfbank.load_build_tasks(), *units.load()) + selfbank.rule_problems()
    if probs:
        raise ValueError(f"stage-1 games or rule fail their checks: {probs[:3]}")
    if build:
        if t_star is not None or pilot_result or self_build:
            raise ValueError("--build runs with T* = 50, without --t-star / --pilot-result / --self-build")
        return agent.Context(False, selfbank.MAX_STEPS, selfbank.BUILD_EXPERIMENT, selfbank.load_build_tasks(),
                             selfbank_arms.NO_MEMORY_ARMS), selfbank.BUILD_STAGE
    if t_star not in agent.T_GRID or not pilot_result or not self_build:
        raise ValueError(f"stage 2 needs --t-star in {agent.T_GRID}, --pilot-result and --self-build")
    agent.load_pilot_result(pilot_result, t_star)
    res, _, stage2 = load_build_result(self_build)
    rule2 = self_rule_v2()
    if rule2 is not None:
        load_ceiling_v2(selfbank.ROOT, self_build, res, t_star, pilot_result, rule2)
    return agent.Context(False, t_star, selfbank.EXPERIMENT, stage2, selfbank_arms.ARMS), selfbank.MAIN_STAGE


def main(argv: list[str] | None = None, environ=None, env_factory=None) -> int:
    environ = os.environ if environ is None else environ
    agent._touch_spend(environ)
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--model", required=True)
    ap.add_argument("--batch", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--t-star", type=int)
    ap.add_argument("--pilot-result")
    ap.add_argument("--self-build")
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
        ctx, stage = make_context(a.build, a.t_star, a.pilot_result, a.self_build)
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
            r["metrics"] = agent.fit_metrics({**r["metrics"], "stage": stage})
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
    say(json.dumps({"stage": stage, "records": ok, "errors": errors, "spent_usd": round(sp.spent, 6), "cap_usd": sp.cap,
                    "spend_lines": sp.lines, "halted": sp.halted}))
    if sp.halted:
        return EXIT_CAP if sp.halted.startswith("batch cap") else EXIT_HALT
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
