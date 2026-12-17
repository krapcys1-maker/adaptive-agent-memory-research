"""Deterministic expert for TextCraft: the bank's walkthroughs and the oracle of the positive control.

Plan: propagate the demand from the target down the crafting tree in decreasing depth (a consumer always has a
larger depth than its ingredients, ``recipes.World``), craft each item ``ceil(demand / yield)`` times, then
``get`` every raw item in the needed amount (by name) and craft in increasing depth (ties by name). No search and
no model: the same target always gives the same actions.
"""
from __future__ import annotations

from experience_memory import Step, Trajectory

from .env import Task, TextCraftEnv
from .recipes import World


def solve(world: World, target: str) -> list[str]:
    if target not in world.recipes:
        raise ValueError(f"{target!r} is not craftable")
    demand: dict[str, int] = {target: 1}
    times: dict[str, int] = {}
    for item in sorted(world.closure(target) | {target}, key=lambda i: (-world.depth[i], i)):
        need = demand.get(item, 0)
        recipe = world.recipes.get(item)
        if recipe is None or need <= 0:
            continue
        t = -(-need // recipe.count)
        times[item] = t
        for ing, n in recipe.ingredients:
            demand[ing] = demand.get(ing, 0) + n * t
    actions = [f"get {demand[i]} {i}" for i in sorted(demand) if i in world.raw and demand[i] > 0]
    for item in sorted(times, key=lambda i: (world.depth[i], i)):
        actions.append(world.recipes[item].command(times[item]))
    return actions


def replay(world: World, task: Task, actions: list[str], max_steps: int = 50) -> tuple[bool, list[Step]]:
    """Run ``actions`` in a fresh environment; (won, steps with the observations the environment returned)."""
    env = TextCraftEnv(world, task, max_steps=max_steps)
    env.reset()
    steps: list[Step] = []
    won = False
    for a in actions:
        obs, _r, done, info = env.step(a)
        steps.append(Step(a, obs))
        won = info["won"]
        if done:
            break
    return won, steps


def walkthrough(world: World, task: Task, *, item_id: str, max_steps: int = 50) -> Trajectory:
    """The expert walkthrough of ``task`` as a bank item (refused by the bank if it did not win)."""
    won, steps = replay(world, task, solve(world, task.target), max_steps=max_steps)
    return Trajectory(item_id=item_id, goal=task.goal, task_type=f"depth{task.depth}", family_id=task.family,
                      steps=tuple(steps), initial_observation=task.commands_text, success=won,
                      metadata={"target": task.target, "depth": task.depth, "unit": task.unit})
