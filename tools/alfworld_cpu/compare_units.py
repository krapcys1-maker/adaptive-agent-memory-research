#!/usr/bin/env python3
"""Compare paired binary outcomes; repeat disagreement is descriptive only."""
import argparse
import csv
import hashlib
import io
import json
import os
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Run:
    arms: tuple[str, str]
    seed: int
    cycle: str | None
    outcomes: dict
    sha256: str
    configuration: str | None = None


def read_snapshot(path):
    """Hash and parse the same snapshot; reject ordinary changes during its read."""
    with path.open("rb") as source:
        before = os.fstat(source.fileno())
        raw = source.read()
        after = os.fstat(source.fileno())
    signature = lambda st: (st.st_size, st.st_mtime_ns, st.st_ctime_ns)
    if signature(before) != signature(after) or len(raw) != after.st_size:
        raise ValueError("Input changed while being read")
    return raw


def _parse_arms(raw, arms, seed, cycle):
    if len(arms) != 2 or len(set(arms)) != 2 or not all(arms):
        raise ValueError("Choose two distinct, nonempty arms")
    groups = {arm: {} for arm in arms}
    cycles = set()
    with io.StringIO(raw.decode("utf-8-sig"), newline="") as source:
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
    return groups, next(iter(cycles), None)



def read_run(path, arms, seed, cycle=None, *, configuration=None):
    """Read one selected run; compare_runs validates relationships between runs."""
    if type(seed) is not int or (cycle is not None and type(cycle) is not int):
        raise ValueError("Seed and cycle must be integers")
    raw = read_snapshot(path)
    groups, actual_cycle = _parse_arms(raw, arms, seed, cycle)
    return Run(tuple(arms), seed, actual_cycle, groups, hashlib.sha256(raw).hexdigest(),
               configuration)


def read_arms(path, arms, seed, cycle=None):
    """Read outcomes only; this low-level API does not assert run comparability."""
    return read_run(path, arms, seed, cycle).outcomes


def compare_runs(primary, repeat=None, *, expected_units=None):
    """Validate metadata and cohort, then perform a descriptive comparison."""
    if repeat is not None:
        if primary.arms != repeat.arms:
            raise ValueError("Repeat must use the same ordered arms")
        if primary.seed == repeat.seed:
            raise ValueError("Repeat must have a different seed")
        if primary.cycle is not None and repeat.cycle is not None and primary.cycle != repeat.cycle:
            raise ValueError("Runs have incompatible cycles")
        if primary.configuration is not None and repeat.configuration is not None:
            if primary.configuration != repeat.configuration:
                raise ValueError("Runs have incompatible configurations")
    if expected_units is not None:
        units = validate_manifest(expected_units)
        for run in (primary,) if repeat is None else (primary, repeat):
            for outcomes in run.outcomes.values():
                if outcomes.keys() != units:
                    raise ValueError(
                        f"Expected cohort differs: {len(units - outcomes.keys())} missing, "
                        f"{len(outcomes.keys() - units)} unexpected"
                    )

    left = [primary.outcomes[arm] for arm in primary.arms]
    right = [] if repeat is None else [repeat.outcomes[arm] for arm in repeat.arms]
    rows, summary = compare(*left, *right)
    summary.update(
        cohort_verified=expected_units is not None,
        repeat_cycle_check=None if repeat is None else
        "unverified" if primary.cycle is None or repeat.cycle is None else "matched",
        repeat_configuration_check=None if repeat is None else
        "unverified" if primary.configuration is None or repeat.configuration is None else "matched",
    )
    return rows, summary


def validate_manifest(units):
    if (not isinstance(units, (list, tuple)) or not units
            or any(not isinstance(unit, str) or not unit.strip() for unit in units)):
        raise ValueError("Expected a nonempty JSON array of unit IDs")
    unique = set(units)
    if len(unique) != len(units):
        raise ValueError("Duplicate unit in expected cohort")
    return unique


def read_manifest(path):
    raw = read_snapshot(path)
    units = json.loads(raw.decode("utf-8-sig"))
    validate_manifest(units)
    return units, hashlib.sha256(raw).hexdigest()


def read_configuration(path):
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("Duplicate configuration key")
        return result

    data = json.loads(read_snapshot(path).decode("utf-8-sig"), object_pairs_hook=unique)
    if not isinstance(data, dict) or not data:
        raise ValueError("Expected a nonempty configuration object")
    return json.dumps(data, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False)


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


@contextmanager
def new_output(path):
    """Publish a complete file exclusively, using a same-directory hard link."""
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="",
                                         dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            yield stream
            stream.flush()
            os.fsync(stream.fileno())
        # Atomic no-replace insertion on NTFS and POSIX filesystems with links.
        # Fail safely when the volume does not support hard links.
        os.link(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--cycle", type=int)
    parser.add_argument("--config", type=Path, help="Common run settings supplied by the caller")
    parser.add_argument("--repeat-csv", type=Path)
    parser.add_argument("--repeat-seed", type=int, default=1)
    parser.add_argument("--repeat-cycle", type=int)
    parser.add_argument("--repeat-config", type=Path)
    parser.add_argument("--manifest", type=Path, help="JSON array of expected full unit IDs")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not args.repeat_csv and (args.repeat_cycle is not None or args.repeat_config is not None):
        parser.error("Repeat options require a repeat CSV")
    try:
        arms = [args.baseline, args.candidate]
        primary = read_run(args.csv, arms, args.seed, args.cycle,
                           configuration=read_configuration(args.config) if args.config else None)
        repeat = read_run(args.repeat_csv, arms, args.repeat_seed, args.repeat_cycle,
                          configuration=read_configuration(args.repeat_config) if args.repeat_config else None
                          ) if args.repeat_csv else None
        units, manifest_sha = read_manifest(args.manifest) if args.manifest else (None, None)
        rows, result = compare_runs(primary, repeat, expected_units=units)
        result.update(
            baseline=args.baseline, candidate=args.candidate, seed=primary.seed,
            cycle=primary.cycle, input_sha256=primary.sha256, manifest_sha256=manifest_sha,
            repeat_seed=repeat.seed if repeat else None, repeat_cycle=repeat.cycle if repeat else None,
            repeat_sha256=repeat.sha256 if repeat else None,
        )
        with new_output(args.output) as out:
            writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        print(json.dumps(result, indent=2, sort_keys=True))
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
