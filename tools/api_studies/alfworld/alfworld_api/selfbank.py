"""Study C, ALFWORLD-API-HAIKU-SELFBANK (plan PLAN-BADAN-HAIKU-2026-12-08 sections 3.4, 4.3): a memory bank built from
Claude Haiku 5.5's own successes.

Stage 1 (bank build, job ``ALFWORLD-API-HAIKU-SELFBANK-BUILD``, experiment ``alfworld-api-haiku-selfbank-build``):
Haiku, arm ``none``, HARD + action-only, 50 steps, seed 0, on the 350 games of the V6 bank (``instr/data/bank.jsonl``:
the planner walkthroughs of the 350 V5B test games, train split; families disjoint from A's 300 main games and 60 pilot
games). This module holds what turns the stage-1 records into the self bank, under the rule frozen before any stage-1
episode (``selfbank/selfbank_rule.json``):

1. Records: one per (build game, arm none, seed 0) at most, all from the stage-1 runner (claude-haiku-5-5, HARD,
   T* = 50, ``metrics.stage = selfbank-build``); missing <= ``max_missing_share``; refusals <= ``max_refusal_share`` of
   the answers; ``untagged_not_truncated`` <= ``max_untagged_per_step`` per step (pooled).
2. Success = ``metrics.won`` (the game was won within the 50 steps). Every success is REPLAYED in the game (WSL, CPU,
   the same ``env_server`` as the episodes): the recorded actions up to ``won_step`` are sent again and the game must be
   won exactly at ``won_step``. The replay gives the observations, so the transition has the V6 bank fields exactly
   (task, family, type, initial_observation, steps [{action, observation}], won, all_admissible). A success whose
   actions were cut by the lab (``actions_truncated``) or whose replay does not win at ``won_step`` is not adopted;
   such cases <= ``max_not_adopted_share`` of the successes. The self bank keeps the V6 bank order.
3. Ceiling guard (r1 C-1): the share of stage-1 games won within A's T* (30) per type, weighted by the type mix of the
   stage-2 games, must lie in the B122 band [0.15, 0.85]; else NO-GO before any replay.
4. Stage 2 = all of A's 300 main games in all four arms; no type is dropped. A type with few own transitions still gets
   a self block (``choose_memory`` ranks the whole self bank by goal similarity); the same-type transitions per type
   are reported (``low_coverage`` below ``low_coverage_below``).
5. GO when 1-3 hold and the self bank has at least k = 2 transitions; otherwise NO-GO. Invalid records or a ceiling
   breach give NO-GO before the replay; the replay stops at ``deadline`` (exit 2, the cache lets the retry go on).

    python -X utf8 -m alfworld_api.selfbank                 checks the build unit list and the rule file (exit 1 on a problem)
    python -X utf8 -m alfworld_api.selfbank --write         writes selfbank/build_units.json and the rule file (before data)
    python -X utf8 -m alfworld_api.selfbank --proxy-from-pilot <pilot raw.jsonl>
        replays the pilot P-A successes in WSL and writes selfbank/proxy/pilot_proxy_bank.jsonl: real Haiku trajectories
        on the 60 pilot games, used ONLY for the offline length check of retrieved_self before stage 1 exists
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import units

ROOT = Path(__file__).resolve().parents[1]
SELF_DIR = ROOT / "selfbank"
BUILD_UNITS = SELF_DIR / "build_units.json"
RULE_FILE = SELF_DIR / "selfbank_rule.json"
PROXY_BANK = SELF_DIR / "proxy" / "pilot_proxy_bank.jsonl"
BUILD_PROGRAM, BUILD_EXPERIMENT = "ALFWORLD-API-HAIKU-SELFBANK-BUILD", "alfworld-api-haiku-selfbank-build"
PROGRAM, EXPERIMENT = "ALFWORLD-API-HAIKU-SELFBANK-V1", "alfworld-api-haiku-selfbank-v1"
MODEL = "claude-haiku-5-5"
BUILD_STAGE, MAIN_STAGE = "selfbank-build", "selfbank-v1"
MAX_STEPS = 50
V6_FIELDS = ("task", "family", "type", "initial_observation", "steps", "won", "all_admissible")
REPLAY_PARALLEL = 8                   # owner rule: at most 8 parallel loops
T_STAR = 30                           # A's pilot P-A GO (pilot/pilot_result-be655487766a.json); checked by the followup
BAND = (0.15, 0.85)                   # the B122 gate band (aamr_coord.autolab.study_gate.BAND)
K = 2
BOUND = ("selfbank/build_units.json", "instr/data/bank.jsonl", "data/main_units.json", "alfworld_api/selfbank.py",
         "alfworld_api/selfbank_arms.py")


class RuleError(ValueError):
    """The records cannot be evaluated (foreign, malformed, outside the plan): neither GO nor NO-GO."""


class ReplayDeadline(RuntimeError):
    """The replay reached its deadline; the results so far are in the cache, a retried followup goes on from there."""


def sha256(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _json(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def _dump(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=1) + "\n", encoding="utf-8", newline="\n")


def bank_tasks() -> list[str]:
    """The 350 V6 bank games in bank order (the stage-1 units)."""
    return [b["task"] for b in units.bank()]


def load_build_tasks() -> list[str]:
    return _json(BUILD_UNITS)


def build_unit_ids(tasks=None) -> list[str]:
    return [units.lab_unit_id(BUILD_EXPERIMENT, t) for t in (tasks if tasks is not None else load_build_tasks())]


def problems(build: list[str], pilot: list[str], main: list[str]) -> list[str]:
    """Rules of plan 4.3 on the stage-1 games (empty = all hold): the V6 bank games, train only, one per family, no
    game or family shared with A's 60 pilot or 300 main games, none in the V6 unit list (360) or V6 PC pilot (60)."""
    p = []
    if build != bank_tasks():
        p.append("build: not the 350 V6 bank games in bank order")
    if len(build) != 350 or len(set(build)) != len(build):
        p.append(f"build: {len(build)} games ({len(set(build))} distinct), expected 350")
    if any(t.split("/")[0] != "train" or t.count("/") != 2 for t in build):
        p.append("build: games outside train (valid_unseen / valid_seen are never used)")
    fams = Counter(units.family_of(t) for t in build)
    if any(c > 1 for c in fams.values()):
        p.append("build: more than one game of a family")
    for name, other in (("A pilot", pilot), ("A main", main)):
        if set(build) & set(other):
            p.append(f"build: games shared with the {name} games")
        if set(fams) & {units.family_of(t) for t in other}:
            p.append(f"build: families shared with the {name} games")
    v6_units = set(_json(units.INSTR_DATA / "units.json")) | set(_json(units.INSTR_DATA / "pilot_units.json"))
    if set(build) & v6_units:
        p.append("build: games in the V6 unit list or the V6 positive-control pilot")
    return p


# ------------------------------------------------------------------------------------------------------ the rule
def rule_body() -> dict:
    """The stage-1 -> self bank rule (plan 4.3), written once before any stage-1 episode."""
    return {
        "schema": "alfworld-api-haiku-selfbank-rule/1",
        "written_before": "any stage-1 episode (no Haiku episode on the V6 bank games exists)",
        "source": "<lab>/plans/PLAN-BADAN-HAIKU-2026-12-08.md sections 3.4 and 4.3 (owner order 8.12)",
        "build_program": BUILD_PROGRAM, "build_experiment": BUILD_EXPERIMENT,
        "program": PROGRAM, "experiment": EXPERIMENT, "model": MODEL,
        "build": {"arm": "none", "seed": 0, "max_steps": MAX_STEPS, "mode": "hard", "suffix": "ant-ceil-2-action-only",
                  "games": "the 350 V6 bank games (instr/data/bank.jsonl = planner walkthroughs of the 350 V5B test "
                           "games, train split), selfbank/build_units.json",
                  "n_games": 350},
        "max_missing_share": 0.05, "max_refusal_share": 0.05, "max_untagged_per_step": 0.10,
        "max_not_adopted_share": 0.05,
        "success": "metrics.won is true (won within 50 steps; reward of the game); wins after T* are kept in the bank "
                   "and reported (transitions_won_after_t_star)",
        "transition": {"fields": list(V6_FIELDS),
                       "steps": "the recorded actions up to won_step with the observations of a replay in the game "
                                "(WSL, CPU, alfworld_api/env_server.py); the replay must win exactly at won_step",
                       "all_admissible": "every replayed action was in the game's admissible commands at its step",
                       "not_adopted": "actions_truncated by the lab (reported as cut), or a replay that does not win "
                                      "at won_step (reported as replay mismatch); both count against "
                                      "max_not_adopted_share",
                       "order": "V6 bank order"},
        "selection": {"rule": "V6 agent.choose_memory, arm retrieved_task code path, over the WHOLE self bank: "
                              "content-word Jaccard of the goals, ties by the sha256 rng of (task, seed, 'ret')",
                      "k": K, "min_bank": K},
        "ceiling": {"t_star": T_STAR, "t_star_source": "A's pilot P-A GO result pilot/pilot_result-be655487766a.json "
                                                       "(the followup refuses if it says otherwise)",
                    "estimate": "per type: stage-1 records won within T* / stage-1 records of the type; weighted by "
                                "the type counts of the stage-2 games (units.MAIN_COUNTS); a type without records "
                                "takes the pooled share",
                    "band": list(BAND), "band_source": "aamr_coord.autolab.study_gate.BAND (B122)",
                    "outside": "NO-GO before the replay: the stage-2 base rate would be outside the B122 band"},
        "coverage": {"low_coverage_below": 10,
                     "rule": "no type is dropped: all 300 main games in all four arms; a type with fewer than 10 "
                             "same-type transitions still gets its self block from the whole self bank; reported per "
                             "type (records, wins, wins within T*, transitions, low_coverage) and in the analysis per "
                             "type with memory_similarity"},
        "length": {"target": "Qwen3 tokens of the retrieved_task block (V6 expert bank) of the same (game, seed)",
                   "fit": "the two self items in the V6 rendering; while they exceed the target: (1) the earliest "
                          "kept no-op step (observation 'Nothing happens.') of the longer item among the items that "
                          "still have one is dropped; (2) when no item has one left, the earliest kept step of the "
                          "longer item; ties: item 0; the winning (last) step and the task line are always kept; "
                          "step numbers stay the original ones; a kept step after dropped no-op steps shows the "
                          "observation from before that no-op chain (the no-ops did not change the state)",
                   "pad": "V6 padded_items: filler items first, then the content items, to the target length",
                   "contract_max_abs_block_length_diff": 0.03,
                   "contract_fallback": "_share 0.01: at most 1% of the stage-2 games (3 of 300) may exceed |diff| "
                                        "0.03 (as A's contracts use _share); more -> the followup refuses (exit 2)",
                   "reported": "self_steps_total, self_steps_shown, self_items_cut, self_noop_dropped, "
                               "self_first_pickup_shown, self_filler_items"},
        "stage2": {"games": "A's 300 main games (data/main_units.json), all types",
                   "t_star": "A's pilot P-A GO result (pilot/pilot_result-<sha12>.json, T* = 30)",
                   "arms": ["none", "placebo", "retrieved_task", "retrieved_self"]},
        "go_if": "records valid (shares above), ceiling estimate inside the band, not-adopted successes <= 0.05 and "
                 "self bank >= 2 transitions",
        "otherwise": "NO-GO (exit 1); records outside the plan, a failed replay, the replay deadline or a retrieved_self "
                     "block outside its contract = refused (exit 2; retried by the lab up to 3 times)",
        "evaluator": "alfworld_api/selfbank.py evaluate + build",
    }


def write_rule(written_at: str) -> dict:
    rule = {**rule_body(), "written_at": written_at,
            "build_tasks_sha256": sha256(BUILD_UNITS),
            "bound_sha256": {rel: sha256(ROOT / rel) for rel in BOUND}}
    _dump(RULE_FILE, rule)
    return rule


def load_rule(path: Path = RULE_FILE) -> dict:
    return _json(path)


def rule_problems(rule: dict | None = None) -> list[str]:
    rule = rule if rule is not None else load_rule()
    p = [f"{rel} changed after selfbank/selfbank_rule.json was written"
         for rel, want in (rule.get("bound_sha256") or {}).items() if sha256(ROOT / rel) != want]
    if set(rule.get("bound_sha256") or {}) != set(BOUND):
        p.append("rule file binds other files than selfbank.BOUND")
    body = {k: v for k, v in rule.items() if k not in ("written_at", "build_tasks_sha256", "bound_sha256")}
    if body != rule_body():
        p.append("rule file differs from selfbank.rule_body()")
    if rule.get("build_tasks_sha256") != sha256(BUILD_UNITS):
        p.append("build unit list changed after the rule was written")
    return p


# --------------------------------------------------------------------------------------------- records + replay
def _records(path) -> list[dict]:
    out = []
    for i, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                out.append(json.loads(line))
            except ValueError as e:
                raise RuleError(f"line {i} of {path}: {e}") from None
    return out


def read_records(path, tasks: list[str]) -> list[dict]:
    """Stage-1 records (errors skipped), unit -> task; RuleError on anything outside the plan."""
    by_unit = {units.lab_unit_id(BUILD_EXPERIMENT, t): t for t in tasks}
    by_unit.update({t: t for t in tasks})
    seen, keep = set(), []
    for r in _records(path):
        if not isinstance(r, dict) or "error" in r:
            continue
        m = r.get("metrics")
        if r.get("unit") not in by_unit or r.get("arm") != "none" or r.get("seed") != 0:
            raise RuleError(f"record outside the build plan: {r.get('unit')} {r.get('arm')} {r.get('seed')}")
        if not isinstance(m, dict) or m.get("model") != MODEL or m.get("api_model") != MODEL \
                or m.get("mode") != "hard" or m.get("t_star") != MAX_STEPS or m.get("stage") != BUILD_STAGE:
            raise RuleError(f"record not from the {MODEL} HARD stage-1 runner: {r.get('unit')}")
        ws, won = m.get("won_step"), m.get("won")
        if ws is not None and (isinstance(ws, bool) or not isinstance(ws, int) or not 1 <= ws <= MAX_STEPS):
            raise RuleError(f"bad won_step {ws!r} in {r.get('unit')}")
        if bool(won) != (ws is not None) or bool(r.get("solved")) != (ws is not None):
            raise RuleError(f"won / solved / won_step disagree in {r.get('unit')}")
        if not isinstance(r.get("actions"), list) or not all(isinstance(a, str) for a in r["actions"]):
            raise RuleError(f"record without an action list: {r.get('unit')}")
        task = by_unit[r["unit"]]
        if task in seen:
            raise RuleError(f"duplicate record {task}")
        seen.add(task)
        keep.append(dict(r, unit=task))
    return keep


def validity(recs: list[dict], n_planned: int, rule: dict) -> tuple[dict, list[str]]:
    steps = sum(int(r["metrics"].get("steps") or 0) for r in recs)
    untagged = sum(int(r["metrics"].get("untagged_not_truncated") or 0) for r in recs)
    answers = sum(int(r["metrics"].get("api_answers") or 0) for r in recs)
    refusals = sum(int(r["metrics"].get("api_refusals") or 0) for r in recs)
    missing = n_planned - len(recs)
    v = {"records": len(recs), "planned": n_planned, "missing": missing, "missing_share": round(missing / n_planned, 4),
         "answers": answers, "refusals": refusals, "refusal_share": round(refusals / answers, 4) if answers else None,
         "untagged_not_truncated_per_step": round(untagged / steps, 4) if steps else None}
    reasons = []
    if v["missing_share"] > rule["max_missing_share"]:
        reasons.append(f"invalid: {missing}/{n_planned} records missing (limit {rule['max_missing_share']})")
    if v["refusal_share"] is None or v["refusal_share"] > rule["max_refusal_share"]:
        reasons.append(f"invalid: refusals {refusals}/{answers} (limit {rule['max_refusal_share']})")
    if v["untagged_not_truncated_per_step"] is None or v["untagged_not_truncated_per_step"] > rule["max_untagged_per_step"]:
        reasons.append(f"invalid: untagged_not_truncated {untagged}/{steps} steps (limit {rule['max_untagged_per_step']})")
    return v, reasons


def _replay_key(task: str, actions: list[str]) -> str:
    return hashlib.sha256(json.dumps([task, actions]).encode("utf-8")).hexdigest()


def replay_one(env, task: str, actions: list[str]) -> dict:
    """Send ``actions`` again in a fresh game of ``task``; the transition in the V6 bank fields + the replay facts."""
    r = env.reset(task)
    adm, steps, won_at, all_adm = list(r["admissible"]), [], None, True
    for i, a in enumerate(actions, 1):
        all_adm = all_adm and a in adm
        st = env.step(a)
        steps.append({"action": a, "observation": st["obs"]})
        adm = list(st["admissible"])
        if st["won"] and won_at is None:
            won_at = i
        if st["done"]:
            break
    return {"task": task, "family": units.family_of(task), "type": units.type_of(task),
            "initial_observation": r["obs"], "steps": steps, "won": won_at is not None, "all_admissible": all_adm,
            "replay_won_step": won_at}


def replay(wins: list[dict], factory, parallel: int = REPLAY_PARALLEL, cache: Path | None = None,
           deadline: float | None = None) -> dict:
    """task -> replay result for every success (``{unit: task, actions, metrics.won_step}``). Results are appended to
    ``cache`` (JSON lines, keyed by task + actions) as they come, so a retried followup does not replay twice. At
    ``deadline`` (``time.monotonic()``) no new replay starts; the game servers are closed and ReplayDeadline raised."""
    done: dict = {}
    if cache is not None and cache.is_file():
        for line in cache.read_text(encoding="utf-8").splitlines():
            try:
                x = json.loads(line)
            except ValueError:
                continue                  # a line cut by an earlier timeout
            if isinstance(x, dict) and x.get("key"):
                done[x["key"]] = x
    todo = [w for w in wins if _replay_key(w["unit"], w["actions"][: w["metrics"]["won_step"]]) not in done]
    local, proxies, lock = threading.local(), [], threading.Lock()

    def run(w):
        if deadline is not None and time.monotonic() > deadline:
            return None
        if not hasattr(local, "env"):
            local.env = factory()
            with lock:
                proxies.append(local.env)
        acts = w["actions"][: w["metrics"]["won_step"]]
        res = replay_one(local.env, w["unit"], acts)
        res["key"] = _replay_key(w["unit"], acts)
        with lock:
            done[res["key"]] = res
            if cache is not None:
                cache.parent.mkdir(parents=True, exist_ok=True)
                with cache.open("a", encoding="utf-8", newline="\n") as f:
                    f.write(json.dumps(res) + "\n")
        return res

    try:
        if todo:
            with ThreadPoolExecutor(max(1, min(parallel, REPLAY_PARALLEL))) as pool:
                got = list(pool.map(run, todo))
            if any(x is None for x in got):
                raise ReplayDeadline(f"replay deadline: {sum(x is not None for x in got)}/{len(todo)} new replays "
                                     f"done ({len(done)} cached); the next attempt goes on from the cache")
    finally:
        for p in proxies:
            p.close()
    return {w["unit"]: done[_replay_key(w["unit"], w["actions"][: w["metrics"]["won_step"]])] for w in wins}


def transition(res: dict) -> dict:
    return {k: res[k] for k in V6_FIELDS}


def ceiling(recs: list[dict], rule: dict) -> tuple[dict, list[str]]:
    """The stage-2 base-rate estimate at T* from the stage-1 records (rule ``ceiling``) and the NO-GO reason if it is
    outside the band."""
    c = rule["ceiling"]
    t_star, (lo, hi) = c["t_star"], c["band"]
    n = Counter(units.type_of(r["unit"]) for r in recs)
    w = Counter(units.type_of(r["unit"]) for r in recs
                if r["metrics"].get("won") and r["metrics"]["won_step"] <= t_star)
    pooled = sum(w.values()) / len(recs) if recs else 0.0
    share = {t: (w[t] / n[t] if n[t] else pooled) for t in units.TYPES}
    weights = units.MAIN_COUNTS
    est = sum(share[t] * weights[t] for t in units.TYPES) / sum(weights.values())
    out = {"t_star": t_star, "band": [lo, hi], "estimate": round(est, 4),
           "per_type_won_within_t_star": {t: round(share[t], 4) for t in units.TYPES},
           "weights": dict(weights), "inside": lo <= est <= hi}
    why = [] if out["inside"] else [
        f"NO-GO ceiling: estimated stage-2 base rate at T* = {t_star} is {est:.3f}, outside the B122 band [{lo}, {hi}] "
        f"(stage-1 wins within T* per type, weighted by the stage-2 type mix)"]
    return out, why


def build(records_path, main: list[str], factory, rule: dict | None = None, cache: Path | None = None,
          parallel: int = REPLAY_PARALLEL, deadline: float | None = None) -> tuple[dict, list[dict], list[str]]:
    """(report, self bank in V6 bank order, stage-2 games = all of ``main``). RuleError on records outside the plan;
    ReplayDeadline at the deadline; a game-server failure propagates (refused, the followup is retried). Invalid
    records or a ceiling breach end in NO-GO before any replay."""
    rule = rule if rule is not None else load_rule()
    tasks = load_build_tasks()
    recs = read_records(records_path, tasks)
    val, reasons = validity(recs, len(tasks), rule)
    ceil, why = ceiling(recs, rule)
    reasons += why
    wins = [r for r in recs if r["metrics"].get("won")]
    cut = [r["unit"] for r in wins if r.get("actions_truncated") or len(r["actions"]) < r["metrics"]["won_step"]]
    early = bool(reasons)                 # NO-GO already: no replay (no game server started)
    rep = {} if early else replay([r for r in wins if r["unit"] not in cut], factory, parallel, cache, deadline)
    mism = sorted(t for t, x in rep.items()
                  if x["replay_won_step"] != next(r["metrics"]["won_step"] for r in wins if r["unit"] == t))
    adopted = {t for t in rep if t not in mism}
    order = {t: i for i, t in enumerate(tasks)}
    bank = [transition(rep[t]) for t in sorted(adopted, key=order.get)]
    not_adopted = len(cut) + len(mism)
    nshare = round(not_adopted / len(wins), 4) if wins else 0.0
    if not early and nshare > rule["max_not_adopted_share"]:
        reasons.append(f"invalid: {not_adopted}/{len(wins)} successes not adopted (lab-truncated action lists "
                       f"{len(cut)}, replay not won at won_step {len(mism)}; limit {rule['max_not_adopted_share']})")
    if not reasons and len(bank) < rule["selection"]["min_bank"]:
        reasons.append(f"NO-GO: self bank has {len(bank)} transitions < k = {rule['selection']['min_bank']}")
    t_star, low = rule["ceiling"]["t_star"], rule["coverage"]["low_coverage_below"]
    per_type = Counter(b["type"] for b in bank)
    won_by_type = Counter(units.type_of(r["unit"]) for r in wins)
    within = Counter(units.type_of(r["unit"]) for r in wins if r["metrics"]["won_step"] <= t_star)
    n_by_type = Counter(units.type_of(r["unit"]) for r in recs)
    stage2 = list(main)
    report = {
        "decision": "GO" if not reasons else "NO-GO", "reasons": reasons, "validity": val, "ceiling": ceil,
        "replayed": not early,
        "successes": len(wins), "success_share": round(len(wins) / len(recs), 4) if recs else None,
        "per_type": {t: {"records": n_by_type.get(t, 0), "successes": won_by_type.get(t, 0),
                         "won_within_t_star": within.get(t, 0), "transitions": per_type.get(t, 0),
                         "low_coverage": per_type.get(t, 0) < low, "stage2_games": units.MAIN_COUNTS[t]}
                     for t in units.TYPES},
        "transitions": len(bank), "not_adopted": {"actions_truncated": sorted(cut), "replay_mismatch": mism},
        "not_adopted_share": nshare,
        "low_coverage_types": [t for t in units.TYPES if per_type.get(t, 0) < low],
        "transitions_won_after_t_star": sum(1 for b in bank if len(b["steps"]) > t_star),
        "stage2_units": len(stage2),
        "won_step": {"median": sorted(r["metrics"]["won_step"] for r in wins)[len(wins) // 2] if wins else None,
                     "max": max((r["metrics"]["won_step"] for r in wins), default=None)},
        "all_admissible": sum(1 for b in bank if b["all_admissible"]),
        "model": MODEL, "rule_sha256": sha256(RULE_FILE), "records_sha256": sha256(records_path),
        "n_build_games": len(tasks)}
    return report, bank, stage2


def write_bank(path: Path, bank: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(b) + "\n" for b in bank), encoding="utf-8", newline="\n")


def read_bank(path) -> list[dict]:
    """A self bank file; ValueError unless every line has exactly the V6 bank fields and is a won game."""
    out = []
    for i, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        b = json.loads(line)
        if not isinstance(b, dict) or tuple(b) != V6_FIELDS or b["won"] is not True or not b["steps"] \
                or any(set(s) != {"action", "observation"} for s in b["steps"]):
            raise ValueError(f"line {i} of {path} is not a won transition in the V6 bank format")
        out.append(b)
    if len({b["task"] for b in out}) != len(out):
        raise ValueError(f"{path}: duplicate games")
    return out


# --------------------------------------------------------------------------------------------- proxy (pilot A)
def proxy_from_pilot(raw, factory=None) -> list[dict]:
    """Pilot P-A successes (arm none preferred, else placebo; one per game), replayed: the proxy self bank for the
    offline length check (``selfbank_arms.check_blocks``). Never used for an envelope or a result."""
    from .envproxy import EnvProxy
    pilot, _ = units.load()
    by_unit = {units.lab_unit_id(units.PILOT_EXPERIMENT, t): t for t in pilot}
    best: dict = {}
    for r in _records(raw):
        m = r.get("metrics") or {}
        t = by_unit.get(r.get("unit"))
        if t is None or not m.get("won") or r.get("actions_truncated"):
            continue
        if t not in best or (r["arm"] == "none" and best[t]["arm"] != "none"):
            best[t] = dict(r, unit=t)
    wins = [best[t] for t in pilot if t in best]
    rep = replay(wins, factory or EnvProxy)
    return [transition(rep[w["unit"]]) for w in wins if rep[w["unit"]]["replay_won_step"] == w["metrics"]["won_step"]]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="stage-1 games and rule of ALFWORLD-API-HAIKU-SELFBANK")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--written-at", default="")
    ap.add_argument("--proxy-from-pilot")
    a = ap.parse_args(argv)
    pilot, main_ = units.load()
    if a.write:
        build_ = bank_tasks()
        probs = problems(build_, pilot, main_)
        if probs:
            print("REFUSED:", probs)
            return 1
        _dump(BUILD_UNITS, build_)
        write_rule(a.written_at or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    if a.proxy_from_pilot:
        bank = proxy_from_pilot(a.proxy_from_pilot)
        write_bank(PROXY_BANK, bank)
        print(f"proxy bank: {len(bank)} transitions -> {PROXY_BANK}")
    probs = problems(load_build_tasks(), pilot, main_) + rule_problems()
    print(json.dumps({"build": len(load_build_tasks()), "problems": probs}))
    return 1 if probs else 0


if __name__ == "__main__":
    sys.exit(main())
