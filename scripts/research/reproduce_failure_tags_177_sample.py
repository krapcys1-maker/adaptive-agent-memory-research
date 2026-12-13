#!/usr/bin/env python3
"""Reproduce the selected 20 records and rule-based tags for AAMR issue #177.

Run at the repository root:
    python scripts/research/reproduce_failure_tags_177_sample.py

The source snapshot and selected line numbers are intentionally pinned to keep
this report reproducible. Refresh the report if the source records or rule
implementation change.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.alfworld_cpu.failure_tags import tag_failure  # noqa: E402

SOURCE_COMMIT = "0489724ce5b0c94fc70ae25ee372f25bc0ca8e23"
CELLS = {
    "B03": Path("data/contrib/placebo-v4-B03-r1-mt0-fr0/records.jsonl"),
    "B07": Path("data/contrib/placebo-v4-B07-r1-mt8-fr0/records.jsonl"),
}
EXPECTED_LINES = {
    "B03": [45, 17, 4, 47, 23, 6, 53, 26, 44, 46],
    "B07": [31, 46, 30, 36, 53, 47, 28, 57, 45, 50],
}
EXPECTED_FAILED = {"B03": 30, "B07": 22}
EXPECTED_UNITS = {"B03": 13, "B07": 11}
EXPECTED_TAGS = {
    "B03": {
        45: ["format"],
        17: ["format", "search_exhausted"],
        4: ["format", "skipped_transform", "loop"],
        47: ["format"],
        23: ["format", "skipped_transform"],
        6: ["format", "search_exhausted"],
        53: ["format", "skipped_transform"],
        26: ["format", "search_exhausted"],
        44: ["format"],
        46: ["format"],
    },
    "B07": {
        31: ["format", "skipped_transform", "loop"],
        46: ["format", "skipped_transform"],
        30: ["format", "skipped_transform", "loop"],
        36: ["format"],
        53: ["format", "skipped_transform"],
        47: ["format", "loop"],
        28: ["format"],
        57: ["format"],
        45: ["format"],
        50: ["format", "two_object_bookkeeping"],
    },
}
TAG_ORDER = (
    "format",
    "skipped_transform",
    "desklamp_procedure",
    "search_exhausted",
    "two_object_bookkeeping",
    "loop",
)
EARLIER_PREFIXES = ("look_at_obj_in_light-", "pick_and_place_simple-")


def load_failed_records(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, raw in enumerate(handle, start=1):
            if not raw.strip():
                continue
            record = json.loads(raw)
            if record.get("solved") is not False:
                continue
            unit = record.get("unit")
            if not isinstance(unit, str) or not unit:
                raise ValueError(f"{path}:{line_number}: failed record has no unit")
            record["_source_line"] = line_number
            records.append(record)
    return records


def task_name(unit: str) -> str:
    """Return the game-task path component from a published unit path."""
    if "~train/" not in unit:
        raise ValueError(f"unit path is missing the '~train/' segment: {unit}")
    tail = unit.split("~train/", 1)[1]
    return tail.split("/trial_", 1)[0]


def extract_goal(record: dict[str, Any], path: Path) -> str:
    evidence = record.get("evidence")
    evidence_text = str(evidence)
    start = evidence_text.find("goal:")
    end = evidence_text.find("| won:", start)
    if start < 0 or end < 0:
        raise ValueError(f"{path}: cannot extract goal from evidence")
    return evidence_text[start + len("goal:"):end].strip()


def select_first_failed_per_unit(
    records: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[str]]:
    first_by_unit: dict[str, dict[str, Any]] = {}
    for record in records:
        # Keep the first failed occurrence in source-file order for each unit.
        first_by_unit.setdefault(record["unit"], record)

    sorted_units = sorted(first_by_unit)
    selected = [first_by_unit[unit] for unit in sorted_units[:10]]
    return selected, sorted_units


def audit_cell(cell: str, relative_path: Path) -> tuple[dict[str, Any], Counter[str]]:
    path = ROOT / relative_path
    if not path.is_file():
        raise FileNotFoundError(f"Missing source file: {path}")

    failed = load_failed_records(path)
    selected, sorted_units = select_first_failed_per_unit(failed)
    if len(failed) != EXPECTED_FAILED[cell]:
        raise AssertionError(
            f"{cell}: expected {EXPECTED_FAILED[cell]} failed records; got {len(failed)}"
        )
    if len(sorted_units) != EXPECTED_UNITS[cell]:
        raise AssertionError(
            f"{cell}: expected {EXPECTED_UNITS[cell]} distinct failed units; "
            f"got {len(sorted_units)}"
        )

    selected_lines = [record["_source_line"] for record in selected]
    if selected_lines != EXPECTED_LINES[cell]:
        raise AssertionError(
            f"{cell}: selection changed. Expected {EXPECTED_LINES[cell]}, "
            f"got {selected_lines}. Refresh the report only after reviewing the diff."
        )

    task_names = [task_name(unit) for unit in sorted_units]
    earlier_prefix_units = [
        task for task in task_names if task.startswith(EARLIER_PREFIXES)
    ]
    if earlier_prefix_units:
        raise AssertionError(
            f"{cell}: earlier task families are now present: {earlier_prefix_units}"
        )

    rows: list[dict[str, Any]] = []
    counts: Counter[str] = Counter()
    for record in selected:
        goal = extract_goal(record, path)
        actions = record.get("actions")
        if not isinstance(actions, list):
            raise ValueError(
                f"{path}:{record['_source_line']}: actions must be a list"
            )
        # No per-step admissible-action observations are available in these files.
        tags = tag_failure(goal, actions, observations=None)
        expected_tags = EXPECTED_TAGS[cell][record["_source_line"]]
        if tags != expected_tags:
            raise AssertionError(
                f"{cell} L{record['_source_line']}: expected tags {expected_tags}, got {tags}"
            )
        counts.update(tags)
        rows.append(
            {
                "line": record["_source_line"],
                "arm": record.get("arm"),
                "unit": record["unit"],
                "goal": goal,
                "tags": tags,
            }
        )

    result = {
        "source_file": relative_path.as_posix(),
        "failed_records": len(failed),
        "distinct_failed_units": len(sorted_units),
        "failed_unit_families": sorted({name.split("-", 1)[0] for name in task_names}),
        "earlier_prefix_units": earlier_prefix_units,
        "selected_records": rows,
        "tag_positive_counts": {
            tag: counts.get(tag, 0) for tag in TAG_ORDER if counts.get(tag, 0)
        },
    }
    return result, counts


def main() -> None:
    combined: Counter[str] = Counter()
    results: dict[str, Any] = {}
    for cell, relative_path in CELLS.items():
        result, counts = audit_cell(cell, relative_path)
        results[cell] = result
        combined.update(counts)

    output = {
        "source_commit": SOURCE_COMMIT,
        "selection_rule": (
            "Filter solved=false; keep the first failed record per unit in file order; "
            "sort distinct full unit paths lexicographically; take the first ten per cell."
        ),
        "observations": None,
        "cells": results,
        "combined_tag_positive_counts": {
            tag: combined.get(tag, 0) for tag in TAG_ORDER if combined.get(tag, 0)
        },
    }
    print(json.dumps(output, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
