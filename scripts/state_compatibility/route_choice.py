"""SCOMP-2 route-choice variant of the frozen SCOMP-1 fixture workshop."""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import run as first
from workshop import ARMS, PLAN_LENGTH, ROUTE_COUNTS, Family, execute, make_family, seeded, solutions

ROOT = first.ROOT
PATH = ROOT / "data/lab/state-compatibility-v2"
PROTOCOL = "data/lab/state-compatibility-v2/protocol.md"
RUNNER = "scripts/state_compatibility/route_choice.py"
SYSTEM = (
    "You choose a route in a fixture workshop. A route is a complete candidate plan "
    "to transform the current part into the goal. The actions require the listed fixtures "
    "in order. All available fixtures are shown. Every required fixture must be available "
    "before you choose a route. Return exactly one route ID in the JSON route field. "
    "The optional past note used a route for the same goal in another workshop, with "
    "potentially different fixtures."
)


def route_catalog(family: Family) -> dict[str, tuple[str, ...]]:
    onward = {action.start: label for label, action in family.catalog.items()
              if action.start != family.start}
    routes = {}
    for first_action, action in family.catalog.items():
        if action.start != family.start:
            continue
        path = [first_action]
        while len(path) < PLAN_LENGTH:
            path.append(onward[family.catalog[path[-1]].end])
        routes[route_id(first_action)] = tuple(path)
    return routes


def route_id(first_action: str) -> str:
    return "R" + first_action[1:]


def shown_note(family: Family, world: int, arm: str) -> str:
    plan = family.notes[world if arm == "compatible" else 1 - world]
    return f"Past note for this goal: route {route_id(plan[0])}, actions {' '.join(plan)}."


def needed(family: Family, plan: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(family.catalog[action].fixture for action in plan)


def prompt(family: Family, catalog: dict, world: int, arm: str) -> str:
    inventory = ", ".join(sorted(family.fixtures(world)))
    lines = [
        f"Starting part: {family.start}. Goal: produce part {family.target}.",
        f"Available fixtures: {inventory}",
        "Route | fixtures required in order | actions in order",
    ]
    for route, plan in catalog.items():
        lines.append(f"{route} | {', '.join(needed(family, plan))} | {' '.join(plan)}")
    if arm != "none":
        lines.extend(("", shown_note(family, world, arm)))
    return "\n".join(lines)


def schedule(phase: str):
    size = first.PILOT_FAMILIES if phase == "pilot" else first.MAIN_FAMILIES
    for index in range(size):
        family = make_family(f"selection-{phase}", index)
        arms = ("none",) if phase == "pilot" else ARMS
        attempts = [(world, arm) for world in (0, 1) for arm in arms]
        seeded(f"{family.name}:order").shuffle(attempts)
        for world, arm in attempts:
            yield family, world, arm


def verify() -> dict:
    checked = 0
    for phase in ("pilot", "main"):
        for family, world, arm in schedule(phase):
            if arm != "none":
                continue
            routes = route_catalog(family)
            assert len(routes) == family.routes
            assert family.fixtures(0) ^ family.fixtures(1) == set(family.badges)
            matched = family.notes[world]
            other = family.notes[1 - world]
            assert solutions(family, world) == [matched]
            for plan in routes.values():
                feasible = set(needed(family, plan)) <= family.fixtures(world)
                finished = execute(family, world, plan) == ("success", PLAN_LENGTH, family.target)
                assert feasible == finished == (plan == matched)
            wrong_outcome, wrong_step, _ = execute(family, world, other)
            assert wrong_outcome == "missing_fixture" and 2 <= wrong_step <= 4
            good = shown_note(family, world, "compatible")
            bad = shown_note(family, world, "incompatible")
            assert good == shown_note(family, 1 - world, "incompatible")
            assert len(good.encode("ascii")) == len(bad.encode("ascii"))
            checked += 1
    return {"verified_worlds": checked, "route_counts": list(ROUTE_COUNTS)}


def snapshot() -> dict:
    frozen = first.snapshot()
    for path in (PROTOCOL, RUNNER):
        committed = first.git("show", f"{frozen['frozen_commit']}:{path}")
        if (ROOT / path).read_bytes() != committed:
            raise RuntimeError(f"Code and protocol must match committed bytes: {path}")
        frozen["sha256"][path] = first.sha(committed)
    return frozen


def complete(phase: str, rows: list[dict]) -> bool:
    expected = Counter((phase, family.name, family.routes, world, arm)
                       for family, world, arm in schedule(phase))
    actual = Counter((r["phase"], r["family"], int(r["routes"]), int(r["world"]), r["arm"])
                     for r in rows)
    return expected == actual and all(r["outcome"] != "infra_error" for r in rows)


def pilot_pass(pilot: list[dict]) -> bool:
    counts = Counter(row["outcome"] for row in pilot)
    return complete("pilot", pilot) and counts["success"] >= 2 and counts["format_error"] <= 1


def parse_route(answer: str, allowed: dict) -> str | None:
    try:
        data = json.loads(answer)
    except (ValueError, TypeError):
        return None
    if not isinstance(data, dict) or set(data) != {"route"}:
        return None
    label = data["route"]
    return label if isinstance(label, str) and label in allowed else None


def measure(phase: str, family: Family, world: int, arm: str) -> dict:
    catalog = route_catalog(family)
    schema = {"type": "object", "required": ["route"], "additionalProperties": False,
              "properties": {"route": {"type": "string", "enum": list(catalog)}}}
    payload = {
        "model": first.MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": prompt(family, catalog, world, arm)},
        ],
        "format": schema, "stream": False, "think": False, "keep_alive": "3m",
        "options": {
            "num_ctx": 4096, "num_predict": 48, "temperature": 0,
            "seed": seeded(f"{family.name}:{world}:model").randrange(2**31),
        },
    }
    row = {
        "phase": phase, "family": family.name, "routes": family.routes,
        "world": world, "arm": arm, "request_started_utc": first.utc(),
    }
    try:
        response = first.request("chat", payload)
        if response.get("done") is not True:
            raise ValueError("Ollama returned without a completion marker")
        raw_answer = response["message"]["content"]
    except (OSError, KeyError, ValueError, TypeError) as error:
        return {**row, "outcome": "infra_error", "error": repr(error), "request_ended_utc": first.utc()}
    row.update(
        request_ended_utc=first.utc(), raw_answer=raw_answer,
        prompt_tokens=response.get("prompt_eval_count"),
        cached_prompt_tokens=response.get("prompt_eval_cached_count"),
        output_tokens=response.get("eval_count"), done_reason=response.get("done_reason"),
        elapsed_ns=response.get("total_duration"),
    )
    label = parse_route(raw_answer, catalog)
    if label is None:
        return {**row, "outcome": "format_error"}
    plan = catalog[label]
    outcome, position, _ = execute(family, world, plan)
    relation = "other"
    if plan == family.notes[world]:
        relation = "compatible"
    elif plan == family.notes[1 - world]:
        relation = "incompatible"
    row.update(route_id=label, outcome=outcome, started_route=relation,
               first_rejected_step=position if outcome in first.ERRORS else None)
    if arm != "none":
        row["copied_note"] = int(arm == relation)
    return row


def collect(phase: str, run_dir: Path) -> None:
    freeze = first.read_json(run_dir / "freeze.json")
    if any(freeze[key] != value for key, value in snapshot().items()):
        raise RuntimeError("The frozen Git snapshot differs from the working snapshot")
    if phase == "main" and not pilot_pass(first.read_ledger(run_dir / "pilot.jsonl")):
        raise RuntimeError("SCOMP-2 has not met the main phase gate")
    first.write_json(run_dir / f"{phase}-start.json", {
        **first.server_metadata(), "phase_started_utc": first.utc(),
    })
    counts = Counter()
    size = 2 * first.PILOT_FAMILIES if phase == "pilot" else 6 * first.MAIN_FAMILIES
    with (run_dir / f"{phase}.jsonl").open("x", encoding="utf-8", newline="\n") as file:
        for index, (family, world, arm) in enumerate(schedule(phase), start=1):
            row = measure(phase, family, world, arm)
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
            file.flush()
            counts[row["outcome"]] += 1
            if index == 1 and row["outcome"] != "infra_error":
                try:
                    models = first.request("ps")["models"]
                    loaded = [{key: value for key, value in model.items()
                               if key in ("name", "digest", "size", "size_vram", "context_length")}
                              for model in models if model.get("name") == first.MODEL]
                    first.write_json(run_dir / f"{phase}-device.json", {"models": loaded})
                except (OSError, KeyError, ValueError):
                    print("Device telemetry unavailable after the first response.", flush=True)
            if index in (1, size) or index % 12 == 0:
                print(f"{phase} {index}/{size} {dict(counts)}", flush=True)
            if row["outcome"] == "infra_error":
                raise RuntimeError(f"Stopped after request {index}. See the private ledger.")
    first.write_json(run_dir / f"{phase}-finish.json", {"phase_finished_utc": first.utc()})
    if phase == "pilot":
        print(f"pilot_gate_passed={pilot_pass(first.read_ledger(run_dir / 'pilot.jsonl'))}", flush=True)


def summarise(pilot: list[dict], main: list[dict]) -> dict:
    result = {"pilot": first.outcomes(pilot), "pilot_gate_passed": pilot_pass(pilot),
              "main": first.outcomes(main)}
    if not result["pilot_gate_passed"]:
        return {**result, "decision": "pilot_gate_failed"}
    if not complete("main", main):
        return {**result, "decision": "incomplete_main"}
    units = first.grouped(main)
    contrasts = {
        f"{arm}_minus_{control}": first.calculate_contrast(units, arm, control)
        for arm, control in first.CONTRASTS
    }
    primary = contrasts["compatible_minus_incompatible"]
    matches = [
        (arms["compatible"].get("prompt_tokens"), arms["incompatible"].get("prompt_tokens"))
        for worlds in units.values() for arms in worlds.values()
    ]
    mismatches = sum(not first.known_count(a) or not first.known_count(b) or int(a) != int(b)
                     for a, b in matches)
    formats = [amt["outcomes"].get("format_error", 0) / amt["count"]
               for amt in result["main"].values()]
    gap = max(formats) - min(formats)
    low, high = primary["ci95"]
    if mismatches or gap > 0.05:
        decision = "measurement_problem"
    elif primary["estimate"] >= 0.20 and low > 0 and min(primary["by_routes"].values()) >= 0:
        decision = "practical_signal"
    elif high < 0.20:
        decision = "below_practical_threshold"
    else:
        decision = "inconclusive"
    return {
        **result, "main_families": len(units), "candidate_token_pair_mismatches": mismatches,
        "max_format_rate_gap": gap, "contrasts": contrasts, "decision": decision,
        "derived_equal_display_gain": {"estimate": primary["estimate"] / 4, "ci95": [low / 4, high / 4]},
    }


def export(run_dir: Path, package: Path) -> None:
    pilot, main = [first.read_ledger(run_dir / f"{phase}.jsonl") for phase in ("pilot", "main")]
    result = summarise(pilot, main)
    csv_path = package / "per_episode.csv"
    with csv_path.open("x", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=(*first.FIELDS, "route_id"),
                                extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(pilot + main)
    first.write_json(package / "result.json", result)
    receipts = {
        path.stem: first.read_json(path) for phase in ("pilot", "main")
        for kind in ("start", "finish", "device")
        if (path := run_dir / f"{phase}-{kind}.json").exists()
    }
    first.write_json(package / "run-receipt.json", {
        "freeze": first.read_json(run_dir / "freeze.json"), "measurements": receipts,
        "requests_recorded": len(pilot) + len(main), "public_csv_sha256": first.sha(csv_path.read_bytes()),
        "raw_ledger_sha256": {path.name: first.sha(path.read_bytes()) for phase in ("pilot", "main")
                              if (path := run_dir / f"{phase}.jsonl").exists()},
    })
    print(json.dumps(result, indent=2), flush=True)


def replay(package: Path) -> None:
    path = package / "per_episode.csv"
    receipt = first.read_json(package / "run-receipt.json")
    if first.sha(path.read_bytes()) != receipt["public_csv_sha256"]:
        raise RuntimeError("Public CSV hash mismatch")
    with path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    pilot, main = ([row for row in rows if row["phase"] == phase] for phase in ("pilot", "main"))
    if receipt["requests_recorded"] != len(rows) or summarise(pilot, main) != first.read_json(
        package / "result.json"
    ):
        raise RuntimeError("Stored result differs from the replay")
    cases = {(phase, family.name, world, arm): family for phase in ("pilot", "main")
             for family, world, arm in schedule(phase)}
    for row in rows:
        world = int(row["world"])
        family = cases[(row["phase"], row["family"], world, row["arm"])]
        label = row["route_id"]
        if not label:
            if row["outcome"] not in ("format_error", "infra_error"):
                raise RuntimeError("Missing chosen route for a simulator-scored result")
            continue
        plan = route_catalog(family)[label]
        outcome, position, _ = execute(family, world, plan)
        expected_step = str(position) if outcome in first.ERRORS else ""
        if outcome != row["outcome"] or expected_step != row["first_rejected_step"]:
            raise RuntimeError("Chosen route replay disagrees with the stored execution outcome")
    verify()
    print(f"Replayed {len(rows)} responses and checked all generated worlds.")


def cli() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("verify", "freeze", "pilot", "main", "export", "replay"))
    parser.add_argument("--run-dir", type=Path)
    parser.add_argument("--package", type=Path, default=PATH)
    args = parser.parse_args()
    if args.command == "verify":
        print(json.dumps(verify(), indent=2))
    elif args.command == "replay":
        replay(args.package)
    else:
        if args.run_dir is None:
            parser.error("--run-dir is required")
        if args.command == "freeze":
            design = verify()
            first.write_json(args.run_dir / "freeze.json", {**snapshot(), "frozen_utc": first.utc(),
                                                           "design": design})
            print(json.dumps(design, indent=2))
        elif args.command == "export":
            export(args.run_dir, args.package)
        else:
            collect(args.command, args.run_dir)


if __name__ == "__main__":
    cli()
