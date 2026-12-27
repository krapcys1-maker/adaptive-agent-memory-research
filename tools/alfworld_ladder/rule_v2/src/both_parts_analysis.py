"""The four counts and the verdict of ../BOTH_PARTS_PLAN.md. No model, no GPU, standard library only.

    python both_parts_analysis.py records.jsonl [--json result.json]

`surplus` = both - rule - places + filler: how much more the two parts give together than the sum of what each gives
alone, in shares of games won. The value of a game is its mean over three plays; intervals are 95% and grouped by room.
The card of the run and a successful replay of these very records have to lie next to the file.
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import os
import random
import sys

import both_parts_agent as B

ARMS = B.ARMS
SURPLUS = {"rule_places": 1.0, "type_rule": -1.0, "places_only": -1.0, "placebo": 1.0}
CONTRASTS = {"surplus": SURPLUS,
             "both - filler": {"rule_places": 1.0, "placebo": -1.0},
             "rule - filler": {"type_rule": 1.0, "placebo": -1.0},
             "places - filler": {"places_only": 1.0, "placebo": -1.0},
             "both - rule": {"rule_places": 1.0, "type_rule": -1.0},
             "both - places": {"rule_places": 1.0, "places_only": -1.0}}
LIMITS = (20, 50)
SMALL = 0.08                  # a surplus below this is too small to matter for a memory (our choice, as in SHORT_PLAN)
PREDICTED = (0.05, 0.40)       # wins with filler for which the plan predicts a surplus
ROOM = 0.90                   # above this sum a surplus has too little room to show
DRAWS = 4000


def check(recs: list) -> None:
    """Refuse anything but the complete planned list, played with one model and the settings of the plan."""
    want = {B.V.key(j) for j in B.jobs()}
    have = collections.Counter(map(B.V.key, recs))
    twice = [k for k, n in have.items() if n > 1]
    if twice or set(have) != want:
        raise ValueError(f"no verdict: {len(want - set(have))} plays are missing, {len(set(have) - want)} are not in "
                         f"the plan, {len(twice)} appear twice")
    models = {r["metrics"]["model"] for r in recs}
    if len(models) != 1:
        raise ValueError(f"no verdict: the records come from {sorted(models)}")
    plan = {**{k: B.FIXED[k] for k in ("temperature", "max_tokens", "min_tokens", "history_length")}, **B.SETTINGS}
    for r in recs:
        m, who = r["metrics"], f"{r['unit']} {r['arm']}"
        got = {k: m[k] for k in plan}
        if got != plan or m.get("guarded_run") != B.G.DIGEST:
            raise ValueError(f"no verdict: {who} was played with {got} or without this guarded_run.py")
        if abs(m["block_length_diff"]) > B.MAX_LENGTH_DIFF:
            raise ValueError(f"no verdict: the text of {who} has another length than planned")
        won, steps = m["won_step"], m["steps"]
        over = won == steps if m["won"] else won is None and steps == B.SETTINGS["max_steps"]
        if not over or not 1 <= steps == len(r["actions"]) <= B.SETTINGS["max_steps"] or \
                r["solved"] != (m["won"] and won <= B.SETTINGS["t_star"]):
            raise ValueError(f"no verdict: {who} contradicts itself about its win or its length")


def check_origin(path: str, recs: list) -> None:
    """The card must describe this run, and the replay must have confirmed exactly these records."""
    card = json.load(open(path + ".card.json", encoding="utf-8"))
    if card["program"] != B.PROGRAM or card["model"] != recs[0]["metrics"]["model"] or \
            card["game_files_sha256"] != B.GAME_FILES_SHA256 or card["settings"] != {**B.SETTINGS, **B.FIXED}:
        raise ValueError("no verdict: the card belongs to another run")
    if any(r["metrics"].get("card_sha256") != B.digest(card) for r in recs):
        raise ValueError("no verdict: these plays were not all made under this card")
    done = B.V.read_jsonl(path + ".replay.jsonl")
    if [d["record_sha256"] for d in done] != [B.digest(r) for r in recs]:
        raise ValueError("no verdict: play these records again first (`replay`)")
    bad = sum(not d["same"] for d in done)
    if bad:
        raise ValueError(f"no verdict: {bad} plays give another result when played again")


def scores(recs: list, limit: int) -> dict:
    """arm -> game -> share of its three plays won within `limit` steps"""
    out = {a: collections.defaultdict(float) for a in ARMS}
    for r in recs:
        won = r["metrics"]["won_step"]
        out[r["arm"]][r["unit"].split("~", 1)[1]] += (won is not None and won <= limit) / len(B.REPEATS)
    return out


def room_of(task: str) -> str:
    return task.split("/")[1].rsplit("-", 1)[1]


def mean(score: dict, arm: str, tasks: list) -> float:
    return sum(score[arm][t] for t in tasks) / len(tasks)


def contrast(score: dict, weights: dict, tasks: list) -> dict:
    """Mean over games with a 95% interval, games of one room grouped (CR1 standard error, t with rooms - 1)."""
    d = {t: sum(w * score[a][t] for a, w in weights.items()) for t in tasks}
    m = sum(d.values()) / len(d)
    rooms = collections.defaultdict(float)
    for t, v in d.items():
        rooms[room_of(t)] += v - m
    k = len(rooms)
    if k < 11:
        return {"diff": m, "ci": None, "games": len(d), "rooms": k}
    se = math.sqrt(k / (k - 1) * sum(v * v for v in rooms.values())) / len(d)
    half = t975(k - 1) * se
    return {"diff": m, "ci": [m - half, m + half], "games": len(d), "rooms": k}


def t975(df: int) -> float:
    """97.5% point of Student's t (Cornish-Fisher expansion; error below 0.001 from 10 degrees of freedom on)."""
    z = 1.959963985
    return z + (z**3 + z) / (4 * df) + (5 * z**5 + 16 * z**3 + 3 * z) / (96 * df**2) + \
        (3 * z**7 + 19 * z**5 + 17 * z**3 - 15 * z) / (384 * df**3)


def expected(p: dict) -> dict:
    """What `both` would win if each part helped the same way with and without the other, on three scales. None: the
    scale has no such value here (a chance above 1 means that plain multiplying does not fit these parts)."""
    filler, rule, places = p["placebo"], p["type_rule"], p["places_only"]
    out = {"sum": rule + places - filler, "odds": None, "chances": None}
    if all(0 < x < 1 for x in (filler, rule, places)):
        logit = sum(s * math.log(x / (1 - x)) for s, x in ((1, rule), (1, places), (-1, filler)))
        out["odds"] = 1 / (1 + math.exp(-logit))
    if filler and rule * places <= filler:
        out["chances"] = rule * places / filler
    return out


def above_odds(score: dict, tasks: list) -> dict:
    """`both` minus the value expected on the odds scale, with a 95% interval from redrawing whole rooms."""
    rooms = collections.defaultdict(list)
    for t in tasks:
        rooms[room_of(t)].append(t)
    names, rng, draws, dropped = sorted(rooms), random.Random(0), [], 0
    # per room: number of games and, per arm, the summed score
    part = {r: (len(rooms[r]), {a: sum(score[a][t] for t in rooms[r]) for a in ARMS}) for r in names}

    def value(picked: list):
        n = sum(part[r][0] for r in picked)
        p = {a: sum(part[r][1][a] for r in picked) / n for a in ARMS}
        e = expected(p)["odds"]
        return None if e is None else p["rule_places"] - e
    for _ in range(DRAWS):
        v = value(rng.choices(names, k=len(names)))
        if v is None:
            dropped += 1
        else:
            draws.append(v)
    point = value(names)
    if point is None or dropped > DRAWS // 100:
        return {"diff": point, "ci": None, "dropped_draws": dropped}
    draws.sort()
    return {"diff": point, "ci": [draws[int(0.025 * len(draws))], draws[int(0.975 * len(draws)) - 1]],
            "dropped_draws": dropped}


def verdict(surplus: list) -> tuple:
    """(short name, sentence) of the plan from the 95% interval of the surplus at 20 steps, and from nothing else."""
    lo, hi = surplus
    if lo > 0:
        return "more", "Together the two parts win more games than the sum of what each part adds alone."
    if hi < 0:
        return "less", "Together the two parts win fewer games than the sum of what each part adds alone."
    if hi < SMALL:
        return "no large surplus", "A surplus of 8 points or more is excluded."
    return "open", "This run cannot tell: both no surplus and one of 8 points or more are possible."


def notes(c: dict, p: dict) -> dict:
    """The readings of the plan that stand next to the verdict and never change it."""
    def above(name):
        return c[name]["ci"][0] > 0
    helps, room = above("both - filler"), expected(p)["sum"] <= ROOM
    return {"both_help": helps, "room": room,
            "counts_for_the_prediction": helps and room and PREDICTED[0] <= p["placebo"] <= PREDICTED[1],
            "both_beat_each_single": above("both - rule") and above("both - places")}


def groups(tasks: list) -> dict:
    by = {g["task"]: g for g in B.games()}
    lists = B.P.lists()
    right = {t for t in tasks if set(B.P.P.places(lists, by[t]["target"])) & set(by[t]["holding"])}
    out = {v: [t for t in tasks if f"pick_{v}_" in t] for v in ("clean", "cool", "heat")}
    out["goal names the step"] = [t for t in tasks if not by[t]["goal"].startswith("put ")]
    out["goal only hints at it"] = [t for t in tasks if by[t]["goal"].startswith("put ")]
    out["place list right"] = [t for t in tasks if t in right]
    out["place list wrong"] = [t for t in tasks if t not in right]
    out["without the games whose object is listed in two places"] = [t for t in tasks if not by[t]["two_places"]]
    return out


def report(recs: list) -> dict:
    check(recs)
    tasks = [g["task"] for g in B.games()]
    out = {"program": B.PROGRAM, "model": recs[0]["metrics"]["model"], "plays": len(recs), "games": len(tasks)}
    for limit in LIMITS:
        s = scores(recs, limit)
        p = {a: mean(s, a, tasks) for a in ARMS}
        out[f"within {limit}"] = {
            "won": p, "expected_both": expected(p), "contrasts": {k: contrast(s, w, tasks) for k, w in CONTRASTS.items()},
            "above_odds": above_odds(s, tasks),
            "groups": {k: {"won": {a: mean(s, a, g) for a in ARMS}, "surplus": contrast(s, SURPLUS, g)}
                       for k, g in groups(tasks).items() if g}}
    first = out["within 20"]
    out["verdict"], out["sentence"] = verdict(first["contrasts"]["surplus"]["ci"])
    out["notes"] = notes(first["contrasts"], first["won"])
    s20, s50 = scores(recs, 20), scores(recs, 50)
    out["surplus_20_minus_50"] = contrast({a: {t: s20[a][t] - s50[a][t] for t in tasks} for a in ARMS}, SURPLUS, tasks)
    late = out["within 50"]["contrasts"]["surplus"]["ci"]
    out["at_50"] = "above zero" if late[0] > 0 else "below zero" if late[1] < 0 else "not shown"
    odds = first["above_odds"]["ci"]
    out["odds_scale"] = "not computed" if odds is None else "above" if odds[0] > 0 else "below" if odds[1] < 0 else \
        "not shown"
    n = collections.Counter(r["arm"] for r in recs)
    out["format"] = {a: {"cut off answers per step": sum(r["metrics"]["truncated"] for r in recs if r["arm"] == a) /
                         sum(r["metrics"]["steps"] for r in recs if r["arm"] == a), "plays": n[a]} for a in ARMS}
    return out


def pts(x: float) -> str:
    return f"{100 * x:+.1f}"


def with_ci(c: dict) -> str:
    return pts(c["diff"]) + (f" [{pts(c['ci'][0])}, {pts(c['ci'][1])}]" if c["ci"] else " (no interval)")


def text(o: dict) -> str:
    names = {"placebo": "filler", "type_rule": "rule", "places_only": "places", "rule_places": "both"}
    out = [f"{o['model']}: {o['plays']} plays of {o['games']} games", ""]
    for limit in LIMITS:
        w = o[f"within {limit}"]
        e = w["expected_both"]
        out += [f"Won within {limit} steps: " + ", ".join(f"{names[a]} {100 * w['won'][a]:.1f}%" for a in ARMS)]
        out += [f"  `both` expected from the sum {100 * e['sum']:.1f}%" + "".join(
            f", from the {k} " + ("no value" if e[k] is None else f"{100 * e[k]:.1f}%") for k in ("odds", "chances"))]
        out += [f"  {k}: {with_ci(c)}" for k, c in w["contrasts"].items()]
        out += [f"  both - expected from the odds: {'not computed' if w['above_odds']['diff'] is None else with_ci(w['above_odds'])}"]
        out += [f"    {k} ({g['surplus']['games']} games): " + ", ".join(f"{names[a]} {100 * g['won'][a]:.0f}%" for a in ARMS)
                + f"; surplus {with_ci(g['surplus'])}" for k, g in w["groups"].items()] + [""]
    n = o["notes"]
    out += [f"VERDICT (surplus within 20 steps): {o['verdict']}. {o['sentence']}",
            "- Both together against filler: " + ("shown to help." if n["both_help"] else "not shown to help this model."),
            "- Both together against each part alone: " + ("shown to be better than either." if n["both_beat_each_single"] else
                                                           "not shown to be better than both the rule and the places."),
            "- Room for a surplus: " + ("yes." if n["room"] else "little (the sum is above 90% of the games)."),
            "- Counts for or against the prediction of the plan: " + ("yes." if n["counts_for_the_prediction"] else "no."),
            f"- Surplus within 50 steps: {o['at_50']}. Surplus at 20 minus at 50: {with_ci(o['surplus_20_minus_50'])}.",
            f"- Against the odds scale, 20 steps: {o['odds_scale']}. This describes the numbers; it does not show how the "
            "parts work together."]
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="rule, places, or both: the verdict of the plan")
    ap.add_argument("records")
    ap.add_argument("--json", help="also write the numbers to this file")
    a = ap.parse_args(argv)
    try:
        if a.json and any(os.path.exists(a.json) and os.path.exists(x) and os.path.samefile(a.json, x) for x in
                          (a.records, a.records + ".card.json", a.records + ".replay.jsonl")):
            raise ValueError("--json names one of the input files: choose another name")
        recs = B.V.read_jsonl(a.records)
        o = report(recs)
        check_origin(a.records, recs)
    except (ValueError, KeyError, TypeError, OSError) as e:
        sys.exit(f"{type(e).__name__}: {e}")
    print(text(o))
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(o, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
