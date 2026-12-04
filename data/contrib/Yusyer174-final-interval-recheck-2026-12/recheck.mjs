// Separate implementation of the published final-interval calculations.
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const base="cf4cdedc22619a21919f741ee9bc0dedffe88659";
const specs=[
  {
    "v": "v5b",
    "n": 201,
    "z": 2.7777,
    "groups": 77,
    "rows": 804,
    "sha": "a7ee6373c64e69fb29963358350a17658da64812",
    "docsha": "f87fadb599396446c7cb05fd6f6c895853a8174d",
    "contrasts": 5
  },
  {
    "v": "v6",
    "n": 300,
    "z": 2.4166,
    "groups": 94,
    "rows": 1500,
    "sha": "44d08d069f9d0fe687fedaaa032793700b805bd4",
    "docsha": "361cfd98478ef46379c31ebffb36a5efb4e97670",
    "contrasts": 7
  }
];
function paths(s){return [`data/lab/autolab-alfworld-ladder-r4-${s.v}/per_unit.csv`,`docs/11-research-laboratory/errata/2026-11-30-alfworld-ladder-r4-${s.v}-interval-cutoff.md`]}
function calculate(s,src,doc){
 const require=(ok,msg)=>{if(!ok)throw Error(msg)};
 const mean=a=>a.reduce((x,y)=>x+y,0)/a.length;
 const ci=(d,z,e)=>[d-z*e,d+z*e];
 const [h,...lines]=src.trim().split(/\r?\n/),cols=h.split(","),ix=Object.fromEntries(cols.map((x,i)=>[x,i])),units=new Map();
 require(lines.length===s.rows,"row count");
 for(const l of lines){const a=l.split(",");require(a.length===cols.length,"row width");require(a[ix.seed]==="0"&&a[ix.cycle]==="1"&&["0","1"].includes(a[ix.solved])&&a[ix.error]==="0","invalid cell");const u=a[ix.unit],arm=a[ix.arm];if(!units.has(u))units.set(u,new Map());require(!units.get(u).has(arm),"duplicate cell");units.get(u).set(arm,+a[ix.solved]);}
 require(units.size===s.n&&[...units.values()].every(m=>m.size===s.rows/s.n),"cohort mismatch");
 const tables=doc.split(/\r?\n/).map((text,i)=>({text,line:i+1})).filter(x=>x.text.startsWith("| `")&&x.text.includes(" − "));
 const rows=tables.filter(x=>x.text.includes("sequential, look")),cl=tables.filter(x=>/^\| `[^`]+` − `[^`]+` \| [0-9.]+ \| [0-9.]+ \|/.test(x.text));
 require(rows.length===s.contrasts&&cl.length===s.contrasts,"contrast count");
 const parseI=x=>x.match(/[+-]?\d+\.\d+/g).map(Number);
 const round=x=>Number(x.toFixed(10));
 const checks=[],contrasts=[];
 function ck(label,actual,published,decimals,line){require(Number.isFinite(actual)&&Number.isFinite(published),"nonfinite value");checks.push({label,line,actual:round(actual),published,decimals,match:Math.abs(actual-published)<=.5*10**(-decimals)+1e-12});}
 for(const row of rows){const c=row.text.split("|").map(x=>x.trim());const [a,b]=[...c[1].matchAll(/`([^`]+)`/g)].map(x=>x[1]),name=a+" - "+b,ds=[],clusters=new Map();
 for(const [u,m] of units){require(m.has(a)&&m.has(b),"missing arm");const d=m.get(a)-m.get(b);ds.push(d);const match=u.match(/~[^/]+\/[^/]+-(\d+)\/trial_/);require(match,"scene shape");const k=match[1];if(!clusters.has(k))clusters.set(k,[]);clusters.get(k).push(d);}
 const n=ds.length,d=mean(ds),G=clusters.size,g=ds.filter(x=>x===1).length,l=ds.filter(x=>x===-1).length;require(G===s.groups,"floor-plan count");
 const se=Math.sqrt(mean(ds.map(x=>(x-d)**2))/n),cs=Math.sqrt(G/(G-1)*[...clusters.values()].reduce((z,v)=>z+v.reduce((sum,x)=>sum+x-d,0)**2,0)/n**2);
 const seq=ci(d,s.z,se),ordinary=ci(d,1.96,se),group=ci(d,s.z,cs),group95=ci(d,1.96,cs);
 const ccheck=(label,x,y,p)=>ck(name+" "+label,x,y,p,row.line);
 ccheck("n",n,+c[2],0);const [eg,el]=c[3].split("/").map(Number);ccheck("gains",g,eg,0);ccheck("losses",l,el,0);ccheck("difference",d,+c[4],3);
 for(let j=0;j<2;j++){ccheck("sequential "+j,seq[j],parseI(c[5])[j],3);ccheck("ordinary "+j,ordinary[j],parseI(c[7])[j],3);}
 const cr=cl.find(x=>x.text.includes("`"+a+"` − `"+b+"`"));require(cr,"missing floor-plan contrast");const z=cr.text.split("|").map(x=>x.trim()),gcheck=(label,x,y,p)=>ck(name+" "+label,x,y,p,cr.line);
 gcheck("SE",se,+z[2],4);gcheck("cluster SE",cs,+z[3],4);gcheck("ratio",cs/se,+z[4],2);
 for(let j=0;j<2;j++){gcheck("grouped "+j,group[j],parseI(z[5])[j],3);gcheck("grouped ordinary "+j,group95[j],parseI(z[8])[j],3);}
 contrasts.push({name,n,g,l,G,d:round(d),se:round(se),clusterSE:round(cs),seq:seq.map(round),ordinary:ordinary.map(round),group:group.map(round),group95:group95.map(round),excludesZero:seq[0]*seq[1]>0,clusterExcludesZero:group[0]*group[1]>0});
 }
 require(checks.length===15*s.contrasts,"scalar check count");
 return {version:s.v,rows:lines.length,cutoff:s.z,groups:s.groups,contrasts,checks,mismatches:checks.filter(c=>!c.match)};
}
function read(path,sha){const bytes=execFileSync('git',['show',base+':'+path],{maxBuffer:10*1024*1024});assert.equal(createHash('sha1').update('blob '+bytes.length+'\0').update(bytes).digest('hex'),sha,'Git blob: '+path);return bytes.toString('utf8');}
const results=specs.map(s=>{const [csv,doc]=paths(s);return calculate(s,read(csv,s.sha),read(doc,s.docsha));});
const output={source_revision:base,scope:'final reported cutoffs and floor-plan sensitivity; not sequential stopping reconstruction',results};
if(process.argv.includes('--verify')){assert.deepEqual(output,JSON.parse(readFileSync(new URL('./output.json',import.meta.url),'utf8')));assert(results.every(r=>r.mismatches.length===0));console.log('Verified four pinned blobs and 180 scalar comparisons against reference JSON.');}else console.log(JSON.stringify(output,null,2));
