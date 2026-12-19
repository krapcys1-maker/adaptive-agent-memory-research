"""Analysis of the `valid_unseen` confirmation, fixed before the games are opened (../UNSEEN_PLAN.md). Standard library only.

    python unseen_analysis.py predict-from-train --out ../data/unseen_prediction.json      # how the prediction was made
    python unseen_analysis.py power                                                        # chances, from train results
    python unseen_analysis.py report --records records.jsonl --card card.json [--stopped "<why>"] [--json out.json]
    python unseen_analysis.py prediction --records <4B records> <9B records> --cards <4B card> <9B card> [--json out.json]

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
        if c["sign"] and not all(d is not None and d * c["sign"] > 0 for d in c["without_room"].values()):
            c["verdict"] = "not confirmed, open: one room decides"
    return out


S.analyse = analyse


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


def lead_difference(tabs: dict, needed: list) -> dict:
    """The one test of the prediction: the mean lead of matching examples over the rule in the task types where examples
    are predicted to be needed, minus the mean lead in the other types. A game enters once, its lead averaged over the
    models. The 95% interval is the wider of two: games independent, or grouped by goal and room."""
    lead = {t: sum(tab[t]["retrieved_task"] - tab[t]["type_rule"] for tab in tabs.values()) / len(tabs)
            for t in set.intersection(*(set(tab) for tab in tabs.values()))}
    side = {t: U.task_type(t) in needed for t in lead}
    n = {k: sum(s is k for s in side.values()) for k in (True, False)}
    if min(n.values()) < 2:
        return {"n": len(lead), "diff": None, "ci": None, "sign": 0}
    mean = {k: sum(d for t, d in lead.items() if side[t] is k) / n[k] for k in n}
    half = 0.0
    for group in (lambda t: t, family):
        g = collections.defaultdict(float)
        for t, d in sorted(lead.items()):
            g[group(t)] += (1 if side[t] else -1) * (d - mean[side[t]]) / n[side[t]]
        q = len(g)
        half = max(half, S.t_quantile(0.975, q - 1) * math.sqrt(q / (q - 1) * sum(x * x for x in g.values())))
    diff = mean[True] - mean[False]
    return {"n": len(lead), "games_examples_needed": n[True], "lead_examples_needed": round(mean[True], 4),
            "lead_elsewhere": round(mean[False], 4), "diff": round(diff, 4),
            "ci": [round(diff - half, 4), round(diff + half, 4)],
            "sign": 1 if diff - half > 0 else -1 if diff + half < 0 else 0}


def prediction_report(tabs: dict) -> dict:
    """tabs: model -> game -> arm -> share of wins within 20 steps. Only games complete for both models enter."""
    plan = frozen()
    lab = {(m, ty): c["smallest_help"] for m, v in plan["cells"].items() for ty, c in v.items()}
    both = set.intersection(*(set(t) for t in tabs.values()))
    tabs = {m: {t: v for t, v in tab.items() if t in both} for m, tab in tabs.items()}
    test = lead_difference(tabs, plan["examples_needed"])
    test["verdict"] = ("too few games, no verdict" if test["n"] < MIN_GAMES or test["ci"] is None else
                       {1: "the prediction holds", -1: "the prediction is wrong", 0: "open"}[test["sign"]])
    out = {"test": test, "each_model_alone": {m: lead_difference({m: tab}, plan["examples_needed"])
                                              for m, tab in tabs.items()}, "cells": [], "policy": {}}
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
def power(runs: int = 1000, seed: int = 1) -> dict:
    """Games drawn with replacement from the train games of the same task type, as many as `valid_unseen` has. `keep`:
    the share of games that keep their measured lead; in the others it is set to 0. The random pairs were not played
    three times on lamp games, so those are drawn from all types there. A verdict needs both conditions of the plan, the
    interval and the same sign without any one room. `same room`: a shift shared by the games of a
    room, of 3% of the variance; heating, cooling and two thirds of cleaning are put in one kitchen (assumed)."""
    rng, rv, out = random.Random(seed), train_games(), {}
    kinds = [ty for ty, n in U.PUBLISHED.items() for _ in range(n)]
    put = {"pick_heat_then_place_in_recep": (0,), "pick_cool_then_place_in_recep": (0,), "look_at_obj_in_light": (1, 2),
           "pick_clean_then_place_in_recep": (0, 0, 3)}
    rooms = [put.get(ty, (0, 1, 2, 3))[i % len(put.get(ty, (0, 1, 2, 3)))] for i, ty in enumerate(kinds)]
    n, crit = len(kinds), S.t_quantile(1 - ALPHA / 2, len(kinds) - 1)

    def share(pools, keep, icc=0.0, null=False):
        """(confirmed, wrong verdicts when the true lead is 0)"""
        flat = [d for p in pools.values() for d in p]
        mu = sum(flat) / len(flat)
        sd = math.sqrt(icc / (1 - icc) * sum((d - mu) ** 2 for d in flat) / len(flat))
        hit = 0
        for _ in range(runs):
            shift = [rng.gauss(0, sd) for _ in range(4)] if sd else [0] * 4
            ds = [(rng.choice(pools[ty]) if rng.random() < keep else 0.0) * (rng.choice((1, -1)) if null else 1) + shift[r]
                  for ty, r in zip(kinds, rooms)]
            m = sum(ds) / n
            left = [sum(d for d, r in zip(ds, rooms) if r != out_) for out_ in range(4)]
            h = crit * math.sqrt(sum((d - m) ** 2 for d in ds) / (n - 1) / n)
            hit += abs(m) > h and (null or m > 0) and all(x * m > 0 for x in left)
        return hit / runs
    for m in TRAIN:
        rand = collections.defaultdict(lambda: collections.defaultdict(list))
        with open(os.path.join(REPO, "data", "lab", TRAIN_285[m], "per_episode.csv"), encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                rand[r["task"]][r["arm"]].append(int(r["solved"]))
        for name, x, y, lim in CLAIMS:
            by = collections.defaultdict(list)
            if y == "random_same_type":
                for t, v in rand.items():
                    by[U.task_type(t)].append((sum(v[x]) - sum(v[y])) / 3)
                by["look_at_obj_in_light"] = [d for p in list(by.values()) for d in p]
            else:
                for t, v in rv[m].items():
                    by[U.task_type(t)].append(v[x, lim] - v[y, lim])
            out[m, name] = {"keep 100%": share(by, 1), "keep 75%": share(by, 0.75), "keep 50%": share(by, 0.5),
                            "same room": share(by, 1, 0.03), "false, no room effect": share(by, 1, null=True),
                            "false, same room": share(by, 1, 0.03, True)}
    needed, games = prediction_from_train()["examples_needed"], collections.defaultdict(list)
    for t in rv["qwen3-4b"]:
        games[U.task_type(t)].append(t)
    play = {m: {t: {a: v[a, 20] for a in HELP} for t, v in g.items()} for m, g in rv.items()}
    row = {}
    for keep in (1, 0.75, 0.5):
        hit = 0
        for _ in range(runs):
            tabs = {m: {} for m in TRAIN}
            for i, ty in enumerate(kinds):
                t, kept = rng.choice(games[ty]), rng.random() < keep
                for m in TRAIN:
                    tabs[m][f"x/{ty}-{i}/x"] = play[m][t] if kept else dict.fromkeys(HELP, 0.0)
            hit += lead_difference(tabs, needed)["sign"] == 1
        row[f"keep {keep:.0%}"] = hit / runs
    out["both", "the prediction holds"] = row
    same, diffs = 0, []
    for _ in range(400):                     # chosen on a random half of the train games, measured on the other half
        a, b = set(), set()
        for ts in games.values():
            mix = rng.sample(ts, len(ts))
            a.update(mix[::2])
            b.update(mix[1::2])
        half = examples_needed({m: rates_20({t: rv[m][t] for t in a}) for m in TRAIN})
        same += set(needed) <= set(half)
        d = lead_difference({m: {t: play[m][t] for t in b} for m in TRAIN}, half)["diff"]
        diffs += [] if d is None else [d]
    out["both", "the types chosen on half of the train games, the difference on the other half"] = {
        "same types chosen, or more": same / 400, "mean difference": sum(diffs) / len(diffs),
        "with all 300 games": lead_difference(play, needed)["diff"]}
    return out


def checked(records: str, card_path: str) -> tuple:
    with open(card_path, encoding="utf-8") as f:
        card = json.load(f)
    with open(records + ".card", encoding="utf-8") as f:
        if f.read().strip() != U.R.sha256(card_path):
            raise ValueError("the records belong to another card")
    recs = U.V.read_jsonl(records)
    S.check_records(recs, card, U.V.read_jsonl(records + ".replay.jsonl"))
    return card["settings"]["model"], recs


def show(out: dict, path: str | None) -> int:
    text = json.dumps(out, indent=1)
    print(text)
    if path:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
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
    s.add_argument("--json")
    a = ap.parse_args(argv)
    if a.cmd == "predict-from-train":
        return 0 if show(prediction_from_train(), a.out) == 0 else 1
    if a.cmd == "power":
        for (m, name), r in power().items():
            print(f"{m}: {name}: " + ", ".join(f"{k} {v:.2f}" for k, v in r.items()))
        return 0
    try:
        runs, short = dict(checked(r, c) for r, c in zip(a.records, a.cards)), {v: k for k, v in MODELS.items()}
        if set(runs) != set(short):
            raise ValueError(f"one run of each model is needed, not {sorted(runs)}")
    except (ValueError, KeyError, OSError) as e:
        sys.exit(f"no report: {e}")
    planned = len(U.games())
    return show(prediction_report({short[m]: S.table(recs, 20, S.full_repeats(recs, planned))
                                   for m, recs in runs.items()}), a.json)


if __name__ == "__main__":
    sys.exit(main())
