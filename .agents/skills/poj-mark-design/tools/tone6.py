#!/usr/bin/env python3
"""tone6.py FONT --out DST [--log J] [--redo ǎǒ]: tone 6 (caron) wherever the font has tone 5 (circumflex).

Every glyph that carries a circumflex on a letter of the orthography (ready-made letters, ô͘, their alternates, the combining mark) gets a twin with
the font's own caron in the place of the circumflex, and the twin stands beside it in every table (substitutions, contexts, classes, anchors,
kerning, metrics).  So all input orders, the dot of o͘, the raised n and the spacing work for tone 6 exactly as they do for tone 5.
Designers' own letters stay as they are, except where --redo or a capital in place of a small letter asks for a new one."""
import sys,json,argparse,copy,unicodedata as ud
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import Glyph,GlyphComponent,GlyphCoordinates
from fontTools.ttLib.tables import ttProgram,otTables as ot
from array import array
CIRC,CAR=0x302,0x30c
LET='aeioumnAEIOUMN'; PRE={'a':0x1ce,'e':0x11b,'i':0x1d0,'o':0x1d2,'u':0x1d4,'n':0x148,'A':0x1cd,'E':0x11a,'I':0x1cf,'O':0x1d1,'U':0x1d3,'N':0x147}
CI={'a':0xe2,'e':0xea,'i':0xee,'o':0xf4,'u':0xfb,'A':0xc2,'E':0xca,'I':0xce,'O':0xd4,'U':0xdb}
real=lambda s:getattr(s,'ExtSubTable',s)
class Tool:
    def __init__(s,f):
        s.f=f; s.g=f['glyf']; s.cm=f.getBestCmap(); s.u=f['head'].unitsPerEm; s.order=list(f.getGlyphOrder()); s.names=set(s.order); s.names0=set(s.order); s.hd(); s.log={'new':[],'note':[]}; s.T={}; s.base={}; s.kind={}; s.keep=set(); s._f={}; s._a={}; s.new=set()
        s.sub=[real(x) for l in (f['GSUB'].table.LookupList.Lookup if 'GSUB' in f and f['GSUB'].table.LookupList else []) for x in l.SubTable]
        s.pos=[real(x) for l in (f['GPOS'].table.LookupList.Lookup if 'GPOS' in f and f['GPOS'].table.LookupList else []) for x in l.SubTable]
    def hd(s):
        if 'LTSH' in s.f: [s.f['LTSH'].yPels.setdefault(n,1) for n in s.f.getGlyphOrder()]
        if 'hdmx' in s.f: 
            h=s.f['hdmx']; go=s.f.getGlyphOrder(); m=s.f['hmtx']
            h.hdmx={k:{n:(v._array[i] if i<len(v._array) else min(255,round(m[n][0]*k/s.f['head'].unitsPerEm))) for i,n in enumerate(go)} for k,v in h.hdmx.items() if hasattr(v,'_array')} or h.hdmx
    # ---- outlines: list of contours [(x,y,on)...]
    def flat(s,n):
        if n not in s._f:
            c,e,fl=s.g[n].getCoordinates(s.g) if s.g[n].numberOfContours else ([],[],[]); r=[]; a=0
            for b in e: r.append([(c[i][0],c[i][1],fl[i]&1) for i in range(a,b+1)]); a=b+1
            s._f[n]=[k for k in r if len(k)>1]
        return s._f[n]
    @staticmethod
    def box(C): X=[p[0] for c in C for p in c]; Y=[p[1] for c in C for p in c]; return (min(X),min(Y),max(X),max(Y)) if X else None
    @staticmethod
    def same(a,b,tol=1.6):
        if len(a)!=len(b): return None
        dx,dy=a[0][0]-b[0][0],a[0][1]-b[0][1]
        return (dx,dy) if all(abs(p[0]-q[0]-dx)<=tol and abs(p[1]-q[1]-dy)<=tol and p[2]==q[2] for p,q in zip(a,b)) else None
    def split(s,n,b):
        """contours of n -> (those of its letter b, the others, the shift of the letter, complete?)"""
        G=list(s.flat(n)); B=s.flat(b) if b else []; L=[]; sh=None; ok=True
        for c in B:
            hit=[(i,d) for i,k in enumerate(G) if len(k)==len(c) and (sh is None or abs(k[0][0]-c[0][0]-sh[0])<3 and abs(k[0][1]-c[0][1]-sh[1])<3) for d in [s.same(k,c)] if d and (sh is None or abs(d[0]-sh[0])<3 and abs(d[1]-sh[1])<3)]
            hit=[h for h in hit if abs(h[1][1])<.25*s.u]
            if hit: i,d=min(hit,key=lambda h:abs(h[1][0])+abs(h[1][1])); sh=sh or d; L.append(G.pop(i))
            else: ok=False
        return L,G,sh or (0,0),ok and bool(B)
    # ---- carriers
    def add(s,n,b,k):
        if n in s.T or n in s.names0302 and k!='mark': return False
        s.T[n]=None; s.base[n]=b; s.kind[n]=k; return True
    def find(s):
        cm=s.cm; s.names0302=set(); z='\u0131'
        s.dot={cm.get(0x358)}-{None}; s.low={cm.get(0x324)}-{None}
        lb={l:cm.get(0x131 if l=='i' else ord(l)) or cm.get(ord(l)) for l in LET}
        s.letters={}                       # glyph -> letter, plain letters with alternates and with the dot
        for l,n in lb.items():
            if n: s.letters.setdefault(n,(l,False))
        for l,c in (('u',0x1e73),('U',0x1e72)):
            if c in cm and lb[l]: s.letters.setdefault(cm[c],(l,False))
        if 0x69 in cm: s.letters.setdefault(cm[0x69],('i',False))
        s.add(cm[CIRC],None,'mark'); s.names0302.add(cm[CIRC])
        for l,c in CI.items():
            if c in cm: s.add(cm[c],lb[l],l)
        for r in range(6):
            ch=False
            for st in s.sub:
                t=type(st).__name__
                if t=='SingleSubst':
                    for a,b in st.mapping.items():
                        if a in s.dot and b not in s.dot and b!=a: s.dot.add(b); ch=True
                        if a in s.low and b not in s.low and b!=a: s.low.add(b); ch=True
                        if a in s.letters and b not in s.letters and b not in s.T and b not in s.dot: s.letters[b]=s.letters[a]; ch=True
                        if a in s.T and b!=a: s.up.setdefault(b,a)
                        if a in s.T and b not in s.T and b not in s.letters:
                            if s.kind[a]=='mark': s.names0302.add(b); ch|=s.add(b,None,'mark')
                            elif s.carries(b): ch|=s.add(b,st.mapping.get(s.base[a],s.base[a]),s.kind[a])
                elif t=='AlternateSubst':
                    for a,bb in st.alternates.items():
                        for j,b in enumerate(bb):
                            if a in s.letters and b not in s.letters and b not in s.T: s.letters[b]=s.letters[a]; ch=True
                            if a in s.T and b not in s.T and b not in s.letters:
                                if s.kind[a]=='mark': s.names0302.add(b); ch|=s.add(b,None,'mark')
                                elif s.carries(b):
                                    q=st.alternates.get(s.base[a],[]); ch|=s.add(b,q[j] if len(q)==len(bb) else s.base[a],s.kind[a])
                elif t=='LigatureSubst':
                    for a,L in st.ligatures.items():
                        for x in L:
                            q=[a]+x.Component; b=x.LigGlyph; T=[c for c in q if c in s.T]; o=[c for c in q if c not in s.T]
                            if any(c not in s.letters and c not in s.dot and c not in s.low for c in o): continue
                            k=[c for c in o if c in s.letters]
                            if not T and len(k)==1 and len(o)>1 and b not in s.letters and b not in s.T: s.letters[b]=(s.letters[k[0]][0],True); s.lig.setdefault((k[0],tuple(sorted(c for c in o if c!=k[0]))),b); ch=True
                            if len(T)==1 and b not in s.T and b not in s.letters:
                                m=s.kind[T[0]]
                                if m=='mark' and len(k)==1: ch|=s.add(b,k[0],s.letters[k[0]][0]); s.has[b]=len(o)>1 or s.letters[k[0]][1]
                                elif m!='mark' and not k: ch|=s.add(b,s.base[T[0]],m); s.has[b]=True
                elif t=='MultipleSubst':
                    pass
            if not ch: break
    def forms(s):
        """plain letter -> its drawings with the dot / the marks below; the set of those with the dot"""
        s.also={}; s.dotted=set()
        for (l,o),b in s.lig.items():
            s.also.setdefault(l,[]).append(b)
            if any(c in s.dot for c in o): s.dotted.add(b)
        for l,c in (('u',0x1e73),('U',0x1e72)):
            if c in s.cm and ord(l) in s.cm: s.also.setdefault(s.cm[ord(l)],[]).append(s.cm[c])
        for st in s.sub:
            if type(st).__name__=='SingleSubst':
                for a,b in st.mapping.items():
                    if a in s.dotted: s.dotted.add(b); s.also.setdefault(st.mapping.get(next((k for k,v in s.also.items() if a in v),None),'?'),[]).append(b)
    def bases(s):
        """an alternate of â stands on the same alternate of a"""
        for n,b in s.base.items():
            if not b or '.' not in n: continue
            x=n.split('.',1)[1]
            for q in (b.split('.')[0]+'.'+x, {'dotlessi':'i','uni0131':'i','i':'dotlessi'}.get(b.split('.')[0],'?')+'.'+x, b.split('.')[0].upper()+'.'+x, b.split('.')[0].lower()+'.'+x):
                if '.' not in b and q in s.names0: s.base[n]=q; break
    def rest(s,n):
        """contours of n that its sisters with other tones do not have"""
        best=None
        for a in ('circumflex','0302'):
            for t in {'circumflex':('acute','grave','macron','breve'),'0302':('0301','0300','0304','0306','030D')}[a]:
                m=n.replace(a,t)
                if m==n or m not in s.names0: continue
                G=list(s.flat(n)); K=[]
                for c in s.flat(m):
                    h=[i for i,k in enumerate(G) for d in [s.same(k,c)] if d and abs(d[0])<4 and abs(d[1])<4]
                    if h: K.append(G.pop(h[0]))
                if K and G and (best is None or len(G)<len(best[1])): best=(K,G)
        return best
    def carries(s,n): return bool(s.g[n].numberOfContours)
    # ---- the font's caron
    def spread(s,c): X=[p for k in c for p in k]; return s.box(c)
    def marks_of(s,n,b,tone_only=True):
        """the contours above the letter"""
        L,G,sh,ok=s.split(n,b)
        if not ok:
            t=s.box(s.flat(b)) if s.flat(b) else None
            if not t: return None
            G=[c for c in s.flat(n) if (s.box([c])[1]+s.box([c])[3])/2>t[3]+(0 if len(s.flat(n))>1 else 9e9)]
        else: t=s.box(s.flat(b))
        G=[c for c in G if (s.box([c])[1]+s.box([c])[3])/2>t[3]-.06*s.u]
        return G or None
    def refs(s):
        """per case: caron contours, and its place relative to the circumflex (dx of the middles, dy of the lower edges)"""
        cm=s.cm; s.K={}
        for case,pairs in (('low',(('e',0x11b,0xea),('a',0x1ce,0xe2),('o',0x1d2,0xf4),('u',0x1d4,0xfb),('s',0x161,0x15d),('c',0x10d,0x109),('z',0x17e,0x1e91))),('cap',(('E',0x11a,0xca),('S',0x160,0x15c),('C',0x10c,0x108),('Z',0x17d,0x1e90),('A',0x1cd,0xc2),('O',0x1d1,0xd4),('U',0x1d3,0xdb)))):
            best=None
            for l,k,c in pairs:
                if k not in cm or ord(l) not in cm or chr(k) in s.redo or cm[k]==cm.get(ord(l)): continue
                K=s.marks_of(cm[k],cm[ord(l)])
                if not K or not s.isvee(K): continue
                C=s.marks_of(cm[c],cm[ord(l)]) if c in cm else None
                kb=s.box(K); lb=s.box(s.flat(cm[ord(l)]))
                if C and not s.isvee(C):
                    q=s.box(C); d=((kb[0]+kb[2]-q[0]-q[2])/2,kb[1]-q[1])
                    if abs(d[0])<.1*s.u and abs(d[1])<.12*s.u: s.K[case]=(K,d,chr(k)); break
                if best is None: 
                    v='E' if case=='cap' else 'e'; V=s.marks_of(cm[CI[v]],cm[ord(v)]) if CI[v] in cm else None
                    if V: q=s.box(V); dy=(kb[1]-lb[3])-(q[1]-s.box(s.flat(cm[ord(v)]))[3]); best=(K,(0,dy if abs(dy)<.12*s.u else None),chr(k))
            if case not in s.K and best: s.K[case]=best
        for c in (CAR,0x2c7):
            if c in cm and s.flat(cm[c]) and s.isvee(s.flat(cm[c])): s.K.setdefault('low',(s.flat(cm[c]),(0,None),'U+%04X'%c)); break
        for a,b in (('low','cap'),('cap','low')):
            if a not in s.K and b in s.K: s.K[a]=(s.K[b][0],(0,None),s.K[b][2])
        s.log['caron from']={k:(v[2],[None if x is None else round(x/s.u,3) for x in v[1]]) for k,v in s.K.items()}
    def isvee(s,C):
        """points down: wider at the top than at the bottom"""
        P=[p for c in C for p in s.dense(c)]; y0,y1=min(p[1] for p in P),max(p[1] for p in P); h=y1-y0
        if h<=0: return False
        w=lambda a,b:(lambda X:max(X)-min(X) if X else 0)([p[0] for p in P if a<=(p[1]-y0)/h<=b]); return w(.75,1)>w(0,.25)
    @staticmethod
    def dense(c,k=8):
        r=[]
        for p,q in zip(c,c[1:]+c[:1]): r+=[(p[0]+(q[0]-p[0])*i/k,p[1]+(q[1]-p[1])*i/k) for i in range(k)]
        return r
    def caron(s,C,cap):
        """contours of a caron for the place of the circumflex contours C"""
        q=s.box(C); mx=(q[0]+q[2])/2; my=(q[1]+q[3])/2; r=s.K.get('cap' if cap else 'low')
        if r:
            K,(dx,dy),_=r; k=s.box(K); x=mx+dx-(k[0]+k[2])/2; y=q[1]+dy-k[1] if dy is not None else my-(k[1]+k[3])/2
            return [[(p[0]+x,p[1]+y,p[2]) for p in c] for c in K]
        return [[(2*mx-p[0],2*my-p[1],p[2]) for p in c] for c in C]
    # ---- drawing
    def store(s,n,C,like):
        g=Glyph(); g.numberOfContours=len(C); co=[]; e=[]; fl=array('B')
        for c in C: co+=[(round(p[0]),round(p[1])) for p in c]; fl.extend(p[2] for p in c); e.append(len(co)-1)
        g.coordinates=GlyphCoordinates(co); g.endPtsOfContours=e; g.flags=fl; g.program=ttProgram.Program(); g.program.fromBytecode(b''); s.put(n,g,like)
    def put(s,n,g,like):
        g.recalcBounds(s.g); s.g[n]=g; s.names.add(n); s._f.pop(n,None); f=s.f
        if n not in s.order: s.order.append(n)
        f['hmtx'][n]=(f['hmtx'][like][0],getattr(g,'xMin',0) or 0)
        if 'vmtx' in f: a,t=f['vmtx'][like]; f['vmtx'][n]=(a,t+(getattr(s.g[like],'yMax',0) or 0)-(getattr(g,'yMax',0) or 0))
        if 'hdmx' in f:
            for w in f['hdmx'].hdmx.values(): w[n]=w[like]
        if 'LTSH' in f: f['LTSH'].yPels[n]=f['LTSH'].yPels[like]
        s.new.add(n)
    def comp(s,parts,like,n):
        g=Glyph(); g.numberOfContours=-1; g.components=[]
        for i,(m,x,y,use) in enumerate(parts): c=GlyphComponent(); c.glyphName=m; c.x=round(x); c.y=round(y); c.flags=0x4|(0x200 if use else 0); g.components.append(c)
        s.put(n,g,like)
    def name(s,n):
        for a,b in (('circumflex','caron'),('uni0302','uni030C'),('0302','030C'),('Circumflex','Caron')):
            if a in n and n.replace(a,b) not in s.names: return n.replace(a,b)
        k=n+'.caron'; i=1
        while k in s.names: i+=1; k=n+'.caron%d'%i
        return k
    def helper(s,C):
        """a glyph for this caron shape; -> name, x, y"""
        for n,(D) in s.H.items():
            d=[s.same(a,b,.6) for a,b in zip(C,D)] if len(C)==len(D) else [None]
            if all(d) and all(abs(x[0]-d[0][0])<.6 and abs(x[1]-d[0][1])<.6 for x in d): return n,d[0][0],d[0][1]
        n='caron.t6'+('' if not s.H else '.%d'%len(s.H)); R=[[(round(p[0]),round(p[1]),p[2]) for p in c] for c in C]; s.store(n,R,s.cm[CIRC]); s.f['hmtx'][n]=(0,s.f['hmtx'][n][1]); s.H[n]=R; return n,0,0
    def twin(s,n):
        """draw the twin of n"""
        if s.T[n]: return s.T[n]
        k=s.kind[n]; b=s.base[n]; new=s.name(n); cap=k.isupper() if k!='mark' else ('case' in n or 'cap' in n.lower()); g=s.g[n]
        if s.pixel and (s.pixel!='flip' or k!='mark' and k.isupper() and s.flat(n) and abs(s.box(s.flat(n))[3]-849)<3):
            C=s.chart(n,b,k) if s.pixel=='chart' else s.flip(s.flat(n)) if s.pixel=='flip' else s.swap(s.flat(n))
            if C: s.store(new,C,n); s.T[n]=new; s.paint(n,new); return new
            if s.pixel=='chart' and k!='mark': return None
        if k=='mark':
            C=s.flat(n)
            if not C: s.comp([],n,new) if False else s.store(new,[],n); s.T[n]=new; return new
            s.store(new,s.caron(C,cap) if not s.solid(C) else C,n); s.T[n]=new; return new
        if g.isComposite():
            P=[]; hit=0
            for c in g.components:
                m=c.glyphName
                if hasattr(c,'transform') or c.flags&0x2==0 and not hasattr(c,'x'): P=None; break
                if m in s.T and s.kind[m]=='mark' and s.flat(m):
                    q=[[(p[0]+c.x,p[1]+c.y,p[2]) for p in z] for z in s.flat(m)]; h,x,y=s.helper(s.caron(q,cap)); P.append((h,x,y,0)); hit+=1; continue
                if m not in s.T and 'circumflex' in m and len(s.flat(m))>1: s.T[m]=None; s.base[m]=b; s.kind[m]=k
                if m in s.T and s.kind[m]!='mark' and not s.twin(m): P=None; break
                if m in s.T and s.kind[m]!='mark': P.append((s.T[m],c.x,c.y,c.flags&0x200)); hit+=1
                else: P.append((m,c.x,c.y,c.flags&0x200))
            if P and hit==1: s.comp(P,n,new); s.T[n]=new; return new
        if any(x in n for x in ('.rotat','.pojrot','.vrt2','.rot')) and n in s.up:      # turned for vertical lines
            u=s.up[n]; t=s.twin(u) if u in s.T else None; q=s.turn(u,n) if t else None
            if q: s.store(new,[[(p[1]+q[0],-p[0]+q[1],p[2]) for p in c] for c in s.flat(t)],n); s.T[n]=new; return new
            s.log['note'].append('%s: HARD turned'%n); return None
        L,G,sh,ok=s.split(n,b); B=s.flat(b); bb=b
        if s.solid(s.flat(n)): s.store(new,s.flat(n),n); s.log['note'].append('%s: plain block, copied'%n); s.T[n]=new; return new
        if s.has.get(n) or not ok:                       # drawn on another form of the letter: with the dot, with the marks below
            for q in s.also.get(b,[]):
                L2,G2,sh2,ok2=s.split(n,q)
                if ok2 and G2 and len(L2)>(len(L) if ok else 0): L,G,sh,ok,bb=L2,G2,sh2,ok2,q
        dotted=bb in s.dotted; D=[]
        if ok and G and s.has.get(n) and not dotted:     # the dot of o͘
            dg=s.flat(s.cm[0x358]) if 0x358 in s.cm else []
            m=[c for c in G if len(dg)==1 and s.same(c,dg[0])]
            D=m if len(m)==1 else [max(G,key=lambda c:s.box([c])[0]+s.box([c])[2])] if len(G)>1 else []; G=[c for c in G if c not in D]
        G2=[c for c in G if (s.box([c])[1]+s.box([c])[3])/2>s.box(B)[1]+.5*(s.box(B)[3]-s.box(B)[1])] if B else []; low=[c for c in G if c not in G2]
        if ok and G2 and s.box(G2)[2]-s.box(G2)[0]>.06*s.u:
            V=s.caron(G2,cap); h,x,y=s.helper(V)
            dg=s.flat(s.cm[0x358]) if 0x358 in s.cm else []; dd=s.same(D[0],dg[0]) if len(D)==1 and len(dg)==1 else None
            if not D and not low: s.comp([(bb,sh[0],sh[1],True),(h,x,y,False)],n,new)
            elif dd and not low: s.comp([(bb,sh[0],sh[1],True),(h,x,y,False),(s.cm[0x358],dd[0],dd[1],False)],n,new)
            else: s.store(new,L+V+D+low,n)
            s.where[new]=(s.box(G2),s.box(V))
        else:
            q=s.rest(n)
            if q and B and s.box(q[1])[2]-s.box(q[1])[0]>.06*s.u and (s.box(q[1])[1]+s.box(q[1])[3])/2>s.box(B)[3]-.05*(s.box(B)[3]-s.box(B)[1]):
                V=s.caron(q[1],cap); s.store(new,q[0]+V,n); s.where[new]=(s.box(q[1]),s.box(V)); s.T[n]=new; return new
            C=s.marks_of(n,b) if B else None
            if not C:                                    # a letter drawn anew under its mark: the mark is what stands on top
                X=s.flat(n); h=s.box(X)[3]; C=[c for c in X if s.box([c])[1]>.6*h]; r=[c for c in X if c not in C]
                if not C or not r or s.box(r)[3]<.45*h or s.box(C)[2]-s.box(C)[0]>.9*(s.box(r)[2]-s.box(r)[0])+.2*s.u: C=None
            if C and s.has.get(n):
                r=max(C,key=lambda c:s.box([c])[0]+s.box([c])[2]); C=[c for c in C if c is not r] if len(C)>1 else None
            if C and s.box(C)[2]-s.box(C)[0]>.06*s.u: V=s.caron(C,cap); s.store(new,[c for c in s.flat(n) if c not in C]+V,n); s.log['note'].append('%s: letter drawn otherwise than %s'%(n,b)); s.where[new]=(s.box(C),s.box(V))
            else: s.log['note'].append('%s: HARD ok=%s rest=%d'%(n,ok,len(G))); return None
        s.T[n]=new; return new
    def solid(s,C):
        """placeholder faces (blocks, flowing bars): nothing on top that reads as an accent"""
        return s.block
    def turn(s,u,n):
        """shift of the glyph n that is u turned to the right by 90 degrees"""
        a,b=s.flat(u),s.flat(n)
        if not a or not b: return None
        x,y=s.box(a),s.box(b); w=lambda q:(q[2]-q[0],q[3]-q[1]); 
        if abs(w(x)[0]-w(y)[1])>6 or abs(w(x)[1]-w(y)[0])>6: return None
        return (y[0]-x[1],y[3]+x[0])
    def flip(s,C,cut=664,top=849):
        """DotGothic16: the three pixel rows of the circumflex upside down"""
        from ink_area import poly
        from shapely.geometry import box; from shapely.affinity import scale; from shapely.ops import unary_union
        a=poly([[(x,y) for x,y,_ in c] for c in C]); up=a.intersection(box(-999,cut,3000,3000)); lo=a.intersection(box(-999,-999,3000,cut)); lo=unary_union([p for p in getattr(lo,'geoms',[lo]) if p.bounds[3]-p.bounds[1]>15])
        return s.rings(unary_union([scale(up,1,-1,origin=(0,(cut+top)/2)),lo]))
    def ar(s,n):
        from ink_area import poly
        if n not in s._a: s._a[n]=poly([[(x,y) for x,y,_ in c] for c in s.flat(n)]).buffer(0)
        return s._a[n]
    def chart(s,n,b,k):
        """charts: the cells of ě that differ from e, laid over the cells of the circumflex"""
        from shapely.geometry import box; from shapely.affinity import translate; from shapely.ops import unary_union
        cm=s.cm; cap=k!='mark' and k.isupper(); e,c5,c6=(0x45,0xca,0x11a) if cap else (0x65,0xea,0x11b)
        if k=='mark' or not all(x in cm for x in (e,c5,c6)): return None
        if s.has.get(n): b=next((q for q in s.also.get(b,[]) if q in s.dotted),b) if any(x in n for x in ('0358',)) else next((q for q in s.also.get(b,[]) if q not in s.dotted),b)
        D=lambda p,q:(lambda d:unary_union([g for g in getattr(d,'geoms',[d]) if g.area>30]))(s.ar(p).symmetric_difference(s.ar(q)).buffer(-1.5).buffer(1.5)).bounds
        A,B2,N=D(cm[c5],cm[e]),D(cm[c6],cm[e]),D(n,b)
        if not A or not B2 or not N: return None
        d=((N[0]+N[2]-A[0]-A[2])/2,N[3]-A[3]); w=abs((N[2]-N[0])-(A[2]-A[0]))
        if w>12 or abs((N[3]-N[1])-(A[3]-A[1]))>12:          # look for the circumflex cell by cell
            from shapely import prepare
            pt=next(v for q,v in (('Micro 5',150),('Jersey 10',75),('Jersey 15',50),('Jersey 20',37.5),('Jersey 25',30),('Jacquard 12',60),('Jacquard 24',30),('Jacquarda',77)) if s.fam.startswith(q)); pb=box(*A); P=s.ar(cm[c5]).intersection(pb); best=(9e9,None); ok=[]; T0=s.ar(n)
            for i in range(-12,13):
                for j in range(-8,9):
                    x,y=i*pt,j*pt; q=translate(pb,x,y); v=T0.intersection(q).symmetric_difference(translate(P,x,y)).area
                    if v<best[0]: best=(v,(x,y))
                    if v<.03*pb.area: ok.append((-y,abs(x),(x,y)))
            if best[0]>.03*pb.area: s.log['note'].append('%s: HARD chart, no circumflex found (%.2f)'%(n,best[0]/pb.area)); return None
            d=min(ok)[2]
        R=box(min(A[0],B2[0]),min(A[1],B2[1]),max(A[2],B2[2]),max(A[3],B2[3])); r=translate(R,*d)
        return s.rings(s.ar(n).difference(r).union(translate(s.ar(cm[c6]).intersection(R),*d)).buffer(.6,join_style=2).buffer(-.6,join_style=2))
    def rings(s,r):
        out=[]
        for p in getattr(r,'geoms',[r]):
            if not hasattr(p,'exterior'): continue
            for ring,cw in [(p.exterior,True)]+[(i,False) for i in p.interiors]:
                q=list(ring.simplify(.5).coords)[:-1]; out.append([(x,y,1) for x,y in (q if ring.is_ccw!=cw else q[::-1])])
        return out
    def swap(s,C):
        """pixel faces: the circumflex is one cell over two; put the two over the one"""
        P=s.pixel; bx=[s.box([c]) for c in C]; tol=.02*s.u
        if P=='holes':                                    # chart with dark cells left out: the holes are the empty cells
            p=150; H={(round((b[0]-10)/p),round((b[1]+150)/p)):i for i,b in enumerate(bx) if b[2]-b[0]<200 and b[3]-b[1]<200}; big=[b for b in bx if b[2]-b[0]>200]
            if not H or any(b[0]<0 for b in big): return None
            for r in range(max(k[1] for k in H),2,-1):
                for c in range(min(k[0] for k in H)-1,max(k[0] for k in H)+2):
                    d=lambda x,y:(x,y) not in H
                    if d(c,r) and d(c-1,r-1) and d(c+1,r-1) and not d(c,r-1) and not (d(c-1,r) or d(c+1,r)):
                        out=[list(k) for k in C]
                        for k,dy in (((c-1,r),-p),((c+1,r),-p),((c,r-1),p)): out[H[k]]=[(q[0],q[1]+dy,q[2]) for q in C[H[k]]]
                        return out
            return None
        ys=sorted({b[1] for b in bx},reverse=True)
        for a,b in zip(ys,ys[1:]):
            up=[i for i,x in enumerate(bx) if x[1]==a]; dn=[i for i,x in enumerate(bx) if x[1]==b]
            for i in up:
                m=(bx[i][0]+bx[i][2])/2; L=[j for j in dn if bx[j][2]<m]; R=[j for j in dn if bx[j][0]>m]
                if not L or not R: continue
                l,r=max(L,key=lambda j:bx[j][2]),min(R,key=lambda j:bx[j][0])
                if abs((bx[l][0]+bx[r][2])/2-m)>tol or any(j not in (i,) and bx[l][0]<=(bx[j][0]+bx[j][2])/2<=bx[r][2] for j in up): continue
                h=a-b; return [[(q[0],q[1]+(h if k in(l,r) else -h if k==i else 0),q[2]) for q in c] for k,c in enumerate(C)]
        return None
    # ---- colour
    def paint(s,a,b,parts=None):
        """colours of the twin b of a: those of the letter and of the font's caron; or (pixel faces) those of a drawn on b"""
        f=s.f
        if 'COLR' not in f: return
        c=f['COLR']
        if c.version==0:
            if a not in c.ColorLayers or not parts: return
            from fontTools.ttLib.tables.C_O_L_R_ import LayerRecord
            out=[]
            for m,x,y in parts:
                for l in c.ColorLayers.get(m,[]):
                    k='%s.%s.t6'%(b,l.name); j=1
                    while k in s.names: j+=1; k='%s.%s.t6%d'%(b,l.name,j)
                    s.store(k,[[(q[0]+x,q[1]+y,q[2]) for q in z] for z in s.flat(l.name)],b); out.append(LayerRecord(k,l.colorID))
            c.ColorLayers[b]=out; return
        B=c.table.BaseGlyphList; R={r.BaseGlyph:r.Paint for r in B.BaseGlyphPaintRecord}
        if a not in R: return
        def ex(m,x,y):
            if m in R or not s.g[m].isComposite(): return [(m,x,y)]
            return [q for k in s.g[m].components for q in ex(k.glyphName,k.x+x,k.y+y)]
        if parts: parts=[q for k in parts for q in ex(*k)]
        if parts and all(m in R for m,x,y in parts):
            L=c.table.LayerList; n0=len(L.Paint)
            for m,x,y in parts:
                g=ot.Paint(); g.Format=11; g.Glyph=m
                if x or y: t=ot.Paint(); t.Format=14; t.Paint=g; t.dx=round(x); t.dy=round(y); g=t
                L.Paint.append(g)
            L.LayerCount=len(L.Paint); p=ot.Paint(); p.Format=1; p.NumLayers=len(parts); p.FirstLayerIndex=n0
        else:
            p=copy.deepcopy(R[a]); st=[p]; K=set()
            while st:
                q=st.pop()
                if getattr(q,'Glyph',None)==a: q.Glyph=b; K.add(1)
                st+=[getattr(q,k) for k in ('Paint','SourcePaint','BackdropPaint') if getattr(q,k,None) is not None]
            if not K: s.log['note'].append('colour of %s not made'%b); return
        r=ot.BaseGlyphPaintRecord(); r.BaseGlyph=b; r.Paint=p; B.BaseGlyphPaintRecord.append(r); B.BaseGlyphCount=len(B.BaseGlyphPaintRecord)
        s.log.setdefault('coloured',[]).append(b)
    def colourfix(s):
        """the colours of all twins, once they are drawn"""
        if 'COLR' not in s.f or s.pixel: return
        ck=s.cm.get(CAR)
        for a,b in s.T.items():
            if not b or b not in s.new: continue
            k=s.kind[a]; g=s.g[b]
            if k=='mark' or not g.isComposite() or ck is None: s.log['note'].append('no colour for %s'%b) if k!='mark' else None; continue
            parts=[]
            for c in g.components:
                m=c.glyphName
                if m in s.H: x,y=s.box(s.flat(m)),s.box(s.flat(ck)); parts.append((ck,c.x+(x[0]+x[2]-y[0]-y[2])/2,c.y+x[1]-y[1]))
                else: parts.append((m,c.x,c.y))
            s.paint(a,b,parts)
        f=s.f
        if f['COLR'].version: f['COLR'].table.BaseGlyphList.BaseGlyphPaintRecord.sort(key=lambda r:s.order.index(r.BaseGlyph))
    # ---- the tables
    def run(s,redo=''):
        f=s.f; s.redo=set(redo); s.H={}; s.lig={}; s.has={}; s.up={}; s.where={}; s.block=False; s.find(); s.bases(); s.forms(); cm=s.cm
        fam=str(f['name'].getDebugName(1)) if 'name' in f else ''; s.fam=fam; s.block=fam.startswith(('Flow ','Redacted')); s.pixel='chart' if 'Charted' in fam else 'flip' if fam.startswith('DotGothic16') else 'dots' if fam.startswith(('Workbench','Sixtyfour','Doto')) else None
        s.refs()
        # letters that are there already
        old={}
        for l,c in PRE.items():
            if c in cm and chr(c) not in s.redo and l in CI and CI[l] in cm: old[cm[CI[l]]]=cm[c]
        if CAR in cm and '\u030c' not in s.redo: old[cm[CIRC]]=cm[CAR]
        for l in 'nN':
            if PRE[l] in cm and chr(PRE[l]) not in s.redo:
                for n in s.T:
                    if s.kind[n]==l and s.base[n]==cm.get(ord(l)) and not s.has.get(n): old.setdefault(n,cm[PRE[l]]); break
        if '\u0358' not in s.redo:                       # ready-made ǒ͘ and others that the font has
            for r in range(2):
                for st in s.sub:
                    if type(st).__name__!='LigatureSubst': continue
                    have={(a,)+tuple(x.Component):x.LigGlyph for a,L in st.ligatures.items() for x in L}
                    for q,o in have.items():
                        if o in s.T and o not in old and any(c in old for c in q):
                            w=have.get(tuple(old.get(c,c) for c in q))
                            if w and w!=o and w not in s.T: old[o]=w
        s.old=old
        for n,t in old.items():
            if n in s.T and t not in s.T: s.T[n]=t
        for n in list(s.T): s.twin(n)
        s.colourfix()
        T={a:b for a,b in s.T.items() if b}; s.TT=T; s.fresh={b for b in T.values() if b in s.new}
        f.setGlyphOrder(s.order); s.g.glyphOrder=s.order
        if hasattr(f,'_reverseGlyphOrderDict'): f._reverseGlyphOrderDict={}
        s.gid={n:i for i,n in enumerate(s.order)}
        # cmap
        put={}
        if T.get(cm[CIRC]) in s.fresh: put[CAR]=T[cm[CIRC]]
        for l,c in PRE.items():
            w=T.get(cm.get(CI.get(l))) if l in CI else next((T[n] for n in T if s.kind[n]==l and s.base[n]==cm.get(ord(l)) and not s.has.get(n)),None)
            if w in s.fresh: put[c]=w
            elif c not in cm: s.log['note'].append('no ready-made '+chr(c))
        for t in f['cmap'].tables:
            if t.isUnicode() and t.format!=14: 
                for c,n in put.items(): t.cmap[c]=n
        s.log['new']=sorted(chr(c) for c in put); s.log['glyphs']=len(s.new); s.log['twins']=len(T); s.log['hard']=[n for n in s.T if not s.T[n]]
        s.tables(T); return s.log
    def cov(s,c,T,extra=None):
        if c is None: return
        h=set(c.glyphs); a=[T[x] for x in c.glyphs if x in T and T[x] not in h]
        if a: c.glyphs=sorted(h|set(a),key=s.gid.get)
    def cls(s,c,T):
        if c is None: return
        for a,b in T.items():
            if a in c.classDefs and b not in c.classDefs: c.classDefs[b]=c.classDefs[a]
    def ctx(s,st,T):
        F=st.Format; ch=type(st).__name__.startswith('Chain')
        if F==3:
            for k in ('BacktrackCoverage','InputCoverage','LookAheadCoverage','Coverage'):
                v=getattr(st,k,None)
                for c in (v if isinstance(v,list) else []): s.cov(c,T)
        elif F==2:
            for k in ('BacktrackClassDef','InputClassDef','LookAheadClassDef','ClassDef'): s.cls(getattr(st,k,None),T)
            s.cov(st.Coverage,T)
        elif F==1:
            nm=[k for k in vars(st) if k.endswith('RuleSet')][0]; R=dict(zip(st.Coverage.glyphs,getattr(st,nm)))
            for rs in R.values():
                if rs is None: continue
                kr=[k for k in vars(rs) if k.endswith('Rule')][0]; L=getattr(rs,kr); add=[]
                for r in L:
                    seq=[k for k in ('Backtrack','Input','LookAhead') if getattr(r,k,None)]
                    if any(x in T for k in seq for x in getattr(r,k)):
                        q=copy.deepcopy(r); [setattr(q,k,[T.get(x,x) for x in getattr(q,k)]) for k in seq]; add.append(q)
                L[:0]=add
            for a in list(R):
                if a in T and T[a] not in R: R[T[a]]=copy.deepcopy(R[a])
            st.Coverage.glyphs=sorted(R,key=s.gid.get); setattr(st,nm,[R[g] for g in st.Coverage.glyphs])
    def tables(s,T):
        f=s.f; N={a:b for a,b in T.items() if b in s.new}       # new glyphs only: kerning of the designer's own letters stays
        carry=set(T)
        def out(x): return T.get(x) if x in carry else x
        for st in s.sub:
            t=type(st).__name__
            if t=='SingleSubst':
                for a,b in list(st.mapping.items()):
                    if a in T and T[a] not in st.mapping and out(b): st.mapping[T[a]]=out(b)
            elif t=='AlternateSubst':
                for a,b in list(st.alternates.items()):
                    if a in T and T[a] not in st.alternates and all(out(x) for x in b): st.alternates[T[a]]=[out(x) for x in b]
            elif t=='MultipleSubst':
                for a,b in list(st.mapping.items()):
                    if a in T and T[a] not in st.mapping and all(out(x) for x in b): st.mapping[T[a]]=[out(x) for x in b]
            elif t=='LigatureSubst':
                have={(a,)+tuple(x.Component) for a,L in st.ligatures.items() for x in L}; bad={}
                for a,L in list(st.ligatures.items()):
                    for x in list(L):
                        q=(a,)+tuple(x.Component)
                        if x.LigGlyph not in T or not any(c in T for c in q): continue
                        w=tuple(T.get(c,c) for c in q)
                        if w in have:
                            for y in st.ligatures[w[0]]:
                                if tuple(y.Component)==w[1:] and T[x.LigGlyph] in s.new and list(w[1:])!=list(x.Component): y.LigGlyph=T[x.LigGlyph]
                            continue
                        y=ot.Ligature(); y.Component=list(w[1:]); y.LigGlyph=T[x.LigGlyph]; y.CompCount=len(w); have.add(w); st.ligatures.setdefault(w[0],[]).append(y); st.ligatures[w[0]].sort(key=lambda z:-len(z.Component))
            elif t in('ContextSubst','ChainContextSubst'): s.ctx(st,T)
        for st in s.pos:
            t=type(st).__name__
            if t=='SinglePos':
                c=st.Coverage
                if st.Format==1: s.cov(c,N)
                else:
                    V=dict(zip(c.glyphs,st.Value)); [V.setdefault(b,copy.deepcopy(V[a])) for a,b in N.items() if a in V]; c.glyphs=sorted(V,key=s.gid.get); st.Value=[V[g] for g in c.glyphs]; st.ValueCount=len(V)
            elif t=='PairPos':
                if st.Format==1:
                    R=dict(zip(st.Coverage.glyphs,st.PairSet))
                    for ps in R.values():
                        h={r.SecondGlyph:r for r in ps.PairValueRecord}; add=[]
                        for a,b in N.items():
                            if a in h and b not in h: r=copy.copy(h[a]); r.SecondGlyph=b; add.append(r)
                        if add: ps.PairValueRecord=sorted(ps.PairValueRecord+add,key=lambda r:s.gid[r.SecondGlyph])
                    for a,b in N.items():
                        if a in R and b not in R: R[b]=copy.deepcopy(R[a])
                    st.Coverage.glyphs=sorted(R,key=s.gid.get); st.PairSet=[R[g] for g in st.Coverage.glyphs]; st.PairSetCount=len(R)
                else: s.cov(st.Coverage,N); s.cls(st.ClassDef1,N); s.cls(st.ClassDef2,N)
            elif t=='CursivePos':
                R=dict(zip(st.Coverage.glyphs,st.EntryExitRecord)); [R.setdefault(b,R[a]) for a,b in T.items() if a in R]; st.Coverage.glyphs=sorted(R,key=s.gid.get); st.EntryExitRecord=[R[g] for g in st.Coverage.glyphs]
            elif t in('MarkBasePos','MarkMarkPos','MarkLigPos'):
                mc,ma,bc,ba,br=(st.MarkCoverage,st.MarkArray,st.BaseCoverage,st.BaseArray,'BaseRecord') if t=='MarkBasePos' else (st.Mark1Coverage,st.Mark1Array,st.Mark2Coverage,st.Mark2Array,'Mark2Record') if t=='MarkMarkPos' else (st.MarkCoverage,st.MarkArray,st.LigatureCoverage,st.LigatureArray,'LigatureAttach')
                for c,o,k in ((mc,ma,'MarkRecord'),(bc,ba,br)):
                    R=dict(zip(c.glyphs,getattr(o,k))); [R.setdefault(b,copy.deepcopy(R[a])) for a,b in T.items() if a in R]; c.glyphs=sorted(R,key=s.gid.get); setattr(o,k,[R[g] for g in c.glyphs]); setattr(o,k.replace('Record','Count') if k!='LigatureAttach' else 'LigatureCount',len(R))
            elif t in('ContextPos','ChainContextPos'): s.ctx(st,T)
        if 'GDEF' in f:
            d=f['GDEF'].table; s.cls(d.GlyphClassDef,T); s.cls(getattr(d,'MarkAttachClassDef',None),T)
            for n in s.H:
                if d.GlyphClassDef: d.GlyphClassDef.classDefs.pop(n,None)
            if getattr(d,'MarkGlyphSetsDef',None): [s.cov(c,T) for c in d.MarkGlyphSetsDef.Coverage]
        if 'kern' in f:
            for k in f['kern'].kernTables:
                if not hasattr(k,'kernTable'): continue
                t=k.kernTable
                for (a,b),v in list(t.items()):
                    for p in ((N.get(a),b),(a,N.get(b)),(N.get(a),N.get(b))):
                        if None not in p and len(t)<10920: t.setdefault(p,v)      # a table of this kind holds no more pairs
def place(f,b,m):
    """offset of the mark m on the letter b by the last base rule that has both"""
    r=None
    for l in f['GPOS'].table.LookupList.Lookup if 'GPOS' in f and f['GPOS'].table.LookupList else []:
        for st in l.SubTable:
            st=real(st)
            if type(st).__name__=='MarkBasePos' and b in st.BaseCoverage.glyphs and m in st.MarkCoverage.glyphs:
                k=st.MarkArray.MarkRecord[st.MarkCoverage.glyphs.index(m)]; a=st.BaseArray.BaseRecord[st.BaseCoverage.glyphs.index(b)].BaseAnchor[k.Class]
                if a: r=(a.XCoordinate-k.MarkAnchor.XCoordinate,a.YCoordinate-k.MarkAnchor.YCoordinate); break
    return r
def ready_n(f,t):
    """ready-made ň Ň from the letter and the mark, where the font has no such letter and sets the caron by anchors"""
    import io,uharfbuzz as hb
    cm=f.getBestCmap(); done=[]; done0=[]
    for l in 'nNaeiouAEIOU':
        c=PRE[l]
        if c in cm or CAR not in cm or ord(l) not in cm: continue
        if not done0: b=io.BytesIO(); f.save(b); done0.append((hb.Font(hb.Face(b.getvalue())),list(f.getGlyphOrder())))
        F,go0=done0[0]; B=hb.Buffer(); B.add_str(l+chr(CAR)); B.guess_segment_properties(); hb.shape(F,B); G=[go0[i.codepoint] for i in B.glyph_infos]; P=B.glyph_positions
        if len(G)==1 and G[0]!='.notdef':                 # the font joins the two by a rule: the same glyph for the ready-made character
            for tb in f['cmap'].tables:
                if tb.isUnicode() and tb.format!=14: tb.cmap[c]=G[0]
            cm=f.getBestCmap(); done.append(chr(c)); continue
        if len(G)!=2 or G[0]!=cm[ord(l)] and l!='i' or P[1].x_advance: t.log['note'].append('ready %s: %s'%(l,G)); continue
        x=P[0].x_advance+P[1].x_offset; y=P[1].y_offset; n={'n':'ncaron','N':'Ncaron','e':'ecaron','E':'Ecaron'}.get(l,'uni%04X'%c)
        while n in t.names: n+='.t6'
        if not place(f,G[0],G[1]): t.log['note'].append('ready %s: no anchor'%l); continue
        t.comp([(G[0],0,0,True),(G[1],x,y,False)],G[0],n); new={G[0]:n}; t.paint(G[0],n,[(G[0],0,0),(G[1],x,y)])
        for st in t.sub:                                   # its small capital and other forms
            if type(st).__name__=='SingleSubst' and G[0] in st.mapping:
                a=st.mapping[G[0]]
                if a in new: continue
                q=place(f,a,G[1])
                if q:
                    k=n+'.'+(a.split('.',1)[1] if '.' in a else a)
                    while k in t.names: k+='.t6'
                    t.comp([(a,0,0,True),(G[1],q[0],q[1],False)],a,k); new[a]=k
        f.setGlyphOrder(t.order); t.g.glyphOrder=t.order; f._reverseGlyphOrderDict={}; t.gid={g:i for i,g in enumerate(t.order)}
        for st in t.sub:
            k=type(st).__name__
            if k=='SingleSubst':
                for a,b2 in list(st.mapping.items()):
                    if a in new and b2 in new: st.mapping[new[a]]=new[b2]
            elif k in('ContextSubst','ChainContextSubst'): t.ctx(st,{a:b2 for a,b2 in new.items()})
        sub,t.sub=t.sub,[]; keep=t.new; t.new=set(new.values()); t.tables(new); t.sub=sub; t.new=keep|t.new
        for tb in f['cmap'].tables:
            if tb.isUnicode() and tb.format!=14: tb.cmap[c]=n
        cm=f.getBestCmap(); done.append(chr(c))
    return done
def check(I,u):
    """tone 6 against tone 5 in every letter: [(text, what, value)]"""
    from ink_area import nfc
    r=[]; z='\u0131'; D='\u0358'
    for l in LET:
        bt=z if l=='i' and 0x131 in I.cmap else l; B=I.text(bt)
        for d in ('',D) if l in 'oO' else ('',):
            a,b=nfc(l+chr(CAR))+d,nfc(l+chr(CIRC))+d; ga=I.run(a)
            if any(g[0]=='.notdef' for g in ga): r.append((a,'notdef',0)); continue
            BB=I.text(l+d) if d else B
            if BB.is_empty: continue
            def m(t):
                M=I.text(t).difference(BB.buffer(.012*u)); P=[p for p in getattr(M,'geoms',[M]) if p.area>.00012*u*u and (p.bounds[1]+p.bounds[3])/2>B.bounds[3]-.15*u]; return P
            p,q=m(a),m(b)
            if d=='' and l!='i':
                miss=lambda t:B.difference(I.text(t).buffer(.02*u)).area/max(B.area,1)
                if miss(a)>.25 and miss(b)<.15: r.append((a,'other letter',round(miss(a),2))); continue
            if not q: 
                if p: r.append((a,'circumflex cannot be measured',0))
                continue
            if not p: r.append((a,'no caron seen',0)); continue
            bx=lambda P:(min(x.bounds[0] for x in P),min(x.bounds[1] for x in P),max(x.bounds[2] for x in P),max(x.bounds[3] for x in P)); x,y=bx(p),bx(q)
            dx=(x[0]+x[2]-y[0]-y[2])/2/u; dy=(x[1]-y[1])/u
            if abs(dx)>.06 or abs(dy)>.08: r.append((a,'place',(round(dx,3),round(dy,3))))
            A=sum(g[3] for g in ga)-I.adv(b)
            if abs(A)>.03*u: r.append((a,'advance',round(A/u,3)))
            for o in {l+chr(CAR)+d,l+d+chr(CAR)}-{a}:
                if I.text(o).symmetric_difference(I.text(a)).area>.0006*u*u: r.append((o,'order',0))
            if d:
                dots=lambda t:[k for k in getattr(I.text(t),'geoms',[I.text(t)])]
                R5,R6=I.text(b),I.text(a); d5,d6=R5.bounds[2]/u,R6.bounds[2]/u
                if abs(d5-d6)>.04: r.append((a,'dot',round(d6-d5,3)))
    return r
def apply(f,redo=''):
    t=Tool(f); L=t.run(redo); L['new']+=ready_n(f,t); L['redo']=redo; return L
def openf(src):
    """glyphs that do not change keep their bytes (and a font of 65,000 glyphs is written in a second)"""
    import io; return TTFont(io.BytesIO(src) if isinstance(src,bytes) else src,recalcBBoxes=False)
def limits(f):
    """bounding box and maxima, from the glyphs that were touched"""
    g=f['glyf']; h=f['head']; m=f['maxp']; T=[x for x in g.glyphs.values() if hasattr(x,'numberOfContours')]
    for x in T:
        if not x.numberOfContours or not hasattr(x,'xMin'): continue
        h.xMin=min(h.xMin,x.xMin); h.yMin=min(h.yMin,x.yMin); h.xMax=max(h.xMax,x.xMax); h.yMax=max(h.yMax,x.yMax)
        if x.isComposite(): p,c,d=x.getCompositeMaxpValues(g); m.maxCompositePoints=max(m.maxCompositePoints,p); m.maxCompositeContours=max(m.maxCompositeContours,c); m.maxComponentDepth=max(m.maxComponentDepth,d); m.maxComponentElements=max(m.maxComponentElements,len(x.components))
        else: p,c=x.getMaxpValues(); m.maxPoints=max(m.maxPoints,p); m.maxContours=max(m.maxContours,c)
    W=max(a for a,_ in f['hmtx'].metrics.values()); f['hhea'].advanceWidthMax=max(f['hhea'].advanceWidthMax,W)
def dump(f):
    import io; limits(f); b=io.BytesIO(); f.save(b); return b.getvalue()
KEEP={'Splash':'ǎěǐǒǔňǍĚǏǑǓŇ\u030c','Mansalva':'ǎěǐǒǔňǍĚǏǑǓŇ\u030c','Mynerve':'ǎěǐǒǔňǍĚǏǑǓŇ\u030c','RedactedScript':'ǎěǐǒǔňǍĚǏǑǓŇ\u030c'}     # hands whose designer drew every letter anew
REDO={}      # family -> letters to draw again; solve() finds the letters that show a capital or stand wrong by itself
def changed(a,b):
    """do the layout tables or the character map differ?"""
    import io; A,B=[TTFont(io.BytesIO(x),lazy=True) for x in (a,b)]
    n=lambda f:(f.getBestCmap(),f['maxp'].numGlyphs,[len(f.reader[t]) for t in ('GSUB','GPOS','GDEF') if t in f.reader])
    return n(A)!=n(B)
def solve(path,redo='',keep='',fam=None):
    """draw, compare with tone 5, and draw again what the font has but has wrong; -> font, log"""
    import io; from ink_area import Ink
    best=None; tried=set(); fam=fam or path.rsplit('/',1)[-1].split('-')[0].split('.')[0]; keep+=KEEP.get(fam,''); redo=''.join(sorted(set(redo)|set(REDO.get(fam,''))))
    for _ in range(3):
        f=openf(path); L=apply(f,redo); b=dump(f); I=Ink(b); L['check']=check(I,I.u); n=len(L['check'])
        if best is None or n<best[0]: best=(n,b,L)
        tried.add(redo); more=set(redo)
        for t,w,v in L['check']:
            c=ud.normalize('NFC',t.replace('\u0358','')); cm=f.getBestCmap()
            if '\u0358' in t and '\u0358' not in L['redo'] and (w=='dot' and abs(v)>.04 or w=='place' and max(map(abs,v))>.09 or w in('notdef','no caron seen')): more.add('\u0358')
            big=w in('no caron seen','notdef','other letter') or w=='place' and (abs(v[0])>.12 or abs(v[1])>.15) or w=='dot' and abs(v)>.06
            if len(c)==1 and c not in L['new'] and ord(c) in cm and big and c not in 'ňŇ': more.add(c)
            if (len(c)>1 or w=='notdef') and (w!='place' or abs(v[0])>.12 or abs(v[1])>.15): more.add('\u030c')
        more=''.join(sorted(more-set(keep)))
        if not n or more in tried: break
        redo=more
    return best[1],best[2]
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('font'); p.add_argument('--out'); p.add_argument('--redo',default=''); a=p.parse_args(); f=TTFont(a.font); L=apply(f,a.redo); print(json.dumps(L,ensure_ascii=False))
    if a.out: f.save(a.out)
