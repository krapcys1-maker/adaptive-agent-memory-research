#!/usr/bin/env python3
"""Refused commands that copy a shown walkthrough, in the RULE-V2 repeats on both Qwen models (#466, part 1).
Standard library only; reads the replay output in this folder.

    python data/contrib/kangtegong-format-466-2026-12/copies.py [--steps replay_steps.jsonl.gz]

A refused command is a step whose command was not admissible (replay_steps.py). Named: not "None", so the answer had a
readable command. A named refused command copies a walkthrough if it is exactly one of its actions; "the same form" also
counts it when only the object numbers differ ("take soapbar 2 from countertop 1" for "take soapbar 1 from countertop
1"). Own walkthroughs: those the episode was shown (the expert bank for retrieved_task, the model's own stage-1 win for
retrieved_self). Chance: the walkthroughs retrieved_task was shown in the same game and seed; in a condition that saw
no walkthrough, this is how often a refused command matches them by chance. Paired differences are by game and seed,
with a 95% interval clustered by floor plan (CR1, as failure_analysis.py of kangtegong-failure-tags-2026-12). Two more
views: without the "use desklamp" commands, which the agent often repeats, and counting each different refused command
once per episode.
"""
import argparse
import collections
import gzip
import json
import math
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
BANK = "tools/alfworld_ladder/v6/data/bank.jsonl"
MODEL = {"rulev2-qwen3-4b-krapcys1-maker-b1-15": "Qwen3-4B", "rulev2-qwen3-4b-krapcys1-maker-seeds-1-2": "Qwen3-4B",
         "rulev2-qwen35-9b-kangtegong-b1-15": "Qwen3.5-9B", "rulev2-qwen35-9b-kangtegong-seeds-1-2": "Qwen3.5-9B"}
ARMS = ("none", "placebo", "type_rule_bare", "type_rule", "retrieved_self", "retrieved_task")
Z = 1.959964


def form(action):
    """The command without its object numbers."""
    return re.sub(r"\b\d+\b", "#", action)


def floor_plan(unit):
    return unit.split("~", 1)[-1].split("/")[-2].rsplit("-", 1)[1]


def interval(d):
    """Mean of {(unit, seed): difference} with a CR1 floor-plan-clustered 95% interval."""
    n, m = len(d), sum(d.values()) / len(d)
    g = collections.defaultdict(float)
    for (unit, _seed), v in d.items():
        g[floor_plan(unit)] += v - m
    k = len(g)
    se = math.sqrt(k / (k - 1) * sum(v * v for v in g.values())) / n
    return f"{m:+.2f} [{m - Z * se:+.2f}, {m + Z * se:+.2f}]"


def load(steps_path):
    expert = {}
    for line in open(os.path.join(ROOT, BANK), encoding="utf-8"):
        e = json.loads(line)
        expert[e["task"]] = {s["action"] for s in e["steps"]}
    own, recs = {}, {}
    for pkg in MODEL:
        d = os.path.join(ROOT, "data", "contrib", pkg)
        if os.path.exists(os.path.join(d, "build_records.jsonl")):
            for line in open(os.path.join(d, "build_records.jsonl"), encoding="utf-8"):
                x = json.loads(line)
                if x["metrics"]["won"]:
                    own[(pkg, x["unit"].split("~", 1)[1])] = {s["action"] for s in x["trajectory"]["steps"]}
        for f in sorted(os.listdir(d)):
            if f.startswith("records") and f.endswith(".jsonl"):
                for i, line in enumerate(open(os.path.join(d, f), encoding="utf-8")):
                    recs[(pkg, f, i)] = json.loads(line)
    reference = {(MODEL[k[0]], r["unit"], r["seed"]): set().union(*(expert[s] for s in r["memory_sources"]))
                 for k, r in recs.items() if r["arm"] == "retrieved_task"}
    episodes = []
    opener = gzip.open if steps_path.endswith(".gz") else open
    with opener(steps_path, "rt", encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            r = recs[(d["package"], d["file"], d["line"])]
            model = MODEL[d["package"]]
            ref = reference[(model, r["unit"], r["seed"])]
            if r["arm"] == "retrieved_task":
                mine = ref
            elif r["arm"] == "retrieved_self":
                mine = set().union(*(own[(d["package"], s)] for s in r["memory_sources"]))
            else:
                mine = None
            named = [a for a, ok in d["steps"] if not ok and a != "None"]
            nolamp = [a for a in named if not a.startswith("use desklamp")]
            refused = sum(not ok for _a, ok in d["steps"])
            forms_ref = {form(x) for x in ref}
            ep = {"model": model, "arm": r["arm"], "key": (r["unit"], r["seed"]), "two": "pick_two_obj" in r["unit"],
                  "steps": len(d["steps"]), "refused": refused, "named": len(named), "reproduces": d["reproduces"],
                  "chance": sum(a in ref for a in named), "chance_form": sum(form(a) in forms_ref for a in named),
                  "named_nolamp": len(nolamp), "chance_nolamp": sum(a in ref for a in nolamp),
                  "distinct": len(set(named)), "distinct_chance": len({a for a in named if a in ref})}
            if mine is not None:
                forms_mine = {form(x) for x in mine}
                ep["own"] = sum(a in mine for a in named)
                ep["own_form"] = sum(form(a) in forms_mine for a in named)
                ep["own_nolamp"] = sum(a in mine for a in nolamp)
                ep["distinct_own"] = len({a for a in named if a in mine})
            episodes.append(ep)
    return episodes


def share(x, n):
    return f"{x / max(1, n):.1%}"


def tables(episodes):
    for part in ("all", "two"):
        print(f"\n## {'All games' if part == 'all' else 'Two-object games only'}\n")
        print("| model | condition | episodes | refused: per episode / per step | named: per episode | "
              "copy own walkthroughs: per episode (share of named) | copy retrieved_task's walkthroughs: per episode "
              "(share) | same form as own: per episode (share) | same form as retrieved_task's: per episode (share) |")
        print("|---|---|---:|---:|---:|---:|---:|---:|---:|")
        for model in ("Qwen3-4B", "Qwen3.5-9B"):
            for arm in ARMS:
                es = [e for e in episodes if e["model"] == model and e["arm"] == arm and (part == "all" or e["two"])]
                if not es:
                    continue
                n = len(es)
                t = collections.Counter()
                for e in es:
                    t.update({k: v for k, v in e.items() if isinstance(v, int) and not isinstance(v, bool)})
                own = (f"{t['own'] / n:.2f} ({share(t['own'], t['named'])})", f"{t['own_form'] / n:.2f} "
                       f"({share(t['own_form'], t['named'])})") if "own" in es[0] else ("–", "–")
                print(f"| {model} | {arm} | {n} | {t['refused'] / n:.2f} / {t['refused'] / t['steps']:.3f} | "
                      f"{t['named'] / n:.2f} | {own[0]} | {t['chance'] / n:.2f} ({share(t['chance'], t['named'])}) | "
                      f"{own[1]} | {t['chance_form'] / n:.2f} ({share(t['chance_form'], t['named'])}) |")


def paired(episodes):
    print("\n## Paired by game and seed: retrieved_task minus another condition, per episode\n")
    print("| model | games × seeds | against | named refused | exact copies | same form | named refused without "
          "\"use desklamp\" | exact copies without \"use desklamp\" | different named refused commands | different "
          "exact copies |")
    print("|---|---:|---|---:|---:|---:|---:|---:|---:|---:|")
    by = {(e["model"], e["arm"], e["key"]): e for e in episodes}
    for model in ("Qwen3-4B", "Qwen3.5-9B"):
        for part in ("all", "two"):
            for other in ("none", "placebo"):
                keys = sorted(k for (m, a, k) in by if m == model and a == "retrieved_task"
                              and (model, other, k) in by and (part == "all" or by[(m, a, k)]["two"]))
                w = {k: by[(model, "retrieved_task", k)] for k in keys}
                o = {k: by[(model, other, k)] for k in keys}
                cols = [interval({k: w[k]["named"] - o[k]["named"] for k in keys}),
                    interval({k: w[k]["own"] - o[k]["chance"] for k in keys}),
                    interval({k: w[k]["own_form"] - o[k]["chance_form"] for k in keys}),
                    interval({k: w[k]["named_nolamp"] - o[k]["named_nolamp"] for k in keys}),
                    interval({k: w[k]["own_nolamp"] - o[k]["chance_nolamp"] for k in keys}),
                    interval({k: w[k]["distinct"] - o[k]["distinct"] for k in keys}),
                    interval({k: w[k]["distinct_own"] - o[k]["distinct_chance"] for k in keys})]
                print(f"| {model}{'' if part == 'all' else ', two-object games'} | {len(keys)} | {other} | "
                      + " | ".join(cols) + " |")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--steps", default=os.path.join(HERE, "replay_steps.jsonl.gz"))
    episodes = load(ap.parse_args().steps)
    tables(episodes)
    paired(episodes)
    lamp = [e for e in episodes if e["model"] == "Qwen3-4B" and e["arm"] == "retrieved_task"]
    print(f"\nQwen3-4B, retrieved_task: {sum(e['named'] - e['named_nolamp'] for e in lamp)} of "
          f"{sum(e['named'] for e in lamp)} named refused commands are \"use desklamp ...\"")
    print(f"\n{len(episodes)} episodes; {sum(not e['reproduces'] for e in episodes)} whose replay differs from the record")


if __name__ == "__main__":
    main()
