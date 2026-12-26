"""Two finished pilots of the contributors, reported as pilots in Section 5 and Section 6 (standard library).

Called by build_evidence.py. Inputs:
- data/contrib/kangtegong-format-repair-pilot-2026-12/ (records.jsonl, README.md; @kangtegong, #496): the format repair
  of #466 on 30 games of RULE-V2, one arm (placebo), one seed, Qwen3-4B. Counts of answers without an action tag
  before and after repair, from the metrics of each record (the package's own analysis.py gives the same).
- data/contrib/scienceworld-pilot-qwen3-4b-kangtegong/ (records.jsonl, README.md; @kangtegong, #473, #486, issue #182):
  30 `dev` variations, four arms, one seed, Qwen3-4B. Solved counts per arm and the pairs won/lost against no memory.
Neither pilot has an interval or a verdict about memory. Both packages say so themselves.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REPAIR = "data/contrib/kangtegong-format-repair-pilot-2026-12"
SCIENCE = "data/contrib/scienceworld-pilot-qwen3-4b-kangtegong"
ARMS = {"none": "none", "placebo": "placebo", "mismatched": "mismatched", "retrieved_task": "rt"}


def input_files():
    return [f"{REPAIR}/{f}" for f in ("README.md", "records.jsonl")] + [f"{SCIENCE}/{f}" for f in ("README.md", "records.jsonl")]


def rows(path):
    return [json.loads(line) for line in (ROOT / path / "records.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]


def run(be):
    out = {}
    r = rows(REPAIR)
    readme = " ".join((ROOT / REPAIR / "README.md").read_text(encoding="utf-8").split())
    steps = sum(x["metrics"]["steps"] for x in r)
    before = sum(x["metrics"]["untagged_before_repair"] for x in r)
    after = sum(x["metrics"]["untagged_not_truncated"] for x in r)
    out["Repair/n"], out["Repair/steps"] = str(len(r)), f"{steps:,}".replace(",", "{,}")
    out["Repair/before"], out["Repair/after"] = str(before), str(after)
    out["Repair/rate/before"], out["Repair/rate/after"] = f"{before / steps:.3f}", f"{after / steps:.3f}"
    out["Repair/repaired"] = str(sum(x["metrics"]["repaired_steps"] for x in r))
    out["Repair/calls"] = str(sum(x["metrics"]["repair_calls"] for x in r))
    out["Repair/limit"] = "0.012"
    out["Repair/won20"] = str(sum(bool(x["metrics"]["won"]) and x["metrics"]["won_step"] <= 20 for x in r))
    out["Repair/won50"] = str(sum(bool(x["metrics"]["won"]) for x in r))
    be.check("format-repair pilot: records agree with the README table (30 episodes, 1,030 steps, 59 before, 1 after, 56 repaired, 63 calls)",
             (len(r), steps, before, after, out["Repair/repaired"], out["Repair/calls"]) == (30, 1030, 59, 1, "56", "63")
             and "| Answers without a tag, not cut off, before repair | 59 (0.057 per step) |" in readme
             and "| The same after repair | 1 (0.001 per step) |" in readme
             and "at or below 0.012 per step after repair" in readme,
             f"{before}->{after} of {steps} steps")
    be.check("format-repair pilot: described wins agree with the README (10 of 30 within 20 steps, 16 within 50)",
             (out["Repair/won20"], out["Repair/won50"]) == ("10", "16")
             and "10 of the 30 games were won within 20 steps and 16 within 50" in readme, f"{out['Repair/won20']}/{out['Repair/won50']}")
    be.check("format-repair pilot: one arm, one seed, as the README says",
             {x["arm"] for x in r} == {"placebo"} and {x["seed"] for x in r} == {3}, "placebo, seed 3")

    s = rows(SCIENCE)
    sreadme = " ".join((ROOT / SCIENCE / "README.md").read_text(encoding="utf-8").split())
    units = sorted({x["unit"] for x in s})
    out["SciPilot/n"], out["SciPilot/episodes"] = str(len(units)), str(len(s))
    by = {(x["unit"], x["arm"]): x for x in s}
    for arm, short in ARMS.items():
        out[f"SciPilot/solved/{short}"] = str(sum(bool(x["success"]) for x in s if x["arm"] == arm))
    gain = sum(by[(u, "retrieved_task")]["success"] and not by[(u, "none")]["success"] for u in units)
    loss = sum(by[(u, "none")]["success"] and not by[(u, "retrieved_task")]["success"] for u in units)
    out["SciPilot/wl"] = f"{gain}/{loss}"
    be.check("ScienceWorld pilot: 120 episodes, 30 variations, four arms, seed 0, split dev",
             len(s) == 120 and len(units) == 30 and {x["seed"] for x in s} == {0} and {x["split"] for x in s} == {"dev"}
             and all(sum(1 for x in s if x["arm"] == a) == 30 for a in ARMS)
             and "120 episodes" in sreadme and "Exploratory: 30 `dev` variations, one seed, no interval" in sreadme,
             f"{len(s)} episodes, {len(units)} variations")
    return out
