"""Reproduce the live reader contrasts from a de-identified signed panel. Python 3.10+, no network.
This intentionally enumerates binary completions rather than importing a study estimator.
The scores quantify the displays sent to the readers. The unit is a question, not a call.
"""
from pathlib import Path
from collections import Counter, defaultdict
from itertools import product, permutations
from statistics import median
import csv, argparse, hashlib

ARMS={'room':['N']+[k+c for c in '28' for k in 'BPDQKFJ'],
      'day':list('NBPDKQFJUV')}
READINGS=('joint','first','second','stress','interrupted','adverse')
def possibilities(rows,mode):
    """Reuse a single binary grade for a repeated candidate on one question."""
    questions={r['q'] for r in rows}
    assert len(questions)==1
    choices={}
    for r in rows:
        a,b=r['first'],r['second']
        sign=a if a==b else '?'
        if mode in ('first','second'):sign=r[mode]
        if mode in ('stress','adverse') and int(r['risk']):sign='?'
        if mode in ('interrupted','adverse') and int(r['broken']):sign='?'
        votes={'+':(1,),'-':(0,),'?':(0,1)}[sign]
        assert choices.setdefault(r['slot'],votes)==votes
    for v in product(*choices.values()):
        picked=dict(zip(choices,v))
        yield tuple(picked[r['slot']] for r in rows)

def difference(rows,mode,weights):
    assert len(rows)==len(weights)
    values=set(possibilities(rows,mode))
    z=[sum(a*b for a,b in zip(w,weights)) for w in values]
    return min(z),max(z),values

def pair(subset,by,mode,legs):
    total=Counter()
    for q in subset:
        rows=[by[q,k] for k in legs]
        weights=(1,-1) if len(legs)==2 else (1,-1,-1,1)
        lo,hi,values=difference(rows,mode,weights)
        total.update(dict(low=lo,high=hi,exact=int(lo==hi)))
        if len(legs)==2:
            total['worst_losses']+=int((0,1) in values)
            if len(values)>1:total['unknown']+=1
            else:
                total[{(1,1):'both',(0,0):'neither',(1,0):'wins',(0,1):'losses'}[next(iter(values))]]+=1
    out=dict(n=len(subset),low=total['low'],high=total['high'],exact=total['exact'])
    if len(legs)==2:
        out.update({k:total[k] for k in 'wins losses both neither unknown worst_losses'.split()})
        assert sum(out[k] for k in 'wins losses both neither unknown'.split())==len(subset)
    return out

def load(file,panel):
    with file.open(encoding='utf8',newline='') as f:raw=list(csv.DictReader(f))
    assert raw and panel in ARMS
    people='AO';keys=ARMS[panel];ids=sorted(set(x['q'] for x in raw))
    assert len(ids)==120 if panel=='room' else len(ids) in (20,280)
    data={};votes={};classes=defaultdict(set);flags={};slots=defaultdict(set)
    for x in raw:
        k=x['reader'],x['q'],x['arm']
        assert k not in data and x['first'] in ('+','-','?') and x['second'] in ('+','-','?')
        data[k]=x
        q=x['q'];s=x['slot'];v=x['first']+x['second']
        assert votes.setdefault((q,s),v)==v
        assert int(s)>0 and int(x['units'])>=0 and int(x['alone'])>0
        assert int(x['lost']) in (0,1) and (not int(x['lost']) or v=='??' and x['broken']=='1')
        slots[q].add(int(s))
        meta=tuple(x[name] for name in ('group','category','risk','broken','period','later'))
        assert flags.setdefault(q,meta)==meta
        for name in ('risk','broken'):assert x[name] in ['0','1']
        classes['all'].add(q)
        classes['category-'+x['category']].add(q)
        classes['risk-'+x['risk']].add(q)
        if panel=='room':
            g=x['group'];t=int(x['period'])
            assert t in (0,1,2,3) and 0<=int(g)<=9
            classes['dialogue-'+g].add(q)
            classes['period-'+str(t)].add(q)
            section={0:'straddlers',1:'earlier',2:'earlier',3:'untouched'}[t]
            classes[section].add(q)
            classes[section+'-'+g].add(q)
        else:
            assert x['later'] in ('0','1')
            classes[x['group']].add(q)
            classes['clear' if x['later']=='0' else 'late'].add(q)
    assert set(data)==set(product(people,ids,keys))
    assert all(v==set(range(1,max(v)+1)) for v in slots.values())
    if panel=='room':
        assert [len(classes['period-'+str(j)]) for j in range(4)]==[2,21,38,59]
        assert all(len(classes['dialogue-'+str(g)])==12 for g in range(10))
    return raw,ids,data,votes,classes

def compute(file,panel):
    raw,ids,data,votes,classes=load(file,panel)
    known=sum(x['first']==x['second']!='?' for x in raw)
    totals=[dict(rows=len(raw),known=known,distinct=len(votes),known_distinct=sum(v in ('++','--') for v in votes.values()),
        units=sum(int(x['units']) for x in raw),alone=sum(int(x['alone']) for x in raw),
        gaps=sum(int(x['lost']) for x in raw),physical_gaps=sum(int(x['lost']) and int(x['units'])>0 for x in raw))]
    keys=ARMS[panel]
    effects=([('Q8','D8','Q2','D2'),('J8','K8','J2','K2'),('F8','K8','F2','K2')] if panel=='room'
             else [('D','U','Q','V')])
    focused=([('J8','K8'),('J2','K2'),('Q2','D2'),('Q8','D8')] if panel=='room'
             else [('J','K'),('Q','D'),('D','U'),('Q','V'),('Q','U'),('J','U'),('J','D')])
    arms=[];pairs=[];interactions=[]
    for p in 'AO':
        by={(q,k):r for (j,q,k),r in data.items() if j==p}
        for k in keys:
            rows=[by[q,k] for q in ids]
            signs=Counter(x['first'] if x['first']==x['second'] else '?' for x in rows)
            arms.append(dict(reader=p,arm=k,n=len(rows),low=signs['+'],high=len(rows)-signs['-'],unknown=signs['?'],
                missing=sum(int(x['lost']) for x in rows),units=sum(int(x['units']) for x in rows),
                alone=sum(int(x['alone']) for x in rows),median_memory=median(int(x['memory']) for x in rows)))
        for tag,subset in sorted(classes.items()):
            for mode in READINGS:
                if tag!='all' and mode in ('first','second'):continue
                for legs in (permutations(keys,2) if tag=='all' else focused):
                    pairs.append(dict(reader=p,group=tag,reading=mode,left=legs[0],right=legs[1],**pair(subset,by,mode,legs)))
                for legs in effects:
                    interactions.append(dict(reader=p,group=tag,reading=mode,legs=' '.join(legs),**pair(subset,by,mode,legs)))
    return dict(accounting=totals,arms=arms,pairs=pairs,interactions=interactions)

def tests():
    def row(s,a,b=None,risk=0,broken=0):
        return dict(q=1,slot=s,first=a,second=a if b is None else b,risk=risk,broken=broken)
    u=row(1,'+','-');v=row(2,'?')
    assert difference([u,u],'joint',(1,-1))==(0,0,{(1,1),(0,0)})
    assert difference([u,v],'joint',(1,-1))[:2]==(-1,1)
    assert difference([row(3,'+'),v],'joint',(1,-1))[:2]==(0,1)
    assert difference([u,v,u,v],'joint',(1,-1,-1,1))[:2]==(0,0)
    assert difference([row(1,'+',risk=1),row(2,'-',risk=1)],'stress',(1,-1))[:2]==(-1,1)
    assert difference([row(1,'+',broken=1),row(2,'-',broken=1)],'adverse',(1,-1))[:2]==(-1,1)
    assert difference([u,row(2,'-')],'first',(1,-1))[:2]==(1,1)
    assert difference([u,row(2,'-')],'second',(1,-1))[:2]==(0,0)
def main():
    if not __debug__:raise SystemExit('Run with assertions enabled')
    tests()
    parser=argparse.ArgumentParser()
    parser.add_argument('panel',choices=ARMS)
    parser.add_argument('input',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    outputs=compute(args.input,args.panel)
    args.output.mkdir(exist_ok=True,parents=True)
    for name,rows in outputs.items():
        dest=args.output/(name+'.csv')
        with dest.open('w',encoding='utf8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
        print(dest.name,len(rows),hashlib.sha256(dest.read_bytes()).hexdigest())
if __name__=='__main__':main()
