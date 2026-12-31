#!/usr/bin/env python3
"""mark_order.py SRC DST: put the GPOS lookups that attach marks after every lookup that changes a width.

HarfBuzz places marks when all rules have run; Apple's engine places a mark at once and does not move it when a later rule gives its letter
another width (kerning before the raised n, before the hyphen, after T ...).  The order of the lookups is the order in which both engines run them, so
the mark lookups go to the end.  Their own order stays, and the order of all others too."""
import sys
from fontTools.ttLib import TTFont
def real(l):
    s=l.SubTable[0]; return (l.LookupType,s) if not hasattr(s,'ExtSubTable') else (s.ExtensionLookupType,s.ExtSubTable)
def slr(o): from_=__import__('fontTools.ttLib.tables.otTables',fromlist=['x']); return records(o,from_.PosLookupRecord)
def records(o,kind):
    """every PosLookupRecord below a contextual subtable"""
    from fontTools.ttLib.tables import otTables as ot
    out=[]; st=[o]
    while st:
        x=st.pop()
        if isinstance(x,kind): out.append(x); continue
        if isinstance(x,list): st.extend(x); continue
        if hasattr(x,'__dict__') and type(x).__module__.endswith('otTables'): st.extend(v for v in vars(x).values() if isinstance(v,(list,)) or hasattr(v,'__dict__'))
    return out
def widths(L):
    """which lookups can change a width; a rule that only shifts a mark (placement) stays among the mark rules, in its old order"""
    memo={}
    def w(i,seen=()):
        if i in memo: return memo[i]
        r=False
        for s in L[i].SubTable:
            s=getattr(s,'ExtSubTable',s); t=s.LookupType
            if t in(4,5,6): continue
            if t==1: r|=bool(s.ValueFormat&0x44)
            elif t==2: r|=bool((s.ValueFormat1|s.ValueFormat2)&0x44)
            elif t in(7,8): r|=any(x.LookupListIndex not in seen and w(x.LookupListIndex,seen+(i,)) for x in slr(s))
            else: r=True
        memo[i]=r; return r
    return [w(i) for i in range(len(L))]
def order(f):
    """-> [old index ...] in the new order, or None when nothing has to move"""
    if 'GPOS' not in f or not f['GPOS'].table.LookupList: return None
    L=f['GPOS'].table.LookupList.Lookup; ty=[real(l)[0] if l.SubTable else 0 for l in L]
    at=[i for i,t in enumerate(ty) if t in(4,5,6)]; W=widths(L); adv=[i for i in range(len(L)) if W[i]]
    if not at or not adv or max(adv)<min(at): return None
    return adv+[i for i in range(len(L)) if not W[i]]
def apply(f):
    o=order(f)
    if not o: return False
    t=f['GPOS'].table; L=t.LookupList.Lookup; new={a:i for i,a in enumerate(o)}
    for l in L:
        for s in l.SubTable:
            s=getattr(s,'ExtSubTable',s)
            for r in slr(s): r.LookupListIndex=new[r.LookupListIndex]
    t.LookupList.Lookup=[L[i] for i in o]
    seen=set(); F=[r.Feature for r in t.FeatureList.FeatureRecord]
    if getattr(t,'FeatureVariations',None): F+=[s.Feature for v in t.FeatureVariations.FeatureVariationRecord for s in v.FeatureTableSubstitution.SubstitutionRecord]
    for x in F:
        if id(x) in seen: continue
        seen.add(id(x)); x.LookupListIndex=sorted(new[i] for i in x.LookupListIndex)
    return True
if __name__=='__main__':
    f=TTFont(sys.argv[1]); print(apply(f)); f.save(sys.argv[2])
