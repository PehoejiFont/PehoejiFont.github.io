"""The dot of o͘ (U+0358) stands as near its letter as type designers put it.

A build that sets the dot outside the right edge of the letter's box leaves it about one dot-width away from a round
o and further from a round O: the letter's shoulder curves away under it.  Designers who drew the dot for
Pe̍h-ōe-jī tuck it in over the shoulder.  In 15 faces by Taiwanese designers that draw o͘ as a glyph of its own
(the knowledge file names them) the white between o and its dot is 0.040 to 0.064 em in the eleven text faces (middle value 0.11 of
the x-height) and 0.013 to 0.034 em in the four hand-drawn ones; after O it is 0.041 to 0.085 em in ten of the text
faces (0.021 in one) and 0.027 to 0.045 em in the hands.  Heavy faces are not looser.  The middle of the dot stands on the
upper right corner of the letter's box (0.02 em left of its right edge, 0.00 to 0.03 em above its top), and the
advance of o͘ is about that of o: the dot overhangs.

MEASURE   white  = the shortest distance between the ink of the dot and the ink of the BODY of the letter: the
                   letter without what leaves it to the right by TAIL_MIN (0.08 em) or more (the exit stroke of
                   a script o, the flourish of a capital).  The body is where the ink, column by column, spans a
                   good part of the height of the letter; a stroke that leaves it is thin wherever it goes.  A
                   serif or a nub shorter than TAIL_MIN belongs to the body.
          aim    = after o: AIM (0.056 em), or AIM_XH (0.108) of the height of o if that is less (small hands);
                   after O: AIM_UP (0.07 em), or AIM_CAP (0.092) of the height of O.  The smallest white the
                   font keeps between a letter and its own dot (tittle of i, dots of ö, dot of ė) lowers the aim,
                   to FLOOR (0.75) of it at most.  Never under AIM_MIN (0.022 em).  The width of the dot does
                   not count: a heavy dot stands as near as a light one.
CHECK     dot_near.py FONT [--json]     lists the forms whose white is more than LIMIT (0.01 em) over the aim
          ("far"), what holds those that cannot come nearer ("held"), and the forms whose dot touches the letter
          (under TOUCH, 0.02 em).
FIT       dot_near.py FONT --out DST    every form of o and O whose dot is far gets it moved:
            - left, at the height it has, until the white is `aim`;
            - where a stroke of the letter lies in the way (the exit stroke of a script o), up until the dot
              passes over it with SCLEAR (0.035 em) of white, and then left.  Never more than MAXRISE up;
            - not nearer than MCLEAR (0.035 em) to the tone mark (or as near as it is now, if that is nearer);
            - the middle of the dot not further left than CX_MIN inside the right side of the body (0.045 em
              after o, 0.07 em after O: as far as designers go), nor than CX_WIDE (0.12) of the width of the
              body; a lifted dot not left of that side at all, so that it never reads as a dot above.  A dot
              that stands over the top of the letter (beside a tone mark) may come in the less the higher it
              stands, and not at all from ABOVE (0.03 em) of white between the top and the dot;
            - a dot that is still far after that (a wide tone mark, or the rule for its middle, holds it) comes
              down, as little as brings it to the aim: under the mark, at the shoulder of the letter.  Its middle
              never lower than the top of the letter in a plain form, nor than 0.05 em under it in a form with a
              tone mark (CY_MIN), and only if the dot wins DROP_GAIN (0.02 em) of white.  A capital that rises
              more than FLOURISH (0.03 em) over the height of H is counted from that height: the dot goes to the
              shoulder of its bowl, not to the tip of its flourish;
            - HULL (0.5 of the aim) is kept from the outline drawn round the body (its convex hull), so that
              the dot never enters the mouth of an open o.  A dot that stands inside that outline already is
              left where the build put it;
            - one letter, one height: the plain form of a letter sets how far its dot is lifted, the forms with
              a tone mark take that height and come as near as the mark lets them;
            - not by less than MINMOVE (0.01 em) nor more than MAXMOVE (0.45 em); whole pixels in pixel faces
              (also those whose points are nudged a few units off one grid: every edge upright or level, the
              lines of the edges at one distance).
          The advance of the form follows its ink: what now stands rightmost (the dot, or the exit stroke of a
          script o once the dot stands above it) keeps the white it had before what follows, and the advance
          never falls under that of the letter without the dot.  A fixed pitch keeps its cell: the dot moves,
          the advance stays.
          Kerning.  A build that set the dot far out also pulled low glyphs (hyphen, comma, space) back under
          it; with the dot at the shoulder those pairs would run them into the letter.  Where the shorter
          advance has brought what follows nearer than it stands after the letter without the dot, it goes
          back to that distance, or to where it stood if that was nearer still (new pairs in a `kern` lookup
          of their own).  A letter before whose arm reaches over the o (the bar of T) keeps NCLEAR (0.03 em)
          from the dot, or the white it had; so does the letter after, which a lowered dot may meet lower down.
          A hyphen, a dash, a punctuation mark or a figure that the move has brought nearer the dot keeps
          the same, and at least TOUCH (0.02 em): they join nothing, and a hyphen at the height of the dot
          must not run into it.  A hyphen, dash or closing punctuation mark that the shorter advance has brought
          onto the letter itself (the exit stroke of a joined o meeting the hyphen) keeps TOUCH from it, or what
          it had: unless the font sets its own plain letter in that form before that sign (shaped with HarfBuzz;
          for an alternate the shaper does not reach, unless the plain alternate stands as near it), and so
          means the two to meet.  Whole pixels in a pixel face.
          Colour.  COLR v1 layers that paint the dot get the same move (a PaintTranslate round the dot's
          paint); a font whose layers cannot follow is not written.
          The anchor that places a loose U+0358 on the same letter moves with the dot.  A letter whose
          dotted form the font sets by a mark rule of its own (o or O with U+0358 comes out as two glyphs: a
          designer's anchor, sometimes with a dot glyph of its own for capitals) is left as it is, glyphs and
          anchor: text shows the designer's placement there, and the drawn forms are not reached.  Forms turned for
          vertical text (only glyphs that vert, vrt2 or vrtr put in the place of others, or named .rotat,
          .vrt2, .vert, .pojrot) get the move of an upright form, turned with them, and lose it from their
          vertical advance.  In their outline the dot and the letter are looked for turned upright again: a
          turned dot does not match the dot glyph point for point, and a turned half-width letter is as low as
          it was narrow.  Only forms of o and O are touched (the letters, their forms with a tone mark, and
          what GSUB makes of those).  Left alone: a dot that the font draws on another letter; alternates built
          on a raised o (an ordinal º with the dot at its foot); fonts that place the dot as a mark by GPOS in
          every form (school hands with joining strokes), which are measured only.
          Finding the letter.  The font's own o is the measure, not the x-height: in a face whose letters
          dance, o stands above the line and is lower than x.  A tone mark drawn in one outline with its letter
          (overlaps taken out, a shadow round both) is cut off at the height of the plain letter; a letter that
          is as wide as the plain one and within 0.12 of the x-height as high is that letter and is not cut (a
          capital pressed a little lower under its mark is no small letter with a mark on it).  A part set in
          larger or smaller is the letter at that size; a part set in mirrored (ó drawn as a turned-over ò) is
          read from the finished outline.  Dot.left lists the
          dotted glyphs that were not taken as forms, and why.
          The written font is measured again: every dot stands where it was planned, letter and tone mark did
          not move, colour layers match, and nothing follows a dotted form more closely than the plain letter.
          If one of these fails no file is written, the log says "stopped" with the reason and the exit status is 1.
          A font with nothing to move is copied to DST as it is ("nothing to do"), and so is one whose only kerning
          is an old `kern` table and that would need kerning here: a GPOS kern feature would switch its own off.
          The log lists under "not_taken" the dotted glyphs that were not taken as forms, and why.
          Run sup_near.py after this step: the raised n is measured from the dot.
"""
import sys, io, json, os, re
from math import sqrt, atan2, degrees
from fontTools.ttLib import TTFont
import mark_order
import sup_near as S

AIM, AIM_UP = 0.056, 0.07                 # em: the middle of what designers leave after o / after O ...
AIM_XH, AIM_CAP = 0.108, 0.092            # ... and never more than this part of the height of the letter (small hands)
FLOOR, AIM_MIN = 0.75, 0.022              # the font's own tittle distance lowers the aim to FLOOR of it at most; em under which no aim goes
LIMIT, TOUCH = 0.01, 0.02                 # em over the aim that counts as far; under TOUCH the dot touches
AFTER = "-\u2010\u2011\u2013\u2014\u2015,.!?:;'\"\u2019\u201d)]}\u00bb\u203a\u2026/"      # what follows a word in running text: hyphens, dashes, closing punctuation
SCLEAR, MCLEAR = 0.035, 0.035                                 # em kept from a stroke of the letter / from the tone mark
MINMOVE, MAXMOVE, MAXRISE, HIGH = 0.01, 0.45, 0.20, 0.20
NCLEAR = 0.03                                 # em kept between the dot and the letter before it (the bar of T)
CY_MIN = {False: 0.0, True: -0.05}             # em: how low the middle of the dot may come, from the top of the letter (plain / under a tone mark)
DROP_GAIN = 0.02                              # em of white a lowered dot must win to be worth it
FLOURISH = 0.03                               # em: a capital O that rises over the height of H by more than this has a flourish
HULL = 0.5                                    # of the aim: kept from the outline drawn round the body (the dot never enters an open o)
CX_MIN = {"lower": 0.045, "upper": 0.07}       # em: how far inside the right side of the body the middle of the dot may come
                                                 # (designers: to 0.06 after o, to 0.07 after O)
CX_WIDE = 0.12                                 # ... and never more than this part of the width of the body (a narrow o)
ABOVE = 0.03                                   # em of white between the top of the letter and the dot from which the dot does not come in over the letter at all
TAIL_MIN = 0.08                                # em: what leaves the body to the right by less than this is part of the body
BODY_SPAN, ROUND, TOL = 0.45, 0.058, 0.006
DOT_NAMES = ("uni0358", "dotaboverightcomb", "dotabovertcomb", "dotaboverightcmb")


# ---- geometry on contours (lists of points) ---------------------------------------------------------------------------
def box(polys):
    xs = [p[0] for q in polys for p in q]; ys = [p[1] for q in polys for p in q]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def shifted(polys, dx, dy):
    return [[(x + dx, y + dy) for x, y in q] for q in polys]


def sample(polys, step):
    out = []
    for q in polys:
        for i in range(len(q)):
            (x1, y1), (x2, y2) = q[i - 1], q[i]; ln = sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2); n = max(1, int(ln / step) + 1)
            for k in range(n): out.append((x1 + (x2 - x1) * k / n, y1 + (y2 - y1) * k / n))
    return out


def segs(polys):
    return [(q[i - 1], q[i]) for q in polys for i in range(len(q)) if q[i - 1] != q[i]]


def inside(pts, polys):
    b = box(polys)
    if not b: return False
    for x, y in pts:
        if not (b[0] < x < b[2] and b[1] < y < b[3]): continue
        w = 0
        for q in polys:
            for i in range(len(q)):
                (x1, y1), (x2, y2) = q[i - 1], q[i]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    if x1 + (x2 - x1) * (y - y1) / (y2 - y1) > x: w += 1 if y2 > y1 else -1
        if w: return True
    return False


def dist(A, B, step, cap=None):
    """(shortest distance between the ink of A and the ink of B, point on A, point on B); 0 where they meet.
    With `cap`, a distance of cap or more is given as cap (what lies further off is not looked at)."""
    if not A or not B: return None
    P = sample(A, step); sg = segs(B)
    if not P or not sg: return None
    ba, bb = box(A), box(B)
    if cap is not None and (ba[2] + cap < bb[0] or bb[2] + cap < ba[0] or ba[3] + cap < bb[1] or bb[3] + cap < ba[1]): return float(cap), None, None
    if not (ba[2] < bb[0] or bb[2] < ba[0] or ba[3] < bb[1] or bb[3] < ba[1]):
        if inside(P, B) or inside(sample(B, step * 2), A): return 0.0, None, None
    best = 1e30 if cap is None else float(cap) ** 2; at = (None, None)
    # only the segments of B that can be nearer than the nearest corner of its box matter
    for (x1, y1), (x2, y2) in sg:
        dx, dy = x2 - x1, y2 - y1; l2 = dx * dx + dy * dy
        lo = max(ba[0] - max(x1, x2), min(x1, x2) - ba[2], ba[1] - max(y1, y2), min(y1, y2) - ba[3], 0.0)
        if lo * lo > best: continue
        for px, py in P:
            t = ((px - x1) * dx + (py - y1) * dy) / l2
            t = 0.0 if t < 0 else 1.0 if t > 1 else t
            cx, cy = x1 + t * dx, y1 + t * dy; d2 = (px - cx) ** 2 + (py - cy) ** 2
            if d2 < best: best = d2; at = ((px, py), (cx, cy))
    return sqrt(best), at[0], at[1]


def clip_x(polys, c, keep_left=True):
    """The contours cut at x = c: the part left of it (or right of it)."""
    out = []
    for q in polys:
        r = []
        for i in range(len(q)):
            (x1, y1), (x2, y2) = q[i - 1], q[i]
            in1 = (x1 <= c) if keep_left else (x1 >= c); in2 = (x2 <= c) if keep_left else (x2 >= c)
            if in1 != in2:
                t = (c - x1) / (x2 - x1); r.append((c, y1 + (y2 - y1) * t))
            if in2: r.append((x2, y2))
        if len(r) >= 3: out.append(r)
    return out


def clip_y(polys, c, keep_low=True):
    """The contours cut at y = c: the part under it (or over it)."""
    sw = lambda qs: [[(y, x) for x, y in q] for q in qs]
    return sw(clip_x(sw(polys), c, keep_low))


def grid_pitch(m):
    """Side of the pixel of a pixel face whose points do not all lie on one grid (two pixels that meet are nudged a
    few units apart, or the size of the pixel does not divide the em): every edge of its letters is upright or
    level, and the lines on which the edges lie follow each other at one distance.  Else 0."""
    xs, ys = set(), set()
    for c in "aenoxHO":
        g = m.cmap.get(ord(c))
        if not g: continue
        for q in m.sh.polys(g):
            for i in range(len(q)):
                (x1, y1), (x2, y2) = q[i - 1], q[i]
                if x1 != x2 and y1 != y2: return 0
                xs.add(x2); ys.add(y2)
    tol = m.upm / 64.0; ds = []
    for vals in (sorted(xs), sorted(ys)):
        cl = []
        for v in vals:
            if cl and v - cl[-1][-1] <= tol: cl[-1].append(v)
            else: cl.append([v])
        cs = [sum(c) / len(c) for c in cl]; ds += [b - a for a, b in zip(cs, cs[1:])]
    if len(ds) < 6: return 0
    ds.sort(); p = ds[len(ds) // 2]
    if p < tol: return 0
    ok = sum(1 for v in ds if round(v / p) >= 1 and abs(v / p - round(v / p)) <= 0.12)
    return int(round(p)) if ok >= 0.9 * len(ds) else 0


def body_right(letter, tail_min=None):
    """Right side of the body of the letter, without what leaves it to the right (an exit stroke, a flourish).
    The body is where the ink of the letter, seen from above, spans a good part of its height: column by column,
    the span from the lowest to the highest ink; the body runs from the first column that spans BODY_SPAN (0.45)
    of the tallest one to the last one before the span stays under that for `tail_min` or more (a stroke leaving
    the letter is thin wherever it goes; a bridge in a stencil letter or a tear in a rough one is short).  A round
    side ends a little after that column; ROUND adds it."""
    b = box(letter)
    if not b or b[2] <= b[0]: return None
    n = 160; st = (b[2] - b[0]) / n; lo = [1e18] * (n + 1); hi = [-1e18] * (n + 1)
    for q in letter:
        for i in range(len(q)):
            (x1, y1), (x2, y2) = q[i - 1], q[i]
            if x1 > x2: x1, y1, x2, y2 = x2, y2, x1, y1
            k1 = max(0, int((x1 - b[0]) / st + 0.999)); k2 = min(n, int((x2 - b[0]) / st))
            for k in range(k1, k2 + 1):
                x = b[0] + k * st; y = y1 if x2 == x1 else y1 + (y2 - y1) * (x - x1) / (x2 - x1)
                if y < lo[k]: lo[k] = y
                if y > hi[k]: hi[k] = y
            if x2 == x1 and k1 <= n and abs(b[0] + k1 * st - x1) < 1e-9:      # an upright edge on a column
                lo[k1] = min(lo[k1], y1, y2); hi[k1] = max(hi[k1], y1, y2)
    span = [max(0.0, hi[k] - lo[k]) if hi[k] > -1e17 else 0.0 for k in range(n + 1)]
    vals = sorted(v for v in span if v > 0)
    if not vals: return b[2]
    need = BODY_SPAN * vals[int(0.75 * (len(vals) - 1))]          # of a tall column: a flourish taller than the letter does not set the measure
    tm = tail_min if tail_min else 0.16 * (b[3] - b[1]); gap = max(1, int(tm / st)); wide = max(1, int(0.75 * tm / st))
    runs = []; k = 0
    while k <= n:
        if span[k] >= need:
            j = k
            while j + 1 <= n and span[j + 1] >= need: j += 1
            runs.append((k, j)); k = j + 1
        else: k += 1
    if not runs: return b[2]
    # the body: tall columns; what comes after a long thin stretch counts only if it is a mass itself (the other
    # half of a broken or stencilled letter), not a thin stroke that turns upright
    i = next((i for i, (a, e) in enumerate(runs) if e - a + 1 >= wide), 0); first, last = runs[i]
    for a, e in runs[i + 1:]:
        if a - last <= gap or e - a + 1 >= wide: last = e
    br = b[0] + last * st
    return min(b[2], br + ROUND * (br - (b[0] + first * st)))


def hull(pts):
    """Convex hull of a set of points, as one contour."""
    pts = sorted(set((round(x, 2), round(y, 2)) for x, y in pts))
    if len(pts) < 3: return list(pts)
    def half(seq):
        h = []
        for p in seq:
            while len(h) >= 2 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0: h.pop()
            h.append(p)
        return h
    lo = half(pts); up = half(reversed(pts))
    return lo[:-1] + up[:-1]


def limit_left(D, I, r):
    """How far the points D can move left before one of them comes nearer than r to a point of I.
    0 where one already is; 1e18 where nothing lies in the way."""
    if not D or not I or r <= 0: return 1e18
    rows = {}
    for xi, yi in I: rows.setdefault(int(yi // r), []).append((xi, yi))
    best = 1e18; r2 = r * r
    for xd, yd in D:
        k = int(yd // r)
        for kk in (k - 1, k, k + 1):
            for xi, yi in rows.get(kk, ()):
                dy = yd - yi
                if -r < dy < r:
                    w = sqrt(r2 - dy * dy); gap = xd - xi
                    if gap >= w:
                        if gap - w < best: best = gap - w
                    elif gap > -w: return 0.0
    return best


def same_shape(a, b, tol=1.6):
    """Translation that lays contour a on contour b, or None."""
    if len(a) != len(b): return None
    ax = min(p[0] for p in a); ay = min(p[1] for p in a); bx = min(p[0] for p in b); by = min(p[1] for p in b)
    dx, dy = bx - ax, by - ay
    return (dx, dy) if all(abs(p[0] + dx - r[0]) <= tol and abs(p[1] + dy - r[1]) <= tol for p, r in zip(a, b)) else None


def take(whole, part, at=None):
    """Find the contours `part` inside `whole`, all with one translation (given, or found): -> (indices, (dx, dy)) or None."""
    if not part: return None
    big = max(range(len(part)), key=lambda i: len(part[i]))
    for j, q in enumerate(whole):
        t = same_shape(part[big], q)
        if t is None or (at is not None and (abs(t[0] - at[0]) > 1.6 or abs(t[1] - at[1]) > 1.6)): continue
        used = {j}; ok = True
        for i, p in enumerate(part):
            if i == big: continue
            k = next((k for k, w in enumerate(whole) if k not in used and same_shape(p, w) is not None
                      and abs(same_shape(p, w)[0] - t[0]) <= 1.6 and abs(same_shape(p, w)[1] - t[1]) <= 1.6), None)
            if k is None: ok = False; break
            used.add(k)
        if ok: return sorted(used), t
    return None


# ---- the font ----------------------------------------------------------------------------------------------------------
class Dot:
    def __init__(self, data):
        self.data = data; self.m = m = S.Meter(data); self.f = m.f; self.cm = m.cmap; self.u = m.upm; self.sh = m.sh
        self.glyf = self.f["glyf"] if "glyf" in self.f else None; self.hmtx = self.f["hmtx"]
        self.dotg = self.cm.get(0x358); self.step = self.u / 250.0
        self.o, self.O = self.cm.get(ord("o")), self.cm.get(ord("O"))
        b = self.sh.box(self.cm.get(ord("H"))) if ord("H") in self.cm else None
        self.cap = b[3] if b else 0.7 * self.u
        if not m.pitch: m.pitch = grid_pitch(m)        # a pixel face with nudged points: its dot moves in whole pixels too
        ob = box(self.sh.polys(self.o)) if self.o else None; Ob = box(self.sh.polys(self.O)) if self.O else None
        self.oh = min(m.xh, ob[3] - ob[1]) if ob else m.xh            # a face whose letters dance: its own o is the measure
        self.ofoot = max([0.0] + [b[1] for b in (ob, Ob) if b])
        self.dotp = self.sh.polys(self.dotg) if self.dotg else []
        db = box(self.dotp); self.dw = (db[2] - db[0]) if db else 0.0
        # the dot may be drawn by a glyph of its own beside the encoded one (uni0358.poj, uni0358.case)
        self.dots = {n for n in self.f.getGlyphOrder() if n == self.dotg or n.split(".")[0] in DOT_NAMES} if self.dotg else set()
        gd = self.f["GDEF"].table.GlyphClassDef if "GDEF" in self.f and self.f["GDEF"].table.GlyphClassDef else None
        self.gclass = gd.classDefs if gd else {}
        self._own = None; self._fam = None; self._vert = None; self._aim = None

    def vertical(self):
        """The glyphs that the features for vertical text (vert, vrt2, vrtr) put in the place of others: only these
        can be forms turned a quarter to the right.  A raised o with the dot at its foot (an ordinal º that an
        alternate was built on) has the dot in its lower half too, and is not turned."""
        if self._vert is None:
            v = set()
            if "GSUB" in self.f and self.f["GSUB"].table.LookupList and self.f["GSUB"].table.FeatureList:
                t = self.f["GSUB"].table
                for fr in t.FeatureList.FeatureRecord:
                    if fr.FeatureTag not in ("vert", "vrt2", "vrtr"): continue
                    for li in fr.Feature.LookupListIndex:
                        for st in t.LookupList.Lookup[li].SubTable:
                            st = getattr(st, "ExtSubTable", st)
                            for x in getattr(st, "mapping", {}).values(): v |= set(x) if isinstance(x, list) else {x}
                            for x in getattr(st, "alternates", {}).values(): v |= set(x)
                            for ls in getattr(st, "ligatures", {}).values(): v |= {l.LigGlyph for l in ls}
            self._vert = v
        return self._vert

    def family(self):
        """(fam, dotted).  fam: the glyphs that stand for o or O: the letters, their forms with a tone mark, and what
        GSUB makes of them one for one (alternates, joining and final forms, small capitals, forms turned for
        vertical text) or by joining them with marks.  dotted: those that GSUB makes of such a glyph and the dot
        U+0358, so that they stand for o͘ whatever they are called.  A dot on any other glyph is the font's own
        business: Osage letters carry one, and the dot under ọ is drawn like the dot of o͘ in many fonts."""
        if self._fam is None:
            fam = {self.cm[c] for c in map(ord, "oO\u00f3\u00f2\u00f4\u014d\u014f\u0151\u01d2\u00d3\u00d2\u00d4\u014c\u014e\u0150\u01d1") if c in self.cm}
            marks = {g for g, c in self.gclass.items() if c == 3} | {g for c, g in self.cm.items() if 0x300 <= c <= 0x36F} | self.dots
            one = []; lig = []; dotted = set()
            if "GSUB" in self.f and self.f["GSUB"].table.LookupList:
                for lk in self.f["GSUB"].table.LookupList.Lookup:
                    for st in lk.SubTable:
                        st = getattr(st, "ExtSubTable", st); t = getattr(st, "LookupType", lk.LookupType)
                        if t == 1: one += [(k, [v]) for k, v in st.mapping.items()]
                        elif t == 2: one += [(k, [x for x in v if x not in marks][:1]) for k, v in st.mapping.items() if not any(x in self.dots for x in v)]
                        elif t == 3: one += list(st.alternates.items())
                        elif t == 4: lig += [(k, l.Component, l.LigGlyph) for k, ls in st.ligatures.items() for l in ls]
            grew = True
            while grew:
                grew = False
                for k, vs in one:
                    for v in vs:
                        if k in fam and v not in fam and v not in marks: fam.add(v); grew = True
                        if k in dotted and v not in dotted and v not in marks: dotted.add(v); grew = True
                for k, comp, out in lig:
                    if k in fam and all(c in marks for c in comp):
                        if out not in fam: fam.add(out); grew = True
                        if out not in dotted and (k in dotted or any(c in self.dots for c in comp)): dotted.add(out); grew = True
            self._fam = (fam, dotted)
        return self._fam

    def split(self, polys):
        """(contours of the letter, contours of the marks above or below it): the marks begin above half the
        x-height over the foot of the letter, or end under that foot."""
        tall = max(polys, key=lambda q: max(p[1] for p in q) - min(p[1] for p in q)); foot = min(p[1] for p in tall)
        let = []; mark = []
        for q in polys:
            ys = [p[1] for p in q]
            (mark if min(ys) - foot >= 0.5 * self.m.xh or max(ys) - foot <= -0.02 * self.u else let).append(q)
        return let, mark

    def unfuse(self, let, mark):
        """A tone mark drawn in one outline with its letter (overlaps taken out, or a shadow drawn round both): the
        letter ends where the plain letter ends, and what stands above that is the mark."""
        lb = box(let)
        if not lb: return let, mark
        tol = 0.02 * self.u; lw, lh = lb[2] - lb[0], lb[3] - lb[1]
        cbs = [b for b in (box(self.sh.polys(c)) if c else None for c in (self.o, self.O)) if b]
        if any(abs(lw - (b[2] - b[0])) <= tol and abs(lh - (b[3] - b[1])) < 0.12 * self.m.xh for b in cbs): return let, mark      # a plain letter, be it pressed a little lower (a capital under its mark)
        for b in sorted(cbs, key=lambda b: b[1] - b[3]):       # the capital first
            if abs(lw - (b[2] - b[0])) <= tol and lh - (b[3] - b[1]) >= 0.12 * self.m.xh:
                cut = lb[1] + (b[3] - b[1]) + 0.004 * self.u
                low, high = clip_y(let, cut, True), clip_y(let, cut, False)
                if low and high: return low, list(mark) + high
        return let, mark

    def is_letter(self, name, polys):
        """A base letter standing on the line: not a mark, not a group of marks."""
        b = box(polys)
        return bool(b) and self.gclass.get(name) != 3 and b[3] - b[1] >= 0.6 * self.oh

    # -- what the font itself keeps between a letter and its dot
    def own_white(self):
        if self._own is None:
            v = []
            for ch in "ij":
                g = self.cm.get(ord(ch)); qs = g and self.sh.polys(g)
                if qs and len(qs) >= 2:
                    qs = sorted(qs, key=lambda q: -max(p[1] for p in q)); top = [qs[0]]; tb = box(top); rest = []
                    for q in qs[1:]:
                        qb = box([q])
                        (top if qb[0] >= tb[0] - 1 and qb[2] <= tb[2] + 1 and qb[1] >= tb[1] - 1 else rest).append(q)
                    d = dist(top, rest, self.step) if rest else None
                    if d and d[0] >= TOUCH * self.u: v.append(d[0])
            for ch, base in (("\u00f6", "o"), ("\u0117", "e"), ("\u017c", "z")):
                if ord(ch) not in self.cm or ord(base) not in self.cm: continue
                g = self.m.shape(ch)
                if len(g) != 1: continue
                whole = self.sh.polys(g[0][0]); t = take(whole, self.sh.polys(self.cm[ord(base)]))
                if not t or len(t[0]) == len(whole): continue
                let = [whole[i] for i in t[0]]; dots = [q for i, q in enumerate(whole) if i not in t[0]]
                d = dist(dots, let, self.step)
                if d and d[0] >= TOUCH * self.u: v.append(d[0])
            self._own = min(v) if v else None
        return self._own

    def aim(self, case):
        if self._aim is None:
            u = self.u
            def high(g, fallback):
                bb = box(self.sh.polys(g)) if g else None
                return (bb[3] - bb[1]) if bb else fallback
            lo = min(AIM * u, AIM_XH * high(self.o, self.m.xh)); up = min(AIM_UP * u, AIM_CAP * high(self.O, self.cap))
            own = self.own_white(); k = max(min(1.0, own / lo), FLOOR) if own is not None else 1.0
            self._aim = {"lower": max(lo * k, AIM_MIN * u), "upper": max(up * k, AIM_MIN * u)}
        a = self._aim[case]
        if self.m.pitch: a = max(self.m.pitch, round(a / self.m.pitch) * self.m.pitch)
        return a

    # -- the forms that carry the dot
    def comp_polys(self, comp):
        q = self.sh.polys(comp.glyphName); t = getattr(comp, "transform", None)
        if t and t != [[1, 0], [0, 1]]:
            (xx, xy), (yx, yy) = t; q = [[(x * xx + y * yx, x * xy + y * yy) for x, y in c] for c in q]
        return shifted(q, comp.x, comp.y)

    def letter_of(self, name, dx=0, dy=0, depth=0):
        """(contours of the plain letter in glyph `name` at (dx, dy), the other contours of it, name of the letter)."""
        g = self.glyf[name]; whole = shifted(self.sh.polys(name), dx, dy)
        if name in (self.o, self.O) or name.split(".")[0] in ("o", "O"): return whole, [], name       # the letter itself, however it is built
        def scale(c):       # (sx, sy) of a part that is set as it is or only made larger or smaller; None for a turned or mirrored one
            t = getattr(c, "transform", None)
            if not t: return 1.0, 1.0
            (xx, xy), (yx, yy) = t
            return (xx, yy) if abs(xy) < 1e-6 and abs(yx) < 1e-6 and xx > 0 and yy > 0 else None
        sc = scale(g.components[0]) if g.isComposite() and g.components else None
        if sc and depth < 4 and g.components[0].glyphName in self.family()[0]:      # (a mirrored part, ó drawn as a turned-over ò, is read from the outline)
            first = g.components[0]
            let, rest, ln = self.letter_of(first.glyphName, 0, 0, depth + 1)
            put = lambda qs: [[(x * sc[0] + first.x + dx, y * sc[1] + first.y + dy) for x, y in q] for q in qs]      # (a capital pressed lower to make room for its mark: Gulim)
            let, rest = put(let), put(rest)
            for c in g.components[1:]: rest = rest + shifted(self.comp_polys(c), dx, dy)
            return let, rest, ln
        suf = name.split(".", 1)[1] if "." in name else None
        cands = [c for c in ((["o." + suf, "O." + suf] if suf else []) + [self.o, self.O]) if c and c in self.glyf.glyphs and c != name]
        for cand in cands:                    # a letter drawn with its tone mark in one glyph: the plain letter inside it
            t = take(whole, self.sh.polys(cand), at=(dx, dy))
            if t: return [whole[i] for i in t[0]], [q for i, q in enumerate(whole) if i not in t[0]], cand
        let, mark = self.unfuse(*self.split(whole))
        return let, mark, name

    def forms(self):
        """Every glyph that draws the dot beside a form of o or O: {name: {kind, dot (contours), letter, mark, ...}}.
        composite: the dot is a component (index ci).  simple: its contours are part of the outline (found by the
        shape of the dot glyph, or as what the glyph named X_uni0358 has more than the glyph X).
        rot: a form turned a quarter to the right for vertical text; its contours are given upright here, and a
        move (left, up) of the upright form is (up, left) in the glyph."""
        out = {}
        self.left = {}
        if self.glyf is None or not self.dotg: return out
        names = set(self.glyf.glyphs); fam, dotted = self.family(); up = lambda qs: [[(-y, x) for x, y in q] for q in qs]
        self.left = left = {}       # dotted glyphs that are not taken as forms, and why
        for name in self.f.getGlyphOrder():
            if name in self.dots: continue
            g = self.glyf[name]; fm = None
            if g.isComposite():
                di = [i for i, c in enumerate(g.components) if c.glyphName in self.dots]
                if not di or di[-1] == 0: continue
                dc = g.components[di[-1]]; others = [c for i, c in enumerate(g.components) if i != di[-1]]
                if any(c.glyphName in self.dots for c in others): left[name] = "two dots"; continue
                if name not in fam and others[0].glyphName not in fam: left[name] = "not a form of o"; continue
                dot = self.comp_polys(dc); rest = [q for c in others for q in self.comp_polys(c)]
                side = self.side(dot, rest)
                if side != "up" and not self.is_turned(name): side = "up"      # under a tall tone mark the dot is low in the glyph: the letter decides (at_shoulder)
                if not side: left[name] = "dot at the middle of a turned form"; continue
                first = self.comp_polys(others[0])
                if not self.is_letter(others[0].glyphName, up(first) if side == "turned" else first): left[name] = "first part is no letter"; continue
                fm = {"kind": "composite", "ci": di[-1], "base": others[0].glyphName}
                if side == "up":
                    let, mark, ln = self.letter_of(others[0].glyphName, others[0].x, others[0].y)
                    for c in others[1:]: mark = mark + self.comp_polys(c)
                    fm.update({"dot": dot, "letter": let, "mark": mark, "lname": ln, "rot": False})
            elif (name in dotted or "0358" in name) and g.numberOfContours > 0:
                whole = self.sh.polys(name); t = None; byturn = False
                # a form turned for vertical text holds the dot and the letter turned: they are looked for in the outline set upright again
                wup = up(whole) if self.is_turned(name) else None
                stem, _, suf = name.partition("."); core = re.sub(r"_?(uni0358|dotaboverightcomb)", "", stem)
                base = next((c for c in ([core + "." + suf] if suf else []) + [core] if c in names and c != name and self.glyf[c].numberOfContours), None) if core != stem else None
                for dn in sorted(self.dots, key=lambda n: n != self.dotg):
                    t = take(whole, self.sh.polys(dn))
                    if t: break
                if not (t and len(t[0]) < len(whole)) and wup:
                    for dn in sorted(self.dots, key=lambda n: n != self.dotg):
                        t = take(wup, self.sh.polys(dn))
                        if t and len(t[0]) < len(whole): byturn = True; break
                        t = None
                if t and len(t[0]) < len(whole): di = set(t[0])
                else:                 # by the name: what X_uni0358 has more than X
                    tt = take(whole, self.sh.polys(base)) if base else None
                    if (not tt or len(tt[0]) == len(whole)) and wup and core != stem:      # ... or than the upright X, turned
                        usuf = re.sub(r"\.?(rotat|vrt2|vert|pojrot)$", "", suf)
                        ub = next((c for c in ([core + "." + usuf] if usuf else []) + [core] if c in names and self.glyf[c].numberOfContours), None)
                        tt = take(wup, self.sh.polys(ub)) if ub else None; byturn = bool(tt)
                    if not tt or len(tt[0]) == len(whole): left[name] = "dot not found in the outline"; continue
                    di = set(range(len(whole))) - set(tt[0])
                dot = [whole[i] for i in sorted(di)]; rest = [q for i, q in enumerate(whole) if i not in di]; db = box(dot)
                if db[2] - db[0] > 2.5 * max(self.dw, 1) or db[3] - db[1] > 2.5 * max(self.dw, 1): left[name] = "more than a dot"; continue
                side = "turned" if byturn else self.side(dot, rest)
                if side != "up" and not self.is_turned(name): side = "up"      # under a tall tone mark the dot is low in the glyph: the letter decides (at_shoulder)
                if not side: left[name] = "dot at the middle of a turned form"; continue
                if not self.is_letter(None, up(rest) if side == "turned" else rest): left[name] = "the rest is no letter"; continue
                fm = {"kind": "simple", "di": sorted(di), "base": base}
                if side == "up":
                    let, mark, ln = None, [], ""
                    for cand in (self.o, self.O):
                        tt = cand and take(rest, self.sh.polys(cand))
                        if tt: let = [rest[i] for i in tt[0]]; mark = [q for i, q in enumerate(rest) if i not in tt[0]]; ln = cand; break
                    if let is None: let, mark = self.unfuse(*self.split(rest))
                    fm.update({"dot": dot, "letter": let, "mark": mark, "lname": ln, "rot": False})
            if fm is None: continue
            if "dot" not in fm:       # turned for vertical text: the plain letter is looked for upright, as in the other forms
                ur = up(rest); let = None; usuf = re.sub(r"\.?(rotat|vrt2|vert|pojrot)$", "", name.partition(".")[2])
                for cand in ([l + "." + usuf for l in "oO"] if usuf else []) + [self.o, self.O]:
                    tt = take(ur, self.sh.polys(cand)) if cand and cand in names and self.glyf[cand].numberOfContours > 0 else None
                    if tt: let = [ur[i] for i in tt[0]]; mark = [q for i, q in enumerate(ur) if i not in tt[0]]; break
                if let is None: let, mark = self.unfuse(*self.split(ur))
                fm.update({"dot": up(dot), "letter": let, "mark": mark, "lname": "", "rot": True})
            if not fm["letter"] or not self.at_shoulder(fm["dot"], fm["letter"], fm["kind"] == "simple"): left[name] = "dot not at the shoulder"; continue
            if not fm["rot"] and box(fm["letter"])[1] > self.ofoot + 0.25 * self.m.xh: left[name] = "raised o"; continue        # a raised o (º from an ordinal feature) is not the letter
            out[name] = fm
        for name, fm in out.items():
            lb = box(fm["letter"]); h = lb[3] - lb[1]
            fm["case"] = "upper" if h >= (self.m.xh + self.cap) / 2 else "lower"
            # one letter, one group: the letter and where it stands in the form
            fm["group"] = (fm["rot"], round(lb[0] / 2), round(lb[1] / 2), round(lb[2] / 2), round(lb[3] / 2))
        return out

    def is_turned(self, name):
        return name in self.vertical() or bool(re.search(r"\.(rotat|vrt2|vert|pojrot)$", name))

    @staticmethod
    def side(dot, rest):
        """How the form stands: "up" (the dot in the upper half of the glyph) or "turned" (in the lower half: a form
        turned a quarter to the right for vertical text)."""
        db, rb = box(dot), box(rest)
        if not db or not rb: return None
        cy = (db[1] + db[3]) / 2; my = (rb[1] + rb[3]) / 2
        return "up" if cy > my else "turned" if cy < my - 0.1 * (rb[3] - rb[1]) else None

    def at_shoulder(self, dot, let, strict):
        """The dot stands at the right of the letter (both upright): its middle over the right third of the body or
        beyond, and not under the letter.  strict (a dot found by its shape in a flat outline): well above the
        middle too.  A dot above the middle of the letter (ȯ), under it (ọ) or one of two (ö) is not the dot of o͘,
        however alike it is drawn."""
        db, lb = box(dot), box(let)
        if not db or not lb: return False
        br = body_right(let, TAIL_MIN * self.u) or lb[2]; cx, cy = (db[0] + db[2]) / 2, (db[1] + db[3]) / 2; h = lb[3] - lb[1]
        return cx > lb[0] + 0.7 * (br - lb[0]) and cy > (lb[1] + lb[3]) / 2 + (0.2 * h if strict else -0.2 * h)

    def kept(self, name):
        """For a simple glyph: the contour numbers that sh.polys(name) keeps (it leaves out the writing rules of a
        ruled face), or None if the outline does not come contour by contour."""
        p = S.Flat(self.sh.gs); self.sh.gs[name].draw(p)
        if len(p.polys) != self.glyf[name].numberOfContours: return None
        return [i for i, q in enumerate(p.polys) if not self.sh.rule(name, q)]

    def measure(self, fm, dx=0.0, dy=0.0):
        """White of the dot at (dx, dy) from where it is: against the body, a stroke right of the body, the tone mark."""
        D = shifted(fm["dot"], dx, dy) if dx or dy else fm["dot"]; g = self.geo(fm)
        r = {}
        d = dist(D, g["body"], self.step); r["white"] = d[0] if d else None
        if d and d[1]: r["dir"] = round(degrees(atan2(d[1][1] - d[2][1], d[1][0] - d[2][0])))
        if g["tail"]:
            d = dist(D, g["tail"], self.step); r["stroke"] = d[0] if d else None
        if fm["mark"]:
            d = dist(D, fm["mark"], self.step); r["mark"] = d[0] if d else None
        if g["hull"]:
            d = dist(D, g["hull"], self.step); r["hull"] = d[0] if d else None
        db = box(D); r["cx"] = (db[0] + db[2]) / 2 - g["br"]; r["cy"] = (db[1] + db[3]) / 2 - g["top"]
        return r

    def geo(self, fm):
        if "_geo" not in fm:
            br = body_right(fm["letter"], TAIL_MIN * self.u); tol = 0.012 * self.u; lb = box(fm["letter"])
            body = clip_x(fm["letter"], br + tol, True); tail = clip_x(fm["letter"], br + tol, False); tb = box(tail)
            if not tb or tb[2] - br < TAIL_MIN * self.u: body, tail = fm["letter"], []      # a serif, a nub: part of the body
            fm["_geo"] = {"br": br, "top": lb[3], "body": body, "tail": tail, "cxmin": min(CX_MIN[fm["case"]] * self.u, CX_WIDE * (br - lb[0])),
                          "pb": sample(body, self.u / 200.0), "pt": sample(tail, self.u / 200.0), "pm": sample(fm["mark"], self.u / 200.0),
                          "pd": sample(fm["dot"], self.u / 400.0)}
            hp = hull(fm["_geo"]["pb"]); fm["_geo"]["hull"] = [hp] if len(hp) >= 3 else []; fm["_geo"]["ph"] = sample(fm["_geo"]["hull"], self.u / 200.0)
        return fm["_geo"]

    def try_at(self, fm, dy, aim, now):
        """The dot lifted by dy and moved left as far as it may go: -> (white from the body there, move left) or None."""
        g = self.geo(fm); u = self.u; D = [(x, y + dy) for x, y in g["pd"]]
        sc = min(SCLEAR * u, now.get("stroke", 1e18) - 1) if g["pt"] else 0
        mc = min(MCLEAR * u, now.get("mark", 1e18) - 1) if g["pm"] else 0
        nh = now.get("hull"); hc = min(HULL * aim, nh - 1) if g["ph"] and nh is not None else 0
        if g["ph"] and nh is not None and nh <= 1:      # the dot stands inside the outline of the body already: it stays where the build put it
            fm["_why"] = "hull"; return now["white"], 0.0
        if dy and hc > 0 and limit_left(D, g["ph"], hc) == 0.0: return None
        if dy:      # is the lifted dot free where it stands?
            if limit_left(D, g["pb"], min(aim, max(now["white"] - 1, 1))) == 0.0: return None
            if g["pt"] and sc > 0 and limit_left(D, g["pt"], sc) == 0.0: return None
            if g["pm"] and mc > 0 and limit_left(D, g["pm"], mc) == 0.0: return None
        # the higher the dot stands over the top of the letter, the less it may come in over it: beside a tone mark it
        # would read as part of the mark, or as a dot above
        bot = min(y for _, y in D) - g["top"]; inward = g["cxmin"] * max(0.0, 1.0 - max(0.0, bot) / (ABOVE * u))
        c = {"aim": limit_left(D, g["pb"], aim) if now["white"] > aim else 0.0,
             "stroke": limit_left(D, g["pt"], sc) if g["pt"] and sc > 0 else 1e18,
             "mark": limit_left(D, g["pm"], mc) if g["pm"] and mc > 0 else 1e18,
             "hull": limit_left(D, g["ph"], hc) if hc > 0 else 1e18,
             "centre": max(0.0, now["cx"] + (0.0 if dy > 0 else inward)), "most": MAXMOVE * u}       # a lifted dot never comes to stand over the letter
        why = min(c, key=c.get); m = c[why]
        if self.m.pitch: m = (m // self.m.pitch) * self.m.pitch
        m = float(int(m))
        w = dist(shifted(fm["dot"], -m, dy), g["body"], self.step)
        w = w[0] if w else None
        if w is not None and w < aim - 0.002 * u and m > 0:      # the sampled points let it slip a little too far
            back = float(int(aim - w) + 1)
            if self.m.pitch: back = -(-back // self.m.pitch) * self.m.pitch
            m = max(0.0, m - back)
            w = dist(shifted(fm["dot"], -m, dy), g["body"], self.step); w = w[0] if w else None
        fm["_why"] = why
        return w, m

    def place(self, fm, aim, dys=None):
        """(move left, lift, white there) for one form.  The dot keeps its height; only where a stroke of the letter
        lies in its way is it lifted, as little as lets it pass (or to one of the heights `dys`)."""
        u = self.u; now = self.measure(fm)
        if now["white"] is None: return 0.0, 0.0, None
        g = self.m.pitch or 0.01 * u
        if dys is None:
            dys = [0.0] + ([i * g for i in range(1, int(MAXRISE * u / g) + 1)] if self.geo(fm)["tail"] else [])
        best = None; why = None
        for dy in dys:
            if dy < 0 or dy > MAXRISE * u or now["cy"] + dy > max(HIGH * u, now["cy"]): continue
            r = self.try_at(fm, dy, aim, now)
            if r is None or r[0] is None: continue
            w, m = r
            if w <= aim + TOL * u: return m, dy, w
            if best is None or w < best[2] - 0.01 * u: best = (m, dy, w); why = fm.get("_why")
        if why: fm["_why"] = why
        return best if best else (0.0, 0.0, now["white"])

    def lower(self, fm, aim, got, base_dy=0.0):
        """A dot that is still far after its move (a tone mark, or the rule for its middle, holds it) comes down, as
        little as brings it to the aim: never lower than CY_MIN from the top of the letter, and only if that wins
        DROP_GAIN of white.  got = (move left, lift, white) so far -> the same, improved or not."""
        u = self.u; m0, d0, w0 = got
        if w0 is None or w0 - aim <= LIMIT * u: return got
        now = self.measure(fm); g = self.m.pitch or 0.01 * u; floor = CY_MIN[bool(fm["mark"])] * u; best = None
        why0 = fm.get("_why"); why = None
        over = self.geo(fm)["top"] - self.cap       # a capital that rises over the height of capitals (a flourish): the height counts from there
        if fm["case"] == "upper" and over > FLOURISH * u: floor -= over
        k = 1
        while True:
            dy = base_dy - k * g; k += 1
            if now["cy"] + dy < floor - 0.5: break
            r = self.try_at(fm, dy, aim, now)
            if r is None or r[0] is None: continue
            w, m = r
            if w <= aim + TOL * u: best = (m, dy, w); why = fm.get("_why"); break
            if best is None or w < best[2] - 0.004 * u: best = (m, dy, w); why = fm.get("_why")
        if best and best[2] <= w0 - DROP_GAIN * u and best[2] >= aim - TOL * u:
            if why: fm["_why"] = why
            return best
        if why0: fm["_why"] = why0
        return got

    # -- CHECK
    def survey(self, fs=None):
        fs = self.forms() if fs is None else fs; rows = []
        for name, fm in fs.items():
            r = self.measure(fm); a = self.aim(fm["case"])
            if r["white"] is None: continue
            rows.append({"glyph": name, "case": fm["case"], "letter": fm["lname"], "kind": fm["kind"], "toned": bool(fm["mark"]),
                         "white": r["white"], "aim": a, "excess": r["white"] - a, **{k: r[k] for k in ("stroke", "mark", "dir", "cx", "cy") if k in r}})
        return rows

    def plan(self, fs):
        """Where each dot goes: -> (moves {glyph: (left, up, white there)}, held {glyph: (white, what holds it)}).
        One letter, one lift: the plain form of a letter sets how far its dot is lifted, the forms with a tone mark
        take that height and come as near as the mark lets them.  A form over the limit whose plain form is not
        is placed at the height it has."""
        u = self.u; groups = {}; moves = {}; held = {}
        for name, fm in fs.items(): groups.setdefault(fm["group"], []).append(name)
        g = self.m.pitch or 0.01 * u; around = lambda c: sorted([i * g for i in range(-int(MAXRISE * u / g), int(MAXRISE * u / g) + 1)], key=lambda v: abs(v - c))
        for key, names in groups.items():
            plain = [n for n in names if not fs[n]["mark"]]; lead = plain[0] if plain else None
            aim = self.aim(fs[names[0]]["case"]); dy0 = None
            # a letter that only comes with a tone mark: the lift is the one its dot would get without the mark
            lf = fs[lead] if lead else {k: v for k, v in fs[names[0]].items() if k != "_geo"} | {"mark": []}
            now = self.measure(lf)
            if now["white"] is not None and now["white"] - aim > LIMIT * u:
                m0, d0, w0 = self.place(lf, aim)
                if d0 <= 0: m0, d0, w0 = self.lower(lf, aim, (m0, d0, w0))
                if w0 is not None and (m0 >= MINMOVE * u or abs(d0) >= MINMOVE * u) and w0 <= now["white"] + 1:
                    dy0 = d0
                    if lead: moves[lead] = (m0, d0, w0)
                if lead and (w0 is None or w0 - aim > LIMIT * u): held[lead] = (w0 if lead in moves else now["white"], lf.get("_why", "?"))
            for n in names:
                if n == lead: continue
                fm = fs[n]; nw = self.measure(fm)
                if nw["white"] is None: continue
                far = nw["white"] - aim > LIMIT * u
                if dy0 is None and not far: continue
                r = self.try_at(fm, dy0 or 0.0, aim, nw)
                if r is None or r[0] is None:      # the tone mark is in the way at that height: the nearest height between this one and the old one
                    m, dy, w = self.place(fm, aim, [v for v in around(dy0 or 0.0) if min(0.0, dy0 or 0.0) <= v <= max(0.0, dy0 or 0.0)])
                else: (w, m), dy = r, dy0 or 0.0
                if dy <= 0: m, dy, w = self.lower(fm, aim, (m, dy, w), dy)
                ok = w is not None and w <= nw["white"] + 1 and (m >= MINMOVE * u or abs(dy) >= MINMOVE * u)      # never further off than it was
                if ok: moves[n] = (m, dy, w)
                end = w if ok else nw["white"]
                if end - aim > LIMIT * u: held[n] = (end, fm.get("_why", "?"))
        own = self.own_rule()
        if own:      # the font sets this letter with the dot as a mark of its own: its drawn forms are not what text shows
            self.left.update({n: "the font sets this letter by a mark rule of its own" for n in fs if fs[n]["case"] in own})
            moves = {n: v for n, v in moves.items() if fs[n]["case"] not in own}; held = {n: v for n, v in held.items() if fs[n]["case"] not in own}
        return moves, held

    def loose(self):
        """Clusters in which the dot is a glyph of its own, placed by GPOS: [(text, glyphs)].  The font's own rules may
        put another glyph in the place of the encoded dot there (a dot for capitals), so the count decides too: one
        glyph more than the letter alone."""
        out = []
        for V in "oO":
            if ord(V) not in self.cm: continue
            run = self.m.shape(V + "\u0358")
            if any(g[0] in self.dots for g in run) or len(run) > len(self.m.shape(V)): out.append((V + "\u0358", [g[0] for g in run]))
        return out

    def own_rule(self):
        """The cases ("lower", "upper") whose dotted letter the font sets by a mark rule of its own: text shows that
        placement, not the glyphs that draw the dot, so neither those glyphs nor the anchor are touched."""
        return {"lower" if t[0] == "o" else "upper" for t, _ in self.loose()}


WHY = {"stroke": "a stroke of the letter", "mark": "the tone mark", "centre": "it stands over the letter already", "most": "the most a dot is moved",
       "aim": "the letter", "hull": "the opening of the letter", "?": "no place nearer"}


def check(path):
    d = Dot(open(path, "rb").read()); u = d.u; fs = d.forms(); rows = d.survey(fs)
    moves, held = d.plan(fs)
    far = [r for r in rows if r["excess"] > LIMIT * u and r["glyph"] in moves]
    own = d.own_rule()      # these letters are set by a mark rule of the font: text does not show the drawn forms
    touch = [r for r in rows if r["white"] < TOUCH * u and r["case"] not in own]
    return {"upm": u, "mono": d.m.mono, "pixel": d.m.pitch, "has_dot": bool(d.dotg), "loose": d.loose(), "forms": len(rows),
            "own_rule": sorted(own), "judged": sum(r["case"] not in own for r in rows), "not_taken": d.left,
            "aim": {c: round(d.aim(c) / u, 4) for c in ("lower", "upper")} if d.dotg else {},
            "far": [[r["glyph"], round(r["white"] / u, 3), round(r["excess"] / u, 3), round(moves[r["glyph"]][2] / u, 3) if r["glyph"] in moves else None]
                    for r in sorted(far, key=lambda r: -r["excess"])],
            "held": [[n, round(w / u, 3), y] for n, (w, y) in held.items()],
            "touch": [[r["glyph"], round(r["white"] / u, 3)] for r in touch],
            "plain": {r["glyph"]: round(r["white"] / u, 3) for r in rows if not r["toned"]}}


# ---- what follows the move: colour layers, kerning -------------------------------------------------------------------
def colr_follow(f, shifts, dots):
    """A colour font paints the dotted o from layers of its own (COLR): the layer that paints the dot gets the same
    move.  shifts {glyph: (dx, dy)} -> (glyphs followed, glyphs that could not be followed)."""
    if "COLR" not in f: return [], []
    colr = f["COLR"]
    if colr.version == 0: return [], [n for n in shifts if n in colr.ColorLayers]
    from fontTools.ttLib.tables import otTables as ot
    t = colr.table; done = []; bad = []
    if getattr(t, "BaseGlyphRecordArray", None):      # the old kind of layers inside a new table
        bad += [n for n in shifts if any(r.BaseGlyph == n for r in t.BaseGlyphRecordArray.BaseGlyphRecord)]
    recs = {r.BaseGlyph: r for r in t.BaseGlyphList.BaseGlyphPaintRecord} if t.BaseGlyphList else {}
    def is_dot(p): return p.Format in (10, 11) and p.Glyph in dots
    for n, (dx, dy) in shifts.items():
        r = recs.get(n)
        if r is None: continue
        top = r.Paint
        if top.Format != 1 or t.LayerList is None: bad.append(n); continue
        layers = t.LayerList.Paint[top.FirstLayerIndex:top.FirstLayerIndex + top.NumLayers]; new = []; hits = 0
        for p in layers:
            if is_dot(p) or (p.Format == 14 and is_dot(p.Paint)):
                q = ot.Paint(); q.Format = 14; hits += 1
                if p.Format == 14: q.Paint, q.dx, q.dy = p.Paint, p.dx + dx, p.dy + dy
                else: q.Paint, q.dx, q.dy = p, dx, dy
                new.append(q)
            else: new.append(p)
        if hits != 1: bad.append(n); continue
        q = ot.Paint(); q.Format = 1; q.FirstLayerIndex = len(t.LayerList.Paint); q.NumLayers = len(new)
        t.LayerList.Paint.extend(new); t.LayerList.LayerCount = len(t.LayerList.Paint); r.Paint = q; done.append(n)
        clips = getattr(t, "ClipList", None)
        if clips is not None and n in clips.clips:
            g = f["glyf"][n]; c = clips.clips[n]
            c.xMin, c.yMin, c.xMax, c.yMax = min(c.xMin, g.xMin), min(c.yMin, g.yMin), max(c.xMax, g.xMax), max(c.yMax, g.yMax)
    return done, bad


def colr_dot_at(f, name, dots):
    """Where the colour layers of `name` paint the dot: (dx, dy), or None if they do not paint it by itself."""
    if "COLR" not in f or f["COLR"].version == 0: return None
    t = f["COLR"].table
    r = next((r for r in t.BaseGlyphList.BaseGlyphPaintRecord if r.BaseGlyph == name), None) if t.BaseGlyphList else None
    if r is None or r.Paint.Format != 1: return None
    for p in t.LayerList.Paint[r.Paint.FirstLayerIndex:r.Paint.FirstLayerIndex + r.Paint.NumLayers]:
        if p.Format in (10, 11) and p.Glyph in dots: return (0, 0)
        if p.Format == 14 and p.Paint.Format in (10, 11) and p.Paint.Glyph in dots: return (p.dx, p.dy)
    return None


class Kern:
    """The pair adjustments of `kern` in GPOS: K(first, second) = what is added to the advance of the first glyph."""
    def __init__(self, f):
        self.lookups = []
        if "GPOS" not in f or not f["GPOS"].table.LookupList or not f["GPOS"].table.FeatureList: return
        t = f["GPOS"].table; idx = sorted({li for fr in t.FeatureList.FeatureRecord if fr.FeatureTag == "kern" for li in fr.Feature.LookupListIndex})
        for li in idx:
            lk = t.LookupList.Lookup[li]; subs = []
            for st in lk.SubTable:
                st = getattr(st, "ExtSubTable", st)
                if getattr(st, "LookupType", lk.LookupType) != 2 and lk.LookupType != 2: continue
                if not hasattr(st, "Coverage"): continue
                cov = {g: i for i, g in enumerate(st.Coverage.glyphs)}
                if st.Format == 1:
                    subs.append((1, cov, [{r.SecondGlyph: (r.Value1.XAdvance or 0) if r.Value1 is not None and hasattr(r.Value1, "XAdvance") else 0 for r in ps.PairValueRecord} for ps in st.PairSet]))
                else:
                    rows = [[(c.Value1.XAdvance or 0) if c.Value1 is not None and hasattr(c.Value1, "XAdvance") else 0 for c in r.Class2Record] for r in st.Class1Record]
                    by2 = {}
                    for g, c in st.ClassDef2.classDefs.items(): by2.setdefault(c, []).append(g)
                    subs.append((2, cov, st.ClassDef1.classDefs, st.ClassDef2.classDefs, rows, by2))
            if subs: self.lookups.append(subs)

    def __call__(self, a, b):
        v = 0
        for subs in self.lookups:
            for st in subs:
                if a not in st[1]: continue
                if st[0] == 1:
                    ps = st[2][st[1][a]]
                    if b in ps: v += ps[b]; break
                else:
                    v += st[4][st[2].get(a, 0)][st[3].get(b, 0)]; break
        return v

    def seconds(self, a):
        """Every glyph that has an adjustment of its own after `a`."""
        out = set()
        for subs in self.lookups:
            for st in subs:
                if a not in st[1]: continue
                if st[0] == 1: out |= {b for b, v in st[2][st[1][a]].items() if v}
                else:
                    row = st[4][st[2].get(a, 0)]
                    for c, gs in st[5].items():
                        if c < len(row) and row[c]: out |= set(gs)
                    break
        return out


def kern_keep(f, d, fs, moves, shifts, old_adv):
    """After the move: (1) where the shorter advance has brought what follows the dotted letter nearer than it stands
    after the same letter without the dot, it goes back to that distance, or to where it stood if that was nearer
    still (a build that tucked the hyphen and the word space in under a far dot leaves a kerning pair that must
    not be added to the shorter advance); (2) a letter before it whose arm reaches over the o (the bar of T) keeps
    NCLEAR from the dot, or what it had if that was less; (3) so does the letter after it, which a dot that came
    down beside the shoulder may meet lower than before; (4) a hyphen or other sign that the shorter advance has
    brought onto the letter itself (the exit stroke of a joined o) keeps TOUCH from it, or what it had if that was
    less, unless the font sets its own plain letter in this form before that sign and so means them to meet
    (Ephesis does; Momo Signature sets a final form of o before a hyphen, which the dotted letter does not have
    there).  Rule (4) looks only at what follows a word in running text (AFTER).  -> {(first, second): added advance}"""
    K = Kern(f); hmtx = f["hmtx"]; add = {}; u = d.u
    for n in moves:
        fm = fs[n]; base = fm["base"]; cut = old_adv[n] - hmtx[n][0]
        if fm["rot"] or not base or base not in hmtx.metrics or cut <= 0: continue
        for r in K.seconds(n) | K.seconds(base):
            need = min(cut, hmtx[base][0] + K(base, r) - hmtx[n][0] - K(n, r))
            if need > 0: add[(n, r)] = need
    if d.m.mono: return add
    cm = f.getBestCmap(); lefts = sorted({cm[c] for c in range(0x41, 0x250) if c in cm and (chr(c).isalpha())})
    # what may follow besides letters: hyphen, dashes, punctuation, figures.  They join nothing, so they also keep
    # TOUCH from the dot where the build had left less (a hyphen at the height of the dot, set right against it)
    signs = sorted({cm[c] for r in ((0x21, 0x41), (0x5B, 0x61), (0x7B, 0x7F), (0xA1, 0xC0), (0x2010, 0x2040)) for c in range(*r) if c in cm} - set(lefts) - d.dots)
    sset = set(signs); pix = lambda v: (-(-v // d.m.pitch) * d.m.pitch) if d.m.pitch else v        # whole pixels in a pixel face
    polys = {}; short = []
    def apart(new, q, off, sign, want, wa, clear):
        """How far the glyph q at `off` must go (to the right: sign 1, to the left: -1) for `want` of white from the dot;
        None where a quarter of an em does not bring it."""
        need = 0.0
        for _ in range(12):
            need += pix(max(2.0, want - wa))
            if need > 0.25 * u: return None
            t = dist(new, shifted(q, off + sign * need, 0), d.step, clear + 2); wa = t[0] if t else 0.0
            if wa >= want - 1: return need
        return None
    for n, (m, dy, w) in moves.items():         # (3) the letter after
        fm = fs[n]
        if fm["rot"]: continue
        dx, dyy = shifts[n]; new = shifted(fm["dot"], dx, dyy); nb = box(new); ob = box(fm["dot"]); clear = NCLEAR * u
        for r in lefts + signs:
            if r == n: continue
            if r not in polys:
                q = d.sh.polys(r); polys[r] = (q, box(q))
            q, rb = polys[r]
            k = K(n, r); off = hmtx[n][0] + k + add.get((n, r), 0)       # where the letter after stands, seen from the dotted form
            if not rb or rb[0] + off > nb[2] + clear or rb[3] < nb[1] - clear or rb[1] > nb[3] + clear: continue
            after = dist(new, shifted(q, off, 0), d.step, clear + 2)
            wa = after[0] if after else 0.0
            if wa >= clear - 1: continue
            before = dist(fm["dot"], shifted(q, old_adv[n] + k, 0), d.step, clear + 2); wb = before[0] if before else 0.0
            if wa >= min(clear, wb) - 1: continue        # no nearer than it was
            want = min(clear, max(wb, TOUCH * u) if r in sset else wb)
            need = apart(new, q, off, 1, want, wa, clear)
            if need is None: short.append((n, r))
            else: add[(n, r)] = add.get((n, r), 0) + int(round(need))
    rev = {}; own = {}; reach = {}
    for c, g in sorted(cm.items()): rev.setdefault(g, chr(c))
    follow = [cm[ord(c)] for c in AFTER if ord(c) in cm]; follow = [r for i, r in enumerate(follow) if r in sset and r not in follow[:i]]
    def font_sets(base, r, wa):
        """Does the font itself set the plain letter in the form `base` right before the sign r?  Asked of the shaper
        where it sets that form by itself; of an alternate it does not reach (a stylistic set, a half-width form),
        whether the plain form of it stands as near the sign."""
        c = rev.get(base) or rev.get(base.split(".")[0]); sc = rev.get(r)
        if not c or not sc: return False
        if base not in reach:
            # the glyph a character maps to is the shaper's to set or to replace (Momo Signature never leaves o as it is)
            reach[base] = base in rev or any(g[0] == base for t in (c, "h" + c, c + "s", "h" + c + "s", c + "-", "h" + c + "-s", "h" + c + ".", "H" + c + "S")
                                             for g in d.m.shape(t))
        if reach[base]:
            if (base, r) not in own:
                own[(base, r)] = any(a == base and b == r for text in (c + sc, "h" + c + sc, c + sc + "s", "h" + c + sc + "s", "H" + c + sc + "S", "ch" + c + sc + "sian")
                                     for gl in [[g[0] for g in d.m.shape(text)]] for a, b in zip(gl, gl[1:]))
            return own[(base, r)]
        if base not in hmtx.metrics: return False
        t = dist(d.sh.polys(base), shifted(polys[r][0], hmtx[base][0] + K(base, r), 0), d.step, TOUCH * u + 2)
        return (t[0] if t else 0.0) <= wa + 1
    for n in moves:                             # (4) a sign brought onto the letter itself
        fm = fs[n]; cut = old_adv[n] - hmtx[n][0]
        if fm["rot"] or cut <= 0 or not fm["base"]: continue
        body = list(fm["letter"]) + list(fm["mark"] or []); bb = box(body); touch = TOUCH * u
        if not bb: continue
        for r in follow:
            if r not in polys:
                q = d.sh.polys(r); polys[r] = (q, box(q))
            q, rb = polys[r]
            k = K(n, r); off = hmtx[n][0] + k + add.get((n, r), 0)
            if not rb or rb[0] + off > bb[2] + touch or rb[3] < bb[1] - touch or rb[1] > bb[3] + touch: continue
            after = dist(body, shifted(q, off, 0), d.step, touch + 2); wa = after[0] if after else 0.0
            if wa >= touch - 1: continue
            before = dist(body, shifted(q, old_adv[n] + k, 0), d.step, touch + 2); wb = before[0] if before else 0.0
            want = min(touch, wb)
            if wa >= want - 1 or font_sets(fm.get("lname") or fm["base"], r, wa): continue      # (the plain letter inside: a tone mark does not change how the letter ends)
            need = apart(body, q, off, 1, want, wa, touch)
            if need is None: short.append((n, r))
            else: add[(n, r)] = add.get((n, r), 0) + int(round(need))
    for n, (m, dy, w) in moves.items():
        fm = fs[n]
        if fm["rot"]: continue
        dx, dyy = shifts[n]; new = shifted(fm["dot"], dx, dyy); nb = box(new); clear = NCLEAR * u
        for l in lefts:
            if l == n: continue
            off = -(hmtx[l][0] + K(l, n))      # where the letter before stands, seen from the dotted form
            if l not in polys:
                q = d.sh.polys(l); polys[l] = (q, box(q))
            q, lb = polys[l]
            if not lb or lb[2] + off < nb[0] - clear or lb[3] < nb[1] - clear or lb[1] > nb[3] + clear: continue
            L = shifted(q, off, 0); after = dist(new, L, d.step, clear + 2)
            wa = after[0] if after else 0.0
            if wa >= clear - 1: continue
            before = dist(fm["dot"], L, d.step, clear + 2); wb = before[0] if before else 0.0
            want = min(clear, wb)
            if wa >= want - 1: continue
            need = apart(new, q, off, -1, want, wa, clear)      # apart until the white is back
            if need is None: short.append((l, n))
            else: add[(l, n)] = add.get((l, n), 0) + int(round(need))
    d.kern_short = short
    return add


# ---- FIT ---------------------------------------------------------------------------------------------------------------
def fit(src, dst):
    data = open(src, "rb").read(); d = Dot(data); u = d.u; log = {"dot_near": "nothing to do"}
    def stop(why=None):         # nothing is changed: DST gets the font as it is
        if why: log["why"] = why
        if d.left: log["not_taken"] = d.left
        if os.path.abspath(dst) != os.path.abspath(src): open(dst, "wb").write(data)
        return log
    d.left = {}
    if not d.dotg or d.glyf is None: return stop("no U+0358, or no TrueType outlines")
    fs = d.forms()
    if not fs:
        return stop("the dot is placed as a mark by GPOS in every form" if d.loose() else "no form draws the dot")
    moves, held = d.plan(fs)
    for n in [n for n in moves if fs[n]["kind"] == "simple"]:
        k = d.kept(n)
        if k is None: del moves[n]; d.left[n] = "the outline does not come contour by contour"
        else: fs[n]["gi"] = [k[i] for i in fs[n]["di"]]
    log["held"] = {n: [round(w / u, 3), y] for n, (w, y) in held.items()}
    if not moves: return stop()
    f = TTFont(io.BytesIO(data)); glyf = f["glyf"]; hmtx = f["hmtx"]; vmtx = f["vmtx"] if "vmtx" in f else None; done = {}; adv_cut = {}; shifts = {}; old_adv = {}
    ruled = bool(d.sh.rule_ys)
    for n, (m, dy, w) in moves.items():
        fm = fs[n]; g = glyf[n]; m, dy = int(round(m)), int(round(dy)); g.recalcBounds(glyf); top0, right0, foot0 = g.yMax, g.xMax, g.yMin
        ddx, ddy = (dy, m) if fm["rot"] else (-m, dy)          # a turned form: left is up, up is right
        before = d.measure(fm); shifts[n] = (ddx, ddy); old_adv[n] = hmtx[n][0]
        if fm["kind"] == "composite":
            c = g.components[fm["ci"]]; c.x += ddx; c.y += ddy
        else:
            co = g.coordinates; ends = g.endPtsOfContours; starts = [0] + [e + 1 for e in ends[:-1]]
            for ci in fm["gi"]:
                for k in range(starts[ci], ends[ci] + 1): co[k] = (co[k][0] + ddx, co[k][1] + ddy)
        g.recalcBounds(glyf)
        # the advance follows the ink: what stands rightmost in the form (the dot, or now the exit stroke of the
        # letter) keeps the white it had before what follows, so a word-final o͘ of a script does not run its
        # stroke into the next word.  Never under the advance of the letter without the dot.  A fixed pitch keeps
        # its cell, and so does a ruled face, whose rules are drawn as long as the advance
        cut = 0; base = fm["base"]
        if base and not d.m.mono and not (ruled and fm["kind"] == "simple"):
            if fm["rot"]:
                if vmtx is not None and vmtx[n][0] > vmtx[base][0]: cut = max(0, min(g.yMin - foot0, vmtx[n][0] - vmtx[base][0]))
            elif hmtx[n][0] > hmtx[base][0]: cut = max(0, min(right0 - g.xMax, hmtx[n][0] - hmtx[base][0]))
        hmtx[n] = (hmtx[n][0] - (0 if fm["rot"] else cut), g.xMin)
        if vmtx is not None: vmtx[n] = (vmtx[n][0] - (cut if fm["rot"] else 0), vmtx[n][1] + top0 - g.yMax)      # the same origin for vertical text
        adv_cut[n] = 0 if fm["rot"] else cut
        done[n] = {"left": m, "up": dy, "advance": -cut, "white": [round(before["white"] / u, 3), round((w if w is not None else before["white"]) / u, 3)]}
        if fm["rot"]: done[n]["turned"] = True
    # composites that hold a moved form move with it; their advance follows where it was the form's
    for n in f.getGlyphOrder():
        g = glyf[n]
        if n in moves or not g.isComposite(): continue
        inner = [c.glyphName for c in g.components if c.glyphName in adv_cut]
        if inner:
            g.recalcBounds(glyf)
            if hmtx[n][0] == hmtx[inner[0]][0] + adv_cut[inner[0]]: hmtx[n] = (hmtx[n][0] - adv_cut[inner[0]], hmtx[n][1])
    # the anchor that places a loose U+0358 on the same letter
    anchors = 0
    if "GPOS" in f and f["GPOS"].table.LookupList:
        by_base = {}
        for n, (m, dy, w) in moves.items():
            fm = fs[n]
            if fm["kind"] == "composite" and len(glyf[n].components) == 2 and fm["base"] and not fm["rot"]: by_base[fm["base"]] = (int(round(m)), int(round(dy)))
        for lk in f["GPOS"].table.LookupList.Lookup:
            for st in lk.SubTable:
                st = getattr(st, "ExtSubTable", st)
                if getattr(st, "LookupType", lk.LookupType) != 4 and lk.LookupType != 4: continue
                if not hasattr(st, "MarkCoverage") or d.dotg not in st.MarkCoverage.glyphs: continue
                cls = st.MarkArray.MarkRecord[st.MarkCoverage.glyphs.index(d.dotg)].Class
                for bi, bg in enumerate(st.BaseCoverage.glyphs):
                    if bg in by_base:
                        a = st.BaseArray.BaseRecord[bi].BaseAnchor[cls]
                        if a is not None: a.XCoordinate -= by_base[bg][0]; a.YCoordinate += by_base[bg][1]; anchors += 1
    # colour layers that paint the dot follow it
    followed, lost = colr_follow(f, shifts, d.dots)
    if lost: log["dot_near"] = "stopped"; log["why"] = "colour layers draw the dot in a way that cannot follow: " + ", ".join(lost[:6]); return log
    # kerning: nothing nearer after the dotted letter than after the letter itself; the letter before keeps clear of the dot
    pairs = kern_keep(f, d, fs, moves, shifts, old_adv)
    if pairs:
        if "GPOS" not in f or not f["GPOS"].table.LookupList: return stop("kerning is needed and the font has no GPOS")
        if "kern" in f and not any(fr.FeatureTag == "kern" for fr in (f["GPOS"].table.FeatureList.FeatureRecord if f["GPOS"].table.FeatureList else [])):
            return stop("kerning is needed and the font has only a legacy kern table: a GPOS kern feature would switch the font's own kerning off")
        S.add_kern(f, {"bare": {k: -v for k, v in pairs.items()}, "marked": {}})
    mark_order.apply(f)        # the lookups that attach marks stay behind all kerning (Apple's engine)
    buf = io.BytesIO(); f.save(buf); new = buf.getvalue()
    # measured again on the new font before it is written: the dot stands where it was planned, and nothing else moved
    d2 = Dot(new); fs2 = d2.forms(); bad = []
    for n, (m, dy, w) in moves.items():
        r2 = d2.measure(fs2[n]) if n in fs2 else None
        if r2 is None or r2["white"] is None or abs(r2["white"] - w) > 0.004 * u or box(fs2[n]["letter"]) != box(fs[n]["letter"]) \
                or (box(fs2[n]["mark"]) if fs2[n]["mark"] else None) != (box(fs[n]["mark"]) if fs[n]["mark"] else None): bad.append(n)
        else: done[n]["white"][1] = round(r2["white"] / u, 3)
    if bad:
        log["dot_near"] = "stopped"; log["why"] = "after the move the dot does not stand where it was planned in " + ", ".join(bad[:6]); return log
    f2 = d2.f; K2 = Kern(f2); h2 = f2["hmtx"]; K0 = Kern(d.f)
    tight = [n for n in moves if fs[n]["base"] and not fs[n]["rot"] and fs[n]["base"] in h2.metrics and any(
        h2[n][0] + K2(n, r) < min(h2[fs[n]["base"]][0] + K2(fs[n]["base"], r), old_adv[n] + K0(n, r))
        for r in K2.seconds(n) | K2.seconds(fs[n]["base"]) | K0.seconds(n))]
    off = [n for n in followed if fs[n]["kind"] != "composite" or colr_dot_at(f2, n, d2.dots) != (f2["glyf"][n].components[fs[n]["ci"]].x, f2["glyf"][n].components[fs[n]["ci"]].y)]
    if tight or off:
        log["dot_near"] = "stopped"
        log["why"] = ("what follows stands nearer than after the plain letter: " + ", ".join(tight[:6])) if tight else ("colour layers do not follow in " + ", ".join(off[:6])); return log
    open(dst, "wb").write(new)
    if d.left: log["not_taken"] = d.left
    lead_moves = {n: v for n, v in done.items() if not fs[n]["mark"]}
    log.update({"dot_near": "ok", "moved": len(done), "forms": len(fs), "anchors": anchors, "colour": len(followed), "kern_after": sum(1 for k in pairs if k[0] in moves), "kern_sum": int(sum(v for k, v in pairs.items() if k[0] in moves)),
                "kern_before": {k[0] + "|" + k[1]: v for k, v in pairs.items() if k[0] not in moves}, "kern_short": [a + "|" + b for a, b in getattr(d, "kern_short", [])][:40], "aim": {c: round(d.aim(c) / u, 3) for c in ("lower", "upper")},
                "max_left": round(max(v["left"] for v in done.values()) / u, 3), "max_up": round(max(v["up"] for v in done.values()) / u, 3),
                "min_up": round(min(v["up"] for v in done.values()) / u, 3),
                "plain": {n: v for n, v in lead_moves.items()}, "toned_less": sorted(n for n, v in done.items() if fs[n]["mark"] and any(
                    fs[p]["group"] == fs[n]["group"] and done[p]["left"] - v["left"] > 0.01 * u for p in lead_moves)),
                "glyphs": done})
    return log


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="White between o / O and the dot above right (U+0358): list the forms whose dot stands too far from the "
                                             "letter or touches it; with --out, move the dot in. The module docstring has the rules.")
    ap.add_argument("font", help="built font (.ttf); it is only read")
    ap.add_argument("--out", metavar="DST", help="write the fitted font here and print the log as JSON")
    ap.add_argument("--json", action="store_true", help="print the measurements as JSON (without --out)")
    a = ap.parse_args()
    if a.out:
        log = fit(a.font, a.out); print(json.dumps(log, ensure_ascii=False))
        if log["dot_near"] == "stopped": sys.exit(1)
    else:
        r = check(a.font)
        if a.json: print(json.dumps(r, ensure_ascii=False))
        else:
            print(os.path.basename(a.font) + (": fixed pitch" if r["mono"] else ":") + (f" pixel {r['pixel']}" if r["pixel"] else ""),
                  f"{r['forms']} forms draw the dot; aim {r['aim'].get('lower', 0):.3f} em after o, {r['aim'].get('upper', 0):.3f} em after O")
            if r["loose"]: print("  the dot is a mark of its own, placed by GPOS, in:", ", ".join(t for t, _ in r["loose"]))
            for g, w, e, to in r["far"]: print(f"  far    {g:34} white {w:.3f} em, {e:+.3f} over the aim" + (f"; the fit brings it to {to:.3f}" if to is not None else ""))
            for g, w, y in r["held"]: print(f"  held   {g:34} white {w:.3f} em at the nearest: {WHY.get(y, y)} is in the way")
            for g, w in r["touch"]: print(f"  touch  {g:34} white {w:.3f} em")
            if r["own_rule"]: print("  not judged, look at it: the font sets " + " and ".join({"lower": "o", "upper": "O"}[c] for c in r["own_rule"]) + " with the dot by a mark rule of its own")
            nt = {n: y for n, y in r["not_taken"].items() if "mark rule" not in y}
            if nt: print("  not taken as forms of o͘ / O͘:", "; ".join(f"{n} ({y})" for n, y in list(nt.items())[:12]) + (f" ... ({len(nt)} in all)" if len(nt) > 12 else ""))
            if not r["far"] and not r["touch"] and not r["held"] and r["judged"]: print("  no form stands too far from its letter or touches it")
