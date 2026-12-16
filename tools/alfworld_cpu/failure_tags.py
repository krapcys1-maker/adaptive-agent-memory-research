"""Conservative, rule-based failure tags for ALFWorld action logs.

These are observable patterns, not causal explanations. Admissibility is checked
only when the corresponding observations include the admissible command list.
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

LOOP_THRESHOLD = 5
DEFAULT_STEP_LIMIT = 50

ACTION_TAG = re.compile(r"<action>\s*(.*?)\s*</action>", re.I | re.S)
TRANSFORM_GOAL = re.compile(
    r"\b(?:put|place)\s+(?:a\b|an\b|some\b|the\b)\s+(clean|hot|heated|warm|cool|cooled|cold)\s+([a-z][a-z0-9_-]*)\b",
    re.I,
)
TRANSFORM_VERB_GOAL = re.compile(r"\b(clean|heat|cool)\s+(?:(?:a|an|some|the)\b\s+)?([a-z][a-z0-9_-]*)\b", re.I)
TRANSFORM_ACTION = re.compile(r"^(clean|heat|cool)\s+([a-z][a-z0-9_-]*)\s+(?:\d+\s+)?with\s+", re.I)
PLACEMENT = re.compile(
    r"^(?:move|put)\s+([a-z][a-z0-9_-]*)\s+(\d+)\s+(?:to|in/on|in|on)\s+([a-z][a-z0-9_-]*)\s*\d*\b",
    re.I,
)
TAKE = re.compile(r"^take\s+([a-z][a-z0-9_-]*)\s+(\d+)\s+from\s+", re.I)
GOAL_RECEPTACLE = re.compile(r"\b(?:in|on)\s+(?:the\s+)?([a-z][a-z0-9_-]*)\b", re.I)
TWO_OBJECT_GOAL = re.compile(r"\b(?:put|place|find)\s+two\s+([a-z][a-z0-9_-]*)\b", re.I)
LOOK_GOAL = re.compile(
    r"\b(?:look\s+at|examine)\s+(?:(?:a|an|some|the)\b\s+)?([a-z][a-z0-9_-]*)\b"
    r".*\b(?:under|with)\b.*\b(?:desk\s*lamp|desklamp|lamp)\b",
    re.I,
)
USE_LAMP = re.compile(r"^use\s+(?:(?:desk\s*)?lamp|desklamp)\s+\d+\b", re.I)
GOAL_OBJECT = re.compile(
    r"\b(?:put|place|find|examine|look\s+at)\s+(?:(?:two|a|an|some|the)\b\s+)?([a-z][a-z0-9_-]*)\b",
    re.I,
)


def _key(word: str) -> str:
    word = word.casefold()
    irregular = {"knives": "knife", "mice": "mouse", "geese": "goose", "teeth": "tooth", "feet": "foot"}
    if word in irregular:
        return irregular[word]
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith(("ches", "shes", "xes", "zes", "oes")):
        return word[:-2]
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word


def _action(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    raw = value.strip()
    if not raw or raw.casefold() in {"none", "null", "<none>"}:
        return None
    tagged = ACTION_TAG.search(raw)
    if tagged:
        raw = tagged.group(1).strip()
    elif any(marker in raw.casefold() for marker in ("<action", "</action", "<think", "</think")):
        return None
    return " ".join(raw.casefold().split()) or None


def _admissible(observations: Any, index: int) -> set[str] | None:
    raw = None
    if isinstance(observations, Mapping):
        raw = observations.get("admissible_actions")
        if isinstance(raw, Sequence) and not isinstance(raw, (str, bytes)):
            if raw and isinstance(raw[0], Sequence) and not isinstance(raw[0], (str, bytes)):
                raw = raw[index] if index < len(raw) else None
    elif isinstance(observations, Sequence) and not isinstance(observations, (str, bytes)):
        if index < len(observations) and isinstance(observations[index], Mapping):
            raw = observations[index].get("admissible_actions")
    if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)):
        return None
    return {" ".join(x.casefold().split()) for x in raw if isinstance(x, str) and x.strip()}


def _transform(goal: str) -> tuple[str, str] | None:
    found = TRANSFORM_GOAL.search(goal)
    if found:
        adjective, target = found.groups()
        required = {"clean": "clean", "hot": "heat", "heated": "heat", "warm": "heat",
                    "cool": "cool", "cooled": "cool", "cold": "cool"}[adjective.casefold()]
        return required, _key(target)
    found = TRANSFORM_VERB_GOAL.search(goal)
    if found and " and put " in goal.casefold():
        return found.group(1).casefold(), _key(found.group(2))
    return None


def _goal_receptacle(goal: str) -> str | None:
    """Return the final 'in/on' destination named by a placement goal, if present."""
    matches = list(GOAL_RECEPTACLE.finditer(goal))
    return _key(matches[-1].group(1)) if matches else None


def _has_skipped_transform(goal: str, actions: list[str | None]) -> bool:
    requirement = _transform(goal)
    receptacle = _goal_receptacle(goal)
    if requirement is None or receptacle is None:
        return False
    verb, target = requirement
    transformed = []
    placed_in_goal = []
    for index, action in enumerate(actions):
        if not action:
            continue
        match = TRANSFORM_ACTION.match(action)
        if match and match.group(1).casefold() == verb and _key(match.group(2)) == target:
            transformed.append(index)
        match = PLACEMENT.match(action)
        if match and _key(match.group(1)) == target and _key(match.group(3)) == receptacle:
            placed_in_goal.append(index)
    if not placed_in_goal:
        return False
    first_goal_placement = min(placed_in_goal)
    return not any(index < first_goal_placement for index in transformed)


def _has_desklamp_failure(goal: str, actions: list[str | None]) -> bool:
    """Tag only an attempted desk-lamp use that never occurs while holding the target."""
    found = LOOK_GOAL.search(goal)
    if not found:
        return False
    target = _key(found.group(1))
    holding = False
    used_lamp = False
    used_lamp_while_holding = False
    for action in actions:
        if not action:
            continue
        taken = TAKE.match(action)
        placed = PLACEMENT.match(action)
        if taken and _key(taken.group(1)) == target:
            holding = True
        elif placed and _key(placed.group(1)) == target:
            holding = False
        elif USE_LAMP.match(action):
            used_lamp = True
            if holding:
                used_lamp_while_holding = True
    return used_lamp and not used_lamp_while_holding

def _target(goal: str) -> str | None:
    requirement = _transform(goal)
    if requirement:
        return requirement[1]
    found = TWO_OBJECT_GOAL.search(goal) or GOAL_OBJECT.search(goal)
    return _key(found.group(1)) if found else None


def _search_exhausted(
    goal: str,
    actions: list[str | None],
    observations: Any,
    step_limit: int | None = None,
) -> bool:
    target = _target(goal)
    if target is None:
        return False
    limit = step_limit
    if limit is None:
        limit = DEFAULT_STEP_LIMIT
        if isinstance(observations, Mapping):
            value = observations.get("step_limit", observations.get("max_steps"))
            if isinstance(value, int) and not isinstance(value, bool) and value > 0:
                limit = value
    if len(actions) < limit:
        return False
    return not any((m := TAKE.match(a or "")) and _key(m.group(1)) == target for a in actions)

def _two_object_failure(goal: str, actions: list[str | None]) -> bool:
    found = TWO_OBJECT_GOAL.search(goal)
    receptacle = _goal_receptacle(goal)
    if not found or receptacle is None:
        return False
    target = _key(found.group(1))
    placed = set()
    for action in actions:
        match = PLACEMENT.match(action or "")
        if match and _key(match.group(1)) == target and _key(match.group(3)) == receptacle:
            placed.add((match.group(1).casefold(), match.group(2)))
    return len(placed) == 1


def _loop(actions: list[str | None]) -> bool:
    previous = None
    run = 0
    for action in actions:
        run = run + 1 if action is not None and action == previous else (1 if action else 0)
        if run >= LOOP_THRESHOLD:
            return True
        previous = action
    return False


def tag_failure(
    goal: str,
    actions: Sequence[Any],
    observations: Any = None,
    *,
    step_limit: int | None = None,
) -> list[str]:
    """Return observable failure tags in a stable order.

    Actions can be parsed commands from the ladder record or raw model responses
    containing an action tag. Observations can be per-step mappings or a mapping
    with global/per-step admissible_actions and an optional step_limit.
    observations[i].admissible_actions is the admissible list shown before actions[i].
    Tags are not mutually exclusive. The format tag is reserved for missing or
    unreadable actions. The inadmissible_action tag is emitted only when a supplied
    admissible list excludes a readable action. If that list is absent, admissibility
    is not checked and no invalid-action tag is guessed.
    """
    if not isinstance(goal, str):
        raise TypeError("goal must be a string")
    if not isinstance(actions, Sequence) or isinstance(actions, (str, bytes)):
        raise TypeError("actions must be a sequence")
    parsed = [_action(value) for value in actions]
    tags: list[str] = []

    for index, action in enumerate(parsed):
        if action is None:
            # Missing or unreadable responses are a formatting failure.
            tags.append("format")
            break
        allowed = _admissible(observations, index)
        if allowed is not None and action not in allowed:
            # Only call an action inadmissible when the corresponding observation
            # explicitly supplies the allowed command list.
            tags.append("inadmissible_action")
            break
    if _has_skipped_transform(goal, parsed):
        tags.append("skipped_transform")
    if _has_desklamp_failure(goal, parsed):
        tags.append("desklamp_procedure")
    if _search_exhausted(goal, parsed, observations, step_limit):
        tags.append("search_exhausted")
    if _two_object_failure(goal, parsed):
        tags.append("two_object_bookkeeping")
    if _loop(parsed):
        tags.append("loop")
    return tags
