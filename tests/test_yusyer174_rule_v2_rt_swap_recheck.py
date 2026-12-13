from __future__ import annotations
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "data" / "contrib" / "yusyer174-rule-v2-rt-swap-recheck-2026-12-13" / "recheck.py"
SPEC = importlib.util.spec_from_file_location("rule_v2_rt_swap_recheck", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_rule_v2_and_rt_swap_public_rechecks_reproduce():
    result = MODULE.run(ROOT)
    recorded = json.loads(
        (ROOT / "data" / "contrib" / "yusyer174-rule-v2-rt-swap-recheck-2026-12-13" / "output.json")
        .read_text(encoding="utf-8")
    )
    assert recorded["method"] == result["method"]
    assert [package["package"] for package in result["packages"]] == ["rule-v2", "rt-swap"]

    expected_requested = {
        "rule-v2": [
            ("retrieved_task", "type_rule", 300, 60, 13, 0.156667),
            ("retrieved_task", "type_rule_bare", 300, 56, 19, 0.123333),
            ("type_rule_bare", "none", 300, 31, 31, 0.0),
            ("retrieved_self", "retrieved_task", 300, 22, 25, -0.01),
        ],
        "rt-swap": [
            ("retrieved_task", "placebo", 240, 74, 14, 0.25),
            ("retrieved_task", "mismatched_target", 240, 67, 14, 0.220833),
        ],
    }

    for package, saved in zip(result["packages"], recorded["packages"]):
        name = package["package"]
        assert package["readme_contrasts_reproduced"] == package["readme_contrasts_total"]
        assert package["readme_contrasts_total"] == len(saved["readme_contrasts"])
        assert package["arm_solve_rates"] == saved["arm_solve_rates"]

        for actual_check, saved_row in zip(package["readme_checks"], saved["readme_contrasts"]):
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

        requested = package["requested_contrasts"]
        saved_requested = saved["requested_contrasts"]
        assert len(requested) == len(saved_requested)
        for actual, saved_row in zip(requested, saved_requested):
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
            assert actual["status"] == saved_row["status"]

        observed = [
            (item["a"], item["b"], item["n"], item["gains"], item["losses"],
             round(item["difference"], 6))
            for item in requested
        ]
        assert observed == expected_requested[name]
