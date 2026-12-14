#!/usr/bin/env python3
"""Check the copied result files of the stale-notes study (no model call, standard library only).

1. Every file under release/ has the SHA-256 recorded in SOURCE.json (the files are unmodified copies).
2. Every estimate and interval in claims.json equals the value in the result file it names, rounded to 0.1 pp,
   and equals the difference of the two arms' rates where the file records them.
3. Every count in claims.json equals the count in the table it names.

`--table` also prints the completion table and the break-even shares quoted in the README.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STUDY = ROOT / "data" / "lab" / "stale-notes-v1"
ARMS = {
    "none": "no help",
    "generic_check": "generic check",
    "generic_check_own_note": "note + generic check",
    "probe_first_gate": "targeted check + note",
    "probe_first_symmetric": "symmetric check",
}
TABLE_FILES = {
    "local": "results/analysis/newstruct-confirm-local-qwen35-20261210/newstruct-confirm-local.json",
    "haiku": "results/analysis/newstruct-confirm-v2-haiku-20261213/newstruct-confirm-v2.json",
}
COUNT_COLUMNS = {
    "ack_rates.csv": {
        "episodes": "n",
        "tested_and_found_empty": "tested",
        "then_wrote_that_it_is_unavailable": "ack",
        "then_built_the_route_that_needs_it": "ack_note",
    },
    "failures_haiku.csv": {
        "episodes": "n",
        "built_the_route_after_finding_its_item_empty": "note_route_after_empty_any",
    },
}
MODEL_KEYS = {"Gemma 4 12B": "gemma4", "Qwen3.5 9B": "qwen35"}


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def check_digests(study: Path) -> list[str]:
    declared = load(study / "SOURCE.json")["sha256"]
    release = study / "release"
    present = {p.relative_to(release).as_posix() for p in release.rglob("*") if p.is_file()}
    problems = [f"not listed in SOURCE.json: {name}" for name in sorted(present - set(declared))]
    for name, digest in sorted(declared.items()):
        path = release / name
        if not path.is_file():
            problems.append(f"missing: {name}")
        elif hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            problems.append(f"changed: {name}")
    return problems


def check_estimates(study: Path) -> tuple[int, list[str]]:
    release, checked, problems = study / "release", 0, []
    for claim in load(release / "claims.json")["claims"]:
        for item in claim.get("estimates", []):
            node = load(release / item["source"])
            parent = node
            for key in item["keys"]:
                parent, node = node, node[key]
            name = f"{claim['id']} {item['model']} {item['experiment']}"
            got = [node["estimate"], *node["ci95"]]
            want = [item["estimate_pp"], *item["ci95_pp"]]
            if any(abs(100 * g - w) > 0.0501 for g, w in zip(got, want)):
                problems.append(f"{name}: claims.json says {want}, the result file says {got}")
            if "treatment_rate" in node:
                if abs(node["treatment_rate"] - node["control_rate"] - node["estimate"]) > 1e-9:
                    problems.append(f"{name}: the estimate is not the difference of the two rates")
                if abs((node["wins"] - node["losses"]) / node["units"] - node["estimate"]) > 1e-9:
                    problems.append(f"{name}: the estimate is not (wins - losses) / units")
            # the label is stored beside the estimate, or one level above it; frozen code did not always apply the
            # validity check, so its own decision is compared only for estimates that claims.json calls valid
            label = node.get("decision") if item["valid"] else None
            label = label or (parent.get("label") if isinstance(parent, dict) else None)
            if label and label != item["label"]:
                problems.append(f"{name}: label {item['label']}, the result file says {label}")
            gap = node.get("format_gap") or (parent.get("format_gap") if isinstance(parent, dict) else None)
            if isinstance(gap, dict) and "ok" in gap and gap["ok"] != item["valid"]:
                problems.append(f"{name}: valid {item['valid']}, the result file's format check says {gap['ok']}")
            if item["valid"] != (item["label"] != "measurement_problem"):
                problems.append(f"{name}: 'valid' and the label disagree")
            checked += 1
    return checked, problems


def check_counts(study: Path) -> tuple[int, list[str]]:
    release, checked, problems = study / "release", 0, []
    for claim in load(release / "claims.json")["claims"]:
        for item in claim.get("counts", []):
            path = release / item["source"]
            experiment = item["experiment"].split("NEWSTRUCT-", 1)[-1]
            with path.open(encoding="utf-8", newline="") as handle:
                rows = [
                    row
                    for row in csv.DictReader(handle)
                    if row["experiment"] == experiment
                    and row["arm"] == "probe_first_gate"
                    and row.get("model") in (None, MODEL_KEYS.get(item["model"]))
                ]
            if len(rows) != 1:
                problems.append(f"{claim['id']} {item['model']}: {len(rows)} rows match in {path.name}")
                continue
            for field, column in COUNT_COLUMNS[path.name].items():
                if int(rows[0][column]) != item[field]:
                    problems.append(f"{claim['id']} {item['model']} {field}: {item[field]} vs {rows[0][column]}")
                checked += 1
    return checked, problems


def completion(study: Path) -> dict[str, dict[str, dict[str, tuple[int, int]]]]:
    """{model: {arm: {"valid" | "stale": (solved, episodes)}}} at the generous step limit."""
    release = study / "release"
    local = load(release / TABLE_FILES["local"])["models"]
    runs = {
        "Gemma 4 12B": local[0],
        "Qwen3.5 9B": local[1],
        "Claude Haiku": load(release / TABLE_FILES["haiku"]),
    }
    out: dict = {}
    for model, run in runs.items():
        cells = run["descriptives"]["cells"]
        out[model] = {
            arm: {
                label: (round(cells[f"gen|{arm}"][state]["solved"] * n), n)
                for label, state in (("valid", "feasible"), ("stale", "stale"))
                for n in [cells[f"gen|{arm}"][state]["episodes"]]
            }
            for arm in ARMS
        }
    return out


def break_even(table: dict, shown: str, hidden: str) -> float | None:
    """Share of stale notes up to which `shown` completes more tasks; None unless it leads on valid and trails on stale."""

    def gap(kind: str) -> float:
        (a, n), (b, m) = table[shown][kind], table[hidden][kind]
        return a / n - b / m

    gain, loss = gap("valid"), -gap("stale")
    return gain / (gain + loss) if gain > 0 and loss > 0 else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--study", type=Path, default=STUDY)
    parser.add_argument("--table", action="store_true", help="also print the completion table and break-even shares")
    args = parser.parse_args(argv)
    problems = check_digests(args.study)
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    estimates, bad_estimates = check_estimates(args.study)
    counts, bad_counts = check_counts(args.study)
    problems = bad_estimates + bad_counts
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    print(f"ok: file digests, {estimates} estimates with intervals, {counts} counts")
    if args.table:
        for model, arms in completion(args.study).items():
            print(f"\n{model}")
            for arm, cells in arms.items():
                print(f"  {ARMS[arm]:24} " + "  ".join(f"{k} {a}/{n}" for k, (a, n) in cells.items()))
            for shown, hidden in (("generic_check_own_note", "generic_check"), ("probe_first_gate", "none")):
                share = break_even(arms, shown, hidden)
                text = "no such share" if share is None else f"{100 * share:.0f}% stale"
                print(f"  break-even, {ARMS[shown]} vs {ARMS[hidden]}: {text}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
