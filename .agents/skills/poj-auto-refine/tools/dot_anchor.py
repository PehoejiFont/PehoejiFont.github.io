#!/usr/bin/env python3
"""dot_anchor.py FONT [--out DST]: the dot of o͘ where the font sets it by an anchor (the joined school hands of Playwrite).

Measures the white between the dot and its letter in every form the letter takes (alone, at the end of a word, joined to the next letter) and moves the anchor so that the
dot stands about 0.055 em from the letter, at its right shoulder, clear of the joining stroke (0.04), of the next letter (0.045) and of the tone mark (0.03).
A letter that is not joined and one that is joined get one place each, the same for all tones.  The advance follows the dot."""
import sys,io; import ink_area as geo
from shapely.affinity import translate
from shapely.ops import unary_union
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables as ot
from fontTools.otlLib.builder import buildSinglePos,buildCoverage,buildValue,buildLookup
T=['','\u0301','\u0300','\u0302','\u0304','\u030d','\u0306','\u030b','\u030a','\u030c']; DOT='\u0358'; TOP='\u030d'
AIM,UPPER=.055,.068; FARUP=.08
class A(geo.Ink):
    def __init__(s,src):
        super().__init__(src); s.dot=s.cmap.get(0x358); d=s.area(s.dot).bounds; s.dc=((d[0]+d[2])/2,(d[1]+d[3])/2); s.dw=d[2]-d[0]; s.dots=s.area(s.dot); s._br={}; s.ruled=any(n.startswith('guidefill') for n in s.order)
    def right(s,b):
        """right side of the body of letter b, without an exit stroke"""
        import dot_near as N
        if b not in s._br: s._br[b]=N.body_right(s.conts(b),N.TAIL_MIN*s.u)
        return s._br[b]
    def at(s,cx,cy): return translate(s.dots,cx-s.dc[0],cy-s.dc[1])
    def use(s,t):
        """(base name, letter, tone marks, joining strokes, next letter, dot, relative to the letter's origin) of a text with one dot"""
        g=s.run(t); i=[k for k,x in enumerate(g) if x[0]==s.dot]
        if not i: return None
        i=i[0]; b=[x for x in g[:i] if not s.mark(x[0])][-1]; j=g.index(b); put=lambda x:translate(s.area(x[0]),x[1]-b[1],x[2]-b[2]); C=('cnct','guide','entr')
        U=lambda L:unary_union([put(x) for x in L]) if L else None
        return b[0],s.area(b[0]),U([x for x in g[j+1:i] if not x[0].startswith(C)]),U([x for x in g[j+1:] if x[0].startswith('cnct')]),U([x for x in g[i+1:] if not x[0].startswith(C) and s.area(x[0]).area>0][:1]),put(g[i])
AFT={0:['','ⁿ','-',','],1:list('hkbnmaoeiugst')}
def uses(I,joined):
    F=[]
    for pre in ('','h','k'):
        for a in AFT[joined]:
            for t in T if not joined else ('',TOP):
                x=I.use(pre+'o'+t+DOT+a)
                if x: F.append((pre+'o'+t+DOT+a,)+x)
    return F
def solve(I,F,joined):
    u=I.u; R=[]
    X=[];
    for s,b,o,tn,st,nx,_ in F: X.append((s[-1:]=='h' or not joined,o,tn,st,nx if joined else None,float(I.right(b)),o.bounds[3]))
    seen={}; Y=[]
    for x in X:
        k=tuple(None if v is None else v if isinstance(v,(bool,float)) else (round(v.bounds[0]),round(v.bounds[1]),round(v.bounds[2]),round(v.bounds[3]),round(v.area)) for v in x)
        if k not in seen: seen[k]=1; Y.append(x)
    for dy in range(-24,int(.14*u),6):
        for dx in range(int(-.04*u),int(.12*u),6):
            m=[9*u]*4; so=9*u
            for hard,o,tn,st,nx,br,xh in Y:
                d=I.at(br+dx,xh+dy); q=[v.distance(d) if v is not None else 9*u for v in (o,tn,st,nx)]
                if hard: m=[min(a,b) for a,b in zip(m,q)]
                else: so=min(so,*q[1:]); m[0]=min(m[0],q[0])
                if m[0]<.05*u or m[2]<.04*u or m[3]<.045*u or m[1]<.03*u or so<.012*u: break
            else: R.append((max(.042*u-m[1],0)*2+max(.025*u-so,0)+max(0,m[0]-AIM*u)*1.5+.1*abs(dy-.02*u)+.12*abs(dx),dx,dy,[round(v/u,3) for v in m],round(so/u,3)))
    return min(R) if R else None
def gaps(I):
    """{text: (white dot - letter, dot - tone, dot - joining stroke, dot - next letter)} in em"""
    out={}
    for V in 'oO':
        for pre,post in (('',''),('h' if V=='o' else 'K',''),('h' if V=='o' else 'K','h' if V=='o' else 'H'),('','h' if V=='o' else 'H'),('k' if V=='o' else 'K','ⁿ' if V=='o' else 'ᴺ')):
            for t in T:
                if post in('h','H') and t not in('',TOP): continue
                x=I.use(pre+V+t+DOT+post)
                if x: out[geo.nfc(pre+V+t)+DOT+post]=(x[0],)+tuple(None if v is None else round(v.distance(x[5])/I.u,3) for v in x[1:5])
    return out
def upper(I,b,F):
    """place for a capital form b: the nearest at the right shoulder, above a flourish that leaves the bowl"""
    import dot_near as N
    u=I.u; o=I.area(b); B=o.bounds; br=N.body_right(I.conts(b),N.TAIL_MIN*u); R=[]; tn=[x[3] for x in F if x[1]==b and x[3] is not None]; tn=unary_union(tn) if tn else None
    for cy in range(int(B[3]-.42*u),int(B[3]+.03*u),6):
        for cx in range(int(br-.1*u),int(max(B[2],br)+.1*u),6):
            d=I.at(cx,cy); q=o.distance(d)
            if q<.056*u or (tn is not None and tn.distance(d)<.05*u): continue
            R.append((abs(q-UPPER*u)*1.5+.12*abs(cy-(B[3]-.05*u))+.12*abs(cx-br),cx,cy,round(q/u,3),None if tn is None else round(tn.distance(d)/u,3)))
    return min(R) if R else None
def ctx(q): return q.BacktrackCoverage+q.InputCoverage+q.LookAheadCoverage
def fit(src):
    I=A(src); f=TTFont(io.BytesIO(I.data)); u=I.u; log={}; F0,F1=uses(I,0),uses(I,1); s0,s1=solve(I,F0,0),solve(I,F1,1)
    P=f['GPOS'].table; L=P.LookupList.Lookup; MB=None
    for l in L:
        for s in l.SubTable:
            s=getattr(s,'ExtSubTable',s)
            if isinstance(s,ot.MarkBasePos) and I.dot in s.MarkCoverage.glyphs: MB=s
    assert MB and s0 and s1,(bool(MB),s0,s1)
    mr=MB.MarkArray.MarkRecord[MB.MarkCoverage.glyphs.index(I.dot)]; ma=mr.MarkAnchor; anc=lambda b:MB.BaseArray.BaseRecord[MB.BaseCoverage.glyphs.index(b)].BaseAnchor[mr.Class]
    low=[b for b in MB.BaseCoverage.glyphs if b[0]=='o']; up=[b for b in MB.BaseCoverage.glyphs if b[0]=='O']; place={}
    for b in low:
        j=b.endswith(('.ini','.med')); s=s1 if j else s0; B=I.area(b).bounds
        if b not in {x[1] for x in F0+F1}:      # a form that only an optional set shows: by the letter alone, with the tone marks where the common form has them
            y=[x for x in (F1 if j else F0)]; r=y[0][1]; s=solve(I,[(q[0],b,I.area(b),q[3] and translate(q[3],I.right(b)-I.right(q[1]),0))+((None,None) if not j else q[4:6])+(None,) for q in y],j) or s
        place[b]=(I.right(b)+s[1],B[3]+s[2])
    FU=[(t,)+x for a in('','H') for t in ['O'+k+DOT+a for k in T] for x in [I.use(t)] if x]; now={}
    for x in FU: now.setdefault(x[1],[]).append(x[2].distance(x[6])/u)
    for b in up:
        a=anc(b); cur=(a.XCoordinate-ma.XCoordinate+I.dc[0],a.YCoordinate-ma.YCoordinate+I.dc[1]); w=max(now.get(b,[I.area(b).distance(I.at(*cur))/u]))
        r=upper(I,b,FU) if w>FARUP else None; place[b]=(r[1],r[2]) if r and r[3]<w-.015 else None; log[b]=[round(w,3),r and r[3:]]
    log.update(free=s0[1:],joined=s1[1:])
    # the old rules that shifted the dot or widened the letter for it (all of them ours: the designers' files have no U+0358)
    old={}; hy=set()
    for l in L:
        S=[]
        for s in l.SubTable:
            q=getattr(s,'ExtSubTable',s)
            if isinstance(q,ot.ChainContextPos) and q.Format==3 and any(I.dot in c.glyphs for c in ctx(q)):
                keep=[b for b in up if place[b] is None and b in q.InputCoverage[0].glyphs]
                for c in q.LookAheadCoverage: hy|={g for g in c.glyphs if g.startswith('hyphen')}
                if keep and I.dot not in q.InputCoverage[0].glyphs:      # capitals that stay keep their rules
                    q.InputCoverage[0].glyphs=[g for g in q.InputCoverage[0].glyphs if g in keep]; S.append(s)
                continue
            S.append(s)
        l.SubTable=S; l.SubTableCount=len(S)
    for b,xy in place.items():
        if xy: a=anc(b); a.XCoordinate=round(xy[0]-I.dc[0]+ma.XCoordinate); a.YCoordinate=round(xy[1]-I.dc[1]+ma.YCoordinate)
    # width: the dot keeps 0.05 em (capitals 0.04) of its own before what follows, except before a hyphen
    if not I.ruled:
        gm=f.getReverseGlyphMap(); val={}
        for b,xy in place.items():
            if xy and not b.endswith(('.ini','.med')):
                e=round((xy[0]+I.dw/2+(.05 if b[0]=='o' else .04)*u-f['hmtx'][b][0])/5)*5
                if e>0: val[b]=e
        if val:
            tones=sorted({g for k in range(0x300,0x30d+1) for g in [I.cmap.get(k)] if g}|{g for g in I.order if g.startswith(tuple(filter(None,(I.cmap.get(k) for k in (0x300,0x301,0x302,0x304,0x306,0x30a,0x30b,0x30c,0x30d))))) and I.mark(g)},key=gm.get)
        import guide_lines as guides
        if val and guides.has(f): log['lines']=(val,tones,I.dot)          # printed guide lines: guide_lines.py makes the letter and its lines wider
        elif val:
            L.append(buildLookup(buildSinglePos({b:buildValue({'XAdvance':v}) for b,v in val.items()},gm))); n=len(L)-1; subs=[]
            for look in ([[I.dot],sorted(hy)] if hy else None,[tones,[I.dot],sorted(hy)] if hy else None,[[I.dot]],[tones,[I.dot]]):
                if look is None: continue
                st=ot.ChainContextPos(); st.Format=3; st.BacktrackGlyphCount=0; st.BacktrackCoverage=[]; st.InputGlyphCount=1; st.InputCoverage=[buildCoverage(set(val),gm)]
                st.LookAheadCoverage=[buildCoverage(set(c),gm) for c in look]; st.LookAheadGlyphCount=len(look); st.PosLookupRecord=[]
                if look[-1]==[I.dot]: r=ot.PosLookupRecord(); r.SequenceIndex=0; r.LookupListIndex=n; st.PosLookupRecord=[r]
                st.PosCount=len(st.PosLookupRecord); subs.append(st)
            L.append(buildLookup(subs)); k=len(L)-1; P.LookupList.LookupCount=len(L); done=set()
            assert any(r.FeatureTag=='mark' for r in P.FeatureList.FeatureRecord)
            for r in P.FeatureList.FeatureRecord:
                if r.FeatureTag=='mark' and id(r.Feature) not in done: done.add(id(r.Feature)); r.Feature.LookupListIndex=sorted(r.Feature.LookupListIndex+[k]); r.Feature.LookupCount=len(r.Feature.LookupListIndex)
            log['advance']=val
    # empty lookups are not allowed: a lookup that lost all its rules gets a rule that never applies
    for l in L:
        if not l.SubTable:
            st=ot.ChainContextPos(); st.Format=3; gm=f.getReverseGlyphMap(); st.BacktrackGlyphCount=0; st.BacktrackCoverage=[]; st.InputGlyphCount=1; st.InputCoverage=[buildCoverage({'.notdef'} if '.notdef' in gm else {f.getGlyphOrder()[0]},gm)]; st.LookAheadCoverage=[]; st.LookAheadGlyphCount=0; st.PosLookupRecord=[]; st.PosCount=0; l.SubTable=[st]; l.SubTableCount=1; l.LookupType=8
    return f,log
if __name__=='__main__':
    f,log=fit(sys.argv[1]); print(log)
    if '--out' in sys.argv: f.save(sys.argv[sys.argv.index('--out')+1])
