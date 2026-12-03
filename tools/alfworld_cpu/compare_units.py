#!/usr/bin/env python3
"""Compare paired binary outcomes; repeat disagreement is descriptive only."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path


def read_arms(path, arms, seed, cycle=None):
    if len(arms) != 2 or len(set(arms)) != 2 or not all(arms):
        raise ValueError("Choose two distinct, nonempty arms")
    groups = {arm: {} for arm in arms}
    cycles = set()
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source, strict=True)
        fields = reader.fieldnames or []
        required = {"unit", "arm", "seed", "solved"}
        if cycle is not None:
            required.add("cycle")
        if not required.issubset(fields) or len(set(fields)) != len(fields):
            raise ValueError("Missing or duplicate CSV columns")
        for row in reader:
            if None in row or any(v is None for v in row.values()):
                raise ValueError("Malformed CSV row")
            if row["arm"] not in groups or row["seed"] != str(seed):
                continue
            if cycle is not None and row["cycle"] != str(cycle):
                continue
            if "cycle" in row:
                if not row["cycle"].strip():
                    raise ValueError("Missing cycle")
                cycles.add(row["cycle"])
            if not row["unit"].strip() or row["solved"] not in {"0", "1"}:
                raise ValueError("Invalid unit or binary outcome")
            if "error" in row and row["error"] != "0":
                raise ValueError("Selected episode has an error or unknown error status")
            if row["unit"] in groups[row["arm"]]:
                raise ValueError("Duplicate unit for selected arm/seed/cycle")
            groups[row["arm"]][row["unit"]] = int(row["solved"])
    if len(cycles) > 1:
        raise ValueError("Multiple cycles selected; specify --cycle")
    if any(not m for m in groups.values()):
        raise ValueError("Selected arm has no rows")
    return groups


def compare(base, candidate, repeat_base=None, repeat_candidate=None):
    if not base or base.keys() != candidate.keys():
        raise ValueError("Selected arms must have exactly the same nonempty unit set")
    repeat = repeat_base is not None or repeat_candidate is not None
    if repeat and (repeat_base is None or repeat_candidate is None
                   or repeat_base.keys() != base.keys() or repeat_candidate.keys() != base.keys()):
        raise ValueError("Repeat arms must cover the exact same unit set")
    counts = dict(gain=0, loss=0, both_solved=0, both_unsolved=0)
    repeat_counts = dict(baseline_seed_flip=0, candidate_seed_flip=0, any_seed_flip=0,
                         gain_with_seed_flip=0, loss_with_seed_flip=0,
                         gain_both_seeds=0, loss_both_seeds=0) if repeat else None
    rows = []
    for unit in sorted(base):
        a, b = base[unit], candidate[unit]
        if a not in (0, 1) or b not in (0, 1):
            raise ValueError("Outcomes must be binary")
        label = "gain" if b > a else "loss" if b < a else "both_solved" if a else "both_unsolved"
        counts[label] += 1
        row = dict(unit=unit, baseline=a, candidate=b, outcome=label)
        if repeat:
            c, d = repeat_base[unit], repeat_candidate[unit]
            if c not in (0, 1) or d not in (0, 1):
                raise ValueError("Repeat outcomes must be binary")
            f1, f2 = a != c, b != d
            flip = f1 or f2
            repeat_counts["baseline_seed_flip"] += f1
            repeat_counts["candidate_seed_flip"] += f2
            repeat_counts["any_seed_flip"] += flip
            repeat_counts["gain_with_seed_flip"] += label == "gain" and flip
            repeat_counts["loss_with_seed_flip"] += label == "loss" and flip
            repeat_counts["gain_both_seeds"] += label == "gain" and d > c
            repeat_counts["loss_both_seeds"] += label == "loss" and d < c
            row.update(repeat_baseline=c, repeat_candidate=d, baseline_seed_disagrees=int(f1),
                       candidate_seed_disagrees=int(f2), any_seed_disagrees=int(flip))
        rows.append(row)
    return rows, {
        "n": len(rows), "counts": counts,
        "net_difference": (counts["gain"] - counts["loss"]) / len(rows),
        "repeat_counts": repeat_counts,
        "interpretation": "Descriptive paired outcomes. Observed seed disagreement is not a per-unit significance test or proof of a noise threshold.",
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path)
    p.add_argument("--baseline", required=True)
    p.add_argument("--candidate", required=True)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--cycle", type=int)
    p.add_argument("--repeat-csv", type=Path)
    p.add_argument("--repeat-seed", type=int, default=1)
    p.add_argument("--repeat-cycle", type=int)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    if args.baseline == args.candidate:
        p.error("Choose different arms")
    if args.repeat_csv and args.repeat_seed == args.seed:
        p.error("Repeat must have a different seed")
    if not args.repeat_csv and args.repeat_cycle is not None:
        p.error("Repeat cycle requires repeat CSV")
    if args.output.exists() or args.output.resolve() in {
        args.csv.resolve(), args.repeat_csv.resolve() if args.repeat_csv else None,
    }:
        p.error("Output must be a new path")
    try:
        arms = [args.baseline, args.candidate]
        a = read_arms(args.csv, arms, args.seed, args.cycle)
        b = read_arms(args.repeat_csv, arms, args.repeat_seed, args.repeat_cycle) if args.repeat_csv else None
        rows, result = compare(a[arms[0]], a[arms[1]], b[arms[0]] if b else None, b[arms[1]] if b else None)
        result.update(baseline=args.baseline, candidate=args.candidate, seed=args.seed,
                      cycle=args.cycle, input_sha256=hashlib.sha256(args.csv.read_bytes()).hexdigest(),
                      repeat_seed=args.repeat_seed if b else None,
                      repeat_cycle=args.repeat_cycle if b else None,
                      repeat_sha256=hashlib.sha256(args.repeat_csv.read_bytes()).hexdigest() if b else None)
        with args.output.open("x", encoding="utf-8", newline="") as out:
            writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        print(json.dumps(result, indent=2, sort_keys=True))
    except (ValueError, OSError, csv.Error) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
