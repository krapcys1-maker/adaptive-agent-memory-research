"""Independent re-tabulation of the full and corrected displays from question-level grades."""
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import product
from statistics import median
import re


def result(r):
    u,v,w = r["first"],r["second"],r["third"]
    assert u in ("+","-","?") and v in ("+","-","?") and r["missing"] in ("0","1")
    if int(r["missing"]):
        assert u==v=="?" and not w and not r["answer_sha256"]
        return 0
    assert re.fullmatch("[0-9a-f]{64}",r["answer_sha256"])
    if u==v!="?":
        assert not w
        return int(u=="+")
    assert w in ("+","-")
    return int(w=="+")


def possible(r,free=False):
    if free or r["first"]!=r["second"] or r["first"]=="?":
        return (0,1)
    return (result(r),)


def pair(by,ids,x,y,risk):
    wins=Counter()
    lower=upper=worst=lo2=hi2=0
    d=[]
    for q in ids:
        a,b=by[q,x],by[q,y]
        k,l=result(a),result(b)
        wins[k,l]+=1
        d.append(k-l)
        if a["slot"]==b["slot"]:
            assert k==l
            continue
        limits=[i-j for i,j in product(possible(a),possible(b))]
        lower+=min(limits)
        upper+=max(limits)
        worst+=int(min(limits)<0)
        lo2+=-1 if q in risk else min(limits)
        hi2+=1 if q in risk else max(limits)
    t=[wins[k] for k in ((1,1),(1,0),(0,1),(0,0))]
    assert sum(t)==len(ids) and t[1]-t[2]==sum(d)
    assert lo2<=lower<=sum(d)<=upper<=hi2
    return t+[sum(d),lower,upper,worst,lo2,hi2],d


def ci(vec):
    # Optional. Draw the same question positions for each pair per subset.
    import numpy as np
    y=np.asarray(vec,dtype=np.int32)
    rng=np.random.Generator(np.random.PCG64(20261216))
    samples=[]
    for i in range(0,100000,1000):
        pos=rng.integers(0,len(vec),size=(1000,len(vec)),dtype=np.int64)
        samples.extend(y[pos].sum(axis=1).tolist())
    # exact empirical inverse CDF at 2.5%,97.5%,0.625%,99.375%
    samples.sort()
    return [samples[j-1] for j in (2500,97500,625,99375)]


def schedule(read,panel):
    room=panel=="room"
    tag="room-120" if room else "day-target"
    row=read("published-"+tag)
    ids={r["q"]:r["question_id"] for r in row}
    assert len(set(ids.values()))==len(row)==len(ids)==(120 if room else 280)
    extra={r["q"]:r for r in read(tag) if r["reader"]=="A" and r["arm"]=="N"}
    assert set(extra)==set(ids)
    m=[r for r in read("request-map") if r["panel"]==panel]
    sig={(t["trial"],t["q"],t["arm"]):t for t in m}
    assert len(m)==len(sig)==(760 if room else 1754)
    check_draw=sorted(ids,key=lambda i:sha256(("native8k-20261216|J|"+panel+"|"+ids[i]).encode()).hexdigest())[:40]
    special={i for i in extra if extra[i]["group"]=="multiday"}
    assert len(special)==(0 if room else 34)
    for trial,arms in [("long","HDC"),("repair","HDB")]:
        expected={(q,a) for q in ids for a in arms}
        if trial=="repair":
            expected|={(q,"J") for q in check_draw}|{(q,"U") for q in special}
        assert {(q,a) for s,q,a in sig if s==trial}==expected
        assert len({sig[trial,q,a]["sha256"] for q,a in expected})==len(expected)
        for q,a in expected:
            assert re.fullmatch("[0-9a-f]{64}",sig[trial,q,a]["sha256"])
            z=int(sig[trial,q,a]["tokens"])
            assert 0<z and (trial=="long" or z<=8000)
            if trial=="long" and not room and a=="C":
                assert 0<=int(sig[trial,q,"H"]["tokens"])-z<=14
            if a=="U":
                assert z==int(sig[trial,q,"D"]["tokens"])
    return ids,extra,sig


def run(read,panel,trial,intervals=False):
    ids,extra,req=schedule(read,panel)
    room=panel=="room"
    order=sorted(ids,key=ids.get)
    risk={q for q,x in extra.items() if x["risk"]=="1"}
    assert len(risk)==(39 if room else 26)
    rows=read(trial+"-"+panel)
    roster={(q,p,a) for s,q,a in req if s==trial for p in "AO"}
    cells={(r["q"],r["reader"],r["arm"]):r for r in rows}
    assert len(cells)==len(rows) and set(cells)==roster
    slots={}
    hashes={}
    for r in rows:
        k=(r["q"],r["slot"])
        sig=(r["first"],r["second"],r["third"],r["answer_sha256"],r["missing"],result(r))
        assert slots.setdefault(k,sig)==sig
        if not int(r["missing"]):
            assert r["slot"].isdigit() and int(r["slot"])>0
            assert hashes.setdefault((r["q"],r["answer_sha256"]),k)==k
        else:
            assert r["slot"]=="lost-"+r["reader"]+r["arm"]
    print("\n",trial,panel,"questions",len(ids),"rows",len(rows),"agreed",sum(len(possible(r))==1 for r in rows),
          "distinct answers",len(hashes),"arbitrated",sum(bool(t[2]) for t in slots.values()),"missing",sum(int(r["missing"]) for r in rows))
    print("A = Haiku 5.5, O = GPT-6 Luna. H = Hindsight, D = dated hybrid.")
    for (q,p,a),r in cells.items():
        if int(r["missing"]):
            print("Missing response",ids[q],"reader",p,"arm",a,"counted as zero, either sign allowed in bounds")
    if room:
        names={"1":"multi-hop","2":"temporal","3":"open-domain","4":"single-hop"}
        print("LoCoMo source IDs:",", ".join(k+" "+v+" "+str(sum(t["category"]==k for t in extra.values())) for k,v in names.items()))
    if trial == "long":
        print("C = complete dated conversation." if room else "C = BM25 matched to H's memory length. No complete history tested.")
    else:
        print("B = 8k dated BM25, J = former H mixture on a subset, U = D with leading dates masked where available.")
    print("Pair HD means H minus D. Net counts left-only wins less right-only wins.")
    print("Grade range frees disputed slots. Key range also frees earlier reference concerns.")
    for reader in "AO":
        by={(q,a):r for (q,p,a),r in cells.items() if p==reader}
        for a in ("HDC" if trial=="long" else "HDBJU"):
            have=[i for i in order if (i,a) in by]
            if not have:
                continue
            r=[by[q,a] for q in have]
            print(reader,a,"final",sum(map(result,r)),"/",len(r),"first, second positives",
                  *(sum(t[k]=="+" for t in r) for k in ("first","second")),
                  "disputed or missing",sum(len(possible(t))>1 for t in r),
                  "median memory",median(int(req[trial,q,a]["tokens"]) for q in have))
        groups={"all":order}
        if room:
            groups["time"]=[i for i in order if extra[i]["category"]=="2"]
            assert len(groups["time"])==25
        else:
            groups["clear"]=[i for i in order if extra[i]["later"]=="0"]
            groups["multiday"]=[i for i in order if extra[i]["group"]=="multiday"]
            groups["preferences"]=[i for i in order if extra[i]["group"]=="single-session-preference"]
            groups["multi-session"]=[i for i in order if extra[i]["category"]=="multi-session"]
            assert list(map(len,groups.values()))==[280,231,34,18,74]
        if trial=="repair":
            groups["both90"]=[i for i in order if min(int(req[trial,i,a]["tokens"]) for a in "HD")>=7200]
            assert len(groups["both90"])==(119 if room else 277)
        for label,I in groups.items():
            comparisons=["HD","HC","DC"] if trial=="long" else ["HD","HB","DB"]
            if label=="multiday" and trial=="repair":
                comparisons.append("DU")
            for ab in comparisons:
                stats,delta=pair(by,I,*ab,risk)
                print(reader,label,len(I),ab,"both",stats[0],"left only",stats[1],"right only",stats[2],
                      "neither",stats[3],"net",stats[4],"grade range",stats[5:7],
                      "max losses",stats[7],"key range",stats[8:10])
                if intervals and (label=="all" or ab=="DU"):
                    print(reader,ab,"questions 95% / 98.75% in counts",*ci(delta))
                    if room:
                        cluster=defaultdict(list)
                        for q,v in zip(I,delta,strict=True):
                            cluster[ids[q].split("_q")[0]].append(v)
                        assert len(cluster)==10 and {len(v) for v in cluster.values()}=={12}
                        print(reader,ab,"conversations 95% / 98.75% in counts",*ci([sum(cluster[c]) for c in sorted(cluster)]))
    return cells


def repeatability(panel, full, corrected):
    def group(data):
        signs={}
        count=Counter()
        for (q,p,arm),r in data.items():
            if int(r["missing"]):
                continue
            k=q,r["answer_sha256"]
            vote=r["first"],r["second"],"+" if result(r) else "-"
            assert signs.setdefault(k,vote)==vote
            count[k]+=1
        return signs,count
    a,aa=group(full)
    b,bb=group(corrected)
    overlap=a.keys()&b.keys()
    print(panel,"same question and exact answer across full and 8k:",len(overlap))
    for j,key in enumerate(("first","second","final")):
        eligible={k for k in overlap if "?" not in (a[k][j],b[k][j])}
        disagreement={k for k in eligible if a[k][j]!=b[k][j]}
        print(key,"opposite votes",len(disagreement),"of",len(eligible),"comparable answers on",
              len({k[0] for k in disagreement}),"affected questions. Affected calls, full and 8k:",
              sum(aa[k] for k in disagreement),sum(bb[k] for k in disagreement))
    # Only the last set, based on the final verdict, is freed below.
    for data,trial,rival in [(full,"long","C"),(corrected,"repair","B")]:
        for p in "AO":
            for opponent in ("D",rival):
                coef=Counter()
                fixed=0
                for (q,reader,arm),r in data.items():
                    if reader!=p or arm not in ("H",opponent):
                        continue
                    sign=1 if arm=="H" else -1
                    k=q,r["answer_sha256"]
                    if k in disagreement:
                        coef[k]+=sign
                    else:
                        fixed+=sign*result(r)
                lo=fixed+sum(min(j,0) for j in coef.values())
                hi=fixed+sum(max(j,0) for j in coef.values())
                print(trial,p,"H-"+opponent,"if opposite final votes are left open:",lo,"to",hi)
