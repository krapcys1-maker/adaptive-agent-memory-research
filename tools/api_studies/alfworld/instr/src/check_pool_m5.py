"""M5 pool and job checks (used by agent_m5.py before any episode; also a CLI for a full pool file).

The M5 pool is the reserved set of 206 fresh ALFWorld `train` games from the lab's generator pool_gen
(WO-2a556c3cda): pick_two_obj_and_place 122, pick_and_place_simple 54, pick_clean_then_place_in_recep 30. The lab code
pins the pool (units_file and its sha256 in the child envelope). data/units.json of this instrument is the V6 unit
list inherited from the parent instrument; it is NOT the M5 pool, and every one of its games is refused as an M5 unit.

What this file can check from the instrument's own files (parent data, unchanged):
- the split is `train` (valid_seen / valid_unseen refused);
- the task type is one of the three M5 types;
- the family (the ALFWorld task directory) is not a family of the V6 bank (data/bank.jsonl), of the V6 units
  (data/units.json) or of the pilot games (data/pilot_units.json), and is not in data/families.json (770 entries);
- full pool only: n = 206, the type counts above, one game per family.
Disjointness from the V4 and V5 games rests on pool_gen (its exclusion list); the V5B test games are the V6 bank and the
V5B bank families are the V6 units, so both are checked here.

Jobs on pilot games are positive-control / smoke jobs of the lab's sensitivity step (parent envelope) and are allowed.
CLI:  python src/check_pool_m5.py <pool.json>   (a JSON list of tasks or unit ids "<hash>~<task>")
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE) if os.path.isdir(os.path.join(os.path.dirname(HERE), "instrument")) else HERE

M5_N = 206
M5_TYPES = {"pick_two_obj_and_place": 122, "pick_and_place_simple": 54, "pick_clean_then_place_in_recep": 30}
CATALOGUE_ARMS = ("none", "placebo", "experience_memory")
CONTROL_ARMS = ("oracle_self", "scripted_expert", "scripted_null", "oracle_steps", "placebo")


class PoolError(ValueError):
    pass


def task_of(unit_or_task: str) -> str:
    return unit_or_task.split("~", 1)[-1]


def family_of(task: str) -> str:
    return task.split("/")[1]


def type_of(task: str) -> str:
    return family_of(task).split("-")[0]


def load_reference(base: str = BASE) -> dict:
    """Families and tasks the M5 units must not share, from the parent data files."""
    data = os.path.join(base, "data")
    bank = [json.loads(line) for line in open(os.path.join(data, "bank.jsonl"), encoding="utf-8") if line.strip()]
    v6_units = json.load(open(os.path.join(data, "units.json"), encoding="utf-8"))
    pilot = json.load(open(os.path.join(data, "pilot_units.json"), encoding="utf-8"))
    families = json.load(open(os.path.join(data, "families.json"), encoding="utf-8"))
    pilot_tasks = {task_of(t) for t in pilot}
    return {
        "bank_families": {b.get("family") or family_of(b["task"]) for b in bank},
        "bank_tasks": {b["task"] for b in bank},
        "v6_unit_families": {family_of(task_of(t)) for t in v6_units},
        "pilot_tasks": pilot_tasks,
        "pilot_families": {family_of(t) for t in pilot_tasks},
        "known_families": set(families.values()) | {family_of(t) for t in families},
    }


def unit_problems(task: str, ref: dict) -> list:
    """Why `task` cannot be an M5 unit (empty list = acceptable)."""
    parts = task.split("/")
    if len(parts) < 3 or parts[0] != "train":
        return [f"{task}: not a train game"]
    fam, out = family_of(task), []
    if type_of(task) not in M5_TYPES:
        out.append(f"{task}: type {type_of(task)} is not an M5 type")
    if fam in ref["bank_families"]:
        out.append(f"{task}: family is in the V6 bank")
    if fam in ref["v6_unit_families"]:
        out.append(f"{task}: family is a V6 unit family (data/units.json is not the M5 pool)")
    if fam in ref["pilot_families"]:
        out.append(f"{task}: family is a pilot family")
    if fam in ref["known_families"] and not out:
        out.append(f"{task}: family is in the V6 families map (bank, V6 units or pilot)")
    return out


def check_jobs(jobs: list, ref: dict) -> list:
    """Problems of one batch of jobs; empty list = the batch may run."""
    probs = []
    for j in jobs:
        task, arm = j.get("task", ""), j.get("arm")
        if "~" in str(j.get("unit", "")) and task_of(j["unit"]) != task:
            probs.append(f"{j.get('unit')}: unit id does not end with its task")
        if task.split("/")[0] != "train":
            probs.append(f"{task}: refusing a game outside train (valid_unseen is never used)")
            continue
        if j.get("control") == "positive":
            if arm not in CONTROL_ARMS:
                probs.append(f"{task}: arm {arm} is not allowed in a positive-control job")
            if task not in ref["pilot_tasks"]:
                probs.append(f"{task}: positive-control job on a game that is not a pilot game")
            continue
        if arm not in CATALOGUE_ARMS:
            probs.append(f"{task}: arm {arm} is not in the M5 catalogue {CATALOGUE_ARMS}")
        if task in ref["pilot_tasks"]:
            continue  # smoke job of the sensitivity step on a pilot game
        probs.extend(unit_problems(task, ref))
    return probs


def check_pool(units: list, ref: dict) -> list:
    """Problems of a full M5 pool (list of tasks or unit ids)."""
    tasks = [task_of(u) for u in units]
    probs = []
    if len(tasks) != M5_N:
        probs.append(f"pool has {len(tasks)} games, M5 needs {M5_N}")
    if len(set(tasks)) != len(tasks):
        probs.append("pool has duplicate games")
    fams = Counter(family_of(t) for t in tasks if t.count("/") >= 2)
    if any(c > 1 for c in fams.values()):
        probs.append("pool has more than one game of a family")
    types = Counter(type_of(t) for t in tasks if t.count("/") >= 2)
    if dict(types) != M5_TYPES:
        probs.append(f"type counts {dict(sorted(types.items()))} differ from {M5_TYPES}")
    for t in tasks:
        probs.extend(unit_problems(t, ref))
    return probs


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print(__doc__.strip().splitlines()[-1])
        return 2
    units = json.load(open(argv[0], encoding="utf-8"))
    probs = check_pool(units, load_reference())
    print(json.dumps({"games": len(units), "problems": probs[:20], "n_problems": len(probs)}, indent=1))
    return 1 if probs else 0


if __name__ == "__main__":
    sys.exit(main())
