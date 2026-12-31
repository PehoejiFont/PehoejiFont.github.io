"""The raised n stands as near its letter as the letters of the font stand to each other.

The build gives the raised nasal letters (U+207F, U+1D3A) one fixed left side bearing.  How much white then lies
between a vowel and the raised letter depends on the vowel's right side alone: where the letters carry room for the
next letter's entry stroke, interlock with feet and serifs, or have round shoulders, "kóaⁿ" opens a hole that the
word does not have anywhere else.  Fonts whose designers drew U+207F themselves do not show it: in 75 proportional
fonts of the collection the white before their raised n is the white between ordinary letters (middle value 0.01 em
less, 90 % of them at most 0.03 em more).

MEASURE   white(V, x) = the shortest distance between the ink of the letter V (with its marks, its dot, its exit
          stroke) and the ink of the glyph x that follows, measured all round on the outlines.
          ordinary    = middle value of white(V, n) over a e i o u  (V, N over the capitals for the raised capital)
          aim         = the larger of `ordinary` and 0.20 x-height (joined hands, whose letters touch, have no
                        ordinary white; the designers' own raised letters keep 0.16 to 0.33 x-height)
          excess      = white(V, raised letter) - aim, for every vowel with every tone (o also as o͘ and o̤, u also
                        as ṳ: the letters of the other sets), and for h (the traditional
                        spelling writes the raised letter after it: ho͘hⁿ), in every form the font sets it in after
                        a letter that can stand before a nasal vowel in POJ (BEFORE, BEFORE_VOWEL; before h only a vowel).
CHECK     sup_near.py FONT [--json]     lists the pairs whose excess is above LIMIT (0.05 em) and that have room to
          come nearer (see FIT) in every use: one kerning value serves a pair after every letter, so a pair that
          the arm of a T or V before it blocks in one use is not listed and does not move.  Capital A does not
          count by itself: under its diagonal every raised letter leaves white, in the designers' fonts too.
          Also listed: the pairs that TOUCH, whose white is under 0.02 em (the raised letter drawn on the arm of
          a capital, on an exit stroke, against the dot of o͘), and the uses in which the letter before the vowel
          touches the raised letter (the long bar of T in "Tiⁿ").  Not where touching is the manner of the font: a
          group whose ordinary letters touch each other and where most raised letters touch too (charted and
          highlighted faces, letters with a shadow or fur).
          And the clusters with a LOOSE mark: a mark between the letter and the raised letter that no rule places
          (offsets 0, 0), so that it hangs on the advance of the glyph before it.  Such a pair is never kerned,
          because the kerning would carry the mark off its letter; the mark needs an anchor first.
FIT       sup_near.py FONT --out DST    a pair that touches moves right until it stands CLEAR (0.035 em), in any
          group; if that takes more than MAXRIGHT (0.35 em) it stays and remains listed.  Where it is the letter
          before the vowel that touches, the move is bound to that letter (letter before, vowel, raised letter),
          because the pair's own value holds after every letter; where the stroke of that letter would send
          the raised letter more than MAXAFTER (0.26 em) away from its own vowel, it is left as drawn before
          that vowel in all its tones and stays listed (log: long_before).  In a face that draws writing rules with every glyph no pair moves right:
          the move would leave a gap in the rules.
          In each group (small letter + ⁿ, capital + ⁿ, capital + ᴺ) that has a pair above LIMIT, every pair
          moves left until its white is `aim`.  The forms of o̤ and ṳ (letters of the other spellings; the build
          drew them with every tone as glyphs of their own and wrote no kerning for those) FOLLOW THEIR PLAIN FORMS:
          the raised letter stands after ó̤ with the white it has after ó once the plan is applied, moved left or
          right as that takes, and after a letter ("To̤ⁿ") it stands as the plain form stands after that letter
          (with the build's own shift there and the one planned here).  They are listed as far when they stand more than LIMIT
          further off than their plain form.  They move no POJ pair: the group's decision, the "joined" test and
          the limit of capital A are taken from the POJ forms (log: other_moves, far_other, touch_other, poj).
          In ruled school hands (Playwrite Guides) room before the raised letter is a filler glyph put in by GSUB,
          not kerning; fill_low() gives those rules their twins for o̤ / ṳ before the kerning is planned (log: fill_low).
          A pair never moves
            - further than to where an ordinary letter would start: `aim` stays between the stem of the raised letter
              and the right side of the letter's body (so a raised letter that stands above the letter, with only
              white below it, is not drawn over the letter or along its exit stroke).  The body of h is its arch,
              not its ascender; the side of a capital includes its arms and serifs;
            - nearer than CLEAR (0.035 em) to the letter before the vowel (the arm of T in "Tiⁿ"), nor so far that
              what follows the raised letter and moves with it (hyphen, full stop, comma, h) comes nearer than CLEAR
              to the vowel (a hyphen tucked under the raised letter, beside an exit stroke);
            - by less than MINMOVE (0.02 em) or more than MAXMOVE (0.30 em); capital A no further than the other
              capitals of its group, so that the raised letter is not drawn in under its diagonal (the same for a
              small letter a that is drawn as a small capital: pointed, with the outline of the face's capital A).
          Written under `kern` in GPOS: one added pair lookup for the raised letter straight after a glyph,
          where the font sets tone marks or the dot of o͘ as separate glyphs a contextual lookup (letter, its one
          or two marks, raised letter) with its own value per letter and mark, and for the moves bound to the
          letter before a second contextual lookup (that letter as backtrack).  In pixel faces the moves are whole
          pixels.  Monospaced fonts are measured and never changed: there the cell is the rule, and designers
          centre their own raised n in it (10 of 10 in the collection).
          The lookups that attach marks are put behind the new kerning (mark_order.py), or Apple's engine would leave the
          marks where they were before it.  No rule is written for the raised letter before a hyphen: hyphen.py sets that white.
          After the fit the font is measured again: if a mark has moved against its letter, the pair that carried
          it is taken out and the fit is done again (log: "carried").
"""
import sys, io, json, os, string, unicodedata as ud
from math import gcd, sqrt
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.pens.basePen import BasePen
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mark_order

LIMIT, CLEAR, MINMOVE, MAXMOVE, AIM_XH = 0.05, 0.035, 0.02, 0.30, 0.20      # em (AIM_XH: of the x-height)
MAXRIGHT = 0.35     # em: the most a touching pair is moved apart (0.30 left the raised n of Fleur De Leah on its capital A, which needs 0.33)
MAXAFTER = 0.26     # em: the most a raised letter is moved away from its own vowel to clear the letter before the vowel.
                    # Set by what independent readers saw: up to 0.26 em the raised letter reads as loose but belonging to its
                    # syllable (WindSong Kiⁿ 0.26, Ephesis Teⁿ 0.16), and that is better than the stroke through it; at 0.26 to
                    # 0.32 em after the narrow i and e of Fleur De Leah (Tiⁿ, Teⁿ) it reads as cut off from the syllable
TOUCH = 0.02               # em: under this the raised letter touches its letter.  Readers of the sheets called pairs
                           # with 0.013 to 0.016 em of white joined (the exit stroke of o in the foot of the raised n).
TONES = ["", "\u0301", "\u0300", "\u0302", "\u0304", "\u030d", "\u0306", "\u030b"]
SUP_N, SUP_CAP = "\u207f", "\u1d3a"
GROUPS = (("lower", "aeiou", SUP_N, "n"), ("upper+n", "AEIOU", SUP_N, "n"), ("upper", "AEIOU", SUP_CAP, "N"))
AFTER_H = {"lower": "h", "upper+n": "H", "upper": "H"}      # traditional spelling: the raised letter after h (ho͘hⁿ)
FOLLOW = "-.,h"            # what stands after the raised letter in running text and moves with it
# What can stand straight before a nasal vowel in POJ, the spelling the raised letters belong to: one of h k p s t
# (ph th kh ch chh end in h; b g j l never take a nasal vowel, and after m n ng the raised letter is not written)
# or the vowel before it in ia oa oe ai ui io au iu.  A form of the vowel or a collision that only arises after
# another letter (the fi ligature, e after c, g or another e) is not measured.
BEFORE = "hkpst"
BEFORE_VOWEL = {"a": "io", "e": "o", "i": "au", "o": "i", "u": "ai"}


class Flat(BasePen):
    def __init__(self, gs): super().__init__(gs); self.polys = []; self.cur = None
    def _moveTo(self, p): self.cur = [p]
    def _lineTo(self, p): self.cur.append(p)
    def _curveToOne(self, a, b, d):
        q = self.cur[-1]
        for i in range(1, 13):
            t = i / 12.0; u = 1 - t
            self.cur.append(tuple(u ** 3 * q[k] + 3 * u * u * t * a[k] + 3 * u * t * t * b[k] + t ** 3 * d[k] for k in (0, 1)))
    def _closePath(self):
        if self.cur: self.polys.append(self.cur)
        self.cur = None
    _endPath = _closePath


class Shapes:
    def __init__(self, f):
        self.gs = f.getGlyphSet(); self.pc = {}; self.hmtx = f["hmtx"]; self.upm = f["head"].unitsPerEm; self.thin = 0.05 * self.upm
        self.rc = {}; self.sc = {}; self.bc = {}; self.rules = {}
        # the heights of the writing rules of a ruled face: the flat bars over the whole advance that the ordinary n
        # carries, if it carries two or more.  In every other face this is empty and no outline loses anything.
        self.rule_ys = set(); n = (f.getBestCmap() or {}).get(ord("n"))
        if n:
            p = Flat(self.gs); self.gs[n].draw(p); bars = [q for q in p.polys if self.bar(n, q)]
            if len(bars) >= 2: self.rule_ys = {self.span(q) for q in bars}
    def polys(self, n):
        if n not in self.pc:
            p = Flat(self.gs); self.gs[n].draw(p); self.pc[n] = [q for q in p.polys if not self.rule(n, q)]
            self.rules[n] = len(p.polys) - len(self.pc[n])
        return self.pc[n]
    @staticmethod
    def span(q):
        ys = [p[1] for p in q]; return (round(min(ys)), round(max(ys)))
    def bar(self, n, q):
        """A flat bar over the whole advance of glyph n."""
        xs = [p[0] for p in q]; ys = [p[1] for p in q]
        return len(set(q)) == 4 and min(xs) <= 0 and max(xs) >= self.hmtx[n][0] > 0 and max(ys) - min(ys) <= self.thin
    def rule(self, n, q):
        """A writing rule of a ruled face: a flat bar over the whole advance, at the height of one of the rules that
        the ordinary n carries.  A bar alone proves nothing: the macron of a narrow ī spans its whole advance too, and
        a version that dropped every such bar did not count that macron as ink and moved the raised n into it."""
        return bool(self.rule_ys) and self.bar(n, q) and self.span(q) in self.rule_ys
    def box(self, n):
        if n not in self.bc:
            pts = [p for q in self.polys(n) for p in q]
            self.bc[n] = (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)) if pts else None
        return self.bc[n]
    def points(self, n):
        """The contours of glyph n as lists of points 1/100 em apart along the outline (a rough or textured outline
        of thousands of short pieces gives no more points than a smooth one)."""
        if n not in self.sc:
            st = self.upm / 100.0; out = []
            for q in self.polys(n):
                c_ = [q[-1]]; acc = 0.0
                for i in range(len(q)):
                    (x1, y1), (x2, y2) = q[i - 1], q[i]; ln = sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)
                    if ln == 0: continue
                    pos = st - acc
                    while pos <= ln:
                        c_.append((x1 + (x2 - x1) * pos / ln, y1 + (y2 - y1) * pos / ln)); pos += st
                    acc = ln - (pos - st)
                out.append(c_)
            self.sc[n] = out
        return self.sc[n]
    def runs(self, n, y):
        """Runs of ink [(x0, x1)] of glyph n at height y (non-zero winding)."""
        k = (n, round(y, 2))
        if k in self.rc: return self.rc[k]
        y += 0.0137; xs = []
        for q in self.polys(n):
            for i in range(len(q)):
                (x1, y1), (x2, y2) = q[i - 1], q[i]
                if (y1 <= y < y2) or (y2 <= y < y1): xs.append((x1 + (x2 - x1) * (y - y1) / (y2 - y1), 1 if y2 > y1 else -1))
        xs.sort(); out = []; w = 0
        for x, d in xs:
            if w == 0: start = x
            w += d
            if w == 0:
                if out and start - out[-1][1] < 0.5: out[-1] = (out[-1][0], x)
                else: out.append((start, x))
        self.rc[k] = out
        return out


def quantile(v, q):
    v = sorted(v); k = q * (len(v) - 1); i = int(k)
    return v[i] + (v[min(i + 1, len(v) - 1)] - v[i]) * (k - i)


def measure_slant(sh, cmap, upm):
    """dx/dy of the stems: median direction of the runs of ink whose two edges are parallel."""
    obs = []
    for c in "ilhnmudtkb":
        n = cmap.get(ord(c)); b = n and sh.box(n)
        if not b: continue
        x = cmap.get(ord("u")); xh = sh.box(x)[3] if x and sh.box(x) else 0.45 * upm
        top = xh if c in "inmu" else b[3]; lo, hi = 0.2 * top, 0.8 * top; st = (hi - lo) / 24.0
        rows = [sh.runs(n, lo + st * i) for i in range(25)]
        for A, B in zip(rows, rows[3:]):
            for a in A:
                for b_ in B:
                    s0, s1 = (b_[0] - a[0]) / (3 * st), (b_[1] - a[1]) / (3 * st)
                    if abs(s0 - s1) < 0.12 and -0.5 < s0 < 1.6: obs.append(((s0 + s1) / 2, min(a[1] - a[0], b_[1] - b_[0])))
    if len(obs) < 10: return 0.0
    wide = quantile([w for _, w in obs], 0.7)
    s = quantile([v for v, w in obs if w >= 0.6 * wide], 0.5)
    return 0.0 if abs(s) < 0.05 else s


class Meter:
    def __init__(self, data):
        self.data = data; self.f = f = TTFont(io.BytesIO(data)); self.cmap = f.getBestCmap() or {}
        self.upm = f["head"].unitsPerEm; self.hmtx = f["hmtx"]; self.order = f.getGlyphOrder(); self.sh = Shapes(f)
        self.slant = measure_slant(self.sh, self.cmap, self.upm) if ord("u") in self.cmap else 0.0
        self.font = hb.Font(hb.Face(data)); self.side = {}; self.wc = {}; self.pushc = {}; self.apex = {}
        self.gdef = f["GDEF"].table.GlyphClassDef.classDefs if "GDEF" in f and f["GDEF"].table.GlyphClassDef else {}
        adv = {self.hmtx[self.cmap[c]][0] for c in map(ord, "ainomwMW.") if c in self.cmap}
        self.mono = bool(f["post"].isFixedPitch) or len(adv) == 1
        x = self.cmap.get(ord("x")); b = x and self.sh.box(x); self.xh = b[3] if b else 0.48 * self.upm
        self.pitch = self.pixel_pitch()

    def pixel_pitch(self):
        """Side of the pixel of a pixel face (every coordinate of its letters is a multiple of it), else 0."""
        g = 0
        for c in "aenoxHO":
            n = self.cmap.get(ord(c))
            if not n: continue
            for q in self.sh.polys(n):
                for x, y in q:
                    if x != int(x) or y != int(y): return 0
                    g = gcd(g, gcd(int(x), int(y)))
        return g if g >= self.upm / 64.0 else 0

    def ruled(self):
        """A face that draws writing rules with every glyph (school hands with guide lines): the ordinary n and the
        raised n both carry at least two of them.  One flat bar alone is a hyphen or a macron, not a rule."""
        gl = [self.cmap[c] for c in (ord("n"), ord(SUP_N)) if c in self.cmap]
        for g in gl: self.sh.polys(g)
        return len(gl) == 2 and all(self.sh.rules.get(g, 0) >= 2 for g in gl)

    def shape(self, text):
        b = hb.Buffer(); b.add_str(text); b.guess_segment_properties(); hb.shape(self.font, b, {})
        out = []; x = 0
        for i, p in zip(b.glyph_infos, b.glyph_positions):
            out.append((self.order[i.codepoint], x + p.x_offset, p.y_offset, p.x_advance, i.cluster, p.x_offset)); x += p.x_advance
        return out

    def pointed(self, base):
        """The letter narrows to a point at the top like a capital A: a small capital drawn for the letter a.  Both
        sides lean in (each by more than 0.15 of the width between 15 % and 80 % of the height) and the ink at 80 %
        spans at most 0.6 of what it spans at 15 %."""
        if base not in self.apex:
            b = self.sh.box(base); ok = False
            if b and b[3] > 0 and b[2] > b[0]:
                lo, hi = self.sh.runs(base, 0.15 * b[3]), self.sh.runs(base, 0.80 * b[3]); w = b[2] - b[0]; d = self.slant * 0.65 * b[3]
                if lo and hi:
                    l0, r0, l1, r1 = lo[0][0], lo[-1][1], hi[0][0] - d, hi[-1][1] - d
                    ok = (r0 - r1) > 0.15 * w and (l1 - l0) > 0.15 * w and (r1 - l1) <= 0.6 * (r0 - l0)
            self.apex[base] = ok
        return self.apex[base]

    def profile(self, g):
        """Left and right edge of the ink at six heights, set upright, as shares of the width of the glyph's box."""
        b = self.sh.box(g); out = []
        if not b or b[3] <= 0 or b[2] <= b[0]: return None
        for t in (0.1, 0.25, 0.4, 0.55, 0.7, 0.85):
            rr = self.sh.runs(g, t * b[3]); d = self.slant * t * b[3]
            if not rr: return None
            out += [(rr[0][0] - d - b[0]) / (b[2] - b[0]), (rr[-1][1] - d - b[0]) / (b[2] - b[0])]
        return out

    def small_cap_a(self, g):
        """The small letter a is drawn as a small capital A: pointed, and with the outline of the font's own capital A
        (edges at six heights differ by at most 0.07 of the width on average).  A two-storey a with a tail, or a
        slanted written a, can be 'pointed' by the first test alone; they are not capitals."""
        if ("sc", g) not in self.apex:
            ok = False
            if self.pointed(g) and ord("A") in self.cmap:
                pa, pA = self.profile(g), self.profile(self.cmap[ord("A")])
                ok = bool(pa and pA) and sum(abs(x - y) for x, y in zip(pa, pA)) / len(pa) <= 0.07
            self.apex[("sc", g)] = ok
        return self.apex[("sc", g)]

    def body_right(self, A, base):
        """Right side of the body of glyph A, set upright: where its ink ends in the upper half of the plain letter
        `base`.  For i the body ends at the x-height (the tittle is not its side).  For h the body is the arch: its
        right side is looked for from a quarter of the x-height upwards, because the arch may be much lower than the
        x-height and the ascender is not the side (the raised letter must not slide over the arch towards it).
        For capitals the side is where nearly all of the upper half ends, arms and serifs included: the raised
        letter is not drawn in under the arm of an E or between the serifs of an I."""
        if (A, base) not in self.side:
            sh = self.sh; top = sh.box(base); v = []; lo, q = 0.5, 0.75
            if top:
                u = self.cmap.get(ord("u")); h = top[3]
                if u and sh.box(u):
                    if base == self.cmap.get(ord("i")): h = min(top[3], sh.box(u)[3])
                    elif base == self.cmap.get(ord("h")): h, lo, q = min(top[3], sh.box(u)[3]), 0.25, 0.85
                if base in [self.cmap.get(ord(c)) for c in "AEIOUH"]: q = 0.95    # arms and serifs are the side
                for i in range(21):
                    y = h * (lo + (0.98 - lo) * i / 20); r = sh.runs(A, y)
                    if r: v.append(r[-1][1] - self.slant * y)
            self.side[(A, base)] = quantile(v, q) if len(v) > 5 else None
        return self.side[(A, base)]

    def stem_left(self, S):
        """Left side of the first stem of glyph S: middle value of its left edge between 25 % and 90 % of its height."""
        if S not in self.side:
            b = self.sh.box(S); v = []
            if b:
                for i in range(21):
                    y = b[1] + (b[3] - b[1]) * (0.25 + 0.65 * i / 20); r = self.sh.runs(S, y)
                    if r: v.append(r[0][0] - self.slant * y)
            self.side[S] = quantile(v, 0.5) if len(v) > 5 else None
        return self.side[S]

    def white(self, parts, S, aim):
        """(shortest distance between the ink of `parts` and the ink of S, how far S can move left before it is `aim`)."""
        key = (tuple((g[0], round(g[1] - S[1]), round(g[2] - S[2])) for g in parts), S[0], round(aim))
        if key in self.wc: return self.wc[key]
        R = [p for c in self.sh.points(S[0]) for p in c]
        L = [(x + g[1] - S[1], y + g[2] - S[2]) for g in parts for c in self.sh.points(g[0]) for x, y in c]
        if not R or not L: return None
        ys = [y for _, y in R]; xs = [x for x, _ in R]; reach = (MAXMOVE + 0.02) * self.upm + aim; y0, y1, x0 = min(ys) - reach, max(ys) + reach, min(xs) - reach      # all that S could come within `aim` of
        Lw = [p for p in L if y0 <= p[1] <= y1 and p[0] >= x0] or L
        # Every pair of points is weighed, but a pair that cannot change the result is not computed: the points of S
        # lie in rows one sampling step high, each with its left edge, and the points of the letter are taken from
        # the right, so that whole rows, and in the end the rest of the letter, are known to lie too far off.
        hr = max(self.upm / 100.0, 1.0); rows = {}
        for xr, yr in R: rows.setdefault(int(yr // hr), []).append((xr, yr))
        rows = {k: (min(x for x, _ in v), v) for k, v in rows.items()}; k0, k1 = min(rows), max(rows); rx0 = min(xs)
        Lw = sorted(Lw, key=lambda p: -p[0])
        best = 1e18; move = 9.0 * self.upm; a2 = aim * aim
        xl, yl = Lw[0]
        for xr, yr in R:
            dy = yr - yl; dx = xr - xl; d2 = dx * dx + dy * dy
            if d2 < best: best = d2
        for xl, yl in Lw:
            b = sqrt(best) * (1 + 1e-12) + 1e-9
            if rx0 - xl > b: break
            for k in range(max(k0, int((yl - b) // hr)), min(k1, int((yl + b) // hr)) + 1):
                row = rows.get(k)
                if row is None or row[0] - xl > b: continue
                for xr, yr in row[1]:
                    dy = yr - yl; dx = xr - xl; d2 = dx * dx + dy * dy
                    if d2 < best: best = d2
        for xl, yl in Lw:
            if rx0 - xl - aim - 1e-9 >= move: break
            for k in range(max(k0, int((yl - aim) // hr)), min(k1, int((yl + aim) // hr)) + 1):
                row = rows.get(k)
                if row is None or row[0] - xl - aim - 1e-9 >= move: continue
                for xr, yr in row[1]:
                    dy = yr - yl
                    if -aim < dy < aim:
                        m = (xr - xl) - sqrt(a2 - dy * dy)
                        if m < move: move = m
        self.wc[key] = (sqrt(best), move)
        return self.wc[key]

    def push(self, parts, S, clear):
        """How far S must move right until none of its ink is nearer than `clear` to the ink of `parts`."""
        key = (tuple((g[0], round(g[1] - S[1]), round(g[2] - S[2])) for g in parts), S[0], round(clear))
        if key in self.pushc: return self.pushc[key]
        R = [p for c in self.sh.points(S[0]) for p in c]; need = 0.0; c2 = clear * clear
        if not R: return 0.0
        ys = [y for _, y in R]; y0, y1 = min(ys) - clear, max(ys) + clear; x0 = min(x for x, _ in R) - clear
        rows = {}                                    # the points of S in rows as high as `clear`: only neighbours can meet
        for xr, yr in R: rows.setdefault(int(yr // clear), []).append((xr, yr))
        for g in parts:
            ox, oy = g[1] - S[1], g[2] - S[2]
            for c in self.sh.points(g[0]):
                for x, y in c:
                    xl, yl = x + ox, y + oy
                    if xl <= x0 or yl < y0 or yl > y1: continue       # left of all of S by more than `clear`: no part
                    k = int(yl // clear)
                    for kk in (k - 1, k, k + 1):
                        for xr, yr in rows.get(kk, ()):
                            dy = yr - yl
                            if -clear < dy < clear:
                                m = sqrt(c2 - dy * dy) - (xr - xl)
                                if m > need: need = m
        self.pushc[key] = need
        return need

    def reach_right(self, parts, S):
        """Right edge of the boxes of `parts` minus the left edge of S: under -(MAXMOVE + CLEAR) em nothing can meet."""
        b = self.sh.box(S[0]); m = None
        for g in parts:
            bb = self.sh.box(g[0])
            if bb: m = max(m, g[1] + bb[2]) if m is not None else g[1] + bb[2]
        return None if m is None or not b else m - (S[1] + b[0])

    def split(self, r, n):
        """(letters before, vowel glyph, [its marks], follower) of the shaped text whose last character has index n."""
        k = next((i for i, g in enumerate(r) if g[4] >= n), None)
        if not k or k != len(r) - 1: return None
        j = k - 1
        while j > 0 and (self.hmtx[r[j][0]][0] == 0 or self.gdef.get(r[j][0]) == 3): j -= 1
        return r[:j], r[j], r[j + 1:k], r[k]

    def survey(self):
        """Per group {ordinary, aim, rows: [{text, letter, first, sup, white, excess, move, ...}]}; lengths in font units."""
        cm = self.cmap; u = self.upm; out = {}
        pres = [""] + [c for c in BEFORE + BEFORE.upper() + "aeiouAEIOU" if ord(c) in cm]
        for case, vowels, sup, ref in GROUPS:
            if ord(sup) not in cm or ord(ref) not in cm: continue
            ords = []
            for V in vowels:
                if ord(V) not in cm: continue
                s = self.split(self.shape(V + ref), 1)
                if s:
                    w = self.white([s[1]] + list(s[2]), s[3], 1.0)
                    if w is not None: ords.append(w[0])
            if not ords: continue
            ordinary = quantile(ords, 0.5); aim = max(ordinary, AIM_XH * self.xh); rows = {}; bytext = {}; lowuses = []
            for V in vowels + AFTER_H[case]:
                if ord(V) not in cm: continue
                base = cm[ord(V)]; sp = self.shape(V); plain = sp[0][0] if len(sp) == 1 else base      # the glyph the plain letter is set with (a small capital put in by a feature)
                # o͘, and the letters with two dots below of the other sets (o̤, ṳ): the build gave their forms with a
                # tone their own glyphs, and nothing kept the raised letter off the tone mark there
                for low in ("", "\u0358", "\u0324") if V in "oO" else ("", "\u0324") if V in "uU" else ("",):
                    for tone in TONES if V in vowels else [""]:
                        for core in sorted({V + low + tone, ud.normalize("NFC", V + tone) + low} | ({ud.normalize("NFC", V + low + tone)} if low == "\u0324" else set())):
                            if any(ord(c) not in cm for c in core) and any(ord(c) not in cm for c in ud.normalize("NFC", core)): continue
                            for pre in pres:
                                if pre.islower() and V.isupper(): continue                      # no capital after a small letter
                                if V in "hH" and pre and pre not in "aeiouAEIOU": continue      # h before the raised letter closes a syllable
                                if V not in "hH" and pre in "aeiouAEIOU" and pre.lower() not in BEFORE_VOWEL[V.lower()]: continue
                                s = self.split(self.shape(pre + core + sup), len(pre + core))
                                if not s: continue
                                before, A, marks, S = s
                                if any(g[0] == self.order[0] for g in (A, S)): continue
                                seq = [g[0] for g in [A] + list(marks)]; fi = max((i for i, g in enumerate(seq) if self.gdef.get(g) != 3), default=0)
                                first, between = seq[fi], seq[fi + 1:]
                                key = (A[0], tuple((m[0], round(m[1] - A[1]), round(m[2] - A[2])) for m in marks), S[0], round(S[1] - A[1]), round(S[2] - A[2]))
                                if key not in rows:
                                    w = self.white([A] + list(marks), S, aim)
                                    Ra, Ls = self.body_right(A[0], base), self.stem_left(S[0])
                                    if w is None or Ra is None or Ls is None: continue
                                    w, mv = w
                                    body = (S[1] + Ls - self.slant * S[2]) - (A[1] + Ra - self.slant * A[2])
                                    rows[key] = {"text": pre + core + sup, "letter": A[0], "first": first, "sup": S[0], "marks": [m[0] for m in marks], "between": between, "white": w, "diagonal": V == "A" or (V == "a" and self.small_cap_a(plain)), "arm_touch": {}, "vowel": V + low, "low": low == "\u0324", "twin": None, "_c": [A] + list(marks), "_S": S,
                                                 "excess": w - aim, "to_aim": mv, "body": body, "arm": 1e18, "kern": S[1] - A[1] - self.hmtx[A[0]][0],
                                                 # a mark after `first` that no rule places (offsets 0, 0) hangs on the advance of
                                                 # the glyph before it: kerning that glyph would carry the mark off its letter
                                                 "rel": key[1], "loose": any(g[5] == 0 and g[2] == 0 for g in ([A] + list(marks))[fi + 1:]),
                                                 "push": self.push([A] + list(marks), S, CLEAR * u) if w < TOUCH * u else 0.0}
                                if key in rows:
                                    bytext[(pre, ud.normalize("NFD", core))] = key
                                    if low == "\u0324" and before and self.gdef.get(before[-1][0]) != 3 and self.hmtx[before[-1][0]][0] > 0:
                                        lowuses.append((pre, ud.normalize("NFD", core), before[-1][0]))
                                if key in rows and "after" not in rows[key]:
                                    # what follows the raised letter moves with it: it must stay clear of the vowel too
                                    # (a hyphen tucked under the raised letter, beside the vowel's exit stroke)
                                    rows[key]["after"] = 1e18; n0 = len(pre + core)
                                    for X in FOLLOW:
                                        if ord(X) not in cm: continue
                                        r2 = self.shape(pre + core + sup + X); xs = [g for g in r2 if g[4] > n0]; s2 = [g for g in r2 if g[4] == n0]
                                        if not xs or not s2 or s2[0][0] != S[0]: continue
                                        k2 = next(i for i, g in enumerate(r2) if g[4] == n0); j2 = k2 - 1
                                        while j2 > 0 and (self.hmtx[r2[j2][0]][0] == 0 or self.gdef.get(r2[j2][0]) == 3): j2 -= 1
                                        w2 = self.white(list(r2[j2:k2]), xs[0], CLEAR * u)
                                        if w2 is not None and w2[1] < rows[key]["after"]: rows[key]["after"] = w2[1]; rows[key]["after_text"] = pre + core + sup + X
                                if before and key in rows:      # the letter before the vowel: how far before S comes within CLEAR of it
                                    rr = self.reach_right(before[-2:], S)
                                    if rr is None or rr < -(MAXMOVE + CLEAR) * u: continue
                                    w = self.white(list(before[-2:]), S, CLEAR * u)
                                    if w is not None and w[1] < rows[key]["arm"]: rows[key]["arm"] = w[1]; rows[key]["arm_text"] = pre + core + sup
                                    # the letter straight before the vowel reaches the raised letter (the bar of T in Tiⁿ)
                                    last = before[-1]
                                    if self.gdef.get(last[0]) != 3 and self.hmtx[last[0]][0] > 0:
                                        w1 = self.white([last], S, CLEAR * u)
                                        if w1 is not None and w1[0] < TOUCH * u:
                                            need = self.push([last], S, CLEAR * u); at = rows[key]["arm_touch"]
                                            if need > at.get(last[0], (0,))[0]: at[last[0]] = (need, pre + core + sup, w1[0])
            # a form of o̤ or ṳ follows its plain form (the same letter, tone and letter before, without the dots below)
            for (pre, nfd), key in bytext.items():
                if "\u0324" in nfd and rows[key]["low"] and rows[key]["twin"] is None:
                    tw = rows.get(bytext.get((pre, nfd.replace("\u0324", ""))))
                    if tw is not None and not tw["low"]: rows[key]["twin"] = tw
            own = [r for r in rows.values() if not r["low"]]; nt = sum(r["white"] < TOUCH * u for r in own)
            # where the font's ordinary letters touch each other and most raised letters touch too (charted and
            # highlighted faces, letters with a shadow or fur), touching is the manner of the font, not a fault
            # every use of such a form after a letter, with the rows of the use and of the plain form after the same letter
            row = lambda pre, nfd: rows.get(bytext.get((pre, nfd)))
            uses = [(row(pre, nfd), row(pre, nfd.replace("\u0324", "")), prev) for pre, nfd, prev in lowuses]
            out[case] = {"lowuses": uses, "ordinary": ordinary, "aim": aim, "rows": list(rows.values()), "joined": bool(own) and ordinary < TOUCH * u and nt > 0.5 * len(own)}
        return out


def room(r, aim, u):
    """How far the pair can move left: to the aim, not past where an ordinary letter would start, clear of the letter before."""
    return min(r["to_aim"], r["body"] - aim, r["arm"], r.get("after", 1e18), MAXMOVE * u)


def pair(r):
    """What one kerning value serves: the glyph before the raised letter, the raised letter, the mark glyphs between."""
    return (r["first"], r["sup"], tuple(r["between"]))


def reach(m, sv, skip=()):
    """{pair: how far it really can move left; negative: how far it must move right}.  One value serves every use
    of a pair (after T, after V, alone ...), so a move left is the smallest that any use allows: a pair that a letter
    before it blocks in one use does not move in any.  Whole pixels in pixel faces.  0 where more than two marks
    stand between (neither rule reaches those).  Capital A moves no further than the other capitals of its group.
    A pair that touches (white under TOUCH) in any use moves right instead, by the most that any use needs to
    stand CLEAR; if that is more than MAXRIGHT it stays (see summary: "touch").  Not in a group where touching is
    the manner of the font ("joined"), and not in a face with writing rules, where the move would break the rules.  A pair with a loose mark between (see survey) and the pairs in `skip`
    do not move at all."""
    u = m.upm; can = {}; right = {}; held = set(skip)
    for g in sv.values():
        for r in g["rows"]:
            if r["twin"] is not None:                 # a form of o̤ or ṳ: follows its plain form, see below
                if r["loose"]: held.add(pair(r))
                continue
            mv = max(0, int(room(r, g["aim"], u))) if r["excess"] > 0 and len(r["between"]) <= 2 else 0
            if m.pitch: mv = mv // m.pitch * m.pitch
            can[pair(r)] = min(can.get(pair(r), 10 ** 9), mv)
            if r["loose"]: held.add(pair(r))
            if r["push"] > 0 and len(r["between"]) <= 2 and not g["joined"] and not m.ruled():
                pv = int(r["push"]) + 1
                if m.pitch: pv = -(-pv // m.pitch) * m.pitch
                right[pair(r)] = max(right.get(pair(r), 0), pv)
    # capital A: no further than the other capitals of its group move.  The white under its diagonal belongs to the
    # letter (the designers' own raised letters leave it too); moved up to the aim, the raised letter would be
    # drawn into the letter, above its foot, and stand nearer than after E, I, O, U.
    for g in sv.values():
        top = {}
        for r in g["rows"]:
            if not r["diagonal"] and not r["low"]: top[r["sup"]] = max(top.get(r["sup"], 0), can[pair(r)])
        for r in g["rows"]:
            if r["diagonal"]: can[pair(r)] = min(can[pair(r)], top.get(r["sup"], 0))
    for k, pv in right.items(): can[k] = -pv if pv <= MAXRIGHT * u else 0
    for k in held:                      # a loose mark between, or a pair the check after the fit found carrying a mark
        if k in can: can[k] = 0
    # The forms of o̤ and ṳ follow their plain forms: the raised letter stands after ó̤ as it stands after ó once the
    # plan is applied (the same white), whichever way that is from where the build left it.  Their own glyphs got
    # no kerning from the build, so the raised letter stood at another distance after them than after o and u.
    minv = max(MINMOVE * u, 1); applied = {k for k, v in can.items() if v < 0}
    for g in sv.values():
        if any(far(r, g["aim"], u, can) for r in g["rows"] if not r["low"]):
            applied |= {pair(r) for r in g["rows"] if not r["low"] and can[pair(r)] >= minv}
    fl = {}; fr = {}; minf = max(0.008 * u, 1)      # following is exact: smaller steps than MINMOVE are meant
    for g in sv.values():
        for r in g["rows"]:
            tw = r["twin"]
            if tw is None: continue
            k = pair(r); tk = pair(tw); tmv = can.get(tk, 0) if tk in applied else 0
            fl.setdefault(k, 10 ** 9); fo = follow(m, r, tw, -tmv, g["aim"])
            if fo is None: fl[k] = 0; continue
            mv, wtw = fo; r["twin_white"] = wtw; r["twin_gap"] = mv          # how much further off than its plain form
            if len(r["between"]) > 2: mv = 0
            if mv >= 0:
                # no limit from the letter before or from what follows: the plain form stands there, with the same
                # letters around it (a letter before that reaches the raised letter then is handled in plan())
                lv = max(0, int(round(min(mv, 2 * MAXMOVE * u))))
                if m.pitch: lv = lv // m.pitch * m.pitch
                fl[k] = min(fl[k], lv)
            else:
                fl[k] = 0
                if wtw >= TOUCH * u and not g["joined"] and not m.ruled() and (-mv >= minf or r["white"] < TOUCH * u):
                    pv = int(round(-mv))            # to the same white as the plain form, not one unit past it
                    if m.pitch: pv = -(-max(pv - 1, 1) // m.pitch) * m.pitch
                    fr[k] = max(fr.get(k, 0), pv)
    for k, lv in fl.items(): can[k] = lv if lv >= minf else 0
    # no MAXRIGHT here: the plain form already stands that far (by the build's own kerning after an ornate capital)
    for k, pv in fr.items(): can[k] = -pv if pv <= 2 * MAXRIGHT * u else 0
    for k in held:
        if k in fl: can[k] = 0
    return can


def follow(m, r, tw, shift, aim):
    """(move left, white of the plain form) so that the raised letter of r (a form of o̤ or ṳ) stands as it stands in
    tw (its plain form) once tw's raised letter is shifted by `shift` (right > 0): at the same place over the
    letter (the glyph with two dots is the plain glyph plus the dots; a raised letter tucked in over an exit stroke
    is followed there).  Where the build set the tone mark of the dotted glyph further right than the designer's
    own accented letter has it, the raised letter would stand nearer to the mark at that place than it does in the
    plain form: there it is moved back to the right until it has the plain form's white (or the group's `aim`, if
    the plain form has more than that: no more is asked than of a POJ pair).  A plain form that
    touches and stays is not followed onto the letter: its form with dots keeps CLEAR.  None where nothing can be
    measured."""
    u = m.upm; A, S = r["_c"][0], r["_S"]; At, St = tw["_c"][0], tw["_S"]
    wt = m.white(tw["_c"], (St[0], St[1] + shift) + tuple(St[2:]), 1.0)
    if wt is None: return None
    # by place only where both stand on the same letter: the same advance (not the plain form set as a ligature
    # with the letter before, "h_o", whose origin is another letter's)
    if wt[0] >= TOUCH * u and abs((S[2] - A[2]) - (St[2] - At[2])) < 1 and abs(m.hmtx[A[0]][0] - m.hmtx[At[0]][0]) <= 1:
        mv = (S[1] - A[1]) - (St[1] + shift - At[1])
        need = min(wt[0], max(aim, CLEAR * u)); wl = m.white(r["_c"], (S[0], S[1] - mv) + tuple(S[2:]), need)
        if wl is not None: return (mv if wl[0] >= need - 0.012 * u else mv + min(wl[1], 0)), wt[0]
    res = m.white(r["_c"], S, wt[0] if wt[0] >= TOUCH * u else CLEAR * u)
    return None if res is None else (res[1], wt[0])


def far(r, aim, u, can=None):
    """A pair that stands too far: more than LIMIT over the aim, with room to come nearer (`can`: see reach(); without
    it the room of this use alone).  Capital A alone does not count - under its diagonal every raised letter leaves
    white, in the designers' own fonts too; it is fitted when the other capitals are."""
    if r.get("twin") is not None:       # a form of o̤ or ṳ: too far when it stands more than LIMIT further off than its plain form
        return can is not None and r.get("twin_gap", 0) > LIMIT * u and can[pair(r)] >= max(MINMOVE * u, 1)
    return r["excess"] > LIMIT * u and not r["diagonal"] and (room(r, aim, u) if can is None else can[pair(r)]) >= max(MINMOVE * u, 1)


def plan(m, sv, skip=()):
    """{"bare": {(glyph, raised glyph): move}, "marked": {(glyph, raised glyph, (marks)): move},
    "ctx": {(glyph before, glyph, raised glyph, (marks)): move right}}
    bare: the raised letter straight after the glyph.  marked: one or two mark glyphs stand between them (fonts that
    set their tone marks, or the dot of o͘, as separate glyphs).  A positive value moves the raised letter left (in
    a group that has a far pair); a negative one moves a touching pair right, in any group."""
    u = m.upm; bare = {}; marked = {}; ctx = {}; fam = {}; other = set(); can = reach(m, sv, skip)
    for case, g in sv.items():
        # the letters with two dots below (o̤, ṳ) do not decide for the others: a far ṳⁿ alone moves no POJ pair
        go = any(far(r, g["aim"], u, can) for r in g["rows"] if not r["low"])
        go_low = go or any(far(r, g["aim"], u, can) for r in g["rows"] if r["low"])
        for r in g["rows"]:
            k = pair(r); v = can[k]; r["move"] = v
            if r["twin"] is not None:
                if v == 0: continue                  # follows its plain form; reach() has decided
            elif not (v < 0 or ((go_low if r["low"] else go) and v >= max(MINMOVE * u, 1))): continue
            if k[2]: marked[(k[0], k[1], k[2])] = v
            else: bare[(k[0], k[1])] = v
            if r["low"]: other.add(k if k[2] else k[:2])
    # after: the letter before the vowel touches the raised letter.  The pair itself cannot serve (its value holds
    # after every letter), so the move is bound to that letter: letter before, glyph, marks, raised letter.
    if not m.ruled():
        for case, g in sv.items():
            if g["joined"]: continue
            for r in g["rows"]:
                k = pair(r)
                if r["loose"] or k in skip or len(r["between"]) > 2 or r["twin"] is not None: continue
                moved = bare.get((k[0], k[1]), 0) if not k[2] else marked.get(k, 0)        # what the pair does anyway (left > 0)
                for prev, (need, text, w) in r["arm_touch"].items():
                    pv = int(need + moved) + 1
                    if m.pitch: pv = -(-pv // m.pitch) * m.pitch
                    if pv > 0:
                        ctx[(prev,) + k] = max(ctx.get((prev,) + k, 0), pv); fam[(prev,) + k] = r["vowel"]
                        if r["low"]: other.add((prev,) + k)
    # a letter whose stroke reaches so far that some raised letter would have to stand more than MAXAFTER away from
    # its own vowel (the hairline of an ornate T or K sweeping over the whole syllable) is left as drawn before that
    # vowel, in all its tones alike: the hole beside the vowel would be the greater fault.  The other vowels after
    # the same letter are judged by themselves (T before i may stay while T before a moves).
    long = {}
    for k, v in ctx.items():
        if v > MAXAFTER * u: long[(k[0], fam[k])] = max(long.get((k[0], fam[k]), 0), v)
    ctx = {k: v for k, v in ctx.items() if (k[0], fam[k]) not in long}
    # A form of o̤ or ṳ after a letter stands as its plain form stands after that letter once everything is applied
    # (the same white): the build's own rule for the plain letters (T, o, raised n) did not hold its glyphs with two
    # dots below, and the moves planned above are for the plain forms.  So "To̤ⁿ" stands as "Toⁿ" stands, also where
    # that is left as drawn.  Only a shift to the right can be bound to the letter before.
    if not m.ruled():
        mvof = lambda k: bare.get((k[0], k[1]), 0) if not k[2] else marked.get(k, 0)         # what a pair does anyway (left > 0)
        for case, g in sv.items():
            if g["joined"]: continue
            for rl, rt, prev in g["lowuses"]:
                if rl is None or rt is None or rl["twin"] is None or rt["low"]: continue
                k = pair(rl); tk = pair(rt)
                if rl["loose"] or k in skip or len(rl["between"]) > 2: continue
                fo = follow(m, rl, rt, ctx.get((prev,) + tk, 0) - mvof(tk), g["aim"])
                if fo is None: continue
                pv = int(round(mvof(k) - fo[0]))
                if m.pitch and pv > 0: pv = -(-max(pv - 1, 1) // m.pitch) * m.pitch
                # where the letter before still reaches the raised letter then (the font kerns that letter against
                # the glyph with two dots otherwise than against the plain one), the move is what the measure asks
                at = rl["arm_touch"].get(prev)
                if at is not None:
                    gv = int(at[0] + mvof(k)) + 1
                    if pv < gv <= MAXAFTER * u: pv = gv
                if m.pitch: pv = -(-pv // m.pitch) * m.pitch
                if pv >= max(0.008 * u, 1) or (at is not None and pv >= 1): ctx[(prev,) + k] = max(ctx.get((prev,) + k, 0), pv); other.add((prev,) + k)
    return {"bare": bare, "marked": marked, "ctx": ctx, "long": long, "other": {k for k in other if k in bare or k in marked or k in ctx}}


def add_kern(f, pl):
    """bare pairs: one PairPos lookup.  marked: letter + its one or two marks + raised letter gives the letter a
    shorter advance (one contextual lookup, a rule per mark sequence, each calling a single-adjustment lookup with
    the values of its letters).  Both under `kern` of every language system."""
    from fontTools.otlLib.builder import buildPairPosGlyphs, buildSinglePos, buildCoverage, buildValue, buildLookup
    from fontTools.ttLib.tables import otTables as ot
    gmap = f.getReverseGlyphMap(); gpos = f["GPOS"].table; LL = gpos.LookupList.Lookup; new = []
    if pl["bare"]:
        LL.append(buildLookup(buildPairPosGlyphs({k: (buildValue({"XAdvance": -v}), None) for k, v in pl["bare"].items()}, gmap))); new.append(len(LL) - 1)
    groups = {}
    for (a, S, T), v in pl["marked"].items(): groups.setdefault((S, T), {})[a] = v
    subs = []
    for (S, T), vals in sorted(groups.items(), key=lambda kv: (gmap[kv[0][0]], [gmap[t] for t in kv[0][1]])):
        LL.append(buildLookup(buildSinglePos({a: buildValue({"XAdvance": -v}) for a, v in vals.items()}, gmap))); single = len(LL) - 1
        st = ot.ChainContextPos(); st.Format = 3; st.BacktrackGlyphCount = 0; st.BacktrackCoverage = []
        st.InputGlyphCount = 1; st.InputCoverage = [buildCoverage(set(vals), gmap)]
        st.LookAheadCoverage = [buildCoverage({t}, gmap) for t in T] + [buildCoverage({S}, gmap)]; st.LookAheadGlyphCount = len(T) + 1
        rec = ot.PosLookupRecord(); rec.SequenceIndex = 0; rec.LookupListIndex = single; st.PosLookupRecord = [rec]; st.PosCount = 1
        subs.append(st)
    if subs: LL.append(buildLookup(subs)); new.append(len(LL) - 1)
    groups = {}; subs = []
    for (prev, a, S, T), v in pl.get("ctx", {}).items(): groups.setdefault((prev, S, T), {})[a] = v
    for (prev, S, T), vals in sorted(groups.items(), key=lambda kv: (gmap[kv[0][0]], gmap[kv[0][1]], [gmap[t] for t in kv[0][2]])):
        LL.append(buildLookup(buildSinglePos({a: buildValue({"XAdvance": v}) for a, v in vals.items()}, gmap))); single = len(LL) - 1
        st = ot.ChainContextPos(); st.Format = 3; st.BacktrackGlyphCount = 1; st.BacktrackCoverage = [buildCoverage({prev}, gmap)]
        st.InputGlyphCount = 1; st.InputCoverage = [buildCoverage(set(vals), gmap)]
        st.LookAheadCoverage = [buildCoverage({t}, gmap) for t in T] + [buildCoverage({S}, gmap)]; st.LookAheadGlyphCount = len(T) + 1
        rec = ot.PosLookupRecord(); rec.SequenceIndex = 0; rec.LookupListIndex = single; st.PosLookupRecord = [rec]; st.PosCount = 1
        subs.append(st)
    if subs: LL.append(buildLookup(subs)); new.append(len(LL) - 1)
    gpos.LookupList.LookupCount = len(LL)
    if not new: return
    fl = gpos.FeatureList; seen = set()
    for fr in fl.FeatureRecord:
        if fr.FeatureTag != "kern" or id(fr.Feature) in seen: continue
        seen.add(id(fr.Feature)); fr.Feature.LookupListIndex = list(fr.Feature.LookupListIndex) + new; fr.Feature.LookupCount = len(fr.Feature.LookupListIndex)
    # language systems without `kern` get one that holds the new lookups only
    need = [ls for sr in gpos.ScriptList.ScriptRecord for ls in [sr.Script.DefaultLangSys] + [r.LangSys for r in sr.Script.LangSysRecord]
            if ls is not None and not any(fl.FeatureRecord[i].FeatureTag == "kern" for i in ls.FeatureIndex)]
    if need:
        rec = ot.FeatureRecord(); rec.FeatureTag = "kern"; rec.Feature = ot.Feature(); rec.Feature.FeatureParams = None
        rec.Feature.LookupListIndex = list(new); rec.Feature.LookupCount = len(new)
        pos = next((i for i, r in enumerate(fl.FeatureRecord) if r.FeatureTag > "kern"), len(fl.FeatureRecord))
        fl.FeatureRecord.insert(pos, rec); fl.FeatureCount = len(fl.FeatureRecord)
        for sr in gpos.ScriptList.ScriptRecord:
            for ls in [sr.Script.DefaultLangSys] + [r.LangSys for r in sr.Script.LangSysRecord]:
                if ls is None: continue
                ls.FeatureIndex = [i + 1 if i >= pos else i for i in ls.FeatureIndex]
                if getattr(ls, "ReqFeatureIndex", 0xFFFF) != 0xFFFF and ls.ReqFeatureIndex >= pos: ls.ReqFeatureIndex += 1
        if getattr(gpos, "FeatureVariations", None):
            for fvr in gpos.FeatureVariations.FeatureVariationRecord:
                for sub in fvr.FeatureTableSubstitution.SubstitutionRecord:
                    if sub.FeatureIndex >= pos: sub.FeatureIndex += 1
        for ls in need:
            ls.FeatureIndex = sorted(ls.FeatureIndex + [pos]); ls.FeatureCount = len(ls.FeatureIndex)


def summary(m, sv, skip=()):
    u = float(m.upm); out = {"mono": m.mono, "pixel": m.pitch, "ruled": m.ruled(), "groups": {}, "far": [], "touch": [], "loose": []}; can = reach(m, sv, skip)
    for case, g in sv.items():
        ex = [r["excess"] / u for r in g["rows"]]
        out["groups"][case] = {"ordinary": round(g["ordinary"] / u, 3), "aim": round(g["aim"] / u, 3), "pairs": len(ex),
                               "excess_mid": round(quantile(ex, 0.5), 3) if ex else None, "excess_max": round(max(ex), 3) if ex else None, "joined": g["joined"]}
        # third value: em over the aim; for a form of o̤ or ṳ, em further off than its plain form stands
        out["far"] += [[r["text"], case, round((r.get("twin_gap", 0) if r.get("twin") is not None else r["excess"]) / u, 3), round(r["white"] / u, 3)] for r in g["rows"] if far(r, g["aim"], m.upm, can)]
        if not g["joined"]:
            out["touch"] += [[r["text"], case, round(r["white"] / u, 3), round(r["push"] / u, 3)] for r in g["rows"] if r["white"] < TOUCH * u]
            out["touch"] += [[text, case, round(w / u, 3), round(need / u, 3)] for r in g["rows"] for need, text, w in r["arm_touch"].values()]
        out["loose"] += [[r["text"], case] for r in g["rows"] if r["loose"]]
    out["far"].sort(key=lambda t: -t[2]); out["touch"].sort(key=lambda t: (t[2], t[0])); out["loose"].sort()
    # how many of them are forms of the letters with two dots below (o̤, ṳ: the other sets, not POJ)
    out["far_other"] = sum("\u0324" in ud.normalize("NFD", t[0]) for t in out["far"]); out["touch_other"] = sum("\u0324" in ud.normalize("NFD", t[0]) for t in out["touch"])
    return out


def check(path):
    m = Meter(open(path, "rb").read()); return summary(m, m.survey())


def fill_low(data):
    """Ruled school hands (every glyph draws the writing lines across its advance): room before the raised letter is
    not made by kerning there, which would leave a hole in the lines, but by a filler glyph (guidefill.N) that a
    contextual substitution puts in after the letter and its tone mark.  Those rules name the letter and the tone mark
    only, so they do not fire when two dots below (U+0324) stand in between, and the raised letter then stands on
    o̤ / ṳ where it is clear of o / u.  Every such rule for a form of o or u gets its twins with U+0324 before and
    after the tone mark, with the same filler; rules without an action (exceptions) are twinned too, in the same order.
    -> (font data, number of rules added); (data, 0) when the face has no such rules or already has the twins."""
    from fontTools.ttLib.tables import otTables as ot
    f = TTFont(io.BytesIO(data)); order = f.getGlyphOrder()
    if "GSUB" not in f or "GDEF" not in f or not any(n.startswith("guidefill.") for n in order): return data, 0
    cmap = f.getBestCmap(); low = cmap.get(0x324); dot = cmap.get(0x358); sups = {cmap[c] for c in (0x207F, 0x1D3A) if c in cmap}
    if not low or not sups: return data, 0
    gd = f["GDEF"].table.GlyphClassDef.classDefs if f["GDEF"].table.GlyphClassDef else {}
    stems = {cmap[ord(c)] for c in "ouOU" if ord(c) in cmap}
    isou = lambda g: gd.get(g) != 3 and any(g == t or g.startswith(t + ".") for t in stems)
    g = f["GSUB"].table; LL = g.LookupList.Lookup
    sub = lambda st: st.ExtSubTable if st.LookupType == 7 else st
    fills = {}                  # lookup index -> {glyph: filler put in after it}
    for i, l in enumerate(LL):
        for st in l.SubTable:
            st = sub(st)
            if st.LookupType != 2: continue
            for k, v in st.mapping.items():
                if len(v) == 2 and v[0] == k and v[1].startswith("guidefill."): fills.setdefault(i, {})[k] = v[1]
    new = []; src = set()       # (backtrack nearest first, input, lookahead, action)
    for i, l in enumerate(LL):
        for st in l.SubTable:
            st = sub(st)
            if st.LookupType != 6 or getattr(st, "Format", 0) != 3 or st.InputGlyphCount != 1 or l.LookupFlag: continue
            I = list(st.InputCoverage[0].glyphs); B = [list(c.glyphs) for c in st.BacktrackCoverage]; A = [list(c.glyphs) for c in st.LookAheadCoverage]
            if len(A) != 1 or not set(A[0]) <= sups: continue
            if low in I or any(low in b for b in B): return data, 0          # the twins are there already
            if st.SubstCount == 0: act = ("none",)
            elif st.SubstCount == 1 and st.SubstLookupRecord[0].SequenceIndex == 0:
                li = st.SubstLookupRecord[0].LookupListIndex; names = {fills.get(li, {}).get(x) for x in I}
                if len(names) != 1 or None in names: continue
                act = ("fill", names.pop(), li)
            else: continue
            if not B:                                   # letter, raised letter
                L = [x for x in I if isou(x)]
                if L: new.append(([L], [low], A, act[:2])); src.add(i)
            elif len(B) == 1 and all(gd.get(x) == 3 for x in I) and dot not in I:
                L = [x for x in B[0] if isou(x)]
                if L:
                    new.append(([I, L], [low], A, act[:2]))                                    # letter, tone mark, two dots, raised letter
                    new.append(([[low], L], I, A, ("rec", act[2]) if act[0] == "fill" else act)); src.add(i)   # letter, two dots, tone mark, raised letter
    if not any(a[0] != "none" for *_, a in new): return data, 0
    gid = f.getReverseGlyphMap()
    def cov(gl):
        c = ot.Coverage(); c.glyphs = sorted(set(gl), key=gid.__getitem__); return c
    lowfill = {}
    for fn in sorted({a[1] for *_, a in new if a[0] == "fill"}, key=gid.__getitem__):
        ms = ot.MultipleSubst(); ms.mapping = {low: [low, fn]}
        lk = ot.Lookup(); lk.LookupType = 2; lk.LookupFlag = 0; lk.SubTable = [ms]; lk.SubTableCount = 1; LL.append(lk); lowfill[fn] = len(LL) - 1
    cst = []
    for back, inp, la, act in new:
        st = ot.ChainContextSubst(); st.Format = 3
        st.BacktrackCoverage = [cov(b) for b in back]; st.BacktrackGlyphCount = len(back)
        st.InputCoverage = [cov(inp)]; st.InputGlyphCount = 1
        st.LookAheadCoverage = [cov(a) for a in la]; st.LookAheadGlyphCount = len(la)
        if act[0] == "none": st.SubstLookupRecord = []; st.SubstCount = 0
        else:
            rec = ot.SubstLookupRecord(); rec.SequenceIndex = 0; rec.LookupListIndex = lowfill[act[1]] if act[0] == "fill" else act[1]
            st.SubstLookupRecord = [rec]; st.SubstCount = 1
        cst.append(st)
    lk = ot.Lookup(); lk.LookupType = 6; lk.LookupFlag = 0; lk.SubTable = cst; lk.SubTableCount = len(cst); LL.append(lk)
    g.LookupList.LookupCount = len(LL); li = len(LL) - 1; seen = set()
    for fr in g.FeatureList.FeatureRecord:          # the new rules run wherever the rules they follow run, after them
        ft = fr.Feature
        if id(ft) not in seen and set(ft.LookupListIndex) & src:
            seen.add(id(ft)); ft.LookupListIndex = list(ft.LookupListIndex) + [li]; ft.LookupCount = len(ft.LookupListIndex)
    if not seen: return data, 0
    buf = io.BytesIO(); f.save(buf); return buf.getvalue(), sum(1 for *_, a in new if a[0] != "none")


def fit(src, dst):
    data = open(src, "rb").read(); m = Meter(data); u = float(m.upm); log = {"sup_near": "nothing to do"}
    def stop(why=None):
        if why: log["why"] = why
        if os.path.abspath(dst) != os.path.abspath(src): open(dst, "wb").write(data)
        return log
    sv = m.survey(); before = summary(m, sv); log["far_before"] = len(before["far"]); log["far_top"] = before["far"][:12]; log["groups_before"] = before["groups"]
    log["touch_before"] = len(before["touch"]); log["touch_top"] = before["touch"][:12]; log["far_other"] = before["far_other"]; log["touch_other"] = before["touch_other"]; log["loose"] = len(before["loose"]); log["loose_top"] = before["loose"][:12]; log["ruled"] = before["ruled"]
    if m.mono: return stop("fixed pitch")
    if "GPOS" not in m.f or not m.f["GPOS"].table.LookupList: return stop("no GPOS")
    if "kern" in m.f and not any(fr.FeatureTag == "kern" for fr in (m.f["GPOS"].table.FeatureList.FeatureRecord if m.f["GPOS"].table.FeatureList else [])):
        return stop("only a legacy kern table: a GPOS kern feature would switch the font's own kerning off")
    was = {(c, r["text"]): r for c, g in sv.items() for r in g["rows"]}; skip = set(); carried = []
    # ruled faces: the filler rules of the build are extended to o̤ and ṳ first; the kerning is planned on that font
    data, nfill = fill_low(data)
    if nfill: m = Meter(data); sv = m.survey(); log["fill_low"] = nfill
    for attempt in range(4):
        if attempt: m = Meter(data); sv = m.survey()        # the font of the attempt before is spent
        pl = plan(m, sv, skip)
        if not pl["bare"] and not pl["marked"] and not pl["ctx"]:
            if carried: log["carried"] = carried[:12]
            if not nfill: return stop("the kerning would carry a mark off its letter" if carried else None)
            new = data; m2 = Meter(new); sv2 = m2.survey(); break          # only the filler rules were added
        add_kern(m.f, pl); mark_order.apply(m.f)        # Apple's engine attaches a mark at once: every kerning lookup has to come before
        buf = io.BytesIO(); m.f.save(buf); new = buf.getvalue()
        m2 = Meter(new); sv2 = m2.survey()
        # no mark may have moved against its letter: a mark that no rule places hangs on the advance that was changed
        drag = {}
        for c, g in sv2.items():
            for r in g["rows"]:
                o = was.get((c, r["text"]))
                if o is not None and abs(r["kern"] - o["kern"]) >= 1 and r["rel"] != o["rel"]: drag[pair(o)] = r["text"]
        if not drag: break
        skip |= set(drag); carried += sorted(drag.values())
    else:
        log["carried"] = carried[:12]
        if not nfill: return stop("the kerning would carry a mark off its letter")
        pl = {"bare": {}, "marked": {}, "ctx": {}, "long": pl["long"], "other": set()}; new = data; m2 = Meter(new); sv2 = m2.survey()
    open(dst, "wb").write(new); after = summary(m2, sv2, skip)
    # every use of a moved pair must have arrived where it was sent: not nearer than the aim, not on the letter
    near = []; moved = []
    for c, g in sv2.items():
        for r in g["rows"]:
            o = was.get((c, r["text"]))
            if o is None: continue
            if abs(r["kern"] - o["kern"]) >= 1: moved.append([r["text"], round((o["kern"] - r["kern"]) / u, 3), round(o["white"] / u, 3), round(r["white"] / u, 3)])
            if r["twin"] is not None:              # a form of o̤ or ṳ: not nearer than its plain form now stands (or than CLEAR)
                tw_w = r["twin"]["white"]; target = min(tw_w, max(g["aim"], CLEAR * u)) if tw_w >= TOUCH * u else CLEAR * u
                if abs(r["kern"] - o["kern"]) >= 1 and r["white"] < target - 0.012 * u:
                    near.append([r["text"], round(r["white"] / u, 3), "plain form", round(tw_w / u, 3)])
                continue
            if r["kern"] - o["kern"] <= -1 and (r["white"] < g["aim"] - 0.012 * u or r["body"] < g["aim"] - 0.012 * u): near.append([r["text"], round(r["white"] / u, 3), round(r["body"] / u, 3), round(g["aim"] / u, 3)])
            if r["kern"] - o["kern"] >= 1 and r["white"] < (CLEAR - 0.012) * u: near.append([r["text"], round(r["white"] / u, 3), "moved right", round(CLEAR, 3)])
    allv = list(pl["bare"].values()) + list(pl["marked"].values())
    pojv = [v for d in ("bare", "marked") for k, v in pl[d].items() if k not in pl["other"]]; pojc = [v for k, v in pl["ctx"].items() if k not in pl["other"]]
    log.update({"sup_near": "ok", "pairs": len(pl["bare"]), "with_marks": len(pl["marked"]), "max_move": round(max([v for v in allv if v > 0], default=0) / u, 3),
                "moved_left": sum(v > 0 for v in allv), "moved_right": sum(v < 0 for v in allv), "max_right": round(max([-v for v in allv if v < 0], default=0) / u, 3),
                "touch_after": len(after["touch"]), "still_touch": after["touch"][:10], "carried": carried[:12],
                "other_moves": len(pl["other"]), "other_only": all(k in pl["other"] for d in ("bare", "marked", "ctx") for k in pl[d]),
                # the same counts for the POJ forms alone (without the forms of o̤ and ṳ)
                "poj": {"left": sum(v > 0 for v in pojv), "right": sum(v < 0 for v in pojv), "max_left": round(max([v for v in pojv if v > 0], default=0) / u, 3),
                        "max_right": round(max([-v for v in pojv if v < 0], default=0) / u, 3), "after_letter": len(pojc), "max_after_letter": round(max(pojc, default=0) / u, 3),
                        "far_before": log["far_before"] - log["far_other"], "touch_before": log["touch_before"] - log["touch_other"],
                        "touch_after": len(after["touch"]) - after["touch_other"]},
                "after_letter": len(pl["ctx"]), "max_after_letter": round(max(pl["ctx"].values(), default=0) / u, 3),
                "moves_after_letter": {f"{b}|{a}|{'+'.join(t)}|{s_}": v for (b, a, s_, t), v in sorted(pl["ctx"].items())},
                "long_before": {f"{b} before {v_}": round(x / u, 3) for (b, v_), x in sorted(pl["long"].items())},
                "moves": {f"{a}|{s}": v for (a, s), v in sorted(pl["bare"].items())}, "moves_with_marks": {f"{a}|{'+'.join(t)}|{s}": v for (a, s, t), v in sorted(pl["marked"].items())},
                "groups_before": before["groups"], "groups_after": after["groups"], "far_after": len(after["far"]), "still_far": after["far"][:10],
                "uses_moved": len(moved), "sample": sorted(moved, key=lambda t: -t[1])[:8], "too_near": near[:10]})
    return log


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="White before the raised n / N (U+207F, U+1D3A): list the pairs that stand too far from their letter or "
                                             "touch it; with --out, move them by kerning. The module docstring has the rules.")
    ap.add_argument("font", help="built font (.ttf / .otf); it is only read")
    ap.add_argument("--out", metavar="DST", help="write the fitted font here and print the log as JSON")
    ap.add_argument("--json", action="store_true", help="print the measurements as JSON (without --out)")
    a = ap.parse_args()
    if a.out:
        print(json.dumps(fit(a.font, a.out), ensure_ascii=False))
    else:
        r = check(a.font)
        if a.json: print(json.dumps(r, ensure_ascii=False))
        else:
            print(os.path.basename(a.font) + (": fixed pitch" if r["mono"] else ":") + (f" pixel {r['pixel']}" if r["pixel"] else ""))
            for c, g in r["groups"].items(): print(f"  {c:8} ordinary white {g['ordinary']:.3f} em, aim {g['aim']:.3f}, {g['pairs']} pairs, excess middle {g['excess_mid']:+.3f} max {g['excess_max']:+.3f}")
            for t, c, e, w in r["far"][:40]: print(f"  {t}  white {w:.3f} em, {e:+.3f} " + ("further off than after the plain letter" if "\u0324" in ud.normalize("NFD", t) else "over the aim"))
            for t, c, w, p_ in r["touch"][:40]: print(f"  {t}  TOUCHES: white {w:.3f} em; clear after {p_:.3f} em to the right")
            for t, c in r["loose"][:40]: print(f"  {t}  a mark stands loose (no rule places it on its letter): this pair is not kerned")
