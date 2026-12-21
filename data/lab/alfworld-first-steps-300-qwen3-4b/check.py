"""Recompute the numbers of this folder from records.jsonl and compare them with result.json (made by
tools/alfworld_ladder/rule_v2/src/first_steps_analysis.py). Standard library only:

    python data/lab/alfworld-first-steps-300-qwen3-4b/check.py

The rules are those of tools/alfworld_ladder/rule_v2/FIRST_STEPS_PLAN.md: the unit is a game; round 1 alone gives the two tests
(games won within 50 steps; both at 97.5%, the wider of games independent and games grouped by floor plan, the number at the end of
the game folder name); round 2 adds an estimate and no verdict. The code here is written again and does not import the analysis."""
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import NormalDist

HERE = Path(__file__).resolve().parent
NONE, NEW, FULL = ARMS = ("none", "retrieved_first5", "retrieved_task")
Z2, Z95 = NormalDist().inv_cdf(1 - 0.05 / 2 / 2), NormalDist().inv_cdf(0.975)
TOL = 0.00015


def fail(msg):
    raise SystemExit(f"check failed: {msg}")


def lines(name):
    with open(HERE / name, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def game(unit):
    return unit.split("~", 1)[1]


def prefix(unit):
    return unit.split("~", 1)[0] + "~"


def interval(d, z):
    """(mean, low, high): the wider of games independent and games grouped by floor plan."""
    n, m = len(d), sum(d.values()) / len(d)
    se1 = math.sqrt(sum((v - m) ** 2 for v in d.values()) / (n - 1) / n)
    cl = defaultdict(float)
    for g, v in d.items():
        cl[g.split("/")[1].rsplit("-", 1)[1]] += v - m
    k = len(cl)
    se2 = math.sqrt(k / (k - 1) * sum(v * v for v in cl.values())) / n
    se = max(se1, se2)
    return m, m - z * se, m + z * se


def main():
    recs, replay, want = lines("records.jsonl"), lines("records.jsonl.replay.jsonl"), json.loads((HERE / "result.json").read_text("utf-8"))
    if len({(r["unit"], r["arm"]) for r in recs}) != len(recs):
        fail("duplicate episodes")
    if len(replay) != len(recs) or any(not x["ok"] for x in replay):
        fail("every episode needs one replay line, and all must be reproduced")
    won = {T: {} for T in (20, 50)}
    for r in recs:
        ws = r["metrics"]["won_step"]
        for T in won:
            won[T][prefix(r["unit"]), r["arm"], game(r["unit"])] = int(ws is not None and ws <= T)
    games = sorted({g for (p, a, g) in won[50] if p == "first1~"})
    if len(games) != 300 or any((("first1~", a, g) not in won[50]) for a in ARMS for g in games):
        fail("round 1 must hold all three arms of 300 games")

    def pair(T, a, b, p="first1~"):
        return {g: won[T][p, a, g] - won[T][p, b, g] for g in games if (p, a, g) in won[T] and (p, b, g) in won[T]}

    def same(name, got, ref, tol=TOL):
        if abs(got - ref) > tol:
            fail(f"{name}: {got:.4f} here, {ref:.4f} in result.json")

    for key, v in want["won"].items():
        p, a = key[:7], key[7:]
        same(f"wins {key} at 20", sum(1 for (pp, aa, g), x in won[20].items() if pp == p and aa == a and x), v["20"])
        same(f"wins {key} at 50", sum(1 for (pp, aa, g), x in won[50].items() if pp == p and aa == a and x), v["50"])

    def cmp(name, d, z, ref):
        m, lo, hi = interval(d, z)
        same(name + " diff", m, ref["diff"]); same(name + " low", lo, ref["ci"][0]); same(name + " high", hi, ref["ci"][1])
        print(f"ok  {name}: {m:+.4f} [{lo:+.4f}, {hi:+.4f}]")
        return m, lo, hi
    cmp("known effect: every step - no memory, 20 steps", pair(20, FULL, NONE), Z95, want["known_effect"])
    t1 = cmp("test 1: first five - every step, 50 steps (97.5%)", pair(50, NEW, FULL), Z2, want["test 1: first five steps - every step, 50 steps"])
    t2 = cmp("test 2: first five - no memory, 50 steps (97.5%)", pair(50, NEW, NONE), Z2, want["test 2: first five steps - no memory, 50 steps"])
    for T in (20, 50):
        for a, b in ((NEW, FULL), (NEW, NONE), (FULL, NONE)):
            cmp(f"described {a} - {b}, {T} steps (95%)", pair(T, a, b), Z95, want["descriptive_95"][f"{a} - {b}, {T} steps"])
    again = pair(50, NEW, FULL, "first2~")
    first = pair(50, NEW, FULL)
    both = {g: (first[g] + again[g]) / 2 if g in again else first[g] for g in first}
    cmp("round 2 alone (no verdict)", again, Z95, want["round_2_no_verdict"]["round 2 alone, first five - every step, 50 steps"])
    cmp("both rounds, mean per game (no verdict)", both, Z95, want["round_2_no_verdict"]["both rounds, mean per game"])
    row = ("enough" if t1[1] > -0.08 else "worse" if t1[2] < 0 else "open", t2[1] > 0)
    answer = {("open", True): "five steps with the examples help; whether that is enough is open"}.get(row, str(row))
    if answer != want["answer"]:
        fail(f"the answer is {answer!r} here and {want['answer']!r} in result.json")
    for a in ARMS:
        m = [r["metrics"] for r in recs if r["arm"] == a and prefix(r["unit"]) == "first1~"]
        same(f"tokens per game {a}", sum(x["tokens"] for x in m) / len(m), want["cost_and_format"][a]["tokens_per_game"], 0.51)  # result.json rounds to a whole token
        same(f"steps per game {a}", sum(x["steps"] for x in m) / len(m), want["cost_and_format"][a]["steps_per_game"], 0.051)  # and to one decimal
    # the examples are the frozen pair, in every arm that shows them, and the cut is in the record
    table = {}
    import csv
    with open(HERE.parents[2] / "tools/alfworld_ladder/rule_v2/data/relevance_blocks.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            table[r["task"], r["arm"]] = [r["source_1"], r["source_2"]]
    for r in recs:
        m = r["metrics"]
        if r["arm"] == NONE:
            if r["memory_sources"] or m["memory_steps"] != 0:
                fail(f"{r['unit']}: no memory expected")
        elif r["memory_sources"] != table[game(r["unit"]), FULL]:
            fail(f"{r['unit']} {r['arm']}: the shown examples are not the frozen pair")
        elif m["memory_steps"] != (min(m["steps"], 5) if r["arm"] == NEW else m["steps"]):
            fail(f"{r['unit']} {r['arm']}: wrong number of steps with the examples")
    print(f"ok  {sum(1 for r in recs if r['arm'] != NONE)} episodes show the frozen pair of examples; the cut is in every record")
    print("all numbers agree with result.json:", answer)


if __name__ == "__main__":
    sys.exit(main())
