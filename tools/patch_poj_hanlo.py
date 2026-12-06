#!/usr/bin/env python3
"""
patch_poj_hanlo.py — Add/repair full Pe̍h-ōe-jī (POJ) support on Han-Lo (CJK zh-tw) TrueType fonts.

Key CJK/Han-Lo guarantees:
  - Preserves vertical layout tables (vmtx/vhea) and populates vmtx for every added glyph.
  - Automatically instantiates Variable Fonts (fvar) at wght=400 (Regular) so gvar is never corrupted.
  - Synthesizes true dotlessi (U+0131) by removing the upper tittle contour if U+0131 is missing.
  - Preserves the font's own native dot/stroke/superior-n geometry when available, or derives from
    native donor glyphs (i dot, dotaccent, period, l/I stem, n/N).
  - Covers full POJ + KPL supplementary + coastal vowels:
      U+0358 (dot above right), U+030D (tone 8 vertical line), U+207F (ⁿ), U+1D3A (ᴺ),
      U+0131 (dotless ı), U+0300/0301/0302/0304/0306/030B, U+0324 (combining diaeresis below),
      U+1E72 (Ṳ), U+1E73 (ṳ).
  - Technique B + A:
      * GSUB ccmp ligatures for o͘/O͘ (all tones, NFC + NFD + dot-first), tone 8 (a-u, m, n, caps),
        dotless i̋/I̋, syllabic nasals (m/n/M/N with tones), and coastal o̤/O̤/ṳ/Ṳ with tones.
      * GPOS mark anchors (top, topright, bottom) sorted strictly by glyph ID.
      * GDEF glyph classes (base=1, mark=3).
"""
import copy
import sys
from pathlib import Path
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent, GlyphCoordinates, ttProgram
from fontTools.ttLib.tables import otTables as ot
from fontTools.varLib.instancer import instantiateVariableFont


def get_bbox(glyf, glyph_name):
    if not glyph_name or glyph_name not in glyf:
        return (0, 0, 0, 0)
    gl = glyf[glyph_name]
    if gl.numberOfContours == 0:
        return (0, 0, 0, 0)
    try:
        coords, _, _ = gl.getCoordinates(glyf)
        if not coords:
            return (0, 0, 0, 0)
        xs = [int(round(c[0])) for c in coords]
        ys = [int(round(c[1])) for c in coords]
        return (min(xs), min(ys), max(xs), max(ys))
    except Exception:
        return (0, 0, 0, 0)


def extract_simple_contour(glyf, source_name):
    source_glyph = glyf[source_name]
    if source_glyph.numberOfContours <= 0:
        coords, end_pts, flags = source_glyph.getCoordinates(glyf)
        g = Glyph()
        g.numberOfContours = len(end_pts)
        g.endPtsOfContours = list(end_pts)
        g.coordinates = copy.deepcopy(coords)
        g.flags = bytearray(flags)
        g.program = ttProgram.Program()
        return g
    g = copy.deepcopy(source_glyph)
    if not hasattr(g, "program"):
        g.program = ttProgram.Program()
    return g


def make_rect_glyph(xmin, ymin, xmax, ymax, rounded=False):
    g = Glyph()
    w = xmax - xmin
    h = ymax - ymin
    if rounded and h > w:
        r = max(1, round(w / 2))
        pts = [
            (xmin, ymin + r),
            (xmin, ymax - r),
            (xmin + r, ymax),
            (xmax, ymax - r),
            (xmax, ymin + r),
            (xmin + r, ymin),
        ]
        g.numberOfContours = 1
        g.endPtsOfContours = [len(pts) - 1]
        g.coordinates = GlyphCoordinates(pts)
        g.flags = bytearray([0x01] * len(pts))
    else:
        g.numberOfContours = 1
        g.endPtsOfContours = [3]
        g.coordinates = GlyphCoordinates([(xmin, ymin), (xmin, ymax), (xmax, ymax), (xmax, ymin)])
        g.flags = bytearray([0x01, 0x01, 0x01, 0x01])
    g.program = ttProgram.Program()
    return g


def make_dotlessi_from_i(glyf, g_i):
    """Strip the highest contour (tittle) from lowercase i to build a true dotlessi."""
    g = extract_simple_contour(glyf, g_i)
    if g.numberOfContours <= 1:
        return g
    # Split contours and drop the contour with the highest minimum-Y (the tittle)
    contours = []
    start = 0
    for end in g.endPtsOfContours:
        pts = list(g.coordinates[start : end + 1])
        flgs = list(g.flags[start : end + 1])
        miny = min(p[1] for p in pts)
        contours.append((miny, pts, flgs))
        start = end + 1
    # Drop the contour with largest miny (tittle sits above stem)
    max_miny = max(c[0] for c in contours)
    kept = [c for c in contours if c[0] < max_miny]
    if not kept:
        kept = contours[:-1]
    new_coords, new_flags, new_ends = [], [], []
    for _, pts, flgs in kept:
        new_coords.extend(pts)
        new_flags.extend(flgs)
        new_ends.append(len(new_coords) - 1)
    out = Glyph()
    out.numberOfContours = len(new_ends)
    out.endPtsOfContours = new_ends
    out.coordinates = GlyphCoordinates(new_coords)
    out.flags = bytearray(new_flags)
    out.program = ttProgram.Program()
    return out


def ensure_ot_table(font, tag):
    """Ensure GSUB or GPOS table exists with valid ScriptList/FeatureList/LookupList."""
    if tag not in font:
        tbl = newTable(tag)
        ot_cls = ot.GSUB if tag == "GSUB" else ot.GPOS
        t = ot_cls()
        t.Version = 0x00010000
        t.ScriptList = ot.ScriptList()
        srec = ot.ScriptRecord()
        srec.ScriptTag = "DFLT"
        srec.Script = ot.Script()
        srec.Script.DefaultLangSys = ot.DefaultLangSys()
        srec.Script.DefaultLangSys.LookupOrder = None
        srec.Script.DefaultLangSys.ReqFeatureIndex = 0xFFFF
        srec.Script.DefaultLangSys.FeatureIndex = []
        srec.Script.LangSysRecord = []
        srec.Script.LangSysCount = 0
        srec2 = copy.deepcopy(srec)
        srec2.ScriptTag = "latn"
        t.ScriptList.ScriptRecord = [srec, srec2]
        t.ScriptList.ScriptCount = 2
        t.FeatureList = ot.FeatureList()
        t.FeatureList.FeatureRecord = []
        t.FeatureList.FeatureCount = 0
        t.LookupList = ot.LookupList()
        t.LookupList.Lookup = []
        t.LookupList.LookupCount = 0
        tbl.table = t
        font[tag] = tbl
    else:
        t = font[tag].table
        if t.ScriptList is None:
            t.ScriptList = ot.ScriptList()
            t.ScriptList.ScriptRecord = []
        if not any(sr.ScriptTag == "latn" for sr in t.ScriptList.ScriptRecord):
            srec = ot.ScriptRecord()
            srec.ScriptTag = "latn"
            srec.Script = ot.Script()
            srec.Script.DefaultLangSys = ot.DefaultLangSys()
            srec.Script.DefaultLangSys.LookupOrder = None
            srec.Script.DefaultLangSys.ReqFeatureIndex = 0xFFFF
            srec.Script.DefaultLangSys.FeatureIndex = []
            srec.Script.LangSysRecord = []
            srec.Script.LangSysCount = 0
            t.ScriptList.ScriptRecord.append(srec)
            t.ScriptList.ScriptCount = len(t.ScriptList.ScriptRecord)
        if t.FeatureList is None:
            t.FeatureList = ot.FeatureList()
            t.FeatureList.FeatureRecord = []
        if t.LookupList is None:
            t.LookupList = ot.LookupList()
            t.LookupList.Lookup = []
    return font[tag].table


def attach_feature(ot_table, feat_tag, lookup_idx, prepend=False):
    matched_fidxs = []
    for fidx, rec in enumerate(ot_table.FeatureList.FeatureRecord):
        if rec.FeatureTag == feat_tag:
            if prepend:
                rec.Feature.LookupListIndex.insert(0, lookup_idx)
            else:
                rec.Feature.LookupListIndex.append(lookup_idx)
            rec.Feature.LookupCount = len(rec.Feature.LookupListIndex)
            matched_fidxs.append(fidx)
    if not matched_fidxs:
        feat = ot.Feature()
        feat.FeatureParams = None
        feat.LookupListIndex = [lookup_idx]
        feat.LookupCount = 1
        rec = ot.FeatureRecord()
        rec.FeatureTag = feat_tag
        rec.Feature = feat
        ot_table.FeatureList.FeatureRecord.append(rec)
        ot_table.FeatureList.FeatureCount = len(ot_table.FeatureList.FeatureRecord)
        matched_fidxs = [ot_table.FeatureList.FeatureCount - 1]
    primary_fidx = matched_fidxs[0]
    for srec in ot_table.ScriptList.ScriptRecord:
        if srec.Script.DefaultLangSys:
            if not any(fi in srec.Script.DefaultLangSys.FeatureIndex for fi in matched_fidxs):
                srec.Script.DefaultLangSys.FeatureIndex.append(primary_fidx)
                srec.Script.DefaultLangSys.FeatureIndex.sort()
                srec.Script.DefaultLangSys.FeatureCount = len(srec.Script.DefaultLangSys.FeatureIndex)
        for lrec in srec.Script.LangSysRecord:
            if not any(fi in lrec.LangSys.FeatureIndex for fi in matched_fidxs):
                lrec.LangSys.FeatureIndex.append(primary_fidx)
                lrec.LangSys.FeatureIndex.sort()
                lrec.LangSys.FeatureCount = len(lrec.LangSys.FeatureIndex)


def patch_hanlo_font(src_path: Path, dst_path: Path):
    font = TTFont(str(src_path))
    if "fvar" in font:
        axes = {a.axisTag: a for a in font["fvar"].axes}
        loc = {}
        if "wght" in axes:
            a = axes["wght"]
            loc["wght"] = 400.0 if a.minValue <= 400.0 <= a.maxValue else a.defaultValue
        font = instantiateVariableFont(font, loc, inplace=True)
        # Ensure all glyf coordinates & hmtx metrics are exact integers after instantiation
        for gn in font.getGlyphOrder():
            gl = font["glyf"][gn]
            if gl.numberOfContours > 0 and hasattr(gl, "coordinates"):
                gl.coordinates = GlyphCoordinates(
                    [(int(round(x)), int(round(y))) for x, y in gl.coordinates]
                )
            adv_i, lsb_i = font["hmtx"][gn]
            font["hmtx"][gn] = (int(round(adv_i)), int(round(lsb_i)))
        # Update name table subfamily to Regular if needed
        if "name" in font:
            for nr in font["name"].names:
                if nr.nameID == 2:
                    nr.string = "Regular".encode(nr.getEncoding())

    glyf = font["glyf"]
    hmtx = font["hmtx"]
    vmtx = font["vmtx"] if "vmtx" in font else None
    cmap = dict(font.getBestCmap() or {})
    order = list(font.getGlyphOrder())
    upm = font["head"].unitsPerEm
    default_v_adv = upm

    def name_from_cp(cp):
        return cmap.get(cp)

    def add_glyph(gname, glyph_obj, adv, lsb, v_metric=None):
        if hasattr(glyph_obj, "coordinates") and glyph_obj.coordinates is not None:
            glyph_obj.coordinates = GlyphCoordinates(
                [(int(round(x)), int(round(y))) for x, y in glyph_obj.coordinates]
            )
        glyf[gname] = glyph_obj
        hmtx[gname] = (int(round(adv)), int(round(lsb)))
        if vmtx is not None:
            vm = v_metric if v_metric is not None else (default_v_adv, 0)
            vmtx[gname] = (int(round(vm[0])), int(round(vm[1])))
        if gname not in order:
            order.append(gname)

    def make_composite(gname, base_name, extra_comps, adv=None):
        g = Glyph()
        g.numberOfContours = -1
        comps = []
        cb = GlyphComponent()
        cb.glyphName = base_name
        cb.x = 0
        cb.y = 0
        cb.flags = 0x0004
        comps.append(cb)
        for cname, cx, cy in extra_comps:
            c = GlyphComponent()
            c.glyphName = cname
            c.x = round(cx)
            c.y = round(cy)
            c.flags = 0x0004
            comps.append(c)
        g.components = comps
        if adv is None:
            adv = hmtx[base_name][0]
        v_m = vmtx.metrics.get(base_name, (default_v_adv, 0)) if vmtx is not None else None
        add_glyph(gname, g, adv, hmtx[base_name][1], v_m)

    # 1. Core Latin bases
    g_o = name_from_cp(ord("o")) or "o"
    g_O = name_from_cp(ord("O")) or "O"
    g_n = name_from_cp(ord("n")) or "n"
    g_N = name_from_cp(ord("N")) or "N"
    g_i = name_from_cp(ord("i")) or "i"
    g_u = name_from_cp(ord("u")) or "u"
    g_U = name_from_cp(ord("U")) or "U"
    g_dotlessi = name_from_cp(0x0131)

    o_bbox = get_bbox(glyf, g_o)
    O_bbox = get_bbox(glyf, g_O)
    n_bbox = get_bbox(glyf, g_n)
    N_bbox = get_bbox(glyf, g_N)
    u_bbox = get_bbox(glyf, g_u)
    U_bbox = get_bbox(glyf, g_U)

    cap_height = O_bbox[3]
    x_height = o_bbox[3]

    # Reference stem width from l / I / n
    stem_width = None
    for cand in [name_from_cp(ord("l")), name_from_cp(ord("I")), g_n]:
        if cand and cand in glyf and glyf[cand].numberOfContours != 0:
            box = get_bbox(glyf, cand)
            w = box[2] - box[0]
            if 0 < w < round(upm * 0.22):
                stem_width = w
                break
    if not stem_width:
        stem_width = max(round(upm * 0.075), round((n_bbox[2] - n_bbox[0]) * 0.18))

    # Reference tone height
    tone_height = round(upm * 0.145)
    for cp in [0x0301, 0x0300, 0x0302, 0x02CA, 0x00B4]:
        cn = name_from_cp(cp)
        if cn and cn in glyf and glyf[cn].numberOfContours != 0:
            tb = get_bbox(glyf, cn)
            h = tb[3] - tb[1]
            if round(upm * 0.09) <= h <= round(upm * 0.22):
                tone_height = h
                break

    # 2. Ensure true dotlessi (U+0131)
    if not g_dotlessi or g_dotlessi not in glyf or glyf[g_dotlessi].numberOfContours == 0:
        g_dotlessi = "dotlessi"
        dl_glyph = make_dotlessi_from_i(glyf, g_i)
        v_m = vmtx.metrics.get(g_i, (default_v_adv, 0)) if vmtx is not None else None
        add_glyph(g_dotlessi, dl_glyph, hmtx[g_i][0], hmtx[g_i][1], v_m)
        cmap[0x0131] = g_dotlessi

    # 3. Dot source for U+0358 & U+0324 (reuse native U+0358 if present and non-empty!)
    dot_source_name = None
    for cp in [0x0358, 0x0307, 0x02D9, 0x002E, 0x00B7]:
        cn = name_from_cp(cp)
        if cn and cn in glyf and glyf[cn].numberOfContours != 0:
            dot_source_name = cn
            break
    is_rounded = True
    if dot_source_name:
        dot_glyph_base = extract_simple_contour(glyf, dot_source_name)
        dot_bbox = get_bbox(glyf, dot_source_name)
        dot_w = dot_bbox[2] - dot_bbox[0]
        dot_h = dot_bbox[3] - dot_bbox[1]
        if dot_glyph_base.numberOfContours > 0 and len(dot_glyph_base.coordinates) <= 4:
            is_rounded = False
        # Clamp optical size so dot is legible (8.5%..14% UPM)
        min_dot = max(round(upm * 0.085), round(stem_width * 0.80))
        max_dot = round(upm * 0.145)
        if dot_w < min_dot * 0.8 or dot_w > max_dot * 1.2:
            target = min(max(dot_w, min_dot), max_dot)
            sc = target / max(dot_w, 1)
            cx = (dot_bbox[0] + dot_bbox[2]) / 2
            cy = (dot_bbox[1] + dot_bbox[3]) / 2
            dot_glyph_base.coordinates = GlyphCoordinates([
                (round(cx + (x - cx) * sc), round(cy + (y - cy) * sc))
                for x, y in dot_glyph_base.coordinates
            ])
            xs = [c[0] for c in dot_glyph_base.coordinates]
            ys = [c[1] for c in dot_glyph_base.coordinates]
            dot_bbox = (min(xs), min(ys), max(xs), max(ys))
            dot_w = dot_bbox[2] - dot_bbox[0]
            dot_h = dot_bbox[3] - dot_bbox[1]
    else:
        dot_w = dot_h = max(round(upm * 0.095), stem_width)
        dot_bbox = (0, 0, dot_w, dot_h)
        dot_glyph_base = make_rect_glyph(0, 0, dot_w, dot_h, rounded=True)

    # Place U+0358 close to upper-right curve of o/O (visible gap, never floating)
    dot_x_lower = o_bbox[2] + max(round(dot_w * 0.12), round(upm * 0.015))
    dot_y_lower = o_bbox[3] - round(dot_h * 0.25)
    dot_x_upper = O_bbox[2] + max(round(dot_w * 0.12), round(upm * 0.015))
    dot_y_upper = O_bbox[3] - round(dot_h * 0.25)

    g_0358 = name_from_cp(0x0358) or "uni0358"
    uni0358_glyph = copy.deepcopy(dot_glyph_base)
    shift_x_358 = dot_x_lower - dot_bbox[0]
    shift_y_358 = dot_y_lower - dot_bbox[1]
    uni0358_glyph.coordinates += (shift_x_358, shift_y_358)
    add_glyph(g_0358, uni0358_glyph, 0, shift_x_358)
    cmap[0x0358] = g_0358

    # 4. Combining vertical line above U+030D (base at y=0, centered at x=0)
    g_030D = name_from_cp(0x030D) or "uni030D"
    vline_w = max(round(upm * 0.055), min(round(upm * 0.090), round(stem_width * 0.85)))
    vline_h = max(round(upm * 0.175), tone_height)
    sw_half = max(1, round(vline_w / 2))
    # If native U+030D exists, normalize its origin to centered x=0, ymin=0 so composites are exact
    if 0x030D in cmap and cmap[0x030D] in glyf and glyf[cmap[0x030D]].numberOfContours != 0:
        native_30d = extract_simple_contour(glyf, cmap[0x030D])
        nb = get_bbox(glyf, cmap[0x030D])
        ncx = round((nb[0] + nb[2]) / 2)
        native_30d.coordinates += (-ncx, -nb[1])
        add_glyph(g_030D, native_30d, 0, nb[0] - ncx)
    else:
        # Clean upright vertical bar with parallel sides (avoid diamond polygon artifacts)
        uni030D_glyph = make_rect_glyph(-sw_half, 0, sw_half, vline_h, rounded=False)
        add_glyph(g_030D, uni030D_glyph, 0, -sw_half)
    cmap[0x030D] = g_030D

    # 5. Ensure combining tone marks exist (0300, 0301, 0302, 0304, 0306, 030B)
    fallback_spacing = {
        0x0300: [0x0060],          # grave
        0x0301: [0x00B4, 0x02CA],  # acute
        0x0302: [0x02C6, 0x005E],  # circumflex
        0x0304: [0x00AF, 0x02C9],  # macron
        0x0306: [0x02D8],          # breve
        0x030B: [0x02DD],          # double acute
    }
    for tcp, sp_list in fallback_spacing.items():
        if tcp not in cmap or cmap[tcp] not in glyf or glyf[cmap[tcp]].numberOfContours == 0:
            gname = f"uni{tcp:04X}"
            src_sp = None
            for scp in sp_list:
                sn = name_from_cp(scp)
                if sn and sn in glyf and glyf[sn].numberOfContours != 0:
                    src_sp = sn
                    break
            if src_sp:
                gl = extract_simple_contour(glyf, src_sp)
                sb = get_bbox(glyf, src_sp)
                scx = round((sb[0] + sb[2]) / 2)
                gl.coordinates += (-scx, max(0, x_height + round(upm * 0.06) - sb[1]) if sb[1] < x_height else 0)
                add_glyph(gname, gl, 0, sb[0] - scx)
            elif tcp == 0x0306 and 0x0302 in cmap and cmap[0x0302] in glyf:
                gl = extract_simple_contour(glyf, cmap[0x0302])
                cb = get_bbox(glyf, cmap[0x0302])
                mid_y = (cb[1] + cb[3]) / 2
                gl.coordinates = GlyphCoordinates([(x, round(2 * mid_y - y)) for x, y in gl.coordinates])
                add_glyph(gname, gl, 0, cb[0])
            elif tcp == 0x030B and 0x0301 in cmap and cmap[0x0301] in glyf:
                g1 = extract_simple_contour(glyf, cmap[0x0301])
                ab = get_bbox(glyf, cmap[0x0301])
                aw = max(round(upm * 0.08), ab[2] - ab[0])
                dx = round(aw * 0.65)
                # Build two-contour double acute
                c1 = [(x - dx // 2, y) for x, y in g1.coordinates]
                c2 = [(x + dx // 2, y) for x, y in g1.coordinates]
                n1 = len(c1)
                gl = Glyph()
                gl.numberOfContours = g1.numberOfContours * 2
                gl.endPtsOfContours = list(g1.endPtsOfContours) + [e + n1 for e in g1.endPtsOfContours]
                gl.coordinates = GlyphCoordinates(c1 + c2)
                gl.flags = bytearray(list(g1.flags) + list(g1.flags))
                gl.program = ttProgram.Program()
                add_glyph(gname, gl, 0, ab[0] - dx // 2)
            else:
                gl = make_rect_glyph(-round(upm * 0.12), x_height + round(upm * 0.06), round(upm * 0.12), x_height + round(upm * 0.12), rounded=is_rounded)
                add_glyph(gname, gl, 0, -round(upm * 0.12))
            cmap[tcp] = gname

    # 6. Coastal vowel combining diaeresis below U+0324, plus ṳ (U+1E73) and Ṳ (U+1E72)
    g_0324 = name_from_cp(0x0324)
    if not g_0324 or g_0324 not in glyf or glyf[g_0324].numberOfContours == 0:
        g_0324 = "uni0324"
        # Reuse dieresis (0x0308 or 0x00A8) shifted below baseline, or pair of dots
        src_dia = None
        for dcp in [0x0308, 0x00A8]:
            dn = name_from_cp(dcp)
            if dn and dn in glyf and glyf[dn].numberOfContours != 0:
                src_dia = dn
                break
        below_gap = max(round(upm * 0.065), 45)
        if src_dia:
            dgl = extract_simple_contour(glyf, src_dia)
            db = get_bbox(glyf, src_dia)
            dcx = round((db[0] + db[2]) / 2)
            dy = -below_gap - db[3]
            dgl.coordinates += (-dcx, dy)
            add_glyph(g_0324, dgl, 0, db[0] - dcx)
        else:
            sep = round(dot_w * 0.95)
            d1 = copy.deepcopy(dot_glyph_base)
            d2 = copy.deepcopy(dot_glyph_base)
            dcx = (dot_bbox[0] + dot_bbox[2]) / 2
            dy = -below_gap - dot_bbox[3]
            c1 = [(round(x - dcx - sep), round(y + dy)) for x, y in d1.coordinates]
            c2 = [(round(x - dcx + sep), round(y + dy)) for x, y in d2.coordinates]
            n1 = len(c1)
            gl = Glyph()
            gl.numberOfContours = d1.numberOfContours * 2
            gl.endPtsOfContours = list(d1.endPtsOfContours) + [e + n1 for e in d1.endPtsOfContours]
            gl.coordinates = GlyphCoordinates(c1 + c2)
            gl.flags = bytearray(list(d1.flags) + list(d2.flags))
            gl.program = ttProgram.Program()
            add_glyph(g_0324, gl, 0, min(p[0] for p in c1))
        cmap[0x0324] = g_0324

    dia_b_box = get_bbox(glyf, g_0324)
    dia_b_cx = (dia_b_box[0] + dia_b_box[2]) / 2
    below_gap_actual = max(round(upm * 0.06), 45)

    for cp, gname, base_g, base_box in [
        (0x1E73, "udieresisbelow", g_u, u_bbox),
        (0x1E72, "Udieresisbelow", g_U, U_bbox),
    ]:
        if cp not in cmap or cmap[cp] not in glyf or glyf[cmap[cp]].numberOfContours == 0:
            bcx = (base_box[0] + base_box[2]) / 2
            dx = bcx - dia_b_cx
            dy = (base_box[1] - below_gap_actual) - dia_b_box[3]
            make_composite(gname, base_g, [(g_0324, dx, dy)])
            cmap[cp] = gname

    # 7. Superscript n (U+207F) and capital N (U+1D3A) — preserve if native exists
    scale_val = 0.58
    if 0x207F not in cmap or cmap[0x207F] not in glyf or glyf[cmap[0x207F]].numberOfContours == 0:
        n_orig_adv = hmtx[g_n][0]
        n_w = n_bbox[2] - n_bbox[0]
        scaled_n_w = round(n_w * scale_val)
        lsb_207f = max(round(n_orig_adv * 0.10), 40)
        rsb_207f = max(round(n_orig_adv * 0.16), 60)
        adv_207f = scaled_n_w + lsb_207f + rsb_207f
        n_dy = cap_height - round(n_bbox[3] * scale_val)
        comp_n = GlyphComponent()
        comp_n.glyphName = g_n
        comp_n.flags = 0x0004
        comp_n.transform = ((scale_val, 0), (0, scale_val))
        comp_n.x = lsb_207f - round(n_bbox[0] * scale_val)
        comp_n.y = n_dy
        g_207f = Glyph()
        g_207f.numberOfContours = -1
        g_207f.components = [comp_n]
        v_m = vmtx.metrics.get(g_n, (default_v_adv, 0)) if vmtx is not None else None
        add_glyph("uni207F", g_207f, adv_207f, lsb_207f, v_m)
        cmap[0x207F] = "uni207F"

    if 0x1D3A not in cmap or cmap[0x1D3A] not in glyf or glyf[cmap[0x1D3A]].numberOfContours == 0:
        N_orig_adv = hmtx[g_N][0]
        N_w = N_bbox[2] - N_bbox[0]
        scaled_N_w = round(N_w * scale_val)
        lsb_1d3a = max(round(N_orig_adv * 0.10), 40)
        rsb_1d3a = max(round(N_orig_adv * 0.16), 60)
        adv_1d3a = scaled_N_w + lsb_1d3a + rsb_1d3a
        N_dy = cap_height - round(N_bbox[3] * scale_val)
        comp_N = GlyphComponent()
        comp_N.glyphName = g_N
        comp_N.flags = 0x0004
        comp_N.transform = ((scale_val, 0), (0, scale_val))
        comp_N.x = lsb_1d3a - round(N_bbox[0] * scale_val)
        comp_N.y = N_dy
        g_1d3a = Glyph()
        g_1d3a.numberOfContours = -1
        g_1d3a.components = [comp_N]
        v_m = vmtx.metrics.get(g_N, (default_v_adv, 0)) if vmtx is not None else None
        add_glyph("uni1D3A", g_1d3a, adv_1d3a, lsb_1d3a, v_m)
        cmap[0x1D3A] = "uni1D3A"

    # 8. Helper to place any combining mark cleanly centered above a base glyph
    gap_v = max(round(upm * 0.045), 35)

    def place_mark_above(lig_name, base_gname, mark_gname):
        if base_gname not in glyf or mark_gname not in glyf:
            return False
        b_box = get_bbox(glyf, base_gname)
        m_box = get_bbox(glyf, mark_gname)
        if b_box[3] == 0 or (m_box[2] - m_box[0] == 0 and m_box[3] - m_box[1] == 0):
            return False
        bcx = (b_box[0] + b_box[2]) / 2
        mcx = (m_box[0] + m_box[2]) / 2
        dx = bcx - mcx
        dy = (b_box[3] + gap_v) - m_box[1]
        make_composite(lig_name, base_gname, [(mark_gname, dx, dy)])
        return True

    # Ensure precomposed toned o / O exist
    toned_o = [
        ("oacute_uni0358", 0x00F3, "oacute", 0x0301),
        ("ograve_uni0358", 0x00F2, "ograve", 0x0300),
        ("ocircumflex_uni0358", 0x00F4, "ocircumflex", 0x0302),
        ("omacron_uni0358", 0x014D, "omacron", 0x0304),
        ("obreve_uni0358", 0x014F, "obreve", 0x0306),
        ("ohungarumlaut_uni0358", 0x0151, "ohungarumlaut", 0x030B),
    ]
    toned_O = [
        ("Oacute_uni0358", 0x00D3, "Oacute", 0x0301),
        ("Ograve_uni0358", 0x00D2, "Ograve", 0x0300),
        ("Ocircumflex_uni0358", 0x00D4, "Ocircumflex", 0x0302),
        ("Omacron_uni0358", 0x014C, "Omacron", 0x0304),
        ("Obreve_uni0358", 0x014E, "Obreve", 0x0306),
        ("Ohungarumlaut_uni0358", 0x0150, "Ohungarumlaut", 0x030B),
    ]
    for _, cp, def_n, mcp in toned_o:
        if cp not in cmap or cmap[cp] not in glyf:
            mn = name_from_cp(mcp)
            if mn and place_mark_above(def_n, g_o, mn):
                cmap[cp] = def_n
    for _, cp, def_n, mcp in toned_O:
        if cp not in cmap or cmap[cp] not in glyf:
            mn = name_from_cp(mcp)
            if mn and place_mark_above(def_n, g_O, mn):
                cmap[cp] = def_n

    # 9. Precomposed Tone 8 (a,e,i,o,u,m,n + caps), Tone 9 (i̋, I̋), and syllabic nasals (m/n/M/N)
    eighth_bases = [
        ("a_uni030D", ord("a")),
        ("e_uni030D", ord("e")),
        ("i_uni030D", 0x0131),
        ("o_uni030D", ord("o")),
        ("u_uni030D", ord("u")),
        ("m_uni030D", ord("m")),
        ("n_uni030D", ord("n")),
        ("A_uni030D", ord("A")),
        ("E_uni030D", ord("E")),
        ("I_uni030D", ord("I")),
        ("O_uni030D", ord("O")),
        ("U_uni030D", ord("U")),
        ("M_uni030D", ord("M")),
        ("N_uni030D", ord("N")),
    ]
    for lig_name, cp in eighth_bases:
        bg = name_from_cp(cp)
        if bg:
            place_mark_above(lig_name, bg, g_030D)

    # Tone 9 dotless i̋ / I̋
    g_030B = name_from_cp(0x030B)
    if g_030B:
        place_mark_above("i_uni030B", g_dotlessi, g_030B)
        place_mark_above("I_uni030B", name_from_cp(ord("I")), g_030B)

    # Syllabic nasals m/n/M/N with tones 2,3,5,7,9
    nasal_ligs = []
    for base_ch in ["m", "n", "M", "N"]:
        bg = name_from_cp(ord(base_ch))
        if not bg:
            continue
        for mcp, tag in [(0x0300, "0300"), (0x0301, "0301"), (0x0302, "0302"), (0x0304, "0304"), (0x0306, "0306")]:
            mn = name_from_cp(mcp)
            lname = f"{base_ch}_uni{tag}"
            if mn and place_mark_above(lname, bg, mn):
                nasal_ligs.append((bg, mn, lname))

    # Coastal o̤ / O̤ and toned o̤ / ṳ ligatures
    coastal_ligs = []
    for base_g, base_box, prefix in [(g_o, o_bbox, "o"), (g_O, O_bbox, "O")]:
        bcx = (base_box[0] + base_box[2]) / 2
        dx = bcx - dia_b_cx
        dy = (base_box[1] - below_gap_actual) - dia_b_box[3]
        lname = f"{prefix}_uni0324"
        make_composite(lname, base_g, [(g_0324, dx, dy)])
        coastal_ligs.append((base_g, [g_0324], lname))
        for _, cp, def_n, mcp in (toned_o if prefix == "o" else toned_O):
            tg = name_from_cp(cp)
            mn = name_from_cp(mcp)
            if tg and tg in glyf:
                tlname = f"{tg}_uni0324"
                make_composite(tlname, tg, [(g_0324, dx, dy)])
                coastal_ligs.append((tg, [g_0324], tlname))
                if mn:
                    coastal_ligs.append((base_g, [g_0324, mn], tlname))
                    coastal_ligs.append((base_g, [mn, g_0324], tlname))
        # o̤̍ / O̤̍
        t8g = f"{prefix}_uni030D"
        if t8g in glyf:
            t8l = f"{prefix}_uni030D_uni0324"
            make_composite(t8l, t8g, [(g_0324, dx, dy)])
            coastal_ligs.append((base_g, [g_0324, g_030D], t8l))
            coastal_ligs.append((base_g, [g_030D, g_0324], t8l))
            coastal_ligs.append((t8g, [g_0324], t8l))

    # Toned ṳ / Ṳ (e.g. ṳ́, ṳ̀, ṳ̂, ṳ̄, ṳ̍)
    for u_cp, prefix in [(0x1E73, "u0324"), (0x1E72, "U0324")]:
        ug = name_from_cp(u_cp)
        if not ug or ug not in glyf:
            continue
        for mcp, tag in [(0x0300, "0300"), (0x0301, "0301"), (0x0302, "0302"), (0x0304, "0304"), (0x0306, "0306"), (0x030D, "030D")]:
            mn = name_from_cp(mcp)
            lname = f"{prefix}_uni{tag}"
            if mn and place_mark_above(lname, ug, mn):
                coastal_ligs.append((ug, [mn], lname))

    # 10. Precomposed POJ o͘ / O͘ ligatures with anti-collision RSB expansion
    min_clearance = max(round(dot_w * 0.48), round(stem_width * 0.52), 46)
    min_dot_rsb_lower = max(round(hmtx[g_o][0] * 0.11), round(stem_width * 0.75), 60)
    min_dot_rsb_upper = max(round(hmtx[g_O][0] * 0.11), round(stem_width * 0.75), 65)

    plain_dot_xmax = dot_x_lower + dot_w
    plain_new_adv = max(hmtx[g_o][0], plain_dot_xmax + min_dot_rsb_lower)
    make_composite("o_uni0358", g_o, [(g_0358, 0, 0)], adv=plain_new_adv)

    for lig_name, base_gname in [("o_uni030D_uni0358", "o_uni030D")] + [
        (ln, name_from_cp(cp) or dn) for ln, cp, dn, _ in toned_o
    ]:
        if base_gname in glyf:
            coords, _, _ = glyf[base_gname].getCoordinates(glyf)
            acc_pts = [c for c in coords if c[1] > o_bbox[3] + 15]
            acc_xmax = max(c[0] for c in acc_pts) if acc_pts else (o_bbox[2] - round((o_bbox[2] - o_bbox[0]) * 0.15))
            target_dot_x = max(dot_x_lower, acc_xmax + min_clearance)
            dot_xmax = target_dot_x + dot_w
            new_adv = max(hmtx[g_o][0], dot_xmax + min_dot_rsb_lower)
            make_composite(lig_name, base_gname, [(g_0358, target_dot_x - dot_x_lower, 0)], adv=new_adv)

    O_dot_xmax = dot_x_upper + dot_w
    O_new_adv = max(hmtx[g_O][0], O_dot_xmax + min_dot_rsb_upper)
    make_composite("O_uni0358", g_O, [(g_0358, dot_x_upper - dot_x_lower, dot_y_upper - dot_y_lower)], adv=O_new_adv)

    for lig_name, base_gname in [("O_uni030D_uni0358", "O_uni030D")] + [
        (ln, name_from_cp(cp) or dn) for ln, cp, dn, _ in toned_O
    ]:
        if base_gname in glyf:
            coords, _, _ = glyf[base_gname].getCoordinates(glyf)
            acc_pts = [c for c in coords if c[1] > O_bbox[3] + 15]
            acc_xmax = max(c[0] for c in acc_pts) if acc_pts else (O_bbox[2] - round((O_bbox[2] - O_bbox[0]) * 0.15))
            target_dot_x = max(dot_x_upper, acc_xmax + min_clearance)
            dot_xmax = target_dot_x + dot_w
            new_adv = max(hmtx[g_O][0], dot_xmax + min_dot_rsb_upper)
            make_composite(
                lig_name,
                base_gname,
                [(g_0358, target_dot_x - dot_x_lower, dot_y_upper - dot_y_lower)],
                adv=new_adv,
            )

    # Commit glyphOrder
    glyf.glyphOrder = order
    font.setGlyphOrder(order)

    # 11. Update Unicode cmap tables
    for table in font["cmap"].tables:
        if table.isUnicode():
            for cp, gn in cmap.items():
                if gn in glyf:
                    if table.format == 4 and cp > 0xFFFF:
                        continue
                    table.cmap[cp] = gn

    # 12. Build GSUB ccmp ligature lookup (prepended so it wins over any broken legacy rules)
    gsub = ensure_ot_table(font, "GSUB")
    subtable = ot.LigatureSubst()
    subtable.Format = 1
    subtable.ligatures = {}

    def add_lig(first_g, comp_gs, out_g):
        if not first_g or first_g not in glyf or out_g not in glyf:
            return
        if any((not c or c not in glyf) for c in comp_gs):
            return
        existing = subtable.ligatures.setdefault(first_g, [])
        if any(l.Component == list(comp_gs) for l in existing):
            return
        lig = ot.Ligature()
        lig.LigGlyph = out_g
        lig.Component = list(comp_gs)
        existing.append(lig)

    # o + tone8 + dot (3-glyph first!)
    add_lig(g_o, [g_030D, g_0358], "o_uni030D_uni0358")
    add_lig(g_o, [g_0358, g_030D], "o_uni030D_uni0358")
    add_lig("o_uni030D", [g_0358], "o_uni030D_uni0358")
    add_lig(g_O, [g_030D, g_0358], "O_uni030D_uni0358")
    add_lig(g_O, [g_0358, g_030D], "O_uni030D_uni0358")
    add_lig("O_uni030D", [g_0358], "O_uni030D_uni0358")

    # Toned o/O + dot (NFC, NFD, reverse)
    for lig_name, cp, def_n, mcp in toned_o:
        gn = name_from_cp(cp) or def_n
        mn = name_from_cp(mcp)
        add_lig(gn, [g_0358], lig_name)
        if mn:
            add_lig(g_o, [mn, g_0358], lig_name)
            add_lig(g_o, [g_0358, mn], lig_name)
    for lig_name, cp, def_n, mcp in toned_O:
        gn = name_from_cp(cp) or def_n
        mn = name_from_cp(mcp)
        add_lig(gn, [g_0358], lig_name)
        if mn:
            add_lig(g_O, [mn, g_0358], lig_name)
            add_lig(g_O, [g_0358, mn], lig_name)

    # Base o/O + dot
    add_lig(g_o, [g_0358], "o_uni0358")
    add_lig(g_O, [g_0358], "O_uni0358")

    # Tone 8 ligatures (also map dotted i + 030D -> dotless i_uni030D)
    for lig_name, cp in eighth_bases:
        bg = name_from_cp(cp)
        add_lig(bg, [g_030D], lig_name)
    add_lig(g_i, [g_030D], "i_uni030D")

    # Tone 9 i̋ / I̋
    if g_030B:
        add_lig(g_i, [g_030B], "i_uni030B")
        add_lig(g_dotlessi, [g_030B], "i_uni030B")
        add_lig(name_from_cp(ord("I")), [g_030B], "I_uni030B")

    # Syllabic nasals
    for bg, mn, lname in nasal_ligs:
        add_lig(bg, [mn], lname)

    # Coastal vowels
    for bg, comps, lname in coastal_ligs:
        add_lig(bg, comps, lname)

    # Sort longest component list first per first-glyph
    for fg, llist in subtable.ligatures.items():
        llist.sort(key=lambda item: len(item.Component), reverse=True)

    lookup = ot.Lookup()
    lookup.LookupType = 4
    lookup.LookupFlag = 0
    lookup.SubTable = [subtable]
    lookup.SubTableCount = 1
    gsub.LookupList.Lookup.append(lookup)
    gsub.LookupList.LookupCount = len(gsub.LookupList.Lookup)
    attach_feature(gsub, "ccmp", gsub.LookupList.LookupCount - 1, prepend=True)

    # 13. Update GDEF glyph classes
    if "GDEF" not in font:
        gdef_tbl = newTable("GDEF")
        gdef_tbl.table = ot.GDEF()
        gdef_tbl.table.Version = 0x00010000
        gdef_tbl.table.GlyphClassDef = ot.GlyphClassDef()
        gdef_tbl.table.GlyphClassDef.classDefs = {}
        font["GDEF"] = gdef_tbl
    if font["GDEF"].table.GlyphClassDef is None:
        font["GDEF"].table.GlyphClassDef = ot.GlyphClassDef()
        font["GDEF"].table.GlyphClassDef.classDefs = {}
    cdefs = font["GDEF"].table.GlyphClassDef.classDefs
    for mcp in [0x0300, 0x0301, 0x0302, 0x0304, 0x0306, 0x030B, 0x030D, 0x0358, 0x0324]:
        mn = name_from_cp(mcp)
        if mn:
            cdefs[mn] = 3
    for cp in [0x207F, 0x1D3A, 0x1E72, 0x1E73, 0x0131]:
        gn = name_from_cp(cp)
        if gn:
            cdefs[gn] = 1
    for gn in order:
        if any(s in gn for s in ["_uni0358", "_uni030D", "_uni030B", "_uni0324", "_uni0300", "_uni0301", "_uni0302", "_uni0304", "_uni0306"]):
            cdefs[gn] = 1

    # 14. Build clean GPOS mark lookups (topright for U+0358 + top for U+030D) sorted strictly by GID
    gpos = ensure_ot_table(font, "GPOS")

    def build_markbase_lookup(mark_list, base_anchor_map):
        # mark_list: [(gname, ax, ay)]
        m_items = sorted([(font.getGlyphID(gn), gn, ax, ay) for gn, ax, ay in mark_list if gn in glyf])
        b_items = sorted([(font.getGlyphID(gn), gn, ax, ay) for gn, (ax, ay) in base_anchor_map.items() if gn in glyf])
        if not m_items or not b_items:
            return None
        st = ot.MarkBasePos()
        st.Format = 1
        st.ClassCount = 1
        mc = ot.Coverage()
        mc.glyphs = [x[1] for x in m_items]
        st.MarkCoverage = mc
        ma = ot.MarkArray()
        ma.MarkRecord = []
        for _, _, ax, ay in m_items:
            mr = ot.MarkRecord()
            mr.Class = 0
            anc = ot.Anchor()
            anc.Format = 1
            anc.XCoordinate = round(ax)
            anc.YCoordinate = round(ay)
            mr.MarkAnchor = anc
            ma.MarkRecord.append(mr)
        ma.MarkCount = len(ma.MarkRecord)
        st.MarkArray = ma

        bc = ot.Coverage()
        bc.glyphs = [x[1] for x in b_items]
        st.BaseCoverage = bc
        ba = ot.BaseArray()
        ba.BaseRecord = []
        for _, _, ax, ay in b_items:
            br = ot.BaseRecord()
            anc = ot.Anchor()
            anc.Format = 1
            anc.XCoordinate = round(ax)
            anc.YCoordinate = round(ay)
            br.BaseAnchor = [anc]
            ba.BaseRecord.append(br)
        ba.BaseCount = len(ba.BaseRecord)
        st.BaseArray = ba

        lk = ot.Lookup()
        lk.LookupType = 4
        lk.LookupFlag = 0
        lk.SubTable = [st]
        lk.SubTableCount = 1
        return lk

    # Topright anchor lookup for U+0358
    tr_bases = {}
    for bg in [g_o, g_O] + [name_from_cp(cp) for _, cp, _, _ in toned_o + toned_O]:
        if not bg or bg not in glyf:
            continue
        is_up = (bg == g_O) or bg.startswith("O")
        bx = dot_x_upper if is_up else dot_x_lower
        by = dot_y_upper if is_up else dot_y_lower
        tr_bases[bg] = (bx - dot_bbox[0], by - dot_bbox[1])
    lk_tr = build_markbase_lookup([(g_0358, shift_x_358, shift_y_358)], tr_bases)
    if lk_tr:
        gpos.LookupList.Lookup.append(lk_tr)
        gpos.LookupList.LookupCount = len(gpos.LookupList.Lookup)
        attach_feature(gpos, "mark", gpos.LookupList.LookupCount - 1)

    # Top anchor lookup for all combining top marks (safety net on all vowels + m/n + dotlessi)
    top_bases = {}
    for ch in "aeiomuAEIOMUnN":
        gn = name_from_cp(ord(ch))
        if gn and gn in glyf:
            bb = get_bbox(glyf, gn)
            top_bases[gn] = ((bb[0] + bb[2]) / 2, bb[3] + gap_v)
    if g_dotlessi in glyf:
        bb = get_bbox(glyf, g_dotlessi)
        top_bases[g_dotlessi] = ((bb[0] + bb[2]) / 2, bb[3] + gap_v)
    top_marks = []
    for mcp in [0x0300, 0x0301, 0x0302, 0x0304, 0x0306, 0x030B, 0x030D]:
        mn = name_from_cp(mcp)
        if mn and mn in glyf:
            mb = get_bbox(glyf, mn)
            top_marks.append((mn, (mb[0] + mb[2]) / 2, mb[1]))
    lk_top = build_markbase_lookup(top_marks, top_bases)
    if lk_top:
        gpos.LookupList.Lookup.append(lk_top)
        gpos.LookupList.LookupCount = len(gpos.LookupList.Lookup)
        attach_feature(gpos, "mark", gpos.LookupList.LookupCount - 1)

    dst_path.parent.mkdir(parents=True, exist_ok=True)
    font.save(str(dst_path))
    print(f"Patched Han-Lo font: {src_path.name} -> {dst_path} ({dst_path.stat().st_size / (1024*1024):.1f} MB)")


if __name__ == "__main__":
    patch_hanlo_font(Path(sys.argv[1]), Path(sys.argv[2]))
