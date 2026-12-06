"""Validate Rung 0 repeats and annotate a binary comparison without estimating noise."""

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re

SCHEMA = "aamr.rung0-flips.v1"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identifier(value, label):
    require(isinstance(value, str) and value and not any(c.isspace() for c in value),
            f"Invalid {label}")
    return value


def unique(values, label):
    require(len(set(values)) == len(values), f"Duplicate {label}")


def digest(value, label):
    require(isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value),
            f"Invalid {label}")


def config_hash(config):
    encoded = json.dumps(config, sort_keys=True, ensure_ascii=True,
                         separators=(",", ":"), allow_nan=False).encode("ascii")
    return hashlib.sha256(encoded).hexdigest()


def binary(value):
    return type(value) is int and value in (0, 1)


def classify(data):
    require(isinstance(data, dict), "Expected an input object")
    require(data["schema"] == SCHEMA, "Unsupported input schema")
    cohort = data["cohort"]
    require(isinstance(cohort, dict), "Expected cohort object")
    cohort_id = identifier(cohort["id"], "cohort ID")
    require(cohort["split"] == "valid_seen", "Only the development split is supported")
    require(isinstance(cohort["units"], list), "Expected cohort units list")
    units = [identifier(u, "unit") for u in cohort["units"]]
    require(bool(units), "Empty cohort")
    unique(units, "unit in cohort")
    members = set(units)
    config = data["configuration"]
    require(isinstance(config, dict), "Expected configuration object")
    for field in ("model", "revision", "runtime", "seed_scope"):
        identifier(config[field], field)
    digest(config["protocol_sha256"], "protocol digest")
    require(isinstance(config["settings"], dict) and config["settings"], "Missing settings")
    pin = config_hash(config)
    comparison = data["comparison"]
    require(isinstance(comparison, dict), "Expected comparison object")
    require(comparison["cohort_id"] == cohort_id, "Comparison cohort differs")
    require(comparison["baseline_config_sha256"] == pin, "Comparison baseline configuration differs")
    digest(comparison["candidate_config_sha256"], "candidate configuration digest")
    require(comparison["candidate_config_sha256"] != pin, "Candidate configuration equals baseline")
    baseline_run_id = identifier(comparison["baseline_run_id"], "baseline run ID")
    candidate_run_id = identifier(comparison["candidate_run_id"], "candidate run ID")
    require(baseline_run_id != candidate_run_id, "Baseline and candidate run IDs must differ")
    observed = comparison["outcomes"]
    require(isinstance(observed, dict), "Expected comparison outcomes keyed by unit")
    for unit, pair in observed.items():
        require(unit in members, "Comparison unit outside cohort")
        require(isinstance(pair, list) and len(pair) == 2 and
                all(x is None or binary(x) for x in pair), "Invalid comparison outcome")

    repeats = data["repeats"]
    require(isinstance(repeats, list), "Expected repeats list")
    require(all(isinstance(r, dict) for r in repeats), "Expected repeat objects")
    require(len(repeats) == 3, "Expected exactly three planned repeats")
    repeat_ids = [identifier(r["id"], "repeat ID") for r in repeats]
    block_ids = [identifier(r["execution_block"], "execution block") for r in repeats]
    unique(repeat_ids, "repeat ID")
    require(candidate_run_id not in repeat_ids, "Candidate run overlaps reference repeat")
    baseline_run_in_repeats = baseline_run_id in repeat_ids
    seeds = [r["seed"] for r in repeats]
    require(all(type(s) is int and s >= 0 for s in seeds), "Invalid seed")
    unique(seeds, "seed")
    require(type(data["independence_documented"]) is bool, "Invalid independence flag")
    note = data["independence_ref"]
    require(note is None or isinstance(note, str) and note.strip(), "Invalid design reference")
    design_ok = data["independence_documented"] and bool(note) and len(set(block_ids)) == 3
    for repeat in repeats:
        require(repeat["cohort_id"] == cohort_id, "Repeat cohort differs")
        require(repeat["config_sha256"] == pin, "Repeat configuration differs")

    attempts = defaultdict(dict)
    require(isinstance(data["attempts"], list), "Expected attempts list")
    for row in data["attempts"]:
        require(isinstance(row, dict), "Expected attempt object")
        unit, repeat, number = row["unit"], row["repeat_id"], row["attempt"]
        identifier(unit, "attempt unit")
        identifier(repeat, "attempt repeat ID")
        require(unit in members and repeat in repeat_ids, "Attempt outside the planned design")
        require(type(number) is int and number >= 1, "Invalid attempt number")
        series = attempts[unit, repeat]
        require(number not in series, "Duplicate attempt")
        status, value = row["status"], row["solved"]
        require(
            status == "completed" and binary(value)
            or status in ("infrastructure_error", "missing") and value is None,
            "Invalid attempt status/outcome",
        )
        if status != "completed":
            reason = row.get("reason")
            require(isinstance(reason, str) and reason.strip(), "Missing attempt reason")
        series[number] = row

    output = []
    for unit in sorted(units):
        valid = []
        repeat_outcomes = {}
        for repeat in repeat_ids:
            series = attempts.get((unit, repeat), {})
            ordered = [series[i] for i in sorted(series)]
            require(sorted(series) == list(range(1, len(series) + 1)), "Noncontiguous retries")
            require(all(r["status"] == "infrastructure_error" for r in ordered[:-1]),
                    "Retries require a previous infrastructure error")
            outcome = ordered[-1]["solved"] if ordered and ordered[-1]["status"] == "completed" else None
            repeat_outcomes[repeat] = outcome
            if outcome is not None:
                valid.append(outcome)

        pair = observed.get(unit)
        base, candidate = pair if pair is not None else (None, None)
        if pair is not None and baseline_run_in_repeats:
            require(base == repeat_outcomes[baseline_run_id],
                    f"{unit}: comparison baseline disagrees with identified repeat")
        support_observations = list(valid)
        if not baseline_run_in_repeats and base is not None:
            support_observations.append(base)
        causes = []
        if base is None or candidate is None:
            direction = None
            causes.append("comparison_missing")
        else:
            direction = ("gain" if candidate > base else "loss" if candidate < base
                         else "both_solved" if base else "both_unsolved")
        if len(valid) < 3:
            causes.append("reference_incomplete")
        if not design_ok:
            causes.append("independence_unestablished")
        if direction in ("both_solved", "both_unsolved"):
            interpretation = "no_flip"
        elif causes:
            interpretation = "insufficient_evidence"
        elif len(set(support_observations)) == 2:
            interpretation = "compatible_with_observed_reference_variation"
        else:
            interpretation = "interpretation_unestablished"
        output.append(dict(unit=unit, baseline=base, candidate=candidate,
                           outcome=direction, completed_repeats=len(valid),
                           baseline_run_in_reference_repeats=baseline_run_in_repeats,
                           reference_observations=len(support_observations),
                           reference_support=sorted(set(support_observations)),
                           observed_disagreement=(len(set(support_observations)) == 2
                                                 if len(support_observations) > 1 else None),
                           interpretation=interpretation, limitations=causes))
    return dict(schema=SCHEMA, cohort_id=cohort_id, configuration_sha256=pin,
                candidate_config_sha256=comparison["candidate_config_sha256"],
                baseline_run_id=baseline_run_id, candidate_run_id=candidate_run_id,
                independent_design_documented=bool(design_ok), calibrated=False, rows=output)


def unique_keys(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "Duplicate JSON key")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    try:
        data = json.loads(args.input.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
        print(json.dumps(classify(data), indent=2, allow_nan=False))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
