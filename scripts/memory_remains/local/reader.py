"""Register, preflight and resume a fixed 8k panel. Only 'run' can request generations."""
import argparse, contextlib, datetime as dt, hashlib, os, re, shlex, sys, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from importlib.metadata import version
from lab import (check, digest, compact, read, save, write, fresh, manifest, inputs, require_debug,
                 blocks, code_id, SCOPES, HEX, SEED, MAX_NEW, VER, NO_TEXT)
from service import LocalServer, Transformers, output

FAIL={"length","empty","format","reasoning","error","interrupted","unattempted"}
STATUS=FAIL|{"answer"}
PACKAGES=("python","transformers","torch","tokenizers","safetensors")
def stamp():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds")
def uid(plan):
    return digest(compact(plan))
def safe_number(v,lo,hi):
    return type(v)==int and lo<=v<=hi
def settings(plan):
    if plan["backend"]=="transformers":
        return dict(precision="bfloat16",beams=1,sample=False,thinking=False,workers=1)
    return dict(host="127.0.0.1",served_model_name=plan["model"],dtype="bfloat16",
                tensor_parallel_size=plan["tp"],max_model_len=plan["window"],load_format="safetensors",
                generation_config="vllm",gpu_memory_utilization=0.85,seed=SEED,
                language_model_only=True,default_chat_template_kwargs=compact({"enable_thinking":False}))
def flags(plan):
    out=[]
    for field,v in settings(plan).items():
        out.append("--"+field.replace("_","-"))
        if v is not True:out.append(str(v))
    return out
def validate(p):
    require_debug()
    fields="protocol scope blocks model revision weights tokenizer backend engine device tp window workers version packages server tasks manifest representation".split()
    check(set(p)==set(fields) and p["protocol"]==VER and p["version"]==code_id(),"plan schema or code changed")
    check(p["scope"] in SCOPES and p["backend"] in ("vllm","transformers"),"backend or scope")
    check(type(p["blocks"])==list and all(type(x)==int for x in p["blocks"]) and
          blocks(",".join(map(str,p["blocks"])))==p["blocks"],"block list")
    check(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,80}/[a-zA-Z0-9][a-zA-Z0-9._-]{0,100}",p["model"])
          and re.fullmatch(r"[0-9a-f]{40}",p["revision"]),"use a public model ID and a full revision")
    check(all(re.fullmatch(HEX,p[k]) for k in ("weights","tokenizer","manifest")),"fingerprints")
    check(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._()-]{1,89}",p["device"]),"public device class")
    check(safe_number(p["window"],8192,262144) and safe_number(p["tp"],1,16) and safe_number(p["workers"],1,32),"window, TP or concurrency")
    check(compact(p["server"])==compact(settings(p)),"server or decoding options changed")
    check(set(p["packages"])==set(PACKAGES),"local version fields")
    check(all(re.fullmatch(r"[0-9][a-zA-Z0-9._+-]{0,69}",x) for x in [p["engine"],*p["packages"].values()]),"version number")
    cfg="schema" if p["backend"]=="vllm" else "raw"
    check(p["representation"]==cfg,"output representation differs")
    if p["backend"]=="transformers":
        check(p["workers"]==p["tp"]==1 and p["engine"]==p["packages"]["transformers"],"fallback is a single local device")
    queue=manifest(p["scope"],p["blocks"])
    check(p["manifest"]==digest(compact(queue)) and type(p["tasks"])==int and p["tasks"]==len(queue),"changed task allocation")
    return queue

def versions():
    return {k:sys.version.split()[0] if k=="python" else version(k) for k in PACKAGES}

def fingerprint(model):
    check(model.is_dir(),"local snapshot required")
    files={}
    for path in sorted(model.rglob("*")):
        rel=path.relative_to(model)
        if ".cache" in rel.parts or not path.is_file():continue
        if path.suffix.lower() not in {".json",".jinja",".txt",".model",".tiktoken",".safetensors",".vocab",".bpe"}:
            continue
        with path.open("rb") as f:files[rel.as_posix()]=hashlib.file_digest(f,"sha256").hexdigest()
    weights={k:v for k,v in files.items() if k.endswith(".safetensors")}
    tokenizer={k:v for k,v in files.items() if k not in weights}
    check(weights and any(k.startswith("tokenizer") for k in tokenizer) and "config.json" in tokenizer,
          "local safetensors, config and tokenizer required")
    return digest(compact(weights)),digest(compact(tokenizer))
def plan(args):
    nums=blocks(args.blocks)
    jobs=manifest(args.scope,nums)
    inputs(args.data,jobs)
    weights,tokenizer=fingerprint(args.model_dir)
    v=versions()
    api=args.backend=="vllm"
    p=dict(protocol=VER,scope=args.scope,blocks=nums,model=args.name,revision=args.revision,device=args.device,
        weights=weights,tokenizer=tokenizer,packages=v,backend=args.backend,engine=args.engine if api else v["transformers"],
        tp=args.tp,window=args.window,workers=args.workers if args.workers is not None else (4 if api else 1),
        tasks=len(jobs),manifest=digest(compact(jobs)),version=code_id(),representation="schema" if api else "raw")
    p["server"]=settings(p)
    validate(p)
    fresh(args.work)
    write(args.work/".gitignore","*\n")
    save(args.work/"plan.json",p)
    print("Plan SHA-256",uid(p),"\nJobs",len(jobs),"\nBlocks",nums)
    if api:
        print("Linux server command, run only on your own approved hardware")
        print(shlex.join(["vllm","serve",str(args.model_dir.resolve()),"--port",str(args.port),*flags(p)]))
    return p

@contextlib.contextmanager
def lock(work):
    # The OS releases a process lock on exit, including a killed run.
    with (work/"runner.lock").open("a+b") as f:
        if os.name=="nt":
            import msvcrt
            if f.seek(0,2)==0:f.write(b"x");f.flush()
            f.seek(0)
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield

def preflight(work,plan,jobs,db,server):
    server.ready()
    phase=work/"preflight.json"
    receipts={}
    order=list(jobs)
    with ThreadPoolExecutor(max_workers=plan["workers"]) as pool:
        for i,r in enumerate(pool.map(server.tokenize,(db[h] for h in order))):
            h=order[i]
            check(set(r)=={"native","prompt_ids"} and re.fullmatch(HEX,r["prompt_ids"]) and
                  safe_number(r["native"],1,plan["window"]-MAX_NEW),
                  "input too long or malformed. No truncation. No inference. Recheck the window.")
            receipts[h]=r
    save(phase,dict(plan=uid(plan),rows=receipts))
    print("Preflight passed",len(receipts),"max native input",max(r["native"] for r in receipts.values()),
          "plus",MAX_NEW,"completion slots. No truncation.",flush=True)
    return receipts

def validate_state(obj,native):
    status=obj["stop"];m=obj["generated"];ms=obj["ms"]
    check(status in STATUS and safe_number(m,0,MAX_NEW) and safe_number(ms,0,86400000),"counts or status")
    check(re.fullmatch(HEX,obj["output"]) and (status=="answer")== (obj["output"]!=NO_TEXT),"unexpected answer hash")
    if status=="answer":check(m>=1 and native>=1,"missing output accounting")
    if status=="length":check(m==MAX_NEW,"invalid length stop")
    if status in ("interrupted","unattempted","error"):check(m==0,"generated tokens on missing item")
    if status in ("interrupted","unattempted"):check(ms==0,"elapsed time on absent end event")
    if status in ("format","reasoning"):check(m>0,"empty malformed output")

def history(work,plan,jobs,receipts):
    result={}
    prefix=True
    for h in jobs:
        path=work/"trials"/h
        start=path/"begin.json";end=path/"end.json"
        if not start.exists():
            check(not end.exists(),"response without launch")
            prefix=False
            state=output("",0,"unattempted","")
            state.update(ms=0)
        else:
            check(prefix,"order gap in submitted requests")
            begin=read(start)
            check(begin["request"]==h and begin["plan"]==uid(plan) and begin["native"]==receipts[h],"launch drift")
            if end.exists():
                state=read(end)
                check(state["begin"]==uid(begin) and state["stop"] not in ("interrupted","unattempted"),"wrong attempt")
                check(state["output"]==digest(state["answer"]) and isinstance(state["raw"],str),"decoded output changed")
                if state["stop"]!="error":
                    from service import interpret
                    if state["stop"]=="reasoning":
                        check(state["answer"]=="" and state["raw"],"reasoning flag")
                    else:
                        decoded=interpret(state["raw"],state["generated"],"length" if state["stop"]=="length" else "stop",plan["backend"]=="vllm")
                        check(all(v==state[k] for k,v in decoded.items()),"changed answer or status")
            else:
                state=output("",0,"interrupted","")
                state.update(ms=0)
        validate_state(state,receipts[h]["native"])
        result[h]=state
    return result

def process(work,plan,jobs,db,server,receipts,max_batches=None):
    check(not (work/"closed.json").exists(),"series already sealed")
    log=history(work,plan,jobs,receipts)
    todo=[h for h,r in log.items() if r["stop"]=="unattempted"]
    if not todo:
        print("No unattempted requests.")
        return log
    server.ready()
    if hasattr(server,"start"):server.start()
    def one(h,begin):
        ts=time.perf_counter()
        try:
            r=server.answer(db[h],receipts[h])
        except Exception as exc:
            r=output("",0,"error","")
            r["failure"]=type(exc).__name__
            # Keep diagnostics in the private event only. Avoid copying any message into the public export.
            r["diagnostic"]=str(exc)[:320]
        r.update(ms=round(1000*(time.perf_counter()-ts)),begin=uid(begin),utc=stamp())
        save(work/"trials"/h/"end.json",r)
        validate_state(r,receipts[h]["native"])
        return r["stop"]
    size=plan["workers"]
    with ThreadPoolExecutor(max_workers=size) as pool:
        for j in range(0,len(todo),size):
            if max_batches is not None and j//size>=max_batches:break
            futures=[]
            for h in todo[j:j+size]:
                begin=dict(request=h,plan=uid(plan),native=receipts[h],utc=stamp())
                save(work/"trials"/h/"begin.json",begin)
                futures.append(pool.submit(one,h,begin))
            statuses=[f.result() for f in as_completed(futures)]
            print(len(jobs)-len(todo)+j+len(futures),"/",len(jobs),"requests in ledger",
                  "technical losses",sum(s!="answer" for s in statuses),"in last batch",flush=True)
            if "error" in statuses or "reasoning" in statuses:
                print("Check local server. Attempts are final. Resume dispatches unattempted jobs only.")
                break
    return history(work,plan,jobs,receipts)

def run(args):
    with lock(args.work):
        p=read(args.work/"plan.json")
        jobs=validate(p)
        check(args.registered_sha==uid(p),"provide the exact, pre-declared plan SHA-256")
        check(not (args.work/"closed.json").exists(),"series already sealed")
        check(p["packages"]==versions(),"package drift")
        check((p["weights"],p["tokenizer"])==fingerprint(args.model_dir),"snapshot changed")
        db=inputs(args.data,jobs)
        server=LocalServer(p,args.port) if p["backend"]=="vllm" else Transformers(p,args.model_dir)
        receipts=preflight(args.work,p,jobs,db,server)
        if args.action=="run":
            batch=process(args.work,p,jobs,db,server,receipts)
            print("Counts by operational status")
            from collections import Counter
            print(dict(Counter(s["stop"] for s in batch.values())))
def main():
    require_debug()
    cli=argparse.ArgumentParser(description=__doc__)
    sub=cli.add_subparsers(dest="action",required=True)
    for action in ("plan","check","run"):
        p=sub.add_parser(action)
        for key in ("data","model-dir","work"):p.add_argument("--"+key,type=Path,required=True)
        p.add_argument("--port",type=int,default=8001)
        if action=="plan":
            p.add_argument("--backend",choices=("vllm","transformers"),default="vllm")
            for key in ("name","revision","device"):p.add_argument("--"+key,required=True)
            p.add_argument("--scope",choices=SCOPES,default="both")
            p.add_argument("--engine",default="0.33.0",help="exact vLLM version")
            p.add_argument("--blocks",default="all")
            p.add_argument("--tp",type=int,default=1)
            p.add_argument("--workers",type=int)
            p.add_argument("--window",type=int,default=16384)
        else:
            p.add_argument("--registered-sha",required=True)
    args=cli.parse_args()
    check(1024<=args.port<=65535,"port")
    if args.action=="plan":plan(args)
    else:run(args)

if __name__=="__main__":main()
