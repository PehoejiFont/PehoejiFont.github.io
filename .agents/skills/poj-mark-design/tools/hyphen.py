#!/usr/bin/env python3
"""hyphen.py FONT --out DST: the hyphen after a raised n starts beside it, never under it.

White = left edge of the hyphen minus right edge of the raised letter (ink).  Two kinds of our own rules made it negative: the tuck (raised n, hyphen)
and the rules "vowel, raised n, hyphen" that took the width of the raised n away again after o͘ and others.  The second kind goes; the tuck is set to the
white AIM where it leaves less than LOW.  AIM = the white the font has between n and hyphen, between .02 and .05 em; in slanted or joined faces .008."""
import sys,json,argparse
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables as ot
from fontTools.ttLib.tables.otBase import ValueRecord
sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from tone6 import real
LOW=.004; FORMS=['a','á','i','î','u','e','h','m','n','o','o͘','ó͘','ò͘','ô͘','ō͘','o̍͘','ŏ͘','ő͘','ǒ͘','o̤','ṳ','ĭ','i̋','ī','í','ô']
def measure(I):
    """{raised letter: {before: white in em}}"""
    from ink_area import nfc
    R={}
    for n,up in (('ⁿ',0),('ᴺ',1)):
        if ord(n) not in I.cmap or 0x2d not in I.cmap: continue
        for t in FORMS:
            t=nfc(t.upper() if up else t); g=I.run(t+n+'-')
            if any(x[0]=='.notdef' for x in g) or len(g)<3: continue
            k=[i for i,x in enumerate(g) if not I.area(x[0]).is_empty]
            if len(k)<2 or g[-1][0]!=I.cmap[0x2d] and False: continue
            a,b=I.put(g[k[-2]]),I.put(g[k[-1]]); R.setdefault(n,{})[t]=round((b.bounds[0]-a.bounds[2])/I.u,4)
    return R
def low(R): return {n:{t:v for t,v in d.items() if v<LOW} for n,d in R.items() if any(v<LOW for v in d.values())}
def apply(f):
    from ink_area import Ink,nfc
    I=Ink(f); u=I.u; R=measure(I); L={'before':low(R)}
    if not L['before'] or 'GPOS' not in f: L['done']=False; return L
    t=f['GPOS'].table; hy=I.cmap[0x2d]; sup={n:I.cmap[ord(n)] for n in R}; S=set(sup.values())
    # other forms of the raised letters and the hyphen that shaping uses
    G=lambda s:[x for x in I.run(nfc(s)) if not I.area(x[0]).is_empty]
    H={hy}|{g for g in I.order if g.startswith('hyphen.tuck')}; gone=0
    for n in R: q=G(('A' if n=='ᴺ' else 'a')+n+'-'); S.add(q[-2][0]); H.add(q[-1][0])
    LL=t.LookupList.Lookup
    for l in LL:
        keep=[]
        for st in l.SubTable:
            r=real(st)
            if type(r).__name__=='ChainContextPos' and r.Format==3 and len(r.InputCoverage)==1 and set(r.InputCoverage[0].glyphs)<=S and len(r.LookAheadCoverage)==1 and set(r.LookAheadCoverage[0].glyphs)<=H and r.BacktrackCoverage:
                v=[getattr(getattr(real(q),'Value',None),'XAdvance',0) or 0 for p in r.PosLookupRecord for q in LL[p.LookupListIndex].SubTable if real(q).Format==1]
                if v and all(x<0 for x in v): gone+=1; continue
            keep.append(st)
        if len(keep)!=len(l.SubTable):
            if not keep:                                  # an empty lookup is not allowed: leave a rule that never fires
                k=st; r=real(k); c=ot.Coverage(); c.glyphs=['.notdef']; r.InputCoverage=[c]; r.PosLookupRecord=[]; r.PosCount=0; keep=[k]
            l.SubTable=keep; l.SubTableCount=len(keep)
    L['rules removed']=gone; I=Ink(f); R=measure(I); L['between']=low(R)
    x=I.run('n-'); nh=(I.put(x[1]).bounds[0]-I.put(x[0]).bounds[2])/u; it=abs(f['post'].italicAngle)>1 or nh<.01; aim=.008 if it else min(max(nh,.02),.05); L['aim']=round(aim,3)
    for n in list(low(R)):
        g=G(('A' if n=='ᴺ' else 'a')+n+'-'); s,h=g[-2][0],g[-1][0]; vals=sorted(R[n].values()); med=vals[len(vals)//2]
        if min(vals)<LOW: add=round((aim-med)*u) if med<LOW else 0
        if add>0: L.setdefault('tuck',{})[n]=pair(f,s,h,add)
    I=Ink(f); R=measure(I); rest=low(R)
    # what is still too near after single letters
    for n,d in rest.items():
        for w,v in d.items():
            g=I.run(nfc(w)+n+'-'); L.setdefault('rest',[]).append((w+n,v,[x[0] for x in g]))
    L['after']=rest; L['done']=True; return L
def pair(f,a,b,add):
    """raise the kerning of the pair (a, b) by add units where it stands, or in a new first subtable of the kern lookup that has it; -> new value"""
    t=f['GPOS'].table; LL=t.LookupList.Lookup; K=sorted({i for r in t.FeatureList.FeatureRecord if r.FeatureTag=='kern' for i in r.Feature.LookupListIndex})
    for i in K:
        for st in LL[i].SubTable:
            r=real(st)
            if type(r).__name__!='PairPos' or a not in r.Coverage.glyphs: continue
            if r.Format==1:
                P=r.PairSet[r.Coverage.glyphs.index(a)].PairValueRecord
                for p in P:
                    if p.SecondGlyph==b:
                        v=p.Value1; w=(getattr(v,'XAdvance',0) or 0)+add
                        if v is None: continue
                        v.XAdvance=w; return w
                if len([1 for _ in P]) and r.ValueFormat1==4 and not r.ValueFormat2:
                    p=ot.PairValueRecord(); p.SecondGlyph=b; p.Value1=ValueRecord(); p.Value1.XAdvance=add; P.append(p); P.sort(key=lambda q:f.getGlyphID(q.SecondGlyph)); r.PairSet[r.Coverage.glyphs.index(a)].PairValueCount=len(P); return add
            else:
                c,d=r.ClassDef1.classDefs.get(a,0),r.ClassDef2.classDefs.get(b,0); v=r.Class1Record[c].Class2Record[d].Value1; w=(getattr(v,'XAdvance',0) or 0)+add
                return new(f,LL[i],a,b,w,st)
    # no kerning lookup has the letter: a lookup of its own
    l=ot.Lookup(); l.LookupType=2; l.LookupFlag=0; l.SubTable=[]; LL.append(l); t.LookupList.LookupCount=len(LL); new(f,l,a,b,add); k=len(LL)-1; hit=False
    feature(f,k); return add
def feature(f,k):
    """put the lookup k under kern, in a feature of its own where the font has none"""
    t=f['GPOS'].table; hit=False
    for r in t.FeatureList.FeatureRecord:
        if r.FeatureTag=='kern' and k not in r.Feature.LookupListIndex: r.Feature.LookupListIndex.append(k); r.Feature.LookupCount=len(r.Feature.LookupListIndex); hit=True
    if not hit:
        if 'kern' in f and any(getattr(q,'kernTable',None) for q in f['kern'].kernTables): raise ValueError('kerning is only in the old kern table: a GPOS kern feature would switch it off')
        fr=ot.FeatureRecord(); fr.FeatureTag='kern'; fr.Feature=ot.Feature(); fr.Feature.FeatureParams=None; fr.Feature.LookupListIndex=[k]; fr.Feature.LookupCount=1; F=t.FeatureList.FeatureRecord; F.append(fr); order=sorted(range(len(F)),key=lambda i:F[i].FeatureTag); mp={o:n for n,o in enumerate(order)}; t.FeatureList.FeatureRecord=[F[i] for i in order]; t.FeatureList.FeatureCount=len(F)
        for s in t.ScriptList.ScriptRecord:
            for y in ([s.Script.DefaultLangSys] if s.Script.DefaultLangSys else [])+[z.LangSys for z in s.Script.LangSysRecord]:
                y.FeatureIndex=sorted([mp[i] for i in y.FeatureIndex]+[mp[len(F)-1]]); y.FeatureCount=len(y.FeatureIndex)
                if y.ReqFeatureIndex!=0xffff: y.ReqFeatureIndex=mp[y.ReqFeatureIndex]
def new(f,l,a,b,w,before=None):
    s=ot.PairPos(); s.Format=1; s.Coverage=ot.Coverage(); s.Coverage.glyphs=[a]; s.ValueFormat1=4; s.ValueFormat2=0; ps=ot.PairSet(); p=ot.PairValueRecord(); p.SecondGlyph=b; p.Value1=ValueRecord(); p.Value1.XAdvance=w; ps.PairValueRecord=[p]; ps.PairValueCount=1; s.PairSet=[ps]; s.PairSetCount=1
    if l.LookupType==9: e=ot.ExtensionPos(); e.Format=1; e.ExtensionLookupType=2; e.ExtSubTable=s; s=e
    # a subtable that covers the first letter ends the search for it, so it has to carry only this pair: that is the case for PairPos format 1
    l.SubTable.insert(l.SubTable.index(before) if before is not None else 0,s); l.SubTableCount=len(l.SubTable); return w
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('font'); p.add_argument('--out'); a=p.parse_args(); f=TTFont(a.font); L=apply(f); print(json.dumps(L,ensure_ascii=False))
    if a.out: f.save(a.out)
