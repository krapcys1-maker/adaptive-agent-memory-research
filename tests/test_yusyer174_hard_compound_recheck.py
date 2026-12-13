from __future__ import annotations
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "data" / "contrib" / "yusyer174-hard-compound-interval-recheck-2026-12-13" / "recheck.py"
SPEC = importlib.util.spec_from_file_location("hard_compound_recheck", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_hard_and_compound_public_contrasts_and_cluster_limit():
    result = MODULE.run(ROOT)
    hard, compound = result["packages"]
    assert hard["readme_contrasts_reproduced"] == hard["readme_contrasts_total"] == 7
    assert compound["readme_contrasts_reproduced"] == compound["readme_contrasts_total"] == 5
    assert len(hard["registered_primary_contrasts"]) == 3
    assert len(compound["registered_primary_contrasts"]) == 2
    assert compound["unit_to_target_map_in_published_manifest"] is False
    assert "cannot be reconstructed" in result["textcraft_cluster_note"]
