"""Arms of TEXTCRAFT-API-HAIKU-RT-SWAP-V1: B's compound instrument on the swapped bank, treatment named retrieved_task.

| arm | block (fixed for the episode) |
|---|---|
| ``none`` | no block (B's ``none``) |
| ``placebo`` | B's placebo: the package ``DEFAULT_FILLER`` in two items, token-matched (local Qwen3 tokenizer) to the ``retrieved_task`` block of the same unit and seed (\\|diff\\| <= 0.03, no content line) |
| ``retrieved_task`` | the package rule, unchanged: ``ExperienceMemory.for_task`` of experience_memory 0.1.0 (k = 2, content-word Jaccard of the compound goal ``craft A and craft B``, ``walkthrough_v5b`` rendering) over the SWAPPED bank; exactly B's ``experience_memory`` code path (``CompoundInstrument.choose(task, "experience_memory")``), renamed |
| ``mismatched_target`` | B's rule M: 2 real bank walkthroughs whose crafting trees share no item with the union of the unit's target trees and are not ``retrieved_task`` picks, length-matched (\\|diff\\| <= 0.05) |

Why the name ``retrieved_task``: the lab goal's declared contrast is ``retrieved_task - placebo`` (``docs/LAB_GOAL.json``
of the coordinator, milestones M3/M7). The arm IS the package rule (block byte for byte the package's block, checked
against the instrument's own rendering at every step), so the contrast is the one of ALFWorld V5B/V6 and package
0.1.0.

Contracts: B's block contracts (``textcraft_m5.arms.BLOCK_CONTRACTS``), with ``retrieved_task`` holding the contract of
``experience_memory``. ``register_arm`` adds that contract to EM7's contract table and the arm name to EM7's
episode's arm catalogue in the RUNNER process (``swap_agent.configure_swap``); EM7's files are not changed.

Block check (``python -X utf8 -m textcraft_api.swap_arms --root . --recipes <dir>``): every unit of every swap set,
every length arm, seed 0: parity (package block = instrument rendering), no retrieval exclusion, every block contract
-> ``instrument/swap_block_check.json`` (bound to the units files and the swapped bank by sha256).
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from textcraft_m5 import arms as A
from textcraft_m5.arms import MismatchError, check_contract

from . import compound as C

ARMS = ("none", "placebo", "retrieved_task", "mismatched_target")
TREATMENTS = ("retrieved_task", "mismatched_target")
TREATMENT = "retrieved_task"
LENGTH_ARMS = ("retrieved_task", "placebo", "mismatched_target")
_B_ARM = {"retrieved_task": A.TREATMENT}       # swap arm -> B's arm (the same code path)
BLOCK_CONTRACTS = {a: dict(A.BLOCK_CONTRACTS[_B_ARM.get(a, a)]) for a in ARMS}
CONTRACTS = {a: {**c, **A.RECORD_RULES} for a, c in BLOCK_CONTRACTS.items()}
BLOCK_CHECK = "instrument/swap_block_check.json"


def register_arm() -> None:
    """Make EM7's episode accept ``retrieved_task`` with the experience_memory contract (runner process only)."""
    from textcraft_m5 import agent as m5
    A.BLOCK_CONTRACTS.setdefault(TREATMENT, dict(A.BLOCK_CONTRACTS[A.TREATMENT]))
    if A.BLOCK_CONTRACTS[TREATMENT] != A.BLOCK_CONTRACTS[A.TREATMENT]:
        raise RuntimeError("retrieved_task contract differs from experience_memory's")
    if TREATMENT not in m5.ARMS:
        m5.ARMS = tuple(m5.ARMS) + (TREATMENT,)


def block_contract(arm: str) -> dict | None:
    return BLOCK_CONTRACTS.get(arm)


class SwapInstrument(C.CompoundInstrument):
    """B's ``CompoundInstrument`` (EM7's arms on the union of the unit's target trees) with ``retrieved_task`` =
    B's ``experience_memory`` choice under the new name; every other arm is B's code unchanged."""

    def choose(self, task, arm: str, seed: int, *, control: bool = False, oracle=None):
        if arm == A.TREATMENT:
            raise ValueError(f"arm {A.TREATMENT!r} is named {TREATMENT!r} in this instrument")
        if arm == TREATMENT:
            c = super().choose(task, A.TREATMENT, seed, control=control, oracle=oracle)
            c.arm = TREATMENT
            return c
        return super().choose(task, arm, seed, control=control, oracle=oracle)

    def arm_problems(self, task, seed: int = 0) -> list[str]:
        """Rule X at generation (B's ``CompoundInstrument.arm_problems`` on the swap arms; [] = measurable)."""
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


def sha256(p: str | Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def block_check(root: str | Path, recipes: str | Path) -> dict:
    """The block check of the module docstring over every unit of every swap set (seed 0)."""
    from . import swap_units as U
    from . import tokenizer
    root = Path(root)
    world, lp = U.load_world_and_pool(root, recipes)
    inst = SwapInstrument(world, lp.bank, tokenizer.count_tokens, k=2)
    man = json.loads((root / U.SWAP_UNITS_DIR / "manifest.json").read_text(encoding="utf-8"))
    sets, problems, units_checked = {}, [], 0
    for name, s in sorted(man["sets"].items()):
        _h, tasks = U.load_units(root / s["file"], world)
        cells = {a: [] for a in ARMS}
        flags = {a: {"twin_recipe": 0, "target_in_shown_tree": 0} for a in TREATMENTS}
        for t in tasks:
            units_checked += 1
            for arm in ARMS:
                try:
                    c = inst.choose(t, arm, 0)
                except MismatchError as e:
                    problems.append(f"{t.unit} {arm}: {e}")
                    continue
                bm = inst.block_metrics(c)
                if not c.parity_ok:
                    problems.append(f"{t.unit} {arm}: package block differs from the instrument rendering")
                if arm == TREATMENT and c.info["retrieval"]["excluded"]:
                    problems.append(f"{t.unit} {arm}: retrieval excluded {c.info['retrieval']['excluded']}")
                problems.extend(f"{t.unit} {arm}: {v}" for v in check_contract(bm, block_contract(arm)))
                cells[arm].append(bm)
                if arm in flags:
                    for k in flags[arm]:
                        flags[arm][k] += bool(bm.get(k))
        sets[name] = {"file": s["file"], "sha256": sha256(root / s["file"]), "units": len(tasks),
                      "arms": {a: _summary(v) for a, v in cells.items()}, "flags_units": flags}
    return {"schema": "textcraft-api-rt-swap-block-check/1", "ok": not problems, "seed": 0,
            "units_checked": units_checked, "contracts": CONTRACTS, "problems": problems[:50],
            "n_problems": len(problems), "bank_sha256": sha256(root / "data_swap" / "bank.jsonl"),
            "units_manifest_sha256": sha256(root / U.SWAP_UNITS_DIR / "manifest.json"), "sets": sets}


def _summary(rows: list[dict]) -> dict:
    def vals(k):
        return [r[k] for r in rows if r.get(k) is not None]
    out = {"n": len(rows)}
    for k in ("memory_tokens", "block_length_diff"):
        v = vals(k)
        if v:
            out[k] = {"mean": round(sum(v) / len(v), 4), "min": min(v), "max": max(v)}
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=".")
    ap.add_argument("--recipes", required=True)
    a = ap.parse_args(argv)
    rep = block_check(a.root, a.recipes)
    p = Path(a.root) / BLOCK_CHECK
    p.write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"ok": rep["ok"], "units_checked": rep["units_checked"], "n_problems": rep["n_problems"]}))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
