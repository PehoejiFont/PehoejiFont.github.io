#!/usr/bin/env python3
"""caron_room.py: a caron runs into the letter beside it where the circumflex of the font stays clear of it: a little more space for that pair.
measure(I) -> [[pair, gap of the caron, gap of the circumflex, joined]] ; apply(f) -> {pair: units}.  Joined letters (the letters themselves touch) are left, more space would break the join."""
import sys,os,json; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import unicodedata as ud
from shapely.affinity import translate
from shapely.ops import unary_union
from ink_area import Ink,nfc
CAR,CIR,DOT='\u030c','\u0302','\u0358'; NEAR,AIM=.012,.03
LOW=['a','e','i','o','o'+DOT,'u','m','n']; UP=['A','E','I','O','O'+DOT,'U','M','N']
def T(l,m): return nfc(l[0]+m)+l[1:]
def measure(I,near=NEAR):
    u=I.u; memo={}
    def let(t):
        if t not in memo:
            r=I.run(t); g=[I.put(q) for q in r]; from shapely.ops import unary_union
            memo[t]=(unary_union(g),r)
        return memo[t]
    def parts(l,m):
        """(mark of the letter, whole letter)"""
        k=('p',l,m)
        if k not in memo:
            W=let(T(l,m))[0]; B=let('\u0131' if l=='i' and 0x131 in I.cmap else l)[0]; r=W.difference(B.buffer(.004*u)); r=[g for g in getattr(r,'geoms',[r]) if g.area>2e-5*u*u and g.bounds[1]>.25*(B.bounds[3] if not B.is_empty else 0)]
            from shapely.ops import unary_union
            memo[k]=(unary_union(r) if r else None,W,B)
        return memo[k]
    def gap(a,b,mark,side):
        """distance of the mark (of a: side 0, of b: side 1) and the other letter as the pair is set"""
        r=I.run(a+b); n=len(a); i=next((i for i,g in enumerate(r) if g[4]>=n),None)
        if i is None: return None
        ra,rb=let(a)[1],let(b)[1]
        if [g[0] for g in r[:i]]!=[g[0] for g in ra] or [g[0] for g in r[i:]]!=[g[0] for g in rb]: return None          # another form of a letter here
        dx=r[i][1]-rb[0][1]; dy=r[i][2]-rb[0][2]; A=translate(let(a)[0],r[0][1]-ra[0][1],r[0][2]-ra[0][2]); B=translate(let(b)[0],dx,dy)
        M=mark if side==0 else translate(mark,dx,dy); O=B if side==0 else A
        if M.is_empty or O.is_empty: return None
        x=max(M.bounds[0]-O.bounds[2],O.bounds[0]-M.bounds[2],M.bounds[1]-O.bounds[3],O.bounds[1]-M.bounds[3])
        return M.distance(O)/u if x<.05*u else .05, A,B
    def cut(pre,a,b,post):
        r=I.run(pre+a+b+post); i,j,k=len(pre),len(pre)+len(a),len(pre)+len(a)+len(b); A=[g for g in r if i<=g[4]<j]; B=[g for g in r if j<=g[4]<k]
        return (A,B) if A and B and len({g[4] for g in A+B})>=2 else (None,None)
    ink=lambda G:unary_union([I.put(g) for g in G])
    def ingap(pre,a,b,post,l,side,raised=False):
        """the same in the form the letters take inside a word: (gap of the mark, joined, glyphs of a, glyphs of b)"""
        A,B=cut(pre,a,b,post)
        if A is None: return None
        bare='\u0131' if l=='i' and 0x131 in I.cmap else l; A0,B0=cut(pre,bare if not side else a,bare if side else b,post)
        if A0 is None: return None
        X,Z=(B,B0) if side else (A,A0); O=ink(A if side else B); W=ink(X); W0=translate(ink(Z),X[0][1]-Z[0][1],X[0][2]-Z[0][2])
        if W.is_empty or W0.is_empty or O.is_empty: return None
        if raised: return W.distance(O)/u,False,tuple(g[0] for g in A),tuple(g[0] for g in B)      # before the raised n the whole letter counts
        q=W.difference(W0.buffer(.006*u)); q=[g for g in getattr(q,'geoms',[q]) if g.area>2e-5*u*u]
        if not q: return None
        M=unary_union(q); hb=W0.bounds
        if M.bounds[1]<hb[1]+.45*(hb[3]-hb[1]): return None           # the letter itself has another shape: no measure
        return M.distance(O)/u,W0.distance(O)<.002*u,tuple(g[0] for g in A),tuple(g[0] for g in B)
    P=[]
    for L,F,B in ((LOW,'BCFGHJKLPSTVYbfghjklpst'+'IMNOU'+'iou',['\u207f','h','i','u','a','e','o','g','t','k','p','l']),(UP,'BCFGHIJKLMNOPSTUVY',['\u1d3a','H','I','U','A','E','O','G','T','K','P','L','\u207f'])):
        for l in L: P+=[(c,l,1) for c in F if ord(c) in I.cmap]+[(c,l,0) for c in B if ord(c) in I.cmap]
    out=[]; inside={}
    for c,l,side in P:
        pc,ph=parts(l,CAR),parts(l,CIR)
        if pc[0] is None or ph[0] is None: continue
        t,h=T(l,CAR),T(l,CIR); q=gap(c,t,pc[0],1) if side else gap(t,c,pc[0],0)
        raised=c in('\u207f','\u1d3a'); lim=.02 if raised else near
        for pre,post in ((('',''),('h',''),('T','')) if raised else (('',''),('','n'),('o','n')) if side else (('',''),('h',''),('h','n'))):
            a,b=(c,t) if side else (t,c); a2,b2=(c,h) if side else (h,c); z=ingap(pre,a,b,post,l,side,raised)
            if z is None or z[0]>=lim or (z[1] and not raised): continue
            y=ingap(pre,a2,b2,post,l,side,raised)
            if y is None or y[0]<z[0]+.012: continue
            k=(z[2],z[3])
            if k not in inside or inside[k][1]>z[0]: inside[k]=[pre+a+b+post,round(z[0],4),round(y[0],4),False,k]
        if raised or q is None or q==.05 or not isinstance(q[0],float) or q[0]>=lim: continue
        w=gap(c,h,ph[0],1) if side else gap(h,c,ph[0],0)
        if w is None or w[0]<q[0]+.012: continue
        jo=not side and False
        r=I.run((c+('\u0131' if l=='i' else l)) if side else (('\u0131' if l=='i' else l)+c)); x=[I.put(g) for g in r]; jo=len(x)>1 and x[0].distance(x[-1])<.002*u if len(r)==2 and not raised else False      # the raised n is never joined
        k=tuple(tuple(g[0] for g in I.run(x)) for x in ((c,t) if side else (t,c))); inside.pop(k,None)
        out.append([(c+t) if side else (t+c),round(q[0],4),round(w[0],4),bool(jo),(c,t) if side else (t,c)])
    return out+list(inside.values())
REC=None          # a dict here collects what space() did, by glyph names (guides.py)
def space(f,P):
    """P: [((a,b),units)] more width between the letters a and b"""
    from glyph_ops import Ops
    from fontTools.ttLib.tables import otTables as ot
    from fontTools.ttLib.tables.otBase import ValueRecord
    o=Ops(f); I=o.I; D={}; no=[]
    if REC is not None:
        w={}
        for (a,b),v in P:
            x,y=(I.run(a),I.run(b)) if isinstance(a,str) else ([(g,0,0,0,0) for g in a],[(g,0,0,0,1) for g in b]); k=(tuple(g[0] for g in x),tuple(g[0] for g in y if g[4]==y[0][4])); w[k]=max(w.get(k,0),v)
        for k,v in w.items(): REC[k]=REC.get(k,0)+v
    old='kern' in f and not any(r.FeatureTag=='kern' for r in (f['GPOS'].table.FeatureList.FeatureRecord if 'GPOS' in f and f['GPOS'].table.FeatureList else []))
    for (a,b),v in P:
        ra,rb=(I.run(a),I.run(b)) if isinstance(a,str) else ([(g,0,0,0,0) for g in a],[(g,0,0,0,1) for g in b])      # letters, or glyphs as they stand inside a word
        if old:
            ks=[k for k in f['kern'].kernTables if hasattr(k,'kernTable')]; k=(ra[-1][0],rb[0][0])
            if ks and len(ra)==len(rb)==1 and (len(ks[0].kernTable)<10900 or k in ks[0].kernTable): ks[0].kernTable[k]=ks[0].kernTable.get(k,0)+v
            else: no.append(str(a)+str(b))
        elif len(ra)==1 and len(rb)==1: D.setdefault(ra[0][0],{})[rb[0][0]]=max(v,D.get(ra[0][0],{}).get(rb[0][0],0))
        else: o._kern(ra,[(g[0],0,0,0,0) if g[4]==rb[0][4] else (g[0],0,0,0,1) for g in rb],v)
    if D: table(f,I,D)
    o.dirty(); return no
def table(f,I,D):
    from fontTools.ttLib.tables import otTables as ot
    from fontTools.ttLib.tables.otBase import ValueRecord
    t=f['GPOS'].table if 'GPOS' in f else None; s=ot.PairPos(); s.Format=1; s.ValueFormat1=4; s.ValueFormat2=0; s.Coverage=ot.Coverage(); s.Coverage.glyphs=sorted(D,key=I.gid.get); s.PairSet=[]
    for a in s.Coverage.glyphs:
        p=ot.PairSet(); p.PairValueRecord=[]
        for b in sorted(D[a],key=I.gid.get): r=ot.PairValueRecord(); r.SecondGlyph=b; r.Value1=ValueRecord(); r.Value2=None; r.Value1.XAdvance=D[a][b]; p.PairValueRecord.append(r)
        p.PairValueCount=len(p.PairValueRecord); s.PairSet.append(p)
    s.PairSetCount=len(s.PairSet); l=ot.Lookup(); l.LookupType=2; l.LookupFlag=0; l.SubTable=[s]; l.SubTableCount=1; LL=t.LookupList; LL.Lookup.append(l); LL.LookupCount=len(LL.Lookup); i=len(LL.Lookup)-1
    K=[r for r in t.FeatureList.FeatureRecord if r.FeatureTag=='kern']
    if K:
        for r in K:
            if i not in r.Feature.LookupListIndex: r.Feature.LookupListIndex.append(i); r.Feature.LookupCount=len(r.Feature.LookupListIndex)
    else:
        import hyphen; hyphen.feature(f,i)
def apply(f,rounds=6,more=10):
    """more: further rounds for the raised n alone, which wide capitals need"""
    from glyph_ops import Ops
    done={}
    for r in range(rounds+more):
        o=Ops(f); I=o.I; u=I.u; M=[m for m in measure(I) if not m[3] and (r<rounds or '\u207f' in m[0] or '\u1d3a' in m[0])]
        if not M: break
        P=[]
        for t,g,h,_,ab in M: v=round((min(h,AIM)-g)*u); done[t]=done.get(t,0)+v; P.append((ab,v))
        no=space(f,P)
        for t in no: done[t]='no room in the old table'
        if no: break
    return done
def nroom(f,thr=.02,aim=.03,rounds=6):
    """space between a letter with any mark and the raised n, in the forms inside a word, for fonts where the n was set again or runs into marks"""
    from glyph_ops import Ops
    M=['','\u0301','\u0300','\u0302','\u0304','\u030d','\u0306','\u030b','\u030c','\u030a']; L=[nfc(l[0]+m)+l[1:] if not l.endswith('\u0324') else nfc(l[0]+'\u0324'+m) for l in ['a','e','i','o','u','m','n','o'+DOT,'o\u0324','u\u0324','A','E','I','O','U','M','N','O'+DOT,'O\u0324','U\u0324'] for m in M]+['h','g','H','G']; done={}
    for _ in range(rounds):
        o=Ops(f); I=o.I; u=I.u; P={}
        for t in L:
            for n in '\u207f\u1d3a' if t[0].isupper() else '\u207f':
                for pre in ('','h','T'):
                    r=I.run(pre+t+n); i,j=len(pre),len(pre+t); A=[g for g in r if i<=g[4]<j]; B=[g for g in r if g[4]>=j]
                    if not A or not B: continue
                    d=unary_union([I.put(g) for g in A]).distance(unary_union([I.put(g) for g in B]))/u
                    if d<thr:
                        k=(tuple(g[0] for g in A),tuple(g[0] for g in B)); P[k]=max(P.get(k,0),round((aim-d)*u)); done[t+n]=done.get(t+n,0)+(P[k] if pre=='' else 0)
        if not P: break
        if space(f,list(P.items())): break
    return done
if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    def one(p):
        try: return p,measure(Ink(p))
        except Exception as e: return p,repr(e)[:200]
    import time
    for p in sys.argv[1:]: t=time.time(); r=one(p)[1]; print(p.split('/')[-1],round(time.time()-t,1),len(r),str([x[:4] for x in r][:6]) if not isinstance(r,str) else r)
