#!/usr/bin/env python3
"""Apply the merged failure tagger to the report's runs that keep action logs. Standard library only, CPU, seconds.

    python data/contrib/kangtegong-failure-tags-2026-12/failure_analysis.py

Reads the published records of RULE-V2 on Qwen3-4B (six arms, 300 games each) and of the volunteer cells B03 and
B07, tags every failed episode with tools/alfworld_cpu/failure_tags.py as merged, and prints per-arm counts, paired
contrasts between arms with floor-plan-clustered 95% intervals (the same CR1 interval as the RULE-V2 recheck.py),
counts by task type and two sensitivity checks. Every number in README.md comes from this output.

The tags are computed from the commands in the action log, not from what the environment did with them. A failed
episode is one not won within the window; its tags use only the actions inside that window.
"""
import collections
import importlib.util
import json
import math
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
RULEV2 = os.path.join(ROOT, "data", "contrib", "rulev2-qwen3-4b-krapcys1-maker-b1-15", "records.jsonl")
CELLS = ("placebo-v4-B03-r1-mt0-fr0", "placebo-v4-B07-r1-mt8-fr0")
ARMS = ("none", "placebo", "type_rule", "type_rule_bare", "retrieved_self", "retrieved_task")
TAGS = ("search_exhausted", "skipped_transform", "loop", "two_object_bookkeeping", "desklamp_procedure", "format")
PAIRS = (("retrieved_task", "type_rule"), ("retrieved_task", "type_rule_bare"), ("retrieved_task", "none"),
         ("retrieved_task", "placebo"), ("type_rule", "none"), ("type_rule_bare", "none"),
         ("retrieved_self", "retrieved_task"), ("retrieved_self", "none"), ("placebo", "none"))
BLOCKS_BEFORE_PAUSE = 1680          # RULE-V2 blocks 1-14, complete before the interruption (see its README)
Z = 1.959964


def load_tagger():
    spec = importlib.util.spec_from_file_location("failure_tags", os.path.join(ROOT, "tools", "alfworld_cpu",
                                                                               "failure_tags.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.tag_failure


TAG_FAILURE = load_tagger()


def rows(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f]


def game(unit):
    """Task directory and trial of a game, e.g. 'pick_heat_then_place_in_recep-Egg-None-Fridge-20/trial_...'."""
    return "/".join(unit.split("~", 1)[-1].split("/")[-2:])


def floor_plan(unit):
    return game(unit).split("/")[0].rsplit("-", 1)[1]


def task_type(unit):
    return game(unit).split("-")[0]


def goal_of(record):
    found = re.search(r"goal:\s*(.*?)\s*\|", record["evidence"])
    if not found:
        raise ValueError(f"no goal in the evidence of {record['unit']}")
    return found.group(1)


def won_within(record, window):
    m = record["metrics"]
    if "won_step" in m:
        return bool(m["won"] and m["won_step"] <= window)
    if window < m["max_steps"]:
        raise ValueError("this record has no won_step, so only its own step limit can be used")
    return bool(record["solved"])


def indicators(records, window):
    """{'fail' or tag: {arm: {game: 0/1}}}: failed within the window, and failed with that tag."""
    out = {k: {a: {} for a in ARMS} for k in ("fail",) + TAGS}
    for r in records:
        u, a = game(r["unit"]), r["arm"]
        assert u not in out["fail"][a], f"duplicate record {u} {a}"
        failed = not won_within(r, window)
        tags = TAG_FAILURE(goal_of(r), r["actions"][:window], None, step_limit=window) if failed else []
        out["fail"][a][u] = int(failed)
        for t in TAGS:
            out[t][a][u] = int(t in tags)
    present = [a for a in ARMS if out["fail"][a]]
    assert len({frozenset(out["fail"][a]) for a in present}) == 1, "arms do not share the same games"
    return out, present


def contrast(x, y):
    """Mean paired difference with a CR1 floor-plan-clustered 95% interval, and the games where x=1,y=0 / x=0,y=1."""
    d = {u: x[u] - y[u] for u in x}
    n, mean = len(d), sum(d.values()) / len(d)
    g = collections.defaultdict(float)
    for u, v in d.items():
        g[floor_plan(u)] += v - mean
    k = len(g)
    cse = math.sqrt(k / (k - 1) * sum(v * v for v in g.values())) / n
    v = list(d.values())
    return f"{mean:+.3f} [{mean - Z * cse:+.3f}, {mean + Z * cse:+.3f}] | {v.count(1)} / {v.count(-1)}"


def table(ind, arms, title):
    n = len(ind["fail"][arms[0]])
    print(f"\n== {title}: games out of {n} that failed, and that failed with each tag (tags overlap)")
    print("arm | failed | " + " | ".join(TAGS))
    for a in arms:
        print(f"{a} | {sum(ind['fail'][a].values())} | " + " | ".join(str(sum(ind[t][a].values())) for t in TAGS))


def contrasts(ind, title, tags=("fail", "search_exhausted", "skipped_transform", "loop", "two_object_bookkeeping",
                                  "desklamp_procedure")):
    print(f"\n== {title}: paired differences in the share of games failing (with the tag), clustered 95% interval,"
          f" games more / fewer")
    for t in tags:
        for x, y in PAIRS:
            print(f"{t} | {x} - {y} | {contrast(ind[t][x], ind[t][y])}")


def by_type(ind, arms, title, tags=("fail", "search_exhausted", "skipped_transform")):
    games = list(ind["fail"][arms[0]])
    types = collections.Counter(task_type(u) for u in games)
    print(f"\n== {title}: by task type, {' / '.join(tags)}")
    print("type | games | " + " | ".join(arms))
    for ty, n in sorted(types.items()):
        cells = []
        for a in arms:
            cells.append("/".join(str(sum(v for u, v in ind[t][a].items() if task_type(u) == ty)) for t in tags))
        print(f"{ty} | {n} | " + " | ".join(cells))


def gains(ind20, x, y):
    """Games that x won and y lost within 20 steps, split by y's tags."""
    lost = [u for u in ind20["fail"][x] if not ind20["fail"][x][u] and ind20["fail"][y][u]]
    print(f"\n== games {x} won and {y} lost within 20 steps: {len(lost)}; tags of the {y} episode")
    for t in TAGS:
        print(f"{t}: {sum(ind20[t][y][u] for u in lost)}")


def main():
    recs = rows(RULEV2)
    print(f"RULE-V2 on Qwen3-4B: {len(recs)} records")
    ind20, arms = indicators(recs, 20)
    ind50, _ = indicators(recs, 50)
    table(ind20, arms, "RULE-V2, within 20 steps (the package's primary window)")
    contrasts(ind20, "RULE-V2, within 20 steps")
    by_type(ind20, arms, "RULE-V2, within 20 steps")
    gains(ind20, "retrieved_task", "type_rule")
    gains(ind20, "retrieved_task", "type_rule_bare")
    gains(ind20, "retrieved_task", "none")
    table(ind50, arms, "RULE-V2, within 50 steps (descriptive)")
    contrasts(ind50, "RULE-V2, within 50 steps (descriptive)")
    by_type(ind50, arms, "RULE-V2, within 50 steps (descriptive)")

    first14, _ = indicators(recs[:BLOCKS_BEFORE_PAUSE], 20)
    contrasts(first14, "sensitivity: RULE-V2 blocks 1-14 only, within 20 steps",
              tags=("fail", "search_exhausted", "skipped_transform"))
    same = {game(r["unit"]) for r in recs if r["arm"] in ("retrieved_task", "retrieved_self")
            and any(floor_plan(s) == floor_plan(r["unit"]) for s in r["memory_sources"])}
    rest = [r for r in recs if game(r["unit"]) not in same]
    print(f"\n== sensitivity: {len(same)} games have a retrieved episode from their own floor plan;"
          f" without them, {len(rest) // len(ARMS)} games")
    other, _ = indicators(rest, 20)
    contrasts(other, "sensitivity: RULE-V2 without those games, within 20 steps",
              tags=("fail", "search_exhausted", "skipped_transform"))

    for cell in CELLS:
        crecs = rows(os.path.join(ROOT, "data", "contrib", cell, "records.jsonl"))
        cind, carms = indicators(crecs, 50)
        table(cind, carms, f"cell {cell}, within its 50 steps (descriptive)")


if __name__ == "__main__":
    main()
