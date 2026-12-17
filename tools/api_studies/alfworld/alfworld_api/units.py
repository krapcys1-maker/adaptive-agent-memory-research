"""Units of ALFWORLD-API-HAIKU-HARD: the pilot P-A (60 games) and the main pool (300 V6 games), with checks in code.

Pilot P-A (plan 3.2): 10 games per type from the A2 list (``data/a2_candidates_2026-12-01.json``, key
``optionA2_outside_memory_banks``: one unused game per family, families outside every memory bank; copied from the
coordinator's scratchpad of 1.12 and pinned by sha256 below). Choice: per type, the 10 games with the smallest
sha256("alfworld-api-haiku-hard-pilot|<task>") (look_at has exactly 10). Checked in code (:func:`problems`): train
split, 10 per type, one game per family, games disjoint from the 300 V6 main games, from the V6 bank, the V6 unit list
(360) and the V6 positive-control pilot (60); families disjoint from the V6 bank families and from the V6 main
families (the plan requires bank families; main-family disjointness also holds and is checked).

Main pool (plan 4.1): the 300 games of ALFWORLD-LADDER-R4-V6/c1 (``data/v6_c1_job.json``: the lab's own selection of
one game per family from the V6 unit list), bank = V6 bank (350, disjoint by family). Lab unit ids:
``lab_unit_id(experiment, task)`` (same definition as ``aamr_coord.autolab.measure.lab_unit_id``).

    python -m alfworld_api.units --write    writes data/pilot_units.json, data/main_units.json, data/families.json
    python -m alfworld_api.units            checks them (exit 1 on any problem)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
INSTR_DATA = ROOT / "instr" / "data"
A2_FILE = DATA / "a2_candidates_2026-12-01.json"
A2_SHA256 = "23f2752c233d39b2bd4213eb4bdf2c02dff3b5d4a39975042f68ba3c87265b20"
A2_KEY = "optionA2_outside_memory_banks"
V6_JOB = DATA / "v6_c1_job.json"
V6_UNITS_SHA256 = "d590c5726b1c8db974b79a205ea13d7ce3223f6e2c4143be81e1129d9c8cff4b"   # job.json units_sha256
PILOT_FILE, MAIN_FILE, FAMILIES_FILE = DATA / "pilot_units.json", DATA / "main_units.json", DATA / "families.json"
PILOT_EXPERIMENT = "alfworld-api-haiku-hard-pilot"
EXPERIMENT = "alfworld-api-haiku-hard-v1"
TYPES = ("look_at_obj_in_light", "pick_and_place_simple", "pick_clean_then_place_in_recep",
         "pick_cool_then_place_in_recep", "pick_heat_then_place_in_recep", "pick_two_obj_and_place")
PER_TYPE = 10
MAIN_COUNTS = {"pick_clean_then_place_in_recep": 53, "pick_two_obj_and_place": 53, "look_at_obj_in_light": 50,
               "pick_cool_then_place_in_recep": 49, "pick_heat_then_place_in_recep": 49, "pick_and_place_simple": 46}


def sha256(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def lab_unit_id(experiment: str, task: str) -> str:
    return hashlib.sha256(f"{experiment}|{task}".encode("utf-8")).hexdigest()[:10] + "~" + str(task)


def task_of(unit: str) -> str:
    return unit.split("~", 1)[1] if "~" in unit else unit


def family_of(task: str) -> str:
    return task.split("/")[1]


def type_of(task: str) -> str:
    return family_of(task).split("-")[0]


def _json(p: Path):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def a2_by_type() -> dict:
    if sha256(A2_FILE) != A2_SHA256:
        raise ValueError(f"{A2_FILE.name} differs from its pinned sha256")
    return _json(A2_FILE)[A2_KEY]["units_by_type"]


def v6_main_tasks() -> list[str]:
    job = _json(V6_JOB)
    units = job["units"]
    if hashlib.sha256(json.dumps(units).encode("utf-8")).hexdigest() != V6_UNITS_SHA256 \
            or job.get("units_sha256") != V6_UNITS_SHA256:
        raise ValueError("V6 c1 unit list differs from its pin")
    return [task_of(u) for u in units]


def bank() -> list[dict]:
    return [json.loads(x) for x in (INSTR_DATA / "bank.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]


def select_pilot() -> list[str]:
    """10 per type from A2, ordered by type then by the selection hash (deterministic)."""
    out = []
    by = a2_by_type()
    for t in TYPES:
        games = sorted(by[t], key=lambda g: (hashlib.sha256(f"{PILOT_EXPERIMENT}|{g}".encode()).hexdigest(), g))
        out += games[:PER_TYPE]
    return out


def problems(pilot: list[str], main: list[str]) -> list[str]:
    """Every rule of plan 3.2 / 4.1 on the two unit lists (empty = all hold)."""
    p = []
    b = bank()
    bank_tasks, bank_fams = {x["task"] for x in b}, {x.get("family") or family_of(x["task"]) for x in b}
    v6_units = set(_json(INSTR_DATA / "units.json"))
    pc_pilot = set(_json(INSTR_DATA / "pilot_units.json"))
    main_set, main_fams = set(main), {family_of(t) for t in main}
    a2 = {g for v in a2_by_type().values() for g in v}
    for name, tasks in (("pilot", pilot), ("main", main)):
        if len(set(tasks)) != len(tasks):
            p.append(f"{name}: duplicate games")
        fams = Counter(family_of(t) for t in tasks)
        if any(c > 1 for c in fams.values()):
            p.append(f"{name}: more than one game of a family")
        bad = [t for t in tasks if t.split("/")[0] != "train" or t.count("/") != 2]
        if bad:
            p.append(f"{name}: games outside train: {bad[:3]}")
        if {family_of(t) for t in tasks} & bank_fams:
            p.append(f"{name}: families shared with the V6 bank")
        if set(tasks) & bank_tasks:
            p.append(f"{name}: games in the V6 bank")
    if dict(Counter(type_of(t) for t in pilot)) != {t: PER_TYPE for t in TYPES}:
        p.append(f"pilot: type counts {dict(Counter(type_of(t) for t in pilot))} are not {PER_TYPE} per type")
    if not set(pilot) <= a2:
        p.append("pilot: games outside the A2 list")
    if set(pilot) & main_set:
        p.append("pilot: games shared with the 300 V6 main games")
    if {family_of(t) for t in pilot} & main_fams:
        p.append("pilot: families shared with the 300 V6 main games")
    if set(pilot) & (v6_units | pc_pilot):
        p.append("pilot: games in the V6 unit list or the V6 positive-control pilot")
    if pilot != select_pilot():
        p.append("pilot: not the deterministic A2 selection")
    if len(main) != 300 or dict(Counter(type_of(t) for t in main)) != MAIN_COUNTS:
        p.append(f"main: {len(main)} games, types {dict(Counter(type_of(t) for t in main))}")
    if not main_set <= v6_units:
        p.append("main: games outside the V6 unit list")
    return p


def families_map(pilot: list[str], main: list[str]) -> dict:
    """task -> family for every unit (pilot, main) and every bank walkthrough (lab leakage control)."""
    out = {t: family_of(t) for t in list(pilot) + list(main)}
    for x in bank():
        out[x["task"]] = x.get("family") or family_of(x["task"])
    return dict(sorted(out.items()))


def _dump(p: Path, obj) -> None:
    p.write_text(json.dumps(obj, indent=1) + "\n", encoding="utf-8", newline="\n")


def load() -> tuple[list[str], list[str]]:
    return _json(PILOT_FILE), _json(MAIN_FILE)


def pilot_unit_ids() -> list[str]:
    return [lab_unit_id(PILOT_EXPERIMENT, t) for t in _json(PILOT_FILE)]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="pilot / main units of ALFWORLD-API-HAIKU-HARD")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    if a.write:
        pilot, main_ = select_pilot(), v6_main_tasks()
        probs = problems(pilot, main_)
        if probs:
            print("REFUSED:", probs)
            return 1
        _dump(PILOT_FILE, pilot)
        _dump(MAIN_FILE, main_)
        _dump(FAMILIES_FILE, families_map(pilot, main_))
    pilot, main_ = load()
    probs = problems(pilot, main_)
    if _json(FAMILIES_FILE) != families_map(pilot, main_):
        probs.append("data/families.json is stale")
    if main_ != v6_main_tasks():
        probs.append("data/main_units.json differs from the V6 c1 job")
    print(json.dumps({"pilot": len(pilot), "main": len(main_), "problems": probs}))
    return 1 if probs else 0


if __name__ == "__main__":
    sys.exit(main())
