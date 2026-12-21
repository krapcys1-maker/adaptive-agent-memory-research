"""Analysis of the place-or-procedure test, fixed before the data (../PLACE_PLAN.md). Python and scipy only.

    python place_analysis.py pilot --records pilot.jsonl --spent <USD spent so far>
    python place_analysis.py main --records records.jsonl --out report.json

`main` counts only complete repeats (all 134 games x 6 arms played), takes per game the share of those repeats won,
and applies the gate, the two primary contrasts and the reading table of the plan. Everything else it prints is
secondary and carries no verdict.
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

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
ARMS = ("none", "placebo", "full", "masked", "stale", "places_only")
N_GAMES, T_STAR = 134, 20                       # T_STAR: the primary limit, 20 unless the pilot set 50
STOP_USD, RESERVE_USD, SAFETY = 38.0, 1.0, 1.2
TYPE_STEP = {"pick_cool_then_place_in_recep": "cool ", "pick_heat_then_place_in_recep": "heat ",
             "pick_clean_then_place_in_recep": "clean ", "look_at_obj_in_light": "use "}


def tq(p: float, df: int) -> float:
    from scipy import stats
    return float(stats.t.ppf(p, df))


def read_jsonl(path: str) -> list:
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def task_of(rec: dict) -> str:
    return rec["unit"].split("~", 1)[1]


def family(task: str) -> str:
    """Goal and room: the task folder without the trial."""
    return task.split("/")[1]


def won_within(rec: dict, limit: int) -> int:
    m = rec["metrics"]
    return int(bool(m["won"]) and m["won_step"] is not None and m["won_step"] <= limit)


# --- data ----------------------------------------------------------------------------------------------------------
def complete(recs: list) -> tuple:
    """({repeat: {(task, arm): record}} of the complete repeats only, list of incomplete repeat numbers)."""
    by = collections.defaultdict(dict)
    for r in recs:
        if "error" in r:
            continue
        by[r["repeat"]][(task_of(r), r["arm"])] = r          # a replayed job keeps its last good record
    full, partial = {}, []
    for rep, d in sorted(by.items()):
        tasks = {t for t, _ in d}
        if len(tasks) == N_GAMES and all((t, a) in d for t in tasks for a in ARMS):
            full[rep] = d
        else:
            partial.append(rep)
    return full, partial


def per_game(reps: dict, limit: int, score=None) -> dict:
    """{task: {arm: mean over complete repeats}}."""
    score = score or (lambda r: won_within(r, limit))
    out = collections.defaultdict(dict)
    tasks = {t for d in reps.values() for t, _ in d}
    for t in tasks:
        for a in ARMS:
            vals = [score(d[(t, a)]) for d in reps.values()]
            out[t][a] = sum(vals) / len(vals)
    return out


# --- intervals -----------------------------------------------------------------------------------------------------
def interval(diffs: dict, level: float) -> dict:
    """Mean of per-game differences; the wider of the t interval over games and the interval clustered by family."""
    tasks = sorted(diffs)
    n = len(tasks)
    d = [diffs[t] for t in tasks]
    mean = sum(d) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in d) / (n - 1)) if n > 1 else float("nan")
    se_g = sd / math.sqrt(n)
    fam = collections.defaultdict(float)
    for t in tasks:
        fam[family(t)] += diffs[t] - mean
    g = len(fam)
    se_c = math.sqrt(g / (g - 1) * sum(v * v for v in fam.values())) / n if g > 1 else float("nan")
    q = 0.5 + level / 2
    hw_g, hw_c = tq(q, n - 1) * se_g, tq(q, g - 1) * se_c
    hw = max(hw_g, hw_c)
    return {"mean": round(mean, 4), "low": round(mean - hw, 4), "high": round(mean + hw, 4), "n_games": n,
            "n_families": g, "half_width_games": round(hw_g, 4), "half_width_families": round(hw_c, 4),
            "level": level}


def contrast(pg: dict, a: str, b: str, level: float, keep=None) -> dict:
    diffs = {t: v[a] - v[b] for t, v in pg.items() if keep is None or keep(t)}
    return {"contrast": f"{a} - {b}", **interval(diffs, level)}


def sign(c: dict) -> str:
    return "above 0" if c["low"] > 0 else "below 0" if c["high"] < 0 else "not shown"


def reading(gate: dict, place: dict, proc: dict, masked_pl: dict, places_pl: dict) -> str:
    """The reading table of the plan."""
    if sign(gate) != "above 0":
        return "no gain to split"
    sp, sr = sign(place), sign(proc)
    if "below 0" in (sp, sr):
        return "open (a primary contrast is below 0)"
    if sp == "above 0" and sr == "not shown":
        return "mainly the place"
    if sp == "not shown" and sr == "above 0":
        return "mainly the procedure"
    if sp == "above 0" and sr == "above 0":
        return "both: each adds to the other"
    if sign(masked_pl) == "above 0" and sign(places_pl) == "above 0":
        return "either one is enough"
    return "open"


def shares(pg: dict, draws: int = 10000, seed: int = 0) -> dict:
    """(masked - placebo)/(full - placebo) and (places_only - placebo)/(full - placebo), bootstrap over games."""
    tasks = sorted(pg)

    def ratio(ts, arm):
        num = sum(pg[t][arm] - pg[t]["placebo"] for t in ts)
        den = sum(pg[t]["full"] - pg[t]["placebo"] for t in ts)
        return num / den if den else float("nan")

    rng = random.Random(seed)
    out = {}
    for arm in ("masked", "places_only", "stale"):
        point = ratio(tasks, arm)
        boot = sorted(x for x in (ratio([rng.choice(tasks) for _ in tasks], arm) for _ in range(draws))
                      if not math.isnan(x))
        if not boot:                                   # no gain of `full` over `placebo` in any draw: no share
            out[arm] = {"share": None, "low": None, "high": None, "draws": 0}
            continue
        lo, hi = boot[int(0.025 * len(boot))], boot[int(0.975 * len(boot)) - 1]
        out[arm] = {"share": None if math.isnan(point) else round(point, 3), "low": round(lo, 3), "high": round(hi, 3),
                    "draws": len(boot)}
    return out


# --- mechanism -----------------------------------------------------------------------------------------------------
def rtype(name: str) -> str:
    return re.sub(r"\s*\d+$", "", name).replace(" ", "")


def first_goto_right(rec: dict, holding: set) -> int | None:
    for act in rec["actions"]:
        if act.startswith("go to "):
            return int(rtype(act[len("go to "):]) in holding)
    return None


def failure(rec: dict, target: str, ttype: str, limit: int = T_STAR) -> str:
    if won_within(rec, limit):
        return "won"
    acts = rec["actions"][:limit]
    took = any(re.match(rf"take {re.escape(target)} \d+ from ", a) for a in acts)
    if not took:
        return "never took the object"
    step = TYPE_STEP.get(ttype)
    if step and not any(a.startswith(step) for a in acts):
        return "took it, no step of the task type"
    return "took it, did the step, did not finish"


def load_games() -> dict:
    with open(os.path.join(DATA, "unseen_games.json"), encoding="utf-8") as f:
        return {g["task"]: g for g in json.load(f)["games"]}


def load_place_right() -> dict:
    with open(os.path.join(DATA, "unseen_blocks.csv"), encoding="utf-8", newline="") as f:
        return {r["task"]: int(r["place_right"]) for r in csv.DictReader(f) if r["arm"] == "retrieved_task"}


# --- commands ------------------------------------------------------------------------------------------------------
def cmd_main(a) -> int:
    recs = read_jsonl(a.records)
    reps, partial = complete(recs)
    if not reps:
        sys.exit(f"no complete repeat (incomplete: {partial}); no reading, as the plan says")
    games, right = load_games(), load_place_right()
    primary = a.primary_steps
    other = 50 if primary == 20 else 20
    pg = per_game(reps, primary)
    if set(pg) != set(games):
        sys.exit("the records do not cover the 134 games of unseen_games.json")
    gate = contrast(pg, "full", "placebo", 0.95)
    place = contrast(pg, "full", "masked", 0.975)
    proc = contrast(pg, "full", "places_only", 0.975)
    m_pl = contrast(pg, "masked", "placebo", 0.95)
    p_pl = contrast(pg, "places_only", "placebo", 0.95)
    rep = {"primary_steps": primary, "complete_repeats": sorted(reps), "incomplete_repeats": partial,
           "wins_within_primary": {arm: round(sum(v[arm] for v in pg.values()), 3) for arm in ARMS},
           "gate": {**gate, "sign": sign(gate)},
           "PLACE": {**place, "sign": sign(place)}, "PROC": {**proc, "sign": sign(proc)},
           "masked_minus_placebo": {**m_pl, "sign": sign(m_pl)}, "places_only_minus_placebo": {**p_pl, "sign": sign(p_pl)},
           "reading": reading(gate, place, proc, m_pl, p_pl)}
    sec = {"shares": shares(pg), "stale_minus_masked": contrast(pg, "stale", "masked", 0.95)}
    for name, keep in (("place_right>=1", lambda t: right[t] >= 1), ("place_right=0", lambda t: right[t] == 0)):
        sec[name] = {"n": sum(keep(t) for t in pg), "PLACE": contrast(pg, "full", "masked", 0.95, keep),
                     "PROC": contrast(pg, "full", "places_only", 0.95, keep)}
    pg50 = per_game(reps, other)
    sec[f"within_{other}"] = {f"{x} - {y}": contrast(pg50, x, y, 0.95) for x, y in
                        (("full", "placebo"), ("full", "masked"), ("full", "places_only"), ("masked", "placebo"),
                         ("places_only", "placebo"), ("stale", "masked"))}
    sec["against_none"] = {arm: contrast(pg, arm, "none", 0.95) for arm in ARMS if arm != "none"}
    by_type = collections.defaultdict(list)
    for t in pg:
        by_type[t.split("/")[1].split("-")[0]].append(t)
    sec["by_type_wins_within_primary"] = {ty: {arm: round(sum(pg[t][arm] for t in ts) / len(ts), 3) for arm in ARMS}
                                     for ty, ts in sorted(by_type.items())}
    kitchen = {t for t in pg if t.split("/")[1].split("-")[0] in ("pick_cool_then_place_in_recep",
                                                                  "pick_heat_then_place_in_recep")}
    rooms = collections.Counter(t.split("/")[1].rsplit("-", 1)[1] for t in kitchen)
    krooms = set(rooms)
    sec["kitchen_rooms"] = sorted(krooms)
    for name, keep in (("kitchen", lambda t: t.split("/")[1].rsplit("-", 1)[1] in krooms),
                       ("other rooms", lambda t: t.split("/")[1].rsplit("-", 1)[1] not in krooms)):
        sec[name] = {"n": sum(keep(t) for t in pg), "PLACE": contrast(pg, "full", "masked", 0.95, keep),
                     "PROC": contrast(pg, "full", "places_only", 0.95, keep)}
    mech, fails = collections.defaultdict(list), collections.defaultdict(collections.Counter)
    for d in reps.values():
        for (t, arm), r in d.items():
            g = games[t]
            x = first_goto_right(r, set(g["holding"]))
            if x is not None:
                mech[arm].append(x)
            fails[arm][failure(r, g["target"], t.split("/")[1].split("-")[0], primary)] += 1
    sec["first_goto_right_place"] = {arm: round(sum(v) / len(v), 3) for arm, v in mech.items()}
    sec["failures_within_primary"] = {arm: dict(c) for arm, c in fails.items()}
    sec["process"] = {arm: {"invalid_share": round(sum(d[(t, arm)]["metrics"]["invalid_actions"] for d in reps.values()
                                                       for t in pg) / max(1, sum(d[(t, arm)]["metrics"]["steps"]
                                                                                 for d in reps.values() for t in pg)), 4),
                            "mean_steps": round(sum(d[(t, arm)]["metrics"]["steps"] for d in reps.values() for t in pg)
                                                / (len(reps) * len(pg)), 2)} for arm in ARMS}
    rep["secondary"] = sec
    rep["cost_usd"] = round(sum(r["metrics"].get("cost_usd", 0) for r in recs if "error" not in r), 2)
    text = json.dumps(rep, indent=1)
    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
    print(text)
    return 0


def pilot_rates(by: dict, limit: int) -> dict:
    """Wins of `none` and `full` on the pilot games that played both, within `limit` steps."""
    games = sorted({task_of(r) for r in by.get("none", [])} & {task_of(r) for r in by.get("full", [])})
    w = {arm: {task_of(r): won_within(r, limit) for r in by.get(arm, [])} for arm in ("none", "full")}
    n = len(games)
    none, full = sum(w["none"][t] for t in games), sum(w["full"][t] for t in games)
    ok = n > 0 and 0.15 * n <= none <= 0.60 * n and full <= 0.85 * n and full - none >= 0.10 * n
    return {"games": n, "none": none, "full": full, "gap_points": round(100 * (full - none) / max(1, n), 1),
            "floor_ceiling_gap_ok": ok}


def cmd_pilot(a) -> int:
    """The pilot criteria of the plan for one candidate player, and the number of repeats the money allows."""
    allrecs = read_jsonl(a.records)
    recs = [r for r in allrecs if "error" not in r]
    done = {(r["unit"], r["arm"]) for r in recs}
    errors_left = sum(1 for r in allrecs if "error" in r and (r["unit"], r["arm"]) not in done)
    by = collections.defaultdict(list)
    for r in recs:
        by[r["arm"]].append(r)
    out = {"episodes": len(recs), "errors_left": errors_left, "arms": {}}
    fmt = errors_left == 0 and set(by) == set(ARMS)
    for arm in ARMS:
        rs = by.get(arm, [])
        steps = sum(r["metrics"]["steps"] for r in rs)
        adm = 1 - sum(r["metrics"]["invalid_actions"] for r in rs) / max(1, steps)
        out["arms"][arm] = {"games": len(rs), "won_20": sum(won_within(r, 20) for r in rs),
                            "won_50": sum(won_within(r, 50) for r in rs), "admissible_share": round(adm, 4),
                            "mean_cost_usd": round(sum(r["metrics"]["cost_usd"] for r in rs) / max(1, len(rs)), 5),
                            "mean_prompt_tokens_step": round(sum(r["metrics"]["usage"]["input"] for r in rs)
                                                             / max(1, steps), 1)}
        fmt = fmt and adm >= 0.95
    r20, r50 = pilot_rates(by, 20), pilot_rates(by, 50)
    primary = 20 if r20["floor_ceiling_gap_ok"] else 50 if (r20["none"] < 0.15 * r20["games"]
                                                           and r50["floor_ceiling_gap_ok"]) else None
    mem = [r["metrics"]["cost_usd"] for r in recs if r["arm"] != "none"]
    c = SAFETY * sum(mem) / max(1, len(mem))
    left = STOP_USD - a.spent - RESERVE_USD
    reps = max([r for r in (3, 2, 1) if 6 * N_GAMES * r * c <= left] or [0])
    out.update(within_20=r20, within_50=r50, format_ok=fmt, primary_steps=primary,
               cost_per_episode_with_safety=round(c, 5), money_left_for_main=round(left, 2), repeats=reps,
               projected_main_usd=round(6 * N_GAMES * reps * c, 2), passes=bool(fmt and primary and reps >= 1))
    print(json.dumps(out, indent=1))
    return 0 if out["passes"] else 1


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="place_analysis.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("pilot")
    s.add_argument("--records", required=True)
    s.add_argument("--spent", type=float, required=True)
    s = sub.add_parser("main")
    s.add_argument("--records", required=True)
    s.add_argument("--out", default=None)
    s.add_argument("--primary-steps", type=int, choices=(20, 50), required=True,
                   help="the primary limit written in the issue after the pilot")
    a = p.parse_args(argv)
    return {"pilot": cmd_pilot, "main": cmd_main}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
