#!/usr/bin/env python3
"""
style_check.py — Are the marks a POJ build ADDED drawn like the marks the font draws itself?  (I-06, I-03, I-04)

Every added mark is measured against its nearest relative among the marks of the ORIGINAL font, in the SAME CASE:
a capital tone-8 bar against the capital acute / grave, a lowercase one against the lowercase acute / grave. Fonts
often draw the two cases differently (capital accents in two parallel lines and twice the size, lowercase in one;
rings above capitals, dots above lowercase), so one global stem weight says nothing about them.

  added mark              compared with (own marks of the same case)
  bar U+030D, macron      acute and grave             lines, weight, texture, terminals; bar height band
  breve, caron            tilde (then circumflex)     weight, capital / lowercase size class
  dot U+0358              dot accent, tittle of i     hollow or solid, round / square / diamond, size
                          (no dot accent on any letter: the tittle or one dot of the diaeresis, either passes)
  double acute U+030B     acute                       two own acutes side by side: line count, height
  dots below U+0324       diaeresis                   hollow or solid; count and width (advisory)
  superscript n, N        the letters n, N, and the   stroke weight (the share of the stem the font's own
                          font's own ª º ¹ / own ⁿ    raised forms keep), shape

Result keys (each item is [code, case, detail]):
  style_mismatches   clear-cut breaks of the font's design: a hard gate (prepare.py maps them to I-06, the dot to
                     I-03, the superscript nasals to I-04)
  style_advisory     smaller differences to judge by eye on plate 01 (rows "Style pairs", "STYLE ...")
  style_notes        advice of the kinds that were nearly always fine by eye on 1,184 faces (136 of 195 faces with advice): raised letters
                     heavier or lighter than the font's ª º ¹, equally light ⁿ and ᴺ, another size of dots, a macron with other
                     corners, a bar a little short or thick, whatever rests on a mark that was cut out of its letter.
                     Only in style.json, not in the report
  style_compared     the added marks that were compared, e.g. "bar (upper)"
  style_not_compared [mark, case, reason]: added marks that could not be isolated or have no relative in the original;
                     no item about them means "not checked", so judge them by eye. The ring U+030A is never compared.
Codes: lines, weight, texture, pixel, size, case-size, dot, dot-size, below, sup-weight, sup-shape, terminals.

Measured per mark (font units, HarfBuzz-shaped, default features):
  lines     parallel strokes across the mark (1 = plain, 2+ = striped / inline / outlined / shadowed drawing)
  stroke    lighter third of the stroke width (stroke50 its middle, stroke90 its thickest part)
  envelope  thickness of the whole stroke bundle (lines and the gaps between them);  fill = ink share of it
  w, h      ink box;  sharp = share of the outline's turning that sits in corners (0 round .. 1 angular)
  infl      changes of bending direction per contour (12+ = rough, hand-made or eroded edge)
  ortho, grid   share of horizontal / vertical edges and their common step (pixel faces)
  solid, boxfill, aspect, diam   for dots: hollow or solid, round / square / diamond, proportions, size
  holes     counters inside the mark (rings against dots)

A mark is isolated as the contours the cluster has and the bare letter has not; where the font fuses mark and letter
it is cut off above the letter (`how: clipped`), and what rests on such a cut is a note only. Each mark is measured
on up to three letters and the typical one is kept.

Usage:
  style_check.py BUILT_FONT --original ORIGINAL_FONT [--variations wght=400,wdth=100] [--out style.json]
A variable original is set to the instance the built font was made from (OS/2 weight and width class) unless
--variations says otherwise. Exit status is always 0. Needs only fontTools and uharfbuzz.
style_fit.py repairs much of what this check finds on bar, macron, breve, double acute and dots (TrueType only).

A clean report is not a judgement of the drawing. On 1,108 faces this check named hard items in 43 and advisory
items in 186, and reviewers looking at own-against-added sheets (style_sheet.py) still found a visible difference in
135 faces that no measurement had flagged. Always look at the sheet as well.
"""
import argparse
import json
import math
import sys
import unicodedata as ud
from pathlib import Path

import uharfbuzz as hb

# ---------------------------------------------------------------------------------------------------------------
# thresholds (calibrated on 1,108 Google Fonts faces; see references/poj-knowledge-and-issues.md, I-06)
WEIGHT_LOW, WEIGHT_LOW_ADV = 0.70, 0.80   # added bar / macron thickness against the lighter third of the own acute / grave
WEIGHT_HIGH, WEIGHT_HIGH_ADV, WEIGHT_HIGH_SURE = 1.60, 1.30, 1.42  # ... against the thickest part of the font's own acute / grave
CURVE_LOW, CURVE_HIGH = 0.60, 1.80         # stroke of an added breve / caron against its nearest relative (hard)
CURVE_LOW_ADV, CURVE_HIGH_ADV = 0.70, 1.50
SUP_AGREE_LOW, SUP_AGREE_HIGH = 0.72, 0.95   # middle of the strokes / stems must agree before sup-weight is hard
SUP_LOW, SUP_HIGH = 0.55, 1.25             # stroke of the superscript nasal against the letter it is drawn from (hard)
SUP_LOW_ADV, SUP_HIGH_ADV = 0.62, 1.12
SUP_OWN_LOW, SUP_OWN_HIGH = 0.80, 1.25     # stem share of the raised letter / stem share of the font's own raised forms (advisory; at 1.12 the rule named 100 faces, nearly all fine by eye)
SUP_PAIR = 0.80                            # one raised letter keeps less than this share of what the other keeps of its stem (advisory)
SUP_OWN_FULL = 0.88                        # ... "heavier" only for a raised letter that keeps nearly the whole stem
DOT_SIZE_LOW, DOT_SIZE_HIGH = 0.62, 1.45   # diameter of the U+0358 dot / the font's own dot (advisory)
DOT_SIZE_HARD_LOW, DOT_SIZE_HARD_HIGH = 0.45, 2.00   # hard, when both dots are cleanly isolated accent dots
ROUGH_BENDS = 12                           # own marks with this many changes of bending direction are "rough"
SHARP_GAP = 0.55                           # |sharp(added) - sharp(own)| above this = round against angular terminals
BOXFILL_GAP = 0.15                         # round (0.785) against square (1.0) or diamond (0.5) dots
SOLID_HOLLOW = 0.80                        # ink / silhouette below this = hollow or striped blob
CASE_SCALE, CASE_SCALE_HARD = 1.30, 1.60   # capital accents this much larger than lowercase ones are a size class
BAND_LOW, BAND_HIGH = 0.50, 2.40           # height of the added bar / height of the font's own acute, same case (hard)
BAND_LOW_ADV, BAND_HIGH_ADV = 0.75, 2.00
DBL_LOW, DBL_HIGH = 0.60, 1.80             # height of the added double acute / the font's own acute, same case (hard)
DBL_LOW_ADV, DBL_HIGH_ADV = 0.75, 1.40
BAR_ASPECT, BAR_ASPECT_ADV = 1.25, 1.6     # a tone-8 bar less than this many times as tall as wide reads as a dot

ANGLES = [i * math.pi / 8 for i in range(8)]

MARKS = {  # name: (codepoint, kind)   kind: s = straight stroke, c = curved or bent stroke, b = blob(s)
    "acute": (0x301, "s"), "grave": (0x300, "s"), "circumflex": (0x302, "c"), "tilde": (0x303, "c"),
    "dieresis": (0x308, "b"), "ring": (0x30A, "b"), "macron": (0x304, "s"), "breve": (0x306, "c"),
    "caron": (0x30C, "c"), "dotaccent": (0x307, "b"), "dblacute": (0x30B, "s"), "bar": (0x30D, "s"),
}
POJ_MARKS = ["grave", "acute", "circumflex", "macron", "breve", "ring", "dblacute", "caron", "bar"]
BASES = {"lower": ["a", "o", "e", "u"], "upper": ["A", "O", "E", "U"]}
DOT_BASES = {"lower": ["e", "z", "c", "g", "a", "o"], "upper": ["E", "Z", "C", "G", "A", "O"]}


# ---------------------------------------------------------------------------------------------------------------
class _Flat:
    """Segment pen: flattened closed contours in font units, moved by (dx, dy)."""

    def __init__(self, dx=0.0, dy=0.0, steps=6):
        self.contours, self.cur, self.dx, self.dy, self.steps = [], [], dx, dy, steps

    def _pt(self, p):
        return (p[0] + self.dx, p[1] + self.dy)

    def moveTo(self, p):
        self.closePath()
        self.cur = [self._pt(p)]

    def lineTo(self, p):
        self.cur.append(self._pt(p))

    def qCurveTo(self, *pts):
        if not self.cur:
            return
        pts = [self._pt(p) for p in pts]
        p0 = self.cur[-1]
        ctrl = pts[:-1]
        segs = []
        for i, c in enumerate(ctrl):  # implied on-curve points between consecutive off-curve points
            end = pts[-1] if i == len(ctrl) - 1 else ((c[0] + ctrl[i + 1][0]) / 2, (c[1] + ctrl[i + 1][1]) / 2)
            segs.append((c, end))
        if not ctrl:
            self.cur.append(pts[-1])
        for c, p2 in segs:
            for i in range(1, self.steps + 1):
                t = i / self.steps
                mt = 1 - t
                self.cur.append((mt * mt * p0[0] + 2 * mt * t * c[0] + t * t * p2[0],
                                 mt * mt * p0[1] + 2 * mt * t * c[1] + t * t * p2[1]))
            p0 = p2

    def curveTo(self, *pts):
        if not self.cur or len(pts) != 3:
            if pts:
                self.cur.append(self._pt(pts[-1]))
            return
        p0 = self.cur[-1]
        p1, p2, p3 = (self._pt(p) for p in pts)
        for i in range(1, self.steps + 1):
            t = i / self.steps
            mt = 1 - t
            self.cur.append((mt**3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t**3 * p3[0],
                             mt**3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t**3 * p3[1]))

    def closePath(self):
        if len(self.cur) > 2:
            c = self.cur
            if abs(c[0][0] - c[-1][0]) < 1e-6 and abs(c[0][1] - c[-1][1]) < 1e-6:
                c = c[:-1]
            if len(c) > 2:
                self.contours.append(c)
        self.cur = []

    endPath = closePath


class Face:
    def __init__(self, path, variations=None):
        self.path = Path(path)
        blob = hb.Blob.from_file_path(str(path))
        self.face = hb.Face(blob)
        self.font = hb.Font(self.face)
        if variations:
            self.font.set_variations(variations)
        self.upm = self.face.upem
        self.cmap = set(self.face.unicodes) if hasattr(self.face, "unicodes") else None
        self._glyph_cache = {}
        self._bg = None

    def background(self):
        """y-ranges of contours that every glyph carries (ruled guide lines, chart frames): not part of a letter."""
        if self._bg is None:
            sets = []
            for ch in (".", "o", "x", "l", "-"):
                gl, _ = self.shape(ch)
                ks = set()
                for gid, _, _, _ in gl:
                    for c in self.glyph(gid):
                        ys = [p[1] for p in c]
                        ks.add((round(min(ys)), round(max(ys))))
                if ks:
                    sets.append(ks)
            self._bg = set.intersection(*sets) if len(sets) >= 4 else set()
        return self._bg

    def strip_background(self, contours):
        bg = self.background()
        if not bg:
            return contours
        out = []
        for c in contours:
            ys = [p[1] for p in c]
            k = (round(min(ys)), round(max(ys)))
            if any(abs(k[0] - b[0]) <= 1 and abs(k[1] - b[1]) <= 1 for b in bg):
                continue
            out.append(c)
        return out

    def has(self, cp):
        if self.cmap is not None:
            return cp in self.cmap
        return self.font.get_nominal_glyph(cp) is not None

    def shape(self, text, features=None):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.font, buf, features or {})
        out, x = [], 0
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            out.append((info.codepoint, x + pos.x_offset, pos.y_offset, info.cluster))
            x += pos.x_advance
        return out, x

    def glyph(self, gid):
        c = self._glyph_cache.get(gid)
        if c is None:
            pen = _Flat()
            try:
                self.font.draw_glyph_with_pen(gid, pen)
            except Exception:
                pass
            pen.closePath()
            c = self._glyph_cache[gid] = pen.contours
        return c

    def contours(self, text, features=None):
        """-> (list of contours of the shaped text, has_notdef, [gids])"""
        glyphs, _ = self.shape(text, features)
        out, nd = [], False
        for gid, x, y, _ in glyphs:
            if gid == 0:
                nd = True
            for c in self.glyph(gid):
                out.append([(px + x, py + y) for px, py in c])
        return self.strip_background(out), nd, [g[0] for g in glyphs]


# ---------------------------------------------------------------------------------------------------------------
def bbox(contours):
    xs = [p[0] for c in contours for p in c]
    ys = [p[1] for c in contours for p in c]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def _key(c):
    xs = [p[0] for p in c]
    ys = [p[1] for p in c]
    return (min(xs), min(ys), max(xs), max(ys))


MAX_SHIFTS = 8                             # candidate positions of the letter inside a cluster (pixel faces offer hundreds)


def diff_contours(cluster, base, tol=2.0):
    """Contours of `cluster` that are not a contour of `base` (base may sit at another x or y). -> (rest, matched)"""
    if not base:
        return list(cluster), 0
    bkeys = [_key(c) for c in base]
    ckeys = [_key(c) for c in cluster]
    big = max(range(len(bkeys)), key=lambda i: (bkeys[i][2] - bkeys[i][0]) * (bkeys[i][3] - bkeys[i][1]))
    bw, bh = bkeys[big][2] - bkeys[big][0], bkeys[big][3] - bkeys[big][1]
    cand = {}
    for k in ckeys:
        if abs((k[2] - k[0]) - bw) <= tol and abs((k[3] - k[1]) - bh) <= tol:
            d = (k[0] - bkeys[big][0], k[1] - bkeys[big][1])
            cand.setdefault((round(d[0]), round(d[1])), d)
    cand.pop((0, 0), None)
    # nearest first: an accented letter sits close to where the bare letter sits
    shifts = [(0.0, 0.0)] + sorted(cand.values(), key=lambda d: abs(d[0]) + abs(d[1]))[:MAX_SHIFTS]
    cell = 4.0 * tol
    grid = {}
    for j, b in enumerate(bkeys):
        grid.setdefault((int(b[0] // cell), int(b[1] // cell)), []).append(j)
    best = None
    for dx, dy in shifts:
        used, rest = set(), []
        for i, k in enumerate(ckeys):
            x0, y0 = k[0] - dx, k[1] - dy
            gx, gy = int(x0 // cell), int(y0 // cell)
            hit = None
            for ax in (gx - 1, gx, gx + 1):
                for ay in (gy - 1, gy, gy + 1):
                    for j in grid.get((ax, ay), ()):
                        if j in used:
                            continue
                        b = bkeys[j]
                        if (abs(x0 - b[0]) <= tol and abs(k[2] - dx - b[2]) <= tol
                                and abs(y0 - b[1]) <= tol and abs(k[3] - dy - b[3]) <= tol):
                            hit = j
                            break
                    if hit is not None:
                        break
                if hit is not None:
                    break
            if hit is None:
                rest.append(cluster[i])
            else:
                used.add(hit)
        if best is None or len(used) > best[1]:
            best = (rest, len(used), dy)
        if len(used) == len(bkeys):
            break                              # the whole letter is found; no other position can do better
    return best[0], best[1]


def clip_half(contours, cut, keep_above=True):
    """Clip each contour to y >= cut (or y <= cut)."""
    out = []
    for c in contours:
        res = []
        n = len(c)
        for i in range(n):
            a, b = c[i - 1], c[i]
            ina = (a[1] >= cut) if keep_above else (a[1] <= cut)
            inb = (b[1] >= cut) if keep_above else (b[1] <= cut)
            if ina != inb:
                t = (cut - a[1]) / (b[1] - a[1])
                res.append((a[0] + t * (b[0] - a[0]), cut))
            if inb:
                res.append(b)
        if len(res) > 2:
            out.append(res)
    return out


def row_spans(contours, rh, angle=0.0):
    """Non-zero-winding scan lines in direction `angle` -> list of rows, each a list of (x0, x1)."""
    if angle:
        ca, sa = math.cos(angle), math.sin(angle)
        contours = [[(x * ca + y * sa, -x * sa + y * ca) for x, y in c] for c in contours]
    ys = [p[1] for c in contours for p in c]
    if not ys:
        return []
    edges = [(c[i - 1], c[i]) for c in contours for i in range(len(c)) if c[i - 1][1] != c[i][1]]
    rows = []
    iy0, iy1 = int(math.floor(min(ys) / rh)), int(math.floor(max(ys) / rh))
    for iy in range(iy0, iy1 + 1):
        yc = (iy + 0.5) * rh
        xs = []
        for a, b in edges:
            if a[1] <= yc < b[1]:
                xs.append((a[0] + (yc - a[1]) * (b[0] - a[0]) / (b[1] - a[1]), 1))
            elif b[1] <= yc < a[1]:
                xs.append((a[0] + (yc - a[1]) * (b[0] - a[0]) / (b[1] - a[1]), -1))
        xs.sort()
        spans, wind, start = [], 0, 0.0
        for x, d in xs:
            if wind == 0:
                start = x
            wind += d
            if wind == 0 and x > start:
                if spans and start <= spans[-1][1] + 1e-6:
                    spans[-1] = (spans[-1][0], max(spans[-1][1], x))
                else:
                    spans.append((start, x))
        if spans:
            rows.append(spans)
    return rows


def _wpct(items, q):
    """Weighted percentile of (value, weight)."""
    if not items:
        return 0.0
    items = sorted(items)
    tot = sum(w for _, w in items)
    acc = 0.0
    for v, w in items:
        acc += w
        if acc >= q * tot:
            return v
    return items[-1][0]


def _bends(c, eps):
    """Changes of bending direction along one contour, points closer than `eps` merged first. -> (count, length)"""
    pts = [c[0]]
    for p in c[1:]:
        if math.hypot(p[0] - pts[-1][0], p[1] - pts[-1][1]) >= eps:
            pts.append(p)
    if len(pts) > 2 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < eps:
        pts.pop()
    if len(pts) < 3:
        return 0, 0.0
    m, last, infl, length = len(pts), 0, 0, 0.0
    for i in range(m):
        a, b, d = pts[i - 1], pts[i], pts[(i + 1) % m]
        length += math.hypot(b[0] - a[0], b[1] - a[1])
        sg = (math.atan2(d[1] - b[1], d[0] - b[0]) - math.atan2(b[1] - a[1], b[0] - a[0]) + math.pi) % (2 * math.pi) - math.pi
        if abs(sg) > math.radians(4):
            sgn = 1 if sg > 0 else -1
            if last and sgn != last:
                infl += 1
            last = sgn
    return infl, length


def turning(contours, upm):
    """-> (sharp share, wiggle, bends of the main contour). Points closer than 0.4% of the em are merged first.

    Bends (changes of bending direction) tell a rough, hand-made or eroded edge from a clean one. They are counted
    on the longest contour only, after merging points closer than 1% of the em: specks beside a rough letter have
    no bends and would pull an average down, and a curve stored as many short straight pieces is not rough."""
    eps = 0.004 * upm
    tot = sharp = 0.0
    n = infl = 0
    main = max(((_bends(c, 0.010 * upm)) for c in contours), key=lambda t: t[1], default=(0, 0.0))
    for c in contours:
        pts = [c[0]]
        for p in c[1:]:
            if math.hypot(p[0] - pts[-1][0], p[1] - pts[-1][1]) >= eps:
                pts.append(p)
        if len(pts) > 2 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < eps:
            pts.pop()
        if len(pts) < 3:
            continue
        n += 1
        m = len(pts)
        last = 0
        for i in range(m):
            a, b, d = pts[i - 1], pts[i], pts[(i + 1) % m]
            a1 = math.atan2(b[1] - a[1], b[0] - a[0])
            a2 = math.atan2(d[1] - b[1], d[0] - b[0])
            sg = (a2 - a1 + math.pi) % (2 * math.pi) - math.pi
            t = abs(sg)
            tot += t
            if t > math.radians(35):
                sharp += t
            if t > math.radians(4):
                sgn = 1 if sg > 0 else -1
                if last and sgn != last:
                    infl += 1
                last = sgn
    if not n or tot <= 0:
        return None, None, None
    return round(sharp / tot, 3), round(tot / (2 * math.pi * n), 3), float(main[0])


def measure(contours, upm, blob=False):
    """Style numbers of one mark ink (list of contours)."""
    bb = bbox(contours)
    if not bb or bb[2] - bb[0] <= 0 or bb[3] - bb[1] <= 0:
        return None
    rh = upm / 400.0
    w, h = bb[2] - bb[0], bb[3] - bb[1]
    per = []
    for ang in ANGLES:
        rows = row_spans(contours, rh, ang)
        runs = [(x1 - x0, (x1 - x0)) for r in rows for x0, x1 in r]
        per.append((rows, _wpct(runs, 0.30), _wpct(runs, 0.50), _wpct(runs, 0.90)))
    k = min(range(len(per)), key=lambda i: per[i][1])   # scan direction that crosses the strokes squarely
    stroke, stroke50, stroke90 = per[k][1], per[k][2], per[k][3]
    area = sum((x1 - x0) for r in per[0][0] for x0, x1 in r) * rh
    gapmax = min(max(2.5 * stroke, 0.02 * upm), 0.085 * upm)
    closed = []
    for r in per[k][0]:
        s0, s1, cnt, ink = r[0][0], r[0][1], 1, r[0][1] - r[0][0]
        for x0, x1 in r[1:]:
            if x0 - s1 <= gapmax:
                s1, cnt, ink = x1, cnt + 1, ink + (x1 - x0)
            else:
                closed.append((s1 - s0, cnt, ink))
                s0, s1, cnt, ink = x0, x1, 1, x1 - x0
        closed.append((s1 - s0, cnt, ink))
    best = (_wpct([(l, i) for l, _, i in closed], 0.50), _wpct([(c, i) for _, c, i in closed], 0.5),
            sum(i for _, _, i in closed) / max(1e-6, sum(l for l, _, _ in closed)))
    rows0 = per[0][0]
    hull = sum(r[-1][1] - r[0][0] for r in rows0) * rh
    sharp, wiggle, infl = turning(contours, upm)
    seg = orth = 0.0
    for c in contours:
        for i in range(len(c)):
            a, b = c[i - 1], c[i]
            d = math.hypot(b[0] - a[0], b[1] - a[1])
            seg += d
            if abs(b[0] - a[0]) < 0.5 or abs(b[1] - a[1]) < 0.5:
                orth += d
    grid = 0
    if seg and orth / seg >= 0.97:   # pixel drawing: the step of its grid
        for c in contours:
            for i in range(len(c)):
                dd = int(round(abs(c[i][0] - c[i - 1][0]) + abs(c[i][1] - c[i - 1][1])))
                if dd:
                    grid = math.gcd(grid, dd)
    mid = [(x1 - x0, x1 - x0) for i, r in enumerate(rows0) if 0.35 * len(rows0) <= i <= 0.65 * len(rows0) for x0, x1 in r]
    across = sorted(len(r) for i, r in enumerate(rows0) if 0.2 * len(rows0) <= i <= 0.8 * len(rows0) and r)
    signed = [sum(c[i - 1][0] * c[i][1] - c[i][0] * c[i - 1][1] for i in range(len(c))) / 2.0 for c in contours]
    lead = max(signed, key=abs) if signed else 0.0
    holes = sum(1 for a in signed if a * lead < 0 and abs(a) > 0.02 * abs(lead))   # counters: wound the other way
    out = {
        "w": round(w, 1), "h": round(h, 1), "y0": round(bb[1], 1), "y1": round(bb[3], 1),
        "area": round(area, 1), "stroke": round(stroke, 1), "stroke50": round(stroke50, 1),
        "stroke90": round(stroke90, 1), "envelope": round(best[0], 1), "dir": k, "infl": infl, "grid": grid,
        "lines": int(best[1]), "fill": round(best[2], 3), "sharp": sharp, "wiggle": wiggle,
        "contours": len(contours), "ortho": round(orth / seg, 3) if seg else None,
        "hstem": round(_wpct(mid, 0.5), 1) if mid else None, "holes": holes,
        "across": across[len(across) // 2] if across else 0,   # strokes a level line crosses (two acutes side by side)
    }
    if blob:
        out["solid"] = round(area / hull, 3) if hull > 0 else None
        out["boxfill"] = round(hull / (w * h), 3)
        out["aspect"] = round(w / h, 3)
        out["diam"] = round(math.sqrt(4 * hull / math.pi), 1)
    return out


# ---------------------------------------------------------------------------------------------------------------
def mark_ink(face, base, mark_cp, where="above"):
    """Ink of `mark_cp` on `base` as the font really draws the cluster. -> (contours, how) or (None, reason)."""
    text = ud.normalize("NFC", base + chr(mark_cp))
    cl, nd, gids = face.contours(text)
    if nd or not cl:
        return None, "notdef"
    bc, bnd, bgids = face.contours(base)
    if bnd or not bc:
        return None, "no base"
    if gids == bgids:
        return None, "mark dropped"
    rest, matched = diff_contours(cl, bc)
    bb = bbox(bc)
    if matched and rest:
        # what is left must be mark-sized: frames, highlight boxes and chart cells are not the mark
        upm = face.upm
        small = [c for c in rest if (_key(c)[3] - _key(c)[1]) <= 0.5 * upm and (_key(c)[2] - _key(c)[0]) <= 0.9 * upm]
        if where == "above":
            small = [c for c in small if _key(c)[3] > bb[3] - 0.02 * upm]
        elif where == "below":
            small = [c for c in small if _key(c)[1] < bb[1] + 0.02 * upm]
        elif where == "right":
            small = [c for c in small if (_key(c)[1] + _key(c)[3]) / 2 > bb[1] + 0.45 * (bb[3] - bb[1])]
        if small and len(small) <= 14:
            # some contours of the bare letter are not in the cluster: the letter is redrawn there (a lowered or
            # narrowed capital, a longer exit stroke), and what is left may hold pieces of it.  Not when the size and
            # place test above set aside as many contours as the letter lost: then only the mark is left (Lobster).
            return small, ("contours" if len(rest) - len(small) == len(bc) - matched else "redrawn")
        return None, "complex" if small else "merged"
    # the base is redrawn or merged with the mark: cut at the top (or bottom) of the bare letter
    pad = 0.006 * face.upm
    if where == "above":
        cut = clip_half(cl, bb[3] + pad, True)
    elif where == "below":
        cut = clip_half(cl, bb[1] - pad, False)
    else:
        return None, "merged"
    return (cut, "clipped") if cut else (None, "merged")


def can_render(face, text):
    if face is None:
        return False
    _, nd, _ = face.contours(ud.normalize("NFC", text))
    return not nd


def _median(vals):
    vals = sorted(v for v in vals if v is not None)
    if not vals:
        return None
    return vals[len(vals) // 2] if len(vals) % 2 else (vals[len(vals) // 2 - 1] + vals[len(vals) // 2]) / 2


def _typical(face, bases, cp, kind, take=3):
    """The mark as the font draws it on its usual letters: measured on up to `take` bases, the typical one kept.

    One letter is not enough: a mark may be fused with the apex of A or redrawn for one letter, and then the ink
    that can be isolated there is a sliver. Marks isolated as whole contours are preferred over clipped ones, and
    of those the one of median height is returned."""
    got = []
    for b in bases:
        ink, how = mark_ink(face, b, cp)
        if not ink:
            continue
        m = measure(ink, face.upm, blob=(kind == "b"))
        if m:
            m.update(base=b, how=how, kind=kind)
            got.append(m)
            if len([g for g in got if g["how"] == "contours"]) >= take:
                break
    if not got:
        return None
    whole = [g for g in got if g["how"] == "contours"] or got
    whole.sort(key=lambda g: g["h"])
    return whole[len(whole) // 2]


def collect(built, orig):
    """Measure the font's own marks (from `orig`) and the marks of the built font, per case."""
    upm = built.upm
    data = {"upm": upm, "own": {"lower": {}, "upper": {}}, "built": {"lower": {}, "upper": {}}, "glyphs": {}}
    for case in ("lower", "upper"):
        for name, (cp, kind) in MARKS.items():
            bases = DOT_BASES[case] if name == "dotaccent" else BASES[case]
            # the font's own drawing
            mo = _typical(orig, bases, cp, kind) if orig is not None else None
            mb = _typical(built, bases, cp, kind) if (name in POJ_MARKS or (mo and mo["how"] != "contours")) else None
            # a mark is "added" when the original could not draw it on any of these letters
            had = orig is not None and any(can_render(orig, b + chr(cp)) for b in bases)
            if mo and mo["how"] != "contours" and mb and mb["how"] == "contours" and had:
                # the original fuses this mark with its letters, so cutting it out leaves pieces of the letter;
                # the build keeps the same drawing as a separate mark: measure that one
                mo = dict(mb, how="contours (build)")
            if mo:
                data["own"][case][name] = mo
            if name in POJ_MARKS and mb:
                mb = dict(mb)
                mb["added"] = (not had) if orig is not None else None
                data["built"][case][name] = mb
        # dot above right U+0358 and diaeresis below U+0324
        o = "o" if case == "lower" else "O"
        for name, cp, where, bases in (("dot0358", 0x358, "right", [o]),
                                       ("below0324", 0x324, "below", [o, "u" if case == "lower" else "U"])):
            for b in bases:
                ink, how = mark_ink(built, b, cp, where)
                if ink:
                    m = measure(ink, upm, blob=True)
                    if m:
                        m.update(base=b, how=how, kind="b",
                                 added=not can_render(orig, b + chr(cp)) if orig is not None else None)
                        data["built"][case][name] = m
                        break
        # one dot of the font's own diaeresis: the accent dot of fonts that set no dot accent on a letter
        if orig is not None and data["own"][case].get("dieresis", {}).get("how") == "contours":
            for b in BASES[case]:
                ink, how = mark_ink(orig, b, 0x308)
                if not ink or how != "contours":
                    continue
                boxes = [bbox([c]) for c in ink]
                mid = (min(x[0] for x in boxes) + max(x[2] for x in boxes)) / 2.0
                left = [c for c, x in zip(ink, boxes) if (x[0] + x[2]) / 2.0 < mid]
                if left and len(left) < len(ink):
                    m = measure(left, upm, blob=True)
                    if m:
                        m.update(base=b, how=how, kind="b")
                        data["own"][case]["dieresis_dot"] = m
                        break
    # single glyphs: superscript nasals, the letters they come from, the font's own superscripts, dots, strokes
    singles = {"sup_n": "\u207f", "sup_N": "\u1d3a", "n": "n", "N": "N", "ordfeminine": "\u00aa",
               "ordmasculine": "\u00ba", "one_sup": "\u00b9", "two_sup": "\u00b2", "three_sup": "\u00b3",
               "period": ".", "quotesingle": "'", "hyphen": "-", "l": "l", "I": "I", "a": "a", "one": "1"}
    for key, ch in singles.items():
        src = built if key in ("sup_n", "sup_N") else (orig or built)
        if not src.has(ord(ch)):
            continue
        cl, nd, _ = src.contours(ch)
        if nd or not cl:
            continue
        m = measure(cl, src.upm, blob=key in ("period",))
        if m:
            if key in ("sup_n", "sup_N") and orig is not None:
                m["added"] = not orig.has(ord(ch))
            data["glyphs"][key] = m
    # the tittle of i: the font's own dot at text size
    src = orig or built
    if src.has(0x69) and src.has(0x131):
        ci, nd1, _ = src.contours("i")
        cd, nd2, _ = src.contours("\u0131")
        if not nd1 and not nd2:
            rest, matched = diff_contours(ci, cd)
            if matched and rest and len(rest) <= 3:
                m = measure(rest, src.upm, blob=True)
                if m:
                    data["glyphs"]["tittle"] = m
    return data


def _spread(vals, pick):
    """Median of the measurements, or `pick` (min / max) of them when they disagree by more than 1.5x: one
    relative measured as a whole bundle and the other as a single stroke must not be averaged."""
    vals = [v for v in vals if v]
    if not vals:
        return None
    return pick(vals) if max(vals) > 1.5 * min(vals) else _median(vals)


def _ref(own, names, key):
    return _median([own[k][key] for k in names if k in own and own[k].get(key) is not None])


def thickness(m, part="mid"):
    """Weight of a mark. Marks drawn in several lines, inline or in outline: the whole bundle. Plain strokes: the
    middle of the stroke (`mid`), or its lighter third (`thin`): a wedge-shaped accent has both."""
    if m is None:
        return None
    if (m.get("fill") or 1) <= 0.86:
        return m.get("envelope")
    if part == "thin":
        return m.get("stroke") or m.get("stroke50") or m.get("envelope")
    return m.get("stroke50") or m.get("envelope")


def coverage(built, orig, data):
    """Which added marks could really be compared. -> (compared names, [[mark, case, why not], ...]).

    A mark that cannot be isolated, or that has no relative among the font's own marks, yields no style item; without
    this list its absence would read like a pass."""
    compared, missed = [], []
    if orig is None:
        return compared, missed
    g = data["glyphs"]
    straight = ("acute", "grave")
    rels = {"bar": straight, "macron": straight, "breve": ("tilde", "circumflex", "caron") + straight,
            "caron": ("circumflex",) + straight, "dblacute": ("acute",)}
    for case in ("lower", "upper"):
        own, made = data["own"][case], data["built"][case]

        def note(name, texts, m, has_ref, what, say_own=False):
            if any(can_render(orig, t) for t in texts) or not any(can_render(built, t) for t in texts):
                # the original draws it itself, or the built font does not have it (I-01). For the two marks that
                # hardly any designer draws for POJ, say so: the glyph may come from another script's set of marks.
                if say_own and any(can_render(orig, t) for t in texts):
                    missed.append([name, case, "the original already has this mark; it is used as it is and was not "
                                               "compared with the font's Latin accents"])
                return
            if m is None:
                missed.append([name, case, "cannot be told apart from its letter"])
            elif not has_ref:
                missed.append([name, case, f"the original draws no {what} of this case"])
            else:
                compared.append(f"{name} ({case})")

        for name, rel in rels.items():
            note(name, [b + chr(MARKS[name][0]) for b in BASES[case]], made.get(name), any(k in own for k in rel),
                 "acute" if name == "dblacute" else "accent", say_own=(name == "bar"))
        o, u = ("o", "u") if case == "lower" else ("O", "U")
        dots = [own.get("dotaccent"), own.get("dieresis_dot"), data["own"]["lower"].get("dotaccent"),
                data["own"]["lower"].get("dieresis_dot"), g.get("tittle"), g.get("period")]
        note("dot U+0358", [o + "\u0358"], made.get("dot0358"), any(dots), "dot", say_own=True)
        note("dots below U+0324", [o + "\u0324", u + "\u0324"], made.get("below0324"), "dieresis" in own, "diaeresis")
        sup, letter, ch = ("sup_n", "n", "\u207f") if case == "lower" else ("sup_N", "N", "\u1d3a")
        note(ch, [ch], g.get(sup), letter in g, "letter " + letter)
    return compared, missed


def dot_reference(own_all, glyphs, case):
    """The dot of the original that the U+0358 dot of `case` is compared with: -> (name, measurements) or (None, None).
    The dot accent of that case, the dot of i, the lowercase dot accent; the full stop only when the font has no
    dot on a letter at all (it may be another shape, so it settles hollow against solid and nothing else)."""
    cands = [("dot accent", own_all[case].get("dotaccent"))]
    if case == "lower":
        cands.append(("tittle of i", glyphs.get("tittle")))
    cands += [("dot accent", own_all["lower"].get("dotaccent")), ("tittle of i", glyphs.get("tittle")),
              ("full stop", glyphs.get("period"))]
    return next(((n, r) for n, r in cands if r and r.get("solid") is not None), (None, None))


def dot_alternatives(own_all, case, glyphs):
    """Other dots of the original that the U+0358 dot may follow just as well, when the font sets no dot accent on
    a letter: one dot of its diaeresis (of that case, then lowercase). Tangerine and Zhi Mang Xing draw the dot of
    i as a slash and the dots of ä round; Hachi Maru Pop draws the dot of i as a ring and the dots of ä solid.
    Which of the two suits o͘ is for the eye; the checker accepts either.
    A font whose dot accent is the odd one out is the same case: Pavanam draws the dot of i, the diaeresis and the
    full stop square and only the dot accent round, so o͘ may follow the dot of i. -> [(name, measurements)]"""
    ok = lambda r: r and r.get("solid") is not None and r.get("contours", 9) <= 6
    dia = [("diaeresis dot", own_all[c].get("dieresis_dot")) for c in dict.fromkeys((case, "lower"))]
    dia = [(n, r) for n, r in dia if ok(r)]
    if own_all[case].get("dotaccent") or own_all["lower"].get("dotaccent"):
        tit = glyphs.get("tittle")
        same = lambda r: (r["solid"] < SOLID_HOLLOW) == (tit["solid"] < SOLID_HOLLOW) \
            and abs(r["boxfill"] - tit["boxfill"]) <= BOXFILL_GAP
        return [("tittle of i", tit)] if ok(tit) and any(same(r) for _, r in dia) else []
    return dia


def exact(m):
    """The mark was lifted out of its cluster as whole contours, beside an unchanged letter."""
    return m is not None and m.get("how", "contours") in ("contours", "contours (build)")


def _pixel(m):
    """Drawn only with horizontal and vertical edges: a pixel face."""
    return m is not None and (m.get("ortho") or 0) >= 0.97


def judge(data):
    """Apply the style rules. -> (mismatches, advisory, notes): lists of [code, case, detail].

    Every added mark is compared with its nearest relative among the font's own marks of the same case:
    bar and macron with acute / grave, breve with tilde (then circumflex), caron with circumflex,
    the U+0358 dot with the dot accent (then the tittle, then the full stop), U+0324 with the diaeresis,
    the superscript nasals with the letter they are drawn from and with the font's own superscripts.
    A third list, notes, holds the kinds of advice that were right in fewer than one of five faces on 1,184 faces."""
    hard, soft, notes = [], [], []
    own_all, built_all, g = data["own"], data["built"], data["glyphs"]
    upm = data["upm"]
    pixel_face = any(_pixel(g.get(k)) for k in ("n", "a", "N", "l"))   # a plain rectangle alone is no pixel face
    straight = ("acute", "grave")
    relatives = {"bar": straight, "macron": straight, "breve": ("tilde", "breve", "circumflex", "caron"),
                 "caron": ("circumflex", "caron", "acute", "grave"), "circumflex": ("caron", "acute", "grave"),
                 "acute": ("grave",), "grave": ("acute",)}

    for case in ("lower", "upper"):
        own, built = own_all[case], built_all[case]
        pix = any(_pixel(own[k]) for k in straight if k in own)
        step = max([(own[k].get("grid") or 0) for k in straight if k in own] or [0])
        for name in ("bar", "macron", "breve", "caron", "circumflex", "acute", "grave"):
            m = built.get(name)
            if not m or not m.get("added"):
                continue
            rel = [k for k in relatives[name] if k in own] or [k for k in straight if k in own]
            if not rel:
                continue
            if name not in ("bar", "macron"):
                rel = rel[:1]   # the nearest relative only; acute and grave count together for bar and macron
            tag = f"{name} ({case})"
            names = " / ".join(rel[:2])
            # pixel faces: every added mark is built from the font's own pixels
            if pix:
                if (m.get("ortho") or 0) < 0.97:
                    hard.append(["pixel", case, f"{tag} has curved or slanted edges; the font's own {names} is drawn "
                                                f"in square pixels"])
                elif step >= 8 and m.get("grid") and m["grid"] % step:
                    hard.append(["pixel", case, f"{tag} is off the font's pixel grid ({m['grid']} against {step} units)"])
                continue
            # a reference that could only be cut out of its letter may hold pieces of the letter: advisory only
            sure = all(exact(own[k]) for k in rel) and exact(m)
            hard_ = hard if sure else notes
            r_lines, r_fill = _ref(own, rel, "lines"), _ref(own, rel, "fill")
            r_env = _ref(own, rel, "envelope")
            r_sharp = _ref(own, [k for k in rel if k in straight], "sharp")
            busy = max(own[k]["contours"] for k in rel) > 6 or m["contours"] > 6   # textured drawing: counts are noise
            # structure: one plain stroke against a striped / inline / outlined / shadowed own mark, or the reverse
            if not busy and r_lines and r_fill is not None:
                if r_lines >= 2 and r_fill <= 0.86 and m["lines"] < r_lines and m["fill"] >= 0.93:
                    hard_.append(["lines", case, f"{tag} is one plain stroke; the font's own {names} in this case is "
                                                f"drawn in {int(r_lines)} parallel lines"])
                elif r_lines == 1 and r_fill >= 0.95 and m["lines"] >= 2 and m["fill"] <= 0.86 \
                        and (_ref(own, rel, "stroke90") or 0) < 2.2 * (_ref(own, rel, "stroke50") or 1):
                    # (an open frame drawn as one contour also counts one line; its widest runs give it away)
                    hard_.append(["lines", case, f"{tag} is drawn in {m['lines']} lines; the font's own {names} in "
                                                f"this case is one plain stroke"])
            elif busy and r_fill is not None and abs(m["fill"] - r_fill) > 0.25:
                notes.append(["lines", case, f"{tag} ink share {m['fill']:.2f} against {r_fill:.2f} on the font's own "
                                            f"{names}: compare the texture by eye"])
            # weight: not lighter than the middle of the font's own stroke, not heavier than its thickest part
            thk = [t for t in (thickness(own[k]) for k in rel if k in own) if t]
            thin = [t for t in (thickness(own[k], "thin") for k in rel if k in own) if t]
            r_thk, r_thin = _spread(thk, max), _spread(thin, min)
            m_thk = thickness(m)
            if not busy and name in ("bar", "macron") and r_thk and r_thin and m_thk:
                r_max = max(r_thk, _ref(own, rel, "stroke90") or 0)
                r_min = r_thin
                hy = g.get("hyphen")
                if name == "macron" and hy and hy["w"] > 1.5 * hy["h"]:
                    # a horizontal line: in a face with contrast it may be as light as the font's own hyphen,
                    # in a face of boxes and shadows as heavy as it
                    t_hy = hy["h"] if hy.get("lines") == 1 else (thickness(hy) or hy["h"])
                    r_min, r_max = min(r_min, t_hy), max(r_max, t_hy)
                # self-test, for faces built of outlines, inner lines or shadows: the font's own level stroke
                # (its macron, else its hyphen) must pass the same comparison. Where it does not, this
                # measurement reads slanted and level marks differently: leave the weight to the eye.
                level = own.get("macron") if (own.get("macron") and not built.get("macron", {}).get("added")) else hy
                built_up = [x for x in [level] + [own[k] for k in rel] if x and ((x.get("fill") or 1) <= 0.86 or x.get("holes"))]
                t_lv = thickness(level) if level else None
                if built_up and t_lv and (t_lv / r_min < WEIGHT_LOW or t_lv / r_max > WEIGHT_HIGH):
                    hard_ = notes
                lo_, hi_ = m_thk / r_min, m_thk / r_max
                if lo_ < WEIGHT_LOW_ADV:
                    (hard_ if lo_ < WEIGHT_LOW else notes).append(
                        ["weight", case, f"{tag} is {m_thk:.0f} units thick; the lighter part of the font's own "
                                         f"{names} in this case is {r_min:.0f} ({lo_:.2f}x)"])
                elif hi_ > WEIGHT_HIGH_ADV:
                    (hard_ if hi_ > WEIGHT_HIGH else soft if sure and hi_ > WEIGHT_HIGH_SURE else notes).append(
                        ["weight", case, f"{tag} is {m_thk:.0f} units thick; the thickest part of the font's "
                                         f"own {names} in this case is {r_max:.0f} ({hi_:.2f}x)"])
            elif not busy and name not in ("bar", "macron"):
                rs = _ref(own, rel, "stroke")
                if rs and m.get("stroke"):
                    r = m["stroke"] / rs
                    if r < CURVE_LOW_ADV or r > CURVE_HIGH_ADV:
                        (hard_ if (r < CURVE_LOW or r > CURVE_HIGH) else notes).append(
                            ["weight", case, f"{tag} strokes are {m['stroke']:.0f} units; the font's own {names} in "
                                             f"this case is {rs:.0f} ({r:.2f}x)"])
            # texture: a clean outline on a font whose own marks have a rough, hand-made or eroded edge
            # every relative is rough, not one of them; the straight accents always count, because a tilde or a
            # circumflex bends by its form and a mark redrawn from the own acute would be measured against that
            kin = [k for k in rel if k in straight] or ([k for k in rel if k in own] + [k for k in straight if k in own])
            infs = [own[k]["infl"] for k in kin if own[k].get("infl") is not None]
            r_inf = min(infs) if infs else None
            if r_inf is not None and m.get("infl") is not None and r_inf >= ROUGH_BENDS and m["infl"] <= r_inf / 3.0:
                hard.append(["texture", case, f"{tag} has a clean outline ({m['infl']:.0f} bends); the font's own "
                                              f"{names} has a rough one ({r_inf:.0f} bends)"])
            # terminals
            hy_sharp = (g.get("hyphen") or {}).get("sharp")
            if name in ("bar", "macron") and r_sharp is not None and m.get("sharp") is not None \
                    and abs(m["sharp"] - r_sharp) > SHARP_GAP \
                    and not (hy_sharp is not None and abs(m["sharp"] - hy_sharp) <= SHARP_GAP / 2):
                # a round end on a bar whose own marks are cut square is seen; the reverse, and a macron, hardly ever
                (soft if name == "bar" and m["sharp"] < 0.1 and r_sharp >= 0.75 else notes).append(["terminals", case, f"{tag} corners {m['sharp']:.2f} against {r_sharp:.2f} on the font's "
                                                f"own {names} (0 = all round, 1 = all angular)"])
        # dot above right against the font's own dot
        d = built.get("dot0358")
        rname, ref = dot_reference(own_all, g, case)

        def dot_faults(rname, ref):
            """-> [(hard?, item)] of the added dot against one dot of the original."""
            out = []
            tag = f"U+0358 dot ({case})"
            hollow_d, hollow_r = d["solid"] < SOLID_HOLLOW, ref["solid"] < SOLID_HOLLOW
            ex = exact(d) and exact(ref)   # a redrawn letter may have left pieces
            if _pixel(ref) and pixel_face:
                if not _pixel(d) and rname != "full stop":
                    out.append((ex, ["pixel", case, f"{tag} is round; the font's own {rname} is drawn in square pixels"]))
            elif hollow_d != hollow_r:
                out.append((ex, ["dot", case, f"{tag} is {'hollow' if hollow_d else 'solid'}; the font's own {rname} is "
                                              f"{'hollow' if hollow_r else 'solid'}"]))
            elif abs(d["boxfill"] - ref["boxfill"]) > BOXFILL_GAP and rname != "full stop":
                # eroded and textured dots differ from letter to letter: only clean solid dots have one shape
                out.append((ex and min(d["solid"], ref["solid"]) >= 0.9,
                            ["dot", case, f"{tag} is shaped differently from the font's own {rname} (box fill "
                                          f"{d['boxfill']:.2f} against {ref['boxfill']:.2f}; 0.79 round, 1.0 square, "
                                          f"0.5 diamond)"]))
            r = d["diam"] / ref["diam"] if ref.get("diam") else None
            if r and rname != "full stop" and (r < DOT_SIZE_LOW or r > DOT_SIZE_HIGH):
                # hard only when it is far from every dot the designer drew (accent dots and the dot of i may differ)
                dots = [x["diam"] for x in (own.get("dotaccent"), own_all["lower"].get("dotaccent"), g.get("tittle"),
                                            own.get("dieresis_dot"), own_all["lower"].get("dieresis_dot"))
                        if x and x.get("diam") and x.get("solid") is not None and x["contours"] <= 6]
                far = dots and (d["diam"] > DOT_SIZE_HARD_HIGH * max(dots) or d["diam"] < DOT_SIZE_HARD_LOW * min(dots))
                out.append((ex and bool(far), ["dot-size", case, f"{tag} is {d['diam']:.0f} units across; the font's own "
                                                                 f"{rname} is {ref['diam']:.0f} ({r:.2f}x)"]))
            if not _pixel(ref) and ref.get("infl") is not None and d.get("infl") is not None and ref["infl"] >= ROUGH_BENDS \
                    and d["infl"] <= ref["infl"] / 3.0:
                out.append((True, ["texture", case, f"{tag} has a clean outline ({d['infl']:.0f} bends); the font's own "
                                                    f"{rname} has a rough one ({ref['infl']:.0f} bends)"]))
            return out

        if d and d.get("added") and ref and d.get("solid") is not None and d["contours"] <= 6 and ref["contours"] <= 6:
            faults = dot_faults(rname, ref)
            if faults and rname != "full stop":
                # the dot may follow another dot of the font just as well: see dot_alternatives
                for aname, aref in dot_alternatives(own_all, case, g):
                    if not dot_faults(aname, aref):
                        faults = []
                        break
            for is_hard, item in faults:
                (hard if is_hard else notes).append(item)
        # double acute: two of the font's own acutes of this case, side by side
        da, ac = built.get("dblacute"), own.get("acute")
        if da and da.get("added") and ac and not pix and da["contours"] <= 8 and ac["contours"] <= 6 \
                and exact(ac) and exact(da) and ac["h"] > 0:
            n = ac["lines"] if (ac["lines"] >= 2 and ac["fill"] <= 0.86) else 1
            shown = max(da["lines"], da.get("across") or 0)   # the pair may stand wider apart than its own lines
            if n >= 2 and shown < 2 * n:
                hard.append(["lines", case, f"double acute ({case}) shows {shown} stroke(s); two of the font's "
                                            f"own acutes of this case make {2 * n}"])
            r = da["h"] / ac["h"]
            if r < DBL_LOW_ADV or r > DBL_HIGH_ADV:
                (hard if (r < DBL_LOW or r > DBL_HIGH) else soft).append(
                    ["case-size", case, f"double acute ({case}) is {da['h']:.0f} units tall; the font's own acute of "
                                        f"this case is {ac['h']:.0f} ({r:.2f}x)"])
        # diaeresis below against the font's own diaeresis of the same case
        b, ref = built.get("below0324"), own.get("dieresis")
        if b and b.get("added") and ref and b.get("solid") is not None and ref.get("solid") is not None \
                and b["contours"] <= 6 and ref["contours"] <= 6:
            if b.get("holes") is not None and ref.get("holes") is not None and bool(b["holes"]) != bool(ref["holes"]):
                hollow = bool(b["holes"])   # two dots side by side: counters tell rings from dots
                (hard if (exact(b) and exact(ref)) else notes).append(["below", case, f"U+0324 dots below ({case}) are {'hollow' if hollow else 'solid'}; the "
                                            f"font's own diaeresis of this case is {'solid' if hollow else 'hollow'}"])
            elif b["contours"] != ref["contours"] or abs(b["area"] - ref["area"]) > 0.25 * ref["area"] \
                    or abs(b["w"] - ref["w"]) > 0.25 * ref["w"]:
                # ink area, not the ink share along the scan: for two dots that share flips with the scan direction
                notes.append(["below", case, f"U+0324 dots below ({case}) are not the font's own diaeresis of this case "
                                            f"({b['contours']} contours, {b['w']:.0f} wide, ink {b['area']:.0f}; "
                                            f"own: {ref['contours']}, {ref['w']:.0f}, {ref['area']:.0f})"])
    # size: the bar stands in the height band of the font's own acute / grave of its case, and reads as a bar
    for case in ("lower", "upper"):
        own, m = own_all[case], built_all[case].get("bar")
        if not m or not m.get("added") or m["contours"] > 6:
            continue
        hs = sorted(own[k]["h"] for k in straight if k in own and not _pixel(own[k]) and own[k]["h"] >= 0.03 * upm)
        if hs:
            ref = hs[0] if hs[-1] > 1.5 * hs[0] else sum(hs) / len(hs)   # one bad isolation must not set the band
            r = m["h"] / ref
            if r < BAND_LOW_ADV or r > BAND_HIGH_ADV:
                (hard if (r < BAND_LOW or r > BAND_HIGH) else notes).append(
                    ["size", case, f"bar ({case}) is {m['h']:.0f} units tall; the font's own acute / grave in this "
                                   f"case is {ref:.0f} ({r:.2f}x)"])
        if m["how"] == "contours" and m["h"] < BAR_ASPECT_ADV * m["w"] and not _pixel(m):
            (hard if m["h"] < BAR_ASPECT * m["w"] else notes).append(
                ["size", case, f"bar ({case}) is {m['w']:.0f} wide and only {m['h']:.0f} tall: it reads as "
                               f"a dot, not as a vertical line"])
    # size class: a font that draws its capital accents larger (or smaller) than its lowercase ones must do the same
    # for the added ones; each added mark is scaled like its nearest relative
    lo, up = own_all["lower"], own_all["upper"]
    for name, rels in (("macron", ("tilde", "circumflex")), ("breve", ("tilde", "circumflex")),
                       ("caron", ("circumflex", "tilde"))):
        a, b = built_all["lower"].get(name), built_all["upper"].get(name)
        rel = next((k for k in rels if k in lo and k in up and lo[k]["w"] > 0), None)
        if not a or not b or not b.get("added") or not rel or a["w"] <= 0 or _pixel(up[rel]):
            continue
        own_scale = up[rel]["w"] / lo[rel]["w"]
        sc = b["w"] / a["w"]
        if (own_scale >= CASE_SCALE and sc < 0.8 * own_scale) or (own_scale <= 1 / CASE_SCALE and sc > 1.25 * own_scale):
            (hard if (own_scale >= CASE_SCALE_HARD or own_scale <= 1 / CASE_SCALE_HARD) else soft).append(
                ["case-size", "upper", f"{name} (upper) is {sc:.2f}x as wide as the lowercase one; the font draws its "
                                       f"own capital {rel} {own_scale:.2f}x the lowercase one"])
    # superscript nasals: the same share of the letter's stem as the font's own superscripts keep
    own_ratio = _median([g[s]["hstem"] / g[l]["hstem"] for s, l in (("ordfeminine", "a"), ("one_sup", "one"))
                         if s in g and l in g and g[s].get("hstem") and g[l].get("hstem")])
    for sup, letter, case in (("sup_n", "n", "lower"), ("sup_N", "N", "upper")):
        s_, l_ = g.get(sup), g.get(letter)
        if not s_ or not l_ or not s_.get("added") or not s_.get("hstem") or not l_.get("hstem"):
            continue
        if s_["contours"] > 8 or l_["contours"] > 8:
            continue
        tag = "ⁿ" if sup == "sup_n" else "ᴺ"
        if _pixel(l_):
            if not _pixel(s_):
                hard.append(["pixel", case, f"{tag} has curved or slanted edges; {letter} is drawn in square pixels"])
            elif l_.get("grid", 0) >= 8 and s_.get("grid") and s_["grid"] % l_["grid"]:
                hard.append(["pixel", case, f"{tag} is off the pixel grid of {letter} ({s_['grid']} against "
                                            f"{l_['grid']} units)"])
            elif l_.get("grid", 0) >= 8:
                # stems counted in pixels: a one-pixel raised letter beside two-pixel stems is a hairline
                px = float(l_["grid"])
                ps, pl, pw = round(s_["hstem"] / px), round(l_["hstem"] / px), round(s_["w"] / px)
                own_px = [round(g[k]["hstem"] / px) for k in ("ordfeminine", "ordmasculine", "one_sup", "two_sup", "three_sup")
                          if k in g and g[k].get("hstem") and _pixel(g[k])]
                if len(own_px) >= 2 and ps >= 1 and ps == sorted(own_px)[len(own_px) // 2]:
                    pass   # as many pixels as the font's own raised forms keep (Redaction 50: one, beside two in n)
                elif pl >= 2 and ps >= 1 and 2 * ps <= pl:
                    (hard if pw >= 2 * pl + 1 else soft).append(
                        ["sup-weight", case, f"{tag} stems are {ps} pixel{'s' if ps > 1 else ''} wide; {letter} has "
                                             f"{pl} (the raised letter is {pw} pixels wide)"])
            continue
        if s_["contours"] > 8 or l_["contours"] > 8:
            continue
        # three measurements of the same thing: the lighter third of the strokes, their middle, and the stems
        # at mid height. On a letter with contrast or a diagonal each one alone can land on another stroke in
        # the raised letter than in the full-size one, so a hard item needs all three to agree.
        r = s_["stroke"] / l_["stroke"] if l_.get("stroke") else None
        r50 = s_["stroke50"] / l_["stroke50"] if (l_.get("stroke50") and s_.get("stroke50")) else r
        rr = s_["hstem"] / l_["hstem"]
        # light, but not lighter than the font's own raised forms (Kalnia: ª and ¹ keep half the stem, ⁿ 0.60)
        like_own = bool(r and r < SUP_LOW_ADV and own_ratio and 0.4 <= own_ratio <= 1.1
                        and min(r, r50 or rr, rr) >= SUP_OWN_LOW * own_ratio)
        if r and (r < SUP_LOW_ADV or r > SUP_HIGH_ADV) and not like_own:
            light = r < SUP_LOW and r50 < SUP_AGREE_LOW and rr < SUP_AGREE_LOW
            heavy = r > SUP_HIGH and r50 > SUP_AGREE_HIGH
            if light or heavy:
                hard.append(["sup-weight", case, f"{tag} strokes are {s_['stroke']:.0f} units, {r:.2f}x those of "
                                                 f"{letter} ({l_['stroke']:.0f}); middle of the strokes {r50:.2f}x, "
                                                 f"stems {rr:.2f}x"])
            elif r < SUP_LOW or r > SUP_HIGH or not (SUP_AGREE_LOW <= r50 <= SUP_AGREE_HIGH):
                # both raised letters equally light is a style; one of them lighter than the other is seen in SIAᴺ beside siaⁿ
                os_, ol_ = (g.get("sup_n"), g.get("n")) if sup == "sup_N" else (g.get("sup_N"), g.get("N"))
                other = os_["hstem"] / ol_["hstem"] if os_ and ol_ and os_.get("hstem") and ol_.get("hstem") else None
                (soft if other and rr < SUP_PAIR * other else notes).append(["sup-weight", case, f"{tag} strokes differ from {letter}: lighter third {r:.2f}x, "
                                                 f"middle {r50:.2f}x, stems {rr:.2f}x; compare thin and thick "
                                                 f"strokes by eye"])
        # the font's own raised forms say how much of the stem a raised letter keeps: its own ⁿ for an added ᴺ,
        # else ª and ¹. Lighter was the usual fault of a scaled copy; a redrawn letter that keeps the full stem
        # is the opposite one, and the eye sees it as a bold letter beside ª.
        ref_ratio, ref_name = own_ratio, "superscripts"
        if sup == "sup_N":
            sn, ln = g.get("sup_n"), g.get("n")
            if sn and ln and not sn.get("added") and sn.get("hstem") and ln.get("hstem") and not _pixel(ln):
                ref_ratio, ref_name = sn["hstem"] / ln["hstem"], "ⁿ"
        if ref_ratio and 0.4 <= ref_ratio <= 1.1:
            if rr < SUP_OWN_LOW * ref_ratio and (sup == "sup_n" or ref_name == "ⁿ"):
                (soft if ref_name == "ⁿ" else notes).append(["sup-weight", case, f"{tag} stems are {rr:.2f}x those of {letter}; the font's own {ref_name} "
                                                 f"keep {ref_ratio:.2f}x"])
            elif rr >= SUP_OWN_FULL and rr > SUP_OWN_HIGH * ref_ratio:
                notes.append(["sup-weight", case, f"{tag} stems are {rr:.2f}x those of {letter}, heavier than the font's "
                                                 f"own {ref_name}, which keep {ref_ratio:.2f}x"])
        if l_.get("infl") is not None and s_.get("infl") is not None and l_["infl"] >= 16 and s_["infl"] <= l_["infl"] / 3.0:
            hard.append(["texture", case, f"{tag} has a clean outline ({s_['infl']:.0f} bends); {letter} has a rough "
                                          f"one ({l_['infl']:.0f} bends)"])
        if s_["contours"] != l_["contours"]:
            notes.append(["sup-shape", case, f"{tag} has {s_['contours']} contours; {letter} has {l_['contours']}"])
    return hard, soft, notes


STYLE_ISSUE = {"dot": "I-03", "dot-size": "I-03", "sup-weight": "I-04", "sup-shape": "I-04"}   # the rest: I-06


def issue_of(code):
    """Review category a style item belongs to."""
    return STYLE_ISSUE.get(code, "I-06")


def sample_for(code, case, detail):
    """A short string that shows the flagged mark beside its relatives, for a plate row."""
    up = case == "upper"
    if code in ("dot", "dot-size") or detail.startswith("U+0358"):
        return "Ė O͘ Ó͘ Ō͘  Ż I." if up else "ė o͘ ó͘ ō͘  ż i."
    if code == "below" or detail.startswith("U+0324"):
        return "Ä O̤ Ü Ṳ" if up else "ä o̤ ü ṳ"
    if detail.startswith("double acute"):
        return "Á A̋  É E̋  Ó Ő" if up else "á a̋  é e̋  ó ő"
    if code in ("sup-weight", "sup-shape"):
        return "N ᴺ Aᴺ  n ⁿ aⁿ"
    name = detail.split(" ", 1)[0]
    own = "Á À Â Ã" if up else "á à â ã"
    added = {"bar": "A̍ O̍ E̍" if up else "a̍ o̍ e̍", "macron": "Ā Ō Ē" if up else "ā ō ē",
             "breve": "Ă Ŏ Ĕ" if up else "ă ŏ ĕ", "caron": "Ǎ Ǒ Ě" if up else "ǎ ǒ ě"}.get(name)
    if added is None:
        added = "A̍ Ā Ă" if up else "a̍ ā ă"
    return f"{own}  {added}"


def auto_variations(font, original):
    """Axis settings that turn a variable `original` into the instance the static `font` was built from."""
    try:
        from fontTools.ttLib import TTFont
        o = TTFont(str(original), lazy=True)
        if "fvar" not in o:
            return None
        b = TTFont(str(font), lazy=True)
        if "fvar" in b:
            return None
        loc = {}
        for ax in o["fvar"].axes:
            v = ax.defaultValue
            if ax.axisTag == "wght" and "OS/2" in b:
                v = float(b["OS/2"].usWeightClass)
            elif ax.axisTag == "wdth" and "OS/2" in b:
                v = {1: 50, 2: 62.5, 3: 75, 4: 87.5, 5: 100, 6: 112.5, 7: 125, 8: 150, 9: 200}.get(b["OS/2"].usWidthClass, v)
            loc[ax.axisTag] = min(ax.maxValue, max(ax.minValue, v))
        return loc
    except Exception:
        return None


def style_audit(font, original=None, variations=None):
    """Measure and judge. `variations`: axis settings of a variable original (default: auto_variations)."""
    built = Face(font)
    if original and variations is None:
        variations = auto_variations(font, original)
    orig = Face(original, variations) if original else None
    data = collect(built, orig)
    hard, soft, notes = judge(data) if orig is not None else ([], [], [])
    compared, missed = coverage(built, orig, data)
    return {"font": Path(font).name, "original": Path(original).name if original else None,
            "variations": variations, "style_mismatches": hard, "style_advisory": soft, "style_notes": notes,
            "style_compared": compared, "style_not_compared": missed, "measured": data}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("font", type=Path)
    ap.add_argument("--original", type=Path, help="the untouched font the build started from")
    ap.add_argument("--variations", help="axis settings of a variable original, e.g. wght=400,wdth=100")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    if a.original and not a.original.is_file():
        ap.error(f"--original is not a file: {a.original}")
    var = dict((k, float(v)) for k, v in (kv.split("=") for kv in a.variations.split(","))) if a.variations else None
    res = style_audit(a.font, a.original, var)
    txt = json.dumps(res, ensure_ascii=False, indent=1)
    if a.out:
        a.out.write_text(txt, encoding="utf-8")
    else:
        print(txt)
    if not a.original:
        print("no --original given: nothing to compare with, measurements only", file=sys.stderr)
    print(f"{len(res['style_mismatches'])} style mismatch(es), {len(res['style_advisory'])} advisory, {len(res['style_notes'])} note(s) in the JSON", file=sys.stderr)
    if a.original:
        print(f"{len(res['style_compared'])} added mark(s) compared", file=sys.stderr)
    for name, case, why in res["style_not_compared"]:
        print(f"  not compared {name} ({case}): {why}", file=sys.stderr)
    for code, case, detail in res["style_mismatches"]:
        print(f"  MISMATCH {code} ({issue_of(code)}): {detail}", file=sys.stderr)
    for code, case, detail in res["style_advisory"]:
        print(f"  advisory {code}: {detail}", file=sys.stderr)


if __name__ == "__main__":
    main()
