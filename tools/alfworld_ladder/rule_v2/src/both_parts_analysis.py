"""The four counts and the verdict of ../BOTH_PARTS_PLAN.md. No model, no GPU, standard library only.

    python both_parts_analysis.py records.jsonl [--json result.json]

`surplus` = both - rule - places + filler: how much more the two parts give together than the sum of what each gives
alone, in shares of games won. The value of a game is its mean over three plays; intervals are 95% and grouped by room.
"""
from __future__ import annotations

import argparse
import collections
import json
import math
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
ROOM = 0.90                   # above this sum the parts have no room to show a surplus
MAX_LENGTH_DIFF = 0.03
DRAWS = 4000


def check(recs: list) -> None:
    """Refuse anything but the complete planned list, played with one model and the settings of the plan."""
    want = {(j["unit"], j["arm"]) for j in B.jobs()}
    have = collections.Counter((r["unit"], r["arm"]) for r in recs)
    twice = [k for k, n in have.items() if n > 1]
    if twice or set(have) != want:
        raise ValueError(f"no verdict: {len(want - set(have))} plays are missing, {len(set(have) - want)} are not in "
                         f"the plan, {len(twice)} appear twice")
    models = {r["metrics"]["model"] for r in recs}
    if len(models) != 1:
        raise ValueError(f"no verdict: the records come from {sorted(models)}")
    for r in recs:
        m = r["metrics"]
        got = {k: m[k] for k in ("temperature", "max_tokens", "min_tokens", "history_length")} | \
              {k: m[k] for k in B.SETTINGS}
        if got != {**{k: B.FIXED[k] for k in ("temperature", "max_tokens", "min_tokens", "history_length")}, **B.SETTINGS}:
            raise ValueError(f"no verdict: {r['unit']} {r['arm']} was played with {got}")
        if abs(m["block_length_diff"]) > MAX_LENGTH_DIFF:
            raise ValueError(f"no verdict: the text of {r['unit']} {r['arm']} has another length than planned")
        won = m["won_step"]
        if m["won"] != (won is not None) or not (won is None or 1 <= won <= m["steps"] <= B.SETTINGS["max_steps"]):
            raise ValueError(f"no verdict: {r['unit']} {r['arm']} contradicts itself about its win")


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
    """What `both` would win if each part helped the same way with and without the other, on three scales."""
    filler, rule, places = p["placebo"], p["type_rule"], p["places_only"]
    out = {"sum": rule + places - filler, "odds": None, "chances": None}
    if all(0 < x < 1 for x in (filler, rule, places)):
        logit = sum(s * math.log(x / (1 - x)) for s, x in ((1, rule), (1, places), (-1, filler)))
        out["odds"] = 1 / (1 + math.exp(-logit))
        out["chances"] = min(1.0, rule * places / filler)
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


def verdict(c: dict, p: dict) -> tuple:
    """(short name, sentence) of the plan, from the contrasts and the four shares at 20 steps."""
    if c["both - filler"]["ci"][0] <= 0:
        return "no help", "The two parts together are not shown to help this model, so there is nothing to add up."
    if expected(p)["sum"] > ROOM:
        return "no room", "The sum of the two parts is above 90% of the games: there is no room to see a surplus."
    lo, hi = c["surplus"]["ci"]
    if lo > 0:
        return "more", "Together the two parts win more games than the sum of what each part adds alone."
    if hi < 0:
        return "less", "Together the two parts win fewer games than the sum of what each part adds alone."
    if hi < SMALL:
        return "no large surplus", "A surplus of 8 points or more is excluded: the parts roughly add up, or overlap."
    return "open", "This run cannot tell: both no surplus and one of 8 points or more are possible."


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
    out["verdict"], out["sentence"] = verdict(first["contrasts"], first["won"])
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
        out += [f"  `both` expected from the sum {100 * e['sum']:.1f}%" + ("" if e["odds"] is None else
                f", from the odds {100 * e['odds']:.1f}%, from the chances {100 * e['chances']:.1f}%")]
        out += [f"  {k}: {with_ci(c)}" for k, c in w["contrasts"].items()]
        out += [f"  both - expected from the odds: {'not computed' if w['above_odds']['diff'] is None else with_ci(w['above_odds'])}"]
        out += [f"    {k} ({g['surplus']['games']} games): " + ", ".join(f"{names[a]} {100 * g['won'][a]:.0f}%" for a in ARMS)
                + f"; surplus {with_ci(g['surplus'])}" for k, g in w["groups"].items()] + [""]
    out += [f"VERDICT (20 steps): {o['verdict']}. {o['sentence']}", f"Surplus within 50 steps: {o['at_50']}.",
            f"Surplus on the odds scale, 20 steps: {o['odds_scale']}."]
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="rule, places, or both: the verdict of the plan")
    ap.add_argument("records")
    ap.add_argument("--json", help="also write the numbers to this file")
    a = ap.parse_args(argv)
    try:
        o = report(B.read(a.records))
    except (ValueError, KeyError, TypeError) as e:
        sys.exit(str(e))
    print(text(o))
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(o, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
