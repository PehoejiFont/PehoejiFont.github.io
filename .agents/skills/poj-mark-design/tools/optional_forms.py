#!/usr/bin/env python3
"""optional_forms.py: ǒ͘ (ǒ̤, ṳ̌) in an optional form of the letter (small capitals, final or other alternates) where the last mark has no place: a ready letter with the mark where ô͘ (ô̤, ṳ̂) of the same setting has it.
apply(f) -> list of what was made"""
import unicodedata as ud, copy
from fontTools.ttLib.tables import otTables as ot
DOT,LOW,CAR,CIR='\u0358','\u0324','\u030c','\u0302'
FEATS=['smcp','c2sc','fina','salt']+['ss%02d'%i for i in range(1,21)]
def apply(f,log=None):
    import tone6; from ink_area import Ink
    if 'GSUB' not in f or not f['GSUB'].table.FeatureList: return []
    have={r.FeatureTag for r in f['GSUB'].table.FeatureList.FeatureRecord}; T=tone6.Tool(f); T.H={}; u=T.u; made=[]; rules={}; I=Ink(f); gm=I.cmap; new={}
    for ft in [x for x in FEATS if x in have]:
        for l in 'oOuU':
            for m in ((DOT,LOW) if l in 'oO' else (LOW,)):
                nf=lambda t:ud.normalize('NFC',l+t+m) if m==DOT else ud.normalize('NFC',ud.normalize('NFD',l+m+t))
                a,b,p=I.run(nf(CAR),{ft:True}),I.run(nf(CIR),{ft:True}),I.run(nf(CAR))
                if [g[0] for g in a]==[g[0] for g in p] or len(a)<2: continue                       # the setting changes nothing, or ready already
                last=a[-1]
                if last[0] not in {gm.get(ord(m)),gm.get(ord(CAR))}|{n for n in I.order if n.startswith(('uni0358','uni0324','uni030C'))} or last[1] or last[2]:
                    if not(abs(last[1]-sum(g[3] for g in a[:-1]))<2 and last[2]==0): continue           # it has a place
                if len(b)!=1 or last[3]!=0: 
                    H=[[(x+g[1],y+g[2],o) for x,y,o in c] for g in b for c in T.flat(g[0])]
                    if any(abs(g[1]-sum(q[3] for q in b[:i]))<2 and i for i,g in enumerate(b)): continue      # ô͘ has no place there either
                else: H=T.flat(b[0][0])
                bx=T.box; X=[[(x+g[1],y+g[2],o) for x,y,o in c] for g in a[:-1] for c in T.flat(g[0])]; M=T.flat(last[0]); adv=sum(g[3] for g in b)
                same=len(b)==1 and (b[0][0]==I.run(nf(CIR))[0][0])
                if same and p[0][0]!=a[0][0] and len(p)==1: n=p[0][0]                                    # ô͘ keeps its usual form there: ǒ͘ too
                else:
                    if last[0]==gm.get(ord(CAR)) or 'uni030C' in last[0]: continue
                    k=[c for c in H if (bx([c])[3]<0 and bx([c])[2]-bx([c])[0]<.25*u if m==LOW else True)]
                    if m==DOT: k=[max(k,key=lambda c:bx([c])[0])]
                    if len(k)!=(2 if m==LOW else 1): continue
                    z,w=bx(k),bx(M); d=((z[0]+z[2]-w[0]-w[2])/2,(z[1]+z[3]-w[1]-w[3])/2); key=tuple(g[0] for g in a)
                    n=new.get(key)
                    if not n:
                        n=(p[0][0] if len(p)==1 else 'poj_%04X_%04X'%(ord(ud.normalize('NFC',l+CAR)),ord(m)))+'.'+ft; i=1
                        while n in T.names: i+=1; n=n.split('.')[0]+'.'+ft+str(i)
                        T.store(n,X+[[(x+d[0],y+d[1],o) for x,y,o in c] for c in M],a[0][0]); f['hmtx'][n]=(adv,T.g[n].xMin); new[key]=n; f['GDEF'].table.GlyphClassDef.classDefs[n]=1
                rules[tuple(g[0] for g in a)]=n; made.append((ft,nf(CAR),n))
    if not rules: return []
    f.setGlyphOrder(T.order); T.g.glyphOrder=T.order; f.__dict__.pop('_reverseGlyphOrderDict',None)
    t=f['GSUB'].table; LL=t.LookupList.Lookup; st=ot.LigatureSubst(); st.ligatures={}
    for q,n in rules.items(): y=ot.Ligature(); y.Component=list(q[1:]); y.LigGlyph=n; y.CompCount=len(q); st.ligatures.setdefault(q[0],[]).append(y)
    l=ot.Lookup(); l.LookupType=4; l.LookupFlag=0; l.SubTable=[st]; l.SubTableCount=1
    if LL[0].LookupType==7: e=ot.ExtensionSubst(); e.Format=1; e.ExtensionLookupType=4; e.ExtSubTable=st; l.LookupType=7; l.SubTable=[e]
    LL.append(l); t.LookupList.LookupCount=len(LL); i=len(LL)-1; k=0
    for F in {id(r.Feature):r.Feature for r in t.FeatureList.FeatureRecord if r.FeatureTag=='ccmp'}.values(): F.LookupListIndex.append(i); F.LookupCount=len(F.LookupListIndex); k+=1
    assert k,'no ccmp'; return made
