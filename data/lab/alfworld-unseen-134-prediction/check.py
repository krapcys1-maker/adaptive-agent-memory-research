"""Recompute the test of the frozen prediction from the two per_episode.csv files and compare it with prediction.json.
Standard library only:

    python data/lab/alfworld-unseen-134-prediction/check.py

The test (tools/alfworld_ladder/rule_v2/UNSEEN_PLAN.md): per game, the lead of matching examples over the task-type rule
within 20 steps, averaged over the two models; mean in the cooling and heating games minus mean in the other games; 95%
interval, the wider of two (games independent, or grouped by goal and room). Also printed, not compared with the report:
the same contrast for random examples of the same task type, and the 50-step contrast."""
import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import NormalDist

HERE = Path(__file__).resolve().parent
NEEDED = ("pick_cool_then_place_in_recep", "pick_heat_then_place_in_recep")


def t_quantile(p, df):
    z = NormalDist().inv_cdf(p)
    return (z + (z ** 3 + z) / (4 * df) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * df ** 2)
            + (3 * z ** 7 + 19 * z ** 5 + 17 * z ** 3 - 15 * z) / (384 * df ** 3))


def lead(model_dir, arm, lim):
    col = "solved" if lim == 20 else "won"
    w = defaultdict(lambda: defaultdict(int))
    tasks = set()
    for r in csv.DictReader(open(HERE.parent / model_dir / "per_episode.csv", encoding="utf-8")):
        tasks.add(r["task"])
        if r[col] == "1" and (lim == 20 or r["won"] == "1"):
            w[r["task"]][r["arm"]] += 1
    tasks = sorted(tasks)
    return {t: (w[t][arm] - w[t]["type_rule"]) / 3 for t in tasks}


def two_groups(d):
    side = {t: t.split("/")[1].split("-")[0] in NEEDED for t in d}
    n = {k: sum(s is k for s in side.values()) for k in (True, False)}
    mean = {k: sum(v for t, v in d.items() if side[t] is k) / n[k] for k in n}
    half = 0.0
    for by in (lambda t: t, lambda t: t.split("/")[1]):
        g = defaultdict(float)
        for t, v in d.items():
            g[by(t)] += (1 if side[t] else -1) * (v - mean[side[t]]) / n[side[t]]
        q = len(g)
        half = max(half, t_quantile(0.975, q - 1) * math.sqrt(q / (q - 1) * sum(x * x for x in g.values())))
    diff = mean[True] - mean[False]
    return diff, [diff - half, diff + half], mean


def main():
    rep = json.load(open(HERE / "prediction.json", encoding="utf-8"))["test"]
    models = ("alfworld-unseen-134-qwen3-4b", "alfworld-unseen-134-qwen35-9b")
    out = {}
    for arm, lim in (("retrieved_task", 20), ("random_same_type", 20), ("retrieved_task", 50)):
        per = [lead(m, arm, lim) for m in models]
        d = {t: (per[0][t] + per[1][t]) / 2 for t in per[0]}
        out[(arm, lim)] = two_groups(d)
        diff, ci, mean = out[(arm, lim)]
        print(f"{arm} - rule, {lim} steps: needed {mean[True]:+.4f}, elsewhere {mean[False]:+.4f}, difference {diff:+.4f} [{ci[0]:+.4f}, {ci[1]:+.4f}]")
    diff, ci, mean = out[("retrieved_task", 20)]
    for a, b in ((diff, rep["diff"]), (ci[0], rep["ci"][0]), (ci[1], rep["ci"][1]), (mean[True], rep["lead_examples_needed"]),
                 (mean[False], rep["lead_elsewhere"])):
        if abs(a - b) > 0.0002:
            raise SystemExit(f"check failed: {a:.4f} != {b}")
    print("the test of the prediction agrees with prediction.json")


if __name__ == "__main__":
    main()
