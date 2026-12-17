"""Recompute the tables of this folder. Standard library only:  python data/lab/textcraft-clear-v1/check.py

per_run.csv holds the 1,104 new games. A task without the mistake keeps its recorded result from ../textcraft-loop-v1/per_unit.csv.
The intervals of the README come from the script fixed before the run (20,000 resamples of the 300 tasks, numpy). The
intervals here use another random generator and can differ by a few tenths of a point."""
import csv
import random
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARMS = ("none", "placebo", "experience_memory")
REPS = 5000


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main():
    new = {(r["task"], r["arm"], r["message"], r["seed"]): r for r in read(HERE / "per_run.csv")}
    past = {(r["unit"].split("/")[-1], r["arm"]): r for r in read(HERE.parent / "textcraft-loop-v1" / "per_unit.csv")}
    tasks = sorted({t for t, _a in past})
    split = {(t, a) for t, a, _m, _s in new}
    assert len(new) == 1104 == 4 * len(split) and len(tasks) == 300
    won = lambda r, limit: int(float(r["solved"])) * (int(r["steps"]) <= limit)
    rng = random.Random(20261217)
    draws = [Counter(rng.choices(range(300), k=300)) for _ in range(REPS)]

    def show(name, d):
        sums = sorted(sum(d[i] * n for i, n in w.items()) for w in draws)
        lo, hi = sums[int(0.025 * REPS)], sums[int(0.975 * REPS)]
        print(f"  {name:44} {sum(d) / 3:+6.2f} points [{lo / 3:+.1f}, {hi / 3:+.1f}]")

    for limit in (50, 30):
        y = {(m, a): [sum(won(new[t, a, m, s], limit) for s in "12") / 2 if (t, a) in split else won(past[t, a], limit)
                      for t in tasks] for m in ("old", "clear") for a in ARMS}
        gap = lambda p, q: [x - z for x, z in zip(y[p], y[q])]
        print(f"\nSolved by step {limit}, of 300:", {" ".join(k): sum(v) for k, v in y.items()})
        for a in ARMS:
            show(f"clear - old message, {a}", gap(("clear", a), ("old", a)))
        for base in ("placebo", "none"):
            old, clear = (gap((m, ARMS[2]), (m, base)) for m in ("old", "clear"))
            show(f"memory - {base}, old message", old)
            show(f"memory - {base}, clear message", clear)
            show(f"change of that gain", [c - o for c, o in zip(clear, old)])
        if limit == 50:
            depth = {t: past[t, "none"]["depth"] for t in tasks}
            for d in "1234":
                idx = [i for i, t in enumerate(tasks) if depth[t] == d]
                print(f"  {d} stage(s), {len(idx)} tasks:", {" ".join(k): sum(v[i] for i in idx) for k, v in y.items()})
            groups = defaultdict(list)
            for i, t in enumerate(tasks):
                groups[(t, ARMS[2]) in split, (t, "placebo") in split].append(i)
            for (m, p), idx in sorted(groups.items()):
                print(f"  mistake with memory {m}, with filler {p}: {len(idx)} tasks,",
                      {a: sum(y["clear", a][i] for i in idx) for a in ARMS[:0:-1]})

    print("\nThe same start and seed under both messages")
    for a in ARMS:
        pairs = Counter((won(new[t, a, "old", s], 50), won(new[t, a, "clear", s], 50)) for t, b in split if b == a for s in "12")
        print(f"  {a}: only clear {pairs[0, 1]}, only old {pairs[1, 0]}, both {pairs[1, 1]}, neither {pairs[0, 0]}")
    for m in ("old", "clear"):
        rows = [r for k, r in new.items() if k[2] == m]
        steps = sum(int(r["steps"]) - int(r["branch_step"]) for r in rows)
        print(f"\n{m}: first move after the message", dict(Counter(r["next_move"] for r in rows).most_common()))
        print(f"  wrong quantities afterwards {sum(int(r['wrong_quantities_after']) for r in rows)}, answers cut off "
              f"{sum(int(r['truncated_after']) for r in rows)} of {steps} moves, tokens {sum(int(r['tokens_after']) for r in rows)}")


if __name__ == "__main__":
    main()
