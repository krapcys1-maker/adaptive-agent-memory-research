"""Recompute the numbers of this folder from the records and compare them with result.json (made by
tools/alfworld_ladder/rule_v2/src/place_analysis.py). Standard library only:

    python data/lab/alfworld-place-or-procedure-134-luna/check.py

The rules are those of tools/alfworld_ladder/rule_v2/PLACE_PLAN.md. The unit is a game. Per game and arm, the share of
the three repeats won within 20 steps; a contrast is the mean over the 134 games of the per-game difference, with the
wider of two intervals: games independent (t, n - 1) and games grouped by family (goal and room, t, families - 1). The
gate and the extra arm use 95%, PLACE, PROC and DOM 97.5%. The code is written again and does not import the analysis.
"""
import json
import math
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARMS = ("none", "placebo", "full", "masked", "stale", "places_only")
LIMIT, TOL = 20, 0.00006


def fail(msg):
    raise SystemExit(f"check failed: {msg}")


def lines(name):
    with open(HERE / name, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def _tiny(v):
    return v if abs(v) > 1e-300 else 1e-300


def _betacf(a, b, x):
    """Continued fraction of the incomplete beta function (modified Lentz)."""
    c, d = 1.0, 1.0 / _tiny(1.0 - (a + b) * x / (a + 1.0))
    h = d
    for m in range(1, 400):
        m2 = 2 * m
        for aa in (m * (b - m) * x / ((a + m2 - 1) * (a + m2)), -(a + m) * (a + b + m) * x / ((a + m2) * (a + m2 + 1))):
            d = 1.0 / _tiny(1.0 + aa * d)
            c = _tiny(1.0 + aa / c)
            h *= d * c
    return h


def _ibeta(a, b, x):
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    lb = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)
    if x < (a + 1) / (a + b + 2):
        return math.exp(lb) * _betacf(a, b, x) / a
    return 1 - math.exp(lb) * _betacf(b, a, 1 - x) / b


def t_cdf(t, df):
    p = 0.5 * _ibeta(df / 2, 0.5, df / (df + t * t))
    return 1 - p if t > 0 else p


def t_ppf(q, df):
    lo, hi = 0.0, 50.0
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if t_cdf(mid, df) < q else (lo, mid)
    return (lo + hi) / 2


def family(task):
    return task.split("/")[1]


def contrast(pg, a, b, level):
    d = {t: v[a] - v[b] for t, v in pg.items()}
    n, mean = len(d), sum(d.values()) / len(d)
    se_g = math.sqrt(sum((x - mean) ** 2 for x in d.values()) / (n - 1)) / math.sqrt(n)
    fam = defaultdict(float)
    for t, x in d.items():
        fam[family(t)] += x - mean
    g = len(fam)
    se_c = math.sqrt(g / (g - 1) * sum(v * v for v in fam.values())) / n
    q = 0.5 + level / 2
    hw = max(t_ppf(q, n - 1) * se_g, t_ppf(q, g - 1) * se_c)
    return {"mean": mean, "low": mean - hw, "high": mean + hw}


def per_game(recs):
    """{task: {arm: share of repeats won within LIMIT}}; one record per (task, arm, repeat), three repeats."""
    by = defaultdict(lambda: defaultdict(dict))
    for r in recs:
        rep, task = r["unit"].split("~", 1)
        if rep in by[task][r["arm"]]:
            fail(f"two records of {task} {r['arm']} {rep}")
        by[task][r["arm"]][rep] = int(r["metrics"]["won"] and r["metrics"]["won_step"] <= LIMIT)
        if bool(r["solved"]) != bool(by[task][r["arm"]][rep]):
            fail(f"solved does not match won within {LIMIT}: {r['unit']} {r['arm']}")
    out = {}
    for task, arms in by.items():
        for arm, reps in arms.items():
            if sorted(reps) != ["pp1", "pp2", "pp3"]:
                fail(f"{task} {arm} has repeats {sorted(reps)}")
        out[task] = {arm: sum(reps.values()) / 3 for arm, reps in arms.items()}
    return out


def same(name, mine, theirs):
    for k in ("mean", "low", "high"):
        if abs(mine[k] - theirs[k]) > TOL:
            fail(f"{name} {k}: recomputed {mine[k]:.5f}, result.json {theirs[k]:.5f}")
    print(f"  {name:28s} {mine['mean'] * 100:+6.1f} [{mine['low'] * 100:+6.1f}, {mine['high'] * 100:+6.1f}]  matches")


def replayed(recs, replay_name):
    rp = lines(replay_name)
    if len(rp) != len(recs) or not all(x["same"] for x in rp):
        fail(f"{replay_name}: {len(rp)} replay lines for {len(recs)} records, or one differs")


def main():
    res = json.loads((HERE / "result.json").read_text(encoding="utf-8"))
    main_recs = lines("records.jsonl")
    if len(main_recs) != 2412 or any("error" in r for r in main_recs):
        fail("records.jsonl must hold the 2412 good records")
    replayed(main_recs, "records.jsonl.replay.jsonl")
    pg = per_game(main_recs)
    if len(pg) != 134 or any(set(v) != set(ARMS) for v in pg.values()):
        fail("the main run is not 134 games x 6 arms")
    m = res["main"]
    for arm in ARMS:
        wins = sum(v[arm] for v in pg.values())
        if abs(wins - m["wins_within_primary"][arm]) > 1e-3:
            fail(f"wins of {arm}: {wins} against {m['wins_within_primary'][arm]}")
    print("main run, 134 games x 6 arms x 3 repeats, all replayed")
    for name, a, b, lvl in (("gate_full_minus_none", "full", "none", 0.95),
                            ("gate_full_minus_placebo", "full", "placebo", 0.95),
                            ("PLACE", "full", "masked", 0.975), ("PROC", "full", "places_only", 0.975),
                            ("DOM", "masked", "places_only", 0.975),
                            ("masked_minus_placebo", "masked", "placebo", 0.975),
                            ("places_only_minus_placebo", "places_only", "placebo", 0.975)):
        same(name, contrast(pg, a, b, lvl), m[name])

    sk = lines("skeleton.records.jsonl")
    if len(sk) != 402 or any("error" in r or r["arm"] != "skeleton" for r in sk):
        fail("skeleton.records.jsonl must hold the 402 skeleton records")
    replayed(sk, "skeleton.records.jsonl.replay.jsonl")
    pgs = per_game(sk)
    for t in pg:
        pg[t]["skeleton"] = pgs[t]["skeleton"]
    s = res["skeleton"]["primary"]
    print("extra arm skeleton, 134 games x 3 repeats, all replayed")
    for name, a, b in (("skeleton_minus_none", "skeleton", "none"), ("skeleton_minus_placebo", "skeleton", "placebo"),
                       ("full_minus_skeleton", "full", "skeleton")):
        same(name, contrast(pg, a, b, 0.95), s["contrasts"][name])
    print("all numbers match")


if __name__ == "__main__":
    main()
