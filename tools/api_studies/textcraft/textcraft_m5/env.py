"""TextCraft environment (text crafting game on Minecraft recipes), deterministic, standard library only.

Commands (as in TextCraft, Prasad et al. 2023, ADaPT):
- ``get <n> <item>``: take ``n`` of a raw item -> ``Got <n> <item>``; a craftable or unknown item ->
  ``Could not find <item>``;
- ``craft <n> <item> using <n1> <a>, <n2> <b>``: must be a whole multiple of the item's recipe (rule A4 of
  ``recipes.py``) -> ``Crafted <n> minecraft:<item_with_underscores>``; another form -> ``Could not find a valid recipe
  for <item>``; too few ingredients -> ``Could not find enough items to craft minecraft:<item>``;
- ``inventory`` -> ``Inventory: [<item>] (<n>) ...`` or ``Inventory: You are not carrying anything.``
- anything else -> ``Could not execute <action>``.

The episode is won (reward 1, done) as soon as the goal item is in the inventory.
"""
from __future__ import annotations

import random
import re
from dataclasses import dataclass

from .recipes import Recipe, World

_GET = re.compile(r"^get\s+(\d+)\s+(.+?)\s*$", re.I)
_CRAFT = re.compile(r"^craft\s+(\d+)\s+(.+?)\s+using\s+(.+?)\s*$", re.I)
_PART = re.compile(r"^(\d+)\s+(.+?)\s*$")


@dataclass(frozen=True)
class Task:
    """One TextCraft task: craft ``target``; ``commands`` are the crafting commands the observation lists."""

    unit: str
    target: str
    depth: int
    commands: tuple[str, ...]

    @property
    def goal(self) -> str:
        return f"craft {self.target}"

    @property
    def family(self) -> str:
        """Bank and test are disjoint by target item: the family is the target."""
        return f"target:{self.target}"

    @property
    def commands_text(self) -> str:
        return "Crafting commands:\n" + "\n".join(self.commands)

    @property
    def observation(self) -> str:
        return f"{self.commands_text}\n\nGoal: {self.goal}."


def make_task(world: World, target: str, *, n_distractors: int = 4, salt: str = "textcraft-m5") -> Task:
    """The task of ``target``: the commands of its crafting tree plus ``n_distractors`` other recipes, in an order
    fixed by a sha256 hash of (salt, target)."""
    from experience_memory import stable_hash

    if target not in world.recipes:
        raise ValueError(f"{target!r} is not craftable")
    tree = world.tree_recipes(target)
    tree_out = {r.output for r in tree}
    others = [world.recipes[i] for i in world.craftable() if i not in tree_out]
    rng = random.Random(stable_hash(salt, target, "distractors"))
    extra = rng.sample(others, min(n_distractors, len(others)))
    commands = [r.command() for r in tree + extra]
    rng.shuffle(commands)
    return Task(unit=f"textcraft/{target.replace(' ', '_')}", target=target, depth=world.depth[target],
                commands=tuple(commands))


def _mc(item: str) -> str:
    return "minecraft:" + item.replace(" ", "_")


class TextCraftEnv:
    def __init__(self, world: World, task: Task, max_steps: int = 50) -> None:
        self.world, self.task, self.max_steps = world, task, max_steps
        self.inventory: dict[str, int] = {}
        self.steps = 0
        self.won = False

    def reset(self) -> tuple[str, dict]:
        self.inventory, self.steps, self.won = {}, 0, False
        return self.task.observation, {"won": False, "valid": True}

    def _inventory_text(self) -> str:
        if not self.inventory:
            return "Inventory: You are not carrying anything."
        return "Inventory: " + " ".join(f"[{i}] ({n})" for i, n in sorted(self.inventory.items()))

    def _get(self, n: int, item: str) -> tuple[str, bool]:
        if item not in self.world.raw or n < 1:
            return f"Could not find {item}", False
        self.inventory[item] = self.inventory.get(item, 0) + n
        return f"Got {n} {item}", True

    def _craft(self, n: int, item: str, using: str) -> tuple[str, bool]:
        recipe: Recipe | None = self.world.recipes.get(item)
        parts: dict[str, int] = {}
        for chunk in using.split(","):
            m = _PART.match(chunk.strip())
            if not m:
                return f"Could not find a valid recipe for {item}", False
            parts[m.group(2).lower()] = parts.get(m.group(2).lower(), 0) + int(m.group(1))
        if recipe is None or n < 1 or n % recipe.count:
            return f"Could not find a valid recipe for {item}", False
        times = n // recipe.count
        need = {i: k * times for i, k in recipe.ingredients}
        if parts != need:
            return f"Could not find a valid recipe for {item}", False
        if any(self.inventory.get(i, 0) < k for i, k in need.items()):
            return f"Could not find enough items to craft {_mc(item)}", False
        for i, k in need.items():
            self.inventory[i] -= k
            if not self.inventory[i]:
                del self.inventory[i]
        self.inventory[item] = self.inventory.get(item, 0) + n
        return f"Crafted {n} {_mc(item)}", True

    def step(self, action: str) -> tuple[str, float, bool, dict]:
        """(observation, reward, done, info). ``done`` also when the step limit is reached."""
        if self.won:
            return "The task is already done.", 0.0, True, {"won": True, "valid": False}
        self.steps += 1
        a = " ".join(str(action).strip().split())
        m_get, m_craft = _GET.match(a), _CRAFT.match(a)
        if a.lower() == "inventory":
            obs, valid = self._inventory_text(), True
        elif m_get:
            obs, valid = self._get(int(m_get.group(1)), m_get.group(2).lower())
        elif m_craft:
            obs, valid = self._craft(int(m_craft.group(1)), m_craft.group(2).lower(), m_craft.group(3))
        else:
            obs, valid = f"Could not execute {a}", False
        self.won = self.inventory.get(self.task.target, 0) > 0
        done = self.won or self.steps >= self.max_steps
        return obs, (1.0 if self.won else 0.0), done, {"won": self.won, "valid": valid}
