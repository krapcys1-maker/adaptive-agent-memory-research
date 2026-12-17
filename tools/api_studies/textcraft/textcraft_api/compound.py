"""Compound TextCraft units for Claude Haiku 5.5 (study B, TEXTCRAFT-API-HAIKU-COMPOUND; plan 8.12 sections 3.3 and 4.2).

Why: at the EM7 depth (one target, depth 1-4, 50 steps) Haiku 5.5 plays near the expert path, so ``none`` sits above
the 0.85 ceiling (diagnosis 8.12). A compound unit asks for 2-4 targets of depth 3-4 at once, among >= 30 distractor
recipes, with a step budget of ceil(1.25 x the sum of the targets' expert path lengths).

Unit (pure function of its id, targets, budget factor and the generator salt; ``make_compound_task``):
- targets: 2 (rung R2), 3 (R3) or 4 (R4) distinct TEST-pool targets of depth 3-4 (``data/units.json``; never a bank
  or pilot target), none inside another target's crafting tree (crafting one target never consumes another);
- commands: the recipes of every craftable item in the union of the targets' trees (one per item) plus
  ``n_distractors`` other recipes (outside the union tree), shuffled by sha256(salt, unit, "distractors");
- goal: ``craft A, craft B and craft C``; the package retrieval runs on this text with its unchanged rule;
- win: every target in the inventory at the same time, within ``budget`` steps (``MultiGoalEnv``);
- expert: the EM7 expert (``solver.solve``) of each target, concatenated in the listed order; its length sum is the
  budget base. CPU check per unit: the expert wins within the budget, ``inventory`` x budget does not.

Generation (``generate_sets``): the depth-3/4 test targets are split once, stratified by expert length, into a
CALIBRATION subset (pilot stages) and a MAIN subset (main program); the two never share a target. Sets:
``s1`` (stage 1: 20 units per rung, factor 1.25), ``x_<cfg>`` (the one extra round), ``s2_<cfg>`` (stage 2, 40 new
units per possible config) and ``main_<cfg>`` (300 units per possible config; the envelope takes a prefix). Units are
drawn one by one: the targets with the fewest uses so far first (ties by a seeded random number; later draws widen
the tie band), so target use stays balanced; a target set is never repeated on one execution path
(s1 -> [x] -> s2, or main). Rule X of EM7 is applied AT GENERATION: a drawn unit whose ``placebo`` or
``mismatched_target`` block breaks its arm contract (or has no disjoint mismatched pair, or a parity/retrieval problem)
is rejected and the next draw is taken; rejections are counted per set.

Target reuse (deviation from the plan's "each test target in <= 3 units", decided 8.12, see README): the test pool
holds only 85 depth-3/4 targets, i.e. 255 target slots at <= 3 uses, while stage 1 alone needs 180 and a powered main
run 400-1200. ``max_uses`` is therefore ``None`` (balanced, the realised maximum is written to the manifest); a cap
can be set (``--max-uses``), and generation then fails (``PoolTooSmall``) when the cap cannot be met.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Callable, Iterable, Sequence

from textcraft_m5 import instrument_render as ir  # first: textcraft_m5 pins the experience_memory import path
from textcraft_m5.arms import (LENGTH_ARMS, TREATMENT, Instrument, MismatchError, block_contract,
                               check_contract)
from textcraft_m5.env import TextCraftEnv, _CRAFT, _GET
from textcraft_m5.recipes import World, recipes_digest
from textcraft_m5.solver import solve

import experience_memory as em  # noqa: E402  (after textcraft_m5, which pins the package directory)

SCHEMA = "textcraft-api-compound-units/1"
GEN = {
    "salt": "textcraft-api-compound-v1",
    "depths": [3, 4],
    "cal_fraction": 0.30,
    "n_distractors": 30,
    "base_factor": "1.25",
    "n_s1_per_rung": 20,
    "n_extra": 20,
    "n_s2": 40,
    "n_main": 300,
    "max_uses": None,
    "step_cap": 80,
    "max_draws": 400,
}
RUNGS = {"R2": 2, "R3": 3, "R4": 4}
# every config a stage can reach (rule: stage 1 at 1.25; the one extra round: R4 at 1.0 or R2 at 1.5)
CONFIGS = ("R2b1.25", "R3b1.25", "R4b1.25", "R4b1.00", "R2b1.50")
EXTRA_CONFIGS = ("R4b1.00", "R2b1.50")
_CFG = re.compile(r"^(R[234])b(\d\.\d\d)$")
COMPOUND_DIR = "data/compound"


class PoolTooSmall(ValueError):
    """The target subset cannot give the requested units under the constraints (reported, never shrunk silently)."""


def parse_config(cfg: str) -> tuple[str, int, str]:
    """``R3b1.25`` -> ("R3", 3, "1.25")."""
    m = _CFG.match(cfg)
    if not m or m.group(1) not in RUNGS:
        raise ValueError(f"bad config {cfg!r}")
    return m.group(1), RUNGS[m.group(1)], m.group(2)


def budget_of(expert_steps: Sequence[int], factor: str) -> int:
    """ceil(factor x sum of expert lengths), exact (Fraction of the decimal string)."""
    return math.ceil(Fraction(factor) * sum(int(s) for s in expert_steps))


# --------------------------------------------------------------------------------------------------- unit and env
@dataclass(frozen=True)
class CompoundTask:
    """One compound unit. Duck-types ``textcraft_m5.env.Task`` for the EM7 episode and arms (unit, goal, family,
    commands_text, observation, depth); it has NO ``target``: any EM7 code path that would score a single target
    fails loudly instead of scoring the wrong goal."""

    unit: str
    targets: tuple[str, ...]
    depths: tuple[int, ...]
    commands: tuple[str, ...]
    expert_steps: tuple[int, ...]
    budget: int
    budget_factor: str
    rung: str
    set: str

    @property
    def goal(self) -> str:
        parts = [f"craft {t}" for t in self.targets]
        return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]

    @property
    def family(self) -> str:
        return f"compound:{self.unit}"

    @property
    def depth(self) -> int:
        return max(self.depths)

    @property
    def expert_total(self) -> int:
        return sum(self.expert_steps)

    @property
    def commands_text(self) -> str:
        return "Crafting commands:\n" + "\n".join(self.commands)

    @property
    def observation(self) -> str:
        return f"{self.commands_text}\n\nGoal: {self.goal}."

    def to_dict(self) -> dict:
        return {"unit": self.unit, "set": self.set, "rung": self.rung, "budget_factor": self.budget_factor,
                "targets": list(self.targets), "depths": list(self.depths), "expert_steps": list(self.expert_steps),
                "expert_total": self.expert_total, "budget": self.budget, "goal": self.goal,
                "commands": list(self.commands)}


def union_tree(world: World, targets: Iterable[str]) -> frozenset[str]:
    out: set[str] = set()
    for t in targets:
        out |= world.closure(t) | {t}
    return frozenset(out)


def make_compound_task(world: World, unit: str, targets: Sequence[str], factor: str, *, set_name: str, rung: str,
                       n_distractors: int = GEN["n_distractors"], salt: str = GEN["salt"]) -> CompoundTask:
    targets = tuple(targets)
    if len(set(targets)) != len(targets) or len(targets) < 1:
        raise ValueError(f"{unit}: targets must be distinct")
    for t in targets:
        if t not in world.recipes:
            raise ValueError(f"{unit}: {t!r} is not craftable")
        others = [o for o in targets if o != t]
        if any(t in world.closure(o) for o in others):
            raise ValueError(f"{unit}: {t!r} is inside the crafting tree of another target")
    tree = union_tree(world, targets)
    tree_items = sorted((i for i in tree if i in world.recipes), key=lambda i: (world.depth[i], i))
    others = [world.recipes[i] for i in world.craftable() if i not in tree]
    rng = random.Random(em.stable_hash(salt, unit, "distractors"))
    extra = rng.sample(others, min(n_distractors, len(others)))
    if len(extra) < n_distractors:
        raise ValueError(f"{unit}: only {len(extra)} distractor recipes")
    commands = [world.recipes[i].command() for i in tree_items] + [r.command() for r in extra]
    rng.shuffle(commands)
    steps = tuple(len(solve(world, t)) for t in targets)
    return CompoundTask(unit=unit, targets=targets, depths=tuple(world.depth[t] for t in targets),
                        commands=tuple(commands), expert_steps=steps, budget=budget_of(steps, factor),
                        budget_factor=factor, rung=rung, set=set_name)


def expert_actions(world: World, task: CompoundTask) -> list[str]:
    return [a for t in task.targets for a in solve(world, t)]


class MultiGoalEnv(TextCraftEnv):
    """TextCraft with several goals: won (reward 1, done) when EVERY target is in the inventory at the same time;
    ``done`` also at ``task.budget`` steps. Commands and observations are EM7's (the same helpers ``_get``,
    ``_craft``, ``_inventory_text``); only the win test and the step limit differ."""

    def __init__(self, world: World, task: CompoundTask, max_steps: int | None = None) -> None:
        super().__init__(world, task, max_steps=task.budget)   # the unit's budget, whatever the caller asks

    def targets_done(self) -> int:
        return sum(self.inventory.get(t, 0) > 0 for t in self.task.targets)

    def step(self, action: str) -> tuple[str, float, bool, dict]:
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
        self.won = self.targets_done() == len(self.task.targets)
        done = self.won or self.steps >= self.max_steps
        return obs, (1.0 if self.won else 0.0), done, {"won": self.won, "valid": valid}


def replay(world: World, task: CompoundTask, actions: Sequence[str]) -> tuple[bool, int]:
    env = MultiGoalEnv(world, task)
    env.reset()
    won, n = False, 0
    for a in actions:
        _o, _r, done, info = env.step(a)
        n += 1
        won = bool(info["won"])
        if done:
            break
    return won, n


def cpu_replay(world: World, task: CompoundTask) -> dict:
    """Scripted check of one unit (no model): expert wins within the budget; ``inventory`` x budget fails."""
    exp_won, exp_steps = replay(world, task, expert_actions(world, task))
    null_won, _ = replay(world, task, ["inventory"] * task.budget)
    return {"expert_won": exp_won, "expert_steps": exp_steps, "null_won": null_won}


# --------------------------------------------------------------------------------------------------- arms
class CompoundInstrument(Instrument):
    """EM7's instrument (arms, blocks, contracts, rule M) with the unit's crafting tree = the UNION of its targets'
    trees: ``mismatched_target`` shares no item with any target's tree, ``ingredient_overlap`` counts the union.
    Interpretation flags: ``twin_recipe`` = shown walkthroughs whose target has the recipe shape of ANY target;
    ``target_in_shown_tree`` = shown walkthroughs whose tree contains ANY target."""

    def unit_tree(self, task) -> frozenset[str]:
        if isinstance(task, CompoundTask):
            return union_tree(self.world, task.targets)
        return super().unit_tree(task)

    def flags(self, task, item_ids):
        if not isinstance(task, CompoundTask):
            return super().flags(task, item_ids)
        ids = [i for i in item_ids if i in self.targets]
        shapes = {self.recipe_shape(t) for t in task.targets} - {None}
        return {"twin_recipe": sum(self.recipe_shape(self.targets[i]) in shapes for i in ids),
                "target_in_shown_tree": sum(any(t in self.tree[i] for t in task.targets) for i in ids)}

    def arm_problems(self, task: CompoundTask, seed: int = 0) -> list[str]:
        """Rule X at generation: every problem of the length arms for this unit ([] = measurable)."""
        out: list[str] = []
        for arm in LENGTH_ARMS:
            try:
                c = self.choose(task, arm, seed)
            except MismatchError as e:
                out.append(f"{arm}: {e}")
                continue
            if not c.parity_ok:
                out.append(f"{arm}: package block differs from the instrument rendering")
            if arm == TREATMENT and c.info["retrieval"]["excluded"]:
                out.append(f"{arm}: retrieval excluded {c.info['retrieval']['excluded']}")
            out.extend(f"{arm}: {v}" for v in check_contract(self.block_metrics(c), block_contract(arm)))
        return out


# --------------------------------------------------------------------------------------------------- generation
def eligible_targets(world: World, test_units: list[dict], bank_targets: set[str], pilot_targets: set[str],
                     depths: Sequence[int] = GEN["depths"]) -> list[str]:
    out = []
    for u in test_units:
        t = u["target"]
        if world.depth.get(t) in depths and t not in bank_targets and t not in pilot_targets:
            out.append(t)
    if len(set(out)) != len(out):
        raise ValueError("duplicate test targets")
    return sorted(out)


def split_targets(world: World, targets: list[str], cal_fraction: float, salt: str) -> tuple[list[str], list[str]]:
    """(calibration, main): stratified by (expert length, depth); within a stratum ordered by sha256 and the first
    round(cal_fraction x running count) go to calibration (systematic allocation), so both subsets span the strata."""
    order = sorted(targets, key=lambda t: (len(solve(world, t)), world.depth[t], em.stable_hash(salt, t, "split"), t))
    cal, main = [], []
    for i, t in enumerate(order):
        (cal if math.floor((i + 1) * cal_fraction) > math.floor(i * cal_fraction) else main).append(t)
    return sorted(cal), sorted(main)


class _Draw:
    """Sequential unit drawing on one execution path (use counts and used target sets carried along)."""

    def __init__(self, world: World, subset: Sequence[str], *, counts: dict | None = None,
                 combos: set | None = None, max_uses: int | None, salt: str, max_draws: int) -> None:
        self.world, self.subset = world, sorted(subset)
        self.counts = dict(counts or {t: 0 for t in self.subset})
        self.combos = set(combos or ())
        self.max_uses, self.salt, self.max_draws = max_uses, salt, max_draws
        self.closure = {t: world.closure(t) for t in self.subset}

    def copy(self) -> "_Draw":
        d = _Draw(self.world, self.subset, counts=self.counts, combos=self.combos, max_uses=self.max_uses,
                  salt=self.salt, max_draws=self.max_draws)
        return d

    def pick(self, unit: str, k: int, attempt: int) -> tuple[str, ...] | None:
        rng = random.Random(em.stable_hash(self.salt, unit, "pick", attempt))
        band = 1.0 + attempt / 8.0                # later attempts widen the tie band (escape a bad least-used set)
        order = sorted(self.subset, key=lambda t: (self.counts[t] + rng.random() * band, t))
        chosen: list[str] = []
        for t in order:
            if self.max_uses is not None and self.counts[t] >= self.max_uses:
                continue
            if any(t in self.closure[c] or c in self.closure[t] for c in chosen):
                continue
            chosen.append(t)
            if len(chosen) == k:
                break
        if len(chosen) < k:
            return None
        key = tuple(sorted(chosen))
        if key in self.combos:
            return None
        return tuple(chosen)

    def draw(self, unit: str, k: int, factor: str, set_name: str, rung: str, n_distractors: int,
             check: Callable[[CompoundTask], list[str]] | None, step_cap: int) -> tuple[CompoundTask, int]:
        rejected = 0
        for attempt in range(self.max_draws):
            targets = self.pick(unit, k, attempt)
            if targets is None:
                continue
            task = make_compound_task(self.world, unit, targets, factor, set_name=set_name, rung=rung,
                                      n_distractors=n_distractors, salt=self.salt)
            rep = cpu_replay(self.world, task)
            if not rep["expert_won"] or rep["null_won"] or task.budget > step_cap:
                raise ValueError(f"{unit}: CPU replay failed {rep} (budget {task.budget}, cap {step_cap})")
            if check is not None and check(task):
                rejected += 1
                continue
            for t in targets:
                self.counts[t] += 1
            self.combos.add(tuple(sorted(targets)))
            return task, rejected
        raise PoolTooSmall(f"{unit}: no admissible target set in {self.max_draws} draws "
                           f"(max_uses {self.max_uses}, subset {len(self.subset)} targets)")


def _make_set(draw: _Draw, set_name: str, plan: list[tuple[str, int]], gen: dict, check) -> tuple[list, dict]:
    """``plan``: [(config, n)] in order. Returns (tasks, stats)."""
    tasks, rejected = [], {}
    for cfg, n in plan:
        rung, k, factor = parse_config(cfg)
        for i in range(n):
            unit = f"tccomp/{set_name}/{cfg}/{i:03d}"
            task, rej = draw.draw(unit, k, factor, set_name, rung, gen["n_distractors"], check, gen["step_cap"])
            tasks.append(task)
            rejected[cfg] = rejected.get(cfg, 0) + rej
    uses = [draw.counts[t] for t in draw.subset]
    return tasks, {"rejected_rule_x": rejected, "max_uses": max(uses), "min_uses": min(uses),
                   "targets_used": sum(u > 0 for u in uses)}


def generate_sets(world: World, cal: list[str], main: list[str], gen: dict = GEN,
                  check: Callable[[CompoundTask], list[str]] | None = None,
                  only: Sequence[str] | None = None) -> dict[str, tuple[list[CompoundTask], dict]]:
    """Every unit set of the study (module docstring), deterministic. ``only``: names of sets to build (tests)."""
    def want(name: str) -> bool:
        return only is None or name in only

    out: dict[str, tuple[list[CompoundTask], dict]] = {}
    salt = gen["salt"]
    base = _Draw(world, cal, max_uses=gen["max_uses"], salt=salt, max_draws=gen["max_draws"])
    s1_plan = [(f"{r}b{gen['base_factor']}", gen["n_s1_per_rung"]) for r in RUNGS]
    out["s1"] = _make_set(base, "s1", s1_plan, gen, check)
    after_x: dict[str, _Draw] = {}
    for cfg in EXTRA_CONFIGS:
        d = base.copy()
        tasks = _make_set(d, f"x_{cfg}", [(cfg, gen["n_extra"])], gen, check)
        if want(f"x_{cfg}"):
            out[f"x_{cfg}"] = tasks
        after_x[cfg] = d
    for cfg in CONFIGS:
        name = f"s2_{cfg}"
        if want(name):
            d = (after_x[cfg] if cfg in EXTRA_CONFIGS else base).copy()
            out[name] = _make_set(d, name, [(cfg, gen["n_s2"])], gen, check)
    for cfg in CONFIGS:
        name = f"main_{cfg}"
        if want(name):
            d = _Draw(world, main, max_uses=gen["max_uses"], salt=salt, max_draws=gen["max_draws"])
            out[name] = _make_set(d, name, [(cfg, gen["n_main"])], gen, check)
    if only is not None:
        out = {k: v for k, v in out.items() if k in only}
    return out


def stage_of(set_name: str) -> str:
    return set_name.split("_", 1)[0]


def config_of(set_name: str) -> str | None:
    return set_name.split("_", 1)[1] if "_" in set_name else None


def sha256(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def units_file(root: str | Path, set_name: str) -> Path:
    return Path(root) / COMPOUND_DIR / f"units_{set_name}.json"


def write_sets(root: str | Path, world: World, recipes_sha: str, pool_manifest_sha: str, cal: list[str],
               main: list[str], sets: dict, gen: dict = GEN) -> dict:
    """``data/compound/units_<set>.json`` per set + ``data/compound/manifest.json`` (params, split, stats, sha256)."""
    root = Path(root)
    files = {}
    for name, (tasks, stats) in sorted(sets.items()):
        p = units_file(root, name)
        _dump(p, {"schema": SCHEMA, "set": name, "stage": stage_of(name), "config": config_of(name),
                  "gen": gen, "recipes_sha256": recipes_sha, "units": [t.to_dict() for t in tasks]})
        files[name] = {"file": p.relative_to(root).as_posix(), "sha256": sha256(p), "n": len(tasks),
                       "stage": stage_of(name), "config": config_of(name), **stats}
    man = {"schema": SCHEMA, "gen": gen, "recipes_sha256": recipes_sha, "pool_manifest_sha256": pool_manifest_sha,
           "targets": {"calibration": cal, "main": main, "n_calibration": len(cal), "n_main": len(main)},
           "sets": files}
    _dump(root / COMPOUND_DIR / "manifest.json", man)
    return man


def load_units(path: str | Path, world: World, *, verify: bool = True) -> tuple[dict, list[CompoundTask]]:
    """A units file -> (header, tasks). With ``verify`` every unit is rebuilt from its id, targets and factor and
    must equal the stored commands, budget and expert lengths (ValueError otherwise)."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("schema") != SCHEMA:
        raise ValueError(f"{path}: not a compound units file")
    gen = data["gen"]
    tasks = []
    for u in data["units"]:
        t = CompoundTask(unit=u["unit"], targets=tuple(u["targets"]), depths=tuple(u["depths"]),
                         commands=tuple(u["commands"]), expert_steps=tuple(u["expert_steps"]), budget=int(u["budget"]),
                         budget_factor=u["budget_factor"], rung=u["rung"], set=u["set"])
        if verify:
            again = make_compound_task(world, t.unit, t.targets, t.budget_factor, set_name=t.set, rung=t.rung,
                                       n_distractors=gen["n_distractors"], salt=gen["salt"])
            if again != t:
                raise ValueError(f"{t.unit}: stored unit differs from its regeneration")
        tasks.append(t)
    if len({t.unit for t in tasks}) != len(tasks):
        raise ValueError(f"{path}: duplicate unit ids")
    return data, tasks


# --------------------------------------------------------------------------------------------------- cost estimate
def episode_prompt_tokens(world: World, task: CompoundTask, actions: Sequence[str], block_text: str | None,
                          count_tokens: Callable[[str], int]) -> tuple[int, int]:
    """(steps, Qwen tokens of all prompts) of an episode that plays ``actions`` (the API prompt, as sent)."""
    from textcraft_m5 import agent as m5

    from .agent import api_prompt
    env = MultiGoalEnv(world, task)
    cur, _ = env.reset()
    hist: list[tuple[str, str]] = []
    total = 0
    suffix = ir.suffix(block_text, True)
    for a in actions:
        total += count_tokens(api_prompt(m5.base_prompt(task, hist, cur) + suffix))
        hist.append((cur, a))
        cur, _r, done, _i = env.step(a)
        if done:
            break
    return len(hist), total


USD_IN, USD_OUT = 0.10e-6, 0.50e-6
BUDGET_USD = 1.0        # an example; the budget of the study is private
CLAUDE_PER_QWEN = 1.55                   # diagnosis 8.12 (40 pilot step-0 prompts: 1.50-1.60)
OUT_PER_STEP = (250, 600, 1200)          # thinking + answer tokens per step (low / central / high)


def estimate_cost(world: World, inst: CompoundInstrument, tasks: Sequence[CompoundTask],
                  count_tokens: Callable[[str], int]) -> dict:
    """USD per episode (none; memory arm = experience_memory block) for an efficient episode ('inventory' + the
    expert path, the winning case) and a full-budget episode (the expert path without its last craft, then
    'inventory' to the budget: the losing case), and per unit of 4 arms (none + 3 memory-sized arms) at a solve rate
    of 0.5."""
    rows = []
    for t in tasks:
        eff = ["inventory"] + expert_actions(world, t)
        full = eff[:-1] + ["inventory"] * t.budget       # the losing case: never the last craft, the whole budget
        block = inst.choose(t, "experience_memory", 0).text
        r = {}
        for name, acts in (("eff", eff[: t.budget]), ("full", full[: t.budget])):
            for arm, b in (("none", None), ("mem", block)):
                steps, qtok = episode_prompt_tokens(world, t, acts, b, count_tokens)
                r[f"{name}_{arm}"] = (steps, qtok)
        rows.append(r)

    def usd(key: str, out_tok: int) -> float:
        vals = [(r[key][1] * CLAUDE_PER_QWEN * USD_IN + r[key][0] * out_tok * USD_OUT) for r in rows]
        return sum(vals) / len(vals)

    out = {"n_units": len(rows), "claude_per_qwen": CLAUDE_PER_QWEN, "usd_per_mtok": {"in": 0.10, "out": 0.50},
           "mean_steps": {k: round(sum(r[k][0] for r in rows) / len(rows), 2) for k in rows[0]},
           "mean_qwen_prompt_tokens": {k: round(sum(r[k][1] for r in rows) / len(rows)) for k in rows[0]},
           "scenarios": {}}
    for o in OUT_PER_STEP:
        none = 0.5 * (usd("eff_none", o) + usd("full_none", o))
        mem = 0.5 * (usd("eff_mem", o) + usd("full_mem", o))
        out["scenarios"][str(o)] = {"none_episode": round(none, 5), "memory_episode": round(mem, 5),
                                    "unit_4_arms": round(none + 3 * mem, 5),
                                    "n_for_budget": min(300, math.floor(BUDGET_USD / (none + 3 * mem)))}
    return out


# --------------------------------------------------------------------------------------------------- CLI
def build(root: str | Path, recipes: str | Path, gen: dict = GEN, count_tokens=None) -> dict:
    """Generate and write every set (rule X with the pinned Qwen3 tokenizer)."""
    from textcraft_m5.pool import load_pool
    from textcraft_m5.recipes import load_recipes

    from . import tokenizer
    root = Path(root)
    count_tokens = count_tokens or tokenizer.count_tokens
    lp = load_pool(root / "data")
    digest = recipes_digest(recipes)
    if lp.manifest.get("recipes_sha256") != digest:
        raise ValueError("recipe set digest differs from the pool manifest")
    world = World(load_recipes(recipes))
    units = json.loads((root / "data" / "units.json").read_text(encoding="utf-8"))
    bank_t = {b.metadata["target"] for b in lp.bank}
    pilot_t = {t.target for t in lp.pilot}
    targets = eligible_targets(world, units, bank_t, pilot_t, gen["depths"])
    cal, main = split_targets(world, targets, gen["cal_fraction"], gen["salt"])
    inst = CompoundInstrument(world, lp.bank, count_tokens, k=2)
    sets = generate_sets(world, cal, main, gen, check=inst.arm_problems)
    return write_sets(root, world, digest, sha256(root / "data" / "pool_manifest.json"), cal, main, sets, gen)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=".")
    ap.add_argument("--recipes", required=True)
    ap.add_argument("--max-uses", type=int, default=None, help="cap of units per target (default: balanced, no cap)")
    ap.add_argument("--cost", action="store_true", help="also write instrument/compound_cost_estimate.json")
    a = ap.parse_args(argv)
    gen = {**GEN, "max_uses": a.max_uses}
    man = build(a.root, a.recipes, gen)
    print(json.dumps({k: {kk: v[kk] for kk in ("n", "max_uses", "rejected_rule_x")} for k, v in man["sets"].items()},
                     indent=0))
    if a.cost:
        write_cost(a.root, a.recipes)
    return 0


def write_cost(root: str | Path, recipes: str | Path, n_per_set: int = 40) -> dict:
    from textcraft_m5.pool import load_pool
    from textcraft_m5.recipes import load_recipes

    from . import tokenizer
    root = Path(root)
    lp = load_pool(root / "data")
    world = World(load_recipes(recipes))
    inst = CompoundInstrument(world, lp.bank, tokenizer.count_tokens, k=2)
    rep = {"what": "CPU estimate of the Haiku 5.5 cost of compound episodes (no API call); real cost = the pilot's "
                   "spend lines", "sets": {}}
    for name in ["s1"] + [f"main_{c}" for c in CONFIGS]:
        _h, tasks = load_units(units_file(root, name), world, verify=False)
        if name == "s1":
            for cfg in CONFIGS[:3]:
                sub = [t for t in tasks if t.unit.split("/")[2] == cfg]
                rep["sets"][f"s1/{cfg}"] = estimate_cost(world, inst, sub, tokenizer.count_tokens)
        else:
            rep["sets"][name] = estimate_cost(world, inst, tasks[:n_per_set], tokenizer.count_tokens)
    _dump(root / "instrument" / "compound_cost_estimate.json", rep)
    return rep


if __name__ == "__main__":
    raise SystemExit(main())
