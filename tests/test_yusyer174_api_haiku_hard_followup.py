"""Regression test for the independent HARD-V1 follow-up (issue #343, items 2-4)."""
from __future__ import annotations
import json
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"data/contrib/yusyer174-hard-step-type-process-2026-12-14/recheck.py"

def test_public_hard_v1_step_type_and_process_recheck(tmp_path:Path)->None:
    output=tmp_path/"recheck"
    subprocess.run([sys.executable,str(SCRIPT),"--output-dir",str(output)],cwd=ROOT,check=True,capture_output=True,text=True)
    result=json.loads((output/"output.json").read_text(encoding="utf-8"))
    assert result["metadata"]["source_sha256"]=="5e7fd0c9e738f6d797a4806130a2fa426a0e4d891141864547a92c86fdbc4dd9"
    assert result["metadata"]["source_rows"]==1500
    assert result["metadata"]["paired_units"]==300
    assert result["metadata"]["floor_plan_clusters"]==94
    assert len(result["step_limit_curves"])==8
    assert len(result["task_type_breakdown"])==42
    curves={(row["arm_a"],row["arm_b"],row["step_limit"]):row for row in result["step_limit_curves"]}
    primary=curves[("retrieved_task","placebo",20)]
    assert (primary["a_solved"],primary["b_solved"],primary["gains"],primary["losses"])==(224,184,57,17)
    assert round(primary["difference"],6)==0.133333
    baseline=curves[("retrieved_task","none",20)]
    assert (baseline["a_solved"],baseline["b_solved"],baseline["gains"],baseline["losses"])==(224,193,58,27)
    assert round(baseline["difference"],6)==0.103333
    heating=next(row for row in result["task_type_breakdown"] if row["task_type"]=="pick_heat_then_place_in_recep" and row["arm_a"]=="placebo" and row["arm_b"]=="none")
    assert (heating["gains"],heating["losses"],heating["ties"])==(5,14,30)
    assert round(heating["difference"],6)==-0.183673
    checks=result["process_checks"]
    assert all(checks[arm]["prompt_parity_mismatch_steps"]==0 for arm in checks)
    assert all(checks[arm]["truncated_episodes"]==0 for arm in checks)
    assert checks["retrieved_task"]["api_refusals"]==1
    assert checks["mismatched_type"]["block_length_rows_over_tolerance"]==11
    assert round(checks["mismatched_type"]["block_length_share_over_tolerance"],6)==0.036667
    assert checks["mismatched_type"]["within_declared_share_allowance"] is True


def test_recheck_rejects_an_unpinned_input(tmp_path:Path)->None:
    wrong_input=tmp_path/"wrong.csv"
    wrong_input.write_text("unit,arm\\n",encoding="utf-8")
    output=tmp_path/"wrong-output"
    result=subprocess.run(
        [sys.executable,str(SCRIPT),"--input",str(wrong_input),"--output-dir",str(output)],
        cwd=ROOT,capture_output=True,text=True
    )
    assert result.returncode!=0
    assert "source SHA-256 mismatch" in result.stderr
