"""Analysis of the confirmation on unused games, fixed before the run (../CONFIRM_PLAN.md). Standard library only.

    python confirm_analysis.py report --records records.jsonl --replay records.jsonl.replay.jsonl --repeats 3 [--json out.json]
    python confirm_analysis.py power

The unit is a game. With repeats, a game's value is its share of wins. Only games with all four arms in all planned
repeats count; `report` refuses fewer than all games unless `--stopped "<reason>"` is given.
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import os
import random
import re
import sys
from statistics import NormalDist

HERE = os.path.dirname(os.path.abspath(__file__))
GAMES = os.path.join(os.path.dirname(HERE), "data", "confirm_games.json")
ARMS = ("none", "placebo", "random_same_type", "retrieved_task")
# (name, first arm, second arm, step limit): the four claims, tested together
CLAIMS = (("matching examples beat no memory, 20 steps", "retrieved_task", "none", 20),
          ("matching examples beat filler, 20 steps", "retrieved_task", "placebo", 20),
          ("matching examples beat random examples of the same task type, 20 steps", "retrieved_task",
           "random_same_type", 20),
          ("matching examples beat no memory, whole game of 50 steps", "retrieved_task", "none", 50))
ALPHA = 0.05 / len(CLAIMS)
MIN_GAMES = 150


def t_quantile(p: float, df: int) -> float:
    """Student t quantile by Cornish-Fisher expansion; exact to about 0.001 for df >= 10."""
    z = NormalDist().inv_cdf(p)
    return (z + (z ** 3 + z) / (4 * df) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * df ** 2)
            + (3 * z ** 7 + 19 * z ** 5 + 17 * z ** 3 - 15 * z) / (384 * df ** 3))


def split(unit: str) -> tuple:
    m = re.fullmatch(r"cf(\d)~(.+)", unit)
    if not m:
        raise ValueError(f"not a unit of this run: {unit}")
    return int(m[1]), m[2]


def task_type(task: str) -> str:
    return task.split("/")[1].split("-")[0]


def room(task: str) -> str:
    return task.split("/")[1].rsplit("-", 1)[1]


def table(recs: list, limit: int, games: set, repeats: int) -> dict:
    """game -> arm -> share of wins within `limit` steps, complete games only."""
    w = collections.defaultdict(lambda: collections.defaultdict(dict))
    for r in recs:
        rep, task = split(r["unit"])
        if task not in games or r["arm"] not in ARMS or not 1 <= rep <= repeats:
            raise ValueError(f"unexpected record {r['unit']} {r['arm']}")
        if rep in w[task][r["arm"]]:
            raise ValueError(f"two records for {r['unit']} {r['arm']}")
        ws = r["metrics"]["won_step"]
        w[task][r["arm"]][rep] = int(ws is not None and ws <= limit)
    return {t: {a: sum(v[a].values()) / repeats for a in ARMS} for t, v in w.items()
            if all(len(v[a]) == repeats for a in ARMS)}


def contrast(tab: dict, x: str, y: str, alpha: float, weights: dict | None = None) -> dict:
    """Mean paired difference. The interval is the wider of two: games independent, and games grouped by room (CR1,
    t with rooms - 1 degrees of freedom)."""
    d = {t: v[x] - v[y] for t, v in tab.items()}
    n = len(d)
    if n < 2:
        return {"n": n, "diff": None, "ci": None}
    wt = {t: (weights[t] if weights else 1 / n) for t in d}
    mean = sum(wt[t] * d[t] for t in d)
    se1 = math.sqrt(n / (n - 1) * sum((wt[t] * (d[t] - mean)) ** 2 for t in d))
    g = collections.defaultdict(float)
    for t in d:
        g[room(t)] += wt[t] * (d[t] - mean)
    k = len(g)
    se2 = math.sqrt(k / (k - 1) * sum(v * v for v in g.values())) if k > 1 else float("inf")
    half = max(t_quantile(1 - alpha / 2, n - 1) * se1, t_quantile(1 - alpha / 2, max(k - 1, 1)) * se2)
    return {"n": n, "rooms": k, "diff": round(mean, 4), "ci": [round(mean - half, 4), round(mean + half, 4)],
            "better": sum(v > 0 for v in d.values()), "worse": sum(v < 0 for v in d.values())}


def verdict(c: dict) -> str:
    if c["ci"] is None or c["n"] < MIN_GAMES:
        return "too few games, no verdict"
    lo, hi = c["ci"]
    return "confirmed" if lo > 0 else "contradicted" if hi < 0 else "not confirmed, open"


def type_weights(tab: dict) -> dict:
    """Every task type counts the same."""
    n = collections.Counter(task_type(t) for t in tab)
    return {t: 1 / (len(n) * n[task_type(t)]) for t in tab}


def analyse(recs: list, meta: list, repeats: int) -> dict:
    games = {g["task"] for g in meta}
    tabs = {lim: table(recs, lim, games, repeats) for lim in (20, 50)}
    two = {g["task"] for g in meta if g["two_places"]}
    out = {"games": len(tabs[20]), "planned_games": len(games), "repeats": repeats,
           "wins": {lim: {a: round(sum(v[a] for v in tab.values()) * repeats) for a in ARMS}
                    for lim, tab in tabs.items()}, "claims": [], "checks": []}
    for name, x, y, lim in CLAIMS:
        c = contrast(tabs[lim], x, y, ALPHA)
        out["claims"].append({"claim": name, **c, "verdict": verdict(c)})
        out["checks"] += [
            {"check": name + "; every task type counts the same",
             **contrast(tabs[lim], x, y, 0.05, type_weights(tabs[lim]))},
            {"check": name + "; without games whose object starts in two places",
             **contrast({t: v for t, v in tabs[lim].items() if t not in two}, x, y, 0.05)}]
    for x, y, lim in (("placebo", "none", 20), ("random_same_type", "none", 20), ("random_same_type", "placebo", 20),
                      ("retrieved_task", "placebo", 50), ("retrieved_task", "random_same_type", 50),
                      ("random_same_type", "none", 50), ("placebo", "none", 50)):
        out["checks"].append({"check": f"{x} - {y}, {lim} steps", **contrast(tabs[lim], x, y, 0.05)})
    out["by_type"] = {ty: {a: round(sum(v[a] for t, v in tabs[20].items() if task_type(t) == ty) * repeats)
                           for a in ARMS} | {"games": sum(task_type(t) == ty for t in tabs[20])}
                      for ty in sorted({task_type(t) for t in tabs[20]})}
    return out


def power(n: int = 285, repeats: int = 3, runs: int = 2000, seed: int = 1) -> list:
    """Share of simulated runs in which a claim is confirmed. Games differ in difficulty (a normal shift on the logit
    scale, sd 2), rooms are ignored, the base arm wins 25%."""
    rng, out = random.Random(seed), []
    f = lambda x: 1 / (1 + math.exp(-x))
    base = [rng.gauss(0, 2) for _ in range(4000)]

    def shift(target):
        lo, hi = -8.0, 8.0
        for _ in range(40):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if sum(f(b + mid) for b in base) / len(base) < target else (lo, mid)
        return lo
    z = t_quantile(1 - ALPHA / 2, 60)
    for diff in (0.0, 0.05, 0.08, 0.10, 0.12, 0.15, 0.20):
        a, b, hit = shift(0.25), shift(0.25 + diff), 0
        for _ in range(runs):
            d = []
            for _ in range(n):
                h = rng.gauss(0, 2)
                d.append(sum((rng.random() < f(h + b)) - (rng.random() < f(h + a)) for _ in range(repeats)) / repeats)
            m = sum(d) / n
            hit += m - z * math.sqrt(sum((v - m) ** 2 for v in d) / (n - 1) / n) > 0
        out.append((diff, hit / runs))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("report")
    s.add_argument("--records", required=True)
    s.add_argument("--replay", required=True, help="the file written by `confirm_agent.py replay`")
    s.add_argument("--repeats", type=int, required=True)
    s.add_argument("--stopped", help="why the run ended early")
    s.add_argument("--json")
    sub.add_parser("power")
    a = ap.parse_args(argv)
    if a.cmd == "power":
        for rep in (1, 3):
            print(rep, "repeat(s):", ", ".join(f"{d:+.2f}: {p:.2f}" for d, p in power(repeats=rep)))
        return 0
    read = lambda p: [json.loads(x) for x in open(p, encoding="utf-8") if x.strip()]
    recs, rep = read(a.records), {(x["unit"], x["arm"]): x["ok"] for x in read(a.replay)}
    bad = [r["unit"] for r in recs if rep.get((r["unit"], r["arm"])) is not True]
    if bad:
        sys.exit(f"{len(bad)} episodes did not replay to the same result, for example {bad[0]}")
    meta = json.load(open(GAMES, encoding="utf-8"))
    out = analyse(recs, meta, a.repeats)
    if out["games"] < out["planned_games"] and not a.stopped:
        sys.exit(f"only {out['games']} of {out['planned_games']} games are complete; finish the run or give --stopped")
    out["stopped"] = a.stopped
    text = json.dumps(out, indent=1)
    print(text)
    if a.json:
        open(a.json, "w", encoding="utf-8", newline="\n").write(text + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
