"""The four catalogue arms and the control arms, built with the experience_memory package API.

| arm | block (fixed for the episode) |
|---|---|
| ``none`` | no block: the action instruction only |
| ``placebo`` | ``ExperienceMemory.placebo_for``: neutral filler in two items, token-matched (model tokenizer) to the ``experience_memory`` block of the same (unit, seed) |
| ``experience_memory`` | ``ExperienceMemory.for_task`` (k = 2, content-word Jaccard of the goal, ``walkthrough_v5b`` rendering) over the bank of expert walkthroughs; bank disjoint from the test by target item |
| ``mismatched_target`` | 2 bank walkthroughs whose crafting trees (target + every ingredient) share NO item with the unit's tree, not among the ``experience_memory`` picks, length-matched: see rule M below; rendered by the package (``build_memory_block``) |

Rule M (mismatched pair): candidate pairs are ordered by the estimated block length gap (sum of the items' token
counts + layout overhead vs the ``experience_memory`` block; ties by sha256 of unit, seed, pair); for the first
``EXACT_PAIRS`` the real ``block_length_diff`` (the contract metric: wrapped tokens of the block / wrapped tokens of
the ``experience_memory`` block - 1, 4 decimals) is computed and the pair with the smallest |diff| is taken (ties: the
earlier pair). If that |diff| exceeds ``MISMATCH_TOL``, or fewer than two candidates exist, the arm raises
``MismatchError``: the pair is never shown outside its tolerance.

Arm contracts (``BLOCK_CONTRACTS``, ``CONTROL_BLOCK_CONTRACTS``; one source for the length check, the agent, the
pilot gate and the envelope): placebo |diff| <= ``PLACEBO_TOL`` and no content line; mismatched_target |diff| <=
``MISMATCH_TOL``, no shared tree item, no shared source with ``experience_memory``.

Exclusion rule X (CPU length check, before the pilot, no model): a test unit is excluded from ALL arms if, for a
seed in ``LENGTH_CHECK_SEEDS``, ``mismatched_target`` raises ``MismatchError`` or a length contract of ``placebo`` /
``mismatched_target`` fails. The excluded units and their reasons are written to ``length_check.json``; the measured
units (``measured_units.json``) are the pool's test units minus the excluded ones; the envelope is refused if the
excluded share exceeds ``MAX_EXCLUDED_FRACTION``. Any other failure (parity, a retrieval exclusion, a shared tree
item) is a problem: NO-GO, never an exclusion.

Control arms (pilot only, ``control = positive``): ``oracle`` = Item 0 the unit's own expert walkthrough, Item 1 the
top ``experience_memory`` pick; ``placebo`` in a control job is token-matched to the oracle block;
``scripted_expert`` / ``scripted_null`` check the environment and the scoring without a model.

Every block is also rendered by ``instrument_render`` (independent code); ``Choice.instrument_text`` must equal
``Choice.block.text`` (prompt parity).

Interpretation flags (descriptive, logged per record): ``twin_recipe`` = shown bank walkthroughs whose target has the
same recipe shape as the unit's target (output count, ingredient multiplicities, depth; e.g. birch stairs for oak
stairs); ``target_in_shown_tree`` = shown bank walkthroughs whose crafting tree contains the unit's target (the shown
walkthrough then holds a full solution of the unit as a sub-plan).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Sequence

import experience_memory as em

from . import instrument_render as ir
from .env import Task
from .recipes import World

# Lab copy 2026-12-02, revision 2 (coordinator after reviews #457/#458): the four arms of 8c50988 again;
# mismatched_target is the syntax / "any walkthrough" control (D8), rule M and rule X as designed in 8c50988.
ARMS = ("none", "placebo", "experience_memory", "mismatched_target")
LENGTH_ARMS = ("experience_memory", "placebo", "mismatched_target")
TREATMENT = "experience_memory"
CONTROL_ARMS = ("oracle", "scripted_expert", "scripted_null")
PLACEBO_FILE = Path(__file__).resolve().parents[1] / "instrument" / "placebo.txt"

PLACEBO_TOL = 0.03
MISMATCH_TOL = 0.05
EXACT_PAIRS = 24
LENGTH_CHECK_SEEDS = (0,)
MAX_EXCLUDED_FRACTION = 0.05

BLOCK_CONTRACTS = {
    "none": {"memory_tokens": {"eq": 0}},
    "placebo": {"block_length_diff": {"max_abs": PLACEBO_TOL}, "content_tokens": {"eq": 0}},
    "experience_memory": {"memory_tokens": {"min": 1}, "block_length_diff": {"eq": 0.0}, "content_tokens": {"min": 1}},
    "mismatched_target": {"ingredient_overlap": {"eq": 0}, "overlap_with_retrieved": {"eq": 0},
                          "block_length_diff": {"max_abs": MISMATCH_TOL}, "content_tokens": {"min": 1}},
}
CONTROL_BLOCK_CONTRACTS = {
    "oracle": {"memory_tokens": {"min": 1}, "block_length_diff": {"eq": 0.0}},
    "placebo": {"block_length_diff": {"max_abs": PLACEBO_TOL}, "content_tokens": {"eq": 0}},
}
RECORD_RULES = {"prompt_parity_failures": {"eq": 0}}
CONTRACTS = {a: {**c, **RECORD_RULES} for a, c in BLOCK_CONTRACTS.items()}
CONTROL_CONTRACTS = {a: {**c, **RECORD_RULES} for a, c in CONTROL_BLOCK_CONTRACTS.items()}
LENGTH_KEYS = ("block_length_diff",)
_HEADER = re.compile(r"^Retrieved Item \d+:$")


def filler_lines(path: str | Path = PLACEBO_FILE) -> list[str]:
    return [ln for ln in Path(path).read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]


def record_of(item: em.Trajectory) -> dict:
    """A bank item in the instrument's plain record form (input of ``instrument_render.render``)."""
    return {"goal": item.goal, "initial_observation": item.initial_observation,
            "steps": [{"action": s.action, "observation": s.observation} for s in item.steps]}


def check_contract(metrics: dict, contract: dict | None) -> list[str]:
    """Violations of ``contract`` ({metric: {"eq" | "min" | "max_abs": value}}) by ``metrics``; [] if it holds."""
    out: list[str] = []
    for key, rule in (contract or {}).items():
        v = metrics.get(key)
        if v is None:
            out.append(f"{key} missing")
            continue
        if "eq" in rule and v != rule["eq"]:
            out.append(f"{key} = {v}, contract eq {rule['eq']}")
        if "min" in rule and v < rule["min"]:
            out.append(f"{key} = {v}, contract min {rule['min']}")
        if "max_abs" in rule and abs(v) > rule["max_abs"]:
            out.append(f"{key} = {v}, contract |x| <= {rule['max_abs']}")
    return out


def block_contract(arm: str, control: bool = False) -> dict | None:
    """The block contract of an arm (read at call time, so a test can tighten it)."""
    return (CONTROL_BLOCK_CONTRACTS if control else BLOCK_CONTRACTS).get(arm)


class MismatchError(ValueError):
    """No mismatched_target pair for this unit: fewer than two disjoint bank items, or none within MISMATCH_TOL."""


class ContractError(ValueError):
    """A block breaks its arm contract: the episode is an error, never a result."""


@dataclass
class Choice:
    arm: str
    block: em.MemoryBlock | None
    sources: list[str]
    instrument_text: str | None
    matched_text: str | None = None   # the block this arm is token-matched to (None: no matched block)
    content_text: str | None = None   # non-filler content (the residue for a placebo: "" if clean; None for none)
    info: dict = field(default_factory=dict)

    @property
    def text(self) -> str | None:
        return None if self.block is None else self.block.text

    @property
    def parity_ok(self) -> bool:
        return (self.text or None) == (self.instrument_text or None)


class Instrument:
    def __init__(self, world: World, bank: em.ExperienceBank, count_tokens: Callable[[str], int], *,
                 filler: Sequence[str] | None = None, k: int = 2) -> None:
        self.world = world
        self.bank = bank
        self.count_tokens = count_tokens
        self.filler = list(filler) if filler is not None else filler_lines()
        if tuple(self.filler) != em.DEFAULT_FILLER:
            raise ValueError("instrument/placebo.txt must hold experience_memory's DEFAULT_FILLER lines")
        self.memory = em.ExperienceMemory(bank, k=k, count_tokens=count_tokens)
        self.records = {it.item_id: record_of(it) for it in bank}
        self.targets = {it.item_id: it.metadata["target"] for it in bank}
        self.tree = {i: world.closure(t) | {t} for i, t in self.targets.items()}
        self._item_tokens: dict[str, int] = {}

    # ------------------------------------------------------------------------------------------------ helpers
    def unit_tree(self, task: Task) -> frozenset[str]:
        return self.world.closure(task.target) | {task.target}

    def overlap(self, task: Task, item_ids: Sequence[str]) -> int:
        """Items shared by the unit's crafting tree and the shown walkthroughs' trees (bank items only)."""
        mine = self.unit_tree(task)
        shared: set[str] = set()
        for i in item_ids:
            if i in self.tree:
                shared |= mine & self.tree[i]
        return len(shared)

    def recipe_shape(self, item: str) -> tuple | None:
        r = self.world.recipes.get(item)
        if r is None:
            return None
        return r.count, tuple(sorted(n for _i, n in r.ingredients)), self.world.depth[item]

    def flags(self, task: Task, item_ids: Sequence[str]) -> dict:
        """Interpretation flags of the shown bank walkthroughs (module docstring)."""
        ids = [i for i in item_ids if i in self.targets]
        mine = self.recipe_shape(task.target)
        return {"twin_recipe": sum(mine is not None and self.recipe_shape(self.targets[i]) == mine for i in ids),
                "target_in_shown_tree": sum(task.target in self.tree[i] for i in ids)}

    def wrapped_tokens(self, text: str | None) -> int:
        """Tokens of the memory wrapper with this block (0 for no block): the V6 ``memory_tokens``."""
        return 0 if not text else self.count_tokens(ir.MEMORY_WRAPPER.format(retrieved_exp=text))

    def length_diff(self, text: str | None, ref_text: str | None) -> float | None:
        """The contract metric ``block_length_diff`` of ``text`` against ``ref_text``."""
        ref = self.wrapped_tokens(ref_text)
        return None if not ref else round(self.wrapped_tokens(text) / ref - 1, 4)

    def placebo_residue(self, text: str | None) -> str:
        """Every non-empty line of a placebo block that is neither a filler line nor an item header ("" if clean)."""
        filler = set(self.filler)
        return "\n".join(ln for ln in (text or "").splitlines()
                         if ln.strip() and ln not in filler and not _HEADER.match(ln))

    def _tokens_of_item(self, item: em.Trajectory) -> int:
        if item.item_id not in self._item_tokens:
            self._item_tokens[item.item_id] = self.count_tokens(self.memory.formatter.render_item(item))
        return self._item_tokens[item.item_id]

    def mismatched(self, task: Task, seed: int, exclude: Sequence[str], ref_text: str) -> tuple[list, dict]:
        """The mismatched_target pair (rule M of the module docstring) or ``MismatchError``."""
        mine = self.unit_tree(task)
        ex = set(exclude)
        cands = [it for it in self.bank if it.item_id not in ex and not (self.tree[it.item_id] & mine)]
        if len(cands) < 2:
            raise MismatchError(f"{task.unit}: {len(cands)} bank items with a disjoint crafting tree (need 2)")
        target = self.count_tokens(ref_text)
        overhead = self.count_tokens(ir.wrap(["x", "x"])) - 2 * self.count_tokens("x")
        sizes = [self._tokens_of_item(it) for it in cands]
        pairs = sorted((abs(sizes[i] + sizes[j] + overhead - target),
                        em.stable_hash(task.unit, seed, "mis", cands[i].item_id, cands[j].item_id), i, j)
                       for i in range(len(cands)) for j in range(i + 1, len(cands)))
        fmt = self.memory.formatter
        best = None
        for rank, (_est, _h, i, j) in enumerate(pairs[:EXACT_PAIRS]):
            diff = self.length_diff(fmt.wrap([fmt.render_item(cands[i]), fmt.render_item(cands[j])]), ref_text)
            key = (abs(diff), rank)
            if best is None or key < best[0]:
                best = (key, i, j, diff)
        if abs(best[3]) > MISMATCH_TOL:
            raise MismatchError(f"{task.unit}: no mismatched pair within |diff| <= {MISMATCH_TOL} "
                                f"(best {best[3]} of {min(len(pairs), EXACT_PAIRS)} pairs)")
        return [cands[best[1]], cands[best[2]]], {"mismatched_candidates": len(cands),
                                                  "mismatched_pairs_checked": min(len(pairs), EXACT_PAIRS),
                                                  "mismatched_length_diff": best[3]}

    # ------------------------------------------------------------------------------------------------ arms
    def choose(self, task: Task, arm: str, seed: int, *, control: bool = False,
               oracle: em.Trajectory | None = None) -> Choice:
        if arm == "none":
            if control:
                raise ValueError("arm none is a catalogue arm, not a control arm")
            return Choice(arm, None, [], None)
        if arm in ("scripted_expert", "scripted_null"):
            raise ValueError(f"{arm} has no memory block (scripted episode)")
        shown = self.memory.for_task(task.goal, query_id=task.unit, query_family=task.family, seed=seed)
        picks = list(shown.retrieval.items)
        if control:
            if oracle is None:
                raise ValueError("a positive-control job needs the unit's expert walkthrough")
            items = [oracle, picks[0]]
            oblock = em.build_memory_block(items, self.memory.formatter, count_tokens=self.count_tokens)
            inst_o = ir.wrap([ir.render(record_of(oracle)), ir.render(self.records[picks[0].item_id])])
            if arm == "oracle":
                return Choice(arm, oblock, [oracle.item_id, picks[0].item_id], inst_o, oblock.text, oblock.text,
                              {"ingredient_overlap": self.overlap(task, [picks[0].item_id]),
                               **self.flags(task, [picks[0].item_id])})
            if arm == "placebo":
                pb = self.memory.placebo_for(oblock)
                inst_p = ir.wrap(ir.placebo_items(self.count_tokens(inst_o), self.count_tokens, self.filler))
                return Choice(arm, pb, [], inst_p, oblock.text, self.placebo_residue(pb.text))
            raise ValueError(f"arm {arm} is not allowed in a positive-control job")
        if arm == "oracle":
            raise ValueError("oracle exists only in a positive-control job")
        inst_ret = ir.wrap([ir.render(self.records[it.item_id]) for it in picks])
        retrieval = shown.log_record()
        if arm == TREATMENT:
            return Choice(arm, shown.block, list(shown.block.item_ids), inst_ret, shown.block.text, shown.block.text,
                          {"retrieval": retrieval, "ingredient_overlap": self.overlap(task, shown.block.item_ids),
                           "top1_similarity": shown.retrieval.top1_similarity,
                           **self.flags(task, shown.block.item_ids)})
        if arm == "placebo":
            pb = self.memory.placebo_for(shown)
            inst_p = ir.wrap(ir.placebo_items(self.count_tokens(inst_ret), self.count_tokens, self.filler))
            return Choice(arm, pb, [], inst_p, shown.block.text, self.placebo_residue(pb.text),
                          {"top1_similarity": shown.retrieval.top1_similarity})
        if arm == "mismatched_target":
            items, info = self.mismatched(task, seed, shown.block.item_ids, shown.block.text)
            block = em.build_memory_block(items, self.memory.formatter, count_tokens=self.count_tokens)
            inst = ir.wrap([ir.render(self.records[it.item_id]) for it in items])
            info.update({"ingredient_overlap": self.overlap(task, block.item_ids),
                         "overlap_with_retrieved": len(set(block.item_ids) & set(shown.block.item_ids)),
                         "top1_similarity": shown.retrieval.top1_similarity,
                         **self.flags(task, block.item_ids)})
            return Choice(arm, block, list(block.item_ids), inst, shown.block.text, block.text, info)
        raise ValueError(f"unknown arm {arm!r}")

    # ------------------------------------------------------------------------------------------------ metrics
    def block_metrics(self, choice: Choice) -> dict:
        """Per-record block metrics (``None`` where they do not apply), checked by the arm contracts."""
        mem = self.wrapped_tokens(choice.text)
        matched = (None if choice.matched_text is None else mem if choice.matched_text == choice.text
                   else self.wrapped_tokens(choice.matched_text))
        content = choice.content_text
        return {"memory_tokens": mem, "matched_block_tokens": matched,
                "block_length_diff": None if not matched else round(mem / matched - 1, 4),
                "content_tokens": None if content is None else (self.wrapped_tokens(content) if content else 0),
                "ingredient_overlap": choice.info.get("ingredient_overlap"),
                "overlap_with_retrieved": choice.info.get("overlap_with_retrieved"),
                "mismatched_candidates": choice.info.get("mismatched_candidates"),
                "mismatched_length_diff": choice.info.get("mismatched_length_diff"),
                "top1_similarity": choice.info.get("top1_similarity"),
                "twin_recipe": choice.info.get("twin_recipe"),
                "target_in_shown_tree": choice.info.get("target_in_shown_tree")}

    def memory_similarity(self, task: Task, sources: Sequence[str]) -> float | None:
        """Mean content-word Jaccard between the unit's goal and the shown bank walkthroughs' goals."""
        goals = [self.records[s]["goal"] for s in sources if s in self.records]
        return round(sum(em.goal_jaccard(task.goal, g) for g in goals) / len(goals), 4) if goals else None

    def length_check(self, tasks: Sequence[Task], seeds: Sequence[int] = LENGTH_CHECK_SEEDS, *,
                     pilot: Sequence[Task] = (), oracle: dict | None = None) -> dict:
        """CPU check before the pilot (model tokenizer, no model): applies exclusion rule X (module docstring) to the
        test units and checks the pilot's control blocks. ``problems`` (NO-GO) are failures no exclusion may fix."""
        rows, problems = [], []
        excluded: dict[str, list[str]] = {}
        for t in tasks:
            row: dict = {"unit": t.unit, "seeds": {}}
            for seed in seeds:
                cell: dict = {}
                for arm in LENGTH_ARMS:
                    try:
                        c = self.choose(t, arm, seed)
                    except MismatchError as e:
                        excluded.setdefault(t.unit, []).append(f"seed {seed} {arm}: {e}")
                        cell[arm] = None
                        continue
                    m = self.block_metrics(c)
                    cell[arm] = {"block_length_diff": m["block_length_diff"], "memory_tokens": m["memory_tokens"],
                                 "ingredient_overlap": m["ingredient_overlap"], "parity_ok": c.parity_ok,
                                 "twin_recipe": m["twin_recipe"], "target_in_shown_tree": m["target_in_shown_tree"]}
                    if not c.parity_ok:
                        problems.append(f"{t.unit} seed {seed} {arm}: package block differs from the instrument "
                                        "rendering")
                    if arm == TREATMENT and c.info["retrieval"]["excluded"]:
                        problems.append(f"{t.unit} seed {seed}: retrieval excluded {c.info['retrieval']['excluded']}")
                    for v in check_contract(m, block_contract(arm)):
                        if arm != TREATMENT and v.split(" ", 1)[0] in LENGTH_KEYS:
                            excluded.setdefault(t.unit, []).append(f"seed {seed} {arm}: {v}")
                        else:
                            problems.append(f"{t.unit} seed {seed} {arm}: {v}")
                row["seeds"][str(seed)] = cell
            rows.append(row)

        pilot_rows = []
        for t in pilot:
            if oracle is None or t.unit not in oracle:
                problems.append(f"pilot {t.unit}: no expert walkthrough")
                continue
            prow: dict = {"unit": t.unit}
            for arm in ("oracle", "placebo"):
                c = self.choose(t, arm, 0, control=True, oracle=oracle[t.unit])
                m = self.block_metrics(c)
                prow[arm] = {"block_length_diff": m["block_length_diff"], "memory_tokens": m["memory_tokens"],
                             "parity_ok": c.parity_ok}
                if not c.parity_ok:
                    problems.append(f"pilot {t.unit} {arm}: package block differs from the instrument rendering")
                problems.extend(f"pilot {t.unit} {arm}: {v}" for v in check_contract(m, block_contract(arm, True)))
            pilot_rows.append(prow)

        def cells(arm: str) -> list[dict]:
            return [r["seeds"][s][arm] for r in rows for s in r["seeds"] if r["seeds"][s].get(arm)]

        def summary(values: list) -> dict:
            v = [x for x in values if x is not None]
            if not v:
                return {"n": 0}
            return {"n": len(v), "mean": round(sum(v) / len(v), 4), "min": min(v), "max": max(v),
                    "within_3pct": round(sum(abs(x) <= 0.03 for x in v) / len(v), 4),
                    "within_5pct": round(sum(abs(x) <= 0.05 for x in v) / len(v), 4)}

        flags = {arm: {"cells": len(cells(arm)),
                       "twin_recipe_cells": sum(bool(c["twin_recipe"]) for c in cells(arm)),
                       "target_in_shown_tree_cells": sum(bool(c["target_in_shown_tree"]) for c in cells(arm))}
                 for arm in ("experience_memory", "mismatched_target")}
        units = [r["unit"] for r in rows]
        measured = [u for u in units if u not in excluded]
        return {"seeds": list(seeds), "n_units": len(rows), "checked_units": units,
                "tolerances": {"placebo": PLACEBO_TOL, "mismatched_target": MISMATCH_TOL},
                "summary": {a: summary([c["block_length_diff"] for c in cells(a)])
                            for a in ("placebo", "mismatched_target")},
                "control_summary": {"placebo": summary([r["placebo"]["block_length_diff"] for r in pilot_rows])},
                "flags": flags,
                "excluded_units": excluded, "n_excluded": len(excluded), "n_measured": len(measured),
                "excluded_fraction": round(len(excluded) / len(rows), 4) if rows else 0.0,
                "measured_units": measured,
                "problems": problems, "units": rows, "pilot_units": pilot_rows}
