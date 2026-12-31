#!/usr/bin/env python3
"""guide_lines.py: more space between two letters in a font with printed guide lines.  Plain kerning would cut the lines, so the first letter is changed, only before that second letter,
to a copy of itself that is wider and has longer lines.  widen(f,{(glyphs of a, glyphs of b): units})"""
import copy
from fontTools.ttLib.tables import otTables as ot
def lines(C,u,wide=.1): return [i for i,c in enumerate(C) if len(c)==4 and max(p[0] for p in c)-min(p[0] for p in c)>wide*u and max(p[1] for p in c)-min(p[1] for p in c)<.03*u and min(p[0] for p in c)<=.01*u]
def has(f):
    cm=f.getBestCmap(); g=cm.get(0x207f); 
    if not g: return False
    import tone6; T=tone6.Tool(f); return len(lines(T.flat(g),T.u))>=3
def widen(f,R,step=10):
    import tone6
    T=tone6.Tool(f); T.H=getattr(T,'H',{}); u=T.u; cls=f['GDEF'].table.GlyphClassDef.classDefs; st=max(1,round(step*u/1000)); made={}; rules=[]
    for (a,b),v in R.items():
        i=max(k for k,g in enumerate(a) if cls.get(g)!=3); g=a[i]; v=-(-v//st)*st
        if (g,v) not in made:
            C=[list(c) for c in T.flat(g)]; L=lines(C,u) if len(lines(C,u))>2 else lines(C,u,0); assert len(L)>=3,(g,len(L)); n='%s.w%d'%(g,v)
            for k in L: x=max(p[0] for p in C[k]); C[k]=[(p[0]+v if p[0]==x else p[0],p[1],p[2]) for p in C[k]]
            T.store(n,C,g); f['hmtx'][n]=(f['hmtx'][g][0]+v,T.g[n].xMin); cls[n]=cls.get(g,1); made[g,v]=n
        rules.append((g,made[g,v],list(a[i+1:])+list(b)))
    f.setGlyphOrder(T.order); T.g.glyphOrder=T.order; f.__dict__.pop('_reverseGlyphOrderDict',None); T.gid={g:i for i,g in enumerate(T.order)}
    by={}; [by.setdefault(g,[]).append(n) for (g,v),n in made.items()]; T.sub=[]
    for i in range(max(map(len,by.values()),default=0)):          # anchors and kerning of the plain letter
        m={g:N[i] for g,N in by.items() if i<len(N)}; T.new=set(m.values()); T.tables(m)
    t=f['GSUB'].table; LL=t.LookupList.Lookup; ext=LL[0].LookupType==7; cov=lambda g:(lambda q:(setattr(q,'glyphs',[g]),q)[1])(ot.Coverage())
    def add(sub,ty):
        l=ot.Lookup(); l.LookupType=ty; l.LookupFlag=0
        if ext: sub=[(lambda e:(setattr(e,'Format',1),setattr(e,'ExtensionLookupType',ty),setattr(e,'ExtSubTable',s),e)[3])(ot.ExtensionSubst()) for s in sub]; l.LookupType=7
        l.SubTable=sub; l.SubTableCount=len(sub); LL.append(l); return len(LL)-1
    # one simple rule per width; the chain rules, the longest first
    P=[]
    for d in range(max(map(len,by.values()),default=0)): s=ot.SingleSubst(); s.mapping={g:N[d] for g,N in by.items() if d<len(N)}; P.append((add([s],1),s.mapping))
    chain=[]
    for g,n,ahead in sorted(rules,key=lambda r:-len(r[2])):
        c=ot.ChainContextSubst(); c.Format=3; c.BacktrackCoverage=[]; c.BacktrackGlyphCount=0; c.InputCoverage=[cov(g)]; c.InputGlyphCount=1; c.LookAheadCoverage=[cov(x) for x in ahead]; c.LookAheadGlyphCount=len(ahead)
        r=ot.SubstLookupRecord(); r.SequenceIndex=0; r.LookupListIndex=next(i for i,m in P if m.get(g)==n); c.SubstLookupRecord=[r]; c.SubstCount=1; chain.append(c)
    i=add(chain,6); t.LookupList.LookupCount=len(LL); tags=[r.FeatureTag for r in t.FeatureList.FeatureRecord]; tag='calt' if 'calt' in tags else 'ccmp'; k=0
    for F in {id(r.Feature):r.Feature for r in t.FeatureList.FeatureRecord if r.FeatureTag==tag}.values(): F.LookupListIndex.append(i); F.LookupCount=len(F.LookupListIndex); k+=1
    assert k,'no feature'; return {'glyphs':len(made),'rules':len(rules),'feature':tag}
def tuck(f):
    """a hyphen that was drawn to lie under the raised n has short lines: they start again where the raised n ends"""
    from ink_area import Ink
    I=Ink(f); g=f['glyf']; r={}
    import tone6; T=tone6.Tool(f); u=T.u
    for s in ('a\u207f-','A\u1d3a-','a\u207f--','A\u1d3a--','o\u0358\u207f-','O\u0358\u1d3a-'):
        q=I.run(s)
        for a,b in zip(q,q[1:]):
            if not b[0].startswith('hyphen.') : continue
            C=[list(c) for c in T.flat(b[0])]; L=lines([[(p[0]-min(x[0] for x in c),p[1],p[2]) for p in c] for c in C],u,0); A=T.flat(a[0]); K=lines(A,u,0)
            if not L or not K: continue
            end=a[1]+max(p[0] for k in K for p in A[k]); at=b[1]+min(p[0] for k in L for p in C[k]); d=round(at-end)
            if d>0:
                for k in L: x=min(p[0] for p in C[k]); C[k]=[(p[0]-d if p[0]==x else p[0],p[1],p[2]) for p in C[k]]
                T.store(b[0],C,b[0]); f['hmtx'][b[0]]=(f['hmtx'][b[0]][0],T.g[b[0]].xMin); r[b[0]]=d; I=Ink(f); q=I.run(s)
    return r
def apply(f,name,dot=None):
    import tone6,caron_room as caroom
    t=tuck(f); g=tone6.openf(tone6.dump(f)); caroom.REC={}
    try: c=caroom.apply(g); R=caroom.REC
    finally: caroom.REC=None
    if dot:
        for b,v in dot[0].items():
            for m in [()]+[(x,) for x in dot[1]]: R[(b,)+m,(dot[2],)]=v
    return dict(widen(f,R) if R else {},pairs=c,tuck=t) if R or t else None
