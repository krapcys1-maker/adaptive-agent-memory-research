"""Recompute the claims of this folder from per_episode.csv and compare them with report.json. Standard library only:

    python data/lab/alfworld-unseen-134-qwen35-9b/check.py

Rules of tools/alfworld_ladder/rule_v2/UNSEEN_PLAN.md: the unit is a game, its value the share of wins over the three
repeats; the five claims share a 5% error (99% each); the interval is the wider of two, games independent and games
grouped by goal and room (the folder name of the game; the 4 rooms are too few for an interval); a verdict also needs a
positive mean lead when any one room is left out. Wins, the five claims (difference, interval, verdict), the lead in each
room and without each room are compared with report.json; the program stops if any differs by more than 0.0002."""
import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import NormalDist

HERE = Path(__file__).resolve().parent
ARMS = ("none", "placebo", "type_rule", "random_same_type", "retrieved_task")
CLAIMS = (("matching examples beat no memory, 20 steps", "retrieved_task", "none", 20),
          ("matching examples beat filler, 20 steps", "retrieved_task", "placebo", 20),
          ("matching examples beat random examples of the same task type, 20 steps", "retrieved_task", "random_same_type", 20),
          ("matching examples beat no memory, whole game of 50 steps", "retrieved_task", "none", 50),
          ("matching examples beat the task-type rule, 20 steps", "retrieved_task", "type_rule", 20))
ALPHA = 0.05 / len(CLAIMS)
FIELD = {20: "solved", 50: "won"}


def fail(msg):
    raise SystemExit(f"check failed: {msg}")


def t_quantile(p, df):
    z = NormalDist().inv_cdf(p)
    return (z + (z ** 3 + z) / (4 * df) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * df ** 2)
            + (3 * z ** 7 + 19 * z ** 5 + 17 * z ** 3 - 15 * z) / (384 * df ** 3))


def load():
    rows = list(csv.DictReader(open(HERE / "per_episode.csv", encoding="utf-8")))
    if len(rows) != 2010:
        fail(f"{len(rows)} rows, 2010 expected")
    cell = defaultdict(int)
    for r in rows:
        cell[(r["task"], r["repeat"], r["arm"])] += 1
    if len(cell) != 2010 or set(cell.values()) != {1}:
        fail("not every game, repeat and arm exactly once")
    return rows


def tables(rows):
    out = {}
    for lim, col in FIELD.items():
        w = defaultdict(lambda: defaultdict(int))
        for r in rows:
            if r[col] == "1" and (lim == 20 or r["won"] == "1"):
                w[r["task"]][r["arm"]] += 1
        out[lim] = {t: {a: w[t][a] / 3 for a in ARMS} for t in sorted({r["task"] for r in rows})}
    return out


def family(t):
    return t.split("/")[1]


def room(t):
    return t.split("/")[1].split("-")[-1]


def contrast(tab, x, y):
    d = {t: v[x] - v[y] for t, v in tab.items()}
    n = len(d)
    mean = sum(d.values()) / n
    se1 = math.sqrt(n / (n - 1) * sum(((d[t] - mean) / n) ** 2 for t in d))
    g = defaultdict(float)
    for t in d:
        g[family(t)] += (d[t] - mean) / n
    k = len(g)
    se2 = math.sqrt(k / (k - 1) * sum(v * v for v in g.values()))
    half = max(t_quantile(1 - ALPHA / 2, n - 1) * se1, t_quantile(1 - ALPHA / 2, k - 1) * se2)
    sign = 1 if mean - half > 0 else -1 if mean + half < 0 else 0
    rooms = sorted({room(t) for t in d})
    by_room = {r: sum(d[t] for t in d if room(t) == r) / sum(1 for t in d if room(t) == r) for r in rooms}
    without = {r: sum(d[t] for t in d if room(t) != r) / sum(1 for t in d if room(t) != r) for r in rooms}
    verdict = {1: "confirmed", -1: "contradicted", 0: "not confirmed, open"}[sign]
    if sign and not all(v * sign > 0 for v in without.values()):
        verdict = "not confirmed, open: one room decides"
    return mean, [mean - half, mean + half], verdict, by_room, without


def main():
    rows, rep = load(), json.load(open(HERE / "report.json", encoding="utf-8"))
    tabs = tables(rows)
    wins = {f"{lim} steps": {a: sum(round(v[a] * 3) for v in tabs[lim].values()) for a in ARMS} for lim in FIELD}
    if wins != rep["wins"]:
        fail(f"wins {wins} != {rep['wins']}")
    for (name, x, y, lim), c in zip(CLAIMS, rep["claims"]):
        mean, ci, verdict, by_room, without = contrast(tabs[lim], x, y)
        if c["claim"] != name or verdict != c["verdict"]:
            fail(f"{name}: verdict {verdict} != {c['verdict']}")
        for a, b in [(mean, c["diff"]), (ci[0], c["ci"][0]), (ci[1], c["ci"][1])] + \
                    [(by_room[r], c["by_room"][r]["diff"]) for r in by_room] + [(without[r], c["without_room"][r]) for r in without]:
            if abs(a - b) > 0.0002:
                fail(f"{name}: {a:.4f} != {b}")
        print(f"ok  {name}: {mean:+.4f} [{ci[0]:+.4f}, {ci[1]:+.4f}] {verdict}")
    print("all wins, claims, rooms and leave-one-room-out values agree with report.json")


if __name__ == "__main__":
    main()
