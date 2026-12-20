#!/usr/bin/env python3
"""The simulated chances of UNSEEN_PLAN.md once more, written before any result. Three differences from `unseen_analysis.py power`, whose
file is frozen: a game that loses its lead keeps its spread (there it became exactly 0, so the results looked too certain); the 134 games are
in their real rooms and goal-and-room groups; and the difficulties are also put together. It reads no result of a `valid_unseen` game.

    python unseen_chances.py          # CPU, standard library, about a minute
"""
import collections
import csv
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unseen_analysis as A  # noqa: E402

S, U = A.S, A.U
SEED = 1
CASES = (("keeps 100%", {}), ("75%, as printed in the plan", {"keep": .75, "flat": True}), ("75%", {"keep": .75}), ("50%", {"keep": .5}),
         ("groups alike 0.3", {"pair": .3}), ("75%, groups 0.3, rooms 0.03", {"keep": .75, "pair": .3, "room": .03}))
NO_EFFECT = (("groups alike 0.3", {"pair": .3}), ("groups 0.3, rooms 0.03", {"pair": .3, "room": .03}))


def opened_games() -> list:
    with open(U.TABLE, encoding="utf-8", newline="") as f:
        return sorted({r["task"] for r in csv.DictReader(f)})


def by_type(lead: dict) -> dict:
    out = collections.defaultdict(list)
    for t, d in lead.items():
        out[U.task_type(t)].append(d)
    out.setdefault("look_at_obj_in_light", list(lead.values()))     # claim 3: the 285 games have no lamp games
    return out


def draw(rng, games: list, pools: dict, keep=1.0, pair=0.0, room=0.0, flat=False) -> dict:
    """game -> a lead drawn from the train games of its type. `flat`: a game without its lead is exactly 0, as in the plan."""
    mu = {k: sum(v) / len(v) for k, v in pools.items()}
    sd = {k: math.sqrt(sum(abs(d - mu[k]) ** 2 for d in v) / len(v)) for k, v in pools.items()}
    shift = collections.defaultdict(lambda: rng.gauss(0, 1))
    out = {}
    for t in games:
        ty = U.task_type(t)
        x = rng.choice(pools[ty])
        if rng.random() >= keep:
            x = 0.0 if flat else x - mu[ty]
        out[t] = (mu[ty] + math.sqrt(1 - pair - room) * (x - mu[ty])
                  + sd[ty] * (math.sqrt(pair) * shift[A.family(t)] + math.sqrt(room) * shift["room", U.room(t)]))
    return out


def claim(ds: dict, crit: float, crit_groups: float) -> int:
    """The rule for one claim: 1 confirmed, -1 contradicted, 0 open."""
    n, m = len(ds), sum(ds.values()) / len(ds)
    groups, rooms = collections.defaultdict(float), collections.defaultdict(float)
    for t, d in ds.items():
        groups[A.family(t)] += (d - m) / n
        rooms[U.room(t)] += d
    q = len(groups)
    half = max(crit * math.sqrt(sum((d - m) ** 2 for d in ds.values()) / (n - 1) / n),
               crit_groups * math.sqrt(q / (q - 1) * sum(x * x for x in groups.values())))
    if abs(m) <= half or any((m * n - x) * m <= 0 for x in rooms.values()):
        return 0
    return 1 if m > 0 else -1


def prediction(ds: dict, needed: list) -> int:
    """The rule for the prediction. A lead is complex: the mean of both models and half of their difference."""
    out = A.two_groups({t: d.real for t, d in ds.items()}, needed)
    if not out["sign"]:
        return 0
    rooms = {U.room(t) for t in ds if U.task_type(t) in needed}
    inside = A.two_groups({t: d.real for t, d in ds.items() if U.room(t) in rooms}, needed)
    alone = {s: A.two_groups({t: d.real + s * d.imag for t, d in ds.items()}, needed) for s in (1, -1)}
    return {"the prediction holds": 1, "the prediction is wrong": -1}.get(A.verdict(out, inside, alone), 0)


def main(runs: int = 500) -> int:
    rng, leads, games = random.Random(SEED), A.train_leads(), opened_games()
    crit, crit_groups = (S.t_quantile(1 - A.ALPHA / 2, k - 1) for k in (len(games), len({A.family(t) for t in games})))
    last, needed = A.CLAIMS[4][0], A.prediction_from_train()["examples_needed"]

    def line(name, judge, pools, none):
        hit = [sum(judge(draw(rng, games, pools, **k)) == 1 for _ in range(runs)) / runs for _, k in CASES]
        wrong = [sum(judge(draw(rng, games, none, **k)) != 0 for _ in range(runs)) / runs for _, k in NO_EFFECT]
        print(f"{name} | " + " | ".join(f"{x:.2f}" for x in hit) + " | " + " | ".join(f"{x:.3f}" for x in wrong), flush=True)
    print("chance to confirm: " + " | ".join(k for k, _ in CASES) + " || any verdict without a true lead: "
          + " | ".join(k for k, _ in NO_EFFECT))
    for m in A.TRAIN:
        for i, (name, *_) in enumerate(A.CLAIMS, 1):
            pools = by_type(leads[m, name])
            line(f"{m}, claim {i}", lambda ds: claim(ds, crit, crit_groups), pools,
                 {k: [s * d for d in v for s in (1, -1)] for k, v in pools.items()})
    pools = by_type({t: complex(d, (leads["qwen3-4b", last][t] - leads["qwen3.5-9b", last][t]) / 2)
                     for t, d in leads["both", last].items()})
    line("the prediction", lambda ds: prediction(ds, needed), pools,
         {k: [d - sum(v) / len(v) for d in v] for k, v in pools.items()})
    return 0


if __name__ == "__main__":
    sys.exit(main())
