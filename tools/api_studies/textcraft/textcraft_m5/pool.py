"""Pool generator: TextCraft tasks from the recipe world, split by TARGET ITEM into pilot, bank and test units.

Rule (deterministic). Lab copy 2026-12-02 (manual assembly, owner order): pilot 40, main program n_main = 200 test
units (3 arms); the base rule of commit 8c50988 (pilot 30, n = every test unit, target >= 300) is otherwise unchanged:

1. Eligible targets: every craftable item with 1 <= depth <= ``max_depth`` whose expert walkthrough
   (``solver.solve``) wins in the environment within ``max_steps``. Others are listed in the manifest as excluded.
2. Order the eligible targets by ``stable_hash(salt, target, "split")`` (ties by name). The first ``n_pilot`` are
   the pilot units (positive control and the baseline window), then the first ``round(bank_fraction * rest)`` of
   the rest form the bank, the remaining ones are the test units. One task per target, so the three sets are
   disjoint by target item (the family), and every bank item is refused for a test or pilot family at insertion.
   The MAIN units are the first ``n_main`` test units in this split order (``main_units.json``); the remaining test
   units are a reserve that no program uses (they stay out of the bank, so the bank is the one of rule 2). Fewer than
   ``n_main`` test units raise ``PoolTooSmall`` (the owner decides; the pool is never shrunk silently).
3. The bank holds the expert walkthroughs of the bank targets, replayed in the environment (all won).

Files written by :func:`write_pool` (lab machine; never committed): ``units.json``, ``pilot_units.json``,
``families.json``, ``bank.jsonl``, ``pilot_walkthroughs.jsonl``, ``pool_manifest.json`` (counts, n, overlaps, the
recipe digest, the parameters and the sha256 of every file). The program uses ``DEFAULTS`` only: ``make_envelope``
refuses a pool built with any other parameter (no re-split after the pilot).

    python -m textcraft_m5.pool --recipes <TextCraft minecraft dir> --out <data dir>
"""
from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from experience_memory import ExperienceBank, Trajectory, stable_hash

from .env import Task, make_task
from .recipes import World, load_recipes, recipes_digest
from .solver import walkthrough

N_TARGET = 200
DEFAULTS = {"max_depth": 4, "n_pilot": 40, "n_main": 200, "bank_fraction": 0.4, "n_distractors": 4, "max_steps": 50,
            "salt": "textcraft-m5"}
FILES = ("units.json", "main_units.json", "pilot_units.json", "families.json", "bank.jsonl",
         "pilot_walkthroughs.jsonl")


class PoolTooSmall(ValueError):
    """The recipe set yields fewer test units than ``n_main``: reported, never shrunk silently."""


@dataclass
class Pool:
    test: list[Task]
    pilot: list[Task]
    bank: list[Trajectory]
    pilot_walkthroughs: list[Trajectory]
    excluded: dict[str, str] = field(default_factory=dict)
    params: dict = field(default_factory=dict)

    @property
    def n(self) -> int:
        return len(self.test)

    @property
    def main(self) -> list[Task]:
        """The program's units: the first ``n_main`` test units in split order."""
        return self.test[: int(self.params.get("n_main", DEFAULTS["n_main"]))]

    def manifest(self) -> dict:
        test_t = {t.target for t in self.test}
        pilot_t = {t.target for t in self.pilot}
        bank_t = {b.metadata["target"] for b in self.bank}
        by_depth: dict[str, dict[str, int]] = {}
        for role, tasks in (("test", self.test), ("pilot", self.pilot)):
            for t in tasks:
                by_depth.setdefault(role, {}).setdefault(str(t.depth), 0)
                by_depth[role][str(t.depth)] += 1
        for b in self.bank:
            by_depth.setdefault("bank", {}).setdefault(str(b.metadata["depth"]), 0)
            by_depth["bank"][str(b.metadata["depth"])] += 1
        main_t = {t.target for t in self.main}
        return {"n": self.n, "n_target": N_TARGET, "n_meets_target": len(self.main) >= N_TARGET,
                "counts": {"test": len(self.test), "main": len(self.main), "reserve": len(self.test) - len(self.main),
                           "pilot": len(self.pilot), "bank": len(self.bank), "excluded": len(self.excluded)},
                "main_by_depth": dict(sorted({str(d): sum(t.depth == d for t in self.main)
                                              for d in sorted({t.depth for t in self.main})}.items())),
                "by_depth": {k: dict(sorted(v.items())) for k, v in sorted(by_depth.items())},
                "overlap_targets": {"test_bank": len(test_t & bank_t), "test_pilot": len(test_t & pilot_t),
                                    "pilot_bank": len(pilot_t & bank_t), "main_bank": len(main_t & bank_t),
                                    "main_pilot": len(main_t & pilot_t)},
                "bank_all_won": all(b.success for b in self.bank),
                "pilot_all_won": all(b.success for b in self.pilot_walkthroughs),
                "excluded": dict(sorted(self.excluded.items())), "params": dict(self.params)}


def split_targets(targets: list[str], *, n_pilot: int, bank_fraction: float, salt: str) -> tuple[list, list, list]:
    """(pilot, bank, test) target lists, rule 2 of the module docstring."""
    if not 0 < bank_fraction < 1:
        raise ValueError("bank_fraction must be in (0, 1)")
    order = sorted(set(targets), key=lambda t: (stable_hash(salt, t, "split"), t))
    pilot, rest = order[:n_pilot], order[n_pilot:]
    n_bank = round(bank_fraction * len(rest))
    return pilot, rest[:n_bank], rest[n_bank:]


def build_pool(world: World, **params) -> Pool:
    p = {**DEFAULTS, **params}
    unknown = set(p) - set(DEFAULTS)
    if unknown:
        raise TypeError(f"unknown pool parameters {sorted(unknown)}")
    tasks: dict[str, Task] = {}
    walk: dict[str, Trajectory] = {}
    excluded: dict[str, str] = {}
    for target in world.craftable():
        d = world.depth[target]
        if not 1 <= d <= p["max_depth"]:
            excluded[target] = f"depth {d}"
            continue
        task = make_task(world, target, n_distractors=p["n_distractors"], salt=p["salt"])
        wt = walkthrough(world, task, item_id=f"textcraft/bank/{target.replace(' ', '_')}", max_steps=p["max_steps"])
        if not wt.success:
            excluded[target] = "expert walkthrough does not win within max_steps"
            continue
        tasks[target], walk[target] = task, wt
    pilot, bank, test = split_targets(list(tasks), n_pilot=p["n_pilot"], bank_fraction=p["bank_fraction"],
                                      salt=p["salt"])
    if len(test) < p["n_main"]:
        raise PoolTooSmall(f"{len(test)} test units after the split (pilot {len(pilot)}, bank {len(bank)}), "
                           f"n_main = {p['n_main']}: report to the owner; the pool is not shrunk")
    pilot_wt = [Trajectory.from_dict({**walk[t].to_dict(), "item_id": tasks[t].unit}) for t in pilot]
    return Pool(test=[tasks[t] for t in test], pilot=[tasks[t] for t in pilot], bank=[walk[t] for t in bank],
                pilot_walkthroughs=pilot_wt, excluded=excluded, params=p)


def held_out_bank(pool_bank: list[Trajectory], test: list[Task], pilot: list[Task]) -> ExperienceBank:
    """The experience_memory bank, refusing any item of a test or pilot target (family) at insertion."""
    return ExperienceBank(pool_bank, held_out_ids=[t.unit for t in test + pilot],
                          held_out_families=[t.family for t in test + pilot])


def _task_dict(t: Task) -> dict:
    return {"unit": t.unit, "target": t.target, "depth": t.depth, "commands": list(t.commands)}


def task_from_dict(d: dict) -> Task:
    return Task(unit=d["unit"], target=d["target"], depth=int(d["depth"]), commands=tuple(d["commands"]))


def sha256_file(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _dump(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def write_pool(pool: Pool, out: str | Path, *, recipes_sha256: str | None = None) -> dict:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    held_out_bank(pool.bank, pool.test, pool.pilot)  # refuses a leaking pool before anything is written
    _dump(out / "units.json", [_task_dict(t) for t in pool.test])
    _dump(out / "main_units.json", [_task_dict(t) for t in pool.main])
    _dump(out / "pilot_units.json", [_task_dict(t) for t in pool.pilot])
    _dump(out / "families.json", {t.unit: t.family for t in pool.test + pool.pilot}
          | {b.item_id: b.family_id for b in pool.bank})
    ExperienceBank(pool.bank).to_jsonl(out / "bank.jsonl")
    ExperienceBank(pool.pilot_walkthroughs).to_jsonl(out / "pilot_walkthroughs.jsonl")
    manifest = pool.manifest()
    manifest["recipes_sha256"] = recipes_sha256
    manifest["files_sha256"] = {name: sha256_file(out / name) for name in FILES}
    _dump(out / "pool_manifest.json", manifest)
    return manifest


@dataclass
class LoadedPool:
    test: list[Task]
    pilot: list[Task]
    bank: ExperienceBank
    pilot_walkthroughs: dict[str, Trajectory]
    manifest: dict
    main: list[Task] = field(default_factory=list)


def load_pool(data_dir: str | Path, *, verify: bool = True) -> LoadedPool:
    """Read a written pool; with ``verify`` every file must match the manifest's sha256."""
    d = Path(data_dir)
    manifest = json.loads((d / "pool_manifest.json").read_text(encoding="utf-8"))
    if verify:
        for name in FILES:
            have = sha256_file(d / name)
            if have != manifest["files_sha256"][name]:
                raise ValueError(f"{name}: sha256 {have[:12]} differs from the pool manifest")
    test = [task_from_dict(x) for x in json.loads((d / "units.json").read_text(encoding="utf-8"))]
    pilot = [task_from_dict(x) for x in json.loads((d / "pilot_units.json").read_text(encoding="utf-8"))]
    bank_items = list(ExperienceBank.from_jsonl(d / "bank.jsonl"))
    pw = {t.item_id: t for t in ExperienceBank.from_jsonl(d / "pilot_walkthroughs.jsonl")}
    main = [task_from_dict(x) for x in json.loads((d / "main_units.json").read_text(encoding="utf-8"))]
    test_ids = [t.unit for t in test]
    if [t.unit for t in main] != test_ids[: len(main)]:
        raise ValueError("main_units.json is not the prefix of units.json in split order")
    return LoadedPool(test=test, pilot=pilot, bank=held_out_bank(bank_items, test, pilot), pilot_walkthroughs=pw,
                      manifest=manifest, main=main)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--recipes", required=True, help="TextCraft minecraft dir with recipes/ (and tags/)")
    ap.add_argument("--out", required=True)
    for k, v in DEFAULTS.items():
        ap.add_argument("--" + k.replace("_", "-"), type=type(v), default=v)
    a = ap.parse_args(argv)
    params = {k: getattr(a, k) for k in DEFAULTS}
    if params != DEFAULTS:
        print(f"WARNING: parameters differ from DEFAULTS {DEFAULTS}: make_envelope refuses this pool "
              "(exploration only)", flush=True)
    world = World(load_recipes(a.recipes))
    pool = build_pool(world, **params)
    m = write_pool(pool, a.out, recipes_sha256=recipes_digest(a.recipes))
    print(json.dumps({"n_main": m["counts"]["main"], "n_meets_target": m["n_meets_target"], "counts": m["counts"],
                      "overlap_targets": m["overlap_targets"]}))
    if not m["n_meets_target"]:
        print(f"WARNING: n_main = {m['counts']['main']} < {N_TARGET}: report to the owner before the program", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
