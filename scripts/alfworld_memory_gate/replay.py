"""Evaluate prospective memory-display rules by replaying published paired outcomes."""

import argparse
from collections import defaultdict
import csv
from dataclasses import dataclass
import hashlib
from io import StringIO
import json
from math import log2
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Case:
    study: str
    unit: str
    task_type: str
    floor: int
    best: float
    mean: float
    tokens: int
    no_memory: int
    with_memory: int

    @property
    def effect(self):
        return self.with_memory - self.no_memory

    @property
    def exact(self):
        return self.best == 1.0


def digest(data):
    return hashlib.sha256(data).hexdigest()


def stable(salt, key):
    return digest(f"{salt}/{key}".encode())


def load_cases(root, inputs):
    results = []
    used_units = set()
    for spec in inputs:
        path = root / spec["path"]
        blob = path.read_bytes()
        if digest(blob) != spec["sha256"]:
            raise ValueError(f"{path.name}: source digest differs from the frozen plan")
        rows = csv.DictReader(StringIO(blob.decode("utf-8-sig"), newline=""))
        by_arm = {"none": {}, spec["arm"]: {}}
        for row in rows:
            arm = row["arm"]
            if arm not in by_arm:
                continue
            if (row["seed"], row["cycle"], row["error"]) != ("0", "1", "0"):
                raise ValueError("An input arm contains a repeat or failed episode")
            if row["unit"] in by_arm[arm] or row["solved"] not in {"0", "1"}:
                raise ValueError("Duplicate or invalid published outcome")
            by_arm[arm][row["unit"]] = row
        candidates = set(by_arm[spec["arm"]])
        if candidates != set(by_arm["none"]) or len(candidates) != spec["pairs"]:
            raise ValueError("A published pair is absent or the expected cohort changed")
        if candidates & used_units:
            raise ValueError("An exact unit appears in multiple source studies")
        used_units.update(candidates)
        for unit in sorted(candidates):
            treated, control = by_arm[spec["arm"]][unit], by_arm["none"][unit]
            task_family = unit.split("/")[1]
            task_type = task_family.split("-", 1)[0]
            floor = int(task_family.rsplit("-", 1)[1])
            top, mean = float(treated["top1_similarity"]), float(treated["memory_similarity"])
            tokens = int(treated["memory_tokens"])
            if not (0 <= mean <= top <= 1 and tokens > 0):
                raise ValueError("Expected bounded overlaps and a positive candidate note length")
            results.append(
                Case(spec["study"], unit, task_type, floor, top, mean, tokens,
                     int(control["solved"]), int(treated["solved"]))
            )
    return results


def fold_for(floor, plan):
    return int(stable(plan["split_salt"], str(floor)), 16) % plan["folds"]


def split_cases(cases, study, fold, plan):
    train = [c for c in cases if c.study != study and fold_for(c.floor, plan) != fold]
    test = [c for c in cases if c.study == study and fold_for(c.floor, plan) == fold]
    if set(c.floor for c in train) & set(c.floor for c in test):
        raise ValueError("A scored floor plan appears in the fit partition")
    return train, test


def features(cases):
    return np.array([[c.best, c.mean, log2(c.tokens / 800)] for c in cases], dtype=float)


def ridge_scores(train, test, alpha):
    x = features(train)
    center = x.mean(axis=0)
    scale = x.std(axis=0)
    scale[scale == 0] = 1.0
    types = sorted({c.task_type for c in train})
    indicators = np.array([[float(c.task_type == t) for t in types] for c in train])
    matrix = np.column_stack((np.ones(len(train)), (x - center) / scale, indicators))
    penalty = np.eye(matrix.shape[1]) * alpha
    penalty[0, 0] = 0.0
    coef = np.linalg.solve(matrix.T @ matrix + penalty, matrix.T @ [c.effect for c in train])
    reference = np.array([0.5, 0.5, 0.0])
    return ((features(test) - reference) / scale) @ coef[1:4]


def fit_all(cases, studies, plan):
    scores = {}
    audit = []
    for study in studies:
        for fold in range(plan["folds"]):
            train, test = split_cases(cases, study, fold, plan)
            if not train or not test:
                raise ValueError(f"Empty fit or scoring split for {study}/{fold}")
            preds = ridge_scores(train, test, plan["ridge_alpha"])
            scores.update({c.unit: round(float(score), 12) for c, score in zip(test, preds)})
            audit.append({"study": study, "fold": fold, "fit_cases": len(train),
                          "scored_cases": len(test), "held_floorplans": len({c.floor for c in test})})
    if len(scores) != len(cases):
        raise ValueError("Expected exactly one score per case")
    return scores, audit


def allocate(cases, scores, plan):
    cells = defaultdict(list)
    for c in cases:
        cells[c.study, c.task_type, c.tokens // plan["memory_token_bin"]].append(c)
    selected = {"exact": {}, "mean_match": {}, "ridge": {}, "random": {}}
    for group in cells.values():
        quota = sum(c.exact for c in group)
        for name, value in (("mean_match", lambda c: c.mean), ("ridge", lambda c: scores[c.unit])):
            ranked = sorted(group, key=lambda c: (-value(c), stable(plan["tie_salt"], c.unit)))
            selected[name].update({c.unit: int(rank < quota) for rank, c in enumerate(ranked)})
        selected["exact"].update({c.unit: int(c.exact) for c in group})
        selected["random"].update({c.unit: quota / len(group) for c in group})
    return selected, cells


def mean(values):
    return float(np.mean(values))


def cluster_interval(cases, effects, plan):
    groups = defaultdict(list)
    for case, effect in zip(cases, effects):
        groups[case.floor].append(float(effect))
    totals = np.array([sum(v) for _, v in sorted(groups.items())])
    sizes = np.array([len(v) for _, v in sorted(groups.items())])
    rng = np.random.default_rng(plan["bootstrap_seed"])
    draws = rng.integers(len(groups), size=(plan["bootstrap_samples"], len(groups)))
    comparisons = 100.0 * totals[draws].sum(axis=1) / sizes[draws].sum(axis=1)
    return [float(x) for x in np.quantile(comparisons, [0.025, 0.975])]


def summarize(cases, selected, plan):
    control = [selected["random"][c.unit] for c in cases]
    reference_tokens = mean([r * c.tokens for r, c in zip(control, cases)])
    always_tokens = mean([c.tokens for c in cases])
    result = {
        "n": len(cases), "floorplans": len({c.floor for c in cases}),
        "solved_none": sum(c.no_memory for c in cases),
        "solved_always": sum(c.with_memory for c in cases),
        "random_expected_solved": sum(c.no_memory + w * c.effect for w, c in zip(control, cases)),
        "random_expected_note_tokens_per_game": reference_tokens,
        "always_note_tokens_per_game": always_tokens,
        "policies": {},
    }
    for name in ("exact", "mean_match", "ridge"):
        weights = [selected[name][c.unit] for c in cases]
        within_budget = [(w - r) * c.effect for w, r, c in zip(weights, control, cases)]
        vs_always = [(w - 1) * c.effect for w, c in zip(weights, cases)]
        tokens = mean([w * c.tokens for w, c in zip(weights, cases)])
        result["policies"][name] = {
            "shown": sum(weights),
            "solved": sum(c.no_memory + w * c.effect for w, c in zip(weights, cases)),
            "note_tokens_per_game": tokens,
            "note_token_delta_vs_random_pct": 100 * (tokens / reference_tokens - 1),
            "note_token_savings_vs_always_pct": 100 * (1 - tokens / always_tokens),
            "pp_vs_random_expected": 100 * mean(within_budget),
            "ci95_pp_vs_random_expected": cluster_interval(cases, within_budget, plan),
            "pp_vs_always": 100 * mean(vs_always),
            "ci95_pp_vs_always": cluster_interval(cases, vs_always, plan),
        }
    return result


def decide(reports, pooled, plan):
    main = plan["predictive_pilot"]
    efficiency = plan["efficiency_pilot"]
    ridge = pooled["policies"]["ridge"]
    exact = pooled["policies"]["exact"]
    primary_checks = {
        "positive_in_every_study": all(row["policies"]["ridge"]["pp_vs_random_expected"] > 0
                                       for row in reports.values()),
        "practical_pooled_gain": ridge["pp_vs_random_expected"] >= main["min_pooled_gain_pp"],
        "positive_cluster_lower": ridge["ci95_pp_vs_random_expected"][0] > 0,
        "similar_token_budget_in_each_study": all(
            abs(row["policies"]["ridge"]["note_token_delta_vs_random_pct"])
            <= main["max_abs_token_budget_difference_pct"] for row in reports.values()
        ),
    }
    efficiency_checks = {
        "saves_at_least_budget_in_each_study": all(
            row["policies"]["exact"]["note_token_savings_vs_always_pct"]
            >= efficiency["min_note_token_savings_pct"] for row in reports.values()
        ),
        "each_study_point_in_margin": all(
            row["policies"]["exact"]["pp_vs_always"] >= -efficiency["max_loss_pp"]
            for row in reports.values()
        ),
        "pooled_cluster_lower_above_margin": exact["ci95_pp_vs_always"][0] > -efficiency["max_loss_pp"],
    }
    return {
        "predictive_checks": primary_checks, "predictive_pilot_qualified": all(primary_checks.values()),
        "efficiency_checks": efficiency_checks, "efficiency_pilot_qualified": all(efficiency_checks.values()),
    }


def run(plan, root=ROOT):
    cases = load_cases(root, plan["sources"])
    studies = [spec["study"] for spec in plan["sources"]]
    scores, audit = fit_all(cases, studies, plan)
    selected, cells = allocate(cases, scores, plan)
    reports = {s: summarize([c for c in cases if c.study == s], selected, plan) for s in studies}
    pooled = summarize(cases, selected, plan)
    return {
        "study_id": plan["study_id"], "source_pairs": sum(spec["pairs"] for spec in plan["sources"]),
        "split_audit": audit, "match_cells": len(cells),
        "switchable_match_cells": sum(0 < sum(c.exact for c in group) < len(group)
                                      for group in cells.values()),
        "studies": reports, "pooled": pooled,
        "decision": decide(reports, pooled, plan), "model_calls": 0, "paid_api_usd": 0,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out", type=Path)
    mode.add_argument("--verify", type=Path)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_bytes())
    result = run(plan)
    if args.verify:
        if result != json.loads(args.verify.read_bytes()):
            raise SystemExit("Replay differs from the recorded result")
        print(f"Verified {result['source_pairs']} paired cases and both qualification decisions.")
    else:
        with args.out.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(result, handle, indent=2)
            handle.write("\n")
        print(json.dumps(result["decision"], indent=2))


if __name__ == "__main__":
    main()
