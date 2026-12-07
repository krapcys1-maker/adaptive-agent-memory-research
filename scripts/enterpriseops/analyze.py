"""Replay archived SQLite scores and analyze the preregistered task pairs."""

import argparse
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import random
import re
import sqlite3

from adapter_v2 import strip_sql_prefix
from design import ARMS
from instrument import Corpus, json_bytes, sha, verify_rows
from runner import read_rows


def optional_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else None


SQLITE_CLOCK = re.compile(r"(\bdatetime\s*\(\s*)'now'", re.IGNORECASE)


def replay_clock(query, completed_at):
    # Re-evaluate the benchmark's time window at the archived episode time.
    clock = datetime.fromisoformat(completed_at).astimezone(timezone.utc)
    literal = clock.strftime("%Y-%m-%d %H:%M:%S.%f")
    return SQLITE_CLOCK.sub(lambda match: f"{match[1]}'{literal}'", query)


def replay(task, expected, snapshot):
    if sha(snapshot.read_bytes()) != expected["snapshot_sha256"]:
        raise ValueError(f"{task.id}: snapshot SHA-256 does not match the episode")
    clock_used = False
    with closing(sqlite3.connect(snapshot.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        scores = []
        for item in task.checks:
            check = item["validation_config"]
            if not strip_sql_prefix(check["query"]).lower().startswith(("select", "with")):
                raise ValueError(f"{task.id}: expected a read-only verifier query")
            query = replay_clock(check["query"], expected["completed_at"])
            clock_used |= query != check["query"]
            scores.append(verify_rows([dict(row) for row in db.execute(query)], check))
    if scores != [v["passed"] for v in expected["checks"]] or all(scores) != expected["solved"]:
        raise ValueError(f"{task.id}: replay outcome differs from the original verifier")
    return clock_used


def stage(path, corpus):
    terminal = optional_json(path / "done.json")
    if terminal is None:
        return None, []
    rows = read_rows(path / "episodes.jsonl")
    keys = {(row["task_id"], row["arm"]) for row in rows}
    if len(keys) != len(rows) or len(rows) != terminal["total"]:
        raise ValueError(f"{path.name}: incomplete or duplicate episode records")
    replays = clock_replays = 0
    for row in rows:
        t = corpus.tasks[row["task_id"]]
        if row["seed_sha256"] != t.seed_sha256 or row["domain"] != t.domain:
            raise ValueError("An episode used a different seed or domain")
        if type(row["solved"]) is bool and row["error"] is None:
            snapshot = path / "snapshots" / f"{t.id}--{row['arm']}.sqlite3"
            clock_replays += int(replay(t, row, snapshot))
            replays += 1
    ledger = path / "ledger.jsonl"
    settled = []
    unknown = 0
    if ledger.exists():
        entries = read_rows(ledger)
        reserved = {row["id"]: row["nano"] for row in entries if row["kind"] == "reserved"}
        settled = [row for row in entries if row["kind"] == "settled"]
        if len(reserved) != len(settled) or set(reserved) != {row["id"] for row in settled}:
            raise ValueError("Ledger contains an unmatched or duplicate provider attempt")
        if sum(row["nano"] for row in settled) != round(terminal["billed_usd"] * 1_000_000_000):
            raise ValueError("Ledger and terminal cost differ")
        unknown = sum(row["nano"] for row in settled if row["usage_unknown"]) / 1_000_000_000
    return {
        **terminal, "replayed_snapshots": replays, "clock_bound_replays": clock_replays,
        "provider_attempts": len(settled),
        "unknown_usage_reserve_usd": unknown, "episodes_sha256": sha((path / "episodes.jsonl").read_bytes()),
    }, rows


def complete_triplets(rows, targets):
    by_task = defaultdict(dict)
    for row in rows:
        if row["error"] is None and type(row["solved"]) is bool:
            by_task[row["task_id"]][row["arm"]] = row
    if any(key not in targets for key in by_task):
        raise ValueError("Full run contains tasks outside the locked note allocation")
    return [by_task[key] for key in sorted(targets) if set(by_task[key]) == set(ARMS)]


def percentile(sorted_samples, fraction):
    pos = fraction * (len(sorted_samples) - 1)
    low = int(pos)
    high = min(low + 1, len(sorted_samples) - 1)
    return sorted_samples[low] + (pos - low) * (sorted_samples[high] - sorted_samples[low])


def contrast(triples, arm, control):
    if not triples:
        return {"n": 0, "gains": 0, "losses": 0, "diff_pp": None, "cluster_ci_pp": None}
    store = defaultdict(lambda: defaultdict(list))
    gains = losses = 0
    for rows in triples:
        a, b = rows[arm], rows[control]
        gain = int(a["solved"]) - int(b["solved"])
        gains += gain == 1
        losses += gain == -1
        store[a["domain"]][a["seed_sha256"]].append(gain)
    strata = [[(sum(group), len(group)) for _, group in sorted(clusters.items())]
              for _, clusters in sorted(store.items())]
    rng = random.Random(20261204)
    samples = []
    for _ in range(10_000):
        sample = [group for groups in strata for group in rng.choices(groups, k=len(groups))]
        samples.append(100 * sum(group[0] for group in sample) / sum(group[1] for group in sample))
    samples.sort()
    n = len(triples)
    return {"n": n, "gains": gains, "losses": losses, "diff_pp": 100 * (gains - losses) / n,
            "cluster_ci_pp": [percentile(samples, 0.025), percentile(samples, 0.975)]}


def rates(rows, matched):
    result = {}
    for arm in ARMS:
        members = [r for r in rows if r["arm"] == arm]
        matched_rows = [item[arm] for item in matched]
        steps = sum(r["steps"] for r in matched_rows)
        result[arm] = {
            "attempted": len(members), "missing": sum(r["error"] is not None for r in members),
            "solved_any_scored": sum(r["solved"] is True for r in members),
            "solved_complete": sum(r["solved"] is True for r in matched_rows),
            "format_errors": sum(r["format_errors"] for r in matched_rows),
            "steps": steps, "turn_limits": sum(r["stop"] == "turn_limit" for r in members),
            "failed_tools": sum(r["failed_tools"] for r in matched_rows),
            "truncated_observations": sum(r["truncated_observations"] for r in matched_rows),
        }
    return result


def verdict(pairs, arms, contrasts, frozen, eligible):
    match = arms["mismatched"]
    rel = arms["retrieved"]
    format_gap = 100 * abs(rel["format_errors"] / max(1, rel["steps"])
                           - match["format_errors"] / max(1, match["steps"]))
    abs_first_token_gaps = [
        abs(rows["retrieved"]["first_input_tokens"] - rows["mismatched"]["first_input_tokens"])
        for rows in pairs
    ]
    token_gap = sum(abs_first_token_gaps) / max(1, len(pairs))
    actual_seeds = len({rows["none"]["seed_sha256"] for rows in pairs})
    gate = frozen["transfer_gate"]
    diagnostic = {
        "complete_share": len(pairs) / eligible, "format_gap_pp": format_gap,
        "mean_absolute_first_input_token_gap": token_gap, "complete_seed_clusters": actual_seeds,
    }
    if (diagnostic["complete_share"] < gate["min_completed_share"]
            or format_gap > frozen["format_gap_limit_pp"] or token_gap > 12):
        return "measurement_problem", diagnostic
    primary = contrasts["retrieved_minus_mismatched"]
    lo, hi = primary["cluster_ci_pp"]
    threshold = frozen["practical_threshold_pp"]
    if primary["diff_pp"] >= threshold and lo > 0 and contrasts["retrieved_minus_none"]["diff_pp"] > 0:
        outcome = "positive"
    elif primary["diff_pp"] <= -threshold and hi < 0:
        outcome = "adverse"
    elif -threshold < lo and hi < threshold:
        outcome = "small_effect"
    else:
        outcome = "inconclusive"
    return outcome, diagnostic


def analyze(source, frozen_plan, revision=1):
    frozen = json.loads(frozen_plan.read_text(encoding="utf-8"))
    corpus = Corpus(source)
    if corpus.hashes != frozen["input_sha256"]:
        raise ValueError("Archived episodes and public benchmark hashes are incompatible")
    phases = {}
    data = {}
    for name in ("haiku-pilot", "qwen-pilot", "haiku-donors", "haiku-full"):
        phase_path = name + "-r2" if revision == 2 and name == "haiku-full" else name
        phases[name], data[name] = stage(source / phase_path, corpus)
        if phases[name] and phases[name]["plan_sha256"] != sha(frozen_plan.read_bytes()):
            raise ValueError("Stage was run under a different plan")
    gate = optional_json(source / "pilot-gate.json")
    allocation_path = "allocation-v2.json" if revision == 2 else "full-allocation.json"
    allocation = optional_json(source / allocation_path)
    report = {"study_id": "ENTOPS-MEM-2" if revision == 2 else frozen["experiment_id"],
              "phases": phases, "pilot_gate": gate,
              "allocation": {k: v for k, v in allocation.items() if k != "units"} if allocation else None}
    rows = data["haiku-full"]
    pairs = []
    if phases["haiku-full"]:
        targets = {unit["task_id"] for unit in allocation["units"]}
        expected = {(target, arm) for target in targets for arm in ARMS}
        if expected != {(row["task_id"], row["arm"]) for row in rows}:
            raise ValueError("The completed episode set differs from the locked trial")
        pairs = complete_triplets(rows, targets)
        controls = [("retrieved", "mismatched"), ("retrieved", "none"), ("mismatched", "none")]
        contrasts = {f"{a}_minus_{b}": contrast(pairs, a, b) for a, b in controls}
        arms = rates(rows, pairs)
        decision, diagnostics = verdict(pairs, arms, contrasts, frozen, len(targets))
        report.update({"decision": decision, "arms": arms, "contrasts": contrasts, "diagnostics": diagnostics})
    elif allocation and not allocation["advance"]:
        report["decision"] = "coverage_gate_stopped"
    elif gate and not gate["advance"]:
        report["decision"] = "pilot_gate_stopped"
    else:
        report["decision"] = "running"
    retained = rows if rows else data["haiku-pilot"]
    complete = {item["none"]["task_id"] for item in pairs}
    sanitized = []
    for row in retained:
        fields = ("unit", "arm", "domain", "seed_sha256", "solved", "steps", "error", "format_errors", "snapshot_sha256")
        record = {key: row.get(key) for key in fields}
        if rows and record["unit"] not in complete and not record["error"]:
            record["error"] = "incomplete_triplet"
        sanitized.append(record)
    return report, sanitized


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--revision", type=int, choices=(1, 2), default=1)
    args = parser.parse_args()
    report, episodes = analyze(args.source, args.plan, args.revision)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "analysis.json").write_bytes(json_bytes(report) + b"\n")
    (args.output / "measured-episodes.jsonl").write_bytes(
        b"".join(json_bytes(row) + b"\n" for row in episodes)
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
