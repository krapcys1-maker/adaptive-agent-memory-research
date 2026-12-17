"""Units and bank of F2-1 ALFWORLD-API-HAIKU-REP-T20-V1 (replication of study A on disjoint game families).

Plan: ``<lab>/plans/PLAN-BADAN-HAIKU-FALA2-2026-12-08.md`` section 2 (F2-1) and 3.4 item 1.

- **Games (units):** 300 of the 350 SELFBANK-BUILD games (``selfbank/build_units.json`` = the V6 bank games = the V5B
  test games), 50 per task type: per type the 50 games with the smallest sha256("<experiment>|<task>") (look_at has
  exactly 50). Written to ``data/rep_units.json``.
- **Bank:** the V5B bank (360 planner walkthroughs), copied byte for byte from
  ``<lab>/lab-alfworld-ladder-v5b/data/bank.jsonl`` to ``data/rep/v5b_bank.jsonl`` and pinned by sha256.
- **Goals:** the units are V6 bank games, so their first observation (and goal line) is in the V6 bank
  (``instr/data/bank.jsonl``); ``data/rep_goals.json`` holds them for the offline block check.

Checked in code (:func:`problems`; exit 1 from the CLI on any problem):
train split, 300 games, 50 per type, one game per family, every game in the SELFBANK-BUILD list and in the V6 bank;
**disjoint from study A**: no game and no family of A's 300 main games or A's 60 pilot games; **disjoint from the
V5B bank** by game and by family (no leakage); the bank file matches its pin; the selection is the deterministic one.

    python -X utf8 -m alfworld_api.rep_units --write    writes data/rep_units.json, data/rep_families.json, data/rep_goals.json
    python -X utf8 -m alfworld_api.rep_units            checks them (exit 1 on any problem)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from . import units

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
EXPERIMENT = "alfworld-api-haiku-rep-t20-v1"
PROGRAM = "ALFWORLD-API-HAIKU-REP-T20-V1B"
PER_TYPE = 50
BUILD_UNITS_FILE = ROOT / "selfbank" / "build_units.json"
BUILD_UNITS_SHA256 = "5e193728c78888e40397b209509d2210123594d67c34c79d58458b7eb7807842"
BANK_FILE = DATA / "rep" / "v5b_bank.jsonl"
BANK_SOURCE = "<lab>/lab-alfworld-ladder-v5b/data/bank.jsonl"
BANK_SHA256 = "67a747a0a548f1554a3d2dcb5eef64ca7b025cd4eabac8ced3d1e5103a3d8ef8"
UNITS_FILE, FAMILIES_FILE, GOALS_FILE = DATA / "rep_units.json", DATA / "rep_families.json", DATA / "rep_goals.json"
V6_BANK_FILE = ROOT / "instr" / "data" / "bank.jsonl"


def _json(p: Path):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def _jsonl(p: Path) -> list[dict]:
    return [json.loads(x) for x in Path(p).read_text(encoding="utf-8").splitlines() if x.strip()]


def build_tasks() -> list[str]:
    if units.sha256(BUILD_UNITS_FILE) != BUILD_UNITS_SHA256:
        raise ValueError("selfbank/build_units.json differs from its pinned sha256")
    return _json(BUILD_UNITS_FILE)


def bank() -> list[dict]:
    """The V5B bank (sha256 checked)."""
    if units.sha256(BANK_FILE) != BANK_SHA256:
        raise ValueError(f"{BANK_FILE.name} differs from its pinned sha256 (V5B bank)")
    return _jsonl(BANK_FILE)


def select() -> list[str]:
    """50 per type from the SELFBANK-BUILD games, ordered by type then by the selection hash (deterministic)."""
    by: dict[str, list[str]] = {}
    for t in build_tasks():
        by.setdefault(units.type_of(t), []).append(t)
    out = []
    for ty in units.TYPES:
        games = sorted(by.get(ty, []), key=lambda g: (hashlib.sha256(f"{EXPERIMENT}|{g}".encode()).hexdigest(), g))
        out += games[:PER_TYPE]
    return out


def a_tasks() -> tuple[list[str], list[str]]:
    """Study A's games: (pilot 60, main 300)."""
    return units.load()


def problems(rep: list[str]) -> list[str]:
    p = []
    try:
        b = bank()
    except ValueError as e:
        return [str(e)]
    bank_tasks = {x["task"] for x in b}
    bank_fams = {x.get("family") or units.family_of(x["task"]) for x in b}
    a_pilot, a_main = a_tasks()
    a_games = set(a_pilot) | set(a_main)
    a_fams = {units.family_of(t) for t in a_games}
    v6_bank = {x["task"] for x in _jsonl(V6_BANK_FILE)}
    if len(rep) != 300 or len(set(rep)) != len(rep):
        p.append(f"{len(rep)} games ({len(set(rep))} distinct), not 300")
    if dict(Counter(units.type_of(t) for t in rep)) != {t: PER_TYPE for t in units.TYPES}:
        p.append(f"type counts {dict(Counter(units.type_of(t) for t in rep))} are not {PER_TYPE} per type")
    if any(c > 1 for c in Counter(units.family_of(t) for t in rep).values()):
        p.append("more than one game of a family")
    bad = [t for t in rep if t.split("/")[0] != "train" or t.count("/") != 2]
    if bad:
        p.append(f"games outside train: {bad[:3]}")
    try:
        build = set(build_tasks())
        if not set(rep) <= build:
            p.append("games outside the SELFBANK-BUILD list")
    except ValueError as e:
        p.append(str(e))
    if not set(rep) <= v6_bank:
        p.append("games outside the V6 bank (no first observation for the goal)")
    if set(rep) & a_games:
        p.append(f"games shared with study A: {sorted(set(rep) & a_games)[:3]}")
    if {units.family_of(t) for t in rep} & a_fams:
        p.append(f"families shared with study A: {sorted({units.family_of(t) for t in rep} & a_fams)[:3]}")
    if set(rep) & bank_tasks:
        p.append("games in the V5B bank")
    if {units.family_of(t) for t in rep} & bank_fams:
        p.append("families shared with the V5B bank (leakage)")
    if rep != select():
        p.append("not the deterministic selection")
    return p


def goals_map(rep: list[str]) -> dict:
    from .v6 import A
    by = {x["task"]: x for x in _jsonl(V6_BANK_FILE)}
    return {t: A.goal_of(by[t]["initial_observation"]) for t in rep}


def families_map(rep: list[str]) -> dict:
    """task -> family for every unit and every V5B bank walkthrough (lab leakage control)."""
    out = {t: units.family_of(t) for t in rep}
    for x in bank():
        out[x["task"]] = x.get("family") or units.family_of(x["task"])
    return dict(sorted(out.items()))


def load() -> list[str]:
    return _json(UNITS_FILE)


def unit_ids(rep: list[str] | None = None) -> list[str]:
    return [units.lab_unit_id(EXPERIMENT, t) for t in (load() if rep is None else rep)]


def all_problems() -> list[str]:
    """Checks of the written files (the runner and make_envelope refuse on any)."""
    if not UNITS_FILE.is_file():
        return ["data/rep_units.json missing (python -m alfworld_api.rep_units --write)"]
    rep = load()
    probs = problems(rep)
    if not probs:
        if not FAMILIES_FILE.is_file() or _json(FAMILIES_FILE) != families_map(rep):
            probs.append("data/rep_families.json is stale")
        if not GOALS_FILE.is_file() or _json(GOALS_FILE) != goals_map(rep):
            probs.append("data/rep_goals.json is stale")
    return probs


def _dump(p: Path, obj) -> None:
    p.write_text(json.dumps(obj, indent=1) + "\n", encoding="utf-8", newline="\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="units of ALFWORLD-API-HAIKU-REP-T20-V1")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    if a.write:
        rep = select()
        probs = problems(rep)
        if probs:
            print("REFUSED:", probs)
            return 1
        _dump(UNITS_FILE, rep)
        _dump(FAMILIES_FILE, families_map(rep))
        _dump(GOALS_FILE, goals_map(rep))
    probs = all_problems()
    rep = load() if UNITS_FILE.is_file() else []
    print(json.dumps({"units": len(rep), "types": dict(Counter(units.type_of(t) for t in rep)), "problems": probs}))
    return 1 if probs else 0


if __name__ == "__main__":
    sys.exit(main())
