#!/usr/bin/env python3
"""The decision rule of #403 on Qwen3-4B-Instruct-2507 (FP8), seeds 1 and 2, and the descriptive numbers of the README.

    python analysis.py

Standard library only. Reads records-s1.jsonl, records-s2.jsonl and place_table_s1.csv, place_table_s2.csv from this
folder, and for seed 0 the Qwen3-4B package (data/contrib/rulev2-qwen3-4b-krapcys1-maker-b1-15/records.jsonl) and the seed 0
place table (tools/alfworld_ladder/rule_v2/data/stale_pr_table.csv). Run it from a checkout of `main` with this folder
added.

Decision rule (#403): seeds 1 and 2 only; win = solved within 20 steps; intervals clustered by floor plan and adjusted
for two tests (z = 2.241).
1. `retrieved_task` - `type_rule`, the two seeds averaged within each game.
2. The same lead where a shown walkthrough points to a right kind of place, minus the lead in the other games. The
   place is computed again for every seed (#403). A game can point to a right place in one seed and not in the other,
   so the unit of test 2 is a game in one seed; both seeds of a game are in the same cluster. Other ways to combine
   the seeds, and the seed 0 labels, are printed below it. One of them is the literal reading of the plan (one row
   per game), suggested in the review of #446.
"""
import collections
import csv
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
SEED0 = os.path.join(ROOT, "data", "contrib", "rulev2-qwen3-4b-krapcys1-maker-b1-15", "records.jsonl")
TABLE0 = os.path.join(ROOT, "tools", "alfworld_ladder", "rule_v2", "data", "stale_pr_table.csv")
ARMS = ("none", "placebo", "type_rule", "retrieved_task")
SEEDS = (1, 2)
Z2 = 2.241  # two tests, two-sided 95%
Z95 = 1.959964


def game(unit):
    return unit.split("~", 1)[1]


def plan(g):
    """'train/pick_heat_then_place_in_recep-Mug-None-CoffeeMachine-14/trial_...' -> '14'"""
    return g.split("/")[1].rsplit("-", 1)[1]


def read(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def wins(records, limit=20):
    out = collections.defaultdict(dict)
    for r in records:
        m = r["metrics"]
        out[r["arm"]][game(r["unit"])] = int(bool(m["won"]) and m["won_step"] <= limit)
    return out


def right_place(path):
    """game -> True if at least one shown walkthrough takes its object from a kind of place that holds the target."""
    hit = collections.defaultdict(int)
    shown = collections.defaultdict(dict)
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            hit[game(r["unit"])] += int(r["P_holds_target"])
            shown[game(r["unit"])][int(r["item"])] = r["walkthrough"]
    return {g: hit[g] > 0 for g in shown}, {g: [v[i] for i in sorted(v)] for g, v in shown.items()}


def mean_ci(pairs, z):
    """Mean of (unit, value) pairs with a floor-plan clustered interval (CR1 factor, as build_evidence.py)."""
    n = len(pairs)
    m = sum(d for _, d in pairs) / n
    acc = collections.defaultdict(float)
    for u, d in pairs:
        acc[plan(u if isinstance(u, str) else u[0])] += d - m
    g = len(acc)
    se = math.sqrt(g / (g - 1) * sum(v * v for v in acc.values())) / n
    return m, m - z * se, m + z * se


def gap(units, d, label, z):
    """Mean of d where label is true minus where it is false, clustered as in hint_split.py of the draft."""
    yes = [u for u in units if label[u]]
    no = [u for u in units if not label[u]]
    my = sum(d[u] for u in yes) / len(yes)
    mn = sum(d[u] for u in no) / len(no)
    g = my - mn
    scores = [(u, g + len(units) / len(yes) * (d[u] - my)) for u in yes]
    scores += [(u, g - len(units) / len(no) * (d[u] - mn)) for u in no]
    m, lo, hi = mean_ci(scores, z)
    return my, len(yes), mn, len(no), m, lo, hi


def slope(units, d, x, z):
    """Least-squares slope of d on x, with a clustered interval from the influence scores of the slope."""
    n = len(units)
    xb, db = sum(x[u] for u in units) / n, sum(d[u] for u in units) / n
    sxx = sum((x[u] - xb) ** 2 for u in units)
    b = sum((x[u] - xb) * (d[u] - db) for u in units) / sxx
    return mean_ci([(u, b + n * (x[u] - xb) * (d[u] - db - b * (x[u] - xb)) / sxx) for u in units], z)


def fmt(m, lo, hi):
    return f"{m:+.3f} [{lo:+.3f}, {hi:+.3f}]"


def main():
    recs = {s: read(os.path.join(HERE, f"records-s{s}.jsonl")) for s in SEEDS}
    w = {s: wins(recs[s]) for s in SEEDS}
    w50 = {s: wins(recs[s], 50) for s in SEEDS}
    w[0], w50[0] = wins(read(SEED0)), wins(read(SEED0), 50)
    games = sorted(w[1]["retrieved_task"])
    right, shown = {}, {}
    for s in SEEDS:
        right[s], shown[s] = right_place(os.path.join(HERE, f"place_table_s{s}.csv"))
    right[0], shown[0] = right_place(TABLE0)

    print("== Checks")
    for s in SEEDS:
        n = collections.Counter(r["arm"] for r in recs[s])
        assert all(set(w[s][a]) == set(games) for a in ARMS), f"seed {s}: every arm must have the same 300 games"
        same = sum(r["memory_sources"] == shown[s][game(r["unit"])] for r in recs[s] if r["arm"] == "retrieved_task")
        print(f"seed {s}: {len(recs[s])} records, {dict(sorted(n.items()))}; seed {s} in every record: "
              f"{all(r['seed'] == s for r in recs[s])}; place table lists the walkthroughs shown in "
              f"{same}/{n['retrieved_task']} retrieved_task records")

    print("\n== Games won within 20 steps (of 300); within 50 in brackets")
    print("arm | seed 0 | seed 1 | seed 2")
    for a in ARMS:
        print(f"{a} | " + " | ".join(f"{sum(w[s][a].values())} ({sum(w50[s][a].values())})" for s in (0, 1, 2)))

    print("\n== Test 1: retrieved_task - type_rule, seeds 1 and 2 averaged within each game (z = 2.241)")
    lead = {s: {g: w[s]["retrieved_task"][g] - w[s]["type_rule"][g] for g in games} for s in (0, 1, 2)}
    avg = {g: (lead[1][g] + lead[2][g]) / 2 for g in games}
    m, lo, hi = mean_ci(list(avg.items()), Z2)
    print(f"{fmt(m, lo, hi)} -> {'confirmed' if lo > 0 else 'not confirmed'} (interval above 0)")
    for s in (0, 1, 2):
        g_, l_ = sum(v > 0 for v in lead[s].values()), sum(v < 0 for v in lead[s].values())
        print(f"  seed {s}{' (reported, not tested)' if s == 0 else ''}: "
              f"{fmt(*mean_ci(list(lead[s].items()), Z95))} (95%), games gained / lost {g_} / {l_}")

    print("\n== Test 2: the lead where a shown walkthrough points to a right kind of place, minus the lead elsewhere")
    for s in (0, 1, 2):
        print(f"  seed {s}: right place in {sum(right[s][g] for g in games)} of 300 games")
    units = [(g, s) for g in games for s in SEEDS]
    d = {(g, s): lead[s][g] for g, s in units}
    lab = {(g, s): right[s][g] for g, s in units}
    my, ny, mn, nn, m, lo, hi = gap(units, d, lab, Z2)
    print(f"unit = a game in one seed, labels of that seed: right {my:+.3f} ({ny}), other {mn:+.3f} ({nn}); "
          f"difference {fmt(m, lo, hi)} -> {'confirmed' if lo > 0 else 'not confirmed'} (z = 2.241)")
    share = {g: (right[1][g] + right[2][g]) / 2 for g in games}
    print(f"  one row per game, seeds averaged (the plan read literally): slope of the lead on the share of seeds "
          f"with a right place (0, 1/2 or 1) {fmt(*slope(games, avg, share, Z2))} (z = 2.241)")
    agree = [g for g in games if right[1][g] == right[2][g]]
    my, ny, mn, nn, m, lo, hi = gap(agree, avg, {g: right[1][g] for g in agree}, Z2)
    print(f"  only the {len(agree)} games with the same label in both seeds, seeds averaged: right {my:+.3f} ({ny}), "
          f"other {mn:+.3f} ({nn}); difference {fmt(m, lo, hi)}")
    my, ny, mn, nn, m, lo, hi = gap(games, avg, right[0], Z2)
    print(f"  seed 0 labels for every game (#403 asks not to reuse them), seeds averaged: right {my:+.3f} ({ny}), "
          f"other {mn:+.3f} ({nn}); difference {fmt(m, lo, hi)}")
    for s in (0, 1, 2):
        my, ny, mn, nn, m, lo, hi = gap(games, lead[s], right[s], Z95)
        print(f"  seed {s} alone, its own labels (95%): right {my:+.3f} ({ny}), other {mn:+.3f} ({nn}); "
              f"difference {fmt(m, lo, hi)}")

    print("\n== Descriptive: games whose label differs between seeds 1 and 2 (the same game, other walkthroughs)")
    disc = [g for g in games if right[1][g] != right[2][g]]
    yes_s = {g: 1 if right[1][g] else 2 for g in disc}
    no_s = {g: 2 if right[1][g] else 1 for g in disc}
    diff = [(g, lead[yes_s[g]][g] - lead[no_s[g]][g]) for g in disc]
    print(f"{len(disc)} games; lead in the seed with a right place minus the lead in the other seed: "
          f"{fmt(*mean_ci(diff, Z95))} (95%, clustered)")
    same_first = [g for g in disc if shown[1][g][0] == shown[2][g][0]]
    for name, gs in (("all", disc), ("first walkthrough the same in both seeds", same_first),
                     ("first walkthrough changes", [g for g in disc if g not in same_first])):
        print(f"  {name} ({len(gs)} games), wins in the seed with a right place / in the other seed: "
              + ", ".join(f"{a} {sum(w[yes_s[g]][a][g] for g in gs)} / {sum(w[no_s[g]][a][g] for g in gs)}"
                          for a in ARMS))
    for a in ARMS:
        sha = {s: {game(r["unit"]): r["metrics"]["prompt_sha256_step0"] for r in recs[s] if r["arm"] == a}
               for s in SEEDS}
        print(f"  {a}: the first prompt is the same in both seeds in {sum(sha[1][g] == sha[2][g] for g in disc)} "
              f"of {len(disc)} games")

    print("\n== Descriptive: the same outcome in different seeds (won within 20 steps or not, 300 games)")
    print("arm | seeds 1 and 2 agree | all three seeds agree | seed 0 won, lost in both new seeds | "
          "seed 0 lost, won in both")
    for a in ARMS:
        x = w[0][a]
        print(f"{a} | {sum(w[1][a][g] == w[2][a][g] for g in games)} | "
              f"{sum(x[g] == w[1][a][g] == w[2][a][g] for g in games)} | "
              f"{sum(x[g] == 1 and w[1][a][g] == 0 and w[2][a][g] == 0 for g in games)} | "
              f"{sum(x[g] == 0 and w[1][a][g] == 1 and w[2][a][g] == 1 for g in games)}")
    keep = {k: sum(1 for g in games if all((lead[s][g] > 0) == (k == "gain") and lead[s][g] != 0 for s in (0, 1, 2)))
            for k in ("gain", "loss")}
    print(f"games that retrieved_task gains over type_rule in all three seeds: {keep['gain']}; "
          f"loses in all three: {keep['loss']}")

    print("\n== Descriptive: within 50 steps, seeds 1 and 2 averaged (95%)")
    lead50 = {s: {g: w50[s]["retrieved_task"][g] - w50[s]["type_rule"][g] for g in games} for s in SEEDS}
    print(f"retrieved_task - type_rule: {fmt(*mean_ci([(g, (lead50[1][g] + lead50[2][g]) / 2) for g in games], Z95))}")

    print("\n== Descriptive: retrieved_task against filler and against no memory, seeds 1 and 2 averaged (95%)")
    for limit, ww in ((20, w), (50, w50)):
        for b in ("placebo", "none"):
            d = [(g, sum(ww[s]["retrieved_task"][g] - ww[s][b][g] for s in SEEDS) / 2) for g in games]
            print(f"within {limit} steps, retrieved_task - {b}: {fmt(*mean_ci(d, Z95))}")

    print("\n== Descriptive: answers per step (cut off by the token limit; untagged and not cut off)")
    print("arm | " + " | ".join(f"seed {s} cut off | seed {s} untagged" for s in SEEDS))
    for a in ARMS:
        cells = []
        for s in SEEDS:
            rs = [r["metrics"] for r in recs[s] if r["arm"] == a]
            steps = sum(m["steps"] for m in rs)
            cells.append(f"{sum(m['truncated'] for m in rs) / steps:.3f} | "
                         f"{sum(m.get('untagged_not_truncated', 0) for m in rs) / steps:.4f}")
        print(f"{a} | " + " | ".join(cells))


if __name__ == "__main__":
    main()
