#!/usr/bin/env python3
"""Redraw the added tone-8 bar (U+030D) after one of the font's own strokes, turned upright.

  bar_from_own.py IN OUT ORIGINAL [--source acute|"double acute"] [--turn rotate|shear] [--lean DEG]
                                  [--height 1.3] [--width 1.0] [--fit scale|trim]

A bar drawn as a plain rectangle or capsule stands out in a face whose own accents are wedges, brush strokes, beans or
pen strokes. This takes the font's own acute of each case (or one stroke of its own double acute, or, in a font without
accented letters, its spacing grave mirrored), turns its long axis upright with the upper end staying the upper end,
and sets it to --height times the height of the own acute. The new bar stands where the old one stood (same centre
line, same bottom line). All added bar glyphs (`.case` too, and those cut shorter for a tall neighbour, which never
get taller than they were), the composites built on them and any flattened copy of the old bar follow. Glyphs of the original font, GSUB and GPOS are not touched. It stops when the original has its
own U+030D or when the bar in IN is not one plain stroke.

  --turn   "rotate" the long axis upright (default), or "shear" so that level cuts stay level
  --lean   degrees the bar is left leaning to the right of upright (a slanted brush face)
  --height height of the bar / height of the own acute of the same case (1.3 reads as a short line without towering)
  --width  width factor on the turned stroke (below 1 for a slimmer bar)
  --fit    "scale" the whole stroke to the height (default), or "trim" its straight middle and keep both ends

Look at the result: a wedge turned upright must still read as a line and differ from the acute and grave at text
size (hb-view --font-size=24 on "á à a̍")."""
import argparse, json, math, sys
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphCoordinates
from fontTools.ttLib.tables.ttProgram import Program

BAR = 0x30D
SOURCE, TURN, LEAN, HEIGHT, WIDTH, FIT = "acute", "rotate", 0.0, 1.3, 1.0, "scale"   # set from the command line


def contours(font, name):
    """TrueType contours [[(x, y, on), ...], ...] of a glyph, components resolved."""
    glyf = font["glyf"]; co, ends, fl = glyf[name].getCoordinates(glyf); out, s = [], 0
    for e in ends:
        out.append([(float(co[i][0]), float(co[i][1]), fl[i] & 1) for i in range(s, e + 1)]); s = e + 1
    return out


def flat(contour, steps=10):
    pts, n = [], len(contour)
    for i, p in enumerate(contour):
        q = contour[(i + 1) % n]; pts.append(p)
        if not p[2] and not q[2]: pts.append(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, 1))
    k = next(i for i, p in enumerate(pts) if p[2]); pts = pts[k:] + pts[:k]; out, i, n = [], 0, len(pts)
    while i < n:
        a, b = pts[i], pts[(i + 1) % n]; out.append(a[:2])
        if b[2]: i += 1; continue
        c = pts[(i + 2) % n]
        for t in range(1, steps):
            t /= steps; u = 1 - t
            out.append(tuple(u * u * a[k] + 2 * u * t * b[k] + t * t * c[k] for k in (0, 1)))
        i += 2
    return out


def box(contour):
    p = flat(contour); xs, ys = [q[0] for q in p], [q[1] for q in p]; return min(xs), min(ys), max(xs), max(ys)


def axis(contour):
    """Angle (degrees, 0..180) of the long axis of the filled shape, from its area moments."""
    p = flat(contour); A = X = Y = XX = YY = XY = 0
    for (x0, y0), (x1, y1) in zip(p, p[1:] + p[:1]):
        c = x0 * y1 - x1 * y0; A += c / 2; X += (x0 + x1) * c / 6; Y += (y0 + y1) * c / 6
        XX += (x0 * x0 + x0 * x1 + x1 * x1) * c / 12; YY += (y0 * y0 + y0 * y1 + y1 * y1) * c / 12
        XY += (x0 * y1 + 2 * x0 * y0 + 2 * x1 * y1 + x1 * y0) * c / 24
    X /= A; Y /= A
    return math.degrees(.5 * math.atan2(2 * (XY / A - X * Y), (XX / A - X * X) - (YY / A - Y * Y))) % 180


def own_strokes(orig, case):
    """-> (stroke to redraw, height of the own acute of this case). The accent of a letter is its topmost contour(s)."""
    cm = orig.getBestCmap()
    def top(text, n):
        cs = contours(orig, cm[ord(text)]); return sorted(cs, key=lambda c: -box(c)[1])[:n]
    if ord("áÁ"[case == "upper"]) in cm: acute = top("áÁ"[case == "upper"], 1)[0]
    else:                                 # a font without accented letters: its spacing grave, mirrored
        acute = [(-x, y, on) for x, y, on in contours(orig, cm[0x60])[0]][::-1]
    b = box(acute); src = acute
    if SOURCE == "double acute": src = min(top("őŐ"[case == "upper"], 2), key=lambda c: box(c)[0])
    return src, b[3] - b[1]


def upright(src, height):
    """The stroke turned (or sheared) upright, its upper end staying the upper end, made `height` tall."""
    x0, y0, x1, y1 = box(src)
    if TURN == "shear":                   # both cuts stay level: move every point sideways along the slant of the sides
        lo = [p[0] for p in src if abs(p[1] - y0) < 1]; hi = [p[0] for p in src if abs(p[1] - y1) < 1]
        k = (sum(hi) / len(hi) - sum(lo) / len(lo)) / (y1 - y0); pts = [(x - k * (y - y0), y, on) for x, y, on in src]
    else:
        a = math.radians(90 - LEAN - axis(src)); c, s = math.cos(a), math.sin(a)
        pts = [(c * x - s * y, s * x + c * y, on) for x, y, on in src]
    x0, y0, x1, y1 = box(pts); h = y1 - y0; natural = (x1 - x0, h)
    if FIT == "scale": pts = [((x - x0) * WIDTH, (y - y0) * height / h, on) for x, y, on in pts]
    else:                                 # both ends keep their shape, the straight middle gets shorter
        mid = (y0 + y1) / 2; cut = h * WIDTH - height
        pts = [((x - x0) * WIDTH, (y - y0) * WIDTH - (cut if y > mid else 0), on) for x, y, on in pts]
    return pts, natural


def same(c, d):
    """True when contour c is contour d moved."""
    if len(c) != len(d): return False
    m = lambda k: sorted((round(p[0] - min(q[0] for q in k)), round(p[1] - min(q[1] for q in k))) for p in k)
    return all(abs(a[0] - b[0]) <= 1 and abs(a[1] - b[1]) <= 1 for a, b in zip(m(c), m(d)))


def place(shape, old):
    """The new bar where the old one stood: same centre line, same bottom line."""
    o, n = box(old), box(shape); dx, dy = (o[0] + o[2] - n[0] - n[2]) / 2, o[1] - n[1]
    return [(round(x + dx), round(y + dy), on) for x, y, on in shape]


def put(font, name, cs):
    g = Glyph(); g.numberOfContours = len(cs); g.endPtsOfContours = []
    g.coordinates = GlyphCoordinates([(x, y) for c in cs for x, y, _ in c]); g.flags = bytearray(int(on) for c in cs for *_, on in c)
    for c in cs: g.endPtsOfContours.append((g.endPtsOfContours[-1] if g.endPtsOfContours else -1) + len(c))
    g.program = Program(); g.program.fromBytecode(b""); font["glyf"][name] = g; g.recalcBounds(font["glyf"])


def used_glyphs(font):
    """Glyphs that a composite carries or a GSUB substitution puts out."""
    glyf, used = font["glyf"], set()
    for n in font.getGlyphOrder():
        if glyf[n].isComposite(): used.update(c.glyphName for c in glyf[n].components)
    if "GSUB" in font and font["GSUB"].table.LookupList:
        for lookup in font["GSUB"].table.LookupList.Lookup:
            for st in lookup.SubTable:
                st = getattr(st, "ExtSubTable", st)
                for v in (getattr(st, "mapping", None) or {}).values(): used.update(v if isinstance(v, list) else [v])
                for v in (getattr(st, "alternates", None) or {}).values(): used.update(v)
                for ligs in (getattr(st, "ligatures", None) or {}).values(): used.update(l.LigGlyph for l in ligs)
    return used


def nameless_case_bars(font, new, low):
    """Added capital bars that carry no `.case` name (the font was saved without glyph names): plain upright strokes
    like U+030D (same lean, similar thickness), outside the cmap, that added composites place in their upper half."""
    glyf, mapped, added = font["glyf"], set(font.getBestCmap().values()), set(new)
    ref = contours(font, low)
    if len(ref) != 1: return []
    b = box(ref[0]); thick, lean, seen = b[2] - b[0], axis(ref[0]), {}
    for n in new:
        g = glyf[n]
        if not g.isComposite(): continue
        g.recalcBounds(glyf)
        for c in g.components:
            m = c.glyphName
            if m == low or m not in added or m in mapped or glyf[m].isComposite() or glyf[m].numberOfContours != 1: continue
            x0, y0, x1, y1 = box(contours(font, m)[0])
            if y1 - y0 < 1.4 * (x1 - x0) or not 0.6 <= (x1 - x0) / thick <= 1.6: continue
            if abs(axis(contours(font, m)[0]) - lean) > 6: continue
            seen.setdefault(m, []).append(y0 + c.y > 0.5 * g.yMax)
    return [m for m, up in seen.items() if len(up) >= 2 and all(up)]


def main():
    global SOURCE, TURN, LEAN, HEIGHT, WIDTH, FIT
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("src"); ap.add_argument("dst"); ap.add_argument("original")
    ap.add_argument("--source", default=SOURCE, choices=["acute", "double acute"])
    ap.add_argument("--turn", default=TURN, choices=["rotate", "shear"])
    ap.add_argument("--lean", type=float, default=LEAN); ap.add_argument("--height", type=float, default=HEIGHT)
    ap.add_argument("--width", type=float, default=WIDTH); ap.add_argument("--fit", default=FIT, choices=["scale", "trim"])
    a = ap.parse_args()
    SOURCE, TURN, LEAN, HEIGHT, WIDTH, FIT = a.source, a.turn, a.lean, a.height, a.width, a.fit
    src_p, dst, orig_p = a.src, a.dst, a.original; font, orig = TTFont(src_p), TTFont(orig_p)
    if "glyf" not in font or "glyf" not in orig: sys.exit("TrueType outlines only: draw the bar of a CFF font by hand")
    if BAR not in (font.getBestCmap() or {}): sys.exit("IN has no U+030D: run build_poj.py first")
    cmap, glyf, hmtx = font.getBestCmap(), font["glyf"], font["hmtx"]; own = set(orig.getGlyphOrder())
    if BAR in orig.getBestCmap(): sys.exit("the original font has its own U+030D: nothing of ours to change")
    low = cmap[BAR]; new = [n for n in font.getGlyphOrder() if n not in own]
    bars = {n: ("upper" if n != low else "lower") for n in new if n == low or n.startswith(low + ".case")}
    if len(bars) == 1:                       # a font saved without glyph names: the capital bar has lost its `.case`
        bars.update({n: "upper" for n in nameless_case_bars(font, new, low)})
    # lowercase bars cut shorter for a tall neighbour (`<bar>.low90`, `<bar>.h395`): upright plain strokes only, so
    # that sideways copies for vertical text and other designs under the same name stay out
    live = used_glyphs(font)                 # a variant no composite and no substitution reaches is left alone
    for n in new:
        if n in bars or n not in live or not n.startswith(low + ".") or glyf[n].isComposite() or glyf[n].numberOfContours != 1: continue
        b = box(contours(font, n)[0])
        if b[3] - b[1] >= 1.25 * (b[2] - b[0]): bars[n] = "lower"
    old = {n: contours(font, n) for n in bars}
    if len(old[low]) != 1: sys.exit("the bar in IN is not one plain stroke")
    for n in [n for n in bars if len(old[n]) != 1]: del bars[n], old[n]
    def bounds(n):
        g = glyf[n]; g.recalcBounds(glyf); return (g.xMin, g.yMax) if g.numberOfContours else None
    # every added glyph that shows a bar: composites (also nested) follow by themselves, only their metrics need care;
    # flattened outlines that hold a copy of the bar get the new shape in place of it
    def uses(n, d=0): return n in bars or (glyf[n].isComposite() and d < 6 and any(uses(c.glyphName, d + 1) for c in glyf[n].components))
    users = [n for n in new if uses(n)]; flats = []
    for n in new:
        if n in bars or glyf[n].numberOfContours < 2: continue
        hit = {i: b for i, c in enumerate(contours(font, n)) for b in bars if same(c, old[b][0])}
        if hit: flats.append((n, hit))
    before = {n: bounds(n) for n in users + [n for n, _ in flats]}
    shape, report = {}, {}
    for case in ("lower", "upper"):
        src, h = own_strokes(orig, case); shape[case], nat = upright(src, h * HEIGHT); b = box(shape[case])
        report[case] = {"own acute height": round(h), "stroke turned upright": [round(v) for v in nat], "new bar": [round(b[2] - b[0]), round(b[3] - b[1])]}
    main_bar = {"lower": low, "upper": next((n for n in bars if bars[n] == "upper"), None)}
    for n in sorted(bars, key=lambda n: n != main_bar[bars[n]]):
        case = bars[n]; o = box(old[n][0]); sb = box(shape[case])
        # a bar that was cut shorter than the new one stays that short (its cut was made for a neighbour or the line)
        k = 1 if n == main_bar[case] else min(1, (o[3] - o[1]) / (sb[3] - sb[1]))
        put(font, n, [place([(x, sb[1] + (y - sb[1]) * k, on) for x, y, on in shape[case]], old[n][0])])
        if n == main_bar[case]: report[case]["old bar"] = [round(o[2] - o[0]), round(o[3] - o[1])]
    for n, hit in flats:
        put(font, n, [place(shape[bars[hit[i]]], c) if i in hit else [(round(x), round(y), on) for x, y, on in c] for i, c in enumerate(contours(font, n))])
    for n, (x0, y1) in before.items():
        nx, ny = bounds(n); adv, lsb = hmtx[n]
        if lsb == x0 or n in bars: hmtx[n] = (adv, nx)
        if "vmtx" in font and n in font["vmtx"].metrics: v, t = font["vmtx"][n]; font["vmtx"][n] = (v, t + y1 - ny)
    font.save(dst); report["bar glyphs"] = list(bars); report["composites"] = len(users) - len(bars); report["flattened"] = [n for n, _ in flats]
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__": main()
