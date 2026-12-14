"""Regression test for the independent HARD-V1 follow-up (issue #343, items 2-4)."""
from __future__ import annotations
import json, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"data/contrib/yusyer174-hard-step-type-process-2026-12-14/recheck.py"
def test_public_hard_v1_step_type_and_process_recheck(tmp_path:Path)->None:
    output=tmp_path/"recheck"
    subprocess.run([sys.executable,str(SCRIPT),"--output-dir",str(output)],cwd=ROOT,check=True,capture_output=True,text=True)
    r=json.loads((output/"output.json").read_text(encoding="utf-8"))
    assert r["metadata"]["source_rows"]==1500 and r["metadata"]["paired_units"]==300
    assert r["metadata"]["floor_plan_clusters"]==94 and len(r["step_limit_curves"])==8 and len(r["task_type_breakdown"])==42
    curves={(x["arm_a"],x["arm_b"],x["step_limit"]):x for x in r["step_limit_curves"]}
    x=curves[("retrieved_task","placebo",20)]
    assert (x["a_solved"],x["b_solved"],x["gains"],x["losses"])==(224,184,57,17) and round(x["difference"],6)==0.133333
    x=curves[("retrieved_task","none",20)]
    assert (x["a_solved"],x["b_solved"],x["gains"],x["losses"])==(224,193,58,27) and round(x["difference"],6)==0.103333
    x=next(x for x in r["task_type_breakdown"] if x["task_type"]=="pick_heat_then_place_in_recep" and x["arm_a"]=="placebo" and x["arm_b"]=="none")
    assert (x["gains"],x["losses"],x["ties"])==(5,14,30) and round(x["difference"],6)==-0.183673
    c=r["process_checks"]
    assert all(c[a]["prompt_parity_mismatch_steps"]==0 and c[a]["truncated_episodes"]==0 for a in c)
    assert c["retrieved_task"]["api_refusals"]==1
    assert c["mismatched_type"]["block_length_rows_over_tolerance"]==11
    assert round(c["mismatched_type"]["block_length_share_over_tolerance"],6)==0.036667
    assert c["mismatched_type"]["within_declared_share_allowance"] is True
