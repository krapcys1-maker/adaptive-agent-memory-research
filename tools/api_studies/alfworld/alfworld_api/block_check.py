"""Offline block check (no model, no game): every arm's block for every unit at seed 0, before any paid episode.

For the 300 main games (goals from ``instr/data/unit_goals.json``) and, when ``data/pilot_goals.json`` exists (written
by ``smoke --goals`` from the games' first observations in WSL), the 60 pilot games: block metrics of every arm as the
runner computes them (``arms.select``), including the experience_memory parity certificate (package block == V6
retrieved_task block, byte for byte, same sources). Result: ``instrument/block_check.json`` with the per-arm summary
(memory tokens, |block_length_diff| maxima, contract violations) used for the arm contracts and the cost estimate.

    python -X utf8 -m alfworld_api.block_check
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from . import arms, units

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "instrument" / "block_check.json"
PILOT_GOALS = ROOT / "data" / "pilot_goals.json"
GOALS = ROOT / "instr" / "data" / "unit_goals.json"
# arm contracts of the main envelope (metrics of every record; checked here on the planned blocks)
CONTRACTS = {
    "none": {"memory_tokens": {"eq": 0}},
    "placebo": {"block_length_diff": {"max_abs": 0.03}, "content_tokens": {"eq": 0}},
    "retrieved_task": {"memory_tokens": {"min": 1}, "block_length_diff": {"eq": 0.0}, "content_tokens": {"min": 1}},
    "experience_memory": {"memory_tokens": {"min": 1}, "block_length_diff": {"eq": 0.0}, "content_tokens": {"min": 1},
                          "sources_parity": {"eq": 1}, "prompt_parity_mismatch_steps": {"eq": 0}},
    "mismatched_type": {"memory_tokens": {"min": 1}, "overlap_with_retrieved": {"eq": 0},
                        "block_length_diff": {"max_abs": 0.05}, "content_tokens": {"min": 1}, "_share": 0.05},
}
# mismatched_type: V5B/V6 rule "closest pair of the least similar half, even if more than 3% off" -> at seed 0 11 of the
# 300 main games are above 5% (max 0.158); the contract tolerates that share (_share), the analysis reports the diffs


def _ok(v, rule: dict) -> bool:
    if v is None:
        return False
    for op, x in rule.items():
        if (op == "eq" and v != x) or (op == "min" and v < x) or (op == "max" and v > x) \
                or (op == "max_abs" and abs(v) > x):
            return False
    return True


def check_units(tasks: list[str], goals: dict, arm_list=arms.ARMS) -> dict:
    if "experience_memory" in arm_list:
        arms.init_package(tasks)
    per_arm = {a: {"n": 0, "memory_tokens": [], "block_length_diff": [], "violations": []} for a in arm_list}
    for t in tasks:
        for a in arm_list:
            s = arms.select(t, goals[t], a, 0)
            m = {**s["metrics"], "memory_tokens": s["memory_tokens"], "prompt_parity_mismatch_steps":
                 int(s["suffix"] != s["ref_suffix"])}
            d = per_arm[a]
            d["n"] += 1
            d["memory_tokens"].append(s["memory_tokens"])
            if m["block_length_diff"] is not None:
                d["block_length_diff"].append(m["block_length_diff"])
            bad = [k for k, rule in CONTRACTS[a].items() if k != "_share" and not _ok(m.get(k), rule)]
            if bad:
                d["violations"].append({"task": t, "metrics": bad, "values": {k: m.get(k) for k in bad}})
    out = {}
    for a, d in per_arm.items():
        mt, bl = d["memory_tokens"], d["block_length_diff"]
        out[a] = {"n": d["n"], "memory_tokens_mean": round(sum(mt) / len(mt), 1) if mt else None,
                  "memory_tokens_max": max(mt) if mt else None,
                  "block_length_diff_max_abs": max((abs(x) for x in bl), default=None),
                  "violations": len(d["violations"]), "violation_examples": d["violations"][:5],
                  "ok": len(d["violations"]) <= CONTRACTS[a].get("_share", 0) * d["n"]}
    return out


def main(argv=None) -> int:
    goals = json.loads(GOALS.read_text(encoding="utf-8"))
    pilot, main_ = units.load()
    rep = {"contracts": CONTRACTS, "seed": 0,
           "main": {"units": len(main_), "units_sha256": units.sha256(units.MAIN_FILE),
                    "arms": check_units(main_, goals)}}
    if PILOT_GOALS.is_file():
        pg = json.loads(PILOT_GOALS.read_text(encoding="utf-8"))
        rep["pilot"] = {"units": len(pilot), "goals_sha256": hashlib.sha256(PILOT_GOALS.read_bytes()).hexdigest(),
                        "arms": check_units(pilot, pg, arms.PILOT_ARMS)}
    rep["ok"] = all(v["ok"] for part in ("main", "pilot") if part in rep
                    for v in rep[part]["arms"].values())
    OUT.write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({part: {a: {k: v[k] for k in ("memory_tokens_mean", "block_length_diff_max_abs", "violations")}
                             for a, v in rep[part]["arms"].items()} for part in ("main", "pilot") if part in rep}))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
