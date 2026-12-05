"""Freeze and run SCOMP-1, then export or replay the compact evidence."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import statistics
import subprocess
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener

from workshop import (
    ARMS, ERRORS, MAIN_FAMILIES, PILOT_FAMILIES, PLAN_LENGTH, ROUTE_COUNTS,
    SYSTEM, Family, execute, families, prompt, seeded, verify_design,
)

ROOT = Path(__file__).resolve().parents[2]
MODEL = "qwen3.5:9b-q4_K_M"
DIGEST = "56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90"
FILES = (
    "scripts/state_compatibility/workshop.py",
    "scripts/state_compatibility/run.py",
    "data/lab/state-compatibility-v1/protocol.md",
)
FIELDS = (
    "phase", "family", "routes", "world", "arm", "outcome", "first_rejected_step",
    "started_route", "copied_note", "prompt_tokens", "cached_prompt_tokens",
    "output_tokens", "done_reason",
)
SCHEMA = {
    "type": "object",
    "properties": {
        "actions": {
            "type": "array", "minItems": PLAN_LENGTH, "maxItems": PLAN_LENGTH,
            "items": {"type": "string", "pattern": "^A[0-9]{2}$"},
        },
    },
    "required": ["actions"],
    "additionalProperties": False,
}
CONTRASTS = (("compatible", "incompatible"), ("compatible", "none"), ("incompatible", "none"))
OPENER = build_opener(ProxyHandler({}))


def utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: dict) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as file:
        json.dump(value, file, indent=2, sort_keys=True)
        file.write("\n")


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=ROOT)


def snapshot() -> dict:
    commit = git("rev-parse", "HEAD").decode().strip()
    hashes = {}
    for path in FILES:
        blob = git("show", f"{commit}:{path}")
        if (ROOT / path).read_bytes() != blob:
            raise RuntimeError(f"Code and protocol must match the committed bytes: {path}")
        hashes[path] = sha(blob)
    return {"frozen_commit": commit, "sha256": hashes}


def require_freeze(run_dir: Path) -> dict:
    freeze = read_json(run_dir / "freeze.json")
    current = snapshot()
    if any(freeze[key] != value for key, value in current.items()):
        raise RuntimeError("The frozen Git snapshot differs from the working snapshot")
    return freeze


def request(path: str, payload: dict | None = None) -> dict:
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    req = Request(f"http://127.0.0.1:11434/api/{path}", data=body,
                  headers={"Content-Type": "application/json"})
    with OPENER.open(req, timeout=90) as response:
        return json.load(response)


def server_metadata() -> dict:
    same_model = [model for model in request("tags")["models"] if model["name"] == MODEL]
    if len(same_model) != 1 or same_model[0]["digest"] != DIGEST:
        raise RuntimeError("The local Ollama tag does not match the frozen model digest")
    return {"model": MODEL, "digest": DIGEST, "ollama_version": request("version")["version"]}


def schedule(phase: str):
    for family in families(phase):
        arms = ("none",) if phase == "pilot" else ARMS
        attempts = [(world, arm) for world in (0, 1) for arm in arms]
        seeded(f"{family.name}:order").shuffle(attempts)
        for world, arm in attempts:
            yield family, world, arm


def parse_plan(answer: str) -> tuple[str, ...] | None:
    try:
        data = json.loads(answer)
    except (ValueError, TypeError):
        return None
    if not isinstance(data, dict) or set(data) != {"actions"}:
        return None
    actions = data["actions"]
    if not isinstance(actions, list) or len(actions) != PLAN_LENGTH:
        return None
    if not all(isinstance(item, str) and re.fullmatch(r"A[0-9]{2}", item) for item in actions):
        return None
    return tuple(actions)


def record(phase: str, family: Family, world: int, arm: str) -> dict:
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": prompt(family, world, arm)},
        ],
        "format": SCHEMA, "stream": False, "think": False, "keep_alive": "3m",
        "options": {
            "num_ctx": 4096, "num_predict": 96, "temperature": 0,
            "seed": seeded(f"{family.name}:{world}:model").randrange(2**31),
        },
    }
    row = {
        "phase": phase, "family": family.name, "routes": family.routes, "world": world,
        "arm": arm, "request_started_utc": utc(),
    }
    try:
        response = request("chat", payload)
        if response.get("done") is not True:
            raise ValueError("Ollama returned without a completion marker")
        raw_answer = response["message"]["content"]
    except (OSError, KeyError, ValueError, TypeError) as error:
        return {**row, "outcome": "infra_error", "error": repr(error), "request_ended_utc": utc()}
    row.update(
        request_ended_utc=utc(), raw_answer=raw_answer,
        prompt_tokens=response.get("prompt_eval_count"),
        cached_prompt_tokens=response.get("prompt_eval_cached_count"),
        output_tokens=response.get("eval_count"), done_reason=response.get("done_reason"),
        elapsed_ns=response.get("total_duration"),
    )
    plan = parse_plan(raw_answer)
    if plan is None:
        return {**row, "outcome": "format_error"}
    outcome, position, _ = execute(family, world, plan)
    first = plan[0]
    started = "other"
    if first == family.notes[world][0]:
        started = "compatible"
    elif first == family.notes[1 - world][0]:
        started = "incompatible"
    row.update(outcome=outcome, first_rejected_step=position if outcome in ERRORS else None,
               started_route=started)
    if arm != "none":
        shown = family.notes[world if arm == "compatible" else 1 - world]
        row["copied_note"] = int(plan == shown)
    return row


def read_ledger(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file]


def complete(phase: str, rows: list[dict]) -> bool:
    expected = Counter((phase, family.name, family.routes, world, arm)
                       for family, world, arm in schedule(phase))
    actual = Counter((r["phase"], r["family"], int(r["routes"]), int(r["world"]), r["arm"])
                     for r in rows)
    return expected == actual and all(r["outcome"] != "infra_error" for r in rows)


def pilot_pass(rows: list[dict]) -> bool:
    results = Counter(row["outcome"] for row in rows)
    return (complete("pilot", rows) and 2 <= results["success"] <= 10
            and results["format_error"] <= 1)


def collect(phase: str, run_dir: Path) -> None:
    require_freeze(run_dir)
    if phase == "main" and not pilot_pass(read_ledger(run_dir / "pilot.jsonl")):
        raise RuntimeError("The pilot did not meet the frozen main phase gate")
    metadata = server_metadata()
    method = run_dir / f"{phase}-start.json"
    write_json(method, {**metadata, "phase_started_utc": utc()})
    ledger = run_dir / f"{phase}.jsonl"
    counts = Counter()
    size = 2 * PILOT_FAMILIES if phase == "pilot" else 6 * MAIN_FAMILIES
    with ledger.open("x", encoding="utf-8", newline="\n") as file:
        for index, (family, world, arm) in enumerate(schedule(phase), start=1):
            row = record(phase, family, world, arm)
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
            file.flush()
            counts[row["outcome"]] += 1
            if index == 1 and row["outcome"] != "infra_error":
                try:
                    models = request("ps")["models"]
                    loaded = [{key: value for key, value in model.items()
                               if key in ("name", "digest", "size", "size_vram", "context_length")}
                              for model in models if model.get("name") == MODEL]
                    write_json(run_dir / f"{phase}-device.json", {"models": loaded})
                except (OSError, KeyError, ValueError):
                    print("Device telemetry unavailable after the first response.", flush=True)
            if index in (1, size) or index % 12 == 0:
                print(f"{phase} {index}/{size} {dict(counts)}", flush=True)
            if row["outcome"] == "infra_error":
                raise RuntimeError(f"Stopped after request {index}. See the private ledger.")
    write_json(run_dir / f"{phase}-finish.json", {"phase_finished_utc": utc()})
    if phase == "pilot":
        print(f"pilot_gate_passed={pilot_pass(read_ledger(ledger))}", flush=True)


def quantile(values: list[float], fraction: float) -> float:
    position = fraction * (len(values) - 1)
    left = int(position)
    return values[left] + (position - left) * (values[left + 1] - values[left])


def grouped(rows: list[dict]) -> dict[str, dict]:
    units = {}
    for row in rows:
        key = (row["family"], int(row["routes"]))
        world = int(row["world"])
        units.setdefault(key, {}).setdefault(world, {})[row["arm"]] = row
    return units


def calculate_contrast(units: dict, treatment: str, control: str) -> dict:
    groups = {routes: [] for routes in ROUTE_COUNTS}
    points = []
    for (_, routes), worlds in sorted(units.items()):
        differences = [
            int(arms[treatment]["outcome"] == "success") - int(arms[control]["outcome"] == "success")
            for arms in worlds.values()
        ]
        groups[routes].append(sum(differences) / len(differences))
        points.extend(differences)

    all_groups = list(groups.values())
    rng = seeded("family-stratified-bootstrap")
    draws = sorted(
        sum(sum(rng.choices(items, k=len(items))) for items in all_groups) / len(units)
        for _ in range(10_000)
    )
    return {
        "estimate": statistics.mean(points), "ci95": [quantile(draws, f) for f in (0.025, 0.975)],
        "wins": points.count(1), "losses": points.count(-1), "ties": points.count(0),
        "by_routes": {str(routes): statistics.mean(values) for routes, values in groups.items()},
    }


def outcomes(rows: list[dict]) -> dict:
    by_arm = {}
    for arm in ARMS:
        sample = [row for row in rows if row["arm"] == arm]
        if sample:
            by_arm[arm] = {
                "count": len(sample), "outcomes": dict(Counter(row["outcome"] for row in sample)),
                "starts": dict(Counter(row["started_route"] for row in sample if row.get("started_route"))),
                "exact_note_copies": sum(int(row["copied_note"]) for row in sample
                                         if row.get("copied_note") not in ("", None)),
                "output_tokens": sum(int(row["output_tokens"]) for row in sample
                                     if row.get("output_tokens") not in ("", None)),
            }
    return by_arm


def known_count(value) -> bool:
    return value not in (None, "") and int(value) > 0


def summarise(pilot: list[dict], main: list[dict]) -> dict:
    results = {"pilot": outcomes(pilot), "pilot_gate_passed": pilot_pass(pilot), "main": outcomes(main)}
    if not results["pilot_gate_passed"]:
        return {**results, "decision": "pilot_gate_failed"}
    if not complete("main", main):
        return {**results, "decision": "incomplete_main"}
    units = grouped(main)
    contrasts = {
        f"{treatment}_minus_{control}": calculate_contrast(units, treatment, control)
        for treatment, control in CONTRASTS
    }
    primary = contrasts["compatible_minus_incompatible"]
    note_pairs = [(rowset["compatible"], rowset["incompatible"])
                  for worldset in units.values() for rowset in worldset.values()]
    token_mismatch = sum(
        not known_count(a.get("prompt_tokens")) or not known_count(b.get("prompt_tokens"))
        or int(a["prompt_tokens"]) != int(b["prompt_tokens"])
        for a, b in note_pairs
    )
    formats = [amt["outcomes"].get("format_error", 0) / amt["count"]
               for amt in results["main"].values()]
    format_gap = max(formats) - min(formats)
    low, high = primary["ci95"]
    if token_mismatch or format_gap > 0.05:
        decision = "measurement_problem"
    elif primary["estimate"] >= 0.20 and low > 0 and min(primary["by_routes"].values()) >= 0:
        decision = "practical_signal"
    elif high < 0.20:
        decision = "below_practical_threshold"
    else:
        decision = "inconclusive"
    return {
        **results, "main_families": len(units), "candidate_token_pair_mismatches": token_mismatch,
        "max_format_rate_gap": format_gap, "contrasts": contrasts, "decision": decision,
        "derived_equal_display_gain": {"estimate": primary["estimate"] / 4, "ci95": [low / 4, high / 4]},
    }


def export(run_dir: Path, target: Path) -> None:
    pilot, main = [read_ledger(run_dir / f"{phase}.jsonl") for phase in ("pilot", "main")]
    result = summarise(pilot, main)
    with (target / "per_episode.csv").open("x", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(pilot + main)
    write_json(target / "result.json", result)
    freeze = read_json(run_dir / "freeze.json")
    phase_names = ("start", "finish", "device")
    receipts = {
        path.stem: read_json(path) for phase in ("pilot", "main") for kind in phase_names
        if (path := run_dir / f"{phase}-{kind}.json").exists()
    }
    receipt = {
        "freeze": freeze, "measurements": receipts, "requests_recorded": len(pilot) + len(main),
        "raw_ledger_sha256": {path.name: sha(path.read_bytes()) for phase in ("pilot", "main")
                              if (path := run_dir / f"{phase}.jsonl").exists()},
        "public_csv_sha256": sha((target / "per_episode.csv").read_bytes()),
    }
    write_json(target / "run-receipt.json", receipt)
    print(json.dumps(result, indent=2), flush=True)


def replay(target: Path) -> None:
    path = target / "per_episode.csv"
    receipt = read_json(target / "run-receipt.json")
    if sha(path.read_bytes()) != receipt["public_csv_sha256"]:
        raise RuntimeError("Public CSV hash mismatch")
    with path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    pilot, main = ([row for row in rows if row["phase"] == phase] for phase in ("pilot", "main"))
    if summarise(pilot, main) != read_json(target / "result.json"):
        raise RuntimeError("Stored result differs from the replay")
    if len(rows) != receipt["requests_recorded"]:
        raise RuntimeError("Stored coverage differs from the CSV")
    verify_design()
    print(f"Replayed {len(rows)} responses and checked all generated worlds.")


def cli() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("verify", "freeze", "pilot", "main", "export", "replay"))
    parser.add_argument("--run-dir", type=Path)
    parser.add_argument("--package", type=Path, default=ROOT / "data/lab/state-compatibility-v1")
    args = parser.parse_args()
    if args.command == "verify":
        print(json.dumps(verify_design(), indent=2))
    elif args.command == "replay":
        replay(args.package)
    else:
        if args.run_dir is None:
            parser.error("--run-dir is required")
        if args.command == "freeze":
            design = verify_design()
            write_json(args.run_dir / "freeze.json", {**snapshot(), "frozen_utc": utc(), "design": design})
            print(json.dumps(design, indent=2))
        elif args.command == "export":
            export(args.run_dir, args.package)
        else:
            collect(args.command, args.run_dir)


if __name__ == "__main__":
    cli()
