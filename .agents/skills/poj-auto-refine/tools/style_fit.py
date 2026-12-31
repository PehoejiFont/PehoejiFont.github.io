#!/usr/bin/env python3
"""
style_fit.py — Draw the added POJ marks in the design the font uses for its own accents, case by case.

A build that derives the tone-8 bar, the macron, the breve and the dot from one stem weight and one drawing gets
ordinary text faces right and display faces wrong: thin single lines on capitals whose own acute beside them is a
double line twice the size (Zen Tokyo Zoo), a hairline macron beside wedge accents (Halant), a bar three times as
tall as the accents of a script face, a round dot in a face of square dots.

This step measures the font's own marks in the ORIGINAL font with style_check.py (acute / grave, tilde, the dot
accent, the hyphen; lowercase and capitals apart) and changes every ADDED mark that does not follow them:

  lines    bar / macron drawn in as many parallel strokes as the own acute / grave of that case, same stroke, same gap
  case     where the font draws its capital accents at least 1.6x its lowercase ones: capital bar as tall as the
           capital acute, capital macron and breve scaled like the capital tilde
  weight   bar / macron lighter than 0.8x the middle of the own acute / grave (a macron may be as light as the own
           hyphen) or heavier than 1.3x its thickest part: scaled to that weight, length and terminals kept
  height   bar more than 2x as tall as the own acute / grave of its case (1.5x in a face with capital-size accents):
           shortened to 1.6x, never below 2.4x its own thickness or 12% of the em, so that it still reads as a line
  dot      U+0358 dot solid where the own dot is hollow (or the reverse), or round where the own dot is square /
           diamond: replaced by the font's own dot outline at the same size and centre (a font without any dot
           on a letter is compared with its full stop for hollow against solid only)
  double   double acute with fewer strokes than two own acutes of its case, or of another size: two copies of the
           font's own acute of that case, side by side
  below    U+0324 dots solid where the own diaeresis of that case is hollow (or the reverse): the own diaeresis

Capitals that need another drawing than the lowercase get their own glyph (`<mark>.case`); every added capital
composite is re-pointed to it with the same centre and the same bottom line. Marks the original font already had are
never touched. Only TrueType (glyf) fonts; pixel faces and textured marks are left to style_check.py and the eye.

Usage:  style_fit.py BUILT OUT --original ORIGINAL [--report report.json] [--variations wght=400,...]
Prints one JSON line: {"style_fit": "ok" | "nothing to do" | "skipped: <why>", "changed": {...}, "left": {...}}
"""
import argparse
import copy
import json
import sys
import unicodedata as ud
from pathlib import Path

from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import style_check as sc  # noqa: E402

K = 0.5522847498
BAR_FIT = 1.6           # a shortened bar is this many times the own acute / grave height
BAR_MIN_ASPECT = 2.4    # ... and at least this many times as tall as thick
BAR_MIN_EM = 0.12       # ... and at least this share of the em
TALL_IN_CASE_FACE = 1.5  # in a face with capital-size accents, a bar above this band is shortened
BAR_KEEP_ASPECT = 2.0    # a bar made heavier keeps at least this length / thickness
FACTOR_MIN, FACTOR_MAX = 0.55, 1.8   # no weight change beyond these in one step


# --- drawing ---------------------------------------------------------------------------------------------------
def _rect(pen, x0, y0, x1, y1, rounded):
    """One stroke: a rectangle, or a pill when the font's own strokes end round."""
    w, h = x1 - x0, y1 - y0
    r = min(w, h) / 2.0
    if not rounded or r < 2:
        pen.moveTo((x0, y0)); pen.lineTo((x0, y1)); pen.lineTo((x1, y1)); pen.lineTo((x1, y0)); pen.closePath()
        return
    if h >= w:   # upright pill
        pen.moveTo((x0, y0 + r))
        pen.lineTo((x0, y1 - r))
        pen.curveTo((x0, y1 - r + K * r), (x0 + r - K * r, y1), (x0 + r, y1))
        pen.curveTo((x0 + r + K * r, y1), (x1, y1 - r + K * r), (x1, y1 - r))
        pen.lineTo((x1, y0 + r))
        pen.curveTo((x1, y0 + r - K * r), (x0 + r + K * r, y0), (x0 + r, y0))
        pen.curveTo((x0 + r - K * r, y0), (x0, y0 + r - K * r), (x0, y0 + r))
    else:        # lying pill
        pen.moveTo((x0 + r, y0))
        pen.curveTo((x0 + r - K * r, y0), (x0, y0 + r - K * r), (x0, y0 + r))
        pen.curveTo((x0, y0 + r + K * r), (x0 + r - K * r, y1), (x0 + r, y1))
        pen.lineTo((x1 - r, y1))
        pen.curveTo((x1 - r + K * r, y1), (x1, y0 + r + K * r), (x1, y0 + r))
        pen.curveTo((x1, y0 + r - K * r), (x1 - r + K * r, y0), (x1 - r, y0))
        pen.lineTo((x0 + r, y0))
    pen.closePath()


def draw_strokes(glyf_set, n, stroke, gap, length, cx, y0, upright, rounded):
    """n parallel strokes; upright: side by side, each `length` tall; else stacked, each `length` wide."""
    tt = TTGlyphPen(glyf_set)
    pen = Cu2QuPen(tt, 1.0, reverse_direction=False)
    total = n * stroke + (n - 1) * gap
    for i in range(n):
        if upright:
            x = cx - total / 2.0 + i * (stroke + gap)
            _rect(pen, round(x), round(y0), round(x + stroke), round(y0 + length), rounded)
        else:
            y = y0 + i * (stroke + gap)
            _rect(pen, round(cx - length / 2.0), round(y), round(cx + length / 2.0), round(y + stroke), rounded)
    return tt.glyph()


def draw_breve(glyf_set, width, height, stroke, cx, y0, rounded):
    """U-shaped breve: outer half ellipse minus inner one, open at the top."""
    tt = TTGlyphPen(glyf_set)
    pen = Cu2QuPen(tt, 1.0, reverse_direction=False)
    a, b = width / 2.0, float(height)
    ai, bi = max(1.0, a - stroke), max(1.0, b - stroke)
    top = y0 + b
    pen.moveTo((cx - a, top))
    if rounded:
        r = stroke / 2.0
        pen.curveTo((cx - a, top + K * r), (cx - a + r - K * r, top + r), (cx - a + r, top + r))
        pen.curveTo((cx - a + r + K * r, top + r), (cx - ai, top + K * r), (cx - ai, top))
    else:
        pen.lineTo((cx - ai, top))
    pen.curveTo((cx - ai, top - K * bi), (cx - K * ai, y0 + stroke), (cx, y0 + stroke))
    pen.curveTo((cx + K * ai, y0 + stroke), (cx + ai, top - K * bi), (cx + ai, top))
    if rounded:
        r = stroke / 2.0
        pen.curveTo((cx + ai, top + K * r), (cx + a - r - K * r, top + r), (cx + a - r, top + r))
        pen.curveTo((cx + a - r + K * r, top + r), (cx + a, top + K * r), (cx + a, top))
    else:
        pen.lineTo((cx + a, top))
    pen.curveTo((cx + a, top - K * b), (cx + K * a, y0), (cx, y0))
    pen.curveTo((cx - K * a, y0), (cx - a, top - K * b), (cx - a, top))
    pen.closePath()
    return tt.glyph()


def adjust_stroke(glyph, glyf, upright, thickness_factor=1.0, new_length=None):
    """A plain single stroke with another weight and / or length; its terminals keep their shape.

    Weight: the outline is scaled as a whole about the middle of its bottom edge (round ends stay round, cut ends keep
    their angle). Length: the far half of the outline is moved along the stroke, so only the straight middle grows or
    shrinks. Returns a new glyph, or None when the outline has no straight middle long enough to take the change."""
    g = copy.deepcopy(glyph)
    g.recalcBounds(glyf)
    if g.numberOfContours <= 0:
        return None
    co = g.coordinates
    x0, y0, x1, y1 = g.xMin, g.yMin, g.xMax, g.yMax
    cx = (x0 + x1) / 2.0
    length0 = (y1 - y0) if upright else (x1 - x0)
    thick0 = (x1 - x0) if upright else (y1 - y0)
    f = thickness_factor
    pts = [(cx + f * (x - cx), y0 + f * (y - y0)) for x, y in co]
    target = length0 if new_length is None else new_length
    d = f * length0 - target            # how much the scaled outline must lose (negative: gain) along the stroke
    if d > 0 and f * length0 - d < 1.15 * f * thick0 and upright:
        return None                     # nothing straight left: it would become a dot
    if upright:
        mid = y0 + f * length0 / 2.0
        lo = [p for p in pts if p[1] <= mid]
        hi = [p for p in pts if p[1] > mid]
        if not lo or not hi:
            return None
        if d > 0 and min(p[1] for p in hi) - d < max(p[1] for p in lo) - 0.5 and (min(p[1] for p in hi) - max(p[1] for p in lo)) < d:
            return None                 # the two ends would fold into each other
        slope = ((sum(p[0] for p in hi) / len(hi)) - (sum(p[0] for p in lo) / len(lo))) / \
                max(1e-6, (sum(p[1] for p in hi) / len(hi)) - (sum(p[1] for p in lo) / len(lo)))
        if abs(slope) < 0.02:
            slope = 0.0
        pts = [(x - d * slope, y - d) if y > mid else (x, y) for x, y in pts]
    else:
        mid = cx
        left = [p for p in pts if p[0] < mid]
        right = [p for p in pts if p[0] >= mid]
        if not left or not right:
            return None
        if d > 0 and (min(p[0] for p in right) - max(p[0] for p in left)) < d:
            return None
        pts = [(x + d / 2.0, y) if x < mid else (x - d / 2.0, y) for x, y in pts]
    for i, (x, y) in enumerate(pts):
        co[i] = (int(round(x)), int(round(y)))
    g.recalcBounds(glyf)
    return g


# --- helpers ---------------------------------------------------------------------------------------------------
def _bounds(font, name):
    g = font["glyf"][name]
    g.recalcBounds(font["glyf"])
    if g.numberOfContours == 0:
        return None
    return (g.xMin, g.yMin, g.xMax, g.yMax)


def _base_cp(font, name, rev, depth=0):
    """Code point of the letter a composite stands on (first component, followed down)."""
    g = font["glyf"][name]
    if name in rev:
        return rev[name]
    if g.isComposite() and depth < 6:
        return _base_cp(font, g.components[0].glyphName, rev, depth + 1)
    return None


def _mark_glyph_of(face, font, base, cp):
    """(mark glyph, composite glyph or None) of the built cluster base + cp."""
    gl, _ = face.shape(ud.normalize("NFC", base + chr(cp)))
    order = font.getGlyphOrder()
    names = [order[g[0]] for g in gl]
    if len(names) == 2:
        return names[1], None
    if len(names) == 1 and font["glyf"][names[0]].isComposite():
        comps = font["glyf"][names[0]].components
        if len(comps) == 2:
            return comps[1].glyphName, names[0]
    return None, None


def _lean(glyph, glyf, upright):
    """Sideways drift of a stroke per unit of length, from the centres of its two halves."""
    g = copy.deepcopy(glyph)
    g.recalcBounds(glyf)
    pts = list(g.coordinates)
    k = 1 if upright else 0
    mid = ((g.yMin + g.yMax) if upright else (g.xMin + g.xMax)) / 2.0
    lo, hi = [p for p in pts if p[k] <= mid], [p for p in pts if p[k] > mid]
    if not lo or not hi:
        return 0.0
    c = lambda ps, i: sum(p[i] for p in ps) / len(ps)
    return (c(hi, 1 - k) - c(lo, 1 - k)) / max(1e-6, c(hi, k) - c(lo, k))


def _variants_of(font, orig_names, rev, mark, case, upright):
    """Other added glyphs that draw the same mark for the same case as `mark`: forms cut shorter for a tall neighbour
    (`.h395`, `.low90`), narrow forms for i. Found by use, not by name: one plain stroke of similar thickness and the
    same lean that added composites of that case, and of no other, carry. In a font with glyph names the name must
    also begin like the mark's."""
    glyf = font["glyf"]
    mb = _bounds(font, mark)
    if mb is None or glyf[mark].numberOfContours != 1:
        return []
    side = lambda b: ((b[2] - b[0]), (b[3] - b[1])) if upright else ((b[3] - b[1]), (b[2] - b[0]))
    m_thick, m_len = side(mb)
    m_lean = _lean(glyf[mark], glyf, upright)
    root = mark.split(".")[0]
    users = {}
    for gname in glyf.keys():
        g = glyf[gname]
        if gname in orig_names or not g.isComposite():
            continue
        bcp = _base_cp(font, gname, rev)
        for c in g.components[1:]:
            users.setdefault(c.glyphName, []).append(bcp is not None and chr(bcp).isupper())
    out = []
    for vname, ups in users.items():
        g = glyf[vname]
        if vname == mark or vname in orig_names or g.isComposite() or g.numberOfContours != 1:
            continue
        if any(ups) != (case == "upper") or not all(u == ups[0] for u in ups):
            continue
        if not vname.startswith("glyph") and not root.startswith("glyph") and not vname.startswith(root):
            continue
        thick, length = side(_bounds(font, vname))
        if not (0.6 * m_thick <= thick <= 1.6 * m_thick) or length < (1.25 if upright else 1.5) * thick:
            continue
        if abs(_lean(g, glyf, upright) - m_lean) > 0.12:
            continue
        out.append(vname)
    return sorted(out)


def _new_glyph_name(glyf, mark):
    target, k = mark + ".case", 1
    while target in glyf.keys():
        k += 1
        target = f"{mark}.case{k}"
    return target


def _add_glyph(font, name, glyph, like):
    font.setGlyphOrder(font.getGlyphOrder() + [name])
    font["glyf"][name] = glyph
    font["hmtx"][name] = (font["hmtx"][like][0], 0)
    if "GDEF" in font and font["GDEF"].table.GlyphClassDef:
        cd = font["GDEF"].table.GlyphClassDef.classDefs
        if like in cd:
            cd[name] = cd[like]
    if "vmtx" in font:
        font["vmtx"][name] = font["vmtx"][like]


def _contours_of(gs, name):
    """Decomposed outline of a glyph as a list of contours, each a list of (pen operation, arguments)."""
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    rec = DecomposingRecordingPen(gs)
    gs[name].draw(rec)
    out, cur = [], []
    for op, args in rec.value:
        cur.append((op, args))
        if op in ("closePath", "endPath"):
            out.append(cur)
            cur = []
    return out


def _cbox(contour):
    pts = [p for _op, args in contour for p in args if p is not None]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def _own_mark_contours(orig, variations, pairs, want):
    """Outline of a mark the font draws itself: the contours a precomposed letter has and its bare letter has not.
    `want` is that mark as style_check.py measured it; what is lifted must have its size, or it is not the mark
    (in a face of several layers the shadow of the letter is left over as well)."""
    cmap = orig.getBestCmap() or {}
    gs = orig.getGlyphSet(location=variations) if (variations and "fvar" in orig) else orig.getGlyphSet()
    slack = 0.02 * orig["head"].unitsPerEm
    for comp_cp, base_cp in pairs:
        if comp_cp in cmap and base_cp in cmap:
            cc, bc = _contours_of(gs, cmap[comp_cp]), _contours_of(gs, cmap[base_cp])
            rest = _minus(cc, bc)
            if rest is None or not (1 <= len(rest) <= 6):
                continue
            boxes = [_cbox(c) for c in rest]
            w = max(q[2] for q in boxes) - min(q[0] for q in boxes)
            h = max(q[3] for q in boxes) - min(q[1] for q in boxes)
            if abs(w - want["w"]) <= max(slack, 0.2 * want["w"]) and abs(h - want["h"]) <= max(slack, 0.2 * want["h"]):
                return rest, cmap[comp_cp]
    return None, None


def _minus(cc, bc):
    """Contours of the precomposed letter `cc` that are not the bare letter `bc`, which may sit at another x or y.
    None when the bare letter is not found in it."""
    cc = [c for c in cc if any(args for _o, args in c)]
    boxes = [_cbox(c) for c in bc if c and any(args for _o, args in c)]
    if not boxes or not cc:
        return None
    cbox = [_cbox(c) for c in cc]
    big = max(boxes, key=lambda q: (q[2] - q[0]) * (q[3] - q[1]))
    cand = {}
    for q in cbox:
        if abs((q[2] - q[0]) - (big[2] - big[0])) <= 2 and abs((q[3] - q[1]) - (big[3] - big[1])) <= 2:
            d = (q[0] - big[0], q[1] - big[1])
            cand.setdefault((round(d[0]), round(d[1])), d)
    cand.pop((0, 0), None)
    # nearest first, and only a few: in a pixel face every cell has the size of the letter's largest contour
    shifts = [(0.0, 0.0)] + sorted(cand.values(), key=lambda d: abs(d[0]) + abs(d[1]))[:sc.MAX_SHIFTS]
    grid = {}
    for bb in boxes:
        grid.setdefault((int(bb[0] // 8), int(bb[1] // 8)), []).append(bb)

    def found(q, dx, dy):
        x0, y0 = q[0] - dx, q[1] - dy
        gx, gy = int(x0 // 8), int(y0 // 8)
        for ax in (gx - 1, gx, gx + 1):
            for ay in (gy - 1, gy, gy + 1):
                for bb in grid.get((ax, ay), ()):
                    if (abs(x0 - bb[0]) <= 2 and abs(q[2] - dx - bb[2]) <= 2
                            and abs(y0 - bb[1]) <= 2 and abs(q[3] - dy - bb[3]) <= 2):
                        return True
        return False

    best = None
    for dx, dy in shifts:
        rest = [c for c, q in zip(cc, cbox) if not found(q, dx, dy)]
        if best is None or len(rest) < len(best):
            best = rest
    return best if len(best) < len(cc) else None


def _flat(contours):
    pen = sc._Flat(steps=8)
    for c in contours:
        for op, args in c:
            getattr(pen, op)(*args)
    return pen.contours


def _glyph_from(items, reverse):
    """TrueType glyph from [(contours, affine)], contours as recorded pen operations."""
    tt = TTGlyphPen(None)
    cu = Cu2QuPen(tt, 0.5, reverse_direction=reverse)
    for contours, t in items:
        pen = TransformPen(cu, t)
        for c in contours:
            for op, args in c:
                getattr(pen, op)(*args)
    return tt.glyph()


ACUTE_PAIRS = {"lower": ((0xE1, 0x61), (0xE9, 0x65), (0xF3, 0x6F), (0xFA, 0x75)),
               "upper": ((0xC1, 0x41), (0xC9, 0x45), (0xD3, 0x4F), (0xDA, 0x55))}
DIERESIS_PAIRS = {"lower": ((0xE4, 0x61), (0xF6, 0x6F), (0xFC, 0x75), (0xEB, 0x65)),
                  "upper": ((0xC4, 0x41), (0xD6, 0x4F), (0xDC, 0x55), (0xCB, 0x45))}


def _own_dot_glyph(orig, built_font, size, centre, variations=None, want=None):
    """The font's own dot as a TrueType glyph centred on `centre`, with the silhouette area of a round dot of
    diameter `size`. Taken from where the font really draws a dot accent (ė, ż, ċ, ġ, then the dot of i), because
    the full stop may be another shape; only then from the spacing dot accent or the full stop."""
    import math
    from fontTools.pens.areaPen import AreaPen
    cmap = orig.getBestCmap() or {}
    gs = orig.getGlyphSet(location=variations) if (variations and "fvar" in orig) else orig.getGlyphSet()
    k = built_font["head"].unitsPerEm / orig["head"].unitsPerEm
    found, src = None, None
    for comp_cp, base_cp in ((0x117, 0x65), (0x17C, 0x7A), (0x10B, 0x63), (0x121, 0x67), (0x69, 0x131)):
        if comp_cp in cmap and base_cp in cmap:
            rest = _minus(_contours_of(gs, cmap[comp_cp]), _contours_of(gs, cmap[base_cp]))
            if rest is not None and 1 <= len(rest) <= 3:
                boxes = [_cbox(c) for c in rest]
                w = max(q[2] for q in boxes) - min(q[0] for q in boxes)
                h = max(q[3] for q in boxes) - min(q[1] for q in boxes)
                slack = 0.02 * orig["head"].unitsPerEm
                if want and not (abs(w - want["w"]) <= max(slack, 0.25 * want["w"])
                                 and abs(h - want["h"]) <= max(slack, 0.25 * want["h"])):
                    continue                   # not the dot that was measured: a layer or a piece of the letter
                found, src = rest, cmap[comp_cp]
                break
    if found is None:
        # one dot of the font's own diaeresis: the accent dot of a font that sets no dot accent on a letter
        for comp_cp, base_cp in ((0xE4, 0x61), (0xF6, 0x6F), (0xEB, 0x65), (0xC4, 0x41), (0xD6, 0x4F)):
            if comp_cp in cmap and base_cp in cmap:
                rest = _minus(_contours_of(gs, cmap[comp_cp]), _contours_of(gs, cmap[base_cp]))
                if rest is None or not 2 <= len(rest) <= 6:
                    continue
                boxes = [_cbox(c) for c in rest]
                mid = (min(q[0] for q in boxes) + max(q[2] for q in boxes)) / 2.0
                one = [c for c, q in zip(rest, boxes) if (q[0] + q[2]) / 2.0 < mid]
                if not one or len(one) == len(rest):
                    continue
                boxes = [_cbox(c) for c in one]
                w = max(q[2] for q in boxes) - min(q[0] for q in boxes)
                h = max(q[3] for q in boxes) - min(q[1] for q in boxes)
                slack = 0.02 * orig["head"].unitsPerEm
                if want and not (abs(w - want["w"]) <= max(slack, 0.25 * want["w"])
                                 and abs(h - want["h"]) <= max(slack, 0.25 * want["h"])):
                    continue
                found, src = one, cmap[comp_cp]
                break
    if found is None:
        for cp in (0x2D9, 0x307, 0x2E):
            if cp in cmap:
                cc = [c for c in _contours_of(gs, cmap[cp]) if any(args for _o, args in c)]
                if 1 <= len(cc) <= 3:
                    boxes = [_cbox(c) for c in cc]
                    w = max(q[2] for q in boxes) - min(q[0] for q in boxes)
                    h = max(q[3] for q in boxes) - min(q[1] for q in boxes)
                    if want and not (0.75 <= (w / max(h, 1e-6)) / (want["w"] / max(want["h"], 1e-6)) <= 1.33):
                        continue               # another shape than the dot the font puts on its letters
                    found, src = cc, cmap[cp]
                    break
    if not found:
        return None, None
    areas = []
    for c in found:
        ap = AreaPen(gs)
        for op, args in c:
            getattr(ap, op)(*args)
        areas.append(abs(ap.value))
    if max(areas) <= 0:
        return None, None
    s = size / math.sqrt(4 * max(areas) / math.pi)
    boxes = [_cbox(c) for c in found]
    ocx = (min(b[0] for b in boxes) + max(b[2] for b in boxes)) / 2.0
    ocy = (min(b[1] for b in boxes) + max(b[3] for b in boxes)) / 2.0
    tt = TTGlyphPen(None)
    pen = TransformPen(Cu2QuPen(tt, 0.5, reverse_direction=("glyf" not in orig)),
                       (s, 0, 0, s, centre[0] - s * ocx, centre[1] - s * ocy))
    for c in found:
        for op, args in c:
            getattr(pen, op)(*args)
    g = tt.glyph()
    return (g, src) if g.numberOfContours > 0 else (None, None)


# --- the step --------------------------------------------------------------------------------------------------
def apply(built_path, out_path, orig_path, variations=None):
    font = TTFont(str(built_path))
    if "glyf" not in font:
        return {"style_fit": "skipped: not a TrueType (glyf) font"}
    orig = TTFont(str(orig_path), lazy=True)
    orig_names = set(orig.getGlyphOrder())
    if variations is None:
        variations = sc.auto_variations(built_path, orig_path)
    bface, oface = sc.Face(built_path), sc.Face(orig_path, variations)
    data = sc.collect(bface, oface)
    upm = data["upm"]
    glyf, hmtx = font["glyf"], font["hmtx"]
    rev = {}
    for cp, n in (font.getBestCmap() or {}).items():
        rev.setdefault(n, cp)
    lo, up = data["own"]["lower"], data["own"]["upper"]
    scales = [max(up[k]["w"], up[k]["h"]) / max(lo[k]["w"], lo[k]["h"]) for k in ("acute", "grave", "circumflex", "tilde")
              if k in lo and k in up and max(lo[k]["w"], lo[k]["h"]) > 0]
    own_scale = sc._median(scales) if len(scales) >= 2 else None
    case_face = own_scale is not None and own_scale >= sc.CASE_SCALE_HARD
    pristine = {}
    report, left, touched = {}, {}, set()
    hyphen = data["glyphs"].get("hyphen")

    def pristine_glyph(name):
        if name not in pristine:
            pristine[name] = copy.deepcopy(glyf[name])
        return pristine[name]

    plans = {}   # (case, name) -> (mark glyph, new glyph, detail)
    for case, base in (("lower", "a"), ("upper", "A")):
        own, built = data["own"][case], data["built"][case]
        straight = [own[k] for k in ("acute", "grave") if k in own]
        if not straight or any(sc._pixel(m) for m in straight):
            continue
        if max(m["contours"] for m in straight) > 6:
            continue   # textured drawing: no stroke bundle to copy
        n = int(sc._median([m["lines"] for m in straight]))
        fill = sc._median([m["fill"] for m in straight])
        stroke = sc._median([m["stroke"] for m in straight])
        env = sc._median([m["envelope"] for m in straight])
        s90 = sc._median([m["stroke90"] for m in straight]) or env
        multi = n >= 2 and fill <= 0.86
        gap = (env - n * stroke) / (n - 1) if multi else 0.0
        if multi and gap < 0.15 * stroke:
            multi, n = False, 1
        rounded = (sc._median([m["sharp"] for m in straight if m.get("sharp") is not None]) or 1.0) < 0.3
        hs = sorted(m["h"] for m in straight if m["h"] >= 0.03 * upm)
        ref_h = (hs[0] if hs[-1] > 1.5 * hs[0] else sum(hs) / len(hs)) if hs else None
        band_h = max(m["h"] for m in straight)
        big = case == "upper" and case_face
        for name in ("bar", "macron", "breve"):
            m = built.get(name)
            if not m or not m.get("added") or m["contours"] > 6:
                continue
            cp = sc.MARKS[name][0]
            mark, _comp = _mark_glyph_of(bface, font, base, cp)
            if not mark or mark in orig_names or glyf[mark].isComposite():
                continue
            src = pristine_glyph(mark)
            lc = data["built"]["lower"].get(name)
            want_lines = name != "breve" and multi and m["lines"] < n and m["fill"] >= 0.93
            size_now = max(m["w"], m["h"]) / max(lc["w"], lc["h"]) if lc else 1.0
            want_size = big and lc is not None and size_now < 0.8 * own_scale
            ob = _bounds(font, mark)
            cx, y0 = (ob[0] + ob[2]) / 2.0, ob[1]
            new, detail, variant = None, None, None
            if want_lines or want_size:
                if name == "bar":
                    height = band_h if (want_size or (want_lines and m["h"] < 0.9 * band_h and case == "upper")) else m["h"]
                    if case == "lower" and ref_h and m["h"] > (TALL_IN_CASE_FACE if case_face else sc.BAND_HIGH_ADV) * ref_h:
                        height = max(BAR_FIT * ref_h, BAR_MIN_ASPECT * stroke, BAR_MIN_EM * upm)
                    k, t = (n, stroke) if multi else (1, max(stroke, m["stroke"]))
                    new = draw_strokes(glyf, k, t, gap, height, cx, y0, True, rounded)
                    detail = {"why": "lines" if want_lines else "case", "lines": k, "stroke": round(t), "gap": round(gap), "height": round(height)}
                    variant = lambda vb, _g, k=k, t=t, gap=gap, height=height, rounded=rounded: draw_strokes(
                        glyf, k, t, gap, min(vb[3] - vb[1], height), (vb[0] + vb[2]) / 2.0, vb[1], True, rounded)
                elif name == "macron":
                    width = m["w"]
                    if want_size:
                        width = m["w"] * (up["tilde"]["w"] / lo["tilde"]["w"] if ("tilde" in lo and "tilde" in up and lo["tilde"]["w"] > 0) else own_scale)
                    k, t = (n, stroke) if multi else (1, m["stroke"])
                    new = draw_strokes(glyf, k, t, gap, width, cx, y0, False, rounded)
                    detail = {"why": "lines" if want_lines else "case", "lines": k, "stroke": round(t), "gap": round(gap), "width": round(width)}
                    variant = lambda vb, _g, k=k, t=t, gap=gap, s=width / max(1.0, m["w"]), rounded=rounded: draw_strokes(
                        glyf, k, t, gap, (vb[2] - vb[0]) * s, (vb[0] + vb[2]) / 2.0, vb[1], False, rounded)
                else:
                    s = (up["tilde"]["w"] / lo["tilde"]["w"]) if ("tilde" in lo and "tilde" in up and lo["tilde"]["w"] > 0) else own_scale
                    t = up["tilde"]["stroke"] if "tilde" in up else m["stroke"]
                    width, height = m["w"] * s, min(m["h"] * s, band_h)
                    new = draw_breve(glyf, width, height, t, cx, y0, (m.get("sharp") or 1.0) < 0.3)
                    detail = {"why": "case", "stroke": round(t), "width": round(width), "height": round(height)}
            elif name in ("bar", "macron") and m["lines"] == 1 and m["contours"] == 1:
                f, new_len, why = 1.0, None, []
                thk, own_thk = sc.thickness(m), sc._median([sc.thickness(x) for x in straight])
                own_thin = sc._median([sc.thickness(x, "thin") for x in straight])
                sure = all(sc.exact(x) for x in straight) and sc.exact(m)
                if sure and thk and own_thk and own_thin:
                    r_min, r_max, goal = own_thin, max(own_thk, s90), own_thk
                    if name == "macron" and hyphen and hyphen.get("lines") == 1 and hyphen["w"] > 1.5 * hyphen["h"]:
                        r_min, r_max, goal = min(r_min, hyphen["h"]), max(r_max, hyphen["h"]), min(goal, hyphen["h"])
                    if thk / r_min < sc.WEIGHT_LOW_ADV:
                        f = goal / thk; why.append("weight")   # the middle of the own stroke
                    elif thk / r_max > sc.WEIGHT_HIGH_ADV:
                        f = r_max / thk; why.append("weight")
                    f = min(FACTOR_MAX, max(FACTOR_MIN, f))
                thk = thk or m["envelope"]
                if name == "bar":
                    limit = (TALL_IN_CASE_FACE if case_face else sc.BAND_HIGH_ADV) * ref_h if ref_h else None
                    if limit and m["h"] > limit:
                        new_len = min(m["h"], max(BAR_FIT * ref_h, BAR_MIN_ASPECT * f * thk, BAR_MIN_EM * upm))
                        if new_len < 0.97 * m["h"]:
                            why.append("height")
                        else:
                            new_len = None
                    # a heavier bar must stay a bar: lengthen it inside the band, and cap the weight where it cannot
                    length = new_len or m["h"]
                    if f > 1.0 and length < BAR_KEEP_ASPECT * f * thk:
                        room = max(length, min(BAR_KEEP_ASPECT * f * thk, limit or length))
                        if room > 1.03 * length:
                            new_len = length = room
                            if "height" not in why:
                                why.append("height")
                        f = max(1.0, min(f, length / (BAR_KEEP_ASPECT * thk)))
                        if f <= 1.03:
                            f = 1.0
                            why = [w for w in why if w != "weight"]
                if why:
                    new = adjust_stroke(src, glyf, name == "bar", f, new_len)
                    if new is None:
                        left[f"{name} ({case})"] = "outline has no straight middle to take the change"
                    else:
                        detail = {"why": "+".join(why), "thickness": round(f * thk),
                                  "length": round(new_len if new_len else (m["h"] if name == "bar" else m["w"]))}

                        def variant(vb, g, f=f, new_len=new_len, up=(name == "bar"), new=new):
                            # a shorter bar keeps its length (it was cut for a neighbour); a taller one takes the new drawing
                            if up and new_len and vb[3] - vb[1] > 1.02 * new_len:
                                v = copy.deepcopy(new)
                                v.recalcBounds(glyf)
                                dx, dy = round((vb[0] + vb[2]) / 2.0 - (v.xMin + v.xMax) / 2.0), round(vb[1] - v.yMin)
                                v.coordinates.translate((dx, dy))
                                v.recalcBounds(glyf)
                                return v
                            return adjust_stroke(g, glyf, up, f, None) if abs(f - 1.0) > 0.03 else None
            if new is not None:
                plans[(case, name)] = (mark, new, detail, ob, variant)

    # write the plans: lowercase in place; capitals in place when they have their own glyph, else in a .case glyph
    siblings = {(case, name): _variants_of(font, orig_names, rev, plan[0], case, name == "bar")
                for (case, name), plan in plans.items() if plan[4] and name in ("bar", "macron")}
    for (case, name), (mark, new, detail, ob, variant) in sorted(plans.items()):
        cp = sc.MARKS[name][0]
        lower_mark, _ = _mark_glyph_of(bface, font, "a", cp)
        _um, ucomp = _mark_glyph_of(bface, font, "A", cp)
        target = mark
        if case == "upper" and mark == lower_mark:
            if ucomp is None:
                left[f"{name} (upper)"] = "capitals use the lowercase mark glyph through GPOS: no separate drawing possible"
                continue
            target = _new_glyph_name(glyf, mark)
            _add_glyph(font, target, new, mark)
        else:
            glyf[target] = new
        nb = _bounds(font, target)
        hmtx[target] = (hmtx[target][0], nb[0])
        touched.add(target)
        if target != mark:
            dx, dy = round((ob[0] + ob[2]) / 2.0 - (nb[0] + nb[2]) / 2.0), round(ob[1] - nb[1])
            for gname in list(glyf.keys()):
                if gname in orig_names:
                    continue
                g = glyf[gname]
                if not g.isComposite():
                    continue
                bcp = _base_cp(font, gname, rev)
                if bcp is None or not chr(bcp).isupper():
                    continue
                for c in g.components[1:]:
                    if c.glyphName == mark:
                        c.glyphName = target
                        c.x, c.y = c.x + dx, c.y + dy
                        touched.add(gname)
        report[f"{name} ({case})"] = dict(detail, glyph=target)
        # the other glyphs of this mark in the same case (cut shorter for a neighbour, narrow for i) follow, so that
        # one case does not end up with bars of two heights or weights
        done = []
        for vname in siblings.get((case, name), []):
            if vname in touched or vname == target:
                continue
            g = variant(_bounds(font, vname), pristine_glyph(vname))
            if g is None:
                continue
            glyf[vname] = g
            touched.add(vname)
            done.append(vname)
        if done:
            report[f"{name} ({case})"]["variants"] = done
    # a lowercase mark changed in place while the capitals share its glyph and wanted no change: keep theirs
    for (case, name), (mark, new, detail, ob, _variant) in sorted(plans.items()):
        if case != "lower" or ("upper", name) in plans:
            continue
        cp = sc.MARKS[name][0]
        umark, ucomp = _mark_glyph_of(bface, font, "A", cp)
        if umark != mark or ucomp is None or f"{name} (lower)" not in report:
            continue
        if detail.get("why") in ("weight",):
            continue   # the same weight serves both cases
        keep = _new_glyph_name(glyf, mark)
        _add_glyph(font, keep, copy.deepcopy(pristine[mark]), mark)
        kb = _bounds(font, keep)
        hmtx[keep] = (hmtx[keep][0], kb[0])
        for gname in list(glyf.keys()):
            if gname in orig_names:
                continue
            g = glyf[gname]
            if not g.isComposite():
                continue
            bcp = _base_cp(font, gname, rev)
            if bcp is None or not chr(bcp).isupper():
                continue
            for c in g.components[1:]:
                if c.glyphName == mark:
                    c.glyphName = keep
                    touched.add(gname)
        report[f"{name} (upper)"] = {"why": "kept as it was", "glyph": keep}

    # the dot above right: the font's own dot where ours is another kind of dot
    for case in ("lower", "upper"):
        d = data["built"][case].get("dot0358")
        if not d or not d.get("added") or case == "upper" and "dot (lower)" in report:
            continue
        rname, own = sc.dot_reference(data["own"], data["glyphs"], case)   # the same dot style_check.py compares with
        if not own or d.get("solid") is None or sc._pixel(own) or d["contours"] > 6 or own["contours"] > 6:
            continue
        hollow_mismatch = (own["solid"] < sc.SOLID_HOLLOW) != (d["solid"] < sc.SOLID_HOLLOW)
        shape_mismatch = (rname != "full stop" and min(own["solid"], d["solid"]) >= 0.9
                          and abs((own.get("boxfill") or 0) - (d.get("boxfill") or 0)) > sc.BOXFILL_GAP)
        if not hollow_mismatch and not shape_mismatch:
            continue
        if rname != "full stop" and any(
                (alt["solid"] < sc.SOLID_HOLLOW) == (d["solid"] < sc.SOLID_HOLLOW)
                and not (min(alt["solid"], d["solid"]) >= 0.9 and abs((alt.get("boxfill") or 0) - (d.get("boxfill") or 0)) > sc.BOXFILL_GAP)
                for _n, alt in sc.dot_alternatives(data["own"], case, data["glyphs"])):
            continue   # it follows one dot of the font's own diaeresis: as good a model as the dot of i
        o = "o" if case == "lower" else "O"
        mark, _comp = _mark_glyph_of(bface, font, o, 0x358)
        if not mark or mark in orig_names or glyf[mark].isComposite() or mark in touched:
            continue
        ob = _bounds(font, mark)
        size = max(ob[2] - ob[0], ob[3] - ob[1])
        new, src_name = _own_dot_glyph(orig, font, d.get("diam") or size, ((ob[0] + ob[2]) / 2.0, (ob[1] + ob[3]) / 2.0),
                                       variations, own if rname != "full stop" else None)
        if new is None:
            left[f"dot ({case})"] = "the original has no dot accent or full stop to copy"
            continue
        glyf[mark] = new
        nb = _bounds(font, mark)
        hmtx[mark] = (hmtx[mark][0], nb[0])
        touched.add(mark)
        report[f"dot ({case})"] = {"why": "hollow" if hollow_mismatch else "shape", "from": src_name, "glyph": mark}

    k_upm = upm / float(orig["head"].unitsPerEm)
    reverse = "glyf" not in orig

    def place(case, name, cp, base, new, ob, align):
        """Write `new` for the marks of `case`: in place, or as a .case glyph when the lowercase shares the glyph."""
        mark, _c = _mark_glyph_of(bface, font, base, cp)
        other, _c2 = _mark_glyph_of(bface, font, base.lower() if case == "upper" else base.upper(), cp)
        ucomp = _mark_glyph_of(bface, font, base.upper(), cp)[1]
        target = mark
        if mark == other:
            if case == "lower" or ucomp is None:
                # the other case keeps its drawing only when its clusters are composites that can be re-pointed
                if ucomp is None:
                    left[f"{name} ({case})"] = "both cases use one mark glyph through GPOS: no separate drawing possible"
                    return None
            if case == "upper":
                target = _new_glyph_name(glyf, mark)
                _add_glyph(font, target, new, mark)
            else:
                keep = _new_glyph_name(glyf, mark)
                _add_glyph(font, keep, copy.deepcopy(glyf[mark]), mark)
                kb = _bounds(font, keep)
                hmtx[keep] = (hmtx[keep][0], kb[0])
                _repoint(mark, keep, 0, 0)
                glyf[mark] = new
        else:
            glyf[target] = new
        nb = _bounds(font, target)
        hmtx[target] = (hmtx[target][0], nb[0])
        touched.add(target)
        if target != mark:
            dy = round(ob[3] - nb[3]) if align == "top" else round(ob[1] - nb[1])
            _repoint(mark, target, round((ob[0] + ob[2]) / 2.0 - (nb[0] + nb[2]) / 2.0), dy)
        return target

    def _repoint(old_name, new_name, dx, dy):
        for gname in list(glyf.keys()):
            if gname in orig_names:
                continue
            g = glyf[gname]
            if not g.isComposite():
                continue
            bcp = _base_cp(font, gname, rev)
            if bcp is None or not chr(bcp).isupper():
                continue
            for c in g.components[1:]:
                if c.glyphName == old_name:
                    c.glyphName = new_name
                    c.x, c.y = c.x + dx, c.y + dy
                    touched.add(gname)

    # the double acute: two of the font's own acutes of that case, side by side
    for case, base in (("lower", "a"), ("upper", "A")):
        own, built = data["own"][case], data["built"][case]
        da, ac = built.get("dblacute"), own.get("acute")
        if not da or not da.get("added") or not ac or sc._pixel(ac) or da["contours"] > 8 or ac["contours"] > 6:
            continue
        if not sc.exact(ac) or not sc.exact(da) or not ac["h"]:
            continue
        n = ac["lines"] if (ac["lines"] >= 2 and ac["fill"] <= 0.86) else 1
        r = da["h"] / ac["h"]
        few = n >= 2 and max(da["lines"], da.get("across") or 0) < 2 * n
        if not (few or r < sc.DBL_LOW_ADV or r > sc.DBL_HIGH_ADV):
            continue
        mark, _comp = _mark_glyph_of(bface, font, base, 0x30B)
        if not mark or mark in orig_names or glyf[mark].isComposite() or mark in touched:
            continue
        cont, src_name = _own_mark_contours(orig, variations, ACUTE_PAIRS[case], ac)
        if not cont:
            left[f"double acute ({case})"] = "the font's own acute cannot be lifted out of its letters"
            continue
        flat = [[(x * k_upm, y * k_upm) for x, y in c] for c in _flat(cont)]
        rows = sc.row_spans(flat, upm / 400.0)
        run = max((rw[-1][1] - rw[0][0]) for rw in rows if rw)
        strokes = sorted(x1 - x0 for rw in rows for x0, x1 in rw)
        thin = strokes[len(strokes) // 3] if strokes else run
        inner = [rw[i + 1][0] - rw[i][1] for rw in rows for i in range(len(rw) - 1)]
        gap = (2.4 * sorted(inner)[len(inner) // 2]) if inner else max(0.9 * thin, 0.02 * upm)
        dx = run + gap
        bb = sc.bbox(flat)
        ob = _bounds(font, mark)
        cx, y0 = (ob[0] + ob[2]) / 2.0, ob[1]
        ox, oy = cx - (bb[0] + bb[2]) / 2.0, y0 - bb[1]
        new = _glyph_from([(cont, (k_upm, 0, 0, k_upm, ox - dx / 2.0, oy)), (cont, (k_upm, 0, 0, k_upm, ox + dx / 2.0, oy))], reverse)
        target = place(case, "double acute", 0x30B, base, new, ob, "bottom")
        if target:
            report[f"double acute ({case})"] = {"why": "lines" if few else "case",
                                                "from": src_name, "offset": round(dx), "glyph": target}

    # the dots below: the font's own diaeresis of that case where ours is another kind of dot
    for case, base in (("lower", "o"), ("upper", "O")):
        own, built = data["own"][case], data["built"][case]
        b, ref = built.get("below0324"), own.get("dieresis")
        if not b or not b.get("added") or not ref or b.get("solid") is None or ref.get("solid") is None:
            continue
        if b.get("holes") is None or ref.get("holes") is None or bool(b["holes"]) == bool(ref["holes"]) \
                or b["contours"] > 6 or ref["contours"] > 6:
            continue
        mark, _comp = _mark_glyph_of(bface, font, base, 0x324)
        if not mark or mark in orig_names or glyf[mark].isComposite() or mark in touched:
            continue
        cont, src_name = _own_mark_contours(orig, variations, DIERESIS_PAIRS[case], ref)
        if not cont:
            left[f"dots below ({case})"] = "the font's own diaeresis cannot be lifted out of its letters"
            continue
        boxes = [_cbox(c) for c in cont]
        bx0, by1 = min(q[0] for q in boxes), max(q[3] for q in boxes)
        bx1 = max(q[2] for q in boxes)
        ob = _bounds(font, mark)
        cx = (ob[0] + ob[2]) / 2.0
        new = _glyph_from([(cont, (k_upm, 0, 0, k_upm, cx - k_upm * (bx0 + bx1) / 2.0, ob[3] - k_upm * by1))], reverse)
        target = place(case, "dots below", 0x324, base, new, ob, "top")
        if target:
            report[f"dots below ({case})"] = {"why": "hollow", "from": src_name, "glyph": target}

    if not report:
        return {"style_fit": "nothing to do", "left": left} if left else {"style_fit": "nothing to do"}
    # bounds and side bearings of everything that changed, and of the composites built on it
    changed = True
    while changed:
        changed = False
        for gname in glyf.keys():
            g = glyf[gname]
            if gname not in touched and g.isComposite() and any(c.glyphName in touched for c in g.components):
                touched.add(gname)
                changed = True
    for gname in touched:
        b = _bounds(font, gname)
        if b:
            hmtx[gname] = (hmtx[gname][0], b[0])
    if "vmtx" in font:
        # vertical setting: a glyph whose top moved keeps its vertical origin (top side bearing + yMax), so that a
        # letter with a redrawn mark stays on the line of the letters beside it
        before = TTFont(str(built_path), lazy=True)
        had, vmtx = set(before.getGlyphOrder()), font["vmtx"]
        for gname in touched:
            b = _bounds(font, gname)
            if not b or gname not in vmtx.metrics:
                continue
            src = gname if gname in had else next((n for n in (gname.rsplit(".case", 1)[0],) if n in had), None)
            if src is None or src not in before["vmtx"].metrics:
                continue
            og = before["glyf"][src]
            og.recalcBounds(before["glyf"])
            if og.numberOfContours == 0:
                continue
            vmtx[gname] = (vmtx[gname][0], before["vmtx"][src][1] + og.yMax - b[3])
    if "maxp" in font:
        font["maxp"].numGlyphs = len(font.getGlyphOrder())
    font.save(str(out_path))
    return {"style_fit": "ok", "own_case_scale": round(own_scale, 2) if own_scale else None, "changed": report,
            "left": left, "glyphs_touched": len(touched)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("built", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--original", type=Path, required=True, help="the untouched font the build started from")
    ap.add_argument("--variations", help="axis settings of the original when it is a variable font, e.g. wght=400")
    ap.add_argument("--report", type=Path)
    a = ap.parse_args()
    var = dict((k, float(v)) for k, v in (kv.split("=") for kv in a.variations.split(","))) if a.variations else None
    res = apply(a.built, a.out, a.original, var)
    if a.report:
        a.report.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
