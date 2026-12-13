from __future__ import annotations
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "data" / "contrib" / "yusyer174-rule-v2-rt-swap-recheck-2026-12-13" / "recheck.py"
SPEC = importlib.util.spec_from_file_location("rule_v2_rt_swap_recheck", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_rule_v2_and_rt_swap_public_rechecks_reproduce():
    result = MODULE.run(ROOT)
    assert [package["package"] for package in result["packages"]] == ["rule-v2", "rt-swap"]
    rule, swap = result["packages"]
    assert rule["readme_contrasts_reproduced"] == rule["readme_contrasts_total"] == 7
    assert swap["readme_contrasts_reproduced"] == swap["readme_contrasts_total"] == 5
    assert rule["provenance_verifier"].startswith("OK (41 objects")
    assert swap["provenance_verifier"].startswith("OK (39 objects")
    assert len(rule["requested_contrasts"]) == 4
    assert len(swap["requested_contrasts"]) == 2
