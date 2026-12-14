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
NOT_MEASURED = "not measured"
TUNE = 0.10                        # an advantage of retrieval below this does not pay for tuning it
EARLY, PLACE = 0.10, 0.08          # limits of the rule for the explanation (RELEVANCE_PLAN.md)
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
    if not games:                  # an empty subset has no result, not a result of 0
        return {"n": 0, "diff": None, "ci": None, "ci_newcombe": None, "ci_clustered": None, "gains": 0, "losses": 0,
                "mcnemar_p": None}
    d = {t: x[t] - y[t] for t in games}
    n, gains, losses = len(d), sum(v == 1 for v in d.values()), sum(v == -1 for v in d.values())
    both = sum(x[t] and y[t] for t in games)
    diff, se = (gains - losses) / n, clustered_se(d)
    nc = newcombe(both, gains, losses, n - both - gains - losses, z)
    cl = (diff - z * se, diff + z * se) if se == se else nc
    r = lambda p: [round(p[0], 4), round(p[1], 4)]
    return {"n": n, "diff": round(diff, 4), "ci": r((min(nc[0], cl[0]), max(nc[1], cl[1]))), "ci_newcombe": r(nc),
            "ci_clustered": r(cl), "gains": gains, "losses": losses, "mcnemar_p": mcnemar(gains, losses)}


def reading(ci: list | None) -> str:
    """positive / negative if the interval excludes 0; otherwise open, with what the interval does exclude."""
    if ci is None:
        return "cannot be computed"
    lo, hi = ci
    return "positive" if lo > 0 else "negative" if hi < 0 else f"open (excluded: above {hi:+.3f} and below {lo:+.3f})"


def practical(ci: list | None) -> str:
    """Comparison 1 as a decision: is it worth improving the choice of walkthroughs by goal similarity?"""
    if ci is None:
        return "cannot be computed"
    lo, hi = ci
    word = "advantage" if lo > 0 else "tuning not worth it" if hi < TUNE else "open"
    return f"{word} (excluded: an advantage above {hi:+.3f})"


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


def tried(rec: dict, limit: int) -> int:
    """1 if the agent sent a `take` for an object of the goal's type within `limit` steps (the definition used in #384).
    The game may have refused it; whether the object was really picked up is known from the replay only."""
    target = rec["unit"].split("/")[1].split("-")[1].lower()
    return int(any(re.match(rf"take {target} \d+ from ", a.strip().lower()) for a in rec["actions"][:limit]))


def got(replayed: dict, limit: int) -> int:
    """1 if the game confirmed, in the replay, that an object of the goal's type was picked up within `limit` steps."""
    return int(replayed["target_pickup_step"] is not None and replayed["target_pickup_step"] <= limit)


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
        s = [sum(c) for c in zip(*cs)] or [0] * 4
        return s[0] / s[1] - s[2] / s[3] if s[1] and s[3] else None
    cs, rng = [plans[k] for k in sorted(plans)], random.Random(20261215)
    d = stat(cs)
    if d is None:
        return {"difference": None, "ci95": None}
    v = sorted(z for z in (stat([cs[rng.randrange(len(cs))] for _ in cs]) for _ in range(draws)) if z is not None)
    return {"difference": round(d, 4),
            "ci95": [round(v[int(.025 * len(v))], 4), round(v[int(.975 * len(v)) - 1], 4)] if v else None}


def only(win: dict, keep) -> dict:
    return {a: {t: v for t, v in d.items() if keep(t)} for a, d in win.items()}


def decomposition(win: dict, draws: int = 4000) -> dict:
    """The gain of retrieved_task over placebo as the sum of the three comparisons. Exact only if all of them use the
    same games, so it is computed on the games that have a record in every arm. Floor-plan bootstrap for the shares."""
    games = sorted(set.intersection(*(set(win[a]) for a in ARMS)))
    if not games:
        return {"common_games": 0, "total": None, "total_games": None, "steps": {}}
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
        res[f"{x} - {y}"] = {"games": total[i], "diff": round(total[i] / len(games), 4),
                             "share": round(total[i] / sum(total), 3) if sum(total) > 0 else None,
                             "ci95": [round(v[int(.025 * len(v))], 3), round(v[int(.975 * len(v)) - 1], 3)] if v else None}
    return {"common_games": len(games), "total": round(sum(total) / len(games), 4), "total_games": sum(total), "steps": res}


# --- report --------------------------------------------------------------------------------------------------------
def analyse(recs: list, replay: list | None = None) -> dict:
    limits = {r["metrics"]["max_steps"] for r in recs}
    if len(limits) != 1 or min(limits) < T_STAR:
        raise ValueError(f"the records need one step limit of at least {T_STAR}, found {sorted(limits)}")
    win = wins(recs, T_STAR)
    long = wins(recs, T_LONG) if min(limits) >= T_LONG else None      # a shorter run did not measure 50 steps
    missing_arms = [a for a in ARMS if a not in win]
    if missing_arms:
        raise ValueError(f"no records for {missing_arms}")
    games = {json_task for json_task in json.load(open(os.path.join(DATA, "units.json"), encoding="utf-8"))}
    by = {(r["arm"], task_of(r["unit"])): r for r in recs}
    tab = table()
    hint = {a: {t: int(tab[(t, a)]["place_right"]) > 0 if (t, a) in tab else False for t in games} for a in ARMS}
    same_object = {a: {t: int(tab[(t, a)]["same_object"]) > 0 if (t, a) in tab else False for t in games} for a in ARMS}
    known_pair = {t: tab[(t, "retrieved_task")]["pair_in_bank"] == "1" for t in games}
    out: dict = {"solved_20": {a: [sum(win[a].values()), len(win[a])] for a in win},
                 "solved_50": {a: [sum(long[a].values()), len(long[a])] for a in long} if long else NOT_MEASURED}
    rp = {(x["arm"], task_of(x["unit"])): x for x in replay or []}

    # 1. can the run be read at all?
    chk: dict = {"missing": {a: len(games - win[a].keys()) for a in ARMS}}
    base = contrast(win[CHECK[0]], win[CHECK[1]], Z95)
    chk["retrieved_task - placebo"] = {**base, "reading": reading(base["ci"])}
    chk["repeat"] = {}
    for name, old in old_runs(T_STAR).items():
        for a in ("placebo", "retrieved_task"):
            c = contrast(win[a], old[a], Z95)
            if not c["n"]:
                continue
            chk["repeat"][f"{a}, this run - {name}"] = {**c, "games_changed": round((c["gains"] + c["losses"]) / c["n"], 3),
                                                       "differs": reading(c["ci"]) in ("positive", "negative")}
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
        chk["replay"] = {"episodes": len(rp), "reproduced": sum(x["ok"] for x in rp.values()),
                         "take_sent_but_object_not_picked_up": sum(
                             tried(by[k], T_STAR) and not got(x, T_STAR) for k, x in rp.items() if k in by)}
    problems = []
    if base["ci"] is None or not base["ci"][0] > 0:
        problems.append("retrieved_task does not beat placebo in this run: the three comparisons are not interpreted")
    if max(chk["missing"].values()) > TOL_MISSING * len(games):
        problems.append("more than 2% of the episodes of an arm are missing")
    if not chk["sources_match_table"]:
        problems.append("a record shows other walkthroughs than the frozen table")
    if replay is not None and (chk["replay"]["reproduced"] != len(recs) or rp.keys() != by.keys()):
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
        c["at_50"] = contrast(long[x], long[y], Z95) if long else NOT_MEASURED
        # an arm's missing games counted against x, then against y
        fx, fy = ({**dict.fromkeys(games, v), **win[a]} for a, v in ((x, 0), (y, 1)))
        gx, gy = ({**dict.fromkeys(games, v), **win[a]} for a, v in ((x, 1), (y, 0)))
        c["missing_bounds"] = [contrast(fx, fy, Z95)["diff"], contrast(gx, gy, Z95)["diff"]]
        prim[f"{x} - {y}"] = c
    for c, p in zip(prim.values(), holm([1.0 if c["mcnemar_p"] is None else c["mcnemar_p"] for c in prim.values()])):
        c["mcnemar_p_holm"] = p
    out["primary"] = prim
    out["decomposition"] = decomposition(win)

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
            cells[name] = contrast(w[x], w[y], Z95)
        out["by_place_hint_of_both_arms"][f"{x} - {y}"] = cells
    out["place_hint_test"] = place_hint_test(win, hint)

    # the right place and the right object usually come together, so they are shown side by side
    def cell(p, o):
        return f"{'right' if p else 'wrong'} place, {'same' if o else 'other'} object"
    four = [(p, o) for p in (True, False) for o in (True, False)]
    out["by_place_and_object_of_retrieved_task"] = {
        cell(p, o): {"solved": rates(w), "contrasts": all_contrasts(w)} for p, o in four
        for w in [only(win, lambda t: hint["retrieved_task"][t] == p and same_object["retrieved_task"][t] == o)]}
    out["solved_by_own_place_and_object"] = {
        a: {cell(p, o): [sum(win[a][t] for t in g), len(g)] for p, o in four
            for g in [[t for t in win[a] if hint[a][t] == p and same_object[a][t] == o]]}
        for a in ARMS if a != "placebo"}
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
        early[a][t] = tried(r, T_EARLY)
        if (a, t) in rp:
            pick[a][t] = got(rp[(a, t)], T_STAR)
    out["object_tried_by_step_5"] = {"tried": rates(early), "contrasts": all_contrasts(early)}
    out["object_picked_up_20"] = {
        "picked_up": rates(pick), "contrasts": all_contrasts(pick),
        "won_if_picked_up": {a: [sum(win[a][t] for t, v in pick[a].items() if v), sum(pick[a].values())] for a in ARMS},
    } if rp else NOT_MEASURED
    common = set.intersection(*(set(win[a]) for a in ARMS))
    out["won_by_one_arm_only"] = {a: sorted(t for t in common if win[a][t] and sum(win[b][t] for b in ARMS) == 1)
                                  for a in ARMS}
    out["lost_by_one_arm_only"] = {a: sorted(t for t in common if not win[a][t] and sum(win[b][t] for b in ARMS) == 3)
                                   for a in ARMS}
    out["discordant_games"] = {
        f"{x} - {y}": {w: [{"game": t, "type": task_type(t), "loser_picked_up_object": pick[lose].get(t),
                            "same_object_shown": [int(tab[(t, a)]["same_object"]) if (t, a) in tab else None for a in (x, y)]}
                           for t in sorted(common) if win[best][t] > win[lose][t]]
                       for w, best, lose in (("gains", x, y), ("losses", y, x))} for x, y in PRIMARY}
    first = f"{PRIMARY[0][0]} - {PRIMARY[0][1]}"
    out["practical_answer"] = practical(prim[first]["ci"])
    out["reading_of_the_explanation"] = explanation(
        prim[first], out["object_tried_by_step_5"]["contrasts"][first], out["place_hint_test"]["difference"])
    if problems:
        out["practical_answer"] = out["reading_of_the_explanation"] = "not read: " + "; ".join(problems)
    out["decision"] = decision(out)
    return out


def explanation(c: dict, early: dict, place: float | None) -> str:
    """The rule of RELEVANCE_PLAN.md for "the example tells where to look". It can only say whether the results agree
    with that explanation: a walkthrough with the right place usually also has the right object. c: comparison 1;
    early: the same two arms, `take` of the right object tried by step 5 (95%); place: the place hint test."""
    if c["ci"] is None or early["ci"] is None:
        return "cannot be computed"
    if c["ci"][0] > 0 and early["ci"][0] > 0 and place is not None and place >= PLACE:
        return "consistent with the place explanation"
    if c["ci"][1] < TUNE and early["ci"][1] < EARLY:
        return "inconsistent with the place explanation"
    return "open"


DECISIONS = {
    "0": "the run cannot be read: no comparison is interpreted, find the cause first",
    "1": "retrieval did worse than a random example of the same type: check the instrument, then the wrong place hints",
    "2": "look at the four cells of place and object first; next study: choose by the place where the object was found, "
         "against goal similarity; #357 tests the cause",
    "3": "read the games on which the two arms differ, wins and losses, before planning anything",
    "4": "stop tuning goal similarity for this model and step limit; candidate for the next test: one fixed pair per type",
    "5": "stop tuning goal similarity for this model and step limit; candidate for the next test: an example with format "
         "only",
    "default": "report the intervals; apart from the practical answer nothing follows from this run",
}


def decision(o: dict) -> str:
    """The first row of the decision table in RELEVANCE_PLAN.md that applies."""
    c1, c2, c3 = (o["primary"][f"{x} - {y}"]["reading"] for x, y in PRIMARY)
    if o["checks"]["problems"]:
        row = "0"
    elif c1 == "negative":
        row = "1"
    elif c1 == "positive":
        row = "2" if o["reading_of_the_explanation"].startswith("consistent") else "3"
    elif o["practical_answer"].startswith("tuning not worth it") and "positive" in (c2, c3):
        row = "4" if c2 == "positive" else "5"
    else:
        row = "default"
    return f"row {row}: {DECISIONS[row]}"


def show(o: dict) -> None:
    def f(c):
        if isinstance(c, str):
            return c
        return (f"{c['diff']:+.3f} [{c['ci'][0]:+.3f}, {c['ci'][1]:+.3f}] gains/losses {c['gains']}/{c['losses']}"
                if c["n"] else "cannot be computed (no games)")

    def counts(v):
        return v if isinstance(v, str) else ", ".join(f"{a} {s}/{n}" for a, (s, n) in v.items())
    print("solved within 20 steps:", ", ".join(f"{a} {k}/{n} = {k / n:.3f}" for a, (k, n) in o["solved_20"].items()))
    print("solved within 50 steps:", counts(o["solved_50"]))
    c = o["checks"]
    print("checks\n  problems:", c["problems"] or "none")
    print("  retrieved_task - placebo:", f(c["retrieved_task - placebo"]))
    for k, v in c["repeat"].items():
        print(f"  {k}: {f(v)}, games changed {v['games_changed']}{'  DIFFERS' if v['differs'] else ''}")
    for k in ("missing", "games_with_a_restarted_episode", "sources_match_table", "replay"):
        print(f"  {k}: {c.get(k, 'not run')}")
    for a, v in c["format"].items():
        print(f"  format {a}: {v}")
    print("the three comparisons (wider of Newcombe and floor-plan clustered, Bonferroni for three)")
    for k, v in o["primary"].items():
        print(f"  {k} (n={v['n']}): {f(v)}; Holm p {v['mcnemar_p_holm']:.2g}; {v['reading']}; "
              f"within 50 steps: {f(v['at_50'])}"
              f"{'; FORMAT GAP ' + str(v['format_gap']) if v['format_confounded'] else ''}")
        print(f"    with every missing episode counted against / for the first arm: "
              f"{v['missing_bounds'][0]:+.3f} / {v['missing_bounds'][1]:+.3f}")
    d = o["decomposition"]
    print(f"parts of the whole gain on the {d['common_games']} games with a record in every arm:",
          "cannot be computed" if d["total"] is None else f"{d['total']:+.3f} ({d['total_games']} games)")
    for k, v in d["steps"].items():
        print(f"  {k}: {v['diff']:+.3f} ({v['games']} games), share {v['share']} {v['ci95']}")
    print("PRACTICAL ANSWER, is it worth improving the choice by goal similarity:", o["practical_answer"])
    print("THE EXPLANATION:", o["reading_of_the_explanation"])
    print("DECISION:", o["decision"])
    print("place hint test (gain with a right place minus gain without):", o["place_hint_test"])
    for part in ("solved_by_own_place_hint", "solved_by_own_place_and_object"):
        print(part)
        for a, v in o[part].items():
            print(f"  {a}: {counts(v)}")
    for k, cells in o["by_place_hint_of_both_arms"].items():
        print(f"  {k}, right place shown by")
        for name, cc in cells.items():
            print(f"    {name} (n={cc['n']}): {f(cc)}")
    e = o["object_tried_by_step_5"]
    print("take of the right object tried by step 5:", counts(e["tried"]))
    for k, v in e["contrasts"].items():
        print(f"  {k}: {f(v)}")
    for part in ("by_type", "by_place_hint_of_retrieved_task", "by_place_and_object_of_retrieved_task", "by_pair_in_bank"):
        print(part)
        for k, v in o[part].items():
            print(f"  {k}: {counts(v['solved'])}")
            for kk, cc in v["contrasts"].items():
                print(f"    {kk}: {f(cc)}")
    print("sensitivity")
    for k, v in o["sensitivity"].items():
        print(f"  {k} (left out {v['games_left_out']}): " + "; ".join(f"{kk} {f(cc)}" for kk, cc in v.items()
                                                                      if isinstance(cc, dict)))
    p = o["object_picked_up_20"]
    if isinstance(p, str):
        print("object really picked up within 20 steps:", p, "(needs --replay)")
    else:
        print("object really picked up within 20 steps:", counts(p["picked_up"]),
              "| won if picked up:", counts(p["won_if_picked_up"]))
        for k, v in p["contrasts"].items():
            print(f"  {k}: {f(v)}")
    print("won by one arm only:", {a: len(v) for a, v in o["won_by_one_arm_only"].items()},
          "lost by one arm only:", {a: len(v) for a, v in o["lost_by_one_arm_only"].items()})


def tries_by_arm(records: str) -> dict:
    """Plays without a result, per arm, from the runner's logs: errors of the episode, failures of the infrastructure,
    and starts that never ended (an interrupted process)."""
    def log(suffix):
        return [r for r in rows(records + suffix) if r["arm"] in ARMS] if os.path.exists(records + suffix) else []
    started, errors = log(".started.jsonl"), log(".errors.jsonl")
    n = collections.Counter((r["arm"], r.get("kind", "episode")) for r in errors)
    ended = collections.Counter(r["arm"] for r in log("") + errors)
    starts = collections.Counter(r["arm"] for r in started)
    return {a: {"episode errors": n[a, "episode"], "infrastructure errors": n[a, "infrastructure"],
                "interrupted": starts[a] - ended[a] if started else None} for a in ARMS}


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
    o["plays_without_a_result"] = tries_by_arm(a.records)
    show(o)
    print("plays without a result:", o["plays_without_a_result"])
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(o, fh, indent=1)
    return 0


# --- power ---------------------------------------------------------------------------------------------------------
RHO, ROOM = 0.58, 0.09             # set so that simulated games behave like measured ones; `power` prints both


def simulate(games: list, effect, rng) -> tuple:
    """One simulated pair of arms on the real games with their real floor plans: (x wins, y wins), (x, y early takes).
    effect(game) -> (difference, share of games that differ, rate of y) for wins, and the same for early takes. The two
    measures are correlated within a game (RHO), and games in one room are a little alike (ROOM)."""
    def two():
        u, v = rng.gauss(0, 1), rng.gauss(0, 1)
        return u, RHO * u + math.sqrt(1 - RHO * RHO) * v
    inv, rooms, out = NormalDist().inv_cdf, {}, (({}, {}), ({}, {}))
    for t in games:
        if floor_plan(t) not in rooms:
            rooms[floor_plan(t)] = two()
        room, own = rooms[floor_plan(t)], two()
        for i, (d, disc, base) in enumerate(effect(t)):
            up, down = (disc + d) / 2, (disc - d) / 2
            z = math.sqrt(ROOM) * room[i] + math.sqrt(1 - ROOM) * own[i]
            if up > 0 and z > inv(1 - up):
                x, y = 1, 0
            elif down > 0 and z < inv(down):
                x, y = 0, 1
            else:
                x = y = int(rng.random() < (base - down) / (1 - disc))
            out[i][0][t], out[i][1][t] = x, y
    return out


def spread(x: dict, y: dict) -> tuple:
    """Paired differences, share of games that differ, clustered / plain standard error."""
    d = {t: x[t] - y[t] for t in x}
    m = sum(d.values()) / len(d)
    plain = math.sqrt(sum((v - m) ** 2 for v in d.values()) / (len(d) - 1) / len(d))
    return d, sum(v != 0 for v in d.values()) / len(d), clustered_se(d) / plain


def corr(u: dict, v: dict) -> float:
    mu, mv = sum(u.values()) / len(u), sum(v.values()) / len(v)
    return sum((u[t] - mu) * (v[t] - mv) for t in u) / math.sqrt(
        sum((w - mu) ** 2 for w in u.values()) * sum((w - mv) ** 2 for w in v.values()))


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
        d, disc, ratio = spread(x, y)
        print(f"{name} | {sum(d.values()) / len(d):+.3f} | {disc:.3f} | {ratio:.2f}")
    early: dict = collections.defaultdict(dict)
    for r in rows(OLD_4B):
        early[r["arm"]][task_of(r["unit"])] = tried(r, T_EARLY)
    for y in ("type_rule", "placebo"):
        u, v = spread(rv["retrieved_task"], rv[y])[0], spread(early["retrieved_task"], early[y])
        print(f"retrieved_task - {y} (RULE-V2): correlation of the win and the early-take difference {corr(u, v[0]):.2f}; "
              f"early takes differ in {v[1]:.2f} of games")

    tab, rng = table(), random.Random(1)
    games = sorted(rv["placebo"])
    place = {t: int(tab[(t, "retrieved_task")]["place_right"]) > 0 for t in games}
    early_null = (0.0, 0.30, 0.28)
    print(f"\nsimulated {a.sims} times on the 300 games, with the interval function of `report`")
    print("comparison | games that differ | P(positive) for +0.05 / +0.08 / +0.10 / +0.12 / +0.15")
    for (x, y), base, disc in zip(PRIMARY, (0.37, 0.28, 0.24), (0.28, 0.25, 0.15)):
        ps = []
        for d in (.05, .08, .10, .12, .15):
            hit = 0
            for _ in range(a.sims):
                w, _early = simulate(games, lambda t: ((d, max(disc, d), base), early_null), rng)
                hit += reading(contrast(*w, Z_ADJ)["ci"]) == "positive"
            ps.append(hit / a.sims)
        print(f"{x} - {y} | {disc} | " + " / ".join(f"{p:.2f}" for p in ps))

    print("\ncomparison 1 in different worlds (games that differ: 0.30 with a right place, 0.22 without; step 5: 0.30)")
    print("world: true difference with / without a right place, at step 5 | practical answer: advantage / not worth "
          "tuning / open | explanation: consistent / inconsistent / open | correlation, clustered / plain")
    for name, d1, d2, e in (("our prediction", .16, .01, .17), ("half of it", .08, .005, .085),
                            ("the rival's prediction", .01, .01, .02), ("no difference at all", 0., 0., 0.),
                            ("+0.05 in all games", .05, .05, .05), ("+0.10 in all games", .10, .10, .10)):
        n: collections.Counter = collections.Counter()
        cs = rs = 0.0
        for _ in range(a.sims):
            w, takes = simulate(
                games, lambda t: ((d1, .30, .36) if place[t] else (d2, .22, .36), (e, .30, .28)), rng)
            c = contrast(*w, Z_ADJ)
            gain = place_hint_test(dict(zip(PRIMARY[0], w)), {PRIMARY[0][0]: place}, 0)["difference"]
            n["practical", practical(c["ci"]).split(" (")[0]] += 1
            n["explanation", explanation(c, contrast(*takes, Z95), gain).split()[0]] += 1
            dw, _share, ratio = spread(*w)
            cs, rs = cs + corr(dw, spread(*takes)[0]), rs + ratio
        show_ = lambda what, words: " / ".join(f"{n[what, k] / a.sims:.2f}" for k in words)
        print(f"{name}: {d1:+.3f} / {d2:+.3f}, {e:+.3f} | {show_('practical', ('advantage', 'tuning not worth it', 'open'))}"
              f" | {show_('explanation', ('consistent', 'inconsistent', 'open'))} | {cs / a.sims:.2f}, {rs / a.sims:.2f}")
    return 0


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
    s.set_defaults(f=cmd_power)
    a = ap.parse_args(argv)
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
