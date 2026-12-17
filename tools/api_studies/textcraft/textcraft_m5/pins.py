"""Which files the program pins, and where the experience_memory package under test comes from (standard library only).

Layout of the instrument folder (``ROOT`` here; on the lab machine the folder that ``make_envelope --root`` gets):

    <root>/src/run_episode.sh, <root>/textcraft_m5/*.py, <root>/instrument/, <root>/data/, <root>/pilot/
    <root>/experience_memory/experience_memory/*.py  (+ PARITY_CERT.json)   the package, a copy of tools/experience_memory
    or <root>/../experience_memory/...                                       (repository layout: tools/experience_memory)

:func:`find_em_dir` is the ONLY rule that locates the package: the first candidate that holds
``experience_memory/__init__.py``. ``textcraft_m5/__init__.py`` imports the package from there and refuses any other
copy (no silent fall-back to an installed version); ``make_envelope`` and ``pilot_gate`` pin the same directory's
files (:func:`em_manifest`), and every episode record carries the package version and tree digest.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Code run by an episode (runner pins; the pilot gate binds them too).
CODE = ("src/run_episode.sh", "src/vllm_serve.sh", "textcraft_m5/__init__.py", "textcraft_m5/agent.py",
        "textcraft_m5/action_tag.py", "textcraft_m5/arms.py", "textcraft_m5/env.py", "textcraft_m5/instrument_render.py",
        "textcraft_m5/pins.py", "textcraft_m5/pool.py", "textcraft_m5/recipes.py", "textcraft_m5/solver.py",
        "instrument/placebo.txt")
# Data read by an episode (runner pins). The pilot job pins DATA_POOL only (no length check yet).
DATA_POOL = ("data/units.json", "data/main_units.json", "data/bank.jsonl", "data/families.json", "data/pilot_units.json",
             "data/pilot_walkthroughs.jsonl", "data/pool_manifest.json")
DATA = DATA_POOL + ("instrument/measured_units.json",)
# Files the envelope is built from (instrument pins).
INSTRUMENT = ("README.md", "instrument/placebo.txt", "instrument/length_check.json", "instrument/measured_units.json",
              "data/pool_manifest.json", "pilot/pilot_rule.json", "pilot/scripted_replay.jsonl",
              "textcraft_m5/pilot_check.py", "textcraft_m5/analysis.py", "textcraft_m5/make_envelope.py")
PILOT_RULE = "pilot/pilot_rule.json"
PILOT_RESULT = "pilot/pilot_result.json"
LENGTH_CHECK = "instrument/length_check.json"
MEASURED_UNITS = "instrument/measured_units.json"


def sha256(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def em_candidates(root: str | Path) -> tuple[Path, Path]:
    root = Path(root)
    return root / "experience_memory", root.parent / "experience_memory"


def find_em_dir(root: str | Path = ROOT) -> Path | None:
    """The project directory of the experience_memory package for this instrument folder, or ``None``."""
    for cand in em_candidates(root):
        if (cand / "experience_memory" / "__init__.py").is_file():
            return cand
    return None


def check_em_module(module, em_dir: str | Path) -> None:
    """Refuse an experience_memory module that was not imported from ``em_dir`` (ImportError)."""
    want = (Path(em_dir) / "experience_memory").resolve()
    got = Path(getattr(module, "__file__", "") or ".").resolve().parent
    if got != want:
        raise ImportError(f"experience_memory imported from {got}, the instrument pins {want}")


def em_manifest(em_dir: str | Path) -> dict:
    """Version, sha256 of every module, a tree digest and the parity certificate of the package in ``em_dir``."""
    em_dir = Path(em_dir)
    pkg = em_dir / "experience_memory"
    files = {f"experience_memory/{p.name}": sha256(p) for p in sorted(pkg.glob("*.py"))}
    tree = hashlib.sha256("".join(f"{k}\0{v}\n" for k, v in files.items()).encode()).hexdigest()
    m = re.search(r'^__version__\s*=\s*"([^"]+)"', (pkg / "__init__.py").read_text(encoding="utf-8"), re.M)
    cert_path = em_dir / "PARITY_CERT.json"
    cert = None
    if cert_path.is_file():
        c = json.loads(cert_path.read_text(encoding="utf-8"))
        comp = c.get("component", {})
        cert = {"file": "PARITY_CERT.json", "sha256": sha256(cert_path), "version": comp.get("version"),
                "commit": comp.get("commit"), "program": c.get("program"),
                "mismatches": c.get("test", {}).get("mismatches")}
    return {"dir": em_dir.as_posix(), "version": m.group(1) if m else None, "files_sha256": files,
            "tree_sha256": tree, "parity_cert": cert}
