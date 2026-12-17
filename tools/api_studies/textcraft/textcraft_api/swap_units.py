"""Compound units of TEXTCRAFT-API-HAIKU-RT-SWAP-V1 (study B's units on the swapped target side, longer horizon).

Unit = B's compound unit (``compound.make_compound_task``: 2 targets, the union of their recipe trees + 30 distractor
recipes, goal ``craft A and craft B``, win = both targets in the inventory) with:

- targets: the 51 depth-3/4 targets of the SWAPPED test side (= EM7's bank side, ``data_swap/``; none of them a target
  of study B, none inside the other's tree);
- ``budget`` = ceil(f x sum of the expert paths), f = 1.25 (B's GO config R2b1.25; 1.50 / 1.00 only after a pilot
  retuning round): the PRIMARY score, ``solved`` = every target in the inventory at a step <= budget;
- ``horizon`` = ceil(2.0 x sum of the expert paths): the episode runs on to this step (``SwapEnv``); the prompt never
  states a step limit (EM7's prompt: "you have already taken N step(s) ... You are now at step N+1"), so the first
  ``budget`` steps are the same episode as one stopped at the budget, and ``solved`` is exactly B's score. The steps
  after the budget give the descriptive speed-or-ability curve (analysis 9.12, section 5.3).

Sets (one execution path each, target use balanced as in B: least-used targets first, the same tie-band widening,
a target pair never repeated on a path): ``p1`` (pilot round 1: 40 units R2b1.25), ``p2_R2b1.50`` / ``p2_R2b1.00``
(the one retuning round: 40 new units, continuing p1's path), ``main_<cfg>`` (240 units per config, a new draw over the
51 targets that also never repeats a target pair of the pilot path of that config). Rule X of EM7 at generation
(``swap_arms.SwapInstrument.arm_problems``): a draw whose placebo / mismatched_target block breaks its contract, or
whose retrieved_task block fails parity or a retrieval exclusion, is rejected and counted. CPU check per unit: the
expert wins within the budget; ``inventory`` repeated to the horizon does not win.

    python -X utf8 -m textcraft_api.swap_units --root . --recipes <TextCraft dir>      (writes data_swap/compound/)
"""
from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from textcraft_m5.env import TextCraftEnv
from textcraft_m5.pool import load_pool
from textcraft_m5.recipes import World, load_recipes, recipes_digest


from . import compound as C
from . import swap_pool as SP

SCHEMA = "textcraft-api-rt-swap-units/1"
SWAP_UNITS_DIR = "data_swap/compound"
HORIZON_FACTOR = "2.00"
GEN = {
    "salt": "textcraft-api-rt-swap-v1",
    "depths": [3, 4],
    "n_distractors": 30,
    "rung": "R2",
    "base_factor": "1.25",
    "retune_factors": ["1.50", "1.00"],
    "horizon_factor": HORIZON_FACTOR,
    "n_p1": 40,
    "n_p2": 40,
    "n_main": 240,
    "max_uses": None,
    "step_cap": 80,
    "max_draws": 400,
}
CONFIGS = ("R2b1.25", "R2b1.50", "R2b1.00")
RETUNE = {"R2b1.50": "mean of the control roles < 0.30", "R2b1.00": "mean of the control roles > 0.65"}


@dataclass(frozen=True)
class SwapTask(C.CompoundTask):
    """B's ``CompoundTask`` with the episode horizon (the budget stays the primary score's step limit)."""

    horizon: int = 0
    horizon_factor: str = HORIZON_FACTOR

    def to_dict(self) -> dict:
        return {**super().to_dict(), "horizon": self.horizon, "horizon_factor": self.horizon_factor}


class SwapEnv(C.MultiGoalEnv):
    """B's ``MultiGoalEnv`` (win = every target in the inventory) ending at ``task.horizon`` instead of the budget.
    ``won_step``: the step of the win (None if not won); ``targets_at_budget``: targets in the inventory after the
    last step <= budget."""

    def __init__(self, world: World, task: SwapTask, max_steps: int | None = None) -> None:
        if not isinstance(task, SwapTask) or not task.budget <= task.horizon:
            raise ValueError("SwapEnv needs a SwapTask with budget <= horizon")
        TextCraftEnv.__init__(self, world, task, max_steps=task.horizon)
        self.won_step: int | None = None
        self.targets_at_budget = 0

    def reset(self):
        out = super().reset()
        self.won_step, self.targets_at_budget = None, 0
        return out

    def step(self, action: str):
        out = super().step(action)
        if out[3]["won"] and self.won_step is None:
            self.won_step = self.steps
        if self.steps <= self.task.budget:
            self.targets_at_budget = self.targets_done()
        return out


def make_swap_task(world: World, unit: str, targets, factor: str, *, set_name: str, rung: str,
                   n_distractors: int = GEN["n_distractors"], salt: str = GEN["salt"],
                   horizon_factor: str = HORIZON_FACTOR) -> SwapTask:
    t = C.make_compound_task(world, unit, targets, factor, set_name=set_name, rung=rung,
                             n_distractors=n_distractors, salt=salt)
    return SwapTask(**{k: getattr(t, k) for k in C.CompoundTask.__dataclass_fields__},
                    horizon=C.budget_of(t.expert_steps, horizon_factor), horizon_factor=horizon_factor)


def cpu_replay(world: World, task: SwapTask) -> dict:
    """Expert within the budget (primary) and ``inventory`` to the horizon (must not win)."""
    exp_won, exp_steps = C.replay(world, task, C.expert_actions(world, task))   # MultiGoalEnv: ends at the budget
    env = SwapEnv(world, task)
    env.reset()
    null_won = False
    for _ in range(task.horizon):
        _o, _r, done, info = env.step("inventory")
        null_won = null_won or bool(info["won"])
        if done:
            break
    return {"expert_won": exp_won, "expert_steps": exp_steps, "null_won": null_won, "null_steps": env.steps}


class _Draw(C._Draw):
    """B's sequential balanced draw, building ``SwapTask`` units."""

    def copy(self) -> "_Draw":
        return _Draw(self.world, self.subset, counts=self.counts, combos=self.combos, max_uses=self.max_uses,
                     salt=self.salt, max_draws=self.max_draws)

    def draw(self, unit, k, factor, set_name, rung, n_distractors, check, step_cap):
        rejected = 0
        for attempt in range(self.max_draws):
            targets = self.pick(unit, k, attempt)
            if targets is None:
                continue
            task = make_swap_task(self.world, unit, targets, factor, set_name=set_name, rung=rung,
                                  n_distractors=n_distractors, salt=self.salt)
            rep = cpu_replay(self.world, task)
            if not rep["expert_won"] or rep["null_won"] or task.horizon > step_cap \
                    or rep["null_steps"] != task.horizon:
                raise ValueError(f"{unit}: CPU replay failed {rep} (budget {task.budget}, horizon {task.horizon})")
            if check is not None and check(task):
                rejected += 1
                continue
            for t in targets:
                self.counts[t] += 1
            self.combos.add(tuple(sorted(targets)))
            return task, rejected
        raise C.PoolTooSmall(f"{unit}: no admissible target set in {self.max_draws} draws")


def _make_set(draw: _Draw, set_name: str, cfg: str, n: int, gen: dict, check) -> tuple[list, dict]:
    rung, k, factor = C.parse_config(cfg)
    tasks, rejected = [], 0
    for i in range(n):
        unit = f"tcswap/{set_name}/{cfg}/{i:03d}"
        task, rej = draw.draw(unit, k, factor, set_name, rung, gen["n_distractors"], check, gen["step_cap"])
        tasks.append(task)
        rejected += rej
    uses = [draw.counts[t] for t in draw.subset]
    return tasks, {"rejected_rule_x": rejected, "max_uses": max(uses), "min_uses": min(uses),
                   "targets_used": sum(u > 0 for u in uses)}


def generate_sets(world: World, targets: list[str], gen: dict = GEN,
                  check: Callable[[SwapTask], list[str]] | None = None) -> dict:
    """Every unit set (module docstring), deterministic."""
    salt = gen["salt"]
    base = _Draw(world, targets, max_uses=gen["max_uses"], salt=salt, max_draws=gen["max_draws"])
    out = {"p1": _make_set(base, "p1", f"{gen['rung']}b{gen['base_factor']}", gen["n_p1"], gen, check)}
    pilot_combos = {f"{gen['rung']}b{gen['base_factor']}": set(base.combos)}
    for f in gen["retune_factors"]:
        cfg = f"{gen['rung']}b{f}"
        d = base.copy()
        out[f"p2_{cfg}"] = _make_set(d, f"p2_{cfg}", cfg, gen["n_p2"], gen, check)
        pilot_combos[cfg] = set(d.combos)
    for cfg in CONFIGS:
        d = _Draw(world, targets, combos=pilot_combos[cfg], max_uses=gen["max_uses"], salt=salt,
                  max_draws=gen["max_draws"])
        out[f"main_{cfg}"] = _make_set(d, f"main_{cfg}", cfg, gen["n_main"], gen, check)
    return out


def sha256(p: str | Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def units_file(root: str | Path, set_name: str) -> Path:
    return Path(root) / SWAP_UNITS_DIR / f"units_{set_name}.json"


def stage_of(set_name: str) -> str:
    return set_name.split("_", 1)[0]


def config_of(set_name: str) -> str:
    return set_name.split("_", 1)[1] if "_" in set_name else f"{GEN['rung']}b{GEN['base_factor']}"


def load_world_and_pool(root: str | Path, recipes: str | Path):
    root = Path(root)
    lp = load_pool(root / SP.SWAP_DIR)
    swap = json.loads((root / SP.SWAP_DIR / SP.SWAP_MANIFEST).read_text(encoding="utf-8"))
    digest = recipes_digest(recipes)
    if lp.manifest.get("recipes_sha256") != digest or swap.get("recipes_sha256") != digest:
        raise ValueError("recipe set digest differs from the swapped pool manifest")
    if swap.get("pool_manifest_sha256") != sha256(root / SP.SWAP_DIR / "pool_manifest.json"):
        raise ValueError("data_swap/pool_manifest.json differs from data_swap/swap_manifest.json")
    return World(load_recipes(recipes)), lp


def compound_targets(world: World, lp, depths=GEN["depths"]) -> list[str]:
    bank_t = {b.metadata["target"] for b in lp.bank}
    out = sorted(t.target for t in lp.test if world.depth.get(t.target) in depths and t.target not in bank_t)
    if len(set(out)) != len(out):
        raise ValueError("duplicate test targets")
    return out


def load_units(path: str | Path, world: World, *, verify: bool = True) -> tuple[dict, list[SwapTask]]:
    """A units file -> (header, tasks); with ``verify`` every unit is rebuilt from its id, targets and factor."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("schema") != SCHEMA:
        raise ValueError(f"{path}: not a swap units file")
    gen = data["gen"]
    tasks = []
    for u in data["units"]:
        t = SwapTask(unit=u["unit"], targets=tuple(u["targets"]), depths=tuple(u["depths"]),
                     commands=tuple(u["commands"]), expert_steps=tuple(u["expert_steps"]), budget=int(u["budget"]),
                     budget_factor=u["budget_factor"], rung=u["rung"], set=u["set"], horizon=int(u["horizon"]),
                     horizon_factor=u["horizon_factor"])
        if verify:
            again = make_swap_task(world, t.unit, t.targets, t.budget_factor, set_name=t.set, rung=t.rung,
                                   n_distractors=gen["n_distractors"], salt=gen["salt"],
                                   horizon_factor=gen["horizon_factor"])
            if again != t:
                raise ValueError(f"{t.unit}: stored unit differs from its regeneration")
        tasks.append(t)
    if len({t.unit for t in tasks}) != len(tasks):
        raise ValueError(f"{path}: duplicate unit ids")
    return data, tasks


def build(root: str | Path, recipes: str | Path, gen: dict = GEN, count_tokens=None) -> dict:
    from . import swap_arms, tokenizer
    root = Path(root)
    world, lp = load_world_and_pool(root, recipes)
    targets = compound_targets(world, lp, gen["depths"])
    inst = swap_arms.SwapInstrument(world, lp.bank, count_tokens or tokenizer.count_tokens, k=2)
    sets = generate_sets(world, targets, gen, check=inst.arm_problems)
    digest = recipes_digest(recipes)
    files = {}
    for name, (tasks, stats) in sorted(sets.items()):
        p = units_file(root, name)
        _dump(p, {"schema": SCHEMA, "set": name, "stage": stage_of(name), "config": config_of(name), "gen": gen,
                  "recipes_sha256": digest, "units": [t.to_dict() for t in tasks]})
        files[name] = {"file": p.relative_to(root).as_posix(), "sha256": sha256(p), "n": len(tasks),
                       "stage": stage_of(name), "config": config_of(name), **stats}
    man = {"schema": SCHEMA, "gen": gen, "recipes_sha256": digest,
           "swap_manifest_sha256": sha256(root / SP.SWAP_DIR / SP.SWAP_MANIFEST),
           "pool_manifest_sha256": sha256(root / SP.SWAP_DIR / "pool_manifest.json"),
           "targets": targets, "n_targets": len(targets), "sets": files}
    _dump(root / SWAP_UNITS_DIR / "manifest.json", man)
    return man


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=".")
    ap.add_argument("--recipes", required=True)
    a = ap.parse_args(argv)
    man = build(a.root, a.recipes)
    print(json.dumps({k: {kk: v[kk] for kk in ("n", "max_uses", "min_uses", "rejected_rule_x")}
                      for k, v in man["sets"].items()}, indent=0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
