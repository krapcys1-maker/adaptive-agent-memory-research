"""The crafting game: recipes, environment and expert player. Standard library only, deterministic.

This is the project's re-implementation of TextCraft (Prasad et al. 2023, ADaPT, arXiv 2311.05772) as used in the
measured studies TEXTCRAFT-M5-EM7 and TEXTCRAFT-LOOP-V1, with one change: for right ingredients in wrong amounts those
studies answered "Could not find a valid recipe". This game answers with AMOUNT, as in TEXTCRAFT-CLEAR-V1. The recipes
are Minecraft 1.16.5 game data. They are not in this repository: see the README for how to fetch them.
WORLD_SHA256 pins the world that they give.

Rules that turn the recipe files into a world:

- Only shaped and shapeless crafting recipes are read. An ingredient given as a tag or as alternatives becomes the first
  concrete item in sorted order.
- Item names lose their namespace, and `_` becomes a space.
- Raw items are items that no recipe makes. Where recipes form a circle (ingot, block, nugget), the item used by most
  recipes becomes raw, one at a time, until everything can be reached. Recipes that make a raw item are dropped.
- Each craftable item keeps one recipe: the one with the fewest crafting stages, then the first file name.
"""
from __future__ import annotations

import hashlib
import json
import random
import re
from dataclasses import dataclass
from pathlib import Path

WORLD_SHA256 = "2a86532e90f451452baa26d39ed714d785ef8e5f16a2cccdc3585ab5cdf88e53"
TASK_SALT, DISTRACTORS, MAX_DEPTH = "textcraft-m5", 4, 4          # as in the two measured studies
AMOUNT = ("The ingredients for {item} are right but the quantities are wrong: use the quantities of its crafting command "
          "or a whole multiple of them")                              # only for a recipe that the prompt lists
_GET = re.compile(r"^get\s+(\d+)\s+(.+?)\s*$", re.I)
_CRAFT = re.compile(r"^craft\s+(\d+)\s+(.+?)\s+using\s+(.+?)\s*$", re.I)
_PART = re.compile(r"^(\d+)\s+(.+?)\s*$")


def stable_hash(*parts) -> int:
    """First 12 hex digits of the sha256 of the '|'-joined parts."""
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16)


def item_name(raw: str) -> str:
    return raw.split(":", 1)[-1].replace("_", " ").strip()


# --- recipes ---------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Recipe:
    """`count` pieces of `output` from `ingredients`, a tuple of (item, number) sorted by item."""
    output: str
    count: int
    ingredients: tuple
    source: str = ""

    def command(self, times: int = 1) -> str:
        parts = ", ".join(f"{n * times} {item}" for item, n in self.ingredients)
        return f"craft {self.count * times} {self.output} using {parts}"


def _tags(root: Path) -> dict:
    raw = {item_name(p.stem): [v if isinstance(v, str) else v.get("id", "")
                               for v in json.loads(p.read_text(encoding="utf-8")).get("values", [])]
           for p in sorted((root / "tags" / "items").glob("*.json"))}

    def expand(name: str, seen: frozenset) -> list:
        out = []
        for v in raw.get(name, []):
            if not v.startswith("#"):
                out += [v] if v else []
            elif item_name(v[1:]) not in seen:
                out += expand(item_name(v[1:]), seen | {item_name(v[1:])})
        return out
    return {name: sorted(set(expand(name, frozenset({name})))) for name in raw}


def _resolve(ingredient, tags: dict) -> str | None:
    names = []
    for opt in ingredient if isinstance(ingredient, list) else [ingredient]:
        if "item" in opt:
            names.append(item_name(opt["item"]))
        elif "tag" in opt:
            names += [item_name(m) for m in tags.get(item_name(opt["tag"]), [])]
    return min(names) if names else None


def parse_recipe(data: dict, tags: dict, source: str = "") -> Recipe | None:
    """A recipe file as a Recipe, or None if it is not a usable crafting recipe."""
    kind, result = data.get("type"), data.get("result")
    if kind == "minecraft:crafting_shaped":
        parts = [data.get("key", {}).get(ch) for row in data.get("pattern", []) for ch in row if ch != " "]
    elif kind == "minecraft:crafting_shapeless":
        parts = data.get("ingredients", [])
    else:
        return None
    names = [p and _resolve(p, tags) for p in parts]
    if not isinstance(result, dict) or "item" not in result or not names or not all(names):
        return None
    output = item_name(result["item"])
    if output in names:
        return None
    return Recipe(output, int(result.get("count", 1)), tuple(sorted((n, names.count(n)) for n in set(names))), source)


def load_recipes(root) -> list:
    root = Path(root)
    tags = _tags(root)
    found = (parse_recipe(json.loads(p.read_text(encoding="utf-8")), tags, p.stem)
             for p in sorted((root / "recipes").glob("*.json")))
    return [r for r in found if r]


class World:
    """Raw items, one recipe per craftable item, and the number of crafting stages (`depth`) of every item."""

    def __init__(self, recipes) -> None:
        every = sorted(recipes, key=lambda r: (r.output, r.source, r.command()))
        outputs = {r.output for r in every}
        use: dict = {}
        for r in every:
            for i, _n in r.ingredients:
                use[i] = use.get(i, 0) + 1
        raw = set(use) - outputs
        while True:
            depth, chosen = self._depths(every, raw)
            stuck = outputs - raw - set(depth)
            if not stuck:
                break
            raw = raw | {min(stuck, key=lambda i: (-use.get(i, 0), i))}
        self.raw, self.recipes = frozenset(raw), chosen
        self.depth = {**{i: 0 for i in raw}, **depth}

    @staticmethod
    def _depths(recipes: list, raw: set) -> tuple:
        depth, chosen, known, changed = {}, {}, {i: 0 for i in raw}, True
        while changed:
            changed = False
            for r in recipes:
                if r.output in raw or not all(i in known for i, _n in r.ingredients):
                    continue
                d, old = 1 + max(known[i] for i, _n in r.ingredients), chosen.get(r.output)
                if old is None or (d, r.source, r.command()) < (depth[r.output], old.source, old.command()):
                    depth[r.output] = known[r.output] = d
                    chosen[r.output] = r
                    changed = True
        return depth, chosen

    def parts_of(self, target: str) -> frozenset:
        """Every item in the crafting tree of `target`, raw ones included, without `target` itself."""
        out, stack = set(), [target]
        while stack:
            r = self.recipes.get(stack.pop())
            for i, _n in r.ingredients if r else ():
                if i not in out:
                    out.add(i)
                    stack.append(i)
        return frozenset(out - {target})

    def materials(self, target: str) -> tuple:
        """The raw items that `target` is made of. Targets with the same materials form one group in the analysis."""
        return tuple(sorted(i for i in self.parts_of(target) if i in self.raw))

    def sha256(self) -> str:
        """Two recipe folders with this digest give the same game, whatever their bytes look like."""
        rows = sorted(self.raw) + [self.recipes[i].command() for i in sorted(self.recipes)]
        return hashlib.sha256("\n".join(rows).encode()).hexdigest()


def load_world(root) -> World:
    """The world of the study, or a clear error."""
    if not (Path(root) / "recipes").is_dir():
        raise SystemExit(f"no recipes/ folder in {root}: --recipes must be the data/minecraft folder (see README)")
    world = World(load_recipes(root))
    if world.sha256() != WORLD_SHA256:
        raise SystemExit(f"the recipes in {root} do not give the world of this study. Were they fetched at the pinned "
                         "commit, with the tags/items folder?")
    return world


# --- tasks and environment -------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Task:
    target: str
    depth: int
    commands: tuple           # the crafting commands that the first observation lists

    @property
    def goal(self) -> str:
        return f"craft {self.target}"

    @property
    def unit(self) -> str:
        return f"textcraft/{self.target.replace(' ', '_')}"

    @property
    def commands_text(self) -> str:
        return "Crafting commands:\n" + "\n".join(self.commands)

    @property
    def observation(self) -> str:
        return f"{self.commands_text}\n\nGoal: {self.goal}."


def make_task(world: World, target: str) -> Task:
    """All recipes that the target needs, plus four others, in an order fixed by a hash of the target."""
    mine = sorted((i for i in world.parts_of(target) | {target} if i in world.recipes), key=lambda i: (world.depth[i], i))
    rng = random.Random(stable_hash(TASK_SALT, target, "distractors"))
    others = [i for i in sorted(world.recipes) if i not in mine]
    commands = [world.recipes[i].command() for i in mine + rng.sample(others, min(DISTRACTORS, len(others)))]
    rng.shuffle(commands)
    return Task(target, world.depth[target], tuple(commands))


class Env:
    """`get`, `craft` and `inventory`. Won as soon as the target is in the inventory."""

    def __init__(self, world: World, task: Task) -> None:
        self.world, self.task, self.inventory, self.won = world, task, {}, False

    def step(self, action: str) -> tuple:
        """(observation, verdict). The verdict is "ok" or why the game refused: no_item, form, recipe, amount, missing."""
        a = " ".join(str(action).split())
        get, craft = _GET.match(a), _CRAFT.match(a)
        if a.lower() == "inventory":
            have = " ".join(f"[{i}] ({n})" for i, n in sorted(self.inventory.items()))
            out = f"Inventory: {have or 'You are not carrying anything.'}", "ok"
        elif get:
            out = self._get(int(get.group(1)), get.group(2).lower())
        elif craft:
            out = self._craft(int(craft.group(1)), craft.group(2).lower(), craft.group(3))
        else:
            out = f"Could not execute {a}", "form"
        self.won = self.won or self.inventory.get(self.task.target, 0) > 0
        return out

    def _get(self, n: int, item: str) -> tuple:
        if item not in self.world.raw or n < 1:
            return f"Could not find {item}", "no_item"
        self.inventory[item] = self.inventory.get(item, 0) + n
        return f"Got {n} {item}", "ok"

    def _craft(self, n: int, item: str, using: str) -> tuple:
        refused, parts, recipe = f"Could not find a valid recipe for {item}", {}, self.world.recipes.get(item)
        for chunk in using.split(","):
            m = _PART.match(chunk.strip())
            if not m:
                return refused, "form"
            parts[m.group(2).lower()] = parts.get(m.group(2).lower(), 0) + int(m.group(1))
        if recipe is None or set(parts) != {i for i, _k in recipe.ingredients}:
            return refused, "recipe"
        need = {i: k * (n // recipe.count) for i, k in recipe.ingredients}
        if n < 1 or n % recipe.count or parts != need:
            shown = recipe.command() in self.task.commands
            return (AMOUNT.format(item=item) if shown else refused), "amount"
        made = f"minecraft:{item.replace(' ', '_')}"
        if any(self.inventory.get(i, 0) < k for i, k in need.items()):
            return f"Could not find enough items to craft {made}", "missing"
        for i, k in need.items():
            self.inventory[i] -= k
            if not self.inventory[i]:
                del self.inventory[i]
        self.inventory[item] = self.inventory.get(item, 0) + n
        return f"Crafted {n} {made}", "ok"


def expert_actions(world: World, target: str) -> list:
    """Get every raw item in the needed amount, then craft from the bottom up. No search and no model."""
    demand, times = {target: 1}, {}
    for item in sorted(world.parts_of(target) | {target}, key=lambda i: (-world.depth[i], i)):
        r = world.recipes.get(item)
        if r and demand.get(item, 0) > 0:
            times[item] = -(-demand[item] // r.count)
            for i, n in r.ingredients:
                demand[i] = demand.get(i, 0) + n * times[item]
    return ([f"get {demand[i]} {i}" for i in sorted(demand) if i in world.raw] +
            [world.recipes[i].command(times[i]) for i in sorted(times, key=lambda i: (world.depth[i], i))])
