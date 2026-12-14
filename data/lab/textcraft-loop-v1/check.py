"""Recompute the tables of this folder from per_unit.csv. Standard library only:  python data/lab/textcraft-loop-v1/check.py

The pooled rows also read ../autolab-textcraft-m5-em7/per_unit.csv, the earlier run on the same 300 tasks.
Z2 = 2.2414: two planned comparisons share the 5% error, so each interval alone has a 97.5% level. Z1 = 1.96 is a 95% interval."""
import csv
import random
from collections import Counter, defaultdict
from math import sqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent
EARLIER = HERE.parent / "autolab-textcraft-m5-em7" / "per_unit.csv"
Z1, Z2 = 1.959964, 2.241403
MEMORY, NOTE, FILLER, NOTHING = "experience_memory", "placebo_loop_note", "placebo", "none"


def load(path):
    """{task: {arm: row}}; the part before `~` in a unit id belongs to the run, not to the task."""
    out = defaultdict(dict)
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            r["win"] = int(float(r["solved"]))
            out[r["unit"].split("~")[-1]][r["arm"]] = r
    return dict(out)


def paired(diffs, z):
    n = len(diffs)
    mean = sum(diffs) / n
    se = sqrt((sum(d * d for d in diffs) / n - mean ** 2) / n)
    return mean, mean - z * se, mean + z * se


def row(name, diffs, z):
    m, lo, hi = paired(diffs, z)
    wins, losses = sum(d > 0 for d in diffs), sum(d < 0 for d in diffs)
    print(f"{name:34} {100 * m:+6.1f} pp [{100 * lo:+.1f}, {100 * hi:+.1f}]  {wins} / {losses}")


def main():
    new, old = load(HERE / "per_unit.csv"), load(EARLIER)
    assert len(new) == 300 and all(set(x) == {MEMORY, NOTE, FILLER, NOTHING} for x in new.values()) and set(new) == set(old)
    diff = lambda runs, a, b: [sum(r[t][a]["win"] - r[t][b]["win"] for r in runs) / len(runs) for t in sorted(new)]
    print("Solved:", {a: sum(x[a]["win"] for x in new.values()) for a in (MEMORY, NOTE, FILLER, NOTHING)}, "of 300\n\nThis run")
    for a, b, z in ((MEMORY, FILLER, Z2), (NOTE, FILLER, Z2), (MEMORY, NOTHING, Z1), (FILLER, NOTHING, Z1), (MEMORY, NOTE, Z1)):
        row(f"{a} - {b}", diff([new], a, b), z)
    print("\nBoth runs, mean per task (wins / losses = tasks with a positive / negative mean)")
    for a, b in ((MEMORY, FILLER), (FILLER, NOTHING), (MEMORY, NOTHING)):
        row(f"{a} - {b}", diff([new, old], a, b), Z1)
    print("\nSolved by number of crafting stages")
    for d in "1234":
        part = [x for x in new.values() if x[FILLER]["depth"] == d]
        print(d, len(part), {a: sum(x[a]["win"] for x in part) for a in (MEMORY, NOTE, FILLER, NOTHING)})
    shown = {t for t, x in new.items() if int(x[NOTE]["loop_notes"])}
    gained = [t for t, x in new.items() if x[NOTE]["win"] > x[FILLER]["win"]]
    print(f"\nGames won only with the loop note: {len(gained)}; the note was never shown in {sum(t not in shown for t in gained)} of them")
    share = lambda x, a: int(x[a]["loop_escapes"]) / int(x[a]["loop_triggers"]) if int(x[a]["loop_triggers"]) else None
    rows = [(share(x, NOTE), share(x, FILLER)) for x in new.values()]
    mean = lambda v: sum(v) / len(v)
    gap = lambda s: mean([a for a, _ in s if a is not None]) - mean([b for _, b in s if b is not None])
    rng = random.Random(20261213)
    boot = sorted(gap(rng.choices(rows, k=300)) for _ in range(10000))
    print(f"Repeated action changed after a trigger, loop note - filler: {100 * gap(rows):+.1f} pp "
          f"[{100 * boot[249]:+.1f}, {100 * boot[9749]:+.1f}] (bootstrap over tasks)")
    print("Games without any loop trigger:", dict(Counter(a for x in new.values() for a in x if not int(x[a]["loop_triggers"]))))


if __name__ == "__main__":
    main()
