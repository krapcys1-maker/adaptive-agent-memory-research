"""Heating and the baseline across four Claude Haiku 5.5 series (#376). Standard library only, no model calls.

    python data/contrib/kangtegong-heating-baseline-2026-12/analysis.py > output.txt

Inputs: the per-game tables of HARD-V1, SELFBANK-V1, RULE-V2 and REP-T20-V1B, pinned by SHA-256 (the files at
a6ab6eb, unchanged on main). Success at step 20 is derived from `won_step`, not read from `solved`.

Every interval is 95%, clustered by floor plan (the number at the end of the task folder):
mean +/- 1.96 * sqrt(G / (G - 1) * sum_g s_g^2) / N, where s_g sums the centred game differences on plan g.
For a difference between two groups of games (heating minus the rest) the same CR1 sandwich is used for the slope of
a regression on a heating indicator: var = G / (G - 1) * sum_g (H_g / n_heat - O_g / n_rest)^2, where H_g and O_g sum
the centred differences of the heating and the other games on plan g.
"""
import collections
import csv
import hashlib
import math
import os
from statistics import NormalDist

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
SERIES = {
    "HARD": ("autolab-alfworld-api-haiku-hard-v1",
             "5e7fd0c9e738f6d797a4806130a2fa426a0e4d891141864547a92c86fdbc4dd9"),
    "SELFBANK": ("autolab-alfworld-api-haiku-selfbank-v1",
                 "0725601d151c4ad92971e850b9d27981ce1529bcc55f34671aa592e6eb8e7ab8"),
    "RULE-V2": ("autolab-alfworld-api-haiku-rule-v2",
                "e5c578049ccdc70424e2594eeac5d6d5386841ca0ffaa2ed9ce45407fce14486"),
    "REP": ("autolab-alfworld-api-haiku-rep-t20-v1b",
            "fdaeb8efc93ff6a3c118472a2f88c30414ee5987057780974ee2bd54c5031de8"),
}
CONTRASTS = (("placebo", "none"), ("retrieved_task", "placebo"), ("retrieved_task", "none"))
T = 20
Z = 1.959964
Z18 = NormalDist().inv_cdf(1 - 0.05 / 36)   # Bonferroni over the 6 types x 3 contrasts of the scan in 3c
HEAT = "pick_heat_then_place_in_recep"
TYPES = ("look_at_obj_in_light", "pick_and_place_simple", "pick_clean_then_place_in_recep",
         "pick_cool_then_place_in_recep", HEAT, "pick_two_obj_and_place")


def task_type(game):
    return game.split("/")[1].split("-")[0]


def floor(game):
    return game.split("/")[1].rsplit("-", 1)[1]


def load(name):
    folder, digest = SERIES[name]
    path = os.path.join(ROOT, "data", "lab", folder, "per_unit.csv")
    with open(path, "rb") as f:
        got = hashlib.sha256(f.read()).hexdigest()
    if got != digest:
        raise SystemExit(f"{path}: sha256 {got} is not the pinned {digest}")
    win, seen, mismatch, problems = collections.defaultdict(dict), set(), 0, []
    for r in csv.DictReader(open(path, encoding="utf-8")):
        if "~" not in r["unit"]:
            problems.append(f"no ~ in {r['unit']}")
            continue
        game = r["unit"].split("~", 1)[1]
        key = (game, r["arm"], r["seed"])
        if key in seen:
            problems.append(f"duplicate {key}")
        seen.add(key)
        if r["t_star"] != str(T):
            problems.append(f"t_star {r['t_star']} in {key}")
        ws = r["won_step"]
        ok = ws != "" and int(float(ws)) <= T
        mismatch += ok != (r["solved"] == "1")
        win[r["arm"]][game] = int(ok)
    return win, mismatch, problems


def mean_ci(d):
    """d: {game: difference}. Mean, CR1 interval by floor plan, number of plans."""
    n = len(d)
    m = sum(d.values()) / n
    s = collections.defaultdict(float)
    for g, v in d.items():
        s[floor(g)] += v - m
    k = len(s)
    se = math.sqrt(k / (k - 1) * sum(x * x for x in s.values())) / n
    return m, (m - Z * se, m + Z * se), k


def gap_ci(d, is_a, z=Z):
    """Mean of group A minus mean of the rest, with the CR1 interval of that difference."""
    a = {g: v for g, v in d.items() if is_a(g)}
    b = {g: v for g, v in d.items() if not is_a(g)}
    ma, mb = sum(a.values()) / len(a), sum(b.values()) / len(b)
    u = collections.defaultdict(float)
    for g, v in a.items():
        u[floor(g)] += (v - ma) / len(a)
    for g, v in b.items():
        u[floor(g)] -= (v - mb) / len(b)
    k = len(u)
    se = math.sqrt(k / (k - 1) * sum(x * x for x in u.values()))
    gap = ma - mb
    return gap, (gap - z * se, gap + z * se)


def fmt(m, ci):
    return f"{m:+.3f} [{ci[0]:+.3f}, {ci[1]:+.3f}]"


def paired(win, x, y, games):
    return {g: win[x][g] - win[y][g] for g in games if g in win[x] and g in win[y]}


def pooled(wins, x, y, names):
    """Per distinct game, the difference x - y averaged over the series that have the game; every game counts once."""
    acc = collections.defaultdict(list)
    for s in names:
        for g, v in paired(wins[s], x, y, wins[s]["none"]).items():
            acc[g].append(v)
    return {g: sum(v) / len(v) for g, v in acc.items()}


def row(label, d):
    m, ci, k = mean_ci(d)
    return f"  {label:<28} n={len(d):<4} plans={k:<4} {fmt(m, ci)}"


def main():
    wins = {}
    print("== 1. Inputs")
    for name in SERIES:
        win, mismatch, problems = load(name)
        wins[name] = win
        games = set(win["none"])
        print(f"{name}: {len(games)} games, arms {sorted(win)}; heating {sum(task_type(g) == HEAT for g in games)}; "
              f"success at step {T} from won_step differs from `solved` in {mismatch} rows; problems {len(problems)}")
        for p in problems[:5]:
            print("   ", p)
    names = list(SERIES)
    print("overlap of game sets (rows and columns in the order above):")
    for a in names:
        print(f"  {a:<9}", [len(set(wins[a]["none"]) & set(wins[b]["none"])) for b in names])
    allg = set().union(*(set(wins[s]["none"]) for s in names))
    reps = collections.Counter(sum(g in wins[s]["none"] for s in names) for g in allg)
    print(f"distinct games {len(allg)}; by number of series that ran them: {dict(sorted(reps.items()))}")

    print(f"\n== 2. Each series on its own (success by step {T}; gains / losses are games)")
    for s in names:
        print(s)
        for x, y in CONTRASTS:
            for label, keep in (("all", lambda g: True), ("heating", lambda g: task_type(g) == HEAT),
                                ("other types", lambda g: task_type(g) != HEAT)):
                d = paired(wins[s], x, y, [g for g in wins[s]["none"] if keep(g)])
                v = list(d.values())
                m, ci, k = mean_ci(d)
                print(f"  {x} - {y:<15} {label:<12} n={len(d):<4} plans={k:<3} {fmt(m, ci)}  "
                      f"gains/losses {v.count(1)}/{v.count(-1)}")
        rates = {a: sum(wins[s][a][g] for g in wins[s]["none"] if task_type(g) == HEAT) for a in ("none", "placebo",
                                                                                              "retrieved_task")}
        print(f"  heating games solved by step {T}: {rates}")

    print("\n== 3. Pooled by distinct game (repeats averaged first, every game weighted equally)")
    pools = {"all four series": names, "pool A only (HARD, SELFBANK, RULE-V2)": names[:3], "pool B only (REP)": ["REP"]}
    for title, ns in pools.items():
        print(title)
        for x, y in CONTRASTS:
            d = pooled(wins, x, y, ns)
            heat = {g: v for g, v in d.items() if task_type(g) == HEAT}
            rest = {g: v for g, v in d.items() if task_type(g) != HEAT}
            gap, gci = gap_ci(d, lambda g: task_type(g) == HEAT)
            print(f"  {x} - {y}")
            print(row("heating", heat))
            print(row("other types", rest))
            print(f"  {'heating minus other types':<28} {'':<15} {fmt(gap, gci)}")

    print("\n== 3b. Pool A, leaving out one series at a time (heating games)")
    for drop in names[:3]:
        keep = [s for s in names[:3] if s != drop]
        out = []
        for x, y in CONTRASTS:
            d = {g: v for g, v in pooled(wins, x, y, keep).items() if task_type(g) == HEAT}
            m, ci, _ = mean_ci(d)
            out.append(f"{x} - {y} {fmt(m, ci)}")
        print(f"  without {drop:<9} " + " | ".join(out))

    print("\n== 3c. Every task type against the rest, all four series pooled (heating was chosen after seeing these)")
    print(f"   last column: the type-minus-rest interval with Bonferroni for all 18 rows (z = {Z18:.3f})")
    for x, y in CONTRASTS:
        d = pooled(wins, x, y, names)
        print(f"  {x} - {y}")
        for t in TYPES:
            sub = {g: v for g, v in d.items() if task_type(g) == t}
            m, ci, k = mean_ci(sub)
            gap, gci = gap_ci(d, lambda g, t=t: task_type(g) == t)
            _, aci = gap_ci(d, lambda g, t=t: task_type(g) == t, Z18)
            print(f"    {t:<32} n={len(sub):<4} {fmt(m, ci)}   type minus rest {fmt(gap, gci)}"
                  f"   adjusted [{aci[0]:+.3f}, {aci[1]:+.3f}]")


if __name__ == "__main__":
    main()
