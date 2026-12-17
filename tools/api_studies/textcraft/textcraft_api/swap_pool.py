"""Swapped TextCraft pool of TEXTCRAFT-API-HAIKU-RT-SWAP-V1: EM7's pool with the roles of bank and test exchanged.

The pool is a pure function of the recipe world and EM7's pool parameters (``textcraft_m5.pool.DEFAULTS``):

1. EM7's pool is rebuilt with ``pool.build_pool`` and written to a temporary directory; every file must equal EM7's
   ``data/`` byte for byte (sha256 of ``data/pool_manifest.json``), else the build is refused;
2. new TEST side = EM7's 203 BANK targets, as EM7 tasks (``env.make_task``, EM7's salt and 4 distractors: the same
   task text as EM7's bank items), in EM7's split order. The compound units of this study draw their targets from its
   depth-3/4 part (47 depth 3 + 4 depth 4 = 51; ``pool_manifest`` ``by_depth.bank`` of EM7);
3. new BANK = the expert walkthroughs (``solver.walkthrough``, EM7's procedure for bank items, item id
   ``textcraft/bank/<target>``) of EM7's 305 TEST targets, then of its 40 PILOT targets, both in EM7's split order;
4. no pilot units (pilot P-RS uses compound units): ``pilot_units.json`` and ``pilot_walkthroughs.jsonl`` are empty.

Written to ``data_swap/`` with ``pool.write_pool`` (EM7's file formats, every file bound by sha256 in its
``pool_manifest.json``), so ``pool.load_pool`` reads it with EM7's leakage refusal unchanged (a bank item of a test
target, unit or family is refused at insertion). ``data_swap/swap_manifest.json`` binds the source pool and the
recipe set by sha256 and records the role counts. ``data/`` (EM7's and B's pool) is read, never written.

    python -X utf8 -m textcraft_api.swap_pool --root . --recipes <TextCraft dir>          (writes data_swap/)
    python -X utf8 -m textcraft_api.swap_pool --root . --recipes <TextCraft dir> --check  (rebuild and compare)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
from pathlib import Path

from textcraft_m5 import pool as P
from textcraft_m5.env import make_task
from textcraft_m5.recipes import World, load_recipes, recipes_digest
from textcraft_m5.solver import walkthrough

SWAP_DIR = "data_swap"
SWAP_MANIFEST = "swap_manifest.json"
SCHEMA = "textcraft-api-rt-swap-pool/1"
SOURCE_FILES = P.FILES + ("pool_manifest.json",)


def sha256(p: str | Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _bank_id(target: str) -> str:
    return f"textcraft/bank/{target.replace(' ', '_')}"


def rebuild_em7(world: World, root: Path, recipes_sha: str) -> P.Pool:
    """EM7's pool from the recipe world; refused unless every written file equals ``<root>/data`` byte for byte."""
    em7 = P.build_pool(world)
    have = json.loads((root / "data" / "pool_manifest.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as tmp:
        m = P.write_pool(em7, tmp, recipes_sha256=recipes_sha)
        diff = sorted(n for n in P.FILES if m["files_sha256"][n] != have["files_sha256"][n])
        if diff or sha256(Path(tmp) / "pool_manifest.json") != sha256(root / "data" / "pool_manifest.json"):
            raise ValueError(f"rebuilt EM7 pool differs from data/: {diff or ['pool_manifest.json']}")
    return em7


def swapped(world: World, em7: P.Pool) -> P.Pool:
    """The pool with bank and test roles exchanged (module docstring, rules 2-4)."""
    p = em7.params
    test = [make_task(world, b.metadata["target"], n_distractors=p["n_distractors"], salt=p["salt"]) for b in em7.bank]
    bank = []
    for t in em7.test + em7.pilot:
        wt = walkthrough(world, t, item_id=_bank_id(t.target), max_steps=p["max_steps"])
        if not wt.success:
            raise ValueError(f"{t.target}: expert walkthrough does not win")
        bank.append(wt)
    return P.Pool(test=test, pilot=[], bank=bank, pilot_walkthroughs=[], excluded=dict(em7.excluded), params=dict(p))


def build(root: str | Path, recipes: str | Path, out: str | Path | None = None) -> dict:
    """Write the swapped pool to ``out`` (default ``<root>/data_swap``) and its swap manifest; returns the latter."""
    root = Path(root)
    out = Path(out) if out is not None else root / SWAP_DIR
    digest = recipes_digest(recipes)
    src = json.loads((root / "data" / "pool_manifest.json").read_text(encoding="utf-8"))
    if src.get("recipes_sha256") != digest:
        raise ValueError("recipe set digest differs from EM7's pool manifest")
    world = World(load_recipes(recipes))
    em7 = rebuild_em7(world, root, digest)
    sw = swapped(world, em7)
    man = P.write_pool(sw, out, recipes_sha256=digest)
    test_t = {t.target for t in sw.test}
    bank_t = {b.metadata["target"] for b in sw.bank}
    depth34 = sorted(t.target for t in sw.test if t.depth in (3, 4))
    swap = {"schema": SCHEMA, "recipes_sha256": digest,
            "source": {"dir": "data", "files_sha256": {n: sha256(root / "data" / n) for n in SOURCE_FILES}},
            "rule": ("test = EM7 bank targets (EM7 task text, split order); bank = expert walkthroughs of EM7 test "
                     "then pilot targets (split order, item id textcraft/bank/<target>); no pilot units"),
            "counts": {"test": len(sw.test), "bank": len(sw.bank), "bank_from_em7_test": len(em7.test),
                       "bank_from_em7_pilot": len(em7.pilot), "test_depth_3_4": len(depth34)},
            "test_by_depth": man["by_depth"].get("test", {}), "bank_by_depth": man["by_depth"].get("bank", {}),
            "overlap_targets_test_bank": len(test_t & bank_t),
            "compound_targets": depth34,
            "pool_manifest_sha256": sha256(out / "pool_manifest.json"),
            "files_sha256": man["files_sha256"]}
    (out / SWAP_MANIFEST).write_text(json.dumps(swap, indent=1, ensure_ascii=False) + "\n", encoding="utf-8",
                                     newline="\n")
    return swap


def check(root: str | Path, recipes: str | Path) -> list[str]:
    """Rebuild into a temporary directory and compare with ``data_swap/`` ([] = identical)."""
    root = Path(root)
    with tempfile.TemporaryDirectory() as tmp:
        build(root, recipes, tmp)
        return [n for n in SOURCE_FILES + (SWAP_MANIFEST,)
                if not (root / SWAP_DIR / n).is_file() or sha256(Path(tmp) / n) != sha256(root / SWAP_DIR / n)]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=".")
    ap.add_argument("--recipes", required=True)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    if a.check:
        bad = check(a.root, a.recipes)
        print(json.dumps({"identical": not bad, "differ": bad}))
        return 1 if bad else 0
    s = build(a.root, a.recipes)
    print(json.dumps({"counts": s["counts"], "overlap_targets_test_bank": s["overlap_targets_test_bank"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
