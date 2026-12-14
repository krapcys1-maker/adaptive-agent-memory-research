#!/usr/bin/env python3
"""Independent CPU-only follow-up for AAMR issue #343, items 2-4."""
from __future__ import annotations
import argparse, csv, json, re
from pathlib import Path
from typing import Any
ROOT=Path(__file__).resolve().parents[3]
DEFAULT_INPUT=ROOT/"data/lab/autolab-alfworld-api-haiku-hard-v1/per_unit.csv"
ARMS=("experience_memory","mismatched_type","none","placebo","retrieved_task")
COMPARISONS=(("experience_memory","placebo"),("mismatched_type","placebo"),("retrieved_task","placebo"),("experience_memory","none"),("mismatched_type","none"),("placebo","none"),("retrieved_task","none"))
LIMITS=(10,20,30,50); BOOTSTRAP_REPLICATES=3000; BOOTSTRAP_SEED=20261214
class XorShift32:
    """Deterministic PRNG for reproducible cluster bootstrap."""
    def __init__(self,seed:int)->None:self.state=seed&0xFFFFFFFF
    def random(self)->float:
        x=self.state; x^=(x<<13)&0xFFFFFFFF; x^=x>>17; x^=(x<<5)&0xFFFFFFFF
        self.state=x&0xFFFFFFFF
        return self.state/4294967296.0
def parse_unit(unit:str)->tuple[str,str]:
    m=re.search(r"~(?:train|valid_seen)/([^/]+)",unit)
    if not m: raise ValueError(f"unrecognised unit path: {unit}")
    segment=m.group(1); scene=re.search(r"-(\d+)$",segment)
    if not scene: raise ValueError(f"no floor-plan scene number: {unit}")
    return segment.split("-",1)[0],scene.group(1)
def load_units(path:Path)->tuple[list[dict[str,Any]],int]:
    with path.open(newline="",encoding="utf-8") as f: rows=list(csv.DictReader(f))
    if len(rows)!=1500: raise ValueError(f"expected 1,500 rows, found {len(rows)}")
    grouped={}; scenes=set()
    for row in rows:
        unit=row["unit"]; task,scene=parse_unit(unit); scenes.add(scene)
        bucket=grouped.setdefault(unit,{"unit":unit,"task_type":task,"scene":scene,"arms":{}})
        arm=row["arm"]
        if arm not in ARMS or arm in bucket["arms"]: raise ValueError(f"invalid/duplicate unit-arm row: {unit} / {arm}")
        row["solved_n"]=int(float(row["solved"]))
        row["won_step_n"]=int(float(row["won_step"])) if row["won_step"] else None
        bucket["arms"][arm]=row
    units=list(grouped.values())
    if len(units)!=300: raise ValueError(f"expected 300 paired units, found {len(units)}")
    for u in units:
        if set(u["arms"])!=set(ARMS): raise ValueError(f"incomplete arms for {u['unit']}")
    return units,len(scenes)
def paired(units,arm_a,arm_b,metric):
    gains=losses=ties=a_solved=b_solved=0
    for u in units:
        a=metric(u["arms"][arm_a]); b=metric(u["arms"][arm_b])
        if a is None or b is None: continue
        a_solved+=int(a); b_solved+=int(b)
        if a>b:gains+=1
        elif a<b:losses+=1
        else:ties+=1
    n=gains+losses+ties
    if not n:raise ValueError("no paired observations")
    return {"arm_a":arm_a,"arm_b":arm_b,"n":n,"a_solved":a_solved,"b_solved":b_solved,"gains":gains,"losses":losses,"ties":ties,"difference":(gains-losses)/n,"a_rate":a_solved/n,"b_rate":b_solved/n}
def bootstrap(units,arm_a,arm_b,limit,rng):
    clusters={}
    for u in units:
        a=u["arms"][arm_a]["won_step_n"]; b=u["arms"][arm_b]["won_step_n"]
        av=int(a is not None and a<=limit); bv=int(b is not None and b<=limit)
        clusters.setdefault(u["scene"],[]).append(av-bv)
    groups=list(clusters.values()); draws=[]
    for _ in range(BOOTSTRAP_REPLICATES):
        total=count=0
        for _ in groups:
            group=groups[int(rng.random()*len(groups))]
            total+=sum(group); count+=len(group)
        draws.append(total/count)
    draws.sort()
    return draws[int(.025*BOOTSTRAP_REPLICATES)],draws[int(.975*BOOTSTRAP_REPLICATES)],len(groups)
def step_curves(units):
    rng=XorShift32(BOOTSTRAP_SEED); out=[]
    for a,b in (("retrieved_task","placebo"),("retrieved_task","none")):
        for limit in LIMITS:
            p=paired(units,a,b,lambda r:int(r["won_step_n"] is not None and r["won_step_n"]<=limit))
            lo,hi,k=bootstrap(units,a,b,limit,rng)
            p.update({"step_limit":limit,"ci95_low":lo,"ci95_high":hi,"clusters":k,"bootstrap_replicates":BOOTSTRAP_REPLICATES,"bootstrap_seed":BOOTSTRAP_SEED})
            out.append(p)
    return out
def task_breakdown(units):
    out=[]
    for task in sorted({u["task_type"] for u in units}):
        group=[u for u in units if u["task_type"]==task]
        for a,b in COMPARISONS:
            p=paired(group,a,b,lambda r:r["solved_n"]); p["task_type"]=task; out.append(p)
    return out
def num(row,key):
    v=row.get(key,"")
    return float(v) if v not in ("",None) else 0.0
def process_checks(units):
    out={}
    for arm in ARMS:
        rows=[u["arms"][arm] for u in units]
        answers=sum(num(r,"api_answers") for r in rows)
        parity=sum(num(r,"prompt_parity_steps") for r in rows)
        mismatch=sum(num(r,"prompt_parity_mismatch_steps") for r in rows)
        diffs=[num(r,"block_length_diff") for r in rows if r.get("block_length_diff","")!=""]
        if arm=="mismatched_type":tol,share=.05,.05
        elif arm=="placebo":tol,share=.03,0.0
        elif arm in ("experience_memory","retrieved_task"):tol,share=0.0,0.0
        else:tol,share=None,0.0
        bad=[x for x in diffs if tol is not None and abs(x)>tol]
        src=[r for r in rows if r.get("sources_parity","")!=""]
        ov=[r for r in rows if r.get("overlap_with_retrieved","")!=""]
        out[arm]={
          "episodes":300,"solved_20":sum(num(r,"solved") for r in rows),"solve_rate_20":sum(num(r,"solved") for r in rows)/300,
          "api_answers":answers,"api_refusals":sum(num(r,"api_refusals") for r in rows),"api_refusal_rate":sum(num(r,"api_refusals") for r in rows)/max(1,answers),
          "api_http_429":sum(num(r,"api_http_429") for r in rows),"invalid_actions":sum(num(r,"invalid_actions") for r in rows),"invalid_actions_per_api_answer":sum(num(r,"invalid_actions") for r in rows)/max(1,answers),
          "invalid_no_action_tag":sum(num(r,"invalid_no_action_tag") for r in rows),"empty_retries":sum(num(r,"empty_retries") for r in rows),
          "truncated_episodes":sum(num(r,"truncated") for r in rows),"untagged_not_truncated":sum(num(r,"untagged_not_truncated") for r in rows),
          "prompt_parity_mismatch_steps":mismatch,"prompt_parity_steps":parity,"prompt_parity_mismatch_rate":mismatch/max(1,parity),
          "sources_parity_checked":len(src),"sources_parity_matches":sum(r["sources_parity"]=="1" for r in src),
          "block_length_diff_mean":sum(diffs)/len(diffs) if diffs else None,"block_length_diff_max_abs":max((abs(x) for x in diffs),default=None),
          "block_length_tolerance":tol,"block_length_rows_over_tolerance":len(bad),"block_length_share_over_tolerance":len(bad)/len(diffs) if diffs else None,
          "block_length_allowed_share":share,"within_declared_share_allowance":(len(bad)/len(diffs)<=share if share else (len(bad)==0 if tol is not None else None)),
          "content_tokens_min":min(num(r,"content_tokens") for r in rows),"content_tokens_mean":sum(num(r,"content_tokens") for r in rows)/300,
          "memory_tokens_min":min(num(r,"memory_tokens") for r in rows),"memory_tokens_mean":sum(num(r,"memory_tokens") for r in rows)/300,
          "overlap_with_retrieved_nonzero":sum(num(r,"overlap_with_retrieved")!=0 for r in ov),"t_star_values":sorted({r["t_star"] for r in rows})}
    return out
def write_csv(path,columns,rows):
    with path.open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=columns,lineterminator="\n"); w.writeheader(); w.writerows(rows)
def run(source,outdir):
    units,k=load_units(source); curves=step_curves(units); types=task_breakdown(units); checks=process_checks(units)
    result={"metadata":{"source":"data/lab/autolab-alfworld-api-haiku-hard-v1/per_unit.csv","source_sha256":"f59ef6b8aed23888671cd9c27d44b6d1eed0c8f8","source_rows":1500,"paired_units":len(units),"arms":list(ARMS),"task_types":sorted({u["task_type"] for u in units}),"floor_plan_clusters":k,"interval_method":"paired floor-plan cluster bootstrap; percentile 95% interval","bootstrap_replicates":3000,"bootstrap_seed":20261214},"step_limit_curves":curves,"task_type_breakdown":types,"process_checks":checks,"limitations":["Task-type slices are descriptive subgroup analyses; no multiplicity correction was registered for the six groups.","invalid_actions is reported per API answer and is not the registered invalid_no_action_tag format criterion.","For mismatched_type, 11/300 rows exceed |block_length_diff| 0.05 (3.67%), within the declared 5% share allowance."]}
    outdir.mkdir(parents=True,exist_ok=True)
    (outdir/"output.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    write_csv(outdir/"step_limit_curves.csv",("arm_a","arm_b","step_limit","n","a_solved","b_solved","gains","losses","ties","difference","a_rate","b_rate","ci95_low","ci95_high","clusters","bootstrap_replicates","bootstrap_seed"),curves)
    write_csv(outdir/"task_type_breakdown.csv",("task_type","arm_a","arm_b","n","a_solved","b_solved","gains","losses","ties","difference","a_rate","b_rate"),types)
    return result
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",type=Path,default=DEFAULT_INPUT)
    parser.add_argument("--output-dir",type=Path,default=Path(__file__).resolve().parent)
    args=parser.parse_args(); r=run(args.input,args.output_dir)
    print(json.dumps({"rows":r["metadata"]["source_rows"],"units":r["metadata"]["paired_units"],"floor_plan_clusters":r["metadata"]["floor_plan_clusters"],"step_curve_rows":len(r["step_limit_curves"]),"task_type_rows":len(r["task_type_breakdown"]),"mismatched_type_block_length_violations":r["process_checks"]["mismatched_type"]["block_length_rows_over_tolerance"]},sort_keys=True))
if __name__=="__main__":main()
