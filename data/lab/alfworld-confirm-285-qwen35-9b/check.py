"""Recompute the tables of this folder from per_episode.csv. Standard library only:

    python data/lab/alfworld-confirm-285-qwen35-9b/check.py

The rules are those of tools/alfworld_ladder/rule_v2/CONFIRM_PLAN.md: the unit is a game, its value the share of wins
over the three repeats; the four claims share a 5% error (98.75% each); the interval is the wider of two, games
independent and games grouped by room (the scene number). Checks and described comparisons use 95%."""
import csv
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import NormalDist

HERE = Path(__file__).resolve().parent
ARMS = ("none", "placebo", "random_same_type", "retrieved_task")
CLAIMS = (("matching examples beat no memory, 20 steps", "retrieved_task", "none", "solved"),
          ("matching examples beat filler, 20 steps", "retrieved_task", "placebo", "solved"),
          ("matching examples beat random examples of the same task type, 20 steps", "retrieved_task",
           "random_same_type", "solved"),
          ("matching examples beat no memory, whole game of 50 steps", "retrieved_task", "none", "won"))


def t_quantile(p, df):
    """Student t quantile, Cornish-Fisher expansion (as in confirm_analysis.py)."""
    z = NormalDist().inv_cdf(p)
    return (z + (z ** 3 + z) / (4 * df) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * df ** 2)
            + (3 * z ** 7 + 19 * z ** 5 + 17 * z ** 3 - 15 * z) / (384 * df ** 3))


def load():
    rows = list(csv.DictReader(open(HERE / "per_episode.csv", encoding="utf-8", newline="")))
    seen = Counter((r["task"], r["repeat"], r["arm"]) for r in rows)
    assert len(rows) == 3420 and max(seen.values()) == 1, "one row per game, repeat and condition"
    for r in rows:
        assert r["solved"] == "0" or (r["won"] == "1" and int(r["won_step"]) <= 20), r["task"]
    return rows


def table(rows, field, keep=lambda r: True):
    """game -> arm -> share of wins over the three repeats."""
    t = defaultdict(lambda: defaultdict(int))
    for r in rows:
        if keep(r):
            t[r["task"]][r["arm"]] += int(r[field])
    return {g: {a: v[a] / 3 for a in ARMS} for g, v in t.items()}


def contrast(tab, x, y, level, weights=None):
    d = {g: v[x] - v[y] for g, v in tab.items()}
    n = len(d)
    w = {g: (weights[g] if weights else 1 / n) for g in d}
    mean = sum(w[g] * d[g] for g in d)
    se1 = math.sqrt(n / (n - 1) * sum((w[g] * (d[g] - mean)) ** 2 for g in d))
    rooms = defaultdict(float)
    for g in d:
        rooms[g.split("/")[1].rsplit("-", 1)[1]] += w[g] * (d[g] - mean)
    k = len(rooms)
    se2 = math.sqrt(k / (k - 1) * sum(v * v for v in rooms.values()))
    p = 1 - (1 - level) / 2
    half = max(t_quantile(p, n - 1) * se1, t_quantile(p, k - 1) * se2)
    return mean, mean - half, mean + half, sum(v > 0 for v in d.values()), sum(v < 0 for v in d.values()), n


def show(name, c):
    mean, lo, hi, better, worse, n = c
    verdict = "confirmed" if lo > 0 else "contradicted" if hi < 0 else "not confirmed, open"
    print(f"{name}: n={n} {mean:+.4f} [{lo:+.4f}, {hi:+.4f}] better/worse {better}/{worse} -> {verdict}")


def main():
    rows = load()
    for field, label in (("solved", "20 steps"), ("won", "50 steps")):
        print(f"wins, {label}:", {a: sum(int(r[field]) for r in rows if r["arm"] == a) for a in ARMS})
    two = {r["task"] for r in rows if r["two_places"] == "1"}
    print(f"\nClaims (98.75% each). Games: {len({r['task'] for r in rows})}, two places: {len(two)}")
    for name, x, y, field in CLAIMS:
        tab = table(rows, field)
        show(name, contrast(tab, x, y, 0.9875))
    print("\nChecks (95%)")
    for name, x, y, field in CLAIMS:
        tab = table(rows, field)
        n = Counter(g.split("/")[1].split("-")[0] for g in tab)
        types = {g: 1 / (len(n) * n[g.split("/")[1].split("-")[0]]) for g in tab}
        show(name + "; every task type counts the same", contrast(tab, x, y, 0.95, types))
        show(name + "; without games whose object starts in two places",
             contrast({g: v for g, v in tab.items() if g not in two}, x, y, 0.95))
    print("\nWins without the object put down at the target counted as losses (98.75%)")
    for name, x, y, field in CLAIMS:
        fixed = [{**r, field: "1" if r[field] == "1" and r["put_down"] == "1" else "0"} for r in rows]
        show(name, contrast(table(fixed, field), x, y, 0.9875))
    print("wins without put_down:", Counter(r["arm"] for r in rows if r["won"] == "1" and r["put_down"] == "0"))


if __name__ == "__main__":
    main()
