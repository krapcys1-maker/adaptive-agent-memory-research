"""Pilot P-A rule (plan PLAN-BADAN-HAIKU-2026-12-08 §3.2): validity, the step-limit curve r(T) and T*.

The rule's numbers live in ``pilot/pilot_rule.json`` (written before any pilot episode; its sha256 is recorded in every
result and checked by the main runner). This module only reads it and applies it to the pilot's records (the lab's
``raw.jsonl`` of job ALFWORLD-API-HAIKU-HARD-PILOT/c<k>, or the runner's own output):

1. Records: one per (pilot unit, arm none/placebo, seed 0) at most, all from claude-haiku-5-5 in HARD mode with T* = 50.
   Missing records (episode errors the lab could not recover) <= ``max_missing_share`` of the planned 120.
2. Validity: refusals <= ``max_refusal_share`` of all answers; ``untagged_not_truncated`` <= ``max_untagged_per_step``
   per step (pooled); placebo |block_length_diff| <= ``placebo_max_abs_diff`` in every placebo record.
3. r(T) for T in ``t_grid``: per arm, the share of games won within <= T steps, each type weighted equally (mean of
   the per-type shares over the types present); r(T) = mean of the none and placebo values.
4. NO-GO ceiling if r(min T) > ``ceiling``; NO-GO floor if r(50) < ``floor`` (instrument defect). Otherwise
   T* = the largest T with r(T) <= ``ceiling``; GO when r(T*) >= ``min_r_at_t_star`` and both arms are within
   ``arm_band`` at T*; else NO-GO (band).
Descriptive: r(T) on the subset clean/cool/heat (A'), per-type shares, won-step distribution.
"""
from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from pathlib import Path

from . import units

ROOT = Path(__file__).resolve().parents[1]
RULE_FILE = ROOT / "pilot" / "pilot_rule.json"
MODEL = "claude-haiku-5-5"
ARMS = ("none", "placebo")


class RuleError(ValueError):
    """The records cannot be evaluated (wrong model, wrong units, malformed): neither GO nor NO-GO."""


def load_rule(path: Path = RULE_FILE) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _records(path) -> list[dict]:
    out = []
    for i, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                out.append(json.loads(line))
            except ValueError as e:
                raise RuleError(f"line {i} of {path}: {e}") from None
    return out


def curve(recs: list[dict], tasks_by_unit: dict, grid, types=None) -> dict:
    """{arm: {T: type-weighted share won within <= T}} for the arms in ARMS."""
    out = {}
    for arm in ARMS:
        by_type = defaultdict(list)
        for r in recs:
            if r["arm"] != arm:
                continue
            t = units.type_of(tasks_by_unit[r["unit"]])
            if types is None or t in types:
                by_type[t].append(r["metrics"].get("won_step"))
        out[arm] = {}
        for T in grid:
            shares = [sum(1 for w in ws if w is not None and w <= T) / len(ws) for ws in by_type.values() if ws]
            out[arm][T] = round(sum(shares) / len(shares), 4) if shares else None
    return out


def evaluate(records_path, rule_path: Path = RULE_FILE, pilot_tasks: list[str] | None = None) -> dict:
    rule = load_rule(rule_path)
    tasks = pilot_tasks if pilot_tasks is not None else json.loads((ROOT / "data" / "pilot_units.json").read_text(
        encoding="utf-8"))
    if tasks != rule["pilot_tasks"]:
        raise RuleError("pilot unit list differs from the rule file")
    exp = rule["experiment"]
    by_unit = {units.lab_unit_id(exp, t): t for t in tasks}
    by_unit.update({t: t for t in tasks})                  # the runner's own output may carry plain tasks too
    recs = _records(records_path)
    seen, keep = set(), []
    for r in recs:
        if not isinstance(r, dict) or "error" in r:
            continue
        m = r.get("metrics")
        if r.get("unit") not in by_unit or r.get("arm") not in ARMS or r.get("seed") != 0:
            raise RuleError(f"record outside the pilot plan: {r.get('unit')} {r.get('arm')} {r.get('seed')}")
        if not isinstance(m, dict) or m.get("model") != MODEL or m.get("api_model") != MODEL \
                or m.get("mode") != "hard" or m.get("t_star") != 50 or m.get("pilot") is not True:
            raise RuleError(f"record not from the {MODEL} HARD pilot runner: {r.get('unit')} {r.get('arm')}")
        ws = m.get("won_step")
        if ws is not None and (isinstance(ws, bool) or not isinstance(ws, int) or not 1 <= ws <= 50):
            raise RuleError(f"bad won_step {ws!r} in {r.get('unit')}")
        if bool(r.get("solved")) != (ws is not None):
            raise RuleError(f"solved disagrees with won_step at T* = 50 in {r.get('unit')} {r.get('arm')}")
        key = (by_unit[r["unit"]], r["arm"])
        if key in seen:
            raise RuleError(f"duplicate record {key}")
        seen.add(key)
        keep.append(dict(r, unit=by_unit[r["unit"]]))
    planned = len(tasks) * len(ARMS)
    missing = planned - len(keep)
    tasks_by_unit = {t: t for t in tasks}
    steps = sum(int(r["metrics"].get("steps") or 0) for r in keep)
    untagged = sum(int(r["metrics"].get("untagged_not_truncated") or 0) for r in keep)
    answers = sum(int(r["metrics"].get("api_answers") or 0) for r in keep)
    refusals = sum(int(r["metrics"].get("api_refusals") or 0) for r in keep)
    cats = defaultdict(int)
    for r in keep:
        for k, v in (r["metrics"].get("api_refusal_categories") or {}).items():
            cats[k] += int(v or 0)
    pl = [r["metrics"].get("block_length_diff") for r in keep if r["arm"] == "placebo"]
    pl_bad = sum(1 for d in pl if d is None or abs(d) > rule["placebo_max_abs_diff"])
    validity = {"records": len(keep), "planned": planned, "missing": missing,
                "missing_share": round(missing / planned, 4),
                "refusal_share": round(refusals / answers, 4) if answers else None, "refusals": refusals,
                "answers": answers, "refusal_categories": dict(cats),
                "untagged_not_truncated_per_step": round(untagged / steps, 4) if steps else None,
                "placebo_block_length_diff_max_abs": max((abs(d) for d in pl if d is not None), default=None),
                "placebo_records_over_tolerance": pl_bad}
    reasons = []
    if validity["missing_share"] > rule["max_missing_share"]:
        reasons.append(f"invalid: {missing}/{planned} records missing (limit {rule['max_missing_share']})")
    if validity["refusal_share"] is None or validity["refusal_share"] > rule["max_refusal_share"]:
        reasons.append(f"invalid: refusals {refusals}/{answers} (limit {rule['max_refusal_share']})")
    if validity["untagged_not_truncated_per_step"] is None \
            or validity["untagged_not_truncated_per_step"] > rule["max_untagged_per_step"]:
        reasons.append(f"invalid: untagged_not_truncated {untagged}/{steps} steps (limit {rule['max_untagged_per_step']})")
    if pl_bad:
        reasons.append(f"invalid: {pl_bad} placebo records with |block_length_diff| > {rule['placebo_max_abs_diff']}")
    if any(not [r for r in keep if r["arm"] == a] for a in ARMS):
        reasons.append("invalid: an arm has no records")
    grid = [int(t) for t in rule["t_grid"]]
    per_arm = curve(keep, tasks_by_unit, grid) if not reasons else {a: {} for a in ARMS}
    r_t = {T: (round((per_arm["none"][T] + per_arm["placebo"][T]) / 2, 4) if not reasons else None) for T in grid}
    t_star = None
    if not reasons:
        if r_t[grid[0]] > rule["ceiling"]:
            reasons.append(f"NO-GO ceiling: r({grid[0]}) = {r_t[grid[0]]} > {rule['ceiling']}")
        elif r_t[grid[-1]] < rule["floor"]:
            reasons.append(f"NO-GO floor: r({grid[-1]}) = {r_t[grid[-1]]} < {rule['floor']} (instrument defect)")
        else:
            t_star = max(T for T in grid if r_t[T] <= rule["ceiling"])
            lo, hi = rule["arm_band"]
            if r_t[t_star] < rule["min_r_at_t_star"]:
                reasons.append(f"NO-GO band: r(T* = {t_star}) = {r_t[t_star]} < {rule['min_r_at_t_star']}")
            for a in ARMS:
                v = per_arm[a][t_star]
                if not lo <= v <= hi:
                    reasons.append(f"NO-GO band: {a} at T* = {t_star} is {v}, outside [{lo}, {hi}]")
    decision = "GO" if t_star is not None and not reasons else "NO-GO"
    sub = rule.get("descriptive_types_a_prime") or []
    desc = curve(keep, tasks_by_unit, grid, set(sub)) if keep and not any("invalid" in x for x in reasons) else {}
    won_steps = sorted(r["metrics"]["won_step"] for r in keep if r["metrics"].get("won_step") is not None)
    return {"decision": decision, "t_star": t_star if decision == "GO" else None, "t_star_candidate": t_star,
            "reasons": reasons, "r": {str(T): v for T, v in r_t.items()},
            "per_arm": {a: {str(T): v for T, v in d.items()} for a, d in per_arm.items()},
            "a_prime_descriptive": {"types": sub, "per_arm": {a: {str(T): v for T, v in d.items()}
                                                              for a, d in desc.items()}},
            "won_steps": won_steps, "validity": validity, "model": MODEL,
            "rule_sha256": hashlib.sha256(Path(rule_path).read_bytes()).hexdigest(),
            "records_sha256": hashlib.sha256(Path(records_path).read_bytes()).hexdigest(),
            "n_units": len(tasks)}
