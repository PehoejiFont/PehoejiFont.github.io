#!/usr/bin/env python3
"""bigkern.py: Apple's engine does not find a kerning pair (PairPos format 1) whose second glyph has a number of 32768 or more; classes (format 2) work.
Our own pairs of such fonts are therefore written as one class table in a lookup of its own.  WHICH: family -> our lookups by content."""
import copy
from fontTools.ttLib.tables import otTables as ot
from fontTools.ttLib.tables.otBase import ValueRecord
FONTS=('NotoSansSignWriting','ChironHeiHK','ChironGoRoundTC')
def ours(f,fam,orig):
    """pairs the designer's file does not have: {(lookup, subtable): [(a,b)]}"""
    P=set()
    for l in orig['GPOS'].table.LookupList.Lookup:
        for s in l.SubTable:
            s=getattr(s,'ExtSubTable',s)
            if type(s).__name__=='PairPos' and s.Format==1: P|={(a,r.SecondGlyph) for a,q in zip(s.Coverage.glyphs,s.PairSet) for r in q.PairValueRecord}
    return P
def apply(f,orig):
    P=ours(f,None,orig); g=f['GPOS'].table; L=g.LookupList.Lookup; gid=f.getGlyphID; n=0; k=0
    while k<len(L):
        l=L[k]; T=[getattr(s,'ExtSubTable',s) for s in l.SubTable]; R={}
        for j,s in enumerate(T):
            if type(s).__name__!='PairPos' or s.Format!=1: continue
            for a,q in zip(s.Coverage.glyphs,s.PairSet):
                keep=[]
                for r in q.PairValueRecord:
                    b=r.SecondGlyph; v=r.Value1
                    if gid(b)<32768 or (a,b) in P or v is None or r.Value2 or set(v.__dict__)-{'XAdvance'}: keep.append(r); continue
                    if (a,b) in R: continue
                    w=0                                   # what a later table of the same lookup gives once the pair is gone
                    for t in T[j+1:]:
                        if type(t).__name__!='PairPos' or a not in t.Coverage.glyphs: continue
                        if t.Format==2: x=t.Class1Record[t.ClassDef1.classDefs.get(a,0)].Class2Record[t.ClassDef2.classDefs.get(b,0)].Value1; w=getattr(x,'XAdvance',0) or 0; break
                        x=[z for z in t.PairSet[t.Coverage.glyphs.index(a)].PairValueRecord if z.SecondGlyph==b]
                        if x: w=getattr(x[0].Value1,'XAdvance',0) or 0; break
                    R[a,b]=(getattr(v,'XAdvance',0) or 0)-w
                q.PairValueRecord=keep; q.PairValueCount=len(keep)
            z=[(a,q) for a,q in zip(s.Coverage.glyphs,s.PairSet) if q.PairValueRecord]; s.Coverage.glyphs=[a for a,_ in z]; s.PairSet=[q for _,q in z]; s.PairSetCount=len(z)
        R={x:v for x,v in R.items() if v}
        if R:
            st=table(R,gid); q=ot.Lookup(); q.LookupType=2; q.LookupFlag=l.LookupFlag; q.SubTable=[st]; q.SubTableCount=1; n+=len(R)
            if getattr(l,'MarkFilteringSet',None) is not None: q.MarkFilteringSet=l.MarkFilteringSet
            if l.LookupType==9: e=ot.ExtensionPos(); e.Format=1; e.ExtensionLookupType=2; e.ExtSubTable=st; q.LookupType=9; q.SubTable=[e]
            empty=all(type(s).__name__=='PairPos' and s.Format==1 and not s.PairSet for s in T)
            if empty: L[k]=q
            else:                                         # right behind, in the features that use the old one
                from mark_order import slr
                L.insert(k+1,q); up=lambda i:i+(i>k)
                for z in L:
                    for s in z.SubTable:
                        for r in slr(getattr(s,'ExtSubTable',s)): r.LookupListIndex=up(r.LookupListIndex)
                for x in {id(r.Feature):r.Feature for r in g.FeatureList.FeatureRecord}.values():
                    has=k in x.LookupListIndex; x.LookupListIndex=sorted([up(i) for i in x.LookupListIndex]+([k+1] if has else [])); x.LookupCount=len(x.LookupListIndex)
                l.SubTable=[s for s,t in zip(l.SubTable,T) if not(type(t).__name__=='PairPos' and t.Format==1 and not t.PairSet)]; l.SubTableCount=len(l.SubTable); k+=1
        k+=1
    g.LookupList.LookupCount=len(L); return n
def table(R,gid):
    A=sorted({a for a,_ in R},key=gid); B=sorted({b for _,b in R},key=gid)
    row={a:tuple(R.get((a,b),0) for b in B) for a in A}; col={b:tuple(R.get((a,b),0) for a in A) for b in B}
    r=list(dict.fromkeys(row.values())); c=[None]+list(dict.fromkeys(col.values()))
    t=ot.PairPos(); t.Format=2; t.Coverage=ot.Coverage(); t.Coverage.glyphs=A; t.ValueFormat1=4; t.ValueFormat2=0; t.ClassDef1=ot.ClassDef(); t.ClassDef2=ot.ClassDef()
    t.ClassDef1.classDefs={a:r.index(row[a]) for a in A if r.index(row[a])}; t.ClassDef2.classDefs={b:c.index(col[b]) for b in B}; t.Class1Record=[]
    for w in r:
        a=next(x for x in A if row[x]==w); x=ot.Class1Record(); x.Class2Record=[]
        for z in c:
            y=ot.Class2Record(); y.Value1=ValueRecord(); y.Value1.XAdvance=0 if z is None else z[A.index(a)]; x.Class2Record.append(y)
        t.Class1Record.append(x)
    t.Class1Count=len(r); t.Class2Count=len(c); return t
