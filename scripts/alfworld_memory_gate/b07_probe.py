"""Replay the frozen display rules once on the published B07 hardware check."""

from collections import defaultdict
import csv
from io import StringIO
import json
from pathlib import Path
import sys

from replay import ROOT, Case, allocate, digest, fold_for, load_cases, ridge_scores, summarize


def run(plan):
    origin = (ROOT / plan["parent_plan"]).read_bytes()
    if digest(origin) != plan["parent_plan_sha256"]:
        raise ValueError("The original screen changed")
    fit_plan = json.loads(origin)
    training = load_cases(ROOT, fit_plan["sources"])
    families = {c.unit.split("/")[1] for c in training}
    raw = (ROOT / plan["source"]).read_bytes()
    if digest(raw) != plan["source_sha256"]:
        raise ValueError("The published reference cell changed")

    pairs = defaultdict(dict)
    for row in csv.DictReader(StringIO(raw.decode("utf-8-sig"), newline="")):
        if row["arm"] not in ("none", "retrieved_task"):
            continue
        if row["seed"] != plan["seed"] or row["arm"] in pairs[row["task"]] or row["solved"] not in {"0", "1"}:
            raise ValueError("Expected distinct binary outcomes at the frozen seed")
        pairs[row["task"]][row["arm"]] = row
    if len(pairs) != plan["expected_pairs"] or any(len(pair) != 2 for pair in pairs.values()):
        raise ValueError("The published B07 record is incomplete")

    eligible = []
    overlap = []
    for task, pair in sorted(pairs.items()):
        family = task.split("/")[1]
        if family in families:
            overlap.append(task)
            continue
        row = pair["retrieved_task"]
        eligible.append(Case(
            "b07", task, family.split("-", 1)[0], int(family.rsplit("-", 1)[1]),
            float(row["top1_similarity"]), float(row["memory_similarity"]), int(row["memory_tokens"]),
            int(pair["none"]["solved"]), int(row["solved"]),
        ))
    if len(eligible) != plan["expected_family_disjoint_pairs"]:
        raise ValueError("Unexpected overlap between the distinct published source arms")

    predictions = {}
    for fold in range(fit_plan["folds"]):
        train = [c for c in training if fold_for(c.floor, fit_plan) != fold]
        test = [c for c in eligible if fold_for(c.floor, fit_plan) == fold]
        if test:
            if {c.floor for c in train} & {c.floor for c in test}:
                raise ValueError("A B07 floor plan appears in the fit")
            values = ridge_scores(train, test, fit_plan["ridge_alpha"])
            predictions.update({c.unit: round(float(score), 12) for c, score in zip(test, values)})
    selected, cells = allocate(eligible, predictions, fit_plan)
    summary = summarize(eligible, selected, fit_plan)
    return {
        "study_id": plan["study_id"], "excluded_overlapping_family": len(overlap),
        "eligible": len(eligible), "switchable_tasks": sum(
            len(group) for group in cells.values() if 0 < sum(c.exact for c in group) < len(group)
        ),
        "results": summary, "purpose": "small retrospective transfer check",
        "model_calls": 0, "paid_api_usd": 0,
    }


if __name__ == "__main__":
    path = Path(sys.argv[1])
    print(json.dumps(run(json.loads(path.read_bytes())), indent=2))
