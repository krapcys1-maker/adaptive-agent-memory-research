"""Deterministic fixture workshop and crossover generator."""
from __future__ import annotations

import hashlib
import random
from collections import defaultdict
from dataclasses import dataclass

PLAN_LENGTH = 5
ROUTE_COUNTS = (3, 5, 7)
PILOT_FAMILIES = 6
MAIN_FAMILIES = 36
ARMS = ("none", "compatible", "incompatible")
ERRORS = ("unknown_action", "wrong_part", "missing_fixture", "wrong_target")


def seeded(label: str) -> random.Random:
    digest = hashlib.sha256(f"SCOMP-1:{label}".encode()).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


@dataclass(frozen=True)
class Action:
    start: str
    fixture: str
    end: str


@dataclass(frozen=True)
class Family:
    name: str
    routes: int
    start: str
    target: str
    shared_fixtures: tuple[str, ...]
    badges: tuple[str, str]
    catalog: dict[str, Action]
    notes: tuple[tuple[str, ...], tuple[str, ...]]

    def fixtures(self, world: int) -> set[str]:
        return set(self.shared_fixtures) | {self.badges[world]}


def make_family(phase: str, index: int) -> Family:
    name = f"{phase}-{index:02d}"
    rng = seeded(name)
    routes = ROUTE_COUNTS[index % len(ROUTE_COUNTS)]
    parts = rng.sample(range(1, 100), 2 + routes * (PLAN_LENGTH - 1))
    start, target, *middle = (f"P{part:02d}" for part in parts)
    fixtures = [f"F{item:02d}" for item in rng.sample(range(1, 100), routes + 3)]
    shared = tuple(sorted(fixtures[:3]))
    badges = fixtures[3:]
    labels = [f"A{item:02d}" for item in rng.sample(range(1, 100), routes * PLAN_LENGTH)]
    catalog = {}
    notes = []
    for route, badge in enumerate(badges):
        part_offset = route * (PLAN_LENGTH - 1)
        path = [start, *middle[part_offset : part_offset + PLAN_LENGTH - 1], target]
        actions = tuple(labels[route * PLAN_LENGTH : (route + 1) * PLAN_LENGTH])
        gate_step = rng.randrange(1, PLAN_LENGTH - 1)
        for step, action in enumerate(actions):
            required = badge if step == gate_step else rng.choice(shared)
            catalog[action] = Action(path[step], required, path[step + 1])
        if route < 2:
            notes.append(actions)
    return Family(name, routes, start, target, shared, tuple(badges[:2]),
                  dict(sorted(catalog.items())), tuple(notes))


def families(phase: str) -> list[Family]:
    return [make_family(phase, index) for index in range(
        PILOT_FAMILIES if phase == "pilot" else MAIN_FAMILIES
    )]


def execute(family: Family, world: int, plan: tuple[str, ...]) -> tuple[str, int, str]:
    current = family.start
    fixtures = family.fixtures(world)
    for position, identifier in enumerate(plan, start=1):
        action = family.catalog.get(identifier)
        if action is None:
            return "unknown_action", position, current
        if action.start != current:
            return "wrong_part", position, current
        if action.fixture not in fixtures:
            return "missing_fixture", position, current
        current = action.end
    status = "success" if current == family.target else "wrong_target"
    return status, len(plan), current


def solutions(family: Family, world: int) -> list[tuple[str, ...]]:
    """Enumerate five-step solutions with an independent forward graph traversal."""
    by_input = defaultdict(list)
    for label, action in family.catalog.items():
        by_input[action.start].append((label, action))
    paths = [(family.start, ())]
    for _ in range(PLAN_LENGTH):
        paths = [
            (action.end, (*path, label))
            for current, path in paths
            for label, action in by_input[current]
            if action.fixture in family.fixtures(world)
        ]
    return [path for end, path in paths if end == family.target]


def note(plan: tuple[str, ...]) -> str:
    return "Previously successful actions for this goal: " + " ".join(plan)


SYSTEM = (
    "You plan for a fixture workshop. Each action row is "
    "action ID | required current part | required fixture | new current part. "
    "Each action transforms the current part into the new part. Fixtures stay available. "
    "An action fails if its part or fixture is missing. All fixtures available for this "
    "attempt are listed. Output exactly five action IDs in execution order in the JSON "
    "actions array. The fifth action must produce the goal part. Consider all five "
    "requirements before choosing a route. The optional past note describes a prior "
    "attempt for this goal, whose available fixtures may have differed."
)


def prompt(family: Family, world: int, arm: str) -> str:
    lines = [
        f"Starting current part: {family.start}",
        f"Goal: produce part {family.target}.",
        f"Available fixtures: {', '.join(sorted(family.fixtures(world)))}",
        "Action ID | required current part | required fixture | new current part",
    ]
    lines.extend(
        f"{label} | {action.start} | {action.fixture} | {action.end}"
        for label, action in family.catalog.items()
    )
    if arm != "none":
        lines.append("")
        lines.append(note(family.notes[world if arm == "compatible" else 1 - world]))
    return "\n".join(lines)


def verify_design() -> dict:
    checked = 0
    for phase in ("pilot", "main"):
        for family in families(phase):
            assert len(family.catalog) == family.routes * PLAN_LENGTH
            assert family.fixtures(0) ^ family.fixtures(1) == set(family.badges)
            notes = [note(plan) for plan in family.notes]
            assert len(notes[0].encode("ascii")) == len(notes[1].encode("ascii"))
            for world in (0, 1):
                matched = family.notes[world]
                unmatched = family.notes[1 - world]
                assert solutions(family, world) == [matched]
                assert execute(family, world, matched) == ("success", PLAN_LENGTH, family.target)
                failure, step, _ = execute(family, world, unmatched)
                assert failure == "missing_fixture" and 2 <= step <= 4
                base = prompt(family, world, "none")
                assert prompt(family, world, "compatible") == base + "\n\n" + notes[world]
                assert prompt(family, world, "incompatible") == base + "\n\n" + notes[1 - world]
                checked += 1
    return {"verified_worlds": checked, "route_counts": list(ROUTE_COUNTS),
            "pilot_families": PILOT_FAMILIES, "main_families": MAIN_FAMILIES}
