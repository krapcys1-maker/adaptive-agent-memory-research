from __future__ import annotations
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "data" / "contrib" / "yusyer174-hard-compound-interval-recheck-2026-12-13" / "recheck.py"
OUTPUT = ROOT / "data" / "contrib" / "yusyer174-hard-compound-interval-recheck-2026-12-13" / "output.json"
SPEC = importlib.util.spec_from_file_location("hard_compound_recheck", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_hard_and_compound_public_contrasts_and_cluster_limit():
    result = MODULE.run(ROOT)
    recorded = json.loads(OUTPUT.read_text(encoding="utf-8"))

    # Compare the complete canonical report, not selected fields or zip-truncated lists.
    assert result == recorded
    assert len(result["packages"]) == 2
    assert [package["package"] for package in result["packages"]] == [
        "hard-v1", "compound-v1b"
    ]
    assert [package["readme_contrasts_total"] for package in result["packages"]] == [7, 5]
    assert len(result["packages"][0]["registered_primary_contrasts"]) == 3
    assert len(result["packages"][1]["registered_primary_contrasts"]) == 2
    compound = result["packages"][1]
    assert compound["unit_to_target_map_in_published_manifest"] is False
    assert compound["target_clustered_interval"] is None
    assert "cannot be reconstructed" in result["textcraft_cluster_note"]


def test_rechecker_rejects_a_tampered_published_manifest(tmp_path):
    package_name = "hard-v1"
    folder_name = MODULE.PACKAGES[package_name]
    source = ROOT / "data" / "lab" / folder_name
    destination = tmp_path / "data" / "lab" / folder_name
    destination.parent.mkdir(parents=True)
    shutil.copytree(source, destination)

    manifest_path = destination / "PUBLISHED_FILES.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["published"][0]["sha256"] = "0" * 64
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(AssertionError, match="published file digest mismatch"):
        MODULE.check_package(tmp_path, package_name, folder_name)
