from __future__ import annotations

import importlib.util
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (
    ROOT
    / "data"
    / "contrib"
    / "yisuanwang-place-or-procedure-recount-2026-12"
    / "recount.py"
)
OUTPUT = (
    ROOT
    / "data"
    / "contrib"
    / "yisuanwang-place-or-procedure-recount-2026-12"
    / "output.json"
)
SPEC = importlib.util.spec_from_file_location("yisuanwang_place_or_procedure_recount", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_place_or_procedure_recount_reproduces_output():
    result = MODULE.run(ROOT, run_package_check=True)
    recorded = json.loads(OUTPUT.read_text(encoding="utf-8"))

    assert result == recorded
    assert result["integrity"]["n_games"] == 134
    assert result["integrity"]["n_families"] == 47
    assert result["integrity"]["prompt_sha256_step0_mismatches"] == 0
    assert result["integrity"]["replays"]["main"]["same_true"] == 2412
    assert result["integrity"]["replays"]["skeleton"]["same_true"] == 402
    assert result["package_check"]["returncode"] == 0

    # Primary and gate contrasts within 20 steps match published values.
    c20 = result["contrasts_20"]
    assert round(100 * c20["gate_full_minus_none"]["mean"], 1) == 26.6
    assert round(100 * c20["gate_full_minus_placebo"]["mean"], 1) == 24.9
    assert round(100 * c20["PROC_full_minus_places_only"]["mean"], 1) == 10.4
    assert c20["PROC_full_minus_places_only"]["low"] > 0
    assert c20["PLACE_full_minus_masked"]["low"] < 0 < c20["PLACE_full_minus_masked"]["high"]
    assert c20["DOM_masked_minus_places_only"]["low"] < 0 < c20["DOM_masked_minus_places_only"]["high"]
    assert c20["full_minus_skeleton_95"]["low"] > 0

    # Shared-walkthrough 20-component clustering keeps PROC above zero.
    assert result["clustering_checks_20"]["PROC_975"]["source_component_20"]["low"] > 0
    # Outside Kitchen room 10, PROC and full - skeleton cross zero.
    nk = result["subgroup_checks_20"]["non_kitchen_3_rooms"]
    assert nk["PROC_975"]["low"] < 0 < nk["PROC_975"]["high"]
    assert nk["full_minus_skeleton_95"]["low"] < 0 < nk["full_minus_skeleton_95"]["high"]


def test_place_or_procedure_recount_rejects_tampered_replay(tmp_path: Path):
    src = ROOT / "data" / "lab" / "alfworld-place-or-procedure-134-luna"
    dst = tmp_path / "data" / "lab" / "alfworld-place-or-procedure-134-luna"
    dst.parent.mkdir(parents=True)
    shutil.copytree(src, dst)

    replay_path = dst / "skeleton.records.jsonl.replay.jsonl"
    lines = replay_path.read_text(encoding="utf-8").splitlines()
    first = json.loads(lines[0])
    first["record_sha256"] = "0" * 64
    lines[0] = json.dumps(first)
    replay_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    try:
        MODULE.run(tmp_path, run_package_check=False)
    except AssertionError as exc:
        assert "replay digest mismatch" in str(exc)
    else:
        raise AssertionError("expected replay digest mismatch AssertionError")


if __name__ == "__main__":
    import tempfile

    test_place_or_procedure_recount_reproduces_output()
    with tempfile.TemporaryDirectory() as td:
        test_place_or_procedure_recount_rejects_tampered_replay(Path(td))
    print("All tests passed.")
