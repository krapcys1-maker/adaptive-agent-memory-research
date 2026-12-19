"""CPU contract tests with invented responses in a temporary directory. Never loads a model or opens a socket."""
import argparse, csv, io, json, os, sys, tempfile, contextlib, copy, shutil
from pathlib import Path
from unittest.mock import patch
from collections import Counter
import lab
from lab import check,compact,digest,read,save,write,manifest,inputs,code_id,blocks,MAX_NEW,NO_TEXT,require_debug
import reader,review,verify,service,build

def reject(f):
    try:f()
    except (ValueError,TypeError,RuntimeError,FileNotFoundError,KeyError,AttributeError,OSError):return
    raise AssertionError("corruption accepted")

class StandIn(service.LocalServer):
    def __init__(self,p):
        super().__init__(p,8001)
        self.count=0
        self.fail=False
        self.trim=False
    def request(self,path,payload=None):
        if path=="/version":return {"version":self.plan["engine"]}
        if path=="/v1/models":return {"data":[{"id":self.plan["model"],"max_model_len":self.plan["window"]}]}
        x=payload
        check(x["chat_template_kwargs"]=={"enable_thinking":False} and x["add_special_tokens"] is False
              and x["add_generation_prompt"] is True and [k["role"] for k in x["messages"]]==["system","user"],"wire")
        # No model. Fake token IDs depend on both actual strings.
        vals=list(bytes.fromhex(digest(compact(x["messages"]))))
        if path=="/tokenize":return dict(tokens=vals,count=len(vals),max_model_len=self.plan["window"])
        check(path=="/v1/chat/completions" and x["n"]==1 and x["temperature"]==0 and
              x["max_completion_tokens"]==MAX_NEW and x["response_format"]["json_schema"]["schema"]==lab.SCHEMA and
              x["return_token_ids"] and not x["stream"],"decoding contract")
        self.count+=1
        if self.fail:raise TimeoutError("synthetic transport loss")
        msg=dict(role="assistant",content=compact(dict(answer="synthetic-"+str(vals[0]%3))))
        choice=dict(finish_reason="stop",index=0,message=msg,token_ids=[7,8,9])
        return dict(model=self.plan["model"],choices=[choice],usage=dict(prompt_tokens=len(vals),completion_tokens=3,total_tokens=35),
                    prompt_token_ids=vals[1:] if self.trim else vals)

def rating(work,role,path):
    x=read(work/role/"questions.json")
    key=read(work/"keys"/(role+".json"))
    check(x["form"]==key["form"],"form")
    grades={};flags=[]
    for i,c in enumerate(x["cases"]):
        if i%11==0:flags.append(c["id"])
        for j,a in enumerate(c["answers"]):
            check(set(a)=={"id","body"} and a["body"].startswith("synthetic-"),"unexpected material")
            grades[a["id"]]=("?" if role=="second" and i%9==0 else "+" if j==0 else "-")
    save(path,dict(form=x["form"],grades=grades,flags=flags))

def dummy(folder,jobs):
    # The optional-free test path checks wire parsing and validates the real locked layout.
    return {h:dict(system="synthetic test",user=h,schema=lab.SCHEMA,max_tokens=MAX_NEW) for h in jobs}
def fake_keys(folder,plan):
    return {x['id']:["L","fictional question","fictional reference"] for x in reader.validate(plan).values()}

def setup(tmp,scope,idx):
    jobs=manifest(scope,idx)
    p=dict(protocol=lab.VER,version=code_id(),backend="vllm",engine="0.33.0",representation="schema",device="CPU fixture",tp=1,workers=4,
        window=16384,weights="0"*64,tokenizer="1"*64,packages={k:"1" for k in reader.PACKAGES},
        blocks=idx,model="synthetic/fixture",revision="0"*40,scope=scope,manifest=digest(compact(jobs)),tasks=len(jobs))
    p["server"]=reader.settings(p)
    check(jobs==reader.validate(p),"jobs")
    save(tmp/"plan.json",p)
    return p,jobs
def verify_malformed(plan,receipt,lines):
    def attempt(z):
        raw=review.rowbytes(z).encode()
        verify.validate_records(plan,{**receipt,"ledger":digest(raw)},raw)
    for k,v in (("id","unknown"),("arm","Z"),("request","a"*64),("native","99999"),("prompt_ids","a"*64),
                ("tokens","8001"),("first",""),("third","!"),("flag_second","9"),("output",NO_TEXT),
                ("stop","error"),("generated","0"),("generated","361"),("ms","-1")):
        reject(lambda:attempt([{**lines[0],k:v}]+lines[1:]))
    reject(lambda:attempt(lines[1:]))
    reject(lambda:attempt(lines[::-1]))
    reject(lambda:attempt(lines+[lines[-1]]))
    seen={}
    for i,t in enumerate(lines):
        key=t["id"],t["output"]
        if key in seen:
            alt=copy.deepcopy(lines);m=alt[i]
            m["first"]=m["second"]="-" if m["first"]=="+" else "+"
            m["third"]=""
            m["flag_third"]="0"
            reject(lambda:attempt(alt))
            break
        seen[key]=i
    else:raise AssertionError("identical-answer fixture missing")
    reject(lambda:reader.validate({**plan,"tasks":True}))
    reject(lambda:reader.validate({**plan,"version":"9"*64}))
    reject(lambda:reader.validate({**plan,"server":{}}))
    reject(lambda:reader.validate({**plan,"model":"user:secret"}))

def workflow(tmp,data,nums):
    work=tmp/"work"
    p,jobs=setup(work,"both",nums)
    db=lab.inputs(data,jobs)
    server=StandIn(p)
    with reader.lock(work):
        f=reader.preflight(work,p,jobs,db,server)
        check(server.count==0,"preflight tried inference")
        a=reader.process(work,p,jobs,db,server,f,max_batches=1)
        check(sum(v["stop"]=="answer" for v in a.values())==4,"one batch")
    reject(lambda:review.mask(work,data))
    with reader.lock(work):
        a=reader.process(work,p,jobs,db,server,f)
        reader.process(work,p,jobs,db,server,f)
    check(server.count==len(jobs) and all(t["stop"]=="answer" for t in a.values()),"resume duplicated an attempt")
    review.mask(work,data)
    reject(lambda:reader.process(work,p,jobs,db,server,f))
    files={r:tmp/(r+".json") for r in review.ROLES}
    people={r:"human:fixture"+r for r in review.ROLES}
    for r in review.ROLES[:2]:rating(work,r,files[r])
    pair={r:files[r] for r in review.ROLES[:2]}
    pair_roles={r:people[r] for r in review.ROLES[:2]}
    reject(lambda:review.audit(work,data,{"second":files["first"],"first":files["second"]},pair_roles,"resolve"))
    review.audit(work,data,pair,pair_roles,"resolve")
    rating(work,"third",files["third"])
    out=tmp/"return"
    reject(lambda:review.audit(work,data,files,{**people,"third":people["first"]},"export",out))
    review.audit(work,data,files,people,"export",out)
    computed=verify.verify([out])
    check(len(computed)==7,"paired tables")
    reject(lambda:verify.verify([out,out]))
    for k,u in computed.items():
        check(u["n"]==u["w"]+u["l"]+u["both"]+u["neither"] and u["net"]==u["left"]-u["right"],"table identity")
        check(("questions" in u)==(len(nums)==10),"partial interval")
    b=(out/"ledger.csv").read_bytes()
    check(b"synthetic-" not in b and b"fictional" not in b and b"content" not in b,"text in export")
    receipt=read(out/"receipt.json")
    verify_malformed(p,receipt,lab.table(b))
    receipt["reviewers"]["third"]["by"]=receipt["reviewers"]["second"]["by"]
    reject(lambda:verify.validate_records(p,receipt,b))
    return out,server.count

def interruption(tmp,data):
    p,jobs=setup(tmp,"room",[1])
    db=lab.inputs(data,jobs)
    server=StandIn(p)
    pf=reader.preflight(tmp,p,jobs,db,server)
    h=next(iter(jobs))
    start=dict(request=h,plan=reader.uid(p),native=pf[h],utc=reader.stamp())
    save(tmp/"trials"/h/"begin.json",start)
    server.fail=True
    result=reader.process(tmp,p,jobs,db,server,pf)
    check(result[h]["stop"]=="interrupted" and sum(v["stop"]=="error" for v in result.values())==4,"missing or timeout")
    server.fail=False
    result=reader.process(tmp,p,jobs,db,server,pf,max_batches=1)
    check(server.count==8 and sum(v["stop"]=="answer" for v in result.values())==4,"retry")
    review.mask(tmp,data,True)
    technical=tmp.parent/"operational"
    review.audit(tmp,data,{},{},"export",technical,True)
    check(verify.verify([technical])=={},"accuracy for ungraded was invented")
    reject(lambda:reader.process(tmp,p,jobs,db,server,pf))
    server.trim=True
    reject(lambda:server.answer(db[h],pf[h]))
    server.trim=False
    reject(lambda:service.LocalServer(p,45))
    reject(lambda:service.LocalServer(p,8001).request("https://example.invalid"))
    reject(lambda:review.valid_who("invalid name / private path"))
    reject(lambda:review.valid_who("model:x/y"))
    reject(lambda:lab.decode('{"x":0,"x":1}'))
    reject(lambda:blocks("1,1"))
    reject(lambda:blocks("6,2"))
    reject(lambda:blocks("11"))

def transport(tmp):
    # Exercise the real transport without binding a socket, starting a server or using a key.
    p,jobs=setup(tmp/"transport","room",[1])
    local=service.LocalServer(p,8001)
    with patch.object(service.http.client,"HTTPConnection") as constructor:
        conn=constructor.return_value
        reply=conn.getresponse.return_value
        reply.status=200
        reply.read.return_value=b'{"version":"0.33.0"}'
        check(local.request("/version")=={"version":"0.33.0"},"version")
        constructor.assert_called_once_with("127.0.0.1",8001,timeout=420)
        conn.request.assert_called_once_with("GET","/version",body=None,headers={"Content-Type":"application/json"})
        conn.close.assert_called_once()
        data={"sample":"local"}
        local.request("/tokenize",data)
        conn.request.assert_called_with("POST","/tokenize",body=compact(data).encode(),headers={"Content-Type":"application/json"})
        for code in (302,404,429,504):
            reply.status=code
            reject(lambda:local.request("/version"))
        reply.status=200
        reply.read.return_value=b'{"x":true,"x":false}'
        reject(lambda:local.request("/version"))
        check(conn.close.call_count==conn.request.call_count==7,"connection leak or retry")
    tracked=tmp/"snapshot"
    for name in ("config.json","tokenizer.json","model.safetensors"):
        write(tracked/name,b"fixture only")
    opt=argparse.Namespace(model_dir=tracked,work=tmp/"registration",data=tmp/"fake",name="example/reader",backend="vllm",
          scope="room",blocks="1",revision="d"*40,port=8001,tp=2,engine="0.33.0",device="CPU fixture",workers=1,window=16384)
    with patch.object(reader,"inputs",dummy),patch.object(reader,"versions",return_value=p["packages"]):
        new=reader.plan(opt)
        check(new["tasks"]==36 and new==read(opt.work/"plan.json"),"registration")
        args=reader.flags(new)
        check(args[:2]==["--host","127.0.0.1"] and "--language-model-only" in args and
              "--trust-remote-code" not in args and args[args.index("--load-format")+1]=="safetensors","server flags")
        opt.registered_sha="a"*64
        opt.action="check"
        reject(lambda:reader.run(opt))
        opt.registered_sha=reader.uid(new)
        with patch.object(reader,"LocalServer",side_effect=lambda p,port:StandIn(p)):
            reader.run(opt)
            check((opt.work/"preflight.json").exists() and not (opt.work/"trials").exists(),"check ran inference")
        before=reader.fingerprint(tracked)
        write(tracked/"extra.safetensors",b"weight drift")
        after=reader.fingerprint(tracked)
        check(before[0]!=after[0] and before[1]==after[1],"wrong digest family")
        reject(lambda:reader.run(opt))
        write(tracked/"chat_template.jinja",b"template change")
        check(after[1]!=reader.fingerprint(tracked)[1],"tokenizer drift")
        opt.work=tmp/"fallback"
        opt.tp=1
        opt.backend="transformers"
        fallback=reader.plan(opt)
        check(fallback["representation"]=="raw" and reader.validate(fallback)==jobs,"fallback registration")

def basic():
    check(verify.exact(((-1,1),(1,1)))==(-2,2,-2,2),"distribution")
    check(verify.exact(((0,280),))==(0,0,0,0),"zero")
    y=service.interpret
    check(y('{"answer":"ok"}',3,"stop",True)["answer"]=="ok","schema")
    for raw,n,why,expected in [("bad",2,"stop","format"),(" ",1,"stop","empty"),("x",360,"length","length"),
         ('{"answer":"a","answer":"b"}',2,"stop","format"),("<think>text",10,"stop","reasoning")]:
        check(y(raw,n,why,True)["stop"]==expected,"failure classification")
    reject(lambda:y("x",359,"length",True))
    reject(lambda:y("x",361,"stop",True))
    check(y("text",2,"stop",False)["answer"]=="text","fallback raw text")
    arms=[dict(id="a",arm="H",panel="day",stop="answer",output=digest("right"),first="+",second="+",third=""),
          dict(id="a",arm="D",panel="day",stop="error",output=NO_TEXT,first="",second="",third="")]
    x=verify.comparison(arms,"HD",False)
    check(x["w"]==1 and x["matched_w"]==0 and x["unresolved_bounds"]==[0,1],"lost response")
    arms[1].update(stop="answer",output=digest("right"),first="-",second="+",third="+")
    arms[0].update(first="-",second="+",third="+")
    check(verify.comparison(arms,"HD",False)["unresolved_bounds"]==[0,0],"tie coupling")
    for p in ("room","day"):
        cols=[set(manifest(p,[i])) for i in range(1,11)]
        check(set.union(*cols)==set(manifest(p)) and sum(map(len,cols))==len(manifest(p)),"parts")
    print("Schema, pairing, missingness, exact resampling, allocation and format tests passed.")

def main():
    require_debug()
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--data",type=Path,help="also exercise every actual prepared input")
    args=cli.parse_args()
    basic()
    with tempfile.TemporaryDirectory() as name,contextlib.ExitStack() as stack:
        root=Path(name)
        stack.enter_context(patch("socket.socket",side_effect=AssertionError("network not allowed")))
        if args.data:
            nums=blocks("all")
            data=args.data
            original=inputs(data,manifest())
            t=next(iter(manifest().values()))
            reject(lambda:lab.check_packet({**original[t["request"]],"user":"changed"},t))
            print("Checked all",len(original),"real inputs. Every generated response below is synthetic.")
        else:
            nums=[1]
            data=root/"inputs"
            stack.enter_context(patch.object(lab,"inputs",dummy))
            stack.enter_context(patch.object(review,"inputs",dummy))
            stack.enter_context(patch.object(review,"load_references",fake_keys))
        with contextlib.redirect_stdout(io.StringIO()):
            transport(root)
            out,n=workflow(root/"test",data,nums)
            interruption(root/"interrupted",data)
        print("PASS",n,"synthetic responses. Independent masks, adjudication, text-free export,",
              "interruption, resume, technical-only return, corruption and duplicate rejection.")
    print("Checked offline transport, error handling, registration and snapshot drift.")
    print("No model, GPU, external connection or paid request. No scientific outcomes from this test.")

if __name__=="__main__":main()
