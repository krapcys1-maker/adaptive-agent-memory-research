#!/usr/bin/env python3
"""Convert pinned #297 per-unit reports into the accepted Rung 0 input schema.

This adapter is deliberately fail-closed. It does not execute models, access the
network, infer run IDs, or turn absent/invalid outcomes into zeroes.
"""

import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re

SIDECAR_SCHEMA = "aamr.rung0-comparator-sidecar.v1"
ANNOTATION_SCHEMA = "aamr.rung0-flips.v1"
PROVENANCE_SCHEMA = "aamr.rung0-comparator-provenance.v1"

COMPARATOR_REPOSITORY = "krapcys1-maker/adaptive-agent-memory-research"
COMPARATOR_COMMIT = "6118a13255a69366b6493b6dc91181f9d0fd49c6"
COMPARATOR_PATH = "tools/alfworld_cpu/compare_units.py"
COMPARATOR_BLOB_SHA = "bc40912d67b5da5aa5be7c6ddbddeec8b5956ae7"

SUMMARY_FIELDS = {
    "n", "counts", "net_difference", "repeat_counts", "interpretation",
    "cohort_verified", "repeat_cycle_check", "repeat_configuration_check",
    "baseline", "candidate", "seed", "cycle", "input_sha256",
    "manifest_sha256", "repeat_seed", "repeat_cycle", "repeat_sha256",
}
BASE_CSV_FIELDS = ["unit", "baseline", "candidate", "outcome"]
REPEAT_CSV_FIELDS = BASE_CSV_FIELDS + [
    "repeat_baseline", "repeat_candidate", "baseline_seed_disagrees",
    "candidate_seed_disagrees", "any_seed_disagrees",
]
COUNTER_KEYS = {"gain", "loss", "both_solved", "both_unsolved"}
REPEAT_COUNTER_KEYS = {
    "baseline_seed_flip", "candidate_seed_flip", "any_seed_flip",
    "gain_with_seed_flip", "loss_with_seed_flip", "gain_both_seeds",
    "loss_both_seeds",
}
INTERPRETATION = (
    "Descriptive paired outcomes. Observed seed disagreement is not a per-unit "
    "significance test or proof of a noise threshold."
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError(f"Non-finite JSON number: {value}")


def _load_json(raw, label):
    try:
        return json.loads(
            raw.decode("utf-8-sig"),
            object_pairs_hook=_unique_object,
            parse_constant=_reject_constant,
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid {label} JSON: {exc}") from exc


def _sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def _check_sha256(value, label):
    require(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None,
            f"Invalid {label} SHA-256")
    return value


def _identifier(value, label):
    require(isinstance(value, str) and value and not any(ch.isspace() for ch in value),
            f"Invalid {label}")
    return value


def _nonblank(value, label):
    require(isinstance(value, str) and bool(value.strip()), f"Invalid {label}")
    return value


def _exact_keys(value, expected, label):
    require(isinstance(value, dict), f"Expected {label} object")
    missing = expected - value.keys()
    extra = value.keys() - expected
    require(not missing and not extra,
            f"Unexpected {label} fields (missing={sorted(missing)}, extra={sorted(extra)})")


def _config_hash(config, label):
    required = {"model", "revision", "runtime", "seed_scope", "protocol_sha256", "settings"}
    _exact_keys(config, required, label)
    for field in ("model", "revision", "runtime", "seed_scope"):
        _identifier(config[field], f"{label} {field}")
    _check_sha256(config["protocol_sha256"], f"{label} protocol")
    require(isinstance(config["settings"], dict) and bool(config["settings"]),
            f"Missing {label} settings")
    encoded = json.dumps(
        config, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False
    ).encode("ascii")
    return _sha256(encoded)


def _safe_relative_path(root, value, label):
    _nonblank(value, label)
    path_value = Path(value)
    require(not path_value.is_absolute(), f"{label} must be relative to the sidecar")
    root = root.resolve()
    path = (root / path_value).resolve()
    try:
        path.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"{label} escapes the sidecar directory") from exc
    return path


def _read_report_file(root, report, key, expected_sha):
    path = _safe_relative_path(root, report[key], f"report {key} path")
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise ValueError(f"Cannot read report {key} {report[key]!r}: {exc}") from exc
    actual = _sha256(raw)
    display_key = "CSV" if key == "csv" else "summary"
    require(actual == expected_sha,
            f"Report {display_key} SHA-256 mismatch for {report['id']}")
    return raw


def _binary_text(value, label):
    require(value in ("0", "1"), f"Invalid or missing {label}; expected literal 0 or 1")
    return int(value)


def _direction(base, candidate):
    return ("gain" if candidate > base else "loss" if candidate < base
            else "both_solved" if base else "both_unsolved")


def _read_summary(raw, report_id, sidecar):
    summary = _load_json(raw, f"summary for {report_id}")
    _exact_keys(summary, SUMMARY_FIELDS, f"summary for {report_id}")
    require(type(summary["n"]) is int and summary["n"] > 0, f"Invalid n in {report_id}")
    require(summary["cohort_verified"] is True,
            f"{report_id}: comparator must have verified the explicit cohort manifest")
    require(summary["interpretation"] == INTERPRETATION,
            f"{report_id}: unknown comparator interpretation text")
    require(type(summary["seed"]) is int and summary["seed"] >= 0,
            f"{report_id}: invalid primary seed")
    require(summary["cycle"] is None or type(summary["cycle"]) is int,
            f"{report_id}: invalid primary cycle")
    require(summary["repeat_seed"] is None or
            (type(summary["repeat_seed"]) is int and summary["repeat_seed"] >= 0),
            f"{report_id}: invalid repeat seed")
    require(summary["repeat_cycle"] is None or type(summary["repeat_cycle"]) is int,
            f"{report_id}: invalid repeat cycle")
    require(summary["repeat_seed"] != summary["seed"],
            f"{report_id}: primary and repeat seeds must differ")
    require(summary["cycle"] is None or summary["repeat_cycle"] is None or
            summary["cycle"] == summary["repeat_cycle"],
            f"{report_id}: comparator cycles differ")

    for field in ("input_sha256", "manifest_sha256"):
        _check_sha256(summary[field], f"{report_id} {field}")
    if summary["repeat_seed"] is None:
        require(summary["repeat_cycle"] is None and summary["repeat_sha256"] is None,
                f"{report_id}: repeat metadata without a repeat run")
        require(summary["repeat_counts"] is None and
                summary["repeat_cycle_check"] is None and
                summary["repeat_configuration_check"] is None,
                f"{report_id}: repeat summary fields without a repeat run")
    else:
        _check_sha256(summary["repeat_sha256"], f"{report_id} repeat input")
        require(summary["repeat_cycle_check"] in ("unverified", "matched"),
                f"{report_id}: invalid repeat cycle check")
        require(summary["repeat_configuration_check"] in ("unverified", "matched"),
                f"{report_id}: invalid repeat configuration check")
        expected_cycle_check = (
            "unverified" if summary["cycle"] is None or summary["repeat_cycle"] is None
            else "matched"
        )
        require(summary["repeat_cycle_check"] == expected_cycle_check,
                f"{report_id}: inconsistent repeat cycle check")
    require(summary["baseline"] == sidecar["arms"]["baseline"] and
            summary["candidate"] == sidecar["arms"]["candidate"],
            f"{report_id}: comparator arms differ from the sidecar")
    _nonblank(summary["baseline"], f"{report_id} baseline arm")
    _nonblank(summary["candidate"], f"{report_id} candidate arm")
    require(summary["baseline"] != summary["candidate"],
            f"{report_id}: comparator arms must differ")

    expected_input_hashes = {
        "input_sha256": summary["input_sha256"],
        "repeat_sha256": summary["repeat_sha256"],
        "manifest_sha256": summary["manifest_sha256"],
    }
    require(sidecar_report_inputs := sidecar["_report_inputs"].get(report_id),
            f"{report_id}: missing sidecar comparator input hashes")
    require(sidecar_report_inputs == expected_input_hashes,
            f"{report_id}: sidecar comparator input hashes disagree with summary")
    return summary


def _read_csv(raw, report_id, summary, units):
    try:
        text = raw.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
        fields = reader.fieldnames or []
        expected_fields = REPEAT_CSV_FIELDS if summary["repeat_seed"] is not None else BASE_CSV_FIELDS
        require(fields == expected_fields, f"{report_id}: unknown comparator CSV columns/order")
        rows = []
        seen = set()
        for row in reader:
            require(None not in row and all(value is not None for value in row.values()),
                    f"{report_id}: malformed or incomplete CSV row")
            unit = _identifier(row["unit"], f"{report_id} unit")
            require(unit in units, f"{report_id}: unexpected unit {unit!r}")
            require(unit not in seen, f"{report_id}: duplicate unit {unit!r}")
            seen.add(unit)
            baseline = _binary_text(row["baseline"], f"{report_id} baseline outcome")
            candidate = _binary_text(row["candidate"], f"{report_id} candidate outcome")
            require(row["outcome"] == _direction(baseline, candidate),
                    f"{report_id}: outcome label disagrees for {unit}")
            parsed = {"unit": unit, "baseline": baseline, "candidate": candidate}
            if summary["repeat_seed"] is not None:
                repeat_baseline = _binary_text(row["repeat_baseline"],
                                               f"{report_id} repeat baseline outcome")
                repeat_candidate = _binary_text(row["repeat_candidate"],
                                                f"{report_id} repeat candidate outcome")
                baseline_flip = int(baseline != repeat_baseline)
                candidate_flip = int(candidate != repeat_candidate)
                any_flip = int(bool(baseline_flip or candidate_flip))
                require(row["baseline_seed_disagrees"] == str(baseline_flip) and
                        row["candidate_seed_disagrees"] == str(candidate_flip) and
                        row["any_seed_disagrees"] == str(any_flip),
                        f"{report_id}: repeat disagreement flags disagree for {unit}")
                parsed.update(repeat_baseline=repeat_baseline,
                              repeat_candidate=repeat_candidate)
            rows.append(parsed)
    except (UnicodeDecodeError, csv.Error) as exc:
        raise ValueError(f"Invalid {report_id} comparator CSV: {exc}") from exc

    require(seen == units, f"{report_id}: comparator CSV does not cover the complete manifest")
    require([row["unit"] for row in rows] == sorted(units),
            f"{report_id}: comparator CSV rows are not in canonical unit order")

    counts = {key: 0 for key in COUNTER_KEYS}
    repeat_counts = {key: 0 for key in REPEAT_COUNTER_KEYS}
    for row in rows:
        label = _direction(row["baseline"], row["candidate"])
        counts[label] += 1
        if summary["repeat_seed"] is not None:
            f1 = row["baseline"] != row["repeat_baseline"]
            f2 = row["candidate"] != row["repeat_candidate"]
            flip = f1 or f2
            repeat_counts["baseline_seed_flip"] += int(f1)
            repeat_counts["candidate_seed_flip"] += int(f2)
            repeat_counts["any_seed_flip"] += int(flip)
            repeat_counts["gain_with_seed_flip"] += int(label == "gain" and flip)
            repeat_counts["loss_with_seed_flip"] += int(label == "loss" and flip)
            repeat_counts["gain_both_seeds"] += int(
                label == "gain" and row["repeat_candidate"] > row["repeat_baseline"]
            )
            repeat_counts["loss_both_seeds"] += int(
                label == "loss" and row["repeat_candidate"] < row["repeat_baseline"]
            )
    require(summary["n"] == len(rows), f"{report_id}: summary n disagrees with CSV")
    _exact_keys(summary["counts"], COUNTER_KEYS, f"{report_id} summary counts")
    require(all(type(value) is int and value >= 0 for value in summary["counts"].values()),
            f"{report_id}: invalid summary counter types")
    require(summary["counts"] == counts, f"{report_id}: summary counts disagree with CSV")
    expected_net = (counts["gain"] - counts["loss"]) / len(rows)
    require(type(summary["net_difference"]) in (int, float) and
            math.isfinite(summary["net_difference"]) and
            summary["net_difference"] == expected_net,
            f"{report_id}: summary net difference disagrees with CSV")
    if summary["repeat_seed"] is None:
        require(summary["repeat_counts"] is None,
                f"{report_id}: unexpected repeat counts")
    else:
        _exact_keys(summary["repeat_counts"], REPEAT_COUNTER_KEYS,
                    f"{report_id} summary repeat counts")
        require(all(type(value) is int and value >= 0
                    for value in summary["repeat_counts"].values()),
                f"{report_id}: invalid repeat counter types")
        require(summary["repeat_counts"] == repeat_counts,
                f"{report_id}: summary repeat counts disagree with CSV")
    return rows


def _slot_run_map(report, slot):
    mapping = report["runs"].get(slot)
    if slot == "repeat" and mapping is None:
        return None
    _exact_keys(mapping, {"baseline_run_id", "candidate_run_id"},
                f"{report['id']} {slot} run map")
    baseline_id = _identifier(mapping["baseline_run_id"], f"{report['id']} baseline run ID")
    candidate_id = _identifier(mapping["candidate_run_id"], f"{report['id']} candidate run ID")
    require(baseline_id != candidate_id, f"{report['id']} {slot}: run IDs must differ")
    return {"baseline_run_id": baseline_id, "candidate_run_id": candidate_id}


def convert(sidecar_path):
    """Return (annotation, provenance) after validating all declared inputs."""
    sidecar_path = Path(sidecar_path).resolve()
    sidecar_raw = sidecar_path.read_bytes()
    sidecar = _load_json(sidecar_raw, "sidecar")
    sidecar_keys = {
        "schema", "comparator", "cohort", "configuration", "candidate_configuration",
        "arms", "rung0_arm", "independence_documented", "independence_ref",
        "repeats", "reports", "comparison_source",
    }
    _exact_keys(sidecar, sidecar_keys, "sidecar")
    require(sidecar["schema"] == SIDECAR_SCHEMA, "Unsupported sidecar schema")

    comparator = sidecar["comparator"]
    _exact_keys(comparator, {"repository", "commit_sha", "path", "blob_sha"}, "comparator pin")
    expected_comparator = {
        "repository": COMPARATOR_REPOSITORY,
        "commit_sha": COMPARATOR_COMMIT,
        "path": COMPARATOR_PATH,
        "blob_sha": COMPARATOR_BLOB_SHA,
    }
    require(comparator == expected_comparator,
            "Unknown comparator source; expected the pinned #297 implementation")

    cohort = sidecar["cohort"]
    _exact_keys(cohort, {"id", "split", "manifest_path", "manifest_json"}, "cohort")
    cohort_id = _identifier(cohort["id"], "cohort ID")
    require(cohort["split"] == "valid_seen", "Only the valid_seen development split is supported")
    manifest_path = _nonblank(cohort["manifest_path"], "manifest path")
    require(isinstance(cohort["manifest_json"], str), "Expected raw manifest JSON string")
    manifest_raw = cohort["manifest_json"].encode("utf-8")
    manifest_units = _load_json(manifest_raw, "manifest")
    require(isinstance(manifest_units, list) and bool(manifest_units),
            "Expected nonempty manifest array")
    units = [_identifier(unit, "manifest unit") for unit in manifest_units]
    require(len(set(units)) == len(units), "Duplicate unit in manifest")
    unit_set = set(units)
    manifest_sha = _sha256(manifest_raw)

    baseline_config_sha = _config_hash(sidecar["configuration"], "baseline configuration")
    candidate_config_sha = _config_hash(sidecar["candidate_configuration"], "candidate configuration")
    require(baseline_config_sha != candidate_config_sha,
            "Candidate configuration equals baseline configuration")

    arms = sidecar["arms"]
    _exact_keys(arms, {"baseline", "candidate"}, "arms")
    _nonblank(arms["baseline"], "baseline arm")
    _nonblank(arms["candidate"], "candidate arm")
    require(arms["baseline"] != arms["candidate"], "Comparator arms must differ")
    require(sidecar["rung0_arm"] in ("baseline", "candidate"),
            "rung0_arm must be 'baseline' or 'candidate'")
    require(type(sidecar["independence_documented"]) is bool,
            "Invalid independence_documented flag")
    independence_ref = sidecar["independence_ref"]
    require(independence_ref is None or
            (isinstance(independence_ref, str) and bool(independence_ref.strip())),
            "Invalid independence_ref")

    reports_data = sidecar["reports"]
    require(isinstance(reports_data, list) and bool(reports_data), "Expected nonempty reports list")
    report_ids = [_identifier(item.get("id") if isinstance(item, dict) else None,
                               "report ID") for item in reports_data]
    require(len(set(report_ids)) == len(report_ids), "Duplicate report ID")
    sidecar["_report_inputs"] = {}
    loaded_reports = {}
    report_provenance = []
    for item in reports_data:
        _exact_keys(item, {
            "id", "csv", "summary", "sha256", "comparator_inputs", "runs"
        }, "report")
        report_id = item["id"]
        hashes = item["sha256"]
        _exact_keys(hashes, {"csv", "summary"}, f"{report_id} report hashes")
        csv_sha = _check_sha256(hashes["csv"], f"{report_id} CSV")
        summary_sha = _check_sha256(hashes["summary"], f"{report_id} summary")
        input_hashes = item["comparator_inputs"]
        _exact_keys(input_hashes, {"input_sha256", "repeat_sha256", "manifest_sha256"},
                    f"{report_id} comparator input hashes")
        _check_sha256(input_hashes["input_sha256"], f"{report_id} primary input")
        require(input_hashes["repeat_sha256"] is None or
                (isinstance(input_hashes["repeat_sha256"], str) and
                 re.fullmatch(r"[0-9a-f]{64}", input_hashes["repeat_sha256"]) is not None),
                f"{report_id}: invalid repeat input SHA-256")
        _check_sha256(input_hashes["manifest_sha256"], f"{report_id} manifest")
        require(input_hashes["manifest_sha256"] == manifest_sha,
                f"{report_id}: manifest hash does not match the sidecar manifest bytes")
        sidecar["_report_inputs"][report_id] = input_hashes

        raw_csv = _read_report_file(sidecar_path.parent, item, "csv", csv_sha)
        raw_summary = _read_report_file(sidecar_path.parent, item, "summary", summary_sha)
        summary = _read_summary(raw_summary, report_id, sidecar)
        require(summary["manifest_sha256"] == manifest_sha,
                f"{report_id}: summary manifest differs from sidecar manifest")
        rows = _read_csv(raw_csv, report_id, summary, unit_set)

        runs = item["runs"]
        _exact_keys(runs, {"primary", "repeat"}, f"{report_id} runs")
        primary_map = _slot_run_map(item, "primary")
        repeat_map = _slot_run_map(item, "repeat")
        require((summary["repeat_seed"] is None) == (repeat_map is None),
                f"{report_id}: repeat run IDs do not match comparator repeat metadata")
        loaded_reports[report_id] = {
            "id": report_id, "summary": summary, "rows": rows,
            "runs": {"primary": primary_map, "repeat": repeat_map},
            "files": {"csv": item["csv"], "summary": item["summary"]},
            "sha256": {"csv": csv_sha, "summary": summary_sha},
        }
        report_provenance.append({
            "id": report_id,
            "csv": item["csv"],
            "summary": item["summary"],
            "csv_sha256": csv_sha,
            "summary_sha256": summary_sha,
            "input_sha256": summary["input_sha256"],
            "repeat_input_sha256": summary["repeat_sha256"],
            "manifest_sha256": summary["manifest_sha256"],
            "baseline_arm": summary["baseline"],
            "candidate_arm": summary["candidate"],
            "seed": summary["seed"],
            "cycle": summary["cycle"],
            "repeat_seed": summary["repeat_seed"],
            "repeat_cycle": summary["repeat_cycle"],
            "runs": {"primary": primary_map, "repeat": repeat_map},
        })

    # Extract the selected outcome map for every explicitly identified arm run.
    run_records = {}
    for report in loaded_reports.values():
        summary = report["summary"]
        row_map = {row["unit"]: row for row in report["rows"]}
        for slot in ("primary", "repeat"):
            run_map = report["runs"][slot]
            if run_map is None:
                continue
            seed = summary["seed"] if slot == "primary" else summary["repeat_seed"]
            cycle = summary["cycle"] if slot == "primary" else summary["repeat_cycle"]
            for arm_role in ("baseline", "candidate"):
                run_id = run_map[f"{arm_role}_run_id"]
                config_sha = (baseline_config_sha if arm_role == sidecar["rung0_arm"]
                              else candidate_config_sha)
                value_field = arm_role if slot == "primary" else f"repeat_{arm_role}"
                outcomes = {unit: row[value_field] for unit, row in row_map.items()}
                record = {"seed": seed, "cycle": cycle, "config_sha256": config_sha,
                          "outcomes": outcomes, "arm_role": arm_role}
                previous = run_records.get(run_id)
                if previous is not None:
                    require(previous == record,
                            f"Run ID {run_id!r} is reused with conflicting metadata or outcomes")
                else:
                    run_records[run_id] = record

    repeats_data = sidecar["repeats"]
    require(isinstance(repeats_data, list) and len(repeats_data) == 3,
            "Expected exactly three sidecar reference repeats")
    repeat_ids = [_identifier(item.get("id") if isinstance(item, dict) else None,
                              "reference run ID") for item in repeats_data]
    repeat_seeds = [item.get("seed") if isinstance(item, dict) else None
                    for item in repeats_data]
    require(len(set(repeat_ids)) == 3, "Duplicate reference run ID")
    require(all(type(seed) is int and seed >= 0 for seed in repeat_seeds),
            "Invalid reference repeat seed")
    require(len(set(repeat_seeds)) == 3, "Duplicate reference seed")
    attempts = []
    provenance_repeats = []
    for repeat in sorted(repeats_data, key=lambda value: value["id"]):
        _exact_keys(repeat, {"id", "seed", "execution_block", "source"}, "reference repeat")
        run_id = _identifier(repeat["id"], "reference run ID")
        require(type(repeat["seed"]) is int and repeat["seed"] >= 0,
                f"{run_id}: invalid repeat seed")
        block = _identifier(repeat["execution_block"], "execution block ID")
        source = repeat["source"]
        _exact_keys(source, {"report_id", "slot"}, f"{run_id} repeat source")
        source_report_id = _identifier(source["report_id"], "source report ID")
        require(source_report_id in loaded_reports, f"{run_id}: unknown source report")
        require(source["slot"] in ("primary", "repeat"), f"{run_id}: invalid source slot")
        report = loaded_reports[source_report_id]
        slot = source["slot"]
        run_map = report["runs"][slot]
        require(run_map is not None, f"{run_id}: source slot has no repeat data")
        run_arm_id = run_map[f"{sidecar['rung0_arm']}_run_id"]
        require(run_arm_id == run_id, f"{run_id}: source does not identify this exact run")
        summary = report["summary"]
        source_seed = summary["seed"] if slot == "primary" else summary["repeat_seed"]
        source_cycle = summary["cycle"] if slot == "primary" else summary["repeat_cycle"]
        require(source_seed == repeat["seed"], f"{run_id}: sidecar seed differs from comparator report")
        run_record = run_records[run_id]
        require(run_record["config_sha256"] == baseline_config_sha,
                f"{run_id}: reference run does not use the pinned Rung 0 configuration")
        attempts.extend({
            "unit": unit, "repeat_id": run_id, "attempt": 1,
            "status": "completed", "solved": run_record["outcomes"][unit],
        } for unit in sorted(units))
        provenance_repeats.append({
            "id": run_id, "seed": repeat["seed"], "cycle": source_cycle,
            "execution_block": block,
            "source": {"report_id": source_report_id, "slot": slot,
                       "arm_role": sidecar["rung0_arm"]},
        })
    provenance_repeats.sort(key=lambda value: value["id"])

    comparison_source = sidecar["comparison_source"]
    _exact_keys(comparison_source, {"report_id", "slot"}, "comparison_source")
    comparison_report_id = _identifier(comparison_source["report_id"], "comparison report ID")
    require(comparison_report_id in loaded_reports, "Unknown comparison report ID")
    comparison_slot = comparison_source["slot"]
    require(comparison_slot in ("primary", "repeat"), "Invalid comparison source slot")
    comparison_report = loaded_reports[comparison_report_id]
    comparison_map = comparison_report["runs"][comparison_slot]
    require(comparison_map is not None, "Comparison source has no repeat run")
    baseline_run_id = comparison_map[f"{sidecar['rung0_arm']}_run_id"]
    candidate_arm_role = "candidate" if sidecar["rung0_arm"] == "baseline" else "baseline"
    candidate_run_id = comparison_map[f"{candidate_arm_role}_run_id"]
    require(baseline_run_id != candidate_run_id, "Baseline and candidate run IDs must differ")
    require(candidate_run_id not in repeat_ids, "Candidate comparison run aliases a reference repeat")
    baseline_record = run_records[baseline_run_id]
    candidate_record = run_records[candidate_run_id]
    require(baseline_record["config_sha256"] == baseline_config_sha,
            "Comparison baseline run does not use the pinned Rung 0 configuration")
    require(candidate_record["config_sha256"] == candidate_config_sha,
            "Comparison candidate run does not use the pinned candidate configuration")
    comparison_summary = comparison_report["summary"]
    comparison_seed = (comparison_summary["seed"] if comparison_slot == "primary"
                       else comparison_summary["repeat_seed"])
    comparison_cycle = (comparison_summary["cycle"] if comparison_slot == "primary"
                        else comparison_summary["repeat_cycle"])
    selected_cycles = [entry["cycle"] for entry in provenance_repeats] + [comparison_cycle]
    require(len(set(selected_cycles)) == 1,
            "Reference repeats and comparison must use the same declared cycle (or all omit it)")
    outcomes = {
        unit: [baseline_record["outcomes"][unit], candidate_record["outcomes"][unit]]
        for unit in sorted(units)
    }

    annotation = {
        "schema": ANNOTATION_SCHEMA,
        "cohort": {"id": cohort_id, "split": cohort["split"], "units": units},
        "configuration": sidecar["configuration"],
        "independence_documented": sidecar["independence_documented"],
        "independence_ref": independence_ref,
        "repeats": [
            {"id": repeat["id"], "seed": repeat["seed"],
             "cohort_id": cohort_id, "config_sha256": baseline_config_sha,
             "execution_block": repeat["execution_block"]}
            for repeat in sorted(repeats_data, key=lambda value: value["id"])
        ],
        "attempts": attempts,
        "comparison": {
            "cohort_id": cohort_id,
            "baseline_config_sha256": baseline_config_sha,
            "baseline_run_id": baseline_run_id,
            "candidate_run_id": candidate_run_id,
            "candidate_config_sha256": candidate_config_sha,
            "outcomes": outcomes,
        },
    }

    provenance = {
        "schema": PROVENANCE_SCHEMA,
        "comparator": comparator,
        "cohort": {
            "id": cohort_id, "split": cohort["split"],
            "manifest_path": manifest_path, "manifest_sha256": manifest_sha,
            "unit_count": len(units),
        },
        "arms": {"baseline": arms["baseline"], "candidate": arms["candidate"],
                 "rung0_arm": sidecar["rung0_arm"]},
        "configuration_sha256": baseline_config_sha,
        "candidate_config_sha256": candidate_config_sha,
        "reports": sorted(report_provenance, key=lambda record: record["id"]),
        "reference_repeats": provenance_repeats,
        "comparison_source": {
            "report_id": comparison_report_id, "slot": comparison_slot,
            "baseline_run_id": baseline_run_id, "candidate_run_id": candidate_run_id,
            "cycle": comparison_cycle, "seed": comparison_seed,
        },
    }
    return annotation, provenance


def stable_json_bytes(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True, indent=2, allow_nan=False)
            + "\n").encode("utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sidecar", type=Path, help="Explicit provenance sidecar JSON")
    parser.add_argument("--output", type=Path, required=True,
                        help="New path for aamr.rung0-flips.v1 JSON")
    parser.add_argument("--provenance-output", type=Path, required=True,
                        help="New path for the validated source-provenance record")
    args = parser.parse_args(argv)
    try:
        annotation, provenance = convert(args.sidecar)
        annotation_bytes = stable_json_bytes(annotation)
        provenance_bytes = stable_json_bytes(provenance)
        require(args.output.resolve() != args.provenance_output.resolve(),
                "Annotation and provenance outputs must be different paths")
        # Exclusive creation prevents an accidental overwrite of an existing result.
        with args.output.open("xb") as stream:
            stream.write(annotation_bytes)
        try:
            with args.provenance_output.open("xb") as stream:
                stream.write(provenance_bytes)
        except Exception:
            args.output.unlink(missing_ok=True)
            raise
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(2, f"conversion rejected: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
