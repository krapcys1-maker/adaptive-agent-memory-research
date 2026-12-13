from __future__ import annotations
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "data" / "contrib" / "yusyer174-hard-compound-interval-recheck-2026-12-13" / "recheck.py"
SPEC = importlib.util.spec_from_file_location("hard_compound_recheck", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_hard_and_compound_public_contrasts_and_cluster_limit():
    result = MODULE.run(ROOT)
    recorded = json.loads(
        (ROOT / "data" / "contrib" / "yusyer174-hard-compound-interval-recheck-2026-12-13" / "output.json")
        .read_text(encoding="utf-8")
    )
    assert recorded["method"] == result["method"]
    assert recorded["summary"]["total"] == "12/12"

    for package, saved in zip(result["packages"], recorded["packages"]):
        assert package["readme_contrasts_reproduced"] == package["readme_contrasts_total"]
        assert package["readme_contrasts_total"] == len(saved["readme_comparisons"])
        assert package["arm_solve_rates"] == saved["arm_solve_rates"]

        for actual_check, saved_row in zip(package["readme_checks"], saved["readme_comparisons"]):
            actual = actual_check["actual"]
            assert actual_check["matches"] is True
            assert (actual["a"], actual["b"], actual["n"]) == (
                saved_row["a"], saved_row["b"], saved_row["n"]
            )
            assert (actual["gains"], actual["losses"]) == (
                saved_row["gains"], saved_row["losses"]
            )
            assert round(actual["difference"], 6) == round(saved_row["difference"], 6)
            assert [round(x, 6) for x in actual["ci95_family_adjusted"]] == [
                round(x, 6) for x in saved_row["ci"]
            ]

        actual_primary = package["registered_primary_contrasts"]
        saved_primary = saved["registered_primary_contrasts"]
        assert len(actual_primary) == len(saved_primary)
        for actual, saved_row in zip(actual_primary, saved_primary):
            assert (actual["a"], actual["b"], actual["n"]) == (
                saved_row["a"], saved_row["b"], saved_row["n"]
            )
            assert (actual["gains"], actual["losses"]) == (
                saved_row["gains"], saved_row["losses"]
            )
            assert round(actual["difference"], 6) == round(saved_row["difference"], 6)
            assert [round(x, 6) for x in actual["ci95_family_adjusted"]] == [
                round(x, 6) for x in saved_row["ci"]
            ]
            assert actual["registered_result_matches"] is True

    hard, compound = result["packages"]
    assert len(hard["registered_primary_contrasts"]) == 3
    assert len(compound["registered_primary_contrasts"]) == 2
    assert compound["unit_to_target_map_in_published_manifest"] is False
    assert recorded["packages"][1]["target_clustered_interval"] is None
    assert "cannot be reconstructed" in result["textcraft_cluster_note"]
