import fs from "node:fs";
import crypto from "node:crypto";
import { fileURLToPath } from "node:url";
import path from "node:path";
// Input revision b02b69752bd1dd9e1eae83507e0be04d6f550360; do not modify the source tables.
const pinned = [
  {
    "name": "ds-pilot-normal",
    "path": "data/lab/side-runs-2026-11/ds-pilot-normal.csv",
    "sha": "c3727fe15c2b75743c47da2161aa2a0900e8fd90"
  },
  {
    "name": "ds-pilot-hard",
    "path": "data/lab/side-runs-2026-11/ds-pilot-hard.csv",
    "sha": "9851f57cd8e38899a5e596426ad20fb9e88d84d8"
  },
  {
    "name": "ds-hard-1",
    "path": "data/lab/side-runs-2026-11/ds-hard-1.csv",
    "sha": "5acf34205213e5f9f36b3de3954f3fc0ff94f7ca"
  },
  {
    "name": "ds-hard-2",
    "path": "data/lab/side-runs-2026-11/ds-hard-2.csv",
    "sha": "7bec845c4acd3f294701154460cebf7a15f8cba1"
  },
  {
    "name": "nemo-pilot",
    "path": "data/lab/side-runs-2026-11/nemo-pilot.csv",
    "sha": "880c1da8cd77596d5dc3a183b24e0209aac433c7"
  },
  {
    "name": "nemo-1-pilot-r3",
    "path": "data/lab/side-runs-2026-11/nemo-1-pilot-r3.csv",
    "sha": "130b28a522229ceb8568704250006c014169b4c0"
  },
  {
    "name": "nemo-floor",
    "path": "data/lab/side-runs-2026-11/nemo-floor.csv",
    "sha": "3d3a3ae7ebd9b3d0d3f8a13a03bd941db0c96406"
  },
  {
    "name": "nemo-1",
    "path": "data/lab/side-runs-2026-11/nemo-1.csv",
    "sha": "7dec92e6954ce776afe362f05a4527055f5521ff"
  },
  {
    "name": "v6",
    "path": "data/lab/autolab-alfworld-ladder-r4-v6/per_unit.csv",
    "sha": "44d08d069f9d0fe687fedaaa032793700b805bd4"
  }
];
function calculate(inputs) {
  const datasets = {};
  const kinds = ["pick_and_place_simple","pick_two_obj_and_place","look_at_obj_in_light","pick_clean_then_place_in_recep","pick_cool_then_place_in_recep","pick_heat_then_place_in_recep"];
  const type = u => {const t=u.split("/")[1]?.split("-")[0];if(!kinds.includes(t))throw Error("unknown task type");return t;};
  for (const {name,raw} of inputs) {
    const [header,...lines] = raw.trimEnd().split(/\r?\n/);
    const cols=header.split(","), seen=new Map();
    for(const line of lines){
      const a=line.split(",");
      if(a.length!==cols.length)throw Error("unexpected CSV format: "+name);
      const x=Object.fromEntries(cols.map((c,i)=>[c,a[i]]));
      if(x.seed!=="0"||!["0","1"].includes(x.solved))throw Error("invalid seed/outcome: "+name);
      type(x.unit);
      if(!seen.has(x.unit))seen.set(x.unit,new Map());
      const m=seen.get(x.unit);
      if(m.has(x.arm))throw Error("duplicate unit/arm: "+name);
      m.set(x.arm,Number(x.solved));
    }
    datasets[name]=seen;
  }
  const names=inputs.map(x=>x.name);
  const keys=n=>[...datasets[n].keys()].sort();
  const common=(a,b)=>keys(a).filter(u=>datasets[b].has(u));
  const armNames=n=>[...new Set([...datasets[n].values()].flatMap(m=>[...m.keys()]))].sort();
  const cohort=(n,units)=>({units:units.length,arms:Object.fromEntries(armNames(n).map(a=>[a,{recorded:units.filter(u=>datasets[n].get(u).has(a)).length,solved:units.reduce((s,u)=>s+(datasets[n].get(u).get(a)??0),0)}]))});
  const summary=Object.fromEntries(names.map(n=>[n,{...cohort(n,keys(n)),complete:keys(n).filter(u=>armNames(n).every(a=>datasets[n].get(u).has(a))).length,by_type:Object.fromEntries(kinds.map(t=>[t,cohort(n,keys(n).filter(u=>type(u)===t))]))}]));
  const paired=(n1,a1,n0,a0,units)=>{const pairs=units.filter(u=>datasets[n1].get(u)?.has(a1)&&datasets[n0].get(u)?.has(a0));let gains=0,losses=0;for(const u of pairs){const d=datasets[n1].get(u).get(a1)-datasets[n0].get(u).get(a0);gains+=d===1;losses+=d===-1;}return {n:pairs.length,gains,losses,net:gains-losses};};
  const overlaps=Object.fromEntries(names.map(a=>[a,Object.fromEntries(names.map(b=>[b,common(a,b).length]))]));
  const netByType=Object.fromEntries(["ds-hard-1","v6","nemo-floor","nemo-1"].map(n=>[n,{all:paired(n,"retrieved_task",n,"placebo",keys(n)),types:Object.fromEntries(kinds.map(t=>[t,paired(n,"retrieved_task",n,"placebo",keys(n).filter(u=>type(u)===t))]))}]));
  const observed={summary,overlaps,netByType,cross_run:{retrieved_task:paired("ds-hard-2","retrieved_task","ds-hard-1","retrieved_task",common("ds-hard-2","ds-hard-1")),placebo:paired("ds-hard-2","placebo","ds-hard-1","placebo",common("ds-hard-2","ds-hard-1"))},ds1_missing:{planned_proxy:"nemo-1 observed cohort (source note says identical planned jobs)",fully_unobserved:keys("nemo-1").filter(u=>!datasets["ds-hard-1"].has(u)).length,absent_cells:4*keys("nemo-1").length-[...datasets["ds-hard-1"].values()].reduce((s,m)=>s+m.size,0),shared_memory_arm_cells:["placebo","retrieved_task","mismatched_type"].reduce((s,a)=>s+common("ds-hard-1","nemo-1").filter(u=>datasets["ds-hard-1"].get(u).has(a)&&datasets["nemo-1"].get(u).has(a)).length,0)},pilot_qwen:cohort("v6",keys("ds-pilot-normal")),checks:[]};
  const checks=observed.checks;
  function ck(label,lines,actual,expected){checks.push({label,lines,actual,expected,match:JSON.stringify(actual)===JSON.stringify(expected)});}
  ck("DeepSeek pilot identity and observed exclusion","109,123",[overlaps["ds-pilot-normal"]["ds-pilot-hard"],overlaps["ds-pilot-normal"]["ds-hard-1"]],[20,0]);
  ck("Qwen seed-0 pilot successes","115-116",[observed.pilot_qwen.arms.none.solved,observed.pilot_qwen.arms.retrieved_task.solved],[10,11]);
  ck("Nemo r2 recorded units and arm counts","126-127",[summary["nemo-pilot"].units,...["none","placebo","retrieved_task","mismatched_type"].map(a=>summary["nemo-pilot"].arms[a])],[19,{recorded:14,solved:0},{recorded:17,solved:0},{recorded:17,solved:3},{recorded:17,solved:1}]);
  ck("Nemo r2 observed subset of r3; r3 excluded from floor and included in main","132-135,293,365",[overlaps["nemo-pilot"]["nemo-1-pilot-r3"],overlaps["nemo-1-pilot-r3"]["nemo-floor"],overlaps["nemo-1-pilot-r3"]["nemo-1"]],[19,0,20]);
  ck("DS1 recorded arms","159",["none","placebo","retrieved_task","mismatched_type"].map(a=>summary["ds-hard-1"].arms[a].recorded),[194,193,195,193]);
  ck("DS1 heat marginal totals","203-204",["none","placebo","retrieved_task"].map(a=>summary["ds-hard-1"].by_type[kinds[5]].arms[a].solved),[4,3,29]);
  ck("DS2 shared games","225,229,280",overlaps["ds-hard-2"]["ds-hard-1"],99);
  ck("DS2 heat marginal totals and clean placebo","276-278",[...["placebo","retrieved_plan","retrieved_steps","retrieved_task"].map(a=>summary["ds-hard-2"].by_type[kinds[5]].arms[a].solved),summary["ds-hard-2"].by_type[kinds[3]].arms.placebo.solved],[4,10,10,14,15]);
  ck("DS2 cross-run shifts, task and placebo","280-281",[observed.cross_run.retrieved_task,observed.cross_run.placebo],[{n:99,gains:1,losses:4,net:-3},{n:99,gains:7,losses:8,net:-1}]);
  ck("NEMO-FLOOR subset of observed DS1 games","293",overlaps["nemo-floor"]["ds-hard-1"],100);
  ck("NEMO-FLOOR type totals","324-331",kinds.map(t=>[summary["nemo-floor"].by_type[t].units,summary["nemo-floor"].by_type[t].arms.retrieved_task.solved]),[[16,10],[20,2],[15,3],[18,3],[14,0],[17,4]]);
  ck("NEMO-FLOOR placebo success types","333",kinds.map(t=>summary["nemo-floor"].by_type[t].arms.placebo.solved),[1,0,1,0,0,0]);
  ck("NEMO-1 shared memory-arm cells (not source identity)","362-363",observed.ds1_missing.shared_memory_arm_cells,581);
  ck("NEMO-1 type table","439-446",kinds.map(t=>{const q=summary["nemo-1"].by_type[t];return [q.units,...["none","placebo","retrieved_task","mismatched_type"].map(a=>q.arms[a].solved)]}),[[30,18,21,23,21],[38,7,8,7,5],[32,12,8,12,7],[34,3,1,5,7],[34,3,2,10,6],[32,3,3,12,7]]);
  const nets=n=>{const q=netByType[n];return [q.all.net,q.types[kinds[5]].net,q.types[kinds[3]].net+q.types[kinds[4]].net,q.types[kinds[0]].net];};
  ck("Across-studies net gains (printed numeric cells only)","464-467",[nets("ds-hard-1").slice(0,3),nets("v6").slice(0,3),[nets("nemo-floor")[0],nets("nemo-floor")[1],nets("nemo-floor")[3]],nets("nemo-1")],[[42,26,9],[39,10,27],[20,4,9],[26,9,12,2]]);
  ck("All observed units in V6; main Nemo contains DS1/DS2/floor observed cohorts","470-471",[names.filter(n=>overlaps[n].v6!==summary[n].units),["ds-hard-1","ds-hard-2","nemo-floor"].filter(n=>overlaps[n]["nemo-1"]!==summary[n].units)],[[],[]]);
  return observed;
}
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../..");
const inputs = pinned.map(p => {
  const data = fs.readFileSync(path.join(root,p.path));
  const actual = crypto.createHash("sha1").update(`blob ${data.length}\0`).update(data).digest("hex");
  if(actual!==p.sha)throw Error("Input blob mismatch: "+p.path);
  return {...p,raw:data.toString("utf8")};
});
const result = calculate(inputs);
const serialized = JSON.stringify(result,null,2)+"\n";
if(process.argv.includes("--verify")){
  const expected=JSON.parse(fs.readFileSync(new URL("./output.json",import.meta.url),"utf8"));
  if(JSON.stringify(expected)!==JSON.stringify(result))throw Error("Reference output differs");
  console.log("Verified: nine pinned blobs and reference JSON match.");
}else process.stdout.write(serialized);
