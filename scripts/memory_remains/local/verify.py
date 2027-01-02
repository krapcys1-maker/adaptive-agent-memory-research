"""Verify one public return or join non-overlapping blocks. CPU, standard library, no private text."""
from collections import defaultdict, Counter
from functools import lru_cache
import argparse, re
from pathlib import Path
from lab import check, digest, compact, table, read, require_debug, manifest, MAX_NEW, HEX, NO_TEXT
from reader import uid, validate, safe_number, validate_state
from review import valid_who, COLUMNS, ROLES, rowbytes

def num(x):
    check(re.fullmatch(r"0|[1-9][0-9]{0,11}",x),"integer field")
    return int(x)

def validate_records(p,m,raw):
    jobs=validate(p)
    check(set(m)=={"plan","attempts","preflight","log","reviewers","ledger","mode"} and m["mode"] in ("technical","graded"),"receipt schema")
    check(m["plan"]==uid(p) and m["ledger"]==digest(raw),"unbound receipt or edited table")
    check(safe_number(m["attempts"],1,len(jobs)) and all(re.fullmatch(HEX,m[k]) for k in ("preflight","log")),"attempt count or hash")
    people=m["reviewers"]
    check(isinstance(people,dict) and set(people)<=set(ROLES),"reviewer roles")
    rated=m["mode"]=="graded"
    if rated:
        for name,who in people.items():
            check(set(who)=={"by","ratings","form"} and all(re.fullmatch(HEX,who[k]) for k in ("ratings","form")),"ratings binding")
            valid_who(who["by"])
        check({"first","second"}<=set(people) and len({who["by"] for who in people.values()})==len(people),"distinct graders")
        check(len({x["form"] for x in people.values()})==len(people),"reused review mask")
    else:check(not people,"technical report contains judges")
    rows=table(raw)
    check(len(rows)==len(jobs) and rowbytes(rows).encode()==raw,"CSV layout")
    pf={};same={};flags={};arbitrated=0;ok=0
    for i,((h,x),t) in enumerate(zip(jobs.items(),rows,strict=True)):
        check(list(t)==COLUMNS and all(t[k]==str(v) for k,v in x.items()),"item, order, arm, clock or request drift")
        for field in ("native","generated","ms","flag_first","flag_second","flag_third","tokens","block","q"):
            t[field]=num(t[field])
        check(safe_number(t["native"],1,p["window"]-MAX_NEW) and re.fullmatch(HEX,t["prompt_ids"]),"native capacity")
        pf[h]=dict(native=t["native"],prompt_ids=t["prompt_ids"])
        validate_state(t,t["native"])
        check((i<m["attempts"])==(t["stop"]!="unattempted"),"lost or duplicated attempt")
        if t["stop"]!="answer" or not rated:
            check(all(t[r]=="" and t["flag_"+r]==0 for r in ROLES),"nonanswer or technical report with signs")
            continue
        ok+=1
        signs=tuple(t[r] for r in ROLES)
        a,b,c=signs
        check(a in ("+","-","?") and b in ("+","-","?"),"two ratings per answer")
        needed=a!=b or a=="?"
        check(c in (("+","-") if needed else ("",)),"arbitration rule")
        arbitrated+=int(needed)
        k=t["id"],t["output"]
        check(same.setdefault(k,signs)==signs,"identical response split")
        for r,v in zip(ROLES,signs,strict=True):
            f=t["flag_"+r]
            check(f in (0,1) and (v or not f),"reference concern flag")
            if v:check(flags.setdefault((r,k[0]),f)==f,"reference flag changed between answers")
    check(uid(dict(plan=uid(p),rows=pf))==m['preflight'],"native token ledger changed")
    check((not rated or ok>0) and ("third" in people)==bool(arbitrated),"incorrect adjudication claim")
    return rows

@lru_cache(maxsize=256)
def exact(hist):
    # Integer convolution for the percentile distribution of resampling n units n times with replacement.
    n=sum(v for t,v in hist)
    check(0<n<=280 and all(v>0 for _,v in hist),"bootstrap units")
    dist={0:1}
    for _ in range(n):
        tmp=defaultdict(int)
        for t,k in dist.items():
            for a,b in hist:tmp[t+a]+=b*k
        dist=tmp
    den=n**n
    check(sum(dist.values())==den and sum(x*v for x,v in dist.items())==den*sum(x*v for x,v in hist),"bootstrap mass")
    values=[]
    for level in (4,156,1,159):
        acc=0
        for t in sorted(dist):
            acc+=dist[t]
            if acc*160>=den*level:
                values.append(t)
                break
    return tuple(values)

def value(r):
    return int((r["third"] or r["first"])=="+") if r["stop"]=="answer" else 0
def bounds(r):
    if r["stop"]!="answer":return (0,1)
    if r["first"]==r["second"] and r["first"] in ("+","-"):return (value(r),)*2
    return (0,1)

def comparison(rows,pair,full):
    by={(r["id"],r["arm"]):r for r in rows}
    keys=sorted(k for k,a in by if a==pair[1])
    if not keys:return None
    win=loss=both=neither=lo=hi=lost=w2=l2=arbed=0
    groups=defaultdict(int)
    deltas=[]
    for k in keys:
        left,right=[by[k,a] for a in pair]
        good=left["stop"]==right["stop"]=="answer"
        a,b=value(left),value(right)
        win+=a>b;loss+=b>a;both+=a==b==1;neither+=a==b==0;lost+=not good
        w2+=good and a>b;l2+=good and b>a
        arbed+=bool(left["third"] or right["third"])
        deltas.append(a-b)
        groups[k.split("_q")[0]]+=a-b
        if good and left["output"]==right["output"]:
            check(a==b,"uncoupled sign")
        else:
            xl,xh=bounds(left);yl,yh=bounds(right)
            lo+=xl-yh;hi+=xh-yl
    n=len(keys)
    check(both+neither+win+loss==n and lo<=win-loss<=hi,"pair arithmetic")
    out=dict(n=n,left=both+win,right=both+loss,both=both,w=win,l=loss,neither=neither,
             net=win-loss,paired_missing=lost,matched_w=w2,matched_l=l2,
             unresolved_bounds=[lo,hi],disputed_pairs=arbed)
    if full:
        out["questions"]=exact(tuple(sorted(Counter(deltas).items())))
        if rows[0]["panel"]=="room":
            check(len(groups)==10,"need all conversations")
            out["conversations"]=exact(tuple(sorted(Counter(groups.values()).items())))
    return out

def report(rows,rated):
    summary={}
    for panel,n in (("room",120),("day",280)):
        ts=[r for r in rows if r["panel"]==panel]
        if not ts:continue
        k=len({t["id"] for t in ts});full=k==n
        print(panel,k,"of",n,"questions","complete allocation" if full else "partial allocation, descriptive only")
        for a in "HDBU":
            data=[t for t in ts if t["arm"]==a]
            if not data:continue
            print(a,dict(Counter(t["stop"] for t in data)),"o200k",sum(t["tokens"] for t in data),
                  "native planned",sum(t["native"] for t in data),"generated recorded",sum(t["generated"] for t in data))
            if rated:
                print(a,"correct",sum(map(value,data)),"/",len(data),"graded",sum(bool(t["first"]) for t in data),
                      "two binary agreements",sum(t["first"]==t["second"] and t["first"] in ("+","-") for t in data),
                      "third",sum(bool(t["third"]) for t in data),"flagged questions",sum(any(t["flag_"+m] for m in ROLES) for t in data))
        if not rated:continue
        for pair in ("HD","HB","DB","DU"):
            result=comparison(ts,pair,full)
            if result is None:continue
            print(pair,compact(result))
            summary[panel,pair]=result
    if not rated:print("Technical return only. No accuracy result.")
    return summary

def verify(paths):
    rows=[];baseline=None;seen=set()
    for folder in paths:
        check({p.name for p in folder.iterdir()}=={"plan.json","ledger.csv","receipt.json"} and
              all(p.is_file() and not p.is_symlink() for p in folder.iterdir()),"submit exactly three regular files")
        p=read(folder/"plan.json")
        m=read(folder/"receipt.json")
        for name,x in [('plan',p),('receipt',m)]:
            check((folder/(name+".json")).read_bytes()==(compact(x)+"\n").encode(),"unexpected JSON encoding")
        ts=validate_records(p,m,(folder/"ledger.csv").read_bytes())
        options={k:v for k,v in p.items() if k not in ("blocks","tasks","manifest")}
        identity=compact([m["mode"],options])
        if baseline is None:baseline=identity
        check(identity==baseline,"different configuration or grading mode. Report separately.")
        keys={t["id"] for t in ts}
        check(not seen.intersection(keys),"duplicate question across submissions")
        seen.update(keys)
        rows.extend(ts)
        print("Verified",uid(p),p["model"],p["backend"],"blocks",p["blocks"],"graded by",{k:t["by"] for k,t in m["reviewers"].items()})
    check(bool(rows),"no submissions")
    if len(paths)>1:print("Pooled descriptive check. Reviewers, hardware and the run can differ between submissions.")
    print("Pair counts first system only (w), second only (l), unresolved bounds free contested grades and missing responses.")
    print("Intervals if shown are net correct counts, 95% then 98.75%.")
    return report(rows,m["mode"]=="graded")

if __name__=="__main__":
    require_debug()
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folders",nargs="+",type=Path)
    verify(cli.parse_args().folders)
