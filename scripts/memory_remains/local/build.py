"""Reconstruct the native 8k displays. No model, original answers or model credentials needed."""
import argparse, sys
from pathlib import Path
from lab import check,manifest,panels,compact,read,save,write,digest,require_debug,check_packet,inputs
import verify_source as vs
from prepare import PINS as LOC, pinned

KEYS={"room":"f0fbc4c54dbb5813fc8ccda2fb0e3a770f37d76b873667498e92aaf6256550f6",
      "day":"d08ad33ed35bf8e139ac1780f868c67044a383ad66fda47f4211b69aba1bcc0f"}
def check_keys(panel,refs):
    check(digest(compact(refs))==KEYS[panel],"reference mismatch")
def references(source,panel,keys):
    raw=pinned(source,LOC["source"] if panel=="room" else vs.SOURCE)
    refs={}
    if panel=="room":
        for row in raw:
            for i,v in enumerate(row["qa"]):
                k=row["sample_id"]+"_q"+str(i)
                if k in keys:refs[k]=["L",v["question"],str(v["answer"]).strip()]
    else:
        branches={'temporal-reasoning':'T','knowledge-update':'U','multi-session':'F','single-session-user':'F',
                'single-session-assistant':'F','single-session-preference':'P'}
        for v in raw:
            k=v["question_id"]
            if k in keys:refs[k]=["A" if k.endswith("_abs") else branches[v["question_type"]],v["question"],str(v["answer"])]
    check_keys(panel,refs)
    return refs

def rebuild(amb,source,panel,out):
    import tiktoken
    from importlib.metadata import version
    check(version("tiktoken")=="0.7.0","use tiktoken 0.7.0 in the CPU build environment")
    enc=tiktoken.get_encoding("o200k_base")
    nt=lambda s:len(enc.encode_ordinary(s))
    room=panel=="room"
    jobs=manifest(panel)
    keys={v["id"] for v in jobs.values()}
    queue={(v["id"],v["arm"]):v for v in jobs.values()}
    write(out/".gitignore","*\n")
    refs=references(source,panel,keys)
    save(out/"references"/(panel+".json"),refs)
    archives={}
    for arm in "HD":
        rel,sha=vs.FILES[panel,arm]
        raw=pinned(amb/"outputs"/rel,sha)["results"]
        data={x["query_id"]:x for x in raw}
        check(len(data)==len(raw)==(1540 if room else 500),"archive size")
        archives[arm]={k:data[k]["context"] for k in keys}
        del data,raw
    count=0
    for k,clock,rows,question,_ in vs.cases(source,room,keys):
        check(question==refs[k][1],"question mismatch")
        _,short,*_=vs.full_and_short(room,rows,question,archives["H"][k],archives["D"][k],nt)
        for arm in ("HDBU" if (k,"U") in queue else "HDB"):
            t=queue.pop((k,arm))
            body=short[arm]
            obj=vs.render(room,clock,question,body)
            check_packet(obj,t)
            check(t["tokens"]==nt(body),"o200k token mismatch")
            save(out/"inputs"/(t["request"]+".json"),obj)
            count+=1
    check(not queue and len(jobs)==count,"input coverage")
    inputs(out,jobs)
    print(panel,len(keys),"questions",count,"matching 8k inputs",flush=True)

if __name__=="__main__":
    require_debug()
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ("amb","locomo","longmem","out"):
        cli.add_argument("--"+name,type=Path,required=name in ("amb","out"))
    a=cli.parse_args()
    check(a.locomo or a.longmem,"supply at least one source")
    for p,path in [("room",a.locomo),("day",a.longmem)]:
        if path:rebuild(a.amb,path,p,a.out)
