"""Analysis of the relevance test, fixed before the run (../RELEVANCE_PLAN.md). Standard library only.

    python relevance_analysis.py report --records records.jsonl [--replay records.jsonl.replay.jsonl] [--json out.json]
    python relevance_analysis.py power

`report` refuses an incomplete run unless `--incomplete "<reason>"` is given, so nobody reads wins by accident.
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import math
import os
import random
import re
import sys
from statistics import NormalDist

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
OLD_4B = os.path.join(REPO, "data", "contrib", "rulev2-qwen3-4b-krapcys1-maker-b1-15", "records.jsonl")
OLD_V6 = os.path.join(REPO, "data", "lab", "autolab-alfworld-ladder-r4-v6", "per_unit.csv")

T_STAR, T_LONG, T_EARLY = 20, 50, 5
SESOI = 0.12                       # the project's margin in RULE-V2 and #357
TOL_LENGTH, TOL_FORMAT, TOL_MISSING = 0.03, 0.03, 0.02
ARMS = ("placebo", "random_other_type", "random_same_type", "retrieved_task")
PRIMARY = (("retrieved_task", "random_same_type"), ("random_same_type", "random_other_type"),
           ("random_other_type", "placebo"))
CHECK = ("retrieved_task", "placebo")
Z95 = NormalDist().inv_cdf(0.975)
Z_ADJ = NormalDist().inv_cdf(1 - 0.05 / 2 / len(PRIMARY))            # Bonferroni for the three comparisons


# --- statistics ----------------------------------------------------------------------------------------------------
def wilson(r: int, n: int, z: float) -> tuple:
    half = z * math.sqrt(z * z + 4 * r * (1 - r / n))
    return (2 * r + z * z - half) / (2 * (n + z * z)), (2 * r + z * z + half) / (2 * (n + z * z))


def newcombe(both: int, gains: int, losses: int, neither: int, z: float) -> tuple:
    """Newcombe (1998), method 10: interval for a difference of paired proportions."""
    n = both + gains + losses + neither
    r1, r2 = both + gains, both + losses
    p1, p2 = r1 / n, r2 / n
    (l1, u1), (l2, u2) = wilson(r1, n, z), wilson(r2, n, z)
    den = r1 * (n - r1) * r2 * (n - r2)
    num = both * neither - gains * losses
    phi = 0.0 if den == 0 else (max(num - n / 2, 0) if num > 0 else num) / math.sqrt(den)
    lo = math.sqrt(max(0.0, (p1 - l1) ** 2 - 2 * phi * (p1 - l1) * (u2 - p2) + (u2 - p2) ** 2))
    hi = math.sqrt(max(0.0, (u1 - p1) ** 2 - 2 * phi * (u1 - p1) * (p2 - l2) + (p2 - l2) ** 2))
    return p1 - p2 - lo, p1 - p2 + hi


def mcnemar(gains: int, losses: int) -> float:
    n, k = gains + losses, min(gains, losses)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def holm(ps: list) -> list:
    out, run = [0.0] * len(ps), 0.0
    for rank, i in enumerate(sorted(range(len(ps)), key=ps.__getitem__)):
        run = max(run, min(1.0, (len(ps) - rank) * ps[i]))
        out[i] = run
    return out


def task_of(unit: str) -> str:
    return unit.split("~", 1)[1]


def task_type(task: str) -> str:
    return task.split("/")[1].split("-")[0]


def floor_plan(task: str) -> str:
    return task.split("/")[1].rsplit("-", 1)[1]


def clustered_se(d: dict) -> float:
    """CR1 standard error of the mean paired difference, clustered by floor plan (games in one room are related)."""
    n, mean = len(d), sum(d.values()) / len(d)
    g = collections.defaultdict(float)
    for t, v in d.items():
        g[floor_plan(t)] += v - mean
    k = len(g)
    return math.sqrt(k / (k - 1) * sum(v * v for v in g.values())) / n if k > 1 else float("nan")


def contrast(x: dict, y: dict, z: float) -> dict:
    """x, y: game -> 0/1. The interval used for decisions is the wider one, on each side, of Newcombe's paired interval
    and the floor-plan-clustered interval, both at the same z."""
    games = sorted(x.keys() & y.keys())
    d = {t: x[t] - y[t] for t in games}
    n, gains, losses = len(d), sum(v == 1 for v in d.values()), sum(v == -1 for v in d.values())
    both = sum(x[t] and y[t] for t in games)
    diff, se = (gains - losses) / n, clustered_se(d)
    nc = newcombe(both, gains, losses, n - both - gains - losses, z)
    cl = (diff - z * se, diff + z * se) if se == se else nc
    r = lambda p: [round(p[0], 4), round(p[1], 4)]
    return {"n": n, "diff": round(diff, 4), "ci": r((min(nc[0], cl[0]), max(nc[1], cl[1]))), "ci_newcombe": r(nc),
            "ci_clustered": r(cl), "gains": gains, "losses": losses, "mcnemar_p": mcnemar(gains, losses)}


def reading(ci: list) -> str:
    lo, hi = ci
    inside = -SESOI < lo and hi < SESOI
    if lo > 0 or hi < 0:
        return ("positive" if lo > 0 else "negative") + (", smaller than the margin" if inside else "")
    return "equivalent" if inside else "inconclusive"


# --- data ----------------------------------------------------------------------------------------------------------
def rows(path: str) -> list:
    return [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]


def wins(recs: list, limit: int) -> dict:
    """arm -> game -> 1 if won within `limit` steps."""
    out: dict = collections.defaultdict(dict)
    for r in recs:
        ws, t = r["metrics"]["won_step"], task_of(r["unit"])
        if t in out[r["arm"]]:
            raise ValueError(f"two records for {t} in {r['arm']}")
        out[r["arm"]][t] = int(ws is not None and ws <= limit)
    return out


def picked_up(rec: dict, limit: int) -> int:
    """1 if the agent sent a `take` for an object of the goal's type within `limit` steps (the definition used in #384)."""
    target = rec["unit"].split("/")[1].split("-")[1].lower()
    return int(any(re.match(rf"take {target} \d+ from ", a.strip().lower()) for a in rec["actions"][:limit]))


def old_runs(limit: int) -> dict:
    """The two earlier runs of placebo and retrieved_task with this model, prompt and these 300 games."""
    v6: dict = collections.defaultdict(dict)
    for r in csv.DictReader(open(OLD_V6, encoding="utf-8")):
        won = r["solved"] in ("1", "True", "true")
        v6[r["arm"]][task_of(r["unit"])] = int(won and int(float(r["steps"])) <= limit)
    return {"V6": v6, "RULE-V2 4B": wins(rows(OLD_4B), limit)}


def table() -> dict:
    return {(r["task"], r["arm"]): r
            for r in csv.DictReader(open(os.path.join(DATA, "relevance_blocks.csv"), encoding="utf-8"))}


def place_hint_test(win: dict, hint: dict, draws: int = 4000) -> dict:
    """Registered secondary test of "the example tells where to look": the gain of retrieved_task over
    random_same_type in the games where a retrieved walkthrough names the right kind of place, minus the gain in the
    other games. 95% floor-plan bootstrap."""
    x, y = PRIMARY[0]
    plans: dict = collections.defaultdict(lambda: [0, 0, 0, 0])
    for t in win[x].keys() & win[y].keys():
        c, h = plans[floor_plan(t)], 0 if hint[x][t] else 2
        c[h] += win[x][t] - win[y][t]
        c[h + 1] += 1

    def stat(cs):
        s = [sum(c) for c in zip(*cs)]
        return s[0] / s[1] - s[2] / s[3] if s[1] and s[3] else None
    cs, rng = [plans[k] for k in sorted(plans)], random.Random(20261215)
    v = sorted(z for z in (stat([cs[rng.randrange(len(cs))] for _ in cs]) for _ in range(draws)) if z is not None)
    if stat(cs) is None or not v:
        return {"difference": None, "ci95": None}
    return {"difference": round(stat(cs), 4),
            "ci95": [round(v[int(.025 * len(v))], 4), round(v[int(.975 * len(v)) - 1], 4)]}


def only(win: dict, keep) -> dict:
    return {a: {t: v for t, v in d.items() if keep(t)} for a, d in win.items()}


def shares(win: dict, draws: int = 4000) -> dict:
    """The three steps add up exactly to retrieved_task - placebo. Share of each, with a floor-plan bootstrap."""
    games = sorted(set.intersection(*(set(win[a]) for a in ARMS)))
    by_plan = collections.defaultdict(list)
    for t in games:
        by_plan[floor_plan(t)].append([win[x][t] - win[y][t] for x, y in PRIMARY])
    sums = [[sum(c) for c in zip(*v)] for v in by_plan.values()]
    rng, out = random.Random(20261214), []
    for _ in range(draws):
        s = [sum(c) for c in zip(*(sums[rng.randrange(len(sums))] for _ in sums))]
        if sum(s) > 0:
            out.append([v / sum(s) for v in s])
    total = [sum(c) for c in zip(*sums)]
    res = {}
    for i, (x, y) in enumerate(PRIMARY):
        v = sorted(o[i] for o in out)
        res[f"{x} - {y}"] = {"share": round(total[i] / sum(total), 3) if sum(total) > 0 else None,
                             "ci95": [round(v[int(.025 * len(v))], 3), round(v[int(.975 * len(v)) - 1], 3)] if v else None}
    return res


# --- report --------------------------------------------------------------------------------------------------------
def analyse(recs: list, replay: list | None = None) -> dict:
    win, long = wins(recs, T_STAR), wins(recs, T_LONG)
    missing_arms = [a for a in ARMS if a not in win]
    if missing_arms:
        raise ValueError(f"no records for {missing_arms}")
    games = {json_task for json_task in json.load(open(os.path.join(DATA, "units.json"), encoding="utf-8"))}
    by = {(r["arm"], task_of(r["unit"])): r for r in recs}
    tab = table()
    hint = {a: {t: int(tab[(t, a)]["place_right"]) > 0 if (t, a) in tab else False for t in games} for a in ARMS}
    known_pair = {t: tab[(t, "retrieved_task")]["pair_in_bank"] == "1" for t in games}
    out: dict = {"solved_20": {a: [sum(win[a].values()), len(win[a])] for a in win},
                 "solved_50": {a: [sum(long[a].values()), len(long[a])] for a in long}}

    # 1. can the run be read at all?
    chk: dict = {"missing": {a: len(games - win[a].keys()) for a in ARMS}}
    base = contrast(win[CHECK[0]], win[CHECK[1]], Z95)
    chk["retrieved_task - placebo"] = {**base, "reading": reading(base["ci"])}
    chk["repeat"] = {}
    for name, old in old_runs(T_STAR).items():
        for a in ("placebo", "retrieved_task"):
            c = contrast(win[a], old[a], Z95)
            chk["repeat"][f"{a}, this run - {name}"] = {**c, "games_changed": round((c["gains"] + c["losses"]) / c["n"], 3),
                                                       "differs": reading(c["ci"])[:8] in ("positive", "negative")}
    steps = {a: sum(r["metrics"]["steps"] for r in recs if r["arm"] == a) for a in win}
    chk["format"] = {a: {**{k: round(sum(r["metrics"][k] for r in recs if r["arm"] == a) / max(1, steps[a]), 4)
                            for k in ("untagged_not_truncated", "truncated", "multi_action_answers",
                                      "multi_action_conflicts", "invalid_actions")},
                         "episodes_with_untagged": round(sum(r["metrics"]["untagged_not_truncated"] > 0 for r in recs
                                                             if r["arm"] == a) / len(win[a]), 3)} for a in win}
    restarted = {t for (a, t), r in by.items() if r["metrics"].get("attempt", 1) > 1}
    chk["games_with_a_restarted_episode"] = len(restarted)
    chk["sources_match_table"] = all(
        r["memory_sources"] == [tab[(t, a)]["source_1"], tab[(t, a)]["source_2"]]
        for (a, t), r in by.items() if (t, a) in tab)
    if replay is not None:
        rp = {(x["arm"], task_of(x["unit"])): x for x in replay}
        chk["replay"] = {"episodes": len(rp), "reproduced": sum(x["ok"] for x in rp.values()),
                         "pickup_disagrees": sum(
                             (x["target_pickup_step"] is not None and x["target_pickup_step"] <= T_STAR)
                             != bool(picked_up(by[k], T_STAR)) for k, x in rp.items() if k in by)}
    problems = []
    if not base["ci"][0] > 0:
        problems.append("retrieved_task does not beat placebo in this run: the three comparisons are not interpreted")
    if max(chk["missing"].values()) > TOL_MISSING * len(games):
        problems.append("more than 2% of the episodes of an arm are missing")
    if not chk["sources_match_table"]:
        problems.append("a record shows other walkthroughs than the frozen table")
    if replay is not None and chk["replay"]["reproduced"] != len(recs):
        problems.append("the CPU replay does not reproduce every episode")
    chk["problems"] = problems
    out["checks"] = chk

    # 2. the three comparisons
    prim = {}
    for x, y in PRIMARY:
        c = contrast(win[x], win[y], Z_ADJ)
        c["reading"] = reading(c["ci"])
        gap = abs(chk["format"][x]["untagged_not_truncated"] - chk["format"][y]["untagged_not_truncated"])
        c["format_gap"], c["format_confounded"] = round(gap, 4), gap > TOL_FORMAT
        c["at_50"] = contrast(long[x], long[y], Z95)
        # an arm's missing games counted against x, then against y
        fx, fy = ({**dict.fromkeys(games, v), **win[a]} for a, v in ((x, 0), (y, 1)))
        gx, gy = ({**dict.fromkeys(games, v), **win[a]} for a, v in ((x, 1), (y, 0)))
        c["missing_bounds"] = [contrast(fx, fy, Z95)["diff"], contrast(gx, gy, Z95)["diff"]]
        prim[f"{x} - {y}"] = c
    for c, p in zip(prim.values(), holm([c["mcnemar_p"] for c in prim.values()])):
        c["mcnemar_p_holm"] = p
    out["primary"] = prim
    out["shares_of_the_gain"] = shares(win)

    # 3. where and why (descriptive, 95%, not adjusted)
    def all_contrasts(w):
        return {f"{x} - {y}": contrast(w[x], w[y], Z95) for x, y in PRIMARY + (CHECK,)}

    def rates(w):
        return {a: [sum(w[a].values()), len(w[a])] for a in ARMS}

    types = sorted({task_type(t) for t in games})
    out["by_type"] = {ty: {"solved": rates(w), "contrasts": all_contrasts(w)}
                      for ty in types for w in [only(win, lambda t: task_type(t) == ty)]}
    out["by_place_hint_of_retrieved_task"] = {
        name: {"solved": rates(w), "contrasts": all_contrasts(w)}
        for name, f in (("a shown walkthrough names the right kind of place", lambda t: hint["retrieved_task"][t]),
                        ("none does", lambda t: not hint["retrieved_task"][t])) for w in [only(win, f)]}
    out["by_pair_in_bank"] = {
        name: {"solved": rates(w), "contrasts": all_contrasts(w)}
        for name, f in (("the bank has the game's object and destination together", lambda t: known_pair[t]),
                        ("it does not", lambda t: not known_pair[t])) for w in [only(win, f)]}
    # each arm by its OWN walkthroughs, and each comparison in the four cells (right place shown by x, by y)
    out["solved_by_own_place_hint"] = {
        a: {h: [sum(win[a][t] for t in g), len(g)] for h, g in (
            ("right", [t for t in win[a] if hint[a][t]]), ("not right", [t for t in win[a] if not hint[a][t]]))}
        for a in ARMS if a != "placebo"}
    out["by_place_hint_of_both_arms"] = {}
    for x, y in PRIMARY:
        cells = {}
        for name, hx, hy in (("only the first arm", True, False), ("both arms", True, True),
                             ("neither arm", False, False), ("only the second arm", False, True)):
            w = only(win, lambda t: hint[x][t] == hx and hint[y][t] == hy)
            if w[x]:
                cells[name] = contrast(w[x], w[y], Z95)
        out["by_place_hint_of_both_arms"][f"{x} - {y}"] = cells
    out["place_hint_test"] = place_hint_test(win, hint)
    off = {t for (t, a), r in tab.items() if a in ARMS and abs(float(r["length_diff"])) > TOL_LENGTH}
    impure = {t for (t, a), r in tab.items() if a == "retrieved_task" and int(r["same_type"]) < 2}
    room = {t for (t, a), r in tab.items() if a in ARMS and int(r["same_floor_plan"]) > 0}
    out["sensitivity"] = {
        name: {"games_left_out": len(drop & games), **all_contrasts(only(win, lambda t: t not in drop))}
        for name, drop in (("blocks within 3% of the target length", off),
                           ("retrieved_task shows two walkthroughs of the game's type", impure),
                           ("no shown walkthrough from the game's own room", room),
                           ("no restarted episode", restarted))}
    pick: dict = collections.defaultdict(dict)
    early: dict = collections.defaultdict(dict)
    for (a, t), r in by.items():
        pick[a][t], early[a][t] = picked_up(r, T_STAR), picked_up(r, T_EARLY)
    out["object_tried_by_step_5"] = {"tried": rates(early), "contrasts": all_contrasts(early)}
    out["object_found_20"] = {
        "picked_up": rates(pick), "contrasts": all_contrasts(pick),
        "won_if_picked_up": {a: round(sum(win[a][t] for t in win[a] if pick[a][t]) / max(1, sum(pick[a].values())), 3)
                             for a in ARMS}}
    common = set.intersection(*(set(win[a]) for a in ARMS))
    out["won_by_one_arm_only"] = {a: sorted(t for t in common if win[a][t] and sum(win[b][t] for b in ARMS) == 1)
                                  for a in ARMS}
    out["lost_by_one_arm_only"] = {a: sorted(t for t in common if not win[a][t] and sum(win[b][t] for b in ARMS) == 3)
                                   for a in ARMS}
    out["discordant_games"] = {
        f"{x} - {y}": {w: [{"game": t, "type": task_type(t), "loser_picked_up_object": bool(pick[lose][t]),
                            "same_object_shown": [int(tab[(t, a)]["same_object"]) if (t, a) in tab else None for a in (x, y)]}
                           for t in sorted(common) if win[best][t] > win[lose][t]]
                       for w, best, lose in (("gains", x, y), ("losses", y, x))} for x, y in PRIMARY}
    out["reading_of_the_explanation"] = explanation(out)
    return out


def explanation(o: dict) -> str:
    """The rule of RELEVANCE_PLAN.md for "the example tells where to look" against "syntax and plan are enough"."""
    name = f"{PRIMARY[0][0]} - {PRIMARY[0][1]}"
    c, early = o["primary"][name], o["object_tried_by_step_5"]["contrasts"][name]
    if o["checks"]["problems"]:
        return "not read: " + "; ".join(o["checks"]["problems"])
    if c["reading"].startswith("positive") and early["ci"][0] > 0 and (o["place_hint_test"]["difference"] or 0) >= 0.08:
        return "supported: where to look"
    if c["reading"] == "equivalent" and early["diff"] <= 0.05:
        return "rejected: syntax and the plan of the task type are enough"
    return "open: neither explanation passes its rule"


def show(o: dict) -> None:
    f = lambda c: (f"{c['diff']:+.3f} [{c['ci'][0]:+.3f}, {c['ci'][1]:+.3f}] gains/losses {c['gains']}/{c['losses']}")
    print("solved within 20 / 50 steps")
    for a in o["solved_20"]:
        (k, n), (k5, _) = o["solved_20"][a], o["solved_50"][a]
        print(f"  {a}: {k}/{n} = {k / n:.3f} / {k5 / n:.3f}")
    c = o["checks"]
    print("checks\n  problems:", c["problems"] or "none")
    print("  retrieved_task - placebo:", f(c["retrieved_task - placebo"]))
    for k, v in c["repeat"].items():
        print(f"  {k}: {f(v)}, games changed {v['games_changed']}{'  DIFFERS' if v['differs'] else ''}")
    for k in ("missing", "games_with_a_restarted_episode", "sources_match_table", "replay"):
        print(f"  {k}: {c.get(k)}")
    for a, v in c["format"].items():
        print(f"  format {a}: {v}")
    print("the three comparisons (wider of Newcombe and floor-plan clustered, Bonferroni for three)")
    for k, v in o["primary"].items():
        print(f"  {k}: {f(v)}; Holm p {v['mcnemar_p_holm']:.2g}; {v['reading']}; share of the gain "
              f"{o['shares_of_the_gain'][k]}; within 50 steps {f(v['at_50'])}"
              f"{'; FORMAT GAP ' + str(v['format_gap']) if v['format_confounded'] else ''}")
    print("reading of the explanation:", o["reading_of_the_explanation"])
    print("place hint test (gain with a right place minus gain without):", o["place_hint_test"])
    print("solved by the arm's own place hint:", o["solved_by_own_place_hint"])
    for k, cells in o["by_place_hint_of_both_arms"].items():
        print(f"  {k}, right place shown by")
        for name, cc in cells.items():
            print(f"    {name} (n={cc['n']}): {f(cc)}")
    e = o["object_tried_by_step_5"]
    print("take of the right object tried by step 5:", e["tried"])
    for k, v in e["contrasts"].items():
        print(f"  {k}: {f(v)}")
    for part in ("by_type", "by_place_hint_of_retrieved_task", "by_pair_in_bank"):
        print(part)
        for k, v in o[part].items():
            print(f"  {k}: " + ", ".join(f"{a} {s}/{n}" for a, (s, n) in v["solved"].items()))
            for kk, cc in v["contrasts"].items():
                print(f"    {kk}: {f(cc)}")
    print("sensitivity")
    for k, v in o["sensitivity"].items():
        print(f"  {k} (left out {v['games_left_out']}): " + "; ".join(f"{kk} {f(cc)}" for kk, cc in v.items()
                                                                      if isinstance(cc, dict)))
    p = o["object_found_20"]
    print("object picked up within 20 steps:", p["picked_up"], "won if picked up:", p["won_if_picked_up"])
    for k, v in p["contrasts"].items():
        print(f"  {k}: {f(v)}")
    print("won by one arm only:", {a: len(v) for a, v in o["won_by_one_arm_only"].items()},
          "lost by one arm only:", {a: len(v) for a, v in o["lost_by_one_arm_only"].items()})


def errors_by_arm(records: str) -> dict:
    """Episodes that ended as an error and were played again, per arm (`<records>.errors.jsonl` of the runner)."""
    path = records + ".errors.jsonl"
    n = collections.Counter(r["arm"] for r in rows(path)) if os.path.exists(path) else {}
    return {a: n.get(a, 0) for a in ARMS}


def cmd_report(a) -> int:
    recs = rows(a.records)
    n = len(json.load(open(os.path.join(DATA, "units.json"), encoding="utf-8"))) * len(ARMS)
    have = sum(r["arm"] in ARMS for r in recs)
    if have != n and not a.incomplete:
        sys.exit(f"{have} of {n} episodes are recorded. Results are read only when the run is complete; after the "
                 'plan\'s stopping rule, use --incomplete "<reason>".')
    o = analyse(recs, rows(a.replay) if a.replay else None)
    if a.incomplete:
        o["incomplete"] = a.incomplete
        print(f"INCOMPLETE RUN, {have} of {n}: {a.incomplete}")
    o["episodes_repeated_after_an_error"] = errors_by_arm(a.records)
    show(o)
    print("episodes repeated after an error:", o["episodes_repeated_after_an_error"])
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(o, fh, indent=1)
    return 0


# --- power ---------------------------------------------------------------------------------------------------------
def power(n: int, base: float, diff: float, discordant: float, cluster: float, sims: int, rng) -> tuple:
    """(share of simulated runs with an interval above 0, share with an `equivalent` reading). Same interval as the
    decision: the wider of Newcombe's and a clustered one; `cluster` = clustered / plain standard error."""
    up, down = (discordant + diff) / 2, (discordant - diff) / 2
    both = base - down
    pos = eq = 0
    for _ in range(sims):
        c = collections.Counter()
        for _ in range(n):
            u = rng.random()
            c["g" if u < up else "l" if u < up + down else "b" if u < up + down + both else "n"] += 1
        d = (c["g"] - c["l"]) / n
        lo, hi = newcombe(c["b"], c["g"], c["l"], c["n"], Z_ADJ)
        se = cluster * math.sqrt(max(0.0, (c["g"] + c["l"]) / n - d * d) / n)
        r = reading([min(lo, d - Z_ADJ * se), max(hi, d + Z_ADJ * se)])
        pos += r.startswith("positive")
        eq += r == "equivalent"
    return pos / sims, eq / sims


def cmd_power(a) -> int:
    old = old_runs(T_STAR)
    v6, rv = old["V6"], old["RULE-V2 4B"]
    print("measured on the two earlier Qwen3-4B runs, 300 games, within 20 steps")
    print("pair | difference | games that differ | clustered / plain standard error")
    pairs = [("the same arm twice: " + x, rv[x], v6[x]) for x in ("none", "placebo", "retrieved_task")]
    pairs += [(f"{x} - {y} ({n})", w[x], w[y]) for n, w, x, y in (
        ("RULE-V2", rv, "retrieved_task", "placebo"), ("RULE-V2", rv, "retrieved_self", "retrieved_task"),
        ("RULE-V2", rv, "retrieved_task", "type_rule"), ("RULE-V2", rv, "type_rule", "placebo"),
        ("V6", v6, "retrieved_task", "placebo"), ("V6", v6, "retrieved_steps", "retrieved_task"),
        ("V6", v6, "retrieved_plan", "retrieved_task"), ("V6", v6, "retrieved_plan", "placebo"))]
    for name, x, y in pairs:
        d = {t: x[t] - y[t] for t in x}
        m = sum(d.values()) / len(d)
        plain = math.sqrt(sum((v - m) ** 2 for v in d.values()) / (len(d) - 1) / len(d))
        print(f"{name} | {m:+.3f} | {sum(v != 0 for v in d.values()) / len(d):.3f} | {clustered_se(d) / plain:.2f}")
    rng = random.Random(1)
    print(f"\npower of one comparison with {a.games} games (Bonferroni for three), clustered / plain = {a.cluster}")
    print("comparison | games that differ | power for +0.05 / +0.08 / +0.10 / +0.12 / +0.15 | P(equivalent) if 0")
    for name, base, disc in (("retrieved_task - random_same_type", 0.37, 0.28),
                             ("random_same_type - random_other_type", 0.28, 0.25),
                             ("random_other_type - placebo", 0.24, 0.15)):
        ps = [power(a.games, base, d, max(disc, d), a.cluster, a.sims, rng)[0] for d in (.05, .08, .10, .12, .15)]
        print(f"{name} | {disc} | " + " / ".join(f"{p:.2f}" for p in ps)
              + f" | {power(a.games, base, 0.0, disc, a.cluster, a.sims, rng)[1]:.2f}")
    hinted = sum(int(r["place_right"]) > 0 for (_t, arm), r in table().items() if arm == "retrieved_task")
    print(f"\nthe rule for the explanation, {hinted} games with a right place in the retrieved pair and "
          f"{a.games - hinted} without (games that differ: 0.30, 0.22; step 5: 0.30)")
    print("world | comparison 1 with / without a right place, step-5 difference | supported | rejected")
    for name, with_, without, early in (("our explanation", .16, .01, .17), ("syntax and plan", .01, .01, .02),
                                        ("half of our effect", .08, .005, .085)):
        sup, rej = rule_power(hinted, a.games - hinted, with_, without, early, a.cluster, a.sims, rng)
        print(f"{name} | {with_:+.3f} / {without:+.3f}, {early:+.3f} | {sup:.2f} | {rej:.2f}")
    return 0


def rule_power(n1: int, n2: int, d1: float, d2: float, early: float, cluster: float, sims: int, rng) -> tuple:
    """How often the rule in `explanation` says supported / rejected. Wins and early takes are drawn independently."""
    def draw(n, d, disc):
        u = [rng.random() for _ in range(n)]
        return sum(x < (disc + d) / 2 for x in u), sum((disc + d) / 2 <= x < disc for x in u)

    def interval(g, b, n, z):
        d = (g - b) / n
        se = cluster * math.sqrt(((g + b) / n - d * d) / n)
        return d, [d - z * se, d + z * se]
    sup = rej = 0
    for _ in range(sims):
        (g1, b1), (g2, b2), (g3, b3) = draw(n1, d1, .30), draw(n2, d2, .22), draw(n1 + n2, early, .30)
        r = reading(interval(g1 + g2, b1 + b2, n1 + n2, Z_ADJ)[1])
        e, ci = interval(g3, b3, n1 + n2, Z95)
        sup += r.startswith("positive") and ci[0] > 0 and (g1 - b1) / n1 - (g2 - b2) / n2 >= 0.08
        rej += r == "equivalent" and e <= 0.05
    return sup / sims, rej / sims


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("report")
    s.add_argument("--records", required=True)
    s.add_argument("--replay")
    s.add_argument("--json")
    s.add_argument("--incomplete", help="the reason, if the plan's stopping rule ended the run early")
    s.set_defaults(f=cmd_report)
    s = sub.add_parser("power")
    s.add_argument("--sims", type=int, default=1000)
    s.add_argument("--games", type=int, default=300)
    s.add_argument("--cluster", type=float, default=1.1)
    s.set_defaults(f=cmd_power)
    a = ap.parse_args(argv)
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
