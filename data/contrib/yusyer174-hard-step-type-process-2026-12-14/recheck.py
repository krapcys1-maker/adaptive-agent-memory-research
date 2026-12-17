#!/usr/bin/env python3
"""Independent CPU-only follow-up for AAMR issue #343, items 2-4."""
from __future__ import annotations
import argparse, csv, hashlib, json, re
from pathlib import Path
from typing import Any

ROOT=Path(__file__).resolve().parents[3]
DEFAULT_INPUT=ROOT/"data/lab/autolab-alfworld-api-haiku-hard-v1/per_unit.csv"
ARMS=("experience_memory","mismatched_type","none","placebo","retrieved_task")
COMPARISONS=(("experience_memory","placebo"),("mismatched_type","placebo"),("retrieved_task","placebo"),("experience_memory","none"),("mismatched_type","none"),("placebo","none"),("retrieved_task","none"))
LIMITS=(10,20,30,50)
BOOTSTRAP_REPLICATES=3000
BOOTSTRAP_SEED=20261214
EXPECTED_SOURCE_SHA256="5e7fd0c9e738f6d797a4806130a2fa426a0e4d891141864547a92c86fdbc4dd9"

def verify_source_sha256(path:Path)->str:
    """Verify that the public input is exactly the pinned HARD-V1 dataset."""
    actual=hashlib.sha256(path.read_bytes()).hexdigest()
    if actual!=EXPECTED_SOURCE_SHA256:
        raise ValueError(
            f"source SHA-256 mismatch for {path}: expected {EXPECTED_SOURCE_SHA256}, got {actual}"
        )
    return actual

class XorShift32:
    """Deterministic PRNG for a reproducible cluster bootstrap."""
    def __init__(self,seed:int)->None:
        self.state=seed&0xFFFFFFFF
    def random(self)->float:
        x=self.state
        x^=(x<<13)&0xFFFFFFFF
        x^=x>>17
        x^=(x<<5)&0xFFFFFFFF
        self.state=x&0xFFFFFFFF
        return self.state/4294967296.0

def parse_unit(unit:str)->tuple[str,str]:
    match=re.search(r"~(?:train|valid_seen)/([^/]+)",unit)
    if not match:
        raise ValueError(f"unrecognised unit path: {unit}")
    segment=match.group(1)
    scene=re.search(r"-(\d+)$",segment)
    if not scene:
        raise ValueError(f"no floor-plan scene number: {unit}")
    return segment.split("-",1)[0],scene.group(1)

def load_units(path:Path)->tuple[list[dict[str,Any]],int]:
    with path.open(newline="",encoding="utf-8") as handle:
        rows=list(csv.DictReader(handle))
    if len(rows)!=1500:
        raise ValueError(f"expected 1,500 rows, found {len(rows)}")
    grouped={}
    scenes=set()
    for row in rows:
        unit=row["unit"]
        task_type,scene=parse_unit(unit)
        scenes.add(scene)
        bucket=grouped.setdefault(unit,{"unit":unit,"task_type":task_type,"scene":scene,"arms":{}})
        arm=row["arm"]
        if arm not in ARMS or arm in bucket["arms"]:
            raise ValueError(f"invalid or duplicate unit/arm row: {unit} / {arm}")
        row["solved_n"]=int(float(row["solved"]))
        row["won_step_n"]=int(float(row["won_step"])) if row["won_step"] else None
        bucket["arms"][arm]=row
    units=list(grouped.values())
    if len(units)!=300:
        raise ValueError(f"expected 300 paired units, found {len(units)}")
    for unit in units:
        if set(unit["arms"])!=set(ARMS):
            raise ValueError(f"incomplete arms for {unit['unit']}")
    return units,len(scenes)

def paired_stats(units,arm_a,arm_b,metric):
    gains=losses=ties=a_solved=b_solved=0
    for unit in units:
        a=metric(unit["arms"][arm_a])
        b=metric(unit["arms"][arm_b])
        if a is None or b is None:
            continue
        a_solved+=int(a)
        b_solved+=int(b)
        if a>b:
            gains+=1
        elif a<b:
            losses+=1
        else:
            ties+=1
    n=gains+losses+ties
    if n==0:
        raise ValueError(f"no paired observations for {arm_a} vs {arm_b}")
    return {
        "arm_a":arm_a,"arm_b":arm_b,"n":n,"a_solved":a_solved,"b_solved":b_solved,
        "gains":gains,"losses":losses,"ties":ties,"difference":(gains-losses)/n,
        "a_rate":a_solved/n,"b_rate":b_solved/n
    }

def cluster_bootstrap(units,arm_a,arm_b,limit,rng):
    """Resample whole floor-plan clusters while preserving within-game pairing."""
    clusters={}
    for unit in units:
        a=unit["arms"][arm_a]["won_step_n"]
        b=unit["arms"][arm_b]["won_step_n"]
        win_a=int(a is not None and a<=limit)
        win_b=int(b is not None and b<=limit)
        clusters.setdefault(unit["scene"],[]).append(win_a-win_b)
    groups=list(clusters.values())
    samples=[]
    for _ in range(BOOTSTRAP_REPLICATES):
        total=count=0
        for _ in range(len(groups)):
            group=groups[int(rng.random()*len(groups))]
            total+=sum(group)
            count+=len(group)
        samples.append(total/count)
    samples.sort()
    return samples[75],samples[2925],len(groups)

def step_curves(units):
    rng=XorShift32(BOOTSTRAP_SEED)
    output=[]
    for arm_a,arm_b in (("retrieved_task","placebo"),("retrieved_task","none")):
        for limit in LIMITS:
            result=paired_stats(
                units,arm_a,arm_b,
                lambda row:int(row["won_step_n"] is not None and row["won_step_n"]<=limit)
            )
            low,high,clusters=cluster_bootstrap(units,arm_a,arm_b,limit,rng)
            result.update({
                "step_limit":limit,"ci95_low":low,"ci95_high":high,"clusters":clusters,
                "bootstrap_replicates":BOOTSTRAP_REPLICATES,"bootstrap_seed":BOOTSTRAP_SEED
            })
            output.append(result)
    return output

def task_type_breakdown(units):
    output=[]
    for task_type in sorted({unit["task_type"] for unit in units}):
        group=[unit for unit in units if unit["task_type"]==task_type]
        for arm_a,arm_b in COMPARISONS:
            result=paired_stats(group,arm_a,arm_b,lambda row:row["solved_n"])
            result["task_type"]=task_type
            output.append(result)
    return output

def numeric(row,key):
    value=row.get(key,"")
    return float(value) if value not in ("",None) else 0.0

def process_checks(units):
    output={}
    for arm in ARMS:
        rows=[unit["arms"][arm] for unit in units]
        answers=sum(numeric(row,"api_answers") for row in rows)
        parity_steps=sum(numeric(row,"prompt_parity_steps") for row in rows)
        parity_mismatch=sum(numeric(row,"prompt_parity_mismatch_steps") for row in rows)
        block_diffs=[numeric(row,"block_length_diff") for row in rows if row.get("block_length_diff","")!=""]
        if arm=="mismatched_type":
            tolerance,allowed_share=0.05,0.05
        elif arm=="placebo":
            tolerance,allowed_share=0.03,0.0
        elif arm in ("experience_memory","retrieved_task"):
            tolerance,allowed_share=0.0,0.0
        else:
            tolerance,allowed_share=None,0.0
        over=[value for value in block_diffs if tolerance is not None and abs(value)>tolerance]
        source_rows=[row for row in rows if row.get("sources_parity","")!=""]
        overlap_rows=[row for row in rows if row.get("overlap_with_retrieved","")!=""]
        output[arm]={
            "episodes":len(rows),
            "solved_20":sum(numeric(row,"solved") for row in rows),
            "solve_rate_20":sum(numeric(row,"solved") for row in rows)/len(rows),
            "api_answers":answers,
            "api_refusals":sum(numeric(row,"api_refusals") for row in rows),
            "api_refusal_rate":sum(numeric(row,"api_refusals") for row in rows)/max(1,answers),
            "api_http_429":sum(numeric(row,"api_http_429") for row in rows),
            "invalid_actions":sum(numeric(row,"invalid_actions") for row in rows),
            "invalid_actions_per_api_answer":sum(numeric(row,"invalid_actions") for row in rows)/max(1,answers),
            "invalid_no_action_tag":sum(numeric(row,"invalid_no_action_tag") for row in rows),
            "empty_retries":sum(numeric(row,"empty_retries") for row in rows),
            "truncated_episodes":sum(numeric(row,"truncated") for row in rows),
            "untagged_not_truncated":sum(numeric(row,"untagged_not_truncated") for row in rows),
            "prompt_parity_mismatch_steps":parity_mismatch,
            "prompt_parity_steps":parity_steps,
            "prompt_parity_mismatch_rate":parity_mismatch/max(1,parity_steps),
            "sources_parity_checked":len(source_rows),
            "sources_parity_matches":sum(row["sources_parity"]=="1" for row in source_rows),
            "block_length_diff_mean":sum(block_diffs)/len(block_diffs) if block_diffs else None,
            "block_length_diff_max_abs":max((abs(value) for value in block_diffs),default=None),
            "block_length_tolerance":tolerance,
            "block_length_rows_over_tolerance":len(over),
            "block_length_share_over_tolerance":len(over)/len(block_diffs) if block_diffs else None,
            "block_length_allowed_share":allowed_share,
            "within_declared_share_allowance":(
                len(over)/len(block_diffs)<=allowed_share if allowed_share>0
                else (len(over)==0 if tolerance is not None else None)
            ),
            "content_tokens_min":min(numeric(row,"content_tokens") for row in rows),
            "content_tokens_mean":sum(numeric(row,"content_tokens") for row in rows)/len(rows),
            "memory_tokens_min":min(numeric(row,"memory_tokens") for row in rows),
            "memory_tokens_mean":sum(numeric(row,"memory_tokens") for row in rows)/len(rows),
            "overlap_with_retrieved_nonzero":sum(numeric(row,"overlap_with_retrieved")!=0 for row in overlap_rows),
            "t_star_values":sorted({row["t_star"] for row in rows})
        }
    return output

def write_csv(path,columns,rows):
    with path.open("w",newline="",encoding="utf-8") as handle:
        writer=csv.DictWriter(handle,fieldnames=columns,lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

def run(source,outdir):
    source_digest=verify_source_sha256(source)
    units,cluster_count=load_units(source)
    curves=step_curves(units)
    type_rows=task_type_breakdown(units)
    checks=process_checks(units)
    result={
        "metadata":{
            "source":"data/lab/autolab-alfworld-api-haiku-hard-v1/per_unit.csv",
            "source_sha256":source_digest,
            "source_rows":1500,"paired_units":len(units),"arms":list(ARMS),
            "task_types":sorted({unit["task_type"] for unit in units}),
            "floor_plan_clusters":cluster_count,
            "interval_method":"paired floor-plan cluster bootstrap; percentile 95% interval",
            "bootstrap_replicates":BOOTSTRAP_REPLICATES,"bootstrap_seed":BOOTSTRAP_SEED
        },
        "step_limit_curves":curves,
        "task_type_breakdown":type_rows,
        "process_checks":checks,
        "limitations":[
            "Task-type slices are descriptive subgroup analyses; no multiplicity correction was registered for the six groups.",
            "invalid_actions is reported per API answer and is not the registered invalid_no_action_tag format criterion.",
            "For mismatched_type, 11/300 rows exceed |block_length_diff| 0.05 (3.67%), within the declared 5% share allowance; the maximum absolute difference is reported."
        ]
    }
    outdir.mkdir(parents=True,exist_ok=True)
    (outdir/"output.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    write_csv(outdir/"step_limit_curves.csv",(
        "arm_a","arm_b","step_limit","n","a_solved","b_solved","gains","losses","ties",
        "difference","a_rate","b_rate","ci95_low","ci95_high","clusters","bootstrap_replicates","bootstrap_seed"
    ),curves)
    write_csv(outdir/"task_type_breakdown.csv",(
        "task_type","arm_a","arm_b","n","a_solved","b_solved","gains","losses","ties",
        "difference","a_rate","b_rate"
    ),type_rows)
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",type=Path,default=DEFAULT_INPUT)
    parser.add_argument("--output-dir",type=Path,default=Path(__file__).resolve().parent)
    args=parser.parse_args()
    result=run(args.input,args.output_dir)
    print(json.dumps({
        "rows":result["metadata"]["source_rows"],
        "units":result["metadata"]["paired_units"],
        "floor_plan_clusters":result["metadata"]["floor_plan_clusters"],
        "step_curve_rows":len(result["step_limit_curves"]),
        "task_type_rows":len(result["task_type_breakdown"]),
        "mismatched_type_block_length_violations":result["process_checks"]["mismatched_type"]["block_length_rows_over_tolerance"]
    },sort_keys=True))

if __name__=="__main__":
    main()
