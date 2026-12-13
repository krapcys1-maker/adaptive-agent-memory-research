from __future__ import annotations
import importlib.util
import json
import shutil
import pytest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "data" / "contrib" / "yusyer174-rule-v2-rt-swap-recheck-2026-12-13" / "recheck.py"
OUTPUT = ROOT / "data" / "contrib" / "yusyer174-rule-v2-rt-swap-recheck-2026-12-13" / "output.json"
SPEC = importlib.util.spec_from_file_location("rule_v2_rt_swap_recheck", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_rule_v2_and_rt_swap_public_rechecks_reproduce():
    result = MODULE.run(ROOT)
    recorded = json.loads(OUTPUT.read_text(encoding="utf-8"))

    # The committed artifact is the exact canonical output of the executable rechecker.
    assert result == recorded
    assert len(result["packages"]) == 2
    assert [package["package"] for package in result["packages"]] == ["rule-v2", "rt-swap"]
    assert [package["readme_contrasts_total"] for package in result["packages"]] == [7, 5]
    assert all(package["provenance_verifier_passed"] for package in result["packages"])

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
    for package in result["packages"]:
        actual = [
            (item["a"], item["b"], item["n"], item["gains"], item["losses"], item["difference"])
            for item in package["requested_contrasts"]
        ]
        assert actual == expected_requested[package["package"]]


def test_rechecker_rejects_a_tampered_published_manifest(tmp_path):
    package_name = "rule-v2"
    folder_name = MODULE.PACKAGES[package_name]["folder"]
    source = ROOT / "data" / "lab" / folder_name
    destination = tmp_path / "data" / "lab" / folder_name
    destination.parent.mkdir(parents=True)
    shutil.copytree(source, destination)

    manifest_path = destination / "PUBLISHED_FILES.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["published"][0]["sha256"] = "0" * 64
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(AssertionError, match="published file digest mismatch"):
        MODULE.check_package(tmp_path, package_name, MODULE.PACKAGES[package_name])
