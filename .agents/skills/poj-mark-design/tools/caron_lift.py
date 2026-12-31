#!/usr/bin/env python3
"""caron_lift.py: a caron of ours that runs into its letter goes up, all of the small (or capital) letters of the font by the same amount.  apply(f, mine) with mine = letters drawn by us"""
from glyph_ops import Ops
from ink_area import nfc,poly
# families where touching is the design: pixels, charts, vinyl and very heavy letters
SKIP=('Modak','Nabla','RubikVinyl','CoralPixels','AlienBlock','DotGothic16','Jacquard24Charted','Jersey25Charted','Micro5Charted','RedactedScript','Redacted','FlowBlock','FlowRounded','FlowCircular','Sixtyfour','SixtyfourConvergence','Workbench','Doto','RubikPixels')
CAR,CIR,DOT='\u030c','\u0302','\u0358'
def apply(f,mine,fam):
    if fam in SKIP: return {}
    from glyph_ops import dense
    o=Ops(f); u=o.u; out={}
    P=lambda C:poly([[(x,y) for x,y,_ in dense(c)] for c in C])
    k=lambda g:len([q for q in getattr(g,'geoms',[g]) if q.area>2e-5*u*u])
    for grp in ('aeioumn','AEIOUMN'):
        T=[nfc(b+CAR)+d for b in grp for d in (('',DOT) if b in 'oO' else ('',)) if nfc(b+CAR) in mine or len(nfc(b+CAR))>1 or d]
        hit=[]
        for t in T:
            b=t[0] if len(t)>1 and t[1]==CAR else __import__('unicodedata').normalize('NFD',t)[0]; d=DOT if DOT in t else ''
            try: c,h,pl=o.I.text(t),o.I.text(nfc(b+CIR)+d),o.I.text(('\u0131' if b=='i' else b)+d)
            except Exception: continue
            if k(c)<k(h) and k(c)<=k(pl): hit.append((t,b,d))
        if not hit: continue
        need=0
        for t,b,d in hit:
            L=o.I.text('\u0131' if b=='i' else b); H=o.I.text(nfc(b+CIR)); hat=H.difference(L.buffer(.002*u)); 
            for g,ids in o._targets([t],'tone').items():
                if not isinstance(g,str) or not ids: continue
                F=o.T.flat(g); C=P([F[i] for i in ids]); R=P([F[i] for i in range(len(F)) if i not in ids]); aim=min(max(hat.distance(L)/u,.018),.04)*u; y=0
                from shapely.affinity import translate
                while translate(C,0,y).distance(R)<aim and y<.2*u: y+=.004*u
                need=max(need,y/u)
        if not need or need>=.2: out[grp[0]]=('no',[t for t,_,_ in hit],round(need,3)); continue
        W=[w for t in T+[('\u1e73' if grp[0]=='a' else '\u1e72')+CAR] for w in (t,t+'h','h'+t,'h'+t+'h',t+'ⁿ')]; X={g:i for g,i in o._targets(W,'tone').items() if isinstance(g,str)}; dy=round(need*u); moved=[]
        for g,ids in X.items():
            G=f['glyf'][g]
            if G.isComposite():
                if any(c.glyphName in X for c in G.components): continue
                n=0; done=False
                for c in G.components:
                    m=len(o.T.flat(c.glyphName)); r=set(range(n,n+m)); n+=m
                    if r and r<=set(ids): c.y+=dy; c.flags&=~0x200; done=True
                if done: G.recalcBounds(f['glyf']); moved.append(g); o.T._f.pop(g,None); continue
            o.put(g,[[(x,y+dy,q) for x,y,q in c] if i in ids else c for i,c in enumerate(o.T.flat(g))]); moved.append(g)
        for g in X: o.T._f.pop(g,None)
        o.dirty(); out[grp[0]]=(round(need,3),[t for t,_,_ in hit],len(moved))
    return out
