#!/usr/bin/env python3
"""ink_area.py: drawn ink of shaped text as shapely areas (font units)."""
import io,unicodedata as ud
import uharfbuzz as hb, pathops
from shapely.geometry import Polygon,MultiPolygon,box as sbox
from shapely.affinity import translate
from shapely.ops import unary_union
from fontTools.ttLib import TTFont
nfc=lambda s:ud.normalize('NFC',s); nfd=lambda s:ud.normalize('NFD',s)
class Ink:
    def __init__(s,src):
        if isinstance(src,TTFont): b=io.BytesIO(); src.save(b); data=b.getvalue()
        elif isinstance(src,bytes): data=src
        else: data=open(src,'rb').read()
        if data[:4]==b'wOF2': f=TTFont(io.BytesIO(data)); f.flavor=None; b=io.BytesIO(); f.save(b); data=b.getvalue()
        s.data=data; s.tt=TTFont(io.BytesIO(data),lazy=True); s.font=hb.Font(hb.Face(data)); s.u=s.font.face.upem; s.order=s.tt.getGlyphOrder(); s.cmap=s.tt.getBestCmap() or {}; s._p={}; s._r={}
        s.cls=s.tt['GDEF'].table.GlyphClassDef.classDefs if 'GDEF' in s.tt and s.tt['GDEF'].table.GlyphClassDef else {}
        s.gid={n:i for i,n in enumerate(s.order)}
    def conts(s,g,keep_rules=False):
        """flattened contours of glyph (id or name), without writing rules of ruled school hands"""
        if isinstance(g,str): g=s.gid[g]
        if (g,keep_rules) in s._r: return s._r[g,keep_rules]
        P=[]; fn=hb.DrawFuncs()
        def q(a,b,x,y,P):
            x0,y0=P[-1][-1]
            for i in range(1,7): t=i/6; v=1-t; P[-1].append((v*v*x0+2*v*t*a+t*t*x,v*v*y0+2*v*t*b+t*t*y))
        def c(a,b,c_,d,x,y,P):
            x0,y0=P[-1][-1]
            for i in range(1,9): t=i/8; v=1-t; P[-1].append((v**3*x0+3*v*v*t*a+3*v*t*t*c_+t**3*x,v**3*y0+3*v*v*t*b+3*v*t*t*d+t**3*y))
        fn.set_move_to_func(lambda x,y,P:P.append([(x,y)])); fn.set_line_to_func(lambda x,y,P:P[-1].append((x,y))); fn.set_quadratic_to_func(q); fn.set_cubic_to_func(c); fn.set_close_path_func(lambda P:None)
        s.font.draw_glyph(g,fn,P); P=[p for p in P if len(p)>2]
        if not keep_rules:
            adv=s.font.get_glyph_h_advance(g); bb=lambda p:(min(x for x,_ in p),min(y for _,y in p),max(x for x,_ in p),max(y for _,y in p))
            L=[p for p in P if adv>0 and bb(p)[3]-bb(p)[1]<.03*s.u and bb(p)[2]-bb(p)[0]>=.9*adv]
            if any(abs(bb(p)[1])<.03*s.u for p in L): P=[p for p in P if p not in L]
        s._r[g,keep_rules]=P; return P
    def area(s,g):
        if isinstance(g,str): g=s.gid[g]
        if g not in s._p: s._p[g]=poly(s.conts(g))
        return s._p[g]
    def run(s,t,feats=None):
        """[(glyph name, x, y, advance, cluster)]"""
        b=hb.Buffer(); b.add_str(t); b.guess_segment_properties(); hb.shape(s.font,b,feats or {}); x=0; r=[]
        for i,p in zip(b.glyph_infos,b.glyph_positions): r.append((s.order[i.codepoint],x+p.x_offset,p.y_offset,p.x_advance,i.cluster)); x+=p.x_advance
        return r
    def put(s,g): return translate(s.area(g[0]),g[1],g[2])
    def text(s,t,feats=None): return unary_union([s.put(g) for g in s.run(t,feats)])
    def adv(s,t): return sum(g[3] for g in s.run(t))
    def mark(s,n): return s.cls.get(n)==3
def poly(C):
    if not C: return Polygon()
    if len(C)>150 or len(C)>40 and sum(map(len,C))>2500:                                       # faces made of hundreds of little parts: parts drawn, less the parts cut out
        S=lambda c:sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(c,c[1:]+c[:1])); W=[(S(c),Polygon(c).buffer(0)) for c in C]; big=max(W,key=lambda w:abs(w[0]))[0]
        a=unary_union([q for w,q in W if w*big>0]); h=[q for w,q in W if w*big<0]
        if not h: return a
        h=unary_union(h); return a.difference(h).union(unary_union([q for w,q in W if w*big>0 and abs(w)<abs(big)/50 and h.contains(q)] or [Polygon()]))
    p=pathops.Path(); pen=p.getPen()
    for c in C:
        pen.moveTo(c[0]); [pen.lineTo(q) for q in c[1:]]; pen.closePath()
    try: p.simplify(fix_winding=False)
    except Exception: return unary_union([Polygon(c).buffer(0) for c in C])
    out=Polygon(); cur=[]; R=[]
    for v,a in p.segments:
        if v=='moveTo': cur=[a[0]]
        elif v=='lineTo': cur.append(a[0])
        elif v in('closePath','endPath'):
            if len(cur)>2: R.append(Polygon(cur).buffer(0))
        else: cur.append(a[-1])
    R.sort(key=lambda x:-x.area)
    if len(R)>60:                                        # many small parts: by depth of nesting
        from shapely.strtree import STRtree
        T=STRtree(R); d=[0]*len(R); q,i=T.query([r.representative_point() for r in R],predicate='within')
        for a,b in zip(q,i):
            if a!=b and R[b].area>R[a].area: d[a]+=1
        for k in range(max(d)+1):
            L=unary_union([r for r,x in zip(R,d) if x==k]); out=out.union(L) if k%2==0 else out.difference(L)
        return out
    for r in R: out=out.symmetric_difference(r)
    return out
