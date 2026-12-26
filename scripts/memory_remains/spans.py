"""Trace exact source coordinates of retrieved fragments. No reader, API, key or grade dependency."""
from collections import defaultdict
import hashlib, json, re

def check(ok, reason):
    if not ok:
        raise ValueError(reason)

def sha(b):
    return hashlib.sha256(b if isinstance(b,bytes) else b.encode()).hexdigest()

def compact(item):
    return json.dumps(item,ensure_ascii=False,separators=(',',':'),sort_keys=True,allow_nan=False)

def documents(rows):
    # rows sorted by clock then original session and turn index. The last field is serialized source.
    groups=defaultdict(list)
    for i,(_,s,t,_,_,js) in enumerate(rows):
        check(t==len(groups[s]),'turn order')
        groups[s].append((i,js))
    docs={}
    offsets={}
    for s,ls in groups.items():
        doc='['+', '.join(js for i,js in ls)+']'
        pos=1
        for i,js in ls:
            end=pos+len(js)
            check(doc[pos:end]==js,'incorrect offset')
            offsets[i]=(s,pos,end)
            pos=end+2
        check(pos==len(doc)+1,'trailing bytes')
        docs[s]=doc
    return docs,offsets

def occurrences(docs,part):
    check(len(part)>0,'empty source fragment')
    for s,doc in docs.items():
        x=doc.find(part)
        while x>=0:
            yield (s,x,x+len(part))
            x=doc.find(part,x+1)

def chunks(archive):
    blocks=archive.split('\n\n')
    check(len(blocks)==50,'wrong number of pieces')
    for i,block in enumerate(blocks,1):
        header,body=block.split('\n',1)
        check(header==f'## Memory {i}' and '\n' not in body,'unexpected header')
        yield i,body

def trace(rows,archive):
    """Match every fragment without using an answer mark. Keep uncertain origins separate."""
    docs,offsets=documents(rows)
    parts=list(chunks(archive))
    maps={i:list(occurrences(docs,t)) for i,t in parts}
    check(all(maps.values()),'no original match')
    by=defaultdict(list)
    for rank,matches in maps.items():
        for s,lo,hi in matches:
            by[s].append((rank,lo,hi,len(matches)))
    segments={}
    for i,(s,start,end) in offsets.items():
        # Use the actual intersection, not the source string, when reconstructing.
        cov=[]
        for rank,lo,hi,n in by[s]:
            u=max(start,lo)
            v=min(end,hi)
            if u>=v:
                continue
            frag=parts[rank-1][1][u-lo:v-lo]
            left=u-start
            check(frag==rows[i][-1][left:left+len(frag)],'bad join')
            cov.append((rank,left,frag,n))
        if cov:
            segments[i]=cov
    return parts,maps,segments

def components(segments,i,unique=True):
    """Contiguous pieces as (start,text,earliest rank). An overlap never counts twice."""
    spans=sorted((x,t,r) for r,x,t,n in segments.get(i,[]) if not unique or n==1)
    out=[]
    for x,t,r in spans:
        if not out or x>out[-1][0]+len(out[-1][1]):
            out.append((x,t,r))
        else:
            lo,v,first=out.pop()
            overlap=min(len(t),lo+len(v)-x)
            check(v[x-lo:x-lo+overlap]==t[:overlap],'inconsistent overlap')
            out.append((lo,v+t[overlap:],min(first,r)))
    return out

def whole_order(rows,context):
    by=defaultdict(list)
    for i,row in enumerate(rows):
        by[row[-1]].append(i)
    order={}
    parser=json.JSONDecoder()
    for m in re.finditer(r'\{"(?:role|speaker|content)": ',context):
        try:
            el,end=parser.raw_decode(context,m.start())
        except ValueError:
            continue
        js=json.dumps(el)
        if len(by.get(js,()))!=1:
            continue
        check(context[m.start():end] in (js,json.dumps(el,ensure_ascii=False)),'unexpected quote')
        order[by[js][0]]=None
    return list(order)

def classify(rows,segments,i):
    js=rows[i][-1]
    normal=components(segments,i)
    possible=components(segments,i,False)
    n=sum(len(t) for x,t,r in normal)
    may=sum(len(t) for x,t,r in possible)
    check(0<=n<=may<=len(js),'out of range')
    if n==len(js):
        check(len(normal)==1 and normal[0][:2]==(0,js),'inexact reconstruction')
    one=any(t==js for r,x,t,m in segments.get(i,[]))
    unique=any(t==js and m==1 for r,x,t,m in segments.get(i,[]))
    return dict(chars=len(js),certain=n,possible=may,one=int(one),unique=int(unique),
        fragments=len(set(r for r,x,t,m in segments.get(i,[]) if m==1)),
        source_state='intact' if one else ('split' if n==len(js) else 'partial' if n else 'ambiguous' if may else 'empty'))
