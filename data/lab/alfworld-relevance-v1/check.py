"""Recompute the tables of this folder. Standard library only:  python data/lab/alfworld-relevance-v1/check.py

The rows against no memory read ../autolab-alfworld-ladder-r4-v6/per_unit.csv, an earlier run on the same 300 games.
The three planned comparisons share a 5% error, so each of their intervals has a 98.33% level (Z3). Z1 is a 95% interval."""
import csv
import random
from collections import Counter, defaultdict
from math import sqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent
BLOCKS = HERE.parents[2] / "tools" / "alfworld_ladder" / "rule_v2" / "data" / "relevance_blocks.csv"
EARLIER = HERE.parent / "autolab-alfworld-ladder-r4-v6" / "per_unit.csv"
Z1, Z3 = 1.959964, 2.393980
FILLER, OTHER, SAME, FOUND = ARMS = ("placebo", "random_other_type", "random_same_type", "retrieved_task")


def load():
    out = defaultdict(dict)
    with open(HERE / "per_unit.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            assert r["arm"] not in out[r["task"]] and r["solved"] in ("0", "1"), r["task"]
            assert (1 <= int(r["won_step"]) <= 20) if r["solved"] == "1" else not r["won_step"], r["task"]
            r["win"] = int(r["solved"])
            out[r["task"]][r["arm"]] = r
    return dict(out)


def earlier(limit):
    """{task: {arm: solved within `limit` steps}} of the earlier run."""
    out = defaultdict(dict)
    with open(EARLIER, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            assert r["arm"] not in out[r["unit"].split("~")[-1]], r["unit"]
            out[r["unit"].split("~")[-1]][r["arm"]] = int(float(r["solved"]) > 0 and int(r["steps"]) <= limit)
    return dict(out)


def wilson(k, n, z):
    p, d = k / n, 1 + z * z / n
    h = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (p + z * z / (2 * n) - h) / d, (p + z * z / (2 * n) + h) / d


def newcombe(x, y, z):
    """Paired difference of two 0/1 lists: Newcombe's method 10."""
    n, a = len(x), sum(p and q for p, q in zip(x, y))
    b, c = sum(p and not q for p, q in zip(x, y)), sum(q and not p for p, q in zip(x, y))
    p1, p2, e = (a + b) / n, (a + c) / n, n - a - b - c
    (l1, u1), (l2, u2) = wilson(a + b, n, z), wilson(a + c, n, z)
    m = (a + b) * (c + e) * (a + c) * (b + e)
    q = a * e - b * c
    phi = (max(q - n / 2, 0) if q > 0 else q) / sqrt(m) if m else 0.0
    lo = p1 - p2 - sqrt((p1 - l1) ** 2 - 2 * phi * (p1 - l1) * (u2 - p2) + (u2 - p2) ** 2)
    hi = p1 - p2 + sqrt((u1 - p1) ** 2 - 2 * phi * (u1 - p1) * (p2 - l2) + (p2 - l2) ** 2)
    return p1 - p2, lo, hi, b, c


def by_room(tasks, x, y, z):
    """The same difference with a standard error clustered by floor plan (CR1, normal limits)."""
    n, d = len(x), [p - q for p, q in zip(x, y)]
    m, g = sum(d) / n, defaultdict(float)
    for t, v in zip(tasks, d):
        g[t.split("/")[1].rsplit("-", 1)[1]] += v - m
    se = sqrt(len(g) / (len(g) - 1) * sum(v * v for v in g.values())) / n
    return m - z * se, m + z * se


def gain_gap(tasks, x, y, right, draws=4000):
    """Lead of x over y in the games of `right` minus the lead in the others, 95% bootstrap of floor plans with the
    seed of the planned analysis."""
    plans = defaultdict(lambda: [0, 0, 0, 0])
    for t, p, q in zip(tasks, x, y):
        c, h = plans[t.split("/")[1].rsplit("-", 1)[1]], 0 if t in right else 2
        c[h] += p - q
        c[h + 1] += 1

    def stat(cells):
        s = [sum(c) for c in zip(*cells)]
        return s[0] / s[1] - s[2] / s[3] if s[1] and s[3] else None
    cells, rng = [plans[k] for k in sorted(plans)], random.Random(20261215)
    v = sorted(z for z in (stat([cells[rng.randrange(len(cells))] for _ in cells]) for _ in range(draws)) if z is not None)
    return stat(cells), v[int(.025 * len(v))], v[int(.975 * len(v)) - 1]


def row(name, tasks, x, y, z, wide=False):
    m, lo, hi, b, c = newcombe(x, y, z)
    if wide:                                             # the plan takes the wider limit on each side
        r = by_room(tasks, x, y, z)
        lo, hi = min(lo, r[0]), max(hi, r[1])
    print(f"{name:40} {100 * m:+6.1f} pp [{100 * lo:+.1f}, {100 * hi:+.1f}]  {b} / {c}")


def main():
    new = load()
    tasks = sorted(new)
    assert len(tasks) == 300 and all(set(x) == set(ARMS) for x in new.values())
    col = lambda arm, part=tasks: [new[t][arm]["win"] for t in part]
    wins = lambda part=tasks: {a: sum(col(a, part)) for a in ARMS}
    print("Solved within 20 steps:", wins(), "of 300\n\nThe three planned comparisons")
    for a, b in ((FOUND, SAME), (SAME, OTHER), (OTHER, FILLER)):
        row(f"{a} - {b}", tasks, col(a), col(b), Z3, wide=True)
    print("Descriptive")
    row(f"{FOUND} - {FILLER}", tasks, col(FOUND), col(FILLER), Z1, wide=True)
    row(f"{SAME} - {FILLER}", tasks, col(SAME), col(FILLER), Z1, wide=True)
    row(f"{FOUND} - {OTHER}", tasks, col(FOUND), col(OTHER), Z1, wide=True)

    old, old50 = earlier(20), earlier(50)
    none = [old[t]["none"] for t in tasks]
    print(f"\nAgainst no memory (from the earlier run, {sum(none)} of 300 within 20 steps)")
    for a in ARMS:
        row(f"{a} - none (earlier run)", tasks, col(a), none, Z1)
    print("Earlier run, whole game (50 steps):", {a: sum(old50[t][a] for t in tasks) for a in ("none", FILLER, FOUND)})

    print("Earlier run, 20 steps:", {a: sum(old[t][a] for t in tasks) for a in ("none", FILLER, FOUND)})

    print("\nBy task type")
    kinds = defaultdict(list)
    for t in tasks:
        kinds[new[t][FILLER]["type"]].append(t)
    for k, part in sorted(kinds.items()):
        print(f"  {k:32} {len(part)} {wins(part)}")
    for skip in ("pick_cool_then_place_in_recep", "pick_heat_then_place_in_recep"):
        part = [t for t in tasks if t not in kinds[skip]]
        row(f"{FOUND} - {SAME}, no {skip.split('_')[1]}", part, col(FOUND, part), col(SAME, part), Z1)

    places = lambda t, arm, field: set(filter(None, new[t][arm][field].split("|")))
    right = {a: [t for t in tasks if places(t, a, "shown_places") & places(t, a, "object_places")] for a in ARMS[1:]}
    print("\nA shown example found its object in a kind of place that holds this game's object:",
          {a: len(v) for a, v in right.items()})
    yes, no = right[FOUND], [t for t in tasks if t not in set(right[FOUND])]
    for name, part in (("right place in the matching examples", yes), ("no right place there", no)):
        print(f"  {name}: {len(part)} games {wins(part)}")
        row(f"    {FOUND} - {SAME}", part, col(FOUND, part), col(SAME, part), Z1)

    with open(BLOCKS, encoding="utf-8", newline="") as f:
        uneven = {r["task"] for r in csv.DictReader(f) if r["arm"] in (OTHER, SAME) and abs(float(r["length_diff"])) > 0.03}
    even = [t for t in tasks if t not in uneven]
    row(f"{FOUND} - {SAME}, without {len(uneven)} games of uneven length", even, col(FOUND, even), col(SAME, even), Z1, wide=True)
    print("  planned check, first lead minus second: {:+.1f} pp [{:+.1f}, {:+.1f}]".format(
        *(100 * v for v in gain_gap(tasks, col(FOUND), col(SAME), set(yes)))))
    item = lambda t: t.split("/")[1].rsplit("-", 4)[1]
    both = [t for t in yes if item(t) in (item(new[t][FOUND]["source_1"]), item(new[t][FOUND]["source_2"]))]
    also = [t for t in no if item(t) in (item(new[t][FOUND]["source_1"]), item(new[t][FOUND]["source_2"]))]
    for name, part in (("right place, same object", both), ("right place, other object", [t for t in yes if t not in both]),
                       ("wrong place, same object", also), ("wrong place, other object", [t for t in no if t not in also])):
        print(f"    {name}: {len(part)} games {wins(part)}")

    def goal(t):                                         # task type, object and destination
        f = t.split("/")[1].rsplit("-", 4)
        return f[0], f[1], f[3]
    far = [t for t in tasks if goal(t) not in (goal(new[t][FOUND]["source_1"]), goal(new[t][FOUND]["source_2"]))]
    print(f"\nNo matching example with the same type, object and destination: {len(far)} games {wins(far)}")
    row(f"  {FOUND} - {SAME}", far, col(FOUND, far), col(SAME, far), Z1)
    row("  the same at the level of the plan", far, col(FOUND, far), col(SAME, far), Z3, wide=True)

    first = lambda t, arm: (new[t][arm]["first_places"].split("|") or [""])[0]
    print("\nFirst place visited is a kind shown in the matching examples:",
          {a: sum(first(t, a) in places(t, FOUND, "shown_places") for t in tasks) for a in (FILLER, FOUND)},
          "in the games without a right place there:",
          {a: sum(first(t, a) in places(t, FOUND, "shown_places") for t in no) for a in (FILLER, FOUND)}, "of", len(no))
    early = {a: sum(0 < int(new[t][a]["take_tried_step"] or 0) <= 5 for t in tasks) for a in ARMS}
    print("Tried to take the right object by step 5:", early)
    tried = lambda a: [int(0 < int(new[t][a]["take_tried_step"] or 0) <= 5) for t in tasks]
    row(f"  {FOUND} - {SAME}", tasks, tried(FOUND), tried(SAME), Z1, wide=True)
    print("Held the object within 20 steps:", {a: sum(bool(new[t][a]["object_held_step"]) for t in tasks) for a in ARMS})

    print("\nWhy games were lost")
    causes = {a: Counter(new[t][a]["loss_cause"] for t in tasks if not new[t][a]["win"]) for a in ARMS}
    for c in sorted(set().union(*causes.values()), key=lambda c: -sum(causes[a][c] for a in ARMS)):
        print(f"  {c:50} {[causes[a][c] for a in ARMS]}")


if __name__ == "__main__":
    main()
