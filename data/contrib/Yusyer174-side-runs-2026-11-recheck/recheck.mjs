// SPDX-License-Identifier: Apache-2.0
// Node.js >= 18; use from repository root.
// Independent implementation of numerical calculations, not a blind human review.
// Prepared with OpenAI GPT-6.2 assistance. No project analysis module imported.
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
const paths = {
  "v5": "data/lab/autolab-alfworld-ladder-r4-v5b/per_unit.csv",
  "v6": "data/lab/autolab-alfworld-ladder-r4-v6/per_unit.csv",
  "v5b-seed1": "data/lab/side-runs-2026-11/v5b-seed1.csv",
  "v6-seed1": "data/lab/side-runs-2026-11/v6-seed1.csv",
  "d8-v5b-pilot": "data/lab/side-runs-2026-11/d8-v5b-pilot.csv",
  "d8-v6": "data/lab/side-runs-2026-11/d8-v6.csv",
  "ds-hard-1": "data/lab/side-runs-2026-11/ds-hard-1.csv",
  "ds-hard-2": "data/lab/side-runs-2026-11/ds-hard-2.csv",
  "nemo-floor": "data/lab/side-runs-2026-11/nemo-floor.csv",
  "nemo-1": "data/lab/side-runs-2026-11/nemo-1.csv",
  "nemo-1-pilot-r3": "data/lab/side-runs-2026-11/nemo-1-pilot-r3.csv",
  "ds-pilot-normal": "data/lab/side-runs-2026-11/ds-pilot-normal.csv",
  "ds-pilot-hard": "data/lab/side-runs-2026-11/ds-pilot-hard.csv",
  "nemo-pilot": "data/lab/side-runs-2026-11/nemo-pilot.csv"
};
const blobs = {
  "v5": "a7ee6373c64e69fb29963358350a17658da64812",
  "v5b-seed1": "586e774121b2c7acc3ec34ae74c0b185eb515009",
  "d8-v5b-pilot": "50ff7a20dea99344b40d3d051ac99eebc88cd309",
  "v6-seed1": "1054a782c9048234ee9fe463fe293e9e37ddc84e",
  "v6": "44d08d069f9d0fe687fedaaa032793700b805bd4",
  "d8-v6": "51a084a5003fda1a79e92ff900c8e39f2d13ef03",
  "ds-hard-1": "5acf34205213e5f9f36b3de3954f3fc0ff94f7ca",
  "ds-hard-2": "7bec845c4acd3f294701154460cebf7a15f8cba1",
  "nemo-floor": "3d3a3ae7ebd9b3d0d3f8a13a03bd941db0c96406",
  "nemo-1-pilot-r3": "130b28a522229ceb8568704250006c014169b4c0",
  "ds-pilot-normal": "c3727fe15c2b75743c47da2161aa2a0900e8fd90",
  "nemo-1": "7dec92e6954ce776afe362f05a4527055f5521ff",
  "ds-pilot-hard": "9851f57cd8e38899a5e596426ad20fb9e88d84d8",
  "nemo-pilot": "880c1da8cd77596d5dc3a183b24e0209aac433c7"
};
const raw = {};
for (const [k,p] of Object.entries(paths)) {
  const b = readFileSync(p);
  const h = createHash("sha1").update("blob "+b.length+"\0").update(b).digest("hex");
  if (h !== blobs[k]) throw new Error("Pinned input blob mismatch: "+p);
  raw[k] = b.toString("utf8");
}
function audit(raw){
 const data={};for(const [k,s] of Object.entries(raw)){const lines=s.trimEnd().split(/\r?\n/),head=lines.shift().split(",");const seen=new Set();data[k]=lines.map(line=>{const a=line.split(",");if(a.length!==head.length)throw Error("CSV width "+k);const r=Object.fromEntries(head.map((x,i)=>[x,a[i]]));const key=[r.unit,r.arm,r.seed].join("|");if(seen.has(key)||!["0","1"].includes(r.solved))throw Error("invalid record "+k+" "+key);seen.add(key);return r;});}
 const z=1.959963984540054;
 const mean=a=>a.reduce((s,x)=>s+x,0)/a.length;
 const variance=a=>{const m=mean(a);return a.reduce((s,x)=>s+(x-m)**2,0)/(a.length-1)};
 const group=u=>/\/pick_(clean|cool|heat)_/.test(u)?"transform":"other";
 const arm=(k,a,exclude=new Set())=>new Map(data[k].filter(r=>r.arm===a&&!exclude.has(r.unit)).map(r=>[r.unit,Number(r.solved)]));
 const pairs=(k,a,l,b,g="all",exclude=new Set())=>{const x=arm(k,a,exclude),y=arm(l,b,exclude);return [...x].filter(([u])=>y.has(u)&&(g==="all"||group(u)===g)).map(([u,v])=>[u,v,y.get(u)]).sort((a,b)=>a[0]<b[0]?-1:a[0]>b[0]?1:0)};
 function wilson(p,n){const den=1+z*z/n,c=(p+z*z/(2*n))/den,w=z*Math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den;return [c-w,c+w]}
 function calc(rows){if(!rows.length)throw Error("empty pair set");const n=rows.length,x=mean(rows.map(r=>r[1])),y=mean(rows.map(r=>r[2])),both=mean(rows.map(r=>r[1]*r[2])),g=rows.filter(r=>r[1]===1&&r[2]===0).length,l=rows.filter(r=>r[1]===0&&r[2]===1).length,d=(g-l)/n,den=Math.sqrt(x*(1-x)*y*(1-y)),cov=both-x*y,rho=den?(cov>0?Math.max(cov-1/(2*n),0):cov)/den:0,[xl,xu]=wilson(x,n),[yl,yu]=wilson(y,n);let k=g+l,term=2**(-k),sum=term;for(let i=1;i<=Math.min(g,l);i++){term*=(k-i+1)/i;sum+=term}return {n,gains:g,losses:l,rate_a:x,rate_b:y,difference:d,p_exact:Math.min(1,2*sum),newcombe10:[d-Math.sqrt(Math.max(0,(x-xl)**2+(yu-y)**2-2*rho*(x-xl)*(yu-y))),d+Math.sqrt(Math.max(0,(xu-x)**2+(y-yl)**2-2*rho*(xu-x)*(y-yl)))]}}
 const comparisons=[],mismatches=[];
 const close=(actual,published,decimals=3)=>Math.abs(actual-published)<=0.5*10**(-decimals)+1e-12;
 function check(label,actual,published,decimals){if(!close(actual,published,decimals))mismatches.push({label,actual,published,decimals})}
 function add(label,k,a,l,b,expected,g="all",excluded=new Set()){const r=calc(pairs(k,a,l,b,g,excluded));comparisons.push({label,source_a:k,arm_a:a,source_b:l,arm_b:b,group:g,...r});if(expected){for(const [i,field] of ["n","gains","losses"].entries())if(r[field]!==expected[i])mismatches.push({label:label+" "+field,actual:r[field],published:expected[i]});check(label+" difference",r.difference,expected[3],3);if(expected.length>=6){check(label+" lower",r.newcombe10[0],expected[4],3);check(label+" upper",r.newcombe10[1],expected[5],3)}}return r}
 const pilot=new Set(data["nemo-1-pilot-r3"].map(r=>r.unit));
 const excl=k=>new Set(data[k].filter(r=>r.excluded_by_length_rule==="1").map(r=>r.unit));
 const union=(a,b)=>new Set([...a,...b]);
 const side=[
 ["DS1 Q1 L169","ds-hard-1","retrieved_task","placebo",[193,43,1,.218,.158,.282]],
 ["DS1 Q2 L170","ds-hard-1","retrieved_task","mismatched_type",[189,32,2,.159,.103,.220],true],
 ["DS1 Q3 L171","ds-hard-1","mismatched_type","none",[189,21,9,.063,.006,.121],true],
 ["DS1 descriptive L174","ds-hard-1","retrieved_task","none",[194,44,1,.222,.162,.286]],
 ["DS1 descriptive L175","ds-hard-1","placebo","none",[193,13,12,.005,-.047,.057]],
 ["DS2 P1 L243","ds-hard-2","retrieved_plan","placebo",[100,15,2,.130,.051,.213]],
 ["DS2 P2 L244","ds-hard-2","retrieved_steps","placebo",[100,18,3,.150,.062,.240]],
 ["DS2 S0 L245","ds-hard-2","retrieved_task","placebo",[100,21,2,.190,.101,.283]],
 ["DS2 S1 L246","ds-hard-2","retrieved_plan","retrieved_steps",[100,3,5,-.020,-.086,.043]],
 ["DS2 S3 L248","ds-hard-2","retrieved_plan","retrieved_task",[100,1,7,-.060,-.129,-.001]],
 ["DS2 S3 L249","ds-hard-2","retrieved_steps","retrieved_task",[100,0,4,-.040,-.098,.007]],
 ["FLOOR L309","nemo-floor","retrieved_task","placebo",[100,20,0,.200,.122,.289]],
 ["FLOOR L310","nemo-floor","retrieved_task","none",[100,21,0,.210,.130,.301]],
 ["FLOOR L311","nemo-floor","placebo","none",[100,2,1,.010,-.037,.061]],
 ["NEMO1 Q1 L396","nemo-1","retrieved_task","placebo",[200,44,18,.130,.054,.205]],
 ["NEMO1 Q2 L397","nemo-1","retrieved_task","mismatched_type",[196,37,21,.082,.005,.157],true],
 ["NEMO1 Q3 L398","nemo-1","mismatched_type","none",[196,26,18,.041,-.026,.108],true],
 ["NEMO1 descriptive L401","nemo-1","retrieved_task","none",[200,39,16,.115,.043,.186]],
 ["NEMO1 sensitivity L402","nemo-1","retrieved_task","placebo",[180,41,16,.139,.058,.218],false,true],
 ["NEMO1 sensitivity L403","nemo-1","retrieved_task","mismatched_type",[176,35,19,.091,.009,.171],true,true]];
 const out=side.map(([label,k,a,b,e,dropLength,dropPilot])=>add(label,k,a,k,b,e,"all",union(dropLength?excl(k):new Set(),dropPilot?pilot:new Set())));
 const holm=([a,b])=>[Math.min(1,Math.max(a,2*Math.min(a,b))),Math.min(1,Math.max(b,2*Math.min(a,b)))];
 const adjusted=[0,5,14].map(i=>({labels:[side[i][0],side[i+1][0]],p:holm([out[i].p_exact,out[i+1].p_exact])}));
 // Published p-values are rounded differently; compare to the printed precision.
 const expectedP=[[0,1.0e-11,12],[1,6.9e-8,9],[2,.043,3],[5,.0030,4],[6,.0030,4],[7,6.6e-5,6],[8,.73,2],[9,.070,3],[10,.13,2],[11,1.9e-6,7],[12,9.5e-7,8],[14,.0026,4],[15,.048,3],[16,.29,2],[17,.0027,4],[18,.0013,4],[19,.040,3]];
 for(const [i,p,d] of expectedP){const corrected= i===0||i===1?adjusted[0].p[i]:i===5||i===6?adjusted[1].p[i-5]:i===14||i===15?adjusted[2].p[i-14]:out[i].p_exact;check(side[i][0]+" p",corrected,p,d)}
 const seeds={v5:[[201,48,26,.109],[201,55,20,.174],[114,36,13,.202],[114,36,12,.211],[87,12,13,-.011],[87,19,8,.126]],v6:[[300,72,33,.130],[300,78,31,.157],[151,50,13,.245],[151,53,12,.272],[149,22,20,.013],[149,25,19,.040]]};
 const ps={v5:[[.014,3],[6.5e-5,6],[.0014,4],[.0007,4],[1,1],[.052,3]],v6:[[.0002,4],[7.7e-6,7],[3e-6,7],[2.8e-7,8],[.88,2],[.45,2]]};
 const diffs=[],t_intervals=[];
 const diff=r=>r.map(x=>x[1]-x[2]);
 function dd(a,b){const d=mean(a)-mean(b),m=z*Math.sqrt(variance(a)/a.length+variance(b)/b.length);return [d,d-m,d+m]}
 function avg(p,q){const m=new Map(q.map(r=>[r[0],r]));if(m.size!==p.length||p.some(r=>!m.has(r[0])))throw Error("seed unit mismatch");return p.map(r=>[r[0],(r[1]+m.get(r[0])[1])/2,(r[2]+m.get(r[0])[2])/2])}
 const expectedDD={v5:[[.213,.052,.375],[.084,-.077,.245]],v6:[[.232,.103,.360],[.231,.102,.361],[.231,.129,.334]]};
 const expectedT=[[.143,.090,.196],[.258,.180,.337],[.027,-.040,.094]];
 const tc={300:1.9679296690656698,151:1.9759053308966201,149:1.9761224936137445};
 for(const k of ["v5","v6"]){const b=k==="v5"?"none":"placebo",s=k==="v5"?"v5b-seed1":"v6-seed1",a0={},a1={},av={};for(const [i,g] of ["all","transform","other"].entries()){const r0=add(k+" seed0 "+g,k,"retrieved_task",k,b,seeds[k][2*i],g),r1=add(k+" seed1 "+g,s,"retrieved_task",s,b,seeds[k][2*i+1],g);check(k+" seed0 "+g+" p",r0.p_exact,...ps[k][2*i]);check(k+" seed1 "+g+" p",r1.p_exact,...ps[k][2*i+1]);const p=pairs(k,"retrieved_task",k,b,g),q=pairs(s,"retrieved_task",s,b,g),m=avg(p,q);a0[g]=diff(p);a1[g]=diff(q);av[g]=diff(m);if(k==="v6"){const n=m.length,d=mean(av[g]),w=tc[n]*Math.sqrt(variance(av[g])/n),r=[d,d-w,d+w];t_intervals.push({group:g,n,control:mean(m.map(x=>x[2])),retrieved:mean(m.map(x=>x[1])),estimate_and_ci:r});r.forEach((v,j)=>check("V6 two-seed "+g+" "+j,v,expectedT[i][j],3));}}
 for(const [i,ds] of [a0,a1,...(k==="v6"?[av]:[])].entries()){const r=dd(ds.transform,ds.other);diffs.push({package:k,seed:i===2?"two-seed means":i,estimate_and_ci:r});r.forEach((v,j)=>check(k+" difference-of-differences "+i+" "+j,v,expectedDD[k][i][j],3))}
 }
 const d8=[
 ["D8 V6 transform L194","d8-v6","d8_instruction","v6","none",[151,29,19,.066,-.024,.154],"transform",.19,2],
 ["D8 V6 transform L194b","v6","retrieved_task","d8-v6","d8_instruction",[151,40,17,.152,.055,.245],"transform",.0032,4],
 ["D8 V6 other L195","d8-v6","d8_instruction","v6","none",[149,13,29,-.107,-.190,-.022],"other",.020,3],
 ["D8 V6 other L195b","v6","retrieved_task","d8-v6","d8_instruction",[149,20,15,.034,-.045,.111],"other",.50,2],
 ["D8 V6 other L210","v6","placebo","v6","none",[149,12,25,-.087,-.165,-.007],"other",.047,3],
 ["D8 V6 other L212","d8-v6","d8_instruction","v6","placebo",[149,16,19,-.020,-.098,.058],"other",.74,2],
 ["D8 V6 transform L219","d8-v6","d8_instruction","v6","placebo",[151,31,17,.093,.003,.180],"transform",.060,3],
 ["D8 V6 transform L220","v6","placebo","v6","none",[151,13,17,-.027],"transform"],
 ["D8 V6 transform L202","v6","retrieved_task","v6","none",[151,44,11,.219],"transform"],
 ["D8 V5B L223","d8-v5b-pilot","d8_instruction","v5","none",[114,25,9,.140,.041,.235],"transform",.009,3],
 ["D8 V5B L224","v5","retrieved_task","d8-v5b-pilot","d8_instruction",[114,24,17,.061,-.049,.169],"transform",.35,2]];
 for(const [label,k,a,l,b,e,g,p,d] of d8){const r=add(label,k,a,l,b,e,g);if(p!==undefined)check(label+" p",r.p_exact,p,d)}
 add("DeepSeek normal pilot L115","ds-pilot-normal","retrieved_task","ds-pilot-normal","none",[20,3,0,.15]);add("DeepSeek hard pilot L116","ds-pilot-hard","retrieved_task","ds-pilot-hard","none",[20,6,1,.25]);
 const pilot_counts={};for(const k of ["nemo-pilot","nemo-1-pilot-r3","ds-pilot-normal","ds-pilot-hard","nemo-floor","nemo-1"]){pilot_counts[k]={};for(const a of [...new Set(data[k].map(r=>r.arm))].sort()){const m=arm(k,a);pilot_counts[k][a]={n:m.size,solved:[...m.values()].reduce((s,v)=>s+v,0)}}}
 // Compare these direct solve counts to published text.
 for(const [k,e] of Object.entries({"nemo-pilot":{none:[14,0],placebo:[17,0],retrieved_task:[17,3],mismatched_type:[17,1]},"nemo-1-pilot-r3":{none:[20,4],placebo:[20,4],retrieved_task:[20,7],mismatched_type:[20,6]},"nemo-floor":{none:[100,1],placebo:[100,2],retrieved_task:[100,22]},"nemo-1":{none:[200,46],placebo:[200,43],retrieved_task:[200,69],mismatched_type:[200,53]}}))for(const [a,[n,s]] of Object.entries(e)){if(pilot_counts[k][a].n!==n||pilot_counts[k][a].solved!==s)mismatches.push({label:k+" count "+a,actual:pilot_counts[k][a],published:{n,solved:s}})}
 // The bootstrap bounds depend on the resampling stream. These are point estimates only.
 const descriptive=[];
 for(const k of ["ds-hard-1","nemo-1"]){const t=calc(pairs(k,"retrieved_task",k,"placebo","transform")),o=calc(pairs(k,"retrieved_task",k,"placebo","other"));descriptive.push({label:k+" Q5",n:[t.n,o.n],effects:[t.difference,o.difference],difference:t.difference-o.difference});const e=k==="ds-hard-1"?[.368,.071,.297]:[.210,.050,.160];[t.difference,o.difference,t.difference-o.difference].forEach((v,i)=>check(k+" Q5 point "+i,v,e[i],3))}
 for(const [a,b,e] of [["retrieved_plan","placebo",[.20,.06]],["retrieved_steps","placebo",[.24,.06]],["retrieved_plan","retrieved_steps",[-.04,0]]]){const t=calc(pairs("ds-hard-2",a,"ds-hard-2",b,"transform")),o=calc(pairs("ds-hard-2",a,"ds-hard-2",b,"other"));descriptive.push({label:"DS2 S5 "+a+" - "+b,n:[t.n,o.n],effects:[t.difference,o.difference],difference:t.difference-o.difference});check("DS2 S5 transform "+a,t.difference,e[0],2);check("DS2 S5 other "+a,o.difference,e[1],2)}
 const ratio=[out[5].difference/out[7].difference,out[6].difference/out[7].difference];check("DS2 S2 plan share",ratio[0],.68,2);check("DS2 S2 actions share",ratio[1],.79,2);
 return {scope:"partial public-table numerical recheck; bootstrap endpoints and private-log claims not audited",row_counts:Object.fromEntries(Object.keys(data).sort().map(k=>[k,data[k].length])),comparisons,holm:adjusted,t_intervals,difference_of_differences:diffs,pilot_counts,descriptive,ds2_gain_shares:ratio,mismatches};
}
const result = audit(raw);
process.stdout.write(JSON.stringify(result,(_k,v)=>typeof v==="number"?Number(v.toPrecision(10)):v,2)+"\n");
