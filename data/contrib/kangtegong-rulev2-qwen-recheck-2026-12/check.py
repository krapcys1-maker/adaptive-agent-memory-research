#!/usr/bin/env python3
"""Independent CPU re-check of the RULE-V2 Qwen3-4B package (#365).

    python data/contrib/kangtegong-rulev2-qwen-recheck-2026-12/check.py > output.txt

Standard library only. Written without reusing the package's recheck.py. It reads the published files of
data/contrib/rulev2-qwen3-4b-krapcys1-maker-b1-15/ and the public instrument under tools/alfworld_ladder/, and checks:

1. the files: digests in card.json, one record per batch job, the 300 games, six arms, seed 0;
2. `solved` against `metrics.won` / `metrics.won_step` (solved = won within 20 steps);
3. the shown walkthroughs: recomputed from the goal text with the published goal-overlap rule, for
   `retrieved_task` (V6 bank) and `retrieved_self` (the package's self bank);
4. the self bank against the stage-1 records;
5. the solve rates, the four planned differences and the descriptive ones, with a bootstrap over floor plans
   (the number at the end of the game folder), and the readings the package README gives;
6. the per-type counts, the untagged-answer rates and the length match.
"""
import hashlib
import json
import os
import random
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
PKG = os.path.join(ROOT, "data", "contrib", "rulev2-qwen3-4b-krapcys1-maker-b1-15")
TOOLS = os.path.join(ROOT, "tools", "alfworld_ladder")

ARMS = ["none", "placebo", "type_rule", "type_rule_bare", "retrieved_self", "retrieved_task"]
T_STAR = 20
MARGIN = 0.12
B = 20000
SEED = 20261214

PLANNED = [("retrieved_task", "type_rule"), ("type_rule_bare", "none"),
           ("retrieved_self", "retrieved_task"), ("retrieved_task", "placebo")]
DESCRIPTIVE_20 = [("retrieved_self", "placebo"), ("type_rule", "none"), ("placebo", "none")]
DESCRIPTIVE_50 = [("retrieved_task", "type_rule"), ("retrieved_task", "type_rule_bare"),
                  ("retrieved_task", "placebo"), ("retrieved_self", "retrieved_task")]

# What the package README states (data/contrib/rulev2-qwen3-4b-krapcys1-maker-b1-15/README.md at 30f5f1a),
# copied here so the comparison is explicit.
REPORTED_SOLVED = {"none": 79, "placebo": 72, "type_rule": 95, "type_rule_bare": 102,
                   "retrieved_self": 126, "retrieved_task": 142}
REPORTED_PLANNED = {  # difference, adjusted interval, gains, losses, reading
    ("retrieved_task", "type_rule"): (0.157, (0.081, 0.233), 63, 16, "difference"),
    ("type_rule_bare", "none"): (0.077, (0.018, 0.136), 42, 19, "difference"),
    ("retrieved_self", "retrieved_task"): (-0.053, (-0.125, 0.018), 34, 50, "inconclusive"),
    ("retrieved_task", "placebo"): (0.233, (0.174, 0.293), 77, 7, "difference"),
}
REPORTED_DESCRIPTIVE_20 = {("retrieved_self", "placebo"): (0.180, (0.129, 0.231)),
                           ("type_rule", "none"): (0.053, (-0.001, 0.108)),
                           ("placebo", "none"): (-0.023, (-0.062, 0.016))}
REPORTED_DESCRIPTIVE_50 = {("retrieved_task", "type_rule"): (0.040, (-0.017, 0.097)),
                           ("retrieved_task", "type_rule_bare"): (0.007, (-0.052, 0.065)),
                           ("retrieved_task", "placebo"): (0.120, (0.062, 0.178)),
                           ("retrieved_self", "retrieved_task"): (-0.063, (-0.115, -0.012))}
REPORTED_TYPES = {
    "look_at_obj_in_light": (50, [10, 10, 19, 19, 20, 25]),
    "pick_and_place_simple": (46, [34, 33, 30, 32, 35, 39]),
    "pick_clean_then_place_in_recep": (53, [12, 10, 16, 16, 19, 21]),
    "pick_cool_then_place_in_recep": (49, [3, 5, 7, 8, 21, 27]),
    "pick_heat_then_place_in_recep": (49, [15, 13, 21, 19, 27, 25]),
    "pick_two_obj_and_place": (53, [5, 1, 2, 8, 4, 5]),
}
REPORTED_UNTAGGED = {"type_rule": 0.115, "retrieved_task": 0.050, "type_rule_bare": 0.073, "none": 0.012}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def game_dir(task):
    """'train/<family>/<trial>' -> '<family>'"""
    return task.split("/")[1]


def floor_plan(task):
    return int(game_dir(task).rsplit("-", 1)[1])


def task_type(task):
    return game_dir(task).split("-", 1)[0]


# ---- goal-overlap retrieval, written from the rule in tools/alfworld_ladder/v6/src/agent.py's docstring and
# ---- README: k = 2 entries with the highest Jaccard overlap of goal words (stop words removed), ties broken by a
# ---- random number stream seeded from SHA-256("<task>|<seed>|ret").
STOP_WORDS = frozenset("a an the some put in on to and of with it then your is".split())


def goal_words(text):
    return frozenset(w for w in re.findall(r"[a-z]+", text.lower()) if w not in STOP_WORDS)


def goal_from_observation(obs):
    marker = "Your task is to: "
    i = obs.find(marker)
    return obs[i + len(marker):].strip().rstrip(".") if i >= 0 else ""


def top_two(task, goal, seed, entries):
    mine = goal_words(goal)
    tie = random.Random(int(hashlib.sha256(f"{task}|{seed}|ret".encode()).hexdigest()[:12], 16))
    scored = []
    for e in entries:  # one tie-break draw per entry, in file order
        other = goal_words(e["goal"])
        score = len(mine & other) / max(1, len(mine | other))
        scored.append((-score, tie.random(), e["task"]))
    scored.sort()
    return [t for _s, _r, t in scored[:2]]


def solved_within(record, window):
    m = record["metrics"]
    return bool(m["won"]) and m["won_step"] is not None and m["won_step"] <= window


def pct(values, q):
    """Percentile with linear interpolation (values sorted)."""
    pos = (len(values) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (pos - lo)


def reading(lo, hi):
    if lo > 0 or hi < 0:
        return "difference"
    if -MARGIN <= lo and hi <= MARGIN:
        return "equivalent"
    return "inconclusive"


def main():
    problems = []

    def check(ok, what):
        print(("  ok    " if ok else "  FAIL  ") + what)
        if not ok:
            problems.append(what)

    card = json.load(open(os.path.join(PKG, "card.json"), encoding="utf-8"))
    records = jsonl(os.path.join(PKG, "records.jsonl"))
    batch = jsonl(os.path.join(PKG, "batch.jsonl"))
    build = jsonl(os.path.join(PKG, "build_records.jsonl"))
    build_batch = jsonl(os.path.join(PKG, "build_batch.jsonl"))
    self_bank = jsonl(os.path.join(PKG, "self_bank.jsonl"))
    units = json.load(open(os.path.join(TOOLS, "rule_v2", "data", "units.json"), encoding="utf-8"))
    v6_bank = jsonl(os.path.join(TOOLS, "v6", "data", "bank.jsonl"))
    unit_goals = json.load(open(os.path.join(TOOLS, "v6", "data", "unit_goals.json"), encoding="utf-8"))

    print("1. Files")
    check(sha256(os.path.join(PKG, "records.jsonl")) == card["records_sha256"]["records.jsonl"],
          "records.jsonl matches the digest in card.json")
    for rel, digest in sorted(card["instrument_sha256"].items()):
        check(sha256(os.path.join(TOOLS, rel)) == digest, f"tools/alfworld_ladder/{rel} matches card.json")
    keys = [(r["unit"], r["arm"], r["seed"]) for r in records]
    jobs = [(j["unit"], j["arm"], j["seed"]) for j in batch]
    check(len(records) == 1800 and len(set(keys)) == 1800, f"{len(records)} records, {len(set(keys))} distinct jobs")
    check(sorted(keys) == sorted(jobs), "every batch job has exactly one record, and no record lacks a job")
    tasks = sorted({r["unit"].split("~", 1)[1] for r in records})
    check(tasks == sorted(units), f"the {len(tasks)} games are exactly rule_v2/data/units.json")
    check(Counter(r["arm"] for r in records) == Counter({a: 300 for a in ARMS}), "300 records per arm, six arms")
    check({r["seed"] for r in records} == {0}, "seed 0 throughout")
    m0 = {(m["t_star"], m["max_steps"], m["prompt"], m["model"]) for m in (r["metrics"] for r in records)}
    check(m0 == {(20, 50, "v6", "Qwen/Qwen3-4B-Instruct-2507-FP8")}, f"settings {sorted(m0)}")

    print("\n2. `solved` against won / won_step")
    bad = [r for r in records if r["solved"] != solved_within(r, T_STAR)]
    check(not bad, f"`solved` equals 'won within 20 steps' in {1800 - len(bad)}/1800 records")
    bad = [r for r in records if bool(r["metrics"]["won"]) != (r["metrics"]["won_step"] is not None)]
    check(not bad, "won_step is set exactly when won is true")
    bad = [r for r in records if r["metrics"]["steps"] != len(r["actions"])]
    check(not bad, "steps equals the number of recorded actions")
    bad = [r for r in records if r["metrics"]["won"] and r["metrics"]["won_step"] != r["metrics"]["steps"]]
    check(not bad, "a won episode ends at its winning step")

    print("\n3. Shown walkthroughs, recomputed from the goal text")
    for b in v6_bank:
        b["goal"] = goal_from_observation(b["initial_observation"])
    for b in self_bank:
        b["goal"] = goal_from_observation(b["initial_observation"])
    goal_of_task = {}
    mismatch_goal = 0
    for r in records:
        task = r["unit"].split("~", 1)[1]
        g = unit_goals[task] if isinstance(unit_goals, dict) else None
        ev = r.get("evidence", "")
        ev_goal = ev[len("goal: "):].split(" | ", 1)[0] if ev.startswith("goal: ") else None
        if g is None or (ev_goal is not None and ev_goal != g):
            mismatch_goal += 1
        goal_of_task[task] = g
    check(mismatch_goal == 0, "the goal in each record's evidence equals v6/data/unit_goals.json")
    for arm, bank, name in (("retrieved_task", v6_bank, "V6 bank"), ("retrieved_self", self_bank, "self bank")):
        rs = [r for r in records if r["arm"] == arm]
        same = sum(1 for r in rs if top_two(r["unit"].split("~", 1)[1], goal_of_task[r["unit"].split("~", 1)[1]],
                                            r["seed"], bank) == r["memory_sources"])
        check(same == len(rs), f"{arm}: recomputed top-2 of the {name} equals memory_sources in {same}/{len(rs)}")
    leak = [r for r in records for s in r.get("memory_sources", []) if game_dir(s) == game_dir(r["unit"].split("~", 1)[1])]
    check(not leak, "no shown walkthrough comes from the evaluated game's own family")
    v6_tasks = {b["task"] for b in v6_bank}
    check(all(s in v6_tasks for r in records if r["arm"] == "retrieved_task" for s in r["memory_sources"]),
          "retrieved_task shows only V6 bank walkthroughs")

    print("\n4. Self bank against the stage-1 records")
    check(len(build) == 350 and sorted(b["task"] for b in build_batch) == sorted(b["task"] for b in v6_bank),
          "stage 1: 350 episodes, one per V6 bank game")
    check({r["arm"] for r in build} == {"none"}, "stage 1 ran arm none only")
    won = {r["unit"].split("~", 1)[1]: r for r in build if r["metrics"]["won"]}
    w20 = sum(1 for r in build if solved_within(r, T_STAR))
    print(f"        stage 1 won {len(won)}/350, within 20 steps {w20}/350 = {w20 / 350:.3f} (README: 158, 0.263)")
    check(len(won) == 158 and round(w20 / 350, 3) == 0.263 and 0.15 <= w20 / 350 <= 0.85,
          "stage-1 counts match the README and lie in the band [0.15, 0.85]")
    check(sorted(b["task"] for b in self_bank) == sorted(won), "the self bank is exactly the won stage-1 games")
    same_actions = sum(1 for b in self_bank
                       if [s["action"] for s in b["steps"]] == won[b["task"]]["actions"][:len(b["steps"])])
    check(same_actions == len(self_bank), f"self-bank steps replay the stage-1 actions in {same_actions}/{len(self_bank)}")

    print("\n5. Solve rates and differences")
    by = {(r["unit"].split("~", 1)[1], r["arm"]): r for r in records}
    plans = sorted({floor_plan(t) for t in tasks})
    print(f"        {len(tasks)} games on {len(plans)} floor plans")
    print(f"        {'arm':16s} {'solved (20)':>12s} {'README':>8s} {'within 50':>10s}")
    for a in ARMS:
        k20 = sum(solved_within(by[(t, a)], 20) for t in tasks)
        k50 = sum(solved_within(by[(t, a)], 50) for t in tasks)
        print(f"        {a:16s} {k20:5d} = {k20 / 300:.3f} {REPORTED_SOLVED[a]:8d} {k50 / 300:10.3f}")
        check(k20 == REPORTED_SOLVED[a], f"{a}: solved count equals the README")

    # per floor plan: number of games and per-arm solved counts at 20 and 50 steps
    cluster = defaultdict(lambda: {"n": 0, 20: Counter(), 50: Counter()})
    for t in tasks:
        c = cluster[floor_plan(t)]
        c["n"] += 1
        for a in ARMS:
            for w in (20, 50):
                c[w][a] += solved_within(by[(t, a)], w)
    cl = [cluster[p] for p in plans]
    rng = random.Random(SEED)
    pairs = sorted(set(PLANNED + DESCRIPTIVE_20) | {("50",) + p for p in DESCRIPTIVE_50})
    draws = defaultdict(list)
    for _ in range(B):
        pick = [cl[rng.randrange(len(cl))] for _ in cl]
        n = sum(c["n"] for c in pick)
        for p in pairs:
            w, (a, b) = (50, p[1:]) if p[0] == "50" else (20, p)
            draws[p].append(sum(c[w][a] - c[w][b] for c in pick) / n)
    for p in draws:
        draws[p].sort()

    def row(a, b, w):
        d = sum(solved_within(by[(t, a)], w) - solved_within(by[(t, b)], w) for t in tasks) / len(tasks)
        gains = sum(solved_within(by[(t, a)], w) and not solved_within(by[(t, b)], w) for t in tasks)
        losses = sum(solved_within(by[(t, b)], w) and not solved_within(by[(t, a)], w) for t in tasks)
        return d, gains, losses

    print(f"\n        Planned comparisons at 20 steps. Bootstrap over the {len(plans)} floor plans, {B} draws, seed {SEED};")
    print("        percentile intervals, 95% plain and 98.75% (Bonferroni for four comparisons).")
    print("        Reading: 'difference' if the adjusted interval excludes 0, 'equivalent' if it lies inside +-0.12.")
    for a, b in PLANNED:
        d, g, l = row(a, b, 20)
        v = draws[(a, b)]
        plain = (pct(v, 0.025), pct(v, 0.975))
        adj = (pct(v, 0.00625), pct(v, 0.99375))
        rd, (rlo, rhi), rg, rl, rr = REPORTED_PLANNED[(a, b)]
        print(f"        {a} - {b}: {d:+.3f}  gains/losses {g}/{l}  95% [{plain[0]:+.3f}, {plain[1]:+.3f}]"
              f"  adjusted [{adj[0]:+.3f}, {adj[1]:+.3f}] -> {reading(*adj)}")
        print(f"            README: {rd:+.3f}  {rg}/{rl}  adjusted [{rlo:+.3f}, {rhi:+.3f}] -> {rr}")
        check(round(d, 3) == rd and (g, l) == (rg, rl), f"{a} - {b}: difference and gains/losses equal the README")
        check(reading(*adj) == rr, f"{a} - {b}: the reading is unchanged under the bootstrap")

    a, b = "retrieved_self", "retrieved_task"
    v = draws[(a, b)]
    print(f"\n        The one reading near the margin, {a} - {b} (outside the paper's rule, for sensitivity only).")
    print("        The paper calls a contrast equivalent when its adjusted two-sided interval lies inside +-0.12.")
    print("        Two one-sided tests at the same family-wise level use the 97.5% interval instead:")
    tost = (pct(v, 0.0125), pct(v, 0.9875))
    print(f"        97.5% [{tost[0]:+.3f}, {tost[1]:+.3f}] -> {reading(*tost)};"
          f"  unadjusted 90% [{pct(v, 0.05):+.3f}, {pct(v, 0.95):+.3f}]")

    print("\n        Descriptive, 20 steps (95% bootstrap interval; README: clustered, not adjusted)")
    for a, b in DESCRIPTIVE_20:
        d, g, l = row(a, b, 20)
        v = draws[(a, b)]
        rd, (rlo, rhi) = REPORTED_DESCRIPTIVE_20[(a, b)]
        print(f"        {a} - {b}: {d:+.3f}  [{pct(v, 0.025):+.3f}, {pct(v, 0.975):+.3f}]"
              f"   README {rd:+.3f} [{rlo:+.3f}, {rhi:+.3f}]")
        check(round(d, 3) == rd, f"{a} - {b} (20 steps): difference equals the README")
    print("\n        Descriptive, 50 steps")
    for a, b in DESCRIPTIVE_50:
        d, g, l = row(a, b, 50)
        v = draws[("50", a, b)]
        rd, (rlo, rhi) = REPORTED_DESCRIPTIVE_50[(a, b)]
        print(f"        {a} - {b}: {d:+.3f}  [{pct(v, 0.025):+.3f}, {pct(v, 0.975):+.3f}]"
              f"   README {rd:+.3f} [{rlo:+.3f}, {rhi:+.3f}]")
        check(round(d, 3) == rd, f"{a} - {b} (50 steps): difference equals the README")

    print("\n6. Per-type counts, untagged answers, length match")
    for ty, (n, counts) in sorted(REPORTED_TYPES.items()):
        ts = [t for t in tasks if task_type(t) == ty]
        mine = [sum(solved_within(by[(t, a)], 20) for t in ts) for a in ARMS]
        print(f"        {ty:32s} {len(ts):3d}  {mine}")
        check(len(ts) == n and mine == counts, f"{ty}: counts equal the README table")
    for a in ARMS:
        rs = [r for r in records if r["arm"] == a]
        rate = sum(r["metrics"]["untagged_not_truncated"] for r in rs) / sum(r["metrics"]["steps"] for r in rs)
        note = f" (README {REPORTED_UNTAGGED[a]:.3f})" if a in REPORTED_UNTAGGED else ""
        print(f"        untagged, not truncated, per step: {a:16s} {rate:.3f}{note}")
        if a in REPORTED_UNTAGGED:
            check(round(rate, 3) == REPORTED_UNTAGGED[a], f"{a}: untagged rate equals the README")
    worst = max(abs(r["metrics"]["block_length_diff"]) for r in records
                if r["arm"] in ("placebo", "type_rule", "retrieved_self"))
    print(f"        largest |block_length_diff| over placebo, type_rule, retrieved_self: {worst:.4f}")
    check(worst <= 0.03, "length match within the 0.03 contract")

    print(f"\n{len(problems)} problem(s)")
    for p in problems:
        print("  - " + p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
