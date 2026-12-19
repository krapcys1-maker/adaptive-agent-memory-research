"""Immutable request identities, deterministic assignment and common local utilities."""
import csv, hashlib, io, json, os, re, sys, tempfile
from pathlib import Path
from collections import defaultdict, Counter

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
sys.path.insert(0,str(BASE))
sys.path.insert(0,str(HERE))
from prepare import check, digest, compact, SCHEMA, SYSTEM
from verify_source import LONG_SYSTEM

PINS={
    "request-map":"9eaf23509fef811374152a9cf3274c7f60f824553a1b564f09e763f5a58a0faa",
    "published-room-120":"61df67ad37eed5ce7759a6b2ce3da0bf7eb80e82118905109e9a96f6c1fba662",
    "published-day-target":"2f1b716e463d5fe5baa791852b7c3fc9a85299a70d420a5e3bad7a43a75f4476",
}
TAGS={"room":"published-room-120","day":"published-day-target"}
HEX=r"[0-9a-f]{64}"
NO_TEXT=digest("")
MAX_NEW=360
SEED=20261216
VER="memory-remains-reader-8k-v1"
SCOPES=("room","day","both")
def require_debug():
    if not __debug__ or sys.version_info<(3,11):
        raise SystemExit("Use Python 3.11+ without -O.")
def unique(pairs):
    x=dict(pairs)
    check(len(x)==len(pairs),"duplicate field")
    return x
def decode(b):
    def bad(s):raise ValueError("invalid number")
    return json.loads(b,object_pairs_hook=unique,parse_constant=bad)
def read(path):
    return decode(path.read_bytes())
def write(p,b):
    # Publish one flushed file without replacing an existing destination.
    b=b.encode() if isinstance(b,str) else b
    p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists():
        check(p.read_bytes()==b,"different existing file "+p.name)
        return
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as t:
        temp=Path(t.name)
        t.write(b)
        t.flush()
        os.fsync(t.fileno())
    try:
        if os.name=="nt":os.rename(temp,p)
        else:os.link(temp,p)
    finally:
        temp.unlink(missing_ok=True)
    check(p.read_bytes()==b,"write error")
def save(path,obj):
    write(path,compact(obj)+"\n")
def fresh(p):
    check(not p.exists(),"use a new directory")
    p.mkdir(parents=True)
def table(b):
    return list(csv.DictReader(io.StringIO(b.decode("utf-8-sig"),newline="")))
def load(name):
    b=(BASE/"observations"/(name+".csv")).read_bytes()
    check(digest(b)==PINS[name],"unrecognized observation file "+name)
    return table(b)
def panels(scope):
    check(scope in SCOPES,"unknown panel")
    return tuple(TAGS) if scope=="both" else (scope,)
def blocks(s):
    if s=="all":return list(range(1,11))
    check(re.fullmatch(r"(?:[1-9]|10)(?:,(?:[1-9]|10))*",s),"blocks must be all or 1 to 10")
    b=list(map(int,s.split(",")))
    check(b==sorted(set(b)),"sort block numbers with no repeats")
    return b
def assign(items,special):
    # One initial item per conversation per block, plus two extra in each block.
    by=defaultdict(list)
    for k in items["room"]:
        by[k.split("_q")[0]].append(k)
    check(len(by)==10 and {len(v) for v in by.values()}=={12},"room size")
    block={}
    h=lambda k:digest(VER+"|item|"+k)
    for i,conv in enumerate(sorted(by)):
        for j,k in enumerate(sorted(by[conv],key=h)):
            block[k]=1+(j+i)%10
    # Cycle through the time subset first, then all remaining day items.
    day=sorted(items["day"],key=lambda k:(k not in special,h(k)))
    for i,k in enumerate(day):block[k]=1+i%10
    check(len(day)==280 and len(special)==34 and len(block)==400,"day size")
    for pos in range(1,11):
        check(sum(block[k]==pos for k in items["room"])==12 and sum(block[k]==pos for k in day)==28,"block size")
        check(sum(block[k]==pos for k in special) in (3,4),"date balance")
    return block

def manifest(scope="both",parts=None):
    if parts is None:parts=blocks("all")
    names={p:{t["q"]:t["question_id"] for t in load(n)} for p,n in TAGS.items()}
    items={p:set(x.values()) for p,x in names.items()}
    check([len(names[p]) for p in TAGS]==[120,280],"target sizes")
    # Use assignment details only. Do not copy historic labels into a new job.
    pool=[x for x in load("request-map") if x["trial"]=="repair" and x["arm"] in ("H","D","B","U")]
    special={names[t["panel"]][t["q"]] for t in pool if t["arm"]=="U"}
    slot=assign(items,special)
    jobs={}
    seen=set()
    for t in pool:
        p,q,a,h=t["panel"],t["q"],t["arm"],t["sha256"]
        k=names[p][q]
        b=slot[k]
        check((k,a) not in seen and h not in jobs and re.fullmatch(HEX,h),"duplicate or invalid packet")
        check(0<int(t["tokens"])<=8000 and (a!="U" or p=="day"),"bad memory count or U")
        seen.add((k,a))
        jobs[h]=dict(panel=p,q=int(q),block=b,id=k,arm=a,tokens=int(t["tokens"]),request=h)
    check(len(jobs)==1234 and all((k,a) in seen for k in slot for a in "HDB"),"missing cells")
    return {h:jobs[h] for h in sorted(jobs,key=lambda h:digest(VER+"|send|"+h))
            if jobs[h]["panel"] in panels(scope) and jobs[h]["block"] in parts}

def check_packet(obj,rec):
    check(digest(compact(obj))==rec['request'],"input hash mismatch")
    check(set(obj)=={"user","system","schema","max_tokens"} and obj["schema"]==SCHEMA and
          obj["max_tokens"]==MAX_NEW and obj["system"]==(SYSTEM if rec["panel"]=="room" else LONG_SYSTEM),
          "wrapper changed")
def inputs(folder,queue):
    db={}
    for h,t in queue.items():
        p=folder/"inputs"/(h+".json")
        x=read(p)
        check_packet(x,t)
        db[h]=x
    return db
def pinned_file(p,key):
    check(digest(p.read_bytes())==key,"hash mismatch at "+p.name)
def code_id():
    local=("lab.py","build.py","reader.py","service.py","review.py","verify.py","desk.html","rubric.json")
    common=("prepare.py","verify_source.py","spans.py","loss_audit.py")
    hashes={str(f.relative_to(BASE).as_posix()):digest(f.read_bytes().replace(b"\r\n",b"\n"))
            for f in [*(HERE/n for n in local),*(BASE/n for n in common)]}
    return digest(compact(dict(files=hashes,inputs=PINS,version=VER)))
