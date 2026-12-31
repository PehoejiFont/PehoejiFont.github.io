#!/usr/bin/env python3
"""Does every tone mark stand on its letter, where the font puts its own accents?

A mark that the font neither draws into the letter (composed glyph, ccmp) nor places by a rule (GPOS anchor) stays a glyph
of its own at the offset (0, 0).  It then hangs on the advance of the letter: beside a wide M, in the stem of a y, over the
next letter.  Coverage tests do not see it (the glyphs exist), nor does a comparison of NFC with NFD (both are wrong alike).

MEASURE   every tone mark on every letter that Taigi and Hakka Roman Orthography write a tone on
          (A E I O U M N Y a e i o u m n y, o with the dot, o and u with the two dots below), in every input order, in the
          default setting and in every letter feature of the font (small capitals, stylistic sets ...).
          Tone 9 is the breve in POJ and the double acute in KPL.  Tone 6 (caron) is optional: it is measured apart, after all
          others, and its faults are listed under "tone6" (advisory), so it changes no other result.
          The letter is found again in the composed glyph by its outline; what is left are the marks.  The lean of the face
          is taken from its own circumflex, macron and tone-8 bar and removed.
          expected place = place the font gives its marks on this letter + what is particular to this mark, both as middle
                           values over the marks that are drawn in or placed by a rule (additive model, small letters and
                           capitals apart), so a swash M or a pointed A brings its own middle along.
FAULTS    unplaced  no rule places the mark, and it stands beside its letter (under 60 % of it over the letter), more than
                    OFF from the expected place sideways or in height, or in the ink of the letter
          beside    a rule places the mark, but under 40 % of it is over the letter and it is more than FAR from its place
          into      a rule places the mark (or it is drawn in), but its middle is lower than the top of the letter and it
                    is more than DEEP below the expected height: it runs through the letter
          spaced    the mark stands right but its glyph keeps an advance of its own: a hole before the next letter
          joined    f and i are joined before i and its mark are put together (fi̍t in Hakka): the mark is left over behind the joined letters
          low       (advisory) between LOWISH and DEEP too low but not in the ink, such as a ring between the arms of a script Y
          uneven    the mark is well over its letter but higher or lower than the font puts it elsewhere, by UNEVEN or more: both against
                    the other marks on this letter and against the same mark on the other letters (a breve that floats on ŏ only).
                    "In height" is the smaller of the two, so a tall or a swash letter, which carries all its marks high, is no fault
          aside     in the same way sideways, by ASIDE or more; circumflex, macron, ring, tone-8 bar and breve are compared with each other
                    only, as they share one middle line (a tone-8 bar set on the middle of a swash, away from the other tones)
          ink       the mark stands in the ink of the letter, lower than the other marks of this letter, which keep clear of it
          shifted   with the dot of o͘ or the two dots below, the tone is not where it is on the plain letter (ring of o̊͘ above that of o̊)
          The scatter of the face itself is allowed for (three times its upper quartile), which keeps handwriting quiet.  A tone that
          moves left to make room for the dot, or up to clear it, is right, so is a ring that sinks into the top of A, U, M or Y, and so are tones that all move together
          when the two dots below are added.  On M and N, which have two arms, "aside" is advisory.  A smaller unevenness, from
          SLIGHT to UNEVEN, is listed under "slight" (advisory), and so is "floating": all marks of a letter stand FLOAT or more higher above
          its top than on the other letters.  With original= / --original (the designer's file) a mark that stands
          on a precomposed letter where the designer has it is never uneven, aside or in the ink.
          The dot of o͘ and the two dots below are tested in the same way against their letter.
          A mark no rule places, but which stands right all the same (fixed-pitch faces drawn for it), is only counted.
          Clusters that no orthography writes (breve and double acute on y and behind f, double acute on o̤ / ṳ, ring on o̤, ring or double
          acute on o͘, double acute or ring before a raised n, ffi̍) are listed apart ("unwritten") and are advisory.  unwritten() is the one
          list of them; the other tools ask it too.

    python3 mark_place.py FONT [--original DESIGNER_FONT] [--json]          exit status 0; import check() for the result
"""
import argparse
import collections
import io
import json
import sys
import unicodedata as ud
from pathlib import Path
from statistics import median

import uharfbuzz as hb
from fontTools.ttLib import TTFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from context_sweep import _row_spans, user_gsub_features  # noqa: E402

TONES = "\u0301\u0300\u0302\u0304\u030a\u030d\u0306\u030b\u030c"
CARON = "\u030c"  # tone 6, optional
EVEN = "\u0302\u0304\u030a\u030d\u0306\u030c"  # the marks that are the same left and right
LETTERS = "AEIOUMNYaeioumny"
DOT, LOW = "\u0358", "\u0324"
OFF, FAR, DEEP, INK = 0.07, 0.25, 0.20, 0.03   # em, em, em, share of the mark's ink on the letter
WIDE = 0.05                                    # em: advance a mark glyph may keep
UNEVEN, SLIGHT, ASIDE, SHIFT = 0.08, 0.06, 0.15, 0.12  # em: height, small height (advisory), sideways, sideways in upright faces / against the plain letter
FLOAT = 0.11                                   # em: all marks of a letter higher above it than elsewhere (advisory)
LOWISH = 0.10                                  # em: from here to DEEP a placed mark is listed under "low" (advisory)


def clusters():
    out = []
    for l in LETTERS:
        out += [l + t for t in TONES]
        if l in "Oo":
            out += [l + DOT] + [l + t + DOT for t in TONES]
        if l in "OoUu":
            out += [l + LOW] + [l + LOW + t for t in TONES]
    return out


def unwritten(n):
    """True for a cluster (or a word) with a combination that no orthography writes."""
    n = ud.normalize("NFD", n).lower()
    for i, c in enumerate(n):
        if ud.combining(c) or (i and n[i - 1] == c == "f"):
            continue
        j = i + 1
        while j < len(n) and ud.combining(n[j]):
            j += 1
        m, after = set(n[i + 1:j]), n[j:j + 1]
        if (c == "y" and m & set("\u0306\u030b\u030c") or "\u030b" in m and m & {LOW, DOT} or CARON in m and LOW in m or "\u030a" in m and (DOT in m or c == "o" and LOW in m)
                or m & set("\u030a\u030b") and after in ("\u207f", "\u1d3a")):
            return True
    return False


def orders(n):
    """{text: name of the input order} for an NFD cluster."""
    f = {ud.normalize("NFC", n): "NFC"}
    f.setdefault(n, "NFD")
    if len(n) == 3 and n[2] == DOT:
        f.setdefault(n[0] + DOT + n[1], "dot-first")
    if len(n) == 3 and n[1] == LOW:
        f.setdefault(n[0] + n[2] + LOW, "tone-first")
        f.setdefault(ud.normalize("NFC", n[0] + n[2]) + LOW, "tone-first (composed)")
    return f


def box(cs):
    X = [p[0] for c in cs for p in c]
    if not X:
        return None
    Y = [p[1] for c in cs for p in c]
    return min(X), min(Y), max(X), max(Y)


def midx(b):
    return (b[0] + b[2]) / 2


def midy(b):
    return (b[1] + b[3]) / 2


def _overlap(a, b):
    """Share of the ink `a` that lies on the ink `b` (row spans)."""
    on = tot = 0.0
    for r, A in a.items():
        for a0, a1 in A:
            tot += a1 - a0
            for b0, b1 in b.get(r, ()):
                on += max(0.0, min(a1, b1) - max(a0, b0))
    return on / tot if tot else 0.0


def _sig(c):
    x0, y0 = min(p[0] for p in c), min(p[1] for p in c)
    return sorted((round((x - x0) / 3), round((y - y0) / 3)) for x, y in c)


def _same(c, d, memo):
    """Equal outlines, wherever they stand.  memo: {id(outline): signature}, valid while the outlines live."""
    if len(c) != len(d):
        return False
    for x in (c, d):
        if id(x) not in memo:
            memo[id(x)] = _sig(x)
    return sum(abs(p[0] - q[0]) + abs(p[1] - q[1]) for p, q in zip(memo[id(c)], memo[id(d)])) <= len(c)


class Shaper:
    def __init__(self, data):
        if data[:4] in (b"wOF2", b"wOFF"):
            f = TTFont(io.BytesIO(data))
            f.flavor = None
            o = io.BytesIO()
            f.save(o)
            data = o.getvalue()
        self.tt = TTFont(io.BytesIO(data), lazy=True)
        self.font = hb.Font(hb.Face(data))
        self.upm = self.font.face.upem
        self._c, self._b, self._dots, self.cache = {}, {}, {}, {}
        self._sym = None
        fn = hb.DrawFuncs()

        def quad(a, b, x, y, P):
            x0, y0 = P[-1][-1]
            for i in range(1, 7):
                t = i / 6
                u = 1 - t
                P[-1].append((u * u * x0 + 2 * u * t * a + t * t * x, u * u * y0 + 2 * u * t * b + t * t * y))

        def cubic(a, b, c, d, x, y, P):
            x0, y0 = P[-1][-1]
            for i in range(1, 9):
                t = i / 8
                u = 1 - t
                P[-1].append((u ** 3 * x0 + 3 * u * u * t * a + 3 * u * t * t * c + t ** 3 * x,
                              u ** 3 * y0 + 3 * u * u * t * b + 3 * u * t * t * d + t ** 3 * y))

        fn.set_move_to_func(lambda x, y, P: P.append([(x, y)]))
        fn.set_line_to_func(lambda x, y, P: P[-1].append((x, y)))
        fn.set_quadratic_to_func(quad)
        fn.set_cubic_to_func(cubic)
        fn.set_close_path_func(lambda P: None)
        self._fn = fn

    def contours(self, g):
        if g not in self._c:
            P = []
            self.font.draw_glyph(g, self._fn, P)
            P = [c for c in P if len(c) > 2]
            adv = self.font.get_glyph_h_advance(g)  # ruled school hands: every glyph carries its piece of the writing lines
            lines = [c for c in P if adv > 0 and box([c])[3] - box([c])[1] < 0.03 * self.upm and box([c])[2] - box([c])[0] >= 0.9 * adv]
            if any(abs(box([c])[1]) < 0.03 * self.upm for c in lines):
                P = [c for c in P if c not in lines]
            self._c[g] = P
        return self._c[g]

    def is_symbol(self, g):
        """True for a glyph that the font also gives to a character that is no letter."""
        if self._sym is None:
            order = self.tt.getGlyphOrder()
            uses = collections.defaultdict(set)
            for cp, name in (self.tt.getBestCmap() or {}).items():
                uses[name].add(ud.category(chr(cp))[0])
            self._sym = {i for i, name in enumerate(order) if uses.get(name) and "L" not in uses[name]}
        return g in self._sym

    def run(self, s, feat=None):
        """[(glyph, x, y, True if no rule has moved it, advance)] with x, y the place of the glyph origin."""
        b = hb.Buffer()
        b.add_str(s)
        b.guess_segment_properties()
        hb.shape(self.font, b, {feat: True} if feat else {})
        x, r = 0, []
        for i, p in zip(b.glyph_infos, b.glyph_positions):
            r.append((i.codepoint, x + p.x_offset, p.y_offset, p.x_offset == 0 and p.y_offset == 0, p.x_advance))
            x += p.x_advance
        return r

    def bases(self, l, feat):
        """Glyphs that draw the bare letter in this setting (i without its dot first)."""
        if (l, feat) not in self._b:
            out = []
            for ch in ("\u0131i" if l == "i" else l):
                r = self.run(ch, feat)
                if r and r[0][0] and self.contours(r[0][0]):
                    out.append(r[0][0])
            self._b[l, feat] = out
        return self._b[l, feat]

    def cluster(self, s, feat):
        """Boxes (em) of the letter B, tone T, dot D, dots below L; oX = share of X on the letter; freeX = no rule places X."""
        r = self.run(s, feat)
        if any(g[0] == 0 for g in r):
            return {"bad": "missing glyph"}
        ink = [g for g in r if self.contours(g[0])]
        if not ink:
            return {"bad": "no ink"}
        n = ud.normalize("NFD", s)
        bases, x0 = self.bases(n[0], feat), ink[0][1]
        key = (n, tuple(bases), tuple((g[0], g[1] - x0, g[2], *g[3:]) for g in ink))
        if key not in self.cache:
            ref = None
            if len(n) == 3:  # the dot(s) of the cluster without its tone show which parts are the dot(s) here
                self.cluster(n.translate({ord(t): None for t in TONES}), feat)
                ref = self._dots.get((n.translate({ord(t): None for t in TONES}), feat))
            self.cache[key], dots = self._split(n, ink, bases, ref)
            if len(n) == 2 and n[1] in DOT + LOW:
                self._dots[n, feat] = dots
        return self.cache[key]

    def _split(self, n, ink, bases, ref):
        put = lambda g: [[(x + g[1], y + g[2]) for x, y in c] for c in self.contours(g[0])]
        first, how, body, left, memo = put(ink[0]), "drawn apart", [], [], {}
        corner = {}

        def low(c):
            if id(c) not in corner:
                corner[id(c)] = box([c])[:2]
            return corner[id(c)]

        for b in bases:
            rest, hit, move = list(first), [], (0, 0)
            for c in self.contours(b):  # equal outlines (pixels): the one that stands where the letter has it
                at = lambda x: abs(low(x)[0] - low(c)[0] - move[0]) + abs(low(x)[1] - low(c)[1] - move[1])
                near = [x for x in rest if at(x) <= 2] if hit else []  # the whole letter moves as one: look there first
                m = min((x for x in near if _same(x, c, memo)), key=at, default=None)
                if m is None:
                    same = [x for x in rest if _same(x, c, memo)]
                    if hit and sum(_same(x, c, memo) for x in first) > 1:
                        same = []  # dots, bars: an equal piece elsewhere is not this one (the letter is drawn smaller here)
                    m = min(same, key=at, default=None)
                if m is None:
                    break
                if not hit:
                    move = (low(m)[0] - low(c)[0], low(m)[1] - low(c)[1])
                rest.remove(m)
                hit.append(m)
            else:
                how, body, left = "outline", hit, rest
                break
        if not body:  # the composed glyph draws the letter another way: what stands high (or below the line) is a mark
            bb = box(self.contours(bases[0])) if bases else box(first)
            h = bb[3] - bb[1]
            left = [c for c in first if min(p[1] for p in c) > bb[1] + 0.70 * h
                    or (LOW in n and max(p[1] for p in c) < bb[1] + 0.06 * h)]
            body = [c for c in first if c not in left]
        if not body:
            return {"bad": "letter not found"}, None
        B = box(body)
        H = B[3] - B[1]
        marks = [(c, False) for c in left] + [(c, g[3]) for g in ink[1:] for c in put(g)]
        kind = "D" if DOT in n else "L" if LOW in n else None
        parts = {"T": list(marks), "D": [], "L": []}
        if kind and not _tone(n):
            parts[kind], parts["T"] = parts["T"], []
        elif kind:
            dots = []
            for c in ref or []:  # the same outline as in the cluster without tone; the one farthest right (o͘) or lowest
                hit = [m for m in parts["T"] if m not in dots and _same(m[0], c, memo)]
                if hit:
                    dots.append(max(hit, key=lambda m: midx(box([m[0]]))) if kind == "D" else min(hit, key=lambda m: midy(box([m[0]]))))
            if not dots or len(dots) < len(ref):
                if kind == "L":
                    dots = [m for m in parts["T"] if midy(box([m[0]])) < B[1] + 0.10 * H]
                elif parts["T"]:
                    r = max(parts["T"], key=lambda m: midx(box([m[0]])))
                    b = box([r[0]])
                    dots = [m for m in parts["T"] if box([m[0]])[0] >= b[0] - 1 and box([m[0]])[2] <= b[2] + 1]
            parts[kind], parts["T"] = dots, [m for m in parts["T"] if m not in dots]
        em, rh = self.upm, self.upm / 250
        rows = _row_spans(body, rh)
        res = {"how": how, "B": tuple(v / em for v in B), "wide": sum(g[4] for g in ink[1:]) / em}
        for k, m in parts.items():
            if m:
                cs = [c for c, _ in m]
                res[k] = tuple(v / em for v in box(cs))
                res["o" + k] = _overlap(_row_spans(cs, rh), rows)
                res["free" + k] = any(f for _, f in m)
        return res, [c for c, _ in parts["D"] + parts["L"]]


def _fit(V):
    """{(letter, mark): value} -> middle value per letter, and what each mark adds to it."""
    L, T = collections.defaultdict(float), collections.defaultdict(float)
    for _ in range(4):
        for l in {k[0] for k in V}:
            L[l] = median(v - T[t] for (a, t), v in V.items() if a == l)
        for t in {k[1] for k in V}:
            T[t] = median(v - L[a] for (a, b), v in V.items() if b == t)
    return L, T


def _form(n, m):
    """One drawing of a letter: a stylistic set may draw y̍ on another y than ý."""
    return (n[0],) + tuple(round(v, 2) for v in m["B"])


def _tone(n):
    return next((c for c in n[1:] if c in TONES), None)


def survey(sh, features=True):
    """{feature or "": {cluster: [(input order, measures)]}}; for a feature only the clusters it changes."""
    out = {"": {}}
    for feat in [None] + (user_gsub_features(sh.tt) if features else []):
        if feat:
            a = [sh.run(c, feat) for c in "aeo"]
            if all(a) and (a[0][0][0] == a[1][0][0] or sum(sh.is_symbol(r[0][0]) for r in a) > 1):
                continue  # a set that turns letters into ornaments
        cur = {}
        for n in clusters():
            got = []
            for s, name in orders(n).items():
                m = sh.cluster(s, feat)
                if all(m is not g[1] for g in got):
                    got.append((name, m))
            cur[n] = got
        out[feat or ""] = cur if not feat else {n: v for n, v in cur.items() if v[0][1] is not out[""][n][0][1] or len(v) != len(out[""][n])}
    return out


def _spread(v, share=0.75):
    v = sorted(map(abs, v))
    return v[int(share * (len(v) - 1))] if v else 0.0


def _even(o, d, lean, own, main):
    """[(advisory?, cluster, input order, kind, mark, em sideways, em in height)]: marks at an uneven height or place (one setting)."""
    place = lambda m: (midx(m["T"]) - midx(m["B"]) - lean * (midy(m["T"]) - m["B"][3]), m["T"][1] - m["B"][3], m["T"][1])
    size = lambda m: (m["T"][2] - m["T"][0], m["T"][3] - m["T"][1])
    full, out = {**d, **o}, []
    for up in (False, True):
        val = {n: v[0][1] for n, v in full.items()
               if len(n) == 2 and n[1] in TONES and n[0].isupper() == up and "T" in v[0][1] and not unwritten(n) and v[0][1]["B"][1] <= 0.25}
        form = {}
        for l in {n[0] for n in val}:  # a set that redraws only some of the tones of a letter has no even row to compare with
            f = collections.Counter(_form(n, m) for n, m in val.items() if n[0] == l).most_common(1)[0]
            form[l] = f[0] if f[1] >= 5 else None
        val = {n: m for n, m in val.items() if form[n[0]] == _form(n, m) and (m["how"] == "outline" or m["oT"] < INK and m["T"][1] > m["B"][3])}
        pos, res, few = {n: place(m) for n, m in val.items()}, {}, []
        for n in val:
            tones = [n[0] + t for t in TONES if t != n[1] and n[0] + t in val]
            peers = [l for l in form if l != n[0] and l + n[1] in val]
            if len(tones) >= 3 and len(peers) < 3 and n[1] in EVEN:
                few.append(n)
            if len(tones) < 3 or len(peers) < 3:
                continue
            on = [median(pos[u][i] for u in tones) for i in range(3)]             # the other marks on this letter
            habit = []
            for i in range(3):                                                     # what this mark does on the other letters
                h = [pos[l + n[1]][i] - median(pos[l + u[1]][i] for u in tones if l + u[1] in val) for l in peers if any(l + u[1] in val for u in tones)]
                habit.append(median(h) if h else 0.0)
            across = [pos[n][i] - median(pos[l + n[1]][i] for l in peers) for i in range(3)]
            res[n] = (pos[n][0] - on[0] - habit[0], pos[n][1] - on[1] - habit[1], 0.0 if across[1] * across[2] <= 0 else min(across[1:], key=abs),
                      pos[n][0] - on[0], median(val[u]["oT"] for u in tones), median(val[u]["T"][1] for u in tones),
                      pos[n][1] - on[1])
        if len(res) < 10:
            continue
        calm = 3 * max(_spread([r[1] for r in res.values()]), _spread([r[2] for r in res.values()]))
        for n, r in res.items():
            if own.get(n) or not (main or n in o):
                continue
            m = val[n]
            e = min(r[1], r[2], key=abs) if r[1] * r[2] > 0 else 0.0
            if e * r[6] < 0:  # high only because the mark sinks into A, U or M elsewhere, level with the other marks here (ring of E̊)
                e = 0.0
            x = min(r[0], r[3], key=abs) if r[0] * r[3] > 0 else 0.0
            even = [pos[n[0] + t][0] for t in EVEN if t != n[1] and n[0] + t in pos]
            if n[1] in EVEN and len(even) > 2:  # these stand on one middle line, whatever the mark does on the other letters
                x = pos[n][0] - median(even)
            if n[1] == "\u030a" and n[0] in "AaUuMY" and e < 0 and (up or not main or m["B"][3] > 0.6):
                e = 0.0
            kind = None
            sinks = n[1] == "\u030a" and n[0] in "AaUuMY"
            if m["oT"] > 0.25 and not sinks and r[4] < INK and m["T"][1] < r[5] - UNEVEN:
                kind = "ink", round(m["T"][1] - r[5], 3)
            elif abs(e) >= max(UNEVEN, calm):
                kind = "uneven", round(e, 3)
            elif abs(x) >= (ASIDE if abs(lean) > 0.06 else SHIFT):
                if n[0] in "MNmn":  # two arms: a tone may stand over either
                    out.append((True, n, "NFC", "aside", "tone", round(x, 3), 0.0))
                else:
                    kind = "aside", 0.0
            elif abs(e) >= max(SLIGHT, calm):
                out.append((True, n, "NFC", "uneven", "tone", round(x, 3), round(e, 3)))
            if kind and kind[0] == "uneven" and n[0] in "MNmn" and abs(x) >= ASIDE:
                out.append((True, n, "NFC", "aside", "tone", round(x, 3), kind[1]))
            elif kind:
                out.append((False, n, "NFC", kind[0], "tone", round(x, 3), kind[1]))
        for n in few:  # a stylistic set with too few letters to know the habit of this mark: the marks of one middle line are enough
            even = [pos[n[0] + t][0] for t in EVEN if t != n[1] and n[0] + t in pos]
            if not own.get(n) and (main or n in o) and len(even) > 2 and abs(pos[n][0] - median(even)) >= ASIDE:
                out.append((n[0] in "MNmn", n, "NFC", "aside", "tone", round(pos[n][0] - median(even), 3), 0.0))
        row = collections.defaultdict(list)  # o͘, o̤, ṳ: how far the tones as a whole have moved against those of the plain letter
        for n, v in o.items():
            t = _tone(n)
            if len(n) == 3 and t and n[0] + t in val and "T" in v[0][1] and not unwritten(n):
                row[n[0] + n.replace(t, "")[1:]].append(place(v[0][1])[0] - place(val[n[0] + t])[0])
        for n, v in o.items():
            if len(n) < 3 or n[0].isupper() != up or unwritten(n) or n[0] + _tone(n) not in val:
                continue
            w = val[n[0] + _tone(n)]
            for order, m in v:
                if "T" not in m or m["how"] != "outline" or _form(n, m) != _form(n, w):
                    continue
                if max(abs(a - b) for a, b in zip(size(m), size(w))) > 0.03:  # another drawing of the mark, or parts not told apart
                    continue
                x, y = (place(m)[i] - place(w)[i] for i in (0, 1))
                if own.get(n[0] + _tone(n)) and calm > UNEVEN / 2:
                    continue
                if n[-1] == DOT and x < 0:
                    x = 0.0
                if n[-1] == DOT and y > 0 and "D" in m and m["T"][2] > m["D"][0] - 0.02 and m["T"][1] - y < m["D"][3] + 0.02:
                    y = 0.0  # raised above the dot, which it would touch at its old height
                q = row[n[0] + n.replace(_tone(n), "")[1:]]
                if abs(x - median(q)) < 0.03 and len(q) > 4:  # all tones alike
                    x = 0.0
                if n[0] in "Uu" and "\u030a" in n and y > 0 and m["B"][3] > 0.6:
                    y = 0.0
                if abs(y) >= max(UNEVEN, calm) or abs(x) >= SHIFT:
                    out.append((False, n, order, "shifted", "tone", round(x, 3), round(y, 3)))
                elif abs(y) >= max(SLIGHT, calm):
                    out.append((True, n, order, "shifted", "tone", round(x, 3), round(y, 3)))
    return out


def _floating(o, d, own, main):
    """[(cluster, input order, em too high)]: marks that stand far above the very top of the letter, all of them alike, so that _even()
    has nothing to compare: more than on every other letter with this mark but one.  Advisory: a face may be drawn so."""
    out = []
    for up in (False, True):
        gap = {n: v[0][1]["T"][1] - v[0][1]["B"][3] for n, v in {**d, **o}.items()
               if len(n) == 2 and n[1] in TONES and n[0].isupper() == up and "T" in v[0][1] and not unwritten(n) and v[0][1]["B"][1] <= 0.25}
        for n, y in gap.items():
            other = sorted(v for u, v in gap.items() if u[1] == n[1] and u != n)
            if (main or n in o) and not own.get(n) and len(other) > 3 and y - median(other) >= FLOAT and y - other[-2] >= 0.05:
                out.append((n, o[n][0][0] if n in o else "NFC", round(y - median(other), 3)))
    return out


def designers(sv, original):
    """{cluster: True}: tones on precomposed letters that stand where the designer's file has them."""
    sh = Shaper(Path(original).read_bytes())
    cmap, out = sh.tt.getBestCmap() or {}, {}
    if "fvar" in sh.tt:  # another instance than the font under test only means fewer exemptions
        sh.font.set_variations({a.axisTag: a.defaultValue for a in sh.tt["fvar"].axes})
    ref = survey(sh, False)[""]
    off = lambda m: (midx(m["T"]) - midx(m["B"]), m["T"][1] - m["B"][3])
    for n, v in sv[""].items():
        c = ud.normalize("NFC", n)
        if len(n) == 2 and len(c) == 1 and ord(c) in cmap and "T" in v[0][1]:
            out[n] = any("T" in q and max(abs(a - b) for a, b in zip(off(q), off(v[0][1]))) < 0.012 for _, q in ref.get(n, []))
    return out


def judge(sv, own=None):
    d = sv[""]
    lean = [(midx(m["T"]) - midx(m["B"])) / (midy(m["T"]) - midy(m["B"]))
            for n, v in d.items() if len(n) == 2 and n[1] in "\u0302\u0304\u030d"
            for _, m in v if "T" in m and not m["freeT"] and midy(m["T"]) - midy(m["B"]) > 0.2]
    lean = median(lean) if lean else 0.0
    side = lambda m, k: midx(m[k]) - midx(m["B"]) - lean * (midy(m[k]) - midy(m["B"]))
    faults, notes, low, free_ok, unmeasured, slight = [], [], [], [], [], []
    for feat, o in sv.items():
        full, model = {**d, **o}, {}
        for up in (False, True):
            X, Y, Z = {}, {}, {}
            for n, v in full.items():
                m = v[0][1]
                if len(n) == 2 and n[1] in TONES and n[0].isupper() == up and "T" in m and not m["freeT"]:
                    k = _form(n, m), n[1]
                    X[k], Y[k], Z[k] = side(m, "T"), m["T"][1] - m["B"][3], m["T"][3] - m["B"][3]
            model[up] = (_fit(X), _fit(Y), _fit(Z)) if X else None
        for n, v in o.items():
            for order, m in v:
                if "bad" in m or m["B"][1] > 0.25:  # the second: a flourish in place of the letter
                    unmeasured.append([feat, n, m.get("bad", "no letter in this set")])
                    continue
                why = _judge_one(n, m, model[n[0].isupper()], side, lean)
                if why == "free":
                    free_ok.append([feat, n])
                elif why:
                    (low if why[0] == "low" else notes if unwritten(n) else faults).append([feat or "default", ud.normalize("NFC", n), order] + why)
                if (_tone(n) and "T" not in m) or (DOT in n and "D" not in m) or (LOW in n and "L" not in m):
                    unmeasured.append([feat, n, "mark not separable from the letter"])
        known = {(f[0], f[1]) for f in faults}
        for small, n, order, *why in _even(o, d, lean, (own or {}) if not feat else {}, not feat):
            c = ud.normalize("NFC", n)
            if (feat or "default", c) not in known:
                (slight if small else faults).append([feat or "default", c, order] + why)
        known |= {(f[0], f[1]) for f in faults + slight}
        for n, order, y in _floating(o, d, (own or {}) if not feat else {}, not feat):
            c = ud.normalize("NFC", n)
            if (feat or "default", c) not in known:
                slight.append([feat or "default", c, order, "floating", "tone", 0.0, y])
    return {"faults": faults, "unwritten": notes, "low": low, "slight": slight, "unplaced_but_right": free_ok, "unmeasured": unmeasured, "lean": round(lean, 3)}


def _judge_one(n, m, model, side, lean):
    """None = right, "free" = right although no rule places it, else [kind, what, em sideways, em in height]."""
    B, t = m["B"], _tone(n)
    W, H = B[2] - B[0], B[3] - B[1]
    free = False
    if "T" in m and t:
        q = m["T"]
        x0 = q[0] - lean * (midy(q) - midy(B))
        over = (min(x0 + q[2] - q[0], B[2]) - max(x0, B[0])) / max(min(q[2] - q[0], W), 1e-6)
        if model:
            k = _form(n, m)
            ex, ey, ez = (v - (L[k] if k in L else median(L.values())) - T.get(t, 0.0)
                          for v, (L, T) in zip((side(m, "T"), q[1] - B[3], q[3] - B[3]), model))
        else:  # nothing in this case is placed by a rule: compare with the letter itself
            ex, ey, ez = side(m, "T"), min(0.0, q[1] - B[3]), min(0.0, q[1] - B[3])
        at = [round(ex, 3), round(ey, 3)]
        if m["freeT"]:
            if over < 0.6 or abs(ex) > OFF or abs(ey) > OFF or m["oT"] > INK:
                return ["unplaced", "tone"] + at
            free = True
        elif over < 0.4 and abs(ex) > FAR:
            return ["beside", "tone"] + at
        elif m["how"] == "outline" and midy(q) < B[3] - 0.08 * H and max(ey, ez) < -DEEP:
            return ["into", "tone"] + at
        elif m["how"] == "outline" and midy(q) < B[3] - 0.08 * H and max(ey, ez) < -LOWISH:
            return ["low", "tone"] + at
    if "D" in m:
        q = m["D"]
        gap = q[0] - B[2] - lean * (midy(q) - midy(B))
        h = (midy(q) - B[1]) / H
        if m["freeD"]:
            if gap > 0.12 or h < 0.5 or midx(q) - lean * (midy(q) - midy(B)) < midx(B) + 0.15 * W or m["oD"] > INK:
                return ["unplaced", "dot", round(gap, 3), round(h, 2)]
            free = True
    if "L" in m:
        q = m["L"]
        if m["freeL"]:
            if abs(side(m, "L")) > OFF or m["oL"] > INK or q[3] > B[1] + 0.02:
                return ["unplaced", "dots below", round(side(m, "L"), 3), round(q[3] - B[1], 3)]
            free = True
    if m["wide"] > WIDE:
        return ["spaced", "tone" if t else "dot" if "D" in m else "dots below", round(m["wide"], 3), 0.0]
    return "free" if free else None


def joined(sh, features=True):
    """[[feature, "fi̍", input order, "joined", "tone", em sideways, 0.0]]: the glyphs of plain fi and behind them the mark, moved by no rule."""
    out, seen = [], set()
    for feat in [None] + (user_gsub_features(sh.tt) if features else []):
        for pre in ("f", "ff"):
            plain = sh.run(pre + "i", feat)
            if len(plain) >= len(pre) + 1:
                continue  # not joined
            for t in TONES:
                n = pre + "i" + t
                for s, name in ((ud.normalize("NFC", n), "NFC"), (n, "NFD")):
                    r = sh.run(s, feat)
                    if (n in seen or len(r) != len(plain) + 1 or [g[0] for g in r[:-1]] != [g[0] for g in plain]
                            or not r[-1][3] or not sh.contours(r[-1][0])):
                        continue
                    seen.add(n)
                    out.append([feat or "default", ud.normalize("NFC", n), name, "joined", "tone", round(r[-1][1] / sh.upm, 3), 0.0])
    return out


def issue_of(item):
    """Category of a fault: I-05 the mark behind a joined fi, I-03 the dot of o͘, I-08 the two dots below, I-07 a tone on m / n, else I-06."""
    if item[3] == "joined":
        return "I-05"
    return {"dot": "I-03", "dots below": "I-08"}.get(item[4]) or ("I-07" if item[1][0] in "mnMN" or ud.normalize("NFD", item[1])[0] in "mnMN" else "I-06")


def names(items, limit=12):
    """"M̋ Y̍ y̍ (smcp) …": every cluster once per feature."""
    seen = list(dict.fromkeys(i[1] + ("" if i[0] == "default" else f" ({i[0]})") for i in items))
    return " ".join(seen[:limit]) + (f" … ({len(seen)} in all)" if len(seen) > limit else "")


def check(path, features=True, original=None):
    """{"faults": [[feature, cluster, input order, kind, mark, em sideways, em in height]], "unwritten": [...], "tone6": [...], ...}"""
    sh = Shaper(Path(path).read_bytes())
    sv = survey(sh, features)
    own = designers(sv, original) if original else None
    r = judge({f: {n: v for n, v in o.items() if CARON not in n} for f, o in sv.items()}, own)
    r["tone6"] = []
    if ord(CARON) in (sh.tt.getBestCmap() or {}):
        r["tone6"] = [i for i in judge(sv, own)["faults"] if CARON in ud.normalize("NFD", i[1]) and not unwritten(i[1])]
    for item in joined(sh, features):
        n = ud.normalize("NFD", item[1])
        if CARON in n:
            continue  # no orthography writes a caron behind f
        r["unwritten" if n.startswith("ff") or n[-1] in "\u0306\u030b" else "faults"].append(item)
    return r


def main():
    ap = argparse.ArgumentParser(description="Tone marks that stand beside or in their letter, or higher, lower or further aside than the font's own accents")
    ap.add_argument("font", nargs="+")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--original", help="the designer's file of the same style (static): marks that stand where it has them are right")
    a = ap.parse_args()
    for p in a.font:
        r = check(p, original=a.original)
        if a.json:
            print(json.dumps({"font": p, **r}, ensure_ascii=False))
            continue
        print(f"{Path(p).name}: {len(r['faults'])} misplaced mark(s), {len(r['unwritten'])} on clusters no orthography writes")
        for f in r["faults"]:
            print("  FAULT  %-8s %-4s %-10s %s (%s): %+.3f em sideways, %+.3f in height" % (f[0], f[1], f[3], f[4], f[2], f[5], f[6]))


if __name__ == "__main__":
    main()
