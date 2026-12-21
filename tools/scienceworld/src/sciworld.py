r"""ScienceWorld for the lab's agents: the game behind one small interface, the readings of score and success, gold
walkthroughs as `experience_memory` items, and room names for tests of the place.

ScienceWorld (Wang et al. 2022, https://github.com/allenai/ScienceWorld, Apache-2.0) is pinned at 1.2.3, the last
release on PyPI. 1.3.0, so far only on GitHub `main`, enumerates objects in a new order, which changes gold paths and
observations. This module needs only the standard library. `open_game()` imports the game; the tests use a fake game
with the same methods (`tests/test_scienceworld_adapter.py`).

Readings, the same for every runner that uses this module:

- solved: the game ends the episode with score 100, its "task completed";
- ended: the game ends the episode with a lower score, for example -100 after `focus on` the wrong object;
- step limit: neither within `max_steps` answers. Solved is the outcome; the raw score is reported next to it;
- invalid: the game does not parse the action ("No known action matches that input." or "Unknown action.");
- ambiguous: the game asks which object is meant. The option whose text sorts first is chosen at once, inside the same
  step, and counted. In 1.2.3 the options come in a different order from run to run, so "option 0" would not be
  reproducible;
- blocked: "reset task" is never sent. It would wipe the progress of the episode ("You reset the goal progress and
  focus.") and keep the episode going, so the steps before it would no longer count. It is answered with
  BLOCKED_REPLY and counted as invalid.

Two different things are called "easy". `preset` is ScienceWorld's simplification preset: `easy` adds teleport, open
doors, self-watering flower pots and, outside the electricity tasks, no electrical actions; `none` adds nothing.
`difficulty` is ExpRAG's grouping of task types into easy and hard (Palmeira Ferraz et al. 2026, arXiv 2603.18272,
Table 4). They are separate fields everywhere.

Gold walkthroughs become `experience_memory.Trajectory` items (item and family: `<task>/<variation>`, task type: the
task name). Only `train` variations may enter a bank: every other split is flagged as test data, which the bank
refuses. `Game` refuses to start a `test` variation unless it is opened with `allow_test=True`.
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Protocol

HERE = Path(__file__).resolve().parent
PACKAGE = HERE.parents[1] / "experience_memory"
if str(PACKAGE) not in sys.path:
    sys.path.insert(0, str(PACKAGE))
import experience_memory as em  # noqa: E402

VERSION = "1.2.3"
PRESETS = {"easy": "easy", "none": ""}          # preset name -> ScienceWorld's simplification string
SPLITS = ("train", "dev", "test")
SOLVED = 100
ENV_STEP_LIMIT = 100_000                         # the game's own limit; the runner's max_steps is the one that counts
ROOMS = ("art studio", "bathroom", "bedroom", "foundry", "greenhouse", "hallway", "kitchen", "living room",
         "outside", "workshop")
INVALID = ("No known action matches that input.", "Unknown action.")
AMBIGUOUS = "Ambiguous request:"
BLOCKED = ("reset task",)
BLOCKED_REPLY = "This action is not available here."
GOAL_MARK = "Your task is to "

# ScienceWorld 1.2.3: variations per split (train, dev, test). A different count means a different game version.
SPLIT_SIZES = {
    "boil": (14, 7, 9), "change-the-state-of-matter-of": (14, 7, 9), "chemistry-mix": (16, 8, 8),
    "chemistry-mix-paint-secondary-color": (18, 9, 9), "chemistry-mix-paint-tertiary-color": (18, 9, 9),
    "find-animal": (150, 75, 75), "find-living-thing": (150, 75, 75), "find-non-living-thing": (150, 75, 75),
    "find-plant": (150, 75, 75), "freeze": (14, 7, 9), "grow-fruit": (62, 31, 33), "grow-plant": (62, 31, 33),
    "identify-life-stages-1": (6, 3, 5), "identify-life-stages-2": (4, 2, 4),
    "inclined-plane-determine-angle": (84, 42, 42), "inclined-plane-friction-named-surfaces": (692, 346, 348),
    "inclined-plane-friction-unnamed-surfaces": (80, 40, 42), "lifespan-longest-lived": (62, 31, 32),
    "lifespan-longest-lived-then-shortest-lived": (62, 31, 32), "lifespan-shortest-lived": (62, 31, 32),
    "measure-melting-point-known-substance": (218, 109, 109),
    "measure-melting-point-unknown-substance": (150, 75, 75), "melt": (14, 7, 9),
    "mendelian-genetics-known-plant": (60, 30, 30), "mendelian-genetics-unknown-plant": (240, 120, 120),
    "power-component": (10, 5, 5), "power-component-renewable-vs-nonrenewable-energy": (10, 5, 5),
    "test-conductivity": (450, 225, 225), "test-conductivity-of-unknown-substances": (300, 150, 150),
    "use-thermometer": (270, 135, 135),
}
TASKS = tuple(sorted(SPLIT_SIZES))

# ExpRAG's grouping of task types (arXiv 2603.18272, Table 4). Not ScienceWorld's `easy` preset.
_EXPRAG_HARD = {"chemistry-mix", "chemistry-mix-paint-secondary-color", "chemistry-mix-paint-tertiary-color",
                "grow-fruit", "grow-plant", "identify-life-stages-1", "identify-life-stages-2",
                "mendelian-genetics-known-plant", "mendelian-genetics-unknown-plant", "power-component",
                "power-component-renewable-vs-nonrenewable-energy", "test-conductivity",
                "test-conductivity-of-unknown-substances"}
DIFFICULTY = {t: ("hard" if t in _EXPRAG_HARD else "easy") for t in TASKS}

# ScienceWorld's own numbering of its tasks (the package's tasks.json, "1-1" boil to "10-2"): the number before the
# dash is the topic. 1 changes of state, 2 thermometer and melting point, 3 circuits and conductivity, 4 finding a
# living or non-living thing, a plant or an animal, 5 growing a plant or a fruit, 6 mixing, 7 lifespans, 8 life
# stages, 9 inclined planes, 10 Mendelian genetics.
TOPIC = {
    "boil": 1, "melt": 1, "freeze": 1, "change-the-state-of-matter-of": 1,
    "use-thermometer": 2, "measure-melting-point-known-substance": 2, "measure-melting-point-unknown-substance": 2,
    "power-component": 3, "power-component-renewable-vs-nonrenewable-energy": 3, "test-conductivity": 3,
    "test-conductivity-of-unknown-substances": 3,
    "find-living-thing": 4, "find-non-living-thing": 4, "find-plant": 4, "find-animal": 4,
    "grow-plant": 5, "grow-fruit": 5,
    "chemistry-mix": 6, "chemistry-mix-paint-secondary-color": 6, "chemistry-mix-paint-tertiary-color": 6,
    "lifespan-longest-lived": 7, "lifespan-shortest-lived": 7, "lifespan-longest-lived-then-shortest-lived": 7,
    "identify-life-stages-1": 8, "identify-life-stages-2": 8,
    "inclined-plane-determine-angle": 9, "inclined-plane-friction-named-surfaces": 9,
    "inclined-plane-friction-unnamed-surfaces": 9,
    "mendelian-genetics-known-plant": 10, "mendelian-genetics-unknown-plant": 10,
}

# Task types that end with a pick between two answers: a blue or an orange box, or one of two inclined planes. A right
# pick scores 100 whether or not the measurement was done, so a success there can come from a lucky pick (#182 pilot).
TWO_CHOICE = frozenset({
    "inclined-plane-determine-angle", "inclined-plane-friction-named-surfaces",
    "inclined-plane-friction-unnamed-surfaces", "measure-melting-point-known-substance",
    "measure-melting-point-unknown-substance", "mendelian-genetics-known-plant", "mendelian-genetics-unknown-plant",
    "test-conductivity", "test-conductivity-of-unknown-substances", "use-thermometer",
})

# Variations a model has already played in an earlier study of the project (ScienceWorld 1.3.0, no preset; NIA on #182,
# data/lab/scienceworld-walkthrough-haiku-v1/). They go neither into the #182 pilot nor into the reserve for the
# confirmation of #186.
PLAYED_BEFORE = {
    "inclined-plane-determine-angle": {"dev": (85, 88), "test": (147, 148, 150, 151, 152)},
    "inclined-plane-friction-named-surfaces": {
        "dev": (817, 925, 978),
        "test": (1057, 1058, 1076, 1171, 1187, 1198, 1203, 1236, 1247, 1341, 1353, 1358, 1361)},
    "measure-melting-point-known-substance": {
        "dev": (223, 251, 283),
        "test": (331, 334, 336, 358, 364, 372, 378, 392, 402, 404, 406, 410, 421, 429)},
    "measure-melting-point-unknown-substance": {
        "dev": (151, 207),
        "test": (233, 234, 237, 240, 243, 246, 252, 263, 273, 276, 277, 279, 287, 299)},
    "test-conductivity": {"dev": (610, 613),
                          "test": (688, 754, 782, 788, 806, 812, 824, 835, 841, 848, 869, 895, 898)},
    "test-conductivity-of-unknown-substances": {
        "dev": (368, 374), "test": (474, 483, 494, 498, 525, 530, 548, 555, 558, 569, 578, 584, 586)},
}

_ROOM_WORD = re.compile(r"(?<![a-z])(" + "|".join(re.escape(r) for r in sorted(ROOMS, key=len, reverse=True))
                        + r")(?![a-z])", re.I)
_HERE_IS = re.compile(r"This (?:room|outside location) is called the ([a-z ]+?)\.")
_MOVED = re.compile(r"^You (?:move|teleport) to the ([a-z ]+?)\.")
_OPTION = re.compile(r"^(\d+):\s*(.+?)\s*$", re.M)
_TAG = re.compile(r"<action>(.*?)</action>", re.S)


class TestSplitError(ValueError):
    """A `test` variation was asked for, but the game was not opened with `allow_test=True`."""


class Backend(Protocol):
    """The methods of `scienceworld.ScienceWorldEnv` that `Game` calls."""

    def load(self, taskName: str, variationIdx: int = 0, simplificationStr: str = "",
             generateGoldPath: bool = False) -> None: ...
    def reset(self) -> tuple: ...
    def step(self, inputStr: str) -> tuple: ...
    def get_task_description(self) -> str: ...
    def get_variations_train(self) -> list: ...
    def get_variations_dev(self) -> list: ...
    def get_variations_test(self) -> list: ...
    def get_gold_action_sequence(self) -> list: ...
    def get_possible_actions(self) -> list: ...
    def close(self) -> None: ...


def goal_of(description: str) -> str:
    """The task description without "Your task is to " and without the final full stop."""
    text = description.strip()
    if text.startswith(GOAL_MARK):
        text = text[len(GOAL_MARK):]
    return text.rstrip(".").strip()


def room_of(observation: str) -> str | None:
    """The room an observation describes or reports moving to, or None."""
    m = _HERE_IS.search(observation) or _MOVED.search(observation.strip())
    return m.group(1) if m and m.group(1) in ROOMS else None


def rooms_visited(first_observation: str, observations) -> tuple:
    """The rooms of an episode in the order they were first seen, the starting room first."""
    seen: list[str] = []
    for obs in (first_observation, *observations):
        room = room_of(obs)
        if room and room not in seen:
            seen.append(room)
    return tuple(seen)


def mask_rooms(text: str, symbol: str = "P") -> str:
    """Every room name replaced by `symbol`, as whole words and in any case, longest name first. "outside" is masked
    wherever it is a word, so "This outside location is called the outside." becomes "This P location is called the
    P."."""
    return _ROOM_WORD.sub(symbol, text)


def options_of(observation: str) -> list:
    """The numbered options of an "Ambiguous request" answer, as (number, text)."""
    return [(int(n), t) for n, t in _OPTION.findall(observation)]


def parse_action(text: str) -> tuple:
    """The action in the last <action>...</action> pair, and whether there was one. Without a pair the action is
    "None", which the game does not parse, so the step counts as invalid (as in the lab's ALFWorld runner)."""
    found = _TAG.findall(text)
    action = found[-1].strip().strip("'\"").strip() if found else ""
    return (action or "None"), bool(found)


@dataclass(frozen=True)
class Start:
    task: str
    variation: int
    split: str
    preset: str
    description: str      # as the game gives it
    goal: str             # goal_of(description)
    observation: str      # the first observation

    @property
    def difficulty(self) -> str:
        return DIFFICULTY.get(self.task, "unknown")


@dataclass(frozen=True)
class Turn:
    action: str           # what was sent
    observation: str      # what the game answered, after an ambiguity was resolved
    score: int
    done: bool
    invalid: bool
    ambiguous: bool = False
    chosen: str = ""      # the option chosen for an ambiguous action
    blocked: bool = False  # a BLOCKED action, not sent to the game


def solved(score: int, done: bool) -> bool:
    return bool(done) and score >= SOLVED


class Game:
    """One ScienceWorld game: start a variation, step it, read its gold path.

    `preset` is a key of PRESETS. Test variations are refused unless `allow_test=True`.
    """

    def __init__(self, backend: Backend, *, preset: str = "easy", allow_test: bool = False) -> None:
        if preset not in PRESETS:
            raise ValueError(f"unknown preset {preset!r}; known: {sorted(PRESETS)}")
        self.backend, self.preset, self.allow_test = backend, preset, allow_test
        self._splits: dict[str, dict[str, tuple]] = {}
        self._current: tuple | None = None
        self.score, self.done = 0, False

    def splits(self, task: str) -> dict:
        """The variation ids of each split. Loads variation 0, which is a `train` variation in every task of 1.2.3."""
        if task not in self._splits:
            self.backend.load(task, 0, PRESETS[self.preset])
            got = {"train": tuple(self.backend.get_variations_train()), "dev": tuple(self.backend.get_variations_dev()),
                   "test": tuple(self.backend.get_variations_test())}
            if 0 not in got["train"]:
                raise RuntimeError(f"{task}: variation 0 is not a train variation; is this ScienceWorld {VERSION}?")
            self._splits[task] = got
            self._current = None
        return self._splits[task]

    def split_of(self, task: str, variation: int) -> str:
        for name, ids in self.splits(task).items():
            if variation in ids:
                return name
        raise ValueError(f"{task} has no variation {variation}")

    def start(self, task: str, variation: int, *, gold: bool = False) -> Start:
        split = self.split_of(task, variation)
        if split == "test" and not self.allow_test:
            raise TestSplitError(f"{task}/{variation} is a test variation; open the game with allow_test=True")
        self.backend.load(task, variation, PRESETS[self.preset], generateGoldPath=gold)
        observation, _info = self.backend.reset()
        description = self.backend.get_task_description()
        self._current, self.score, self.done = (task, variation), 0, False
        return Start(task, variation, split, self.preset, description, goal_of(description), observation)

    def gold_actions(self) -> list:
        """The gold path of the started variation (start it with gold=True). It may go on after the task is done."""
        actions = list(self.backend.get_gold_action_sequence())
        if actions and actions[0].startswith("ERROR"):
            raise RuntimeError("no gold path: start the variation with gold=True")
        return actions

    def action_forms(self) -> list:
        """The action forms the game offers for the started variation (they depend on the task and the preset),
        without the BLOCKED ones."""
        if self._current is None:
            raise RuntimeError("start a variation first")
        return [a for a in self.backend.get_possible_actions() if a.strip().lower() not in BLOCKED]

    def step(self, action: str) -> Turn:
        if self._current is None:
            raise RuntimeError("start a variation first")
        if self.done:
            raise RuntimeError("the episode is over")
        if " ".join(action.lower().split()) in BLOCKED:
            return Turn(action, BLOCKED_REPLY, self.score, False, True, blocked=True)
        observation, _reward, done, info = self.backend.step(action)
        ambiguous, chosen = False, ""
        if observation.startswith(AMBIGUOUS):
            options = options_of(observation)
            if options:
                number, chosen = min(options, key=lambda o: (o[1], o[0]))
                observation, _reward, done, info = self.backend.step(str(number))
                ambiguous = True
        score = int(round(float(info["score"])))
        invalid = observation.strip().startswith(INVALID)
        self.score, self.done = score, bool(done)
        return Turn(action, observation, score, bool(done), invalid, ambiguous, chosen)

    def close(self) -> None:
        self.backend.close()


def open_game(*, preset: str = "easy", allow_test: bool = False) -> Game:
    """The real game. Needs `pip install scienceworld==1.2.3` and Java 8 or newer."""
    import scienceworld
    from scienceworld import ScienceWorldEnv
    if getattr(scienceworld, "__version__", None) != VERSION:
        raise RuntimeError(f"ScienceWorld {getattr(scienceworld, '__version__', '?')} found, {VERSION} is pinned")
    return Game(ScienceWorldEnv("", envStepLimit=ENV_STEP_LIMIT), preset=preset, allow_test=allow_test)


# --- episodes ---------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Move:
    answer: str           # the model's whole answer
    tagged: bool          # it had an <action>...</action> pair
    turn: Turn


@dataclass
class Episode:
    start: Start
    moves: list = field(default_factory=list)
    end: str = ""         # "solved", "ended" or "step_limit"

    @property
    def score(self) -> int:
        return self.moves[-1].turn.score if self.moves else 0

    @property
    def success(self) -> bool:
        return self.end == "solved"

    def counts(self) -> dict:
        n = len(self.moves)
        return {"steps": n, "invalid": sum(m.turn.invalid for m in self.moves),
                "untagged": sum(not m.tagged for m in self.moves),
                "ambiguous": sum(m.turn.ambiguous for m in self.moves),
                "blocked": sum(m.turn.blocked for m in self.moves)}


Answer = Callable[[Start, list, str], str]   # (start, moves so far, current observation) -> the model's answer


def play(game: Game, task: str, variation: int, answer: Answer, max_steps: int) -> Episode:
    """One episode: at most `max_steps` answers, each parsed and sent to the game."""
    if max_steps < 1:
        raise ValueError("max_steps must be at least 1")
    start = game.start(task, variation)
    episode, observation = Episode(start), start.observation
    for _ in range(max_steps):
        text = answer(start, list(episode.moves), observation)
        action, tagged = parse_action(text)
        turn = game.step(action)
        episode.moves.append(Move(text, tagged, turn))
        observation = turn.observation
        if turn.done:
            break
    last = episode.moves[-1].turn
    episode.end = "solved" if solved(last.score, last.done) else ("ended" if last.done else "step_limit")
    return episode


# --- walkthroughs -----------------------------------------------------------------------------------------------
def walkthrough(game: Game, task: str, variation: int, actions=None) -> tuple:
    """Replay a gold path of one variation, in a fresh load, up to the step where the game ends it.

    The variation is loaded with its gold path. Without `actions` that path is replayed; with `actions` (for example
    the full path from `walkthrough_with_path`) the given path is replayed instead. In 1.2.3 two loads of one
    variation can give different gold paths (another animal of the same kind, for example), so a second replay of the
    same path needs `actions`. `metadata["own_gold_path"]` says whether the replayed path is the gold path of this
    load.

    Returns the walkthrough as a Trajectory and the turns. The Trajectory is flagged as test data unless the variation
    is a `train` variation, and as unsolved unless the game ended it with score 100; the bank refuses both.
    """
    item, turns, _ = walkthrough_with_path(game, task, variation, actions)
    return item, turns


def walkthrough_with_path(game: Game, task: str, variation: int, actions=None) -> tuple:
    """Like walkthrough, also returning the full action list, even if the episode ends early."""
    start = game.start(task, variation, gold=True)
    own = game.gold_actions()
    path = own if actions is None else list(actions)
    turns = []
    for action in path:
        turns.append(game.step(action))
        if turns[-1].done:
            break
    last = turns[-1] if turns else Turn("", start.observation, 0, False, False)
    item = em.Trajectory(
        item_id=f"{task}/{variation}", goal=start.goal, task_type=task, family_id=f"{task}/{variation}",
        steps=tuple(em.Step(t.action, t.observation) for t in turns), initial_observation=start.observation,
        success=solved(last.score, last.done), is_test=start.split != "train",
        metadata={"split": start.split, "preset": start.preset, "difficulty": start.difficulty,
                  "scienceworld": VERSION, "score": last.score, "ambiguous": sum(t.ambiguous for t in turns),
                  "own_gold_path": path == own})
    return item, turns, path


def walkthrough_rooms(item: em.Trajectory) -> tuple:
    """The rooms a walkthrough visits, the starting room first."""
    return rooms_visited(item.initial_observation, [s.observation for s in item.steps])
