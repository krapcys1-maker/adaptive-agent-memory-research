"""TextCraft instrument for milestone M5 in a second environment (work order WO-ecd40921ac).

Arms: none, placebo, experience_memory, mismatched_target (secondary). The memory arms call the experience_memory
package through its public API only (``ExperienceMemory.for_task``, ``placebo_for``, ``prompt_suffix``); the package
code itself is not changed. See ``tools/textcraft_m5/README.md``.

The package is imported ONLY from the directory :func:`textcraft_m5.pins.find_em_dir` gives (``<root>/experience_memory``
or ``<root>/../experience_memory``); without it, or if Python already holds another copy, the import fails. There is
no fall-back to an installed version. The full ``EM_MANIFEST`` (version, sha256 of every module, tree digest, parity
certificate) is pinned by the envelope; every episode record carries the package version and tree digest
(``metrics.em_version``, ``metrics.em_tree_sha256``), which bind the record to that manifest.
"""
from __future__ import annotations

import sys

from .pins import ROOT, check_em_module, em_candidates, em_manifest, find_em_dir

EM_DIR = find_em_dir(ROOT)
if EM_DIR is None:
    raise ImportError("experience_memory package not found; expected one of "
                      + ", ".join(str(c) for c in em_candidates(ROOT)))
_p = str(EM_DIR)
if _p in sys.path:
    sys.path.remove(_p)
sys.path.insert(0, _p)

import experience_memory as _em  # noqa: E402

check_em_module(_em, EM_DIR)
EM_MANIFEST = em_manifest(EM_DIR)
if _em.__version__ != EM_MANIFEST["version"]:
    raise ImportError(f"experience_memory {_em.__version__} differs from {EM_MANIFEST['version']} in {EM_DIR}")

__version__ = "0.2.0"
