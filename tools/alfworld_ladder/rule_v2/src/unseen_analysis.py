"""Analysis of the `valid_unseen` confirmation, fixed before the games are opened (../UNSEEN_PLAN.md). Standard library only.

    python unseen_analysis.py predict-from-train --out ../data/unseen_prediction.json      # how the prediction was made
    python unseen_analysis.py power                                                        # chances, from train results, about a minute
    python unseen_analysis.py report --records records.jsonl --card card.json [--stopped "<why>"] [--json out.json]
    python unseen_analysis.py prediction --records <4B records> <9B records> --cards <4B card> <9B card> \\
        [--stopped "<why>"] [--json out.json]

`report` is the report of confirm_analysis.py (unchanged: checks of card, records and replay) with this plan's claims.
"""
from __future__ import annotations

import argparse
import collections
import csv
import importlib.util
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name + "_for_unseen", os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


U, S = _load("unseen_agent"), _load("confirm_analysis")
ARMS = U.ARMS
HELP = ("none", "type_rule", "retrieved_task")             # from the smallest help to the largest
MODELS = {"qwen3-4b": "Qwen/Qwen3-4B-Instruct-2507-FP8", "qwen3.5-9b": "Qwen/Qwen3.5-9B"}
CLAIMS = S.CLAIMS + (("matching examples beat the task-type rule, 20 steps", "retrieved_task", "type_rule", 20),)
ALPHA = 0.05 / len(CLAIMS)
MARGIN = 0.10
MIN_GAMES = 120
DESCRIBED = tuple((x, y, lim) for lim in (20, 50) for x, y in (
    ("placebo", "none"), ("type_rule", "none"), ("type_rule", "placebo"), ("random_same_type", "none"),
    ("random_same_type", "type_rule"), ("retrieved_task", "placebo"), ("retrieved_task", "random_same_type"),
    ("retrieved_task", "type_rule")) if (x, y, lim) not in {c[1:] for c in CLAIMS})
TRAIN = {"qwen3-4b": ("rulev2-qwen3-4b-krapcys1-maker-b1-15/records.jsonl",
                      "rulev2-qwen3-4b-krapcys1-maker-seeds-1-2/records-s1.jsonl",
                      "rulev2-qwen3-4b-krapcys1-maker-seeds-1-2/records-s2.jsonl"),
         "qwen3.5-9b": ("rulev2-qwen35-9b-kangtegong-b1-15/records.jsonl",
                        "rulev2-qwen35-9b-kangtegong-seeds-1-2/records-s1.jsonl",
                        "rulev2-qwen35-9b-kangtegong-seeds-1-2/records-s2.jsonl")}
TRAIN_285 = {"qwen3-4b": "alfworld-confirm-285-qwen3-4b", "qwen3.5-9b": "alfworld-confirm-285-qwen35-9b"}


def split(unit: str) -> tuple:
    rep, task = unit.split("~", 1)
    if not (rep[:2] == "vu" and rep[2:] in ("1", "2", "3")):
        raise ValueError(f"not a unit of this run: {unit}")
    return int(rep[2:]), task


def family(task: str) -> str:
    return task.split("/")[1]


# confirm_analysis.py looks these up when it runs, in this private copy only. Its second interval groups games by the
# function `room`; here that is the goal and room, because 4 rooms are too few for an interval.
S.C, S.ARMS, S.CLAIMS, S.ALPHA, S.MIN_GAMES, S.DESCRIBED = U.C, ARMS, CLAIMS, ALPHA, MIN_GAMES, DESCRIBED
S.split, S.room, _analyse = split, family, S.analyse


def analyse(recs: list) -> dict:
    """The report of confirm_analysis.py, the lead in each room, and the second condition for a verdict: the mean lead
    keeps its sign when any one room is left out."""
    out = _analyse(recs)
    for part in ("claims", "checks", "described"):
        for c in out[part]:
            c["goals_and_rooms"] = c.pop("rooms", None)
    tabs = {lim: S.table(recs, lim, out["repeats_counted"]) for lim in (20, 50)}
    for c, (_, x, y, lim) in zip(out["claims"], CLAIMS):
        lead = {t: v[x] - v[y] for t, v in tabs[lim].items()}
        c["by_room"], c["without_room"] = {}, {}
        for r in sorted({U.room(t) for t in lead}):
            inside = [d for t, d in lead.items() if U.room(t) == r]
            rest = [d for t, d in lead.items() if U.room(t) != r]
            c["by_room"][r] = {"games": len(inside), "diff": round(sum(inside) / len(inside), 4)}
            c["without_room"][r] = round(sum(rest) / len(rest), 4) if rest else None
        if c["verdict"] in ("confirmed", "contradicted") and not all(d is not None and d * c["sign"] > 0 for d in c["without_room"].values()):
            c["verdict"] = "not confirmed, open: one room decides"
    for what, drop in list(left_out().items())[1:]:                # the first is already a check of confirm_analysis.py
        for name, x, y, lim in CLAIMS:
            c = S.contrast({t: v for t, v in tabs[lim].items() if t not in drop}, x, y, 0.05)
            c["goals_and_rooms"] = c.pop("rooms", None)
            out["checks"].append({"check": f"{name}; {what}", **c})
    return out


S.analyse = analyse


def unfinished_wins() -> set:
    """Bank walkthroughs that end in a win although the object never reached the target (a defect of some games)."""
    out = set()
    for b in U.V.read_jsonl(U.R.V6_BANK):
        obj, dest = U.V.S.target_and_dest(b["task"])
        put = sum(s["action"].startswith(f"move {obj} ") and f" to {dest} " in s["action"] for s in b["steps"])
        if b["type"] != "look_at_obj_in_light" and put < (2 if b["type"] == "pick_two_obj_and_place" else 1):
            out.add(b["task"])
    return out


def left_out() -> dict:
    """name -> games to leave out in the described checks"""
    bad = unfinished_wins()
    with open(U.TABLE, encoding="utf-8", newline="") as f:
        shown = {r["task"] for r in csv.DictReader(f) if {r["source_1"], r["source_2"]} & bad}
    two = {g["task"] for g in U.games() if g["two_places"]}
    return {"without games whose object starts in two places": two,
            "without games shown a walkthrough that won without the last move": shown,
            "without both": two | shown}


# --- the prediction ------------------------------------------------------------------------------------------------
def train_games() -> dict:
    """model -> game -> (arm, step limit) -> share of wins over seeds 0 to 2 of RULE-V2, from the published records."""
    out = {}
    for m, files in TRAIN.items():
        w = collections.defaultdict(lambda: collections.defaultdict(list))
        for f in files:
            for r in U.V.read_jsonl(os.path.join(REPO, "data", "contrib", f)):
                if r["arm"] in HELP + ("placebo",):
                    ws = r["metrics"]["won_step"]
                    for lim in (20, 50):
                        w[r["unit"].split("~", 1)[1]][r["arm"], lim].append(int(ws is not None and ws <= lim))
        if len(w) != 300 or any(len(x) != 3 for g in w.values() for x in g.values()):
            raise ValueError(f"{m}: not 300 games with three seeds")
        out[m] = {t: {k: sum(x) / 3 for k, x in g.items()} for t, g in w.items()}
    return out


def smallest_help(rate: dict) -> str:
    """The smallest help to which no larger help adds MARGIN or more. Rounded, so that exactly MARGIN counts."""
    for i, h in enumerate(HELP):
        if all(round(rate[k] - rate[h], 9) < MARGIN for k in HELP[i + 1:]):
            return h
    raise AssertionError


def rates(games: dict, pick=lambda v, arm: v[arm]) -> dict:
    """task type -> {games, arm: mean share of wins}"""
    by = collections.defaultdict(list)
    for t, v in games.items():
        by[U.task_type(t)].append(v)
    return {ty: {"games": len(vs), **{a: sum(pick(v, a) for v in vs) / len(vs) for a in HELP}}
            for ty, vs in sorted(by.items())}


def examples_needed(by_model: dict) -> list:
    """The task types where matching examples beat the rule by MARGIN or more in every model (`rates` of each model)."""
    types = set.intersection(*(set(r) for r in by_model.values()))
    return sorted(ty for ty in types if all(round(r[ty]["retrieved_task"] - r[ty]["type_rule"], 9) >= MARGIN
                                            for r in by_model.values()))


def rates_20(games: dict) -> dict:
    return rates(games, lambda v, a: v[a, 20])


def prediction_from_train() -> dict:
    by_model = {m: rates_20(games) for m, games in train_games().items()}
    return {"what": "which help is enough on ALFWorld valid_unseen, predicted from train results only, before the games "
                    "were opened",
            "source": {m: list(f) for m, f in TRAIN.items()}, "wins_within_steps": 20, "margin": MARGIN,
            "examples_needed": examples_needed(by_model),
            "examples_needed_rule": "task types where matching examples beat the task-type rule by the margin or more in "
                                    "both models",
            "help_order": list(HELP),
            "smallest_help_rule": "the smallest help to which no larger help adds the margin or more",
            "cells": {m: {ty: {"smallest_help": smallest_help(r), "train_games": r["games"],
                               "train_wins_20": {a: round(r[a], 4) for a in HELP}} for ty, r in rs.items()}
                      for m, rs in by_model.items()}}


def frozen() -> dict:
    U.check_prediction()
    with open(U.PREDICTION, encoding="utf-8") as f:
        return json.load(f)


def two_groups(lead: dict, needed: list, group=family) -> dict:
    """Mean lead in the needed types minus the mean lead in the others, with a 95% interval: the wider of two, games
    independent or grouped by `group`."""
    side = {t: U.task_type(t) in needed for t in lead}
    n = {k: sum(s is k for s in side.values()) for k in (True, False)}
    if min(n.values()) < 2:
        return {"n": len(lead), "diff": None, "ci": None, "sign": 0}
    mean = {k: sum(d for t, d in lead.items() if side[t] is k) / n[k] for k in n}
    half = 0.0
    for by in (lambda t: t, group):
        g = collections.defaultdict(float)
        for t, d in sorted(lead.items()):
            g[by(t)] += (1 if side[t] else -1) * (d - mean[side[t]]) / n[side[t]]
        q = len(g)
        half = max(half, S.t_quantile(0.975, q - 1) * math.sqrt(q / (q - 1) * sum(x * x for x in g.values())))
    diff = mean[True] - mean[False]
    return {"n": len(lead), "games_examples_needed": n[True], "lead_examples_needed": round(mean[True], 4),
            "lead_elsewhere": round(mean[False], 4), "diff": round(diff, 4),
            "ci": [round(diff - half, 4), round(diff + half, 4)],
            "sign": 1 if diff - half > 0 else -1 if diff + half < 0 else 0}


def mean_lead(tabs: dict) -> dict:
    """game -> lead of matching examples over the rule, averaged over the models, for games complete in all of them"""
    return {t: sum(tab[t]["retrieved_task"] - tab[t]["type_rule"] for tab in tabs.values()) / len(tabs)
            for t in set.intersection(*(set(tab) for tab in tabs.values()))}


def lead_difference(tabs: dict, needed: list) -> dict:
    """The one test of the prediction: the mean lead of matching examples over the rule in the task types where examples
    are predicted to be needed, minus the mean lead in the other types. A game enters once."""
    return two_groups(mean_lead(tabs), needed)


def verdict(test: dict, inside: dict, alone: dict) -> str:
    """Held or wrong only if the difference has the same sign inside the kitchens and for each model alone."""
    if test["n"] < MIN_GAMES or test["ci"] is None:
        return "too few games, no verdict"
    if not test["sign"]:
        return "open"
    if inside["diff"] is None or inside["diff"] * test["sign"] <= 0:
        return "open: not the same sign inside the kitchens"
    if not all(c["diff"] is not None and c["diff"] * test["sign"] > 0 for c in alone.values()):
        return "open: not the same sign for each model"
    return "the prediction holds" if test["sign"] > 0 else "the prediction is wrong"


def gains(tab: dict, needed: list) -> dict:
    """Described: the wins of both groups of task types, and the gain as a share of the room left above the rule."""
    out = {}
    for name, side in (("larger gain predicted", True), ("smaller gain predicted", False)):
        vs = [v for t, v in tab.items() if (U.task_type(t) in needed) is side]
        if not vs:                                                   # a run stopped early
            continue
        rule, ex = (sum(v[a] for v in vs) / len(vs) for a in ("type_rule", "retrieved_task"))
        out[name] = {"type_rule": round(rule, 4), "retrieved_task": round(ex, 4), "gain": round(ex - rule, 4),
                     "share_of_the_room_left": round((ex - rule) / (1 - rule), 4) if rule < 1 else None}
    return out


def prediction_report(tabs: dict, tabs_50: dict) -> dict:
    """tabs, tabs_50: model -> game -> arm -> share of wins within 20 and within 50 steps. Only games complete for both
    models enter."""
    plan = frozen()
    lab = {(m, ty): c["smallest_help"] for m, v in plan["cells"].items() for ty, c in v.items()}
    both = set.intersection(*(set(t) for t in tabs.values()))
    tabs = {m: {t: v for t, v in tab.items() if t in both} for m, tab in tabs.items()}
    test = lead_difference(tabs, plan["examples_needed"])
    tabs_50 = {m: {t: v for t, v in tab.items() if t in both} for m, tab in tabs_50.items()}
    lead = mean_lead(tabs)
    kitchens = {U.room(t) for t in lead if U.task_type(t) in plan["examples_needed"]}
    inside = two_groups({t: d for t, d in lead.items() if U.room(t) in kitchens}, plan["examples_needed"])
    alone = {m: lead_difference({m: tab}, plan["examples_needed"]) for m, tab in tabs.items()}
    test["verdict"] = verdict(test, inside, alone)
    out = {"test": test, "inside_the_rooms_of_the_needed_types": inside, "checks": {
        what: two_groups({t: d for t, d in lead.items() if t not in drop}, plan["examples_needed"])
        for what, drop in left_out().items()}, "each_model_alone": alone, "within_50_steps": {
            **lead_difference(tabs_50, plan["examples_needed"]), "each_model_alone": {
                m: lead_difference({m: tab}, plan["examples_needed"]) for m, tab in tabs_50.items()}},
        "gains": {f"{m}, {lim} steps": gains(tab, plan["examples_needed"])
                  for lim, x in ((20, tabs), (50, tabs_50)) for m, tab in x.items()}, "cells": [], "policy": {}}
    for m, tab in tabs.items():
        for ty, r in rates(tab).items():
            seen = smallest_help(r)
            out["cells"].append({"model": m, "type": ty, "games": r["games"], "predicted": lab[m, ty], "observed": seen,
                                 "same": seen == lab[m, ty], **{a: round(r[a], 4) for a in HELP}})
        chosen = {t: {"policy": v[lab[m, U.task_type(t)]], **v} for t, v in tab.items()}
        out["policy"][m] = {f"predicted help minus always {a}": S.contrast(chosen, "policy", a, 0.05) for a in HELP}
        for c in out["policy"][m].values():
            c["goals_and_rooms"] = c.pop("rooms", None)
    out["cells_same"] = sum(c["same"] for c in out["cells"])
    return out


# --- chances, from train results only --------------------------------------------------------------------------------
def room_correlation(lead: dict) -> float:
    """How alike two games of one room are in their lead, after the mean of each task type is taken out."""
    by, g = collections.defaultdict(list), collections.defaultdict(list)
    for t, d in lead.items():
        by[U.task_type(t)].append(d)
    mean = {ty: sum(v) / len(v) for ty, v in by.items()}
    for t, d in sorted(lead.items()):
        g[U.room(t)].append(d - mean[U.task_type(t)])
    pairs = sum(len(v) * (len(v) - 1) / 2 for v in g.values())
    same = sum((sum(v) ** 2 - sum(x * x for x in v)) / 2 for v in g.values()) / pairs
    return same / (sum(x * x for v in g.values() for x in v) / len(lead))


def train_leads() -> dict:
    """(model, claim) -> game -> lead. Claim 3 from the 285 games, the others from the 300; and claims 1, 2, 4 from the
    285 games under the name of the claim with ", 285 games"."""
    out, rv = {}, train_games()
    for m in TRAIN:
        w = collections.defaultdict(lambda: collections.defaultdict(list))
        with open(os.path.join(REPO, "data", "lab", TRAIN_285[m], "per_episode.csv"), encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                w[r["task"]][r["arm"], 20].append(int(r["solved"]))
                w[r["task"]][r["arm"], 50].append(int(r["won"]))
        for name, x, y, lim in CLAIMS:
            if y != "random_same_type":
                out[m, name] = {t: v[x, lim] - v[y, lim] for t, v in rv[m].items()}
            if y != "type_rule":
                key = name if y == "random_same_type" else name + ", 285 games"
                out[m, key] = {t: (sum(v[x, lim]) - sum(v[y, lim])) / 3 for t, v in w.items()}
    last = CLAIMS[4][0]
    out["both", last] = {t: sum(out[m, last][t] for m in TRAIN) / 2 for t in rv["qwen3-4b"]}
    return out


def power(runs: int = 1000, seed: int = 1) -> dict:
    """Games drawn with replacement from the train games of the same task type, as many as `valid_unseen` has, two to a
    goal and room (assumed). `keep`: the share of games that keep their measured lead; in the others it is 0. The random
    pairs were not played three times on lamp games, so those are drawn from all types there. `alike`: a shift shared by
    the two games of a goal and room (0.3) or by the games of a room (0.03, 0.10), with the mean and variance of each type unchanged;
    heating, cooling and two thirds of cleaning are put in one kitchen (assumed). `wrong`: verdicts when the true lead is 0."""
    rng, leads, out = random.Random(seed), train_leads(), {}
    put = {"pick_heat_then_place_in_recep": (0,), "pick_cool_then_place_in_recep": (0,), "look_at_obj_in_light": (1, 2),
           "pick_clean_then_place_in_recep": (0, 0, 3)}
    plan = [(ty, (ty, i // 2), put.get(ty, (0, 1, 2, 3))[i // 2 % len(put.get(ty, (0, 1, 2, 3)))])
            for ty, k in U.PUBLISHED.items() for i in range(k)]
    n, rooms = len(plan), [r for _, _, r in plan]
    crit, crit_pairs = (S.t_quantile(1 - ALPHA / 2, k - 1) for k in (n, len({f for _, f, _ in plan})))

    def draw(pools, keep=1.0, pair=0.0, room=0.0):
        mu = {ty: sum(v) / len(v) for ty, v in pools.items()}        # the shared part moves games around their type's mean
        sd = {ty: math.sqrt(sum((d - mu[ty]).real ** 2 for d in v) / len(v)) for ty, v in pools.items()}
        f = collections.defaultdict(lambda: rng.gauss(0, 1))
        g = [rng.gauss(0, 1) for _ in range(4)]
        a, b, c = math.sqrt(1 - pair - room), math.sqrt(pair), math.sqrt(room)
        return [mu[ty] + a * ((rng.choice(pools[ty]) if rng.random() < keep else 0.0) - mu[ty])
                + sd[ty] * (b * f[fam] + c * g[r]) for ty, fam, r in plan]

    def claim(ds, by_room=False):
        m = sum(ds) / n
        groups = collections.defaultdict(float)
        for d, (_, fam, r) in zip(ds, plan):
            groups[r if by_room else fam] += (d - m) / n
        q = len(groups)
        half = max(crit * math.sqrt(sum((d - m) ** 2 for d in ds) / (n - 1) / n),
                   (5.841 if by_room else crit_pairs) * math.sqrt(q / (q - 1) * sum(x * x for x in groups.values())))
        if abs(m) <= half or not all(sum(d for d, r in zip(ds, rooms) if r != k) * m > 0 for k in range(4)):
            return 0
        return 1 if m > 0 else -1

    def types(lead):
        by = collections.defaultdict(list)
        for t, d in lead.items():
            by[U.task_type(t)].append(d)
        by.setdefault("look_at_obj_in_light", list(lead.values()))
        return by

    def share(f):
        return sum(f() for _ in range(runs)) / runs
    for m in TRAIN:
        for name, *_ in CLAIMS:
            p = types(leads[m, name])
            zero = {ty: [s * d for d in v for s in (1, -1)] for ty, v in p.items()}
            out[m, name] = {**{f"keep {k:.0%}": share(lambda: claim(draw(p, k)) == 1) for k in (1, 0.75, 0.5)},
                            "pairs alike": share(lambda: claim(draw(p, pair=0.3)) == 1),
                            "interval by room": share(lambda: claim(draw(p), True) == 1),
                            **{f"wrong, rooms alike {x}": share(lambda: claim(draw(zero, room=x)) != 0)
                               for x in (0, 0.03, 0.10)}}
    last = CLAIMS[4][0]
    needed, both = prediction_from_train()["examples_needed"], leads["both", last]
    # one number for a game: the mean of its leads for the two models, and as imaginary part half of their difference
    p = types({t: complex(d, (leads["qwen3-4b", last][t] - leads["qwen3.5-9b", last][t]) / 2) for t, d in both.items()})
    zero = {ty: [d - sum(v) / len(v) for d in v] for ty, v in p.items()}
    names = [f"x/{ty}-{fam[1]}-{r}/{i}" for i, (ty, fam, r) in enumerate(plan)]
    kitchen = {t for t, r in zip(names, rooms) if r == 0}

    def test(**k):
        z = dict(zip(names, draw(**k)))
        out = two_groups({t: d.real for t, d in z.items()}, needed)
        if not out["sign"]:
            return 0
        inside = two_groups({t: d.real for t, d in z.items() if t in kitchen}, needed)
        alone = {s: two_groups({t: d.real + s * d.imag for t, d in z.items()}, needed) for s in (1, -1)}
        return {"the prediction holds": 1, "the prediction is wrong": -1}.get(verdict(out, inside, alone), 0)
    out["both", "the prediction holds"] = {
        **{f"keep {k:.0%}": share(lambda: test(pools=p, keep=k) == 1) for k in (1, 0.75, 0.5)},
        "pairs alike": share(lambda: test(pools=p, pair=0.3) == 1),
        **{f"wrong, rooms alike {x}": share(lambda: test(pools=zero, room=x) != 0) for x in (0, 0.03, 0.10)}}
    play, same, diffs = train_games(), 0, []
    for _ in range(400):                     # chosen on a random half of the train games, measured on the other half
        a, b = set(), set()
        for ty in U.PUBLISHED:
            mix = rng.sample(sorted(t for t in both if U.task_type(t) == ty), len(p[ty]))
            a.update(mix[::2])
            b.update(mix[1::2])
        half = examples_needed({m: rates_20({t: play[m][t] for t in a}) for m in TRAIN})
        same += set(needed) <= set(half)
        d = two_groups({t: both[t] for t in b}, half)["diff"]
        diffs += [] if d is None else [d]
    out["both", "types chosen on half of the train games, the difference on the other half"] = {
        "same types chosen, or more": same / 400, "mean difference": sum(diffs) / len(diffs),
        "with all 300 games": two_groups(both, needed)["diff"]}
    for (m, name), lead in leads.items():
        out[m, "correlation inside a room: " + name] = {"": room_correlation(lead)}
    return out


def checked(records: str, card_path: str, stopped: str | None) -> tuple:
    """(model, records, what is missing); an unfinished run needs the reason why it stopped."""
    with open(card_path, encoding="utf-8") as f:
        card = json.load(f)
    with open(records + ".card", encoding="utf-8") as f:
        if f.read().strip() != U.R.sha256(card_path):
            raise ValueError("the records belong to another card")
    recs = U.V.read_jsonl(records)
    S.check_records(recs, card, U.V.read_jsonl(records + ".replay.jsonl"))
    have, given_up = {U.V.key(r) for r in recs}, U.V.used_up(records)
    missing = {U.V.key(j) for j in U.jobs_for(U.C.units(), list(ARMS))} - have
    if missing - given_up and not stopped:
        raise ValueError(f"{len(missing - given_up)} jobs of {records} were neither played nor given up: finish the run or "
                         "give --stopped")
    return card["settings"]["model"], recs, {"given_up": len(missing & given_up), "never_finished": len(missing - given_up)}


def show(out: dict, path: str | None) -> int:
    text = json.dumps(out, indent=1)
    print(text)
    if path:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in ("report", "prediction"):
        try:
            U.check_fixed_files()
        except (ValueError, KeyError) as e:
            sys.exit(f"no report: {e}")
    if argv and argv[0] == "report":
        return S.main(argv)
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("predict-from-train")
    s.add_argument("--out", required=True)
    sub.add_parser("power")
    s = sub.add_parser("prediction")
    s.add_argument("--records", nargs=2, required=True)
    s.add_argument("--cards", nargs=2, required=True)
    s.add_argument("--stopped", help="why a run ended before every job was played or given up")
    s.add_argument("--json")
    a = ap.parse_args(argv)
    if a.cmd == "predict-from-train":
        return show(prediction_from_train(), a.out)
    if a.cmd == "power":
        for (m, name), r in power().items():
            print(f"{m}: {name}: " + ", ".join(f"{k} {v:.2f}".strip() for k, v in r.items()))
        return 0
    try:
        runs, short = [checked(r, c, a.stopped) for r, c in zip(a.records, a.cards)], {v: k for k, v in MODELS.items()}
        if {m for m, _, _ in runs} != set(short):
            raise ValueError(f"one run of each model is needed, not {sorted(m for m, _, _ in runs)}")
    except (ValueError, KeyError, OSError) as e:
        sys.exit(f"no report: {e}")
    planned, tabs, tabs_50, how = len(U.games()), {}, {}, {}
    for m, recs, missing in runs:
        k = S.full_repeats(recs, planned)
        tabs[short[m]], tabs_50[short[m]] = S.table(recs, 20, k), S.table(recs, 50, k)
        how[short[m]] = {"repeats_counted": k, **missing}
    return show({"stopped": a.stopped, "runs": how, **prediction_report(tabs, tabs_50)}, a.json)


if __name__ == "__main__":
    sys.exit(main())
