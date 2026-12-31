#!/usr/bin/env python3
"""premade.py: ready-made letters for fonts that set marks without position rules (browsers guess a place, Apple's engine puts them aside).

apply(f): every written cluster that still takes a letter glyph and mark glyphs becomes one glyph, with the marks where HarfBuzz shows them
(Iansui: rings, lines and bars on the middle of the letter, see _iansui).  A last rule in `ccmp` changes the sequence, in every input order, to that glyph."""
import sys,os,io,copy,unicodedata as ud
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import tone6
from fontTools.ttLib.tables import otTables as ot
RING,LOW,DOT='\u030a','\u0324','\u0358'
FONTS=('BIZUDGothic','BIZUDMincho','Huninn','Iansui','Arsenal','LXGWMarkerGothic')
ONLY={'Arsenal':('n','\u0304\u030a\u030b'),'LXGWMarkerGothic':('EIOYN','\u030a')}          # letters without an anchor for these marks; the others are right
def clusters():
    import mark_place as M
    r=[c for c in M.clusters() if not M.unwritten(c)]
    r+=[l+t+DOT if d else l+t for l in 'aeioumnAEIOUMN' for t in '\u030c' for d in ((0,1) if l in 'oO' else (0,))]
    r+=[l+LOW for l in 'oOuU']+[l+RING for l in 'aeioumnyAEIOUMNY']+[l+LOW+t for l in 'oOuU' for t in '\u030c']
    return list(dict.fromkeys(r))
def seqs(c):
    import mark_place as M
    s=set(M.orders(c))|{ud.normalize('NFD',c),ud.normalize('NFC',c)}
    if len(c)==3: s|={c[0]+c[2]+c[1],ud.normalize('NFC',c[0]+c[2])+c[1],ud.normalize('NFC',c[0]+c[1])+c[2]}
    return s
def apply(f,fam):
    import uharfbuzz as hb
    if fam not in FONTS: return None
    T=tone6.Tool(f); T.H=getattr(T,'H',{}); log={'made':[],'cmap':[]}; cm=f.getBestCmap(); u=f['head'].unitsPerEm
    if fam=='Iansui': _two_dots(f,T)
    F=hb.Font(hb.Face(tone6.dump(f))); order=list(T.order); cm=f.getBestCmap(); gdef=f['GDEF'].table.GlyphClassDef.classDefs if 'GDEF' in f and f['GDEF'].table.GlyphClassDef else {}
    def run(s):
        B=hb.Buffer(); B.add_str(s); B.guess_segment_properties(); hb.shape(F,B); x=0; r=[]
        for i,p in zip(B.glyph_infos,B.glyph_positions): r.append((order[i.codepoint],x+p.x_offset,p.y_offset,p.x_advance)); x+=p.x_advance
        return r,x
    plan={}; rules={}
    for c in clusters()+([l+LOW+'\u030b' for l in 'oOuU'] if fam=='Iansui' else []):
        if fam in ONLY and not(c[0] in ONLY[fam][0] and set(c[1:]) & set(ONLY[fam][1])): continue
        nf=ud.normalize('NFC',c); r,adv=run(nf); one=ord(nf) if len(nf)==1 else None
        if len(r)<2 and not (fam=='Iansui' and _wrong(c)): 
            if len(r)==1 and r[0][0]!='.notdef':          # already one glyph: other orders of the same letters must reach it too
                for s in seqs(c):
                    for q in (tuple(g[0] for g in run(s)[0]),tuple(cm.get(ord(x),'.notdef') for x in s)):
                        if len(q)>1 and '.notdef' not in q: rules[q]=r[0][0]
            continue
        parts=_iansui(f,T,c,r,run) if fam=='Iansui' else _dot(f,T,c,r,run) if c[1:]=='\u030c'+DOT else r
        assert '.notdef' not in [p[0] for p in parts],(c,parts)
        b=parts[0][0]; n='poj_'+'_'.join('%04X'%ord(x) for x in c)
        T.comp([(g,x,y,i==0) for i,(g,x,y,_) in enumerate(parts)],b,n); plan.setdefault(b,[]).append(n); log['made'].append(c)
        for s in seqs(c):
            for q in (tuple(g[0] for g in run(s)[0]),tuple(cm.get(ord(x),'.notdef') for x in s)):      # as shaped, and as another engine may hand it over
                if len(q)>1 and '.notdef' not in q: rules[q]=n
        if one:
            rules={k:(n if v==cm.get(one) else v) for k,v in rules.items()}
            for t in f['cmap'].tables:
                if t.isUnicode() and t.format!=14: t.cmap[one]=n
            log['cmap'].append(c)
    f.setGlyphOrder(T.order); T.g.glyphOrder=T.order; f.__dict__.pop('_reverseGlyphOrderDict',None); T.gid={g:i for i,g in enumerate(T.order)}
    new=[n for L in plan.values() for n in L]
    for i in range(max(map(len,plan.values()),default=0)):      # kerning and classes of the plain letter
        m={b:L[i] for b,L in plan.items() if i<len(L)}; T.new=set(m.values()); sub,T.sub=T.sub,[]; pos=T.pos; T.pos=[p for p in pos if type(p).__name__ in('SinglePos','PairPos')]; T.tables(m); T.sub,T.pos=sub,pos
    if 'GDEF' in f and f['GDEF'].table.GlyphClassDef:
        for n in new: f['GDEF'].table.GlyphClassDef.classDefs[n]=1
    g=f['GSUB'].table; st=ot.LigatureSubst(); st.ligatures={}
    for q,n in rules.items():
        if q==(n,): continue
        y=ot.Ligature(); y.Component=list(q[1:]); y.LigGlyph=n; y.CompCount=len(q); st.ligatures.setdefault(q[0],[]).append(y)
    for L in st.ligatures.values(): L.sort(key=lambda z:-len(z.Component))
    l=ot.Lookup(); l.LookupType=4; l.LookupFlag=0; l.SubTable=[st]; l.SubTableCount=1
    if g.LookupList.Lookup[0].LookupType==7: e=ot.ExtensionSubst(); e.Format=1; e.ExtensionLookupType=4; e.ExtSubTable=st; l.LookupType=7; l.SubTable=[e]
    # first of all rules, before fi takes the i away: every other number goes up by one
    from mark_order import records
    for q in g.LookupList.Lookup:
        for x in q.SubTable:
            for r in records(getattr(x,'ExtSubTable',x),ot.SubstLookupRecord): r.LookupListIndex+=1
    X=[r.Feature for r in g.FeatureList.FeatureRecord]
    if getattr(g,'FeatureVariations',None): X+=[q.Feature for v in g.FeatureVariations.FeatureVariationRecord for q in v.FeatureTableSubstitution.SubstitutionRecord]
    for x in {id(x):x for x in X}.values(): x.LookupListIndex=[k+1 for k in x.LookupListIndex]
    g.LookupList.Lookup.insert(0,l); g.LookupList.LookupCount=len(g.LookupList.Lookup); i=0; n=0
    for r in g.FeatureList.FeatureRecord:
        if r.FeatureTag=='ccmp' and i not in r.Feature.LookupListIndex: r.Feature.LookupListIndex.insert(0,i); r.Feature.LookupCount=len(r.Feature.LookupListIndex); n+=1
    have={r.ScriptTag:[g.FeatureList.FeatureRecord[k].FeatureTag for L in [r.Script.DefaultLangSys]+[x.LangSys for x in r.Script.LangSysRecord] if L for k in L.FeatureIndex].count('ccmp')-sum(1 for L in [r.Script.DefaultLangSys]+[x.LangSys for x in r.Script.LangSysRecord] if L) for r in g.ScriptList.ScriptRecord}
    log.update(rules=len(rules),ccmp=n,without=[k for k,v in have.items() if v<0]); return log
def _dot(f,T,c,r,run):
    """the dot of ǒ͘ is the one of ô͘, a little further right so that the arm of the caron stays clear: a helper glyph with that dot"""
    g=f.getBestCmap()[ord(DOT)]; q,_=run(c[0]+'\u0302'+DOT); u=f['head'].unitsPerEm; fl=[[(x+a[1],y+a[2],o) for x,y,o in k] for a in q for k in T.flat(a[0])]; k=max(fl,key=lambda k:T.box([k])[0]); n='dot.caron'+('' if c[0]=='o' else '.case')
    T.store(n,[k],g); f['hmtx'][n]=(0,T.g[n].xMin); return [p for p in r if p[0]!=g]+[(n,round(.02*u),0,0)]
# ---- Iansui: slanted hand, marks without rules
def _wrong(c): return c in('Y\u030d','y\u030d')
def _two_dots(f,T):
    """U+0324 from the two dots of its own ṳ"""
    cm=f.getBestCmap()
    if 0x324 in cm: return
    a=T.flat(cm[0x1e73]); C=[c for c in a if T.box([c])[3]<0]; assert len(C)==2,len(C)
    b=T.box(C); x=-(b[0]+b[2])/2; n='uni0324'; T.store(n,[[(p[0]+x,p[1],p[2]) for p in c] for c in C],cm[0x302]); f['hmtx'][n]=(0,T.g[n].xMin)
    f.setGlyphOrder(T.order); T.g.glyphOrder=T.order; f.__dict__.pop('_reverseGlyphOrderDict',None); T.gid={g:i for i,g in enumerate(T.order)}
    for t in f['cmap'].tables:
        if t.isUnicode() and t.format!=14: t.cmap[0x324]=n
    if 'GDEF' in f and f['GDEF'].table.GlyphClassDef: f['GDEF'].table.GlyphClassDef.classDefs[n]=3
def _iansui(f,T,c,r,run):
    """x: where the circumflex of the same letter stands (two dots: where ṳ has them, by the middle of the letter); y: gap as in ů / ū"""
    cm=f.getBestCmap(); bx=lambda g:T.box(T.flat(g)); l=c[0]; base=cm[ord(l)] if l!='i' else cm[0x131]
    if LOW not in c and c[1]!=RING and not _wrong(c): return r
    mid=lambda b:(b[0]+b[2])/2; B=bx(base); parts=[(base,0,0,0)]
    def off(l0,t,ready):       # place of the mark over a letter that the designer made
        b=bx(cm[ord('ı' if l0=='i' else l0)]); m=[k for k in T.flat(cm[ord(ready)])]; return b,m
    for t in c[1:]:
        g=cm[ord(t)]; m=bx(g)
        if t==DOT:                                       # where ô͘ has it
            q,_=run(l+'\u0302'+DOT); fl=[[(x+a[1],y+a[2],o) for x,y,o in k] for a in q for k in T.flat(a[0])]; D=T.box([max(fl,key=lambda k:T.box([k])[0])]); parts.append((g,mid(D)-mid(m),D[1]-m[1],0)); continue
        if t==LOW: u=bx(cm[ord('u' if l.islower() else 'U')]); w=bx(cm[0x1e73 if l.islower() else 0x1e72]); d=[k for k in T.flat(cm[0x1e73 if l.islower() else 0x1e72]) if T.box([k])[3]<0]; D=T.box(d); parts.append((g,mid(B)+mid(D)-mid(u)-mid(m),D[1]-m[1],0)); continue
        q,_=run(('ı' if l=='i' else l)+'\u0302'); hat=[p for p in q if len(q)>1][1:]                      # circumflex of this letter: ready or by anchors
        if hat: e=bx(hat[0][0]); H=(e[0]+hat[0][1],e[1]+hat[0][2],e[2]+hat[0][1],e[3]+hat[0][2])
        else:
            fl=T.flat(q[0][0]); H=T.box([k for k in fl if T.box([k])[1]>B[3]-.08*(B[3]-B[1])] or [max(fl,key=lambda k:T.box([k])[1])])
        ref=('u','ů') if l.islower() else ('U','Ů'); ub=bx(cm[ord(ref[0])])
        if t==RING:
            fl=T.flat(cm[ord(ref[1])]); R=T.box([k for k in fl if T.box([k])[1]>ub[3]-.05*(ub[3]-ub[1])]); gap=R[1]-ub[3]
        elif t in '\u0304\u0306': ref2={'\u0304':'ūŪ','\u0306':'ŭŬ'}[t][l.isupper()]; fl=T.flat(cm[ord(ref2)]); R=T.box([k for k in fl if T.box([k])[1]>ub[3]-.05*(ub[3]-ub[1])]); gap=R[1]-ub[3]
        else:
            q2,_=run(l+t) if not _wrong(l+t) else run(('u' if l.islower() else 'U')+t); p=q2[-1]; e=bx(p[0]) if len(q2)>1 else None; gap=(e[1]+p[2]-(B[3] if not _wrong(l+t) else ub[3])) if e else H[1]-B[3]
        parts.append((g,mid(H)-mid(m),B[3]+gap-m[1],0))
    return parts
