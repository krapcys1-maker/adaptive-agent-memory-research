"""Recompute the tables of this folder. Standard library only:  python data/lab/alfworld-short-v1/check.py

The two planned tests share a 5% error, so each interval has a 97.5% level (Z2): the wider one, on each side, of Newcombe's
paired interval and the interval clustered by floor plan. Z1 is a 95% interval."""
import csv
import re
from collections import Counter, defaultdict
from math import sqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent
Z1, Z2 = 1.959964, 2.241403
NONE, RULE, PLACES, EXAMPLES = ARMS = ("none", "type_rule_bare", "rule_places_bare", "retrieved_task")


def load():
    out = defaultdict(dict)
    with open(HERE / "per_unit.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            assert r["condition"] not in out[r["game"]] and r["condition"] in ARMS, r["game"]
            r["won"] = int(r["won_step"]) if r["won_step"] else None
            assert r["won"] is None or 1 <= r["won"] <= 50
            out[r["game"]][r["condition"]] = r
    assert len(out) == 300 and all(len(g) == 4 for g in out.values())
    return dict(out)


def wins(d, arm, limit, keep=lambda g: True):
    return {t: int(g[arm]["won"] is not None and g[arm]["won"] <= limit) for t, g in d.items() if keep(g)}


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


def room_error(x, y):
    """Standard error of the paired difference, clustered by floor plan (CR1)."""
    n, m = len(x), sum(x[t] - y[t] for t in x) / len(x)
    s = defaultdict(float)
    for t in x:
        s[re.search(r"-(\d+)/", t).group(1)] += x[t] - y[t] - m
    return sqrt(len(s) / (len(s) - 1) * sum(v * v for v in s.values())) / n


def compare(x, y, z):
    ts = sorted(x)
    m, lo, hi, b, c = newcombe([x[t] for t in ts], [y[t] for t in ts], z)
    e = z * room_error(x, y)
    return f"{100*m:+.1f} points [{100*min(lo, m-e):+.1f}, {100*max(hi, m+e):+.1f}]  {b}/{c}"


def main():
    d = load()
    assert all((r["list_right"] == "1") == bool(set(r["list"].split()) & set(r["object_starts_in"].split())) for g in d.values() for r in g.values())
    first = lambda a: {t: g[a] for t, g in d.items()}
    print("Won within 20 / 50 steps")
    for a in ARMS:
        print(f"  {a:17s} {sum(wins(d, a, 20).values())} / {sum(wins(d, a, 50).values())}")
    for name, keep in (("all 300 games", lambda g: True), ("without the 2 odd games", lambda g: g[NONE]["odd_win_game"] == "0")):
        print(f"\nPlanned tests, 97.5%, {name}")
        print("  1. places - rule, 20 steps    ", compare(wins(d, PLACES, 20, keep), wins(d, RULE, 20, keep), Z2))
        print("  2. places - examples, 50 steps", compare(wins(d, PLACES, 50, keep), wins(d, EXAMPLES, 50, keep), Z2))
    print("\nAll pairs, 95%")
    for limit in (20, 50):
        for a, b in ((RULE, NONE), (PLACES, NONE), (EXAMPLES, NONE), (PLACES, RULE), (PLACES, EXAMPLES), (RULE, EXAMPLES)):
            print(f"  {limit}  {a} - {b}: {compare(wins(d, a, limit), wins(d, b, limit), Z1)}")
    show = lambda keep: "  ".join(f"{limit}: " + " / ".join(str(sum(wins(d, a, limit, keep).values())) for a in ARMS) for limit in (20, 50))
    print("\nGroups, won in 20 and 50 steps: none / rule / places / examples")
    for v, name in (("1", "list right"), ("0", "list wrong or missing")):
        keep = lambda g, v=v: g[NONE]["list_right"] == v
        print(f"  {name} ({sum(map(keep, d.values()))}):  {show(keep)}")
        print("      places - rule, 50 steps:", compare(wins(d, PLACES, 50, keep), wins(d, RULE, 50, keep), Z1))
    for k in sorted({g[NONE]["task_type"] for g in d.values()}):
        keep = lambda g: g[NONE]["task_type"] == k
        print(f"  {k} ({sum(map(keep, d.values()))}):  {show(keep)}")
    two = lambda g: g[NONE]["task_type"] == "pick_two_obj_and_place"
    for a in (RULE, PLACES, EXAMPLES):
        print(f"  two objects, {a} - none, 50: {compare(wins(d, a, 50, two), wins(d, NONE, 50, two), Z1)}")
    print("\nBehaviour: first place visited is on the list / right object in hand by step 20 / by step 50")
    for a in ARMS:
        g = first(a).values()
        print(f"  {a:17s}", sum(r["first_place"] in r["list"].split() for r in g), "/",
              " / ".join(str(sum(bool(r["pickup_step"]) and int(r["pickup_step"]) <= n for r in g)) for n in (20, 50)))
    print("\nMean per game: steps, tokens, memory tokens sent; memory tokens per step")
    for a in ARMS:
        g = list(first(a).values())
        steps, sent = sum(int(r["steps"]) for r in g), sum(int(r["memory_tokens"]) * int(r["steps"]) for r in g)
        print(f"  {a:17s} {steps/300:.1f}  {sum(int(r['tokens']) for r in g)/300:.0f}  {sent/300:.0f}  {sent/steps:.0f}")
    print("\nShare of steps, %: answer without an action tag, answer cut off, invalid action")
    for a in ARMS:
        g = list(first(a).values())
        n = sum(int(r["steps"]) for r in g)
        print(f"  {a:17s}", "  ".join(f"{100*sum(int(r[k]) for r in g)/n:.1f}" for k in ("no_action_tag", "cut_off", "invalid_actions")))
    for limit in (20, 50):
        print(f"\nLost games at step {limit}")
        for a in ARMS:
            c = Counter(r[f"lost_at_{limit}"] for r in first(a).values() if r[f"lost_at_{limit}"])
            print(f"  {a} ({sum(c.values())}):", ", ".join(f"{k} {v}" for k, v in c.most_common()))


if __name__ == "__main__":
    main()
