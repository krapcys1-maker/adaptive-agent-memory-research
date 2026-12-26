"""Freeze local outcomes, mask candidate text and export three text-free audit files."""
from pathlib import Path
import argparse, csv, hmac, hashlib, io, secrets, re
from collections import defaultdict
from lab import check, digest, compact, read, save, write, fresh, HERE, panels, inputs, require_debug, table, MAX_NEW, HEX
from reader import uid, lock, history, validate, safe_number
from build import check_keys

ROLES=("first","second","third")
COLUMNS=("panel q id block arm request tokens native prompt_ids stop generated ms output first second third "
         "flag_first flag_second flag_third").split()
def rowbytes(lines):
    buf=io.StringIO(newline="")
    out=csv.DictWriter(buf,COLUMNS,lineterminator="\n")
    out.writeheader()
    out.writerows(lines)
    return buf.getvalue()

def receipt(work,data):
    plan=read(work/"plan.json")
    jobs=validate(plan)
    inputs(data,jobs)
    pf=read(work/"preflight.json")
    check(pf["plan"]==uid(plan) and set(pf["rows"])==set(jobs),"preflight lacks registered inputs")
    for x in pf["rows"].values():
        check(set(x)=={"native","prompt_ids"} and re.fullmatch(HEX,x["prompt_ids"]) and
              safe_number(x["native"],1,plan["window"]-MAX_NEW),"bad preflight")
    log=history(work,plan,jobs,pf["rows"])
    states={}
    for h,v in log.items():
        rec=work/"trials"/h
        states[h]={p.name:digest(p.read_bytes()) for p in (rec/"begin.json",rec/"end.json") if p.exists()}
    expected={h for h,r in log.items() if r["stop"]!="unattempted"}
    if (work/"trials").exists():
        check({x.name for x in (work/"trials").iterdir() if x.is_dir() and (x/"begin.json").exists()}==expected,
              "unregistered attempt")
    seal=dict(plan=uid(plan),preflight=uid(pf),log=uid(states),attempts=len(expected))
    return plan,jobs,pf,log,seal

def load_references(data,plan):
    refs={}
    for panel in panels(plan["scope"]):
        marks=read(data/"references"/(panel+".json"))
        check_keys(panel,marks)
        refs.update(marks)
    return refs

def unique_answers(jobs,log):
    out={}
    for h,t in jobs.items():
        s=log[h]
        if s["stop"]!="answer":continue
        k=t["id"],s["output"]
        check(out.setdefault(k,s["answer"])==s["answer"],"coupled response changed")
    return out

def make(work,refs,answers,role):
    key=work/"permutations.bin"
    if not key.exists():write(key,secrets.token_bytes(32))
    secret=key.read_bytes()
    check(len(secret)==32,"permutation key")
    def tag(*parts):
        return hmac.new(secret,compact([role,*parts]).encode(),hashlib.sha256).hexdigest()
    group=defaultdict(list)
    for (k,h),text in answers.items():group[k].append((h,text))
    links={}
    cases=[]
    for k in sorted(group,key=lambda k:tag("question",k)):
        br,q,key=refs[k]
        serial=tag("group",k)[:24]
        opts=[]
        for h,text in sorted(group[k],key=lambda t:tag("option",k,t[0])):
            code=tag("slot",k,h)[:28]
            links[code]=[k,h,serial]
            opts.append(dict(id=code,body=text))
        cases.append(dict(id=serial,branch=br,question=q,reference=key,answers=opts))
    check(len(links)==len(answers),"anonymous ID collision")
    if not links:return {}
    form=dict(cases=cases,guides=read(HERE/"rubric.json"))
    token=uid(form)
    form["form"]=token
    v=compact(form).replace("&",r"\u0026").replace("<",r"\u003c").replace(">",r"\u003e")
    template=(HERE/"desk.html").read_text(encoding="utf-8")
    check(template.count("%%PAYLOAD%%")==1,"form template")
    save(work/"keys"/(role+".json"),dict(form=token,links=links))
    write(work/role/"review.html",template.replace("%%PAYLOAD%%",v))
    save(work/role/"questions.json",form)
    print(role,len(cases),"masked questions",len(links),"distinct answers. Local only.")
    return links

def mask(work,data,incomplete=False):
    with lock(work):
        plan,jobs,pf,log,seal=receipt(work,data)
        check(seal["attempts"]>0,"no attempts")
        check(seal["attempts"]==len(jobs) or incomplete,"finish pending jobs or explicitly close with --incomplete")
        refs=load_references(data,plan)
        unique=unique_answers(jobs,log)
        save(work/"closed.json",seal)
        for role in ROLES[:2]:make(work,refs,unique,role)
        if not unique:print("No returned answers. Export the operational failure report with --counts-only.")

def valid_who(who):
    # Public alias, or model identifier plus checkpoint revision. No prose or account paths.
    check(isinstance(who,str) and re.fullmatch(
        r"(?:human:[a-zA-Z0-9][a-zA-Z0-9_.-]{1,39}|model:[a-zA-Z0-9][a-zA-Z0-9_.-]{0,80}/[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}@[0-9a-f]{40})",who),
          "use human:alias or model:org/name@40lowercasehex")
    return who

def ratings(work,role,path,who,answers):
    key=read(work/"keys"/(role+".json"))
    form=read(work/role/"questions.json")
    token=form.pop("form")
    check(uid(form)==token==key["form"],"form changed")
    by=key["links"]
    shown={a["id"]:(t["id"],a["body"]) for t in form["cases"] for a in t["answers"]}
    check(set(shown)==set(by) and len(answers)==len(by),"form membership")
    rec=read(path)
    check(set(rec)=={"form","grades","flags"} and rec["form"]==token,"ratings form mismatch")
    g=rec["grades"];flags=rec["flags"]
    check(isinstance(g,dict) and set(g)==set(by) and set(g.values())<={"+","-","?"},"all answers need one mark")
    check(type(flags)==list and len(set(flags))==len(flags) and set(flags)<={v[2] for v in by.values()},"concern flags")
    values={}
    for a,(k,h,serial) in by.items():
        check((k,h) in answers and shown[a]==(serial,answers[k,h]) and (k,h) not in values,"altered candidate group")
        values[k,h]=(g[a],int(serial in flags))
    check(set(values)==set(answers),"coupling")
    return values,dict(by=valid_who(who),ratings=uid(rec),form=token)

def audit(work,data,files,persons,action,out=None,counts_only=False):
    with lock(work):
        plan,jobs,pf,log,seal=receipt(work,data)
        check(seal==read(work/"closed.json"),"closed ledger changed")
        refs=load_references(data,plan)
        answers=unique_answers(jobs,log)
        grades={};who={}
        if counts_only:
            check(action=="export" and not any(files.values()) and not any(persons.values()),"choose counts only or grading")
        else:
            check(answers and all(files[x] and persons[x] for x in ROLES[:2]),"two independent readings required")
            check(persons["first"]!=persons["second"],"declare two different readers")
            for role in ROLES[:2]:
                make(work,refs,answers,role)
                grades[role],who[role]=ratings(work,role,files[role],persons[role],answers)
            ties={k:text for k,text in answers.items() if grades["first"][k][0]=="?" or grades["first"][k][0]!=grades["second"][k][0]}
            if action=="resolve":
                check(not files.get("third") and not persons.get("third"),"prepare third reading first")
                save(work/"readings.json",who)
                make(work,refs,ties,"third")
                if not ties:print("No disagreements. Export with the two recorded readings.")
                return
            check(read(work/"readings.json")==who,"first readings changed")
            if ties:
                check(files["third"] and persons["third"],"third decision required")
                check(persons["third"] not in (persons["first"],persons["second"]),"identify a distinct adjudicator")
                make(work,refs,ties,"third")
                grades["third"],who["third"]=ratings(work,"third",files["third"],persons["third"],ties)
                check(all(z[0] in ('+','-') for z in grades['third'].values()),"adjudicator must choose a sign")
            else:
                check(not files["third"] and not persons["third"],"unnecessary third marks")
        records=[]
        for h,t in jobs.items():
            state=log[h]
            z={**t,**pf["rows"][h]}
            z.update({k:state[k] for k in ("stop","generated","ms","output")})
            for role in ROLES:
                v=(t["id"],state["output"])
                z[role],z["flag_"+role]=grades.get(role,{}).get(v,("",0))
            records.append(z)
        lines=rowbytes(records)
        receipt_obj=dict(**seal,reviewers=who,ledger=digest(lines),mode="technical" if counts_only else "graded")
        from verify import validate_records
        validate_records(plan,receipt_obj,lines.encode())
        check(out and out.resolve()!=work.resolve() and work.resolve() not in out.resolve().parents and
              data.resolve() not in out.resolve().parents,"new export folder outside the private work and data")
        fresh(out)
        save(out/"plan.json",plan)
        save(out/"receipt.json",receipt_obj)
        write(out/"ledger.csv",lines)
        print("Recheck this three-file export before sharing. All other files remain local.")

def main():
    require_debug()
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=("mask","resolve","export"))
    for name in ("work","data"):cli.add_argument("--"+name,type=Path,required=True)
    for role in ROLES:
        cli.add_argument("--"+role,type=Path)
        cli.add_argument("--by-"+role)
    cli.add_argument("--out",type=Path)
    cli.add_argument("--counts-only",action="store_true")
    cli.add_argument("--incomplete",action="store_true")
    a=cli.parse_args()
    if a.action=="mask":mask(a.work,a.data,a.incomplete)
    else:audit(a.work,a.data,{s:getattr(a,s) for s in ROLES},{s:getattr(a,"by_"+s) for s in ROLES},
               a.action,a.out,a.counts_only)

if __name__=="__main__":main()
