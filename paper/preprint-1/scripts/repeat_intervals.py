"""Intervals that the packages publish and that the build once copied, computed again from the public files.

1. The laboratory's process criterion (counts of format errors per step, treatment minus placebo) of every laboratory
   package: one generator per program, `random.Random(20261116)`; the treatments in the order of the protocol; 2,000
   resamples of the games with a placebo partner, the same draws for every count; sum of the count over sum of the steps;
   order statistics 50 and 1,949, counted from zero. Where a count is missing for some games, a generator of its own
   (`"20261116:<treatment>:<count>"`) draws from the complete pairs; the early programs counted a missing value as 0.
2. All 13 intervals of the registered EM7 analysis, in the registered order of the games
   (`tools/api_studies/textcraft/data/units.json`): `random.Random(20261202)`, a fresh generator per contrast, 10,000
   resamples, linear interpolation at the 2.5% and 97.5% points.
3. The three planned intervals of K1: mean of three trials per task, paired t interval at level 1 - 0.05/3.
4. The prediction test of the second confirmation on each Qwen model alone, with the method of the package's check.py.

`build()` writes its checks to derived/CHECKS-repeat-intervals.md; a failed check is passed on, so that the build fails."""
import collections
import csv
import json
import math
import random
import sys
import types
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
LAB = ROOT / "data/lab"
EM7 = LAB / "autolab-textcraft-m5-em7"
UNITS = ROOT / "tools/api_studies/textcraft/data/units.json"
K1 = LAB / "aamr-k1"
PREDICTION = "data/lab/alfworld-unseen-134-prediction"
FORMAT = ("untagged_not_truncated", "truncated", "empty_retries")


def input_files():
    return [p.relative_to(ROOT).as_posix() for p in
            [*sorted(LAB.glob("autolab-*/knowledge.jsonl")), *sorted(LAB.glob("autolab-*/per_unit.csv")),
             EM7 / "registered_analysis.json", UNITS, *sorted((K1 / "eval").glob("S*.jsonl"))]]


def number(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def rows(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def process_intervals(by, treatments, counts, missing_as_zero, seed=20261116, reps=2000):
    rng, out = random.Random(seed), {}
    for arm in treatments:
        games = sorted(set(by[arm]) & set(by["placebo"]))
        place = {g: i for i, g in enumerate(games)}
        shared = np.array([[place[rng.choice(games)] for _ in games] for _ in range(reps)])
        for name in counts[arm]:
            def pair(r):
                v = number(r.get(name))
                return (0.0, float(r["steps"])) if v is None and missing_as_zero else None if v is None else (v, float(r["steps"]))
            pairs = {g: (pair(by[arm][g]), pair(by["placebo"][g])) for g in games}
            full = [g for g in games if None not in pairs[g]]
            if not full:
                continue
            draws = shared
            if len(full) < len(games):
                own, at = random.Random(f"{seed}:{arm}:{name}"), {g: i for i, g in enumerate(full)}
                draws = np.array([[at[own.choice(full)] for _ in full] for _ in range(reps)])
            x, n, y, m = (np.array([pairs[g][i][j] for g in full]) for i, j in ((0, 0), (0, 1), (1, 0), (1, 1)))

            def rate(a, b):
                return np.divide(a, b, out=np.zeros_like(a), where=b != 0)
            sums = [v[draws].sum(axis=1) for v in (x, n, y, m)]
            boot = np.sort(rate(sums[0], sums[1]) - rate(sums[2], sums[3]))
            point = (x.sum() / n.sum() if n.sum() else 0) - (y.sum() / m.sum() if m.sum() else 0)
            out[arm, name] = [round(float(v), 4) for v in (point, boot[50], boot[1949])]
    return out


def process(be, out):
    same = total = programs = 0
    absent, wrong = collections.Counter(), []
    for path in sorted(LAB.glob("autolab-*/knowledge.jsonl")):
        objects = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
        audits = [o for o in objects if o["kind"] == "audit" and "measurement_sensitivity" in o["payload"].get("checks", {})]
        if not audits:
            continue
        balance = audits[-1]["payload"]["checks"]["measurement_sensitivity"]["process_balance"]["per_arm"]
        treatments = [o for o in objects if o["kind"] == "protocol"][-1]["payload"]["treatments"]
        by = collections.defaultdict(dict)
        table = rows(path.parent / "per_unit.csv")
        for r in table:
            if r.get("seed", "0") in ("", "0") and number(r.get("steps")) is not None:
                by[r["arm"]][r["unit"]] = r
        theirs, counts = {}, {a: [] for a in treatments}
        for a in treatments:
            for name, v in balance[a].items():
                if not v.get("ci"):
                    continue
                total += 1
                if name not in table[0]:
                    absent[name] += 1
                    continue
                counts[a].append(name)
                theirs[a, name] = [v["diff"], *v["ci"]]
        best = None
        for zero in (False, True):
            ours = process_intervals(by, treatments, counts, zero)
            bad = [k for k in theirs if ours.get(k) != theirs[k]]
            if best is None or len(bad) < len(best):
                best = bad
            if not bad:
                break
        programs += 1
        same += len(theirs) - len(best)
        wrong += [(path.parent.name, *k) for k in best]
    out["Repeat/process/all"], out["Repeat/process/same"], out["Repeat/process/programs"] = str(total), str(same), str(programs)
    out["Repeat/process/absent"] = str(sum(absent.values()))
    be.check("process criterion: every interval whose count is in the public tables is repeated to the published four places",
             not wrong and same and same + sum(absent.values()) == total,
             f"{same} of {total} in {programs} programs; not in the public tables: {dict(absent)}; different: {wrong[:5]}")


def em7(be, out):
    given = json.loads((EM7 / "registered_analysis.json").read_text(encoding="utf-8"))["result"]
    runs = {(r["unit"].split("~", 1)[1], r["arm"]): r for r in rows(EM7 / "per_unit.csv")}
    played = {u for u, _ in runs}
    order = [u["unit"] for u in json.loads(UNITS.read_text(encoding="utf-8")) if u["unit"] in played]
    wanted = [(given[k], "won", None) for k in ("primary", "co_primary", "content")]
    wanted += [(v, "won", None) for v in given["descriptive"].values() if isinstance(v, dict)]
    wanted += [(v, "format", None) for v in given["process"].values() if isinstance(v, dict)]
    wanted += [(v, "won", part) for part, d in given["leakage_breakdown"].items() for v in d.values() if isinstance(v, dict)]

    def belongs(u, part):
        tree, twin = (number(runs[u, "experience_memory"][k]) or 0 for k in ("target_in_shown_tree", "twin_recipe"))
        return part is None or {"target_in_shown_tree": tree > 0, "twin_recipe": twin > 0, "neither": tree <= 0 and twin <= 0}[part]

    def percentile(v, q):
        i = q * (len(v) - 1)
        j = int(i)
        return v[j] + (v[min(j + 1, len(v) - 1)] - v[j]) * (i - j)
    bad = []
    for v, kind, part in wanted:
        a, b = v["contrast"].split(" - ")
        games = [u for u in order if belongs(u, part)]
        rng, n = random.Random(20261202), len(games)
        draws = np.array([[rng.randrange(n) for _ in range(n)] for _ in range(10000)])
        if kind == "won":
            d = np.array([int(runs[u, a]["solved"]) - int(runs[u, b]["solved"]) for u in games])
            point, boot = d.sum() / n, d[draws].sum(axis=1) / n
        else:
            cols = [np.array([f(runs[u, arm]) for u in games]) for arm in (a, b)
                    for f in (lambda r: sum(int(r[k]) for k in FORMAT), lambda r: int(r["steps"]))]
            s = [c[draws].sum(axis=1) for c in cols]
            point, boot = cols[0].sum() / cols[1].sum() - cols[2].sum() / cols[3].sum(), s[0] / s[1] - s[2] / s[3]
        boot = sorted(boot.tolist())
        if max(abs(x - y) for x, y in zip((point, percentile(boot, .025), percentile(boot, .975)), (v["diff"], *v["ci"]))) > 1e-9:
            bad.append((v["contrast"], part))
    out["Repeat/EMseven/n"] = str(len(wanted) - len(bad))
    be.check("EM7: every interval of the registered analysis is repeated to 1e-9 in the registered order of the games",
             len(order) == len(played) == given["n_units"] and len(wanted) == 13 and not bad, f"{len(wanted) - len(bad)} of {len(wanted)}; different: {bad}")


def t_quantile(p, df):
    """Quantile of Student's t by bisection on Simpson's rule."""
    c = math.exp(math.lgamma((df + 1) / 2) - math.lgamma(df / 2)) / math.sqrt(df * math.pi)

    def upper(x, n=2000):
        h = x / n
        f = [c * (1 + (i * h) ** 2 / df) ** (-(df + 1) / 2) for i in range(n + 1)]
        return 0.5 + h / 3 * (f[0] + f[-1] + 4 * sum(f[1:-1:2]) + 2 * sum(f[2:-1:2]))
    lo, hi = 0.0, 50.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if upper(mid) < p else (lo, mid)
    return (lo + hi) / 2


def k1_intervals():
    """{second arm: (difference, [low, high])} in points, memory minus placebo (P), other domain (X), same domain (S)."""
    won = collections.defaultdict(int)
    for part in ("S1", "S2", "S3"):
        for x in (K1 / "eval" / f"{part}.jsonl").read_text(encoding="utf-8").splitlines():
            r = json.loads(x)
            won[r["task"], r["arm"]] += r["solved"]
    tasks, out = sorted({t for t, _ in won}), {}
    q = t_quantile(1 - 0.05 / 6, len(tasks) - 1)
    for b in "PXS":
        d = [100 * (won[t, "M"] - won[t, b]) / 3 for t in tasks]
        m = sum(d) / len(d)
        half = q * math.sqrt(sum((v - m) ** 2 for v in d) / (len(d) - 1) / len(d))
        out[b] = m, [m - half, m + half]
    return out


def prediction(be):
    import unseen_games
    check = unseen_games.load("aamr_unseen_prediction_repeat", PREDICTION + "/check.py")
    given = json.loads((ROOT / PREDICTION / "prediction.json").read_text(encoding="utf-8"))["each_model_alone"]
    for model, folder in (("qwen3-4b", "alfworld-unseen-134-qwen3-4b"), ("qwen3.5-9b", "alfworld-unseen-134-qwen35-9b")):
        diff, ci, _ = check.two_groups(check.lead(folder, "retrieved_task", 20))
        be.check(f"second confirmation: the prediction test on {model} alone equals prediction.json",
                 all(abs(a - b) <= 6e-5 for a, b in zip((diff, *ci), (given[model]["diff"], *given[model]["ci"]))),
                 f"{diff:+.5f} [{ci[0]:+.5f}, {ci[1]:+.5f}]")


def run(be):
    out = {}
    process(be, out)
    em7(be, out)
    prediction(be)
    text = (K1 / "README.md").read_text(encoding="utf-8").replace("\u2212", "-").replace("\u2013", "-")
    ours = {b: f"| M - {b} | {m:+.1f} | [{lo:.1f}; {hi:.1f}] |" for b, (m, (lo, hi)) in k1_intervals().items()}
    be.check("K1: the three planned intervals computed from the public eval files equal its README",
             all(v in text for v in ours.values()), "; ".join(ours.values()).replace("|", ""))
    return out


def build(be):
    checks = []
    out = run(types.SimpleNamespace(check=lambda name, ok, detail="": checks.append((name, bool(ok), detail))))
    lines = ["# Checks of the published intervals that are computed again from the public files", "",
             "Written by `scripts/repeat_intervals.py`; not counted in `CHECKS.md`.", "",
             f"{sum(ok for _, ok, _ in checks)} of {len(checks)} checks passed.", "", "| Passed | Check | Detail |", "|---|---|---|"]
    lines += [f"| {'yes' if ok else '**NO**'} | {name} | {detail} |" for name, ok, detail in checks]
    (ROOT / "paper/preprint-1/derived/CHECKS-repeat-intervals.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    for name, ok, detail in checks:
        if not ok:
            be.check(name, False, detail)
    return out


if __name__ == "__main__":
    failed = []
    print(run(types.SimpleNamespace(check=lambda name, ok, detail="": (print("ok " if ok else "NO ", name, "|", detail), ok or failed.append(name)))))
    sys.exit(bool(failed))
