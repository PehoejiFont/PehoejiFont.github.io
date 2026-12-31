#!/usr/bin/env python3
"""glyph_ops.py: small editing operations for repairs of single fonts.  All lengths in em (1.0 = units per em), y upwards.

  o=Ops(TTFont)                 after the operations o.f is the changed font
  o.show(text)                  glyph run with positions, for looking
  o.move(texts,part,dx,dy)      shift the part of every ready-made glyph that these texts use
  o.xf(texts,part,sx,sy,skew,dx,dy,about)   scale / slant (skew = tan of the angle, + leans right) / shift; about 'bottom' 'center' 'top'
  o.redraw(texts,part,fn)       fn(contours)->contours, contours = [[(x,y,on)..]..] in font units
  o.kern(texts,gap,most)        'T|ī': room between what stands left and right of | until the ink is `gap` apart (only grows)
  o.kernv(texts,v)              the same with a fixed value v (may be negative)
  o.sup('ⁿ',h,bottom,stroke,lsb,rsb)        draw the raised letter again from n / N: height h, foot at bottom, stems `stroke` wide
  o.bold('ᴺ',d)                 stems thicker by d (thinner if negative), same box
  o.shift_sup('ᴺ',dy)           raised letter up or down
part = 'tone' | 'dot' | 'below' | 'mark' (all), or a function box->bool on the contour box (x0,y0,x1,y1 in em).
texts may be whole words ('ho͘h'): the forms that the word uses are changed.  A glyph is changed once per call.
Marks that the font sets by anchors: the part is the mark glyph itself; .move() then shifts the anchors of the marks of that class on that letter."""
import sys,os,copy
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ink_area import Ink,nfc,nfd
import tone6
from fontTools.ttLib.tables import otTables as ot
from fontTools.ttLib.tables.otBase import ValueRecord
TONES='\u0300\u0301\u0302\u0304\u0306\u030a\u030b\u030c\u030d'; D='\u0358'; BEL='\u0324'
class Ops:
    def __init__(s,f): s.f=f; s.u=f['head'].unitsPerEm; s.T=tone6.Tool(f); s._I=None; s.done=[]
    @property
    def I(s):
        if s._I is None: s._I=Ink(tone6.dump(s.f) if True else s.f)
        return s._I
    def dirty(s,*g):
        s._I=None
        for n in g: s.T._f.pop(n,None)
    def show(s,t,feats=None): return [(g[0],round(g[1]/s.u,3),round(g[2]/s.u,3),round(g[3]/s.u,3)) for g in s.I.run(t,feats)]
    def name(s,t): return s.I.run(nfc(t))[0][0]
    def box(s,g): b=s.T.box(s.T.flat(g)); return tuple(round(x/s.u,4) for x in b)
    # ---- which contours
    def plain(s,ch): c=s.I.cmap; return c.get(0x131) if ch=='i' and 0x131 in c else c.get(ord(ch))
    def isdot(s,c):
        for g in s.dots():
            F=s.T.flat(g)
            if len(F)==1 and s.T.same(c,F[0]): return True
        return False
    def dots(s):
        c=s.I.cmap.get(0x358); r={c}
        for st in s.T.sub:
            if type(st).__name__=='SingleSubst' and c in st.mapping: r.add(st.mapping[c])
        return r-{None}
    def split(s,g,cluster,part):
        """indices of the contours of glyph g that are `part`"""
        F=s.T.flat(g); bx=[s.T.box([c]) for c in F]; u=s.u
        if callable(part): return [i for i,b in enumerate(bx) if part(tuple(v/u for v in b))]
        d=nfd(cluster); let=[c for c in d if c.isalpha() and c not in TONES][:1]; b=s.plain(let[0]) if let else None; idx=None
        for q in [b]+[x for x in s.T.names0 if b and x.startswith(b.split('.')[0]+'.')]:
            if not q or q==g: continue
            L,G,sh,ok=s.T.split(g,q)
            if ok and G and not any(s.T.same(k,m) and abs(k[0][0]-m[0][0])<1 and False for k in G for m in L):
                ids=[i for i,c in enumerate(F) if any(c is k for k in G)]
                if idx is None or len(ids)<len(idx): idx=ids
        if idx is None:                                   # letter of its own drawing: what stands above the letter, or below the line
            top=s.T.box(s.T.flat(b))[3] if b else .5*u; idx=[i for i,x in enumerate(bx) if (x[1]+x[3])/2>top-.02*u or x[3]<.02*u and x[1]<-.03*u]
        low=[i for i in idx if bx[i][3]<.05*u]; up=[i for i in idx if i not in low]; dot=[]
        if D in d and up:
            m=[i for i in up if s.isdot(F[i])]
            if len(m)>1: m=[max(m,key=lambda i:bx[i][0])]
            if not m:
                r=max(up,key=lambda i:bx[i][0]+bx[i][2]); m=[i for i in up if bx[i][0]>=bx[r][0]-1 and bx[i][2]<=bx[r][2]+1]
            dot=m
        tone=[i for i in up if i not in dot]
        return {'tone':tone,'dot':dot,'below':low,'mark':idx}[part]
    def _targets(s,texts,part):
        """(glyph, contours) of the ready-made glyphs; (mark glyph, None) of marks set by anchors"""
        out={}
        for t in ([texts] if isinstance(texts,str) else texts):
            t=nfc(t); R=s.I.run(t); cl=sorted({g[4] for g in R})+[len(t)]
            for a,b in zip(cl,cl[1:]):
                c=nfd(t[a:b]); G=[g[0] for g in R if g[4]==a]
                if not any(x in c for x in TONES+D+BEL): continue
                if part=='dot' and D not in c or part=='below' and BEL not in c or part=='tone' and not any(x in c for x in TONES): continue
                M=[g for g in G if s.I.mark(g)]; B=[g for g in G if g not in M]
                k=s.split(B[0],c,part) if B else []
                if k: out[B[0]]=k
                for m in M:
                    kind='dot' if m in s.dots() else 'below' if s.T.box(s.T.flat(m)) and s.T.box(s.T.flat(m))[3]<.05*s.u and BEL in c else 'tone'
                    if part in(kind,'mark') or callable(part): out[(B[0] if B else None,m)]=None
        return out
    def put(s,g,C):
        adv=s.f['hmtx'][g][0]; vm=s.f['vmtx'][g] if 'vmtx' in s.f else None; y=getattr(s.f['glyf'][g],'yMax',0); s.T.store(g,C,g); s.f['hmtx'][g]=(adv,getattr(s.f['glyf'][g],'xMin',0) or 0)
        if vm: s.f['vmtx'][g]=(vm[0],vm[1]-(getattr(s.f['glyf'][g],'yMax',0)-y))
        s.dirty(g)
    def users(s,g): return [n for n in s.T.order if s.f['glyf'][n].isComposite() and any(c.glyphName==g for c in s.f['glyf'][n].components)]
    def edit(s,texts,part,fn,anchored=True):
        T=s._targets(texts,part); s.done.append((part,[k if isinstance(k,str) else k[1] for k in T]))
        if not T: raise ValueError('nothing to change for %r %s'%(texts,part))
        seen=set()
        for k,ids in T.items():
            g=k if isinstance(k,str) else k[1]
            if g in seen: continue
            seen.add(g); F=s.T.flat(g)
            if ids is None: s.put(g,fn(list(F))); continue
            for n in s.users(g): s.done.append(('also in',n))
            s.put(g,[c for i,c in enumerate(F) if i not in ids]+fn([F[i] for i in ids]))
    def redraw(s,texts,part,fn): s.edit(texts,part,fn)
    def xf(s,texts,part,sx=1,sy=1,skew=0,dx=0,dy=0,about='bottom'):
        def fn(C):
            b=s.T.box(C); x0=(b[0]+b[2])/2; y0={'bottom':b[1],'center':(b[1]+b[3])/2,'top':b[3]}[about]
            return [[(x0+(x-x0)*sx+(y-y0)*sy*skew+dx*s.u,y0+(y-y0)*sy+dy*s.u,o) for x,y,o in c] for c in C]
        s.edit(texts,part,fn)
    def move(s,texts,part,dx=0,dy=0):
        T=s._targets(texts,part); 
        if not T: raise ValueError('nothing to move for %r %s'%(texts,part))
        A={}; seen=set()
        for k,ids in T.items():
            if ids is None: A[k]=1; continue
            g=s.f['glyf'][k]; F=s.T.flat(k)
            if g.isComposite():                           # shift whole components when the part is made of them
                n=0; own=[]
                for c in g.components: m=len(s.T.flat(c.glyphName)); own.append(range(n,n+m)); n+=m
                if n==len(F) and all(set(r)<=set(ids) or not set(r)&set(ids) for r in own):
                    for c,r in zip(g.components,own):
                        if set(r) and set(r)<=set(ids): c.x+=round(dx*s.u); c.y+=round(dy*s.u); c.flags&=~0x200
                    old=s.f['hmtx'][k]; g.recalcBounds(s.f['glyf']); s.f['hmtx'][k]=(old[0],g.xMin); s.dirty(k); continue
            s.put(k,[[(x+dx*s.u,y+dy*s.u,o) for x,y,o in c] if i in ids else c for i,c in enumerate(F)])
        for b,m in A: s.anchor(b,m,dx,dy)
        s.done.append(('move',list(T)))
    def anchor(s,b,m,dx,dy):
        """shift the anchor of the letter b for the class of the mark m, in every rule that has both"""
        n=0; u=s.u
        for st in s.T.pos:
            if type(st).__name__=='MarkBasePos' and b in st.BaseCoverage.glyphs and m in st.MarkCoverage.glyphs:
                k=st.MarkArray.MarkRecord[st.MarkCoverage.glyphs.index(m)].Class; r=st.BaseArray.BaseRecord[st.BaseCoverage.glyphs.index(b)]; a=copy.deepcopy(r.BaseAnchor[k])
                if a is None: continue
                a.Format=1; [a.__dict__.pop(x,None) for x in ('AnchorPoint','XDeviceTable','YDeviceTable')]; a.XCoordinate+=round(dx*u); a.YCoordinate+=round(dy*u); r.BaseAnchor[k]=a; n+=1
        if not n: raise ValueError('no anchor for %s on %s'%(m,b))
        s.dirty()
    # ---- raised letters
    def bold(s,ch,d):
        g=s.name(('A' if ch=='ᴺ' else 'a')+ch) if False else s.I.cmap[ord(ch)]; F=s.T.flat(g); s.put(g,thick(F,d*s.u))
    def sup(s,ch,h=None,bottom=None,stroke=None,lsb=None,rsb=None,sx=1.0):
        """h: height in em, bottom: y of the foot, stroke: width of the stems; None = as now.  sx: extra width"""
        g=s.I.cmap[ord(ch)]; src=s.I.cmap[ord('N' if ch=='ᴺ' else 'n')]; old=s.T.box(s.T.flat(g)); F=s.T.flat(src); b=s.T.box(F); u=s.u; adv,_=s.f['hmtx'][g]
        h=(h*u if h else old[3]-old[1]); bot=bottom*u if bottom is not None else old[1]; k=h/(b[3]-b[1]); C=[[((x-b[0])*k*sx,(y-b[1])*k,o) for x,y,o in c] for c in F]
        if stroke: w=stem(C); C=thick(C,stroke*u-w)
        l=lsb*u if lsb is not None else old[0]; q=s.T.box(C); C=[[(x+l-q[0],y+bot-q[1],o) for x,y,o in c] for c in C]; q=s.T.box(C)
        r=rsb*u if rsb is not None else adv-old[2]; s.put(g,C); s.f['hmtx'][g]=(round(q[2]+r),round(q[0])); s.dirty(g); return stem(C)/u
    def shift_sup(s,ch,dy,dx=0): g=s.I.cmap[ord(ch)]; s.put(g,[[(x+dx*s.u,y+dy*s.u,o) for x,y,o in c] for c in s.T.flat(g)])
    # ---- room
    def _pair(s,t):
        a,b=t.split('|'); a,b=nfc(a),nfc(b); R=s.I.run(a+b); n=len(a); L=[g for g in R if g[4]<n]; Q=[g for g in R if g[4]>=n]; return a,b,L,Q
    def white(s,t):
        """distance of the ink left and right of | (0 = touches), em"""
        a,b,L,Q=s._pair(t); from_=lambda G:[s.I.put(g) for g in G]
        from shapely.ops import unary_union
        return unary_union(from_(L)).distance(unary_union(from_(Q)))/s.u
    def kern(s,texts,gap=.025,most=.2,part=None):
        """moves are written per letter pair; -> {text: value}"""
        from shapely.ops import unary_union; from shapely.affinity import translate
        out={}
        for t in ([texts] if isinstance(texts,str) else texts):
            a,b,L,Q=s._pair(t); X,Y=unary_union([s.I.put(g) for g in L]),unary_union([s.I.put(g) for g in Q]); v=0
            while X.distance(translate(Y,v*s.u,0))<gap*s.u and v<most: v+=.004
            if v>=most: raise ValueError('%s does not come clear within %.2f em'%(t,most))
            if v>0: s._kern(L,Q,round(v*s.u)); out[t]=round(v,3)
        s.done.append(('kern',out)); return out
    def kernv(s,texts,v):
        for t in ([texts] if isinstance(texts,str) else texts): a,b,L,Q=s._pair(t); s._kern(L,Q,round(v*s.u))
        s.done.append(('kern',texts,v))
    def _kern(s,L,Q,v):
        """last letter of L gets v more width before the glyphs of the first cluster of Q"""
        b=[g for g in L if not s.I.mark(g[0])][-1][0]; back=[g[0] for g in L[len(L)-[x[0] for x in L][::-1].index(b):]] ; c0=Q[0][4]; ahead=[g[0] for g in Q if g[4]==c0]
        f=s.f; t=f['GPOS'].table; LL=t.LookupList.Lookup; K=[i for r in t.FeatureList.FeatureRecord if r.FeatureTag=='kern' for i in r.Feature.LookupListIndex]
        sg=ot.SinglePos(); sg.Format=1; sg.Coverage=ot.Coverage(); sg.Coverage.glyphs=[b]; sg.ValueFormat=4; sg.Value=ValueRecord(); sg.Value.XAdvance=v
        l1=ot.Lookup(); l1.LookupType=1; l1.LookupFlag=0; l1.SubTable=[sg]; l1.SubTableCount=1; LL.append(l1); i1=len(LL)-1
        c=ot.ChainContextPos(); c.Format=3; cov=lambda g:(lambda q:(setattr(q,'glyphs',[g]),q)[1])(ot.Coverage())
        c.BacktrackCoverage=[]; c.InputCoverage=[cov(b)]; c.LookAheadCoverage=[cov(g) for g in back+ahead]; r=ot.PosLookupRecord(); r.SequenceIndex=0; r.LookupListIndex=i1; c.PosLookupRecord=[r]; c.PosCount=1
        c.BacktrackGlyphCount=0; c.InputGlyphCount=1; c.LookAheadGlyphCount=len(c.LookAheadCoverage)
        cur=getattr(s,'_look',None)
        if cur is None or cur[0] is not f:
            l2=ot.Lookup(); l2.LookupType=8; l2.LookupFlag=0; l2.SubTable=[]; LL.append(l2); i2=len(LL)-1; s._look=cur=(f,l2)
            if K:
                for r in t.FeatureList.FeatureRecord:
                    if r.FeatureTag=='kern' and i2 not in r.Feature.LookupListIndex: r.Feature.LookupListIndex.append(i2); r.Feature.LookupCount=len(r.Feature.LookupListIndex)
            else:
                import hyphen; hyphen.feature(f,i2)
        # one glyph may need several rules: the longest sequence first
        cur[1].SubTable.append(c); cur[1].SubTable.sort(key=lambda q:-len(q.LookAheadCoverage)); cur[1].SubTableCount=len(cur[1].SubTable); t.LookupList.LookupCount=len(LL); s.dirty()
def stem(C):
    """width of the upright strokes at mid height (middle value over several heights)"""
    from ink_area import poly; from shapely.geometry import LineString
    a=poly([[(x,y) for x,y,_ in dense(c)] for c in C]); b=a.bounds; W=[]
    for k in (.3,.38,.46,.54):
        y=b[1]+k*(b[3]-b[1]); q=a.intersection(LineString([(b[0]-9,y),(b[2]+9,y)])); W+=[g.length for g in getattr(q,'geoms',[q]) if g.length>0]
    W.sort(); return W[len(W)//2] if W else 0
def dense(c):
    """quadratic contour with implied points -> many points"""
    r=[]; n=len(c); P=[]
    for i,p in enumerate(c):
        q=c[(i+1)%n]; P.append(p)
        if not p[2] and not q[2]: P.append(((p[0]+q[0])/2,(p[1]+q[1])/2,1))
    k=next((i for i,p in enumerate(P) if p[2]),0); P=P[k:]+P[:k]+[P[k]]; i=0
    while i<len(P)-1:
        a=P[i]
        if P[i+1][2]: r.append(a); i+=1
        else:
            m,b=P[i+1],P[i+2]
            for j in range(8): t=j/8; v=1-t; r.append((v*v*a[0]+2*v*t*m[0]+t*t*b[0],v*v*a[1]+2*v*t*m[1]+t*t*b[1],1))
            i+=2
    return r
def thick(C,d,keep=True):
    """strokes d units thicker (thinner when negative); curves stay curves; the box stays"""
    import pathops
    if abs(d)<.5: return C
    p=pathops.Path(); pen=p.getPen()
    from fontTools.ttLib.tables._g_l_y_f import Glyph,GlyphCoordinates
    from array import array
    g=Glyph(); g.numberOfContours=len(C); co=[]; e=[]; fl=array('B')
    for c in C: co+=[(q[0],q[1]) for q in c]; fl.extend(q[2] for q in c); e.append(len(co)-1)
    g.coordinates=GlyphCoordinates(co); g.endPtsOfContours=e; g.flags=fl; g.draw(pen,None); p.simplify(fix_winding=True)
    s=pathops.Path(p); s.stroke(abs(d),pathops.LineCap.BUTT_CAP,pathops.LineJoin.MITER_JOIN,4); s.simplify(fix_winding=True)
    r=pathops.op(p,s,pathops.PathOp.UNION if d>0 else pathops.PathOp.DIFFERENCE,fix_winding=True); r.convertConicsToQuads(.2)
    from fontTools.pens.ttGlyphPen import TTGlyphPen; from fontTools.pens.cu2quPen import Cu2QuPen
    t=TTGlyphPen(None); r.draw(Cu2QuPen(t,.6,reverse_direction=False)); q=t.glyph(); co,e,fl=q.coordinates,q.endPtsOfContours,q.flags; out=[]; a=0
    for b in e: out.append([(co[i][0],co[i][1],fl[i]&1) for i in range(a,b+1)]); a=b+1
    out=[c for c in out if len(c)>2]
    if keep:
        from tone6 import Tool; x,y=Tool.box(C),Tool.box(out); kx=(x[2]-x[0])/(y[2]-y[0]); ky=(x[3]-x[1])/(y[3]-y[1]); out=[[(x[0]+(m-y[0])*kx,x[1]+(n-y[1])*ky,o) for m,n,o in c] for c in out]
    return out
