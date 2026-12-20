"""Recompute the tables of this folder from per_episode.csv and compare them with report.json. Standard library only:

    python data/lab/alfworld-confirm-285-qwen35-9b/check.py

The rules are those of tools/alfworld_ladder/rule_v2/CONFIRM_PLAN.md: the unit is a game, its value the share of wins
over the three repeats; the four claims share a 5% error (98.75% each) and only they get a verdict; the interval is the
wider of two, games independent and games grouped by room (the scene number). Checks and described comparisons are
95% and show only estimate, interval and direction."""
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import NormalDist

HERE = Path(__file__).resolve().parent
ARMS = ("none", "placebo", "random_same_type", "retrieved_task")
CLAIMS = (("matching examples beat no memory, 20 steps", "retrieved_task", "none", 20),
          ("matching examples beat filler, 20 steps", "retrieved_task", "placebo", 20),
          ("matching examples beat random examples of the same task type, 20 steps", "retrieved_task",
           "random_same_type", 20),
          ("matching examples beat no memory, whole game of 50 steps", "retrieved_task", "none", 50))
DESCRIBED = tuple((x, y, lim) for lim in (20, 50) for x, y in (
    ("placebo", "none"), ("random_same_type", "none"), ("random_same_type", "placebo"), ("retrieved_task", "placebo"),
    ("retrieved_task", "random_same_type")) if (x, y, lim) not in {c[1:] for c in CLAIMS})
FIELD = {20: "solved", 50: "won"}


def fail(msg):
    raise SystemExit(f"check failed: {msg}")


def t_quantile(p, df):
    """Student t quantile, Cornish-Fisher expansion (as in confirm_analysis.py)."""
    z = NormalDist().inv_cdf(p)
    return (z + (z ** 3 + z) / (4 * df) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * df ** 2)
            + (3 * z ** 7 + 19 * z ** 5 + 17 * z ** 3 - 15 * z) / (384 * df ** 3))


def load():
    rows = list(csv.DictReader(open(HERE / "per_episode.csv", encoding="utf-8", newline="")))
    games = {r["task"] for r in rows}
    want = {(g, rep, a) for g in games for rep in ("1", "2", "3") for a in ARMS}
    have = Counter((r["task"], r["repeat"], r["arm"]) for r in rows)
    if len(games) != 285 or set(have) != want or max(have.values()) != 1:
        fail("every one of 285 games x 3 repeats x 4 conditions must appear exactly once")
    for r in rows:
        ws = int(r["won_step"]) if r["won_step"] else None
        if r["won"] != str(int(ws is not None)) or r["solved"] != str(int(ws is not None and ws <= 20)):
            fail(f"won / solved do not follow won_step: {r['task']} {r['repeat']} {r['arm']}")
        if ws is not None and not 1 <= ws <= 50:
            fail(f"won_step out of range: {r['task']}")
    return rows


def table(rows, lim):
    """game -> arm -> share of wins within `lim` steps over the three repeats."""
    t = defaultdict(lambda: defaultdict(int))
    for r in rows:
        t[r["task"]][r["arm"]] += int(r[FIELD[lim]])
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
    return {"n": n, "diff": mean, "ci": [mean - half, mean + half],
            "better": sum(v > 0 for v in d.values()), "worse": sum(v < 0 for v in d.values())}


def line(name, c, verdict=False):
    lo, hi = c["ci"]
    side = "confirmed" if lo > 0 else "contradicted" if hi < 0 else "not confirmed, open"
    tail = f"-> {side}" if verdict else "(positive)" if lo > 0 else "(negative)" if hi < 0 else "(open)"
    print(f"  {name}: n={c['n']} {c['diff']:+.4f} [{lo:+.4f}, {hi:+.4f}] better/worse {c['better']}/{c['worse']} {tail}")


def same(ours, theirs, what):
    if ours["n"] != theirs["n"] or abs(ours["diff"] - theirs["diff"]) > 5e-5 or \
            any(abs(a - b) > 5e-5 for a, b in zip(ours["ci"], theirs["ci"])) or \
            (ours["better"], ours["worse"]) != (theirs["better"], theirs["worse"]):
        fail(f"{what} differs from report.json")


def task_type(g):
    return g.split("/")[1].split("-")[0]


def main():
    rows = load()
    rep = json.load(open(HERE / "report.json", encoding="utf-8"))
    tabs = {lim: table(rows, lim) for lim in (20, 50)}
    for lim in (20, 50):
        wins = {a: sum(int(r[FIELD[lim]]) for r in rows if r["arm"] == a) for a in ARMS}
        print(f"wins within {lim} steps, of 855 each:", wins)
        if wins != rep["wins"][f"{lim} steps"]:
            fail(f"wins within {lim} steps differ from report.json")
    two = {r["task"] for r in rows if r["two_places"] == "1"}

    print("\nThe four claims (98.75% each; only these get a verdict)")
    for (name, x, y, lim), theirs in zip(CLAIMS, rep["claims"]):
        c = contrast(tabs[lim], x, y, 0.9875)
        same(c, theirs, name)
        line(name, c, verdict=True)

    print("\nChecks of the plan (95%)")
    checks = iter(rep["checks"])
    for name, x, y, lim in CLAIMS:
        n = Counter(task_type(g) for g in tabs[lim])
        types = {g: 1 / (len(n) * n[task_type(g)]) for g in tabs[lim]}
        c = contrast(tabs[lim], x, y, 0.95, types)
        same(c, next(checks), name + ", equal types")
        line(name + "; every task type counts the same", c)
        c = contrast({g: v for g, v in tabs[lim].items() if g not in two}, x, y, 0.95)
        same(c, next(checks), name + ", without two-place games")
        line(name + "; without the 7 games whose object starts in two places", c)

    print("\nDescribed comparisons (95%)")
    for (x, y, lim), theirs in zip(DESCRIBED, rep["described"]):
        c = contrast(tabs[lim], x, y, 0.95)
        same(c, theirs, f"{x} - {y}, {lim} steps")
        line(f"{x} - {y}, {lim} steps", c)

    print("\nWins by task type, of 3 x games")
    for lim in (20, 50):
        got = defaultdict(Counter)
        for r in rows:
            got[task_type(r["task"])][r["arm"]] += int(r[FIELD[lim]])
        for ty in sorted(got):
            g = sum(1 for t in tabs[lim] if task_type(t) == ty)
            print(f"  {lim} steps, {ty} ({g} games):", {a: got[ty][a] for a in ARMS})
            if {a: got[ty][a] for a in ARMS} != {a: rep["wins_by_type"][f"{lim} steps"][ty][a] for a in ARMS}:
                fail(f"wins by type differ from report.json: {ty}")

    print("\nSensitivity (98.75%, described, no verdict)")
    fixed = [{**r, "solved": str(int(r["solved"] == "1" and r["put_down"] == "1")),
              "won": str(int(r["won"] == "1" and r["put_down"] == "1"))} for r in rows]
    print("  wins without the object put down at the target:",
          dict(Counter(r["arm"] for r in rows if r["won"] == "1" and r["put_down"] == "0")))
    for name, x, y, lim in CLAIMS:
        line(name + "; those wins counted as losses", contrast(table(fixed, lim), x, y, 0.9875))
    copied = {r["task"] for r in rows if r["copied"] == "1"}
    print(f"  episodes whose actions equal a shown example: {sum(r['copied'] == '1' for r in rows)},"
          f" in {len(copied)} games")
    name, x, y, lim = CLAIMS[2]
    line(name + "; without those games",
         contrast({g: v for g, v in tabs[lim].items() if g not in copied}, x, y, 0.9875))

    def goal(g):                                                          # object and destination of a game or an example
        return tuple(g.split("/")[1].split("-")[i] for i in (1, 3))
    shown = {r["task"]: (r["source_1"], r["source_2"]) for r in rows if r["arm"] == "retrieved_task"}
    near = {g for g, pair in shown.items() if any(goal(s) == goal(g) for s in pair)}
    for what, keep in (("a matching example has the same object and destination", near), ("none has", set(shown) - near)):
        for name, x, y, lim in CLAIMS:
            line(f"{name}; {what}", contrast({g: v for g, v in tabs[lim].items() if g in keep}, x, y, 0.9875))
    print("\nAll recomputed numbers agree with report.json.")


if __name__ == "__main__":
    main()
