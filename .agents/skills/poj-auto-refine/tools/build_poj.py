#!/usr/bin/env python3
"""
build_poj.py — Add or repair full Taigi Pe̍h-ōe-jī (POJ), Coastal, KPL, and Hakka
Pha̍k-fa-sṳ (客語白話字) support on TrueType (glyf) and OpenType CFF (CFF ) fonts,
including Han-Lo CJK and Monospace.

Design invariants enforced:
  1. Style-matched marks: 50%-height ray-cast stem width, post.italicAngle (0 deg on roman),
     rounded vs sharp terminal detection, curved U-breve (U+0306), hollow ring (U+030A),
     and proportional circumflex.
  2. Supports both glyf (TTF) and CFF (OTF) outline tables uniformly via Recording/Cu2Qu/T2 pens.
  3. Enforces hmtx.lsb == glyph xMin on every added/modified glyph; populates vmtx on CJK fonts
     without modifying any Hanji glyph; locks all POJ/PFS glyphs to cell_width on monospace fonts.
  4. Covers mandatory repertoire: U+0358, U+030D (+ .case), U+030A (hollow ring), U+207F (ⁿ),
     U+1D3A (ᴺ), U+0324 (̤), U+0300/0301/0302/0304/0306/030B, dotless ı/ȷ, ṳ/Ṳ, y/Y tones,
     and all Unicode 17.0 precomposed POJ + Pha̍k-fa-sṳ letters.
  5. Preserves all pre-existing latn/DFLT features, neutralizes `--` -> en-dash ligatures,
     prepends Soft_Dotted + primary ccmp ligatures at GSUB LookupList[0..2] ahead of liga
     (protecting fi̍t/fi̊ from fi-ligature collisions), covers NFC/NFD/dot-first/tone-first,
     wires smcp/c2sc/alternate anchors, anchors *.case marks, and adds IgnoreMarks kerns around ⁿ/ᴺ.
  6. Tone marks stay clear of the letter beside them: a final HarfBuzz pass (fix_neighbor_clearance) measures
     every written pair the context_sweep.py neighbor_collisions gate checks (jī, Tī, fì, îⁿ) and kerns the
     touching / tight ones apart without changing an outline. --neighbor-kerns-only runs just that pass on an
     already built font; --no-neighbor-kerns switches it off.
  7. Added marks follow the font's own accents CASE BY CASE: after the build, style_fit.py measures the acute /
     grave / tilde / dot accent the source font draws for lowercase and for capitals and redraws an added tone-8
     bar, macron, breve, double acute or dot that differs in line count (double-line capitals), weight, capital size
     class, height band or dot shape. One stem weight is not a style. --no-style-fit switches it off; the result is
     in the summary under "style_fit" (`changed`, and `left` for what must be drawn by hand).
"""
import argparse
import copy
import json
import math
import sys
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.pointPen import SegmentToPointPen
from fontTools.pens.recordingPen import DecomposingRecordingPen, RecordingPen
from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables import otTables as ot
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent, GlyphCoordinates, ttProgram
from fontTools.varLib.instancer import instantiateVariableFont


MANDATORY_PRECOMPOSED = [
    (0x00EB, "edieresis", ord("e"), 0x0308, False, False),
    (0x00E1, "aacute", ord("a"), 0x0301, False, False),
    (0x00E0, "agrave", ord("a"), 0x0300, False, False),
    (0x00E2, "acircumflex", ord("a"), 0x0302, False, False),
    (0x0101, "amacron", ord("a"), 0x0304, False, False),
    (0x0103, "abreve", ord("a"), 0x0306, False, False),
    (0x00E5, "aring", ord("a"), 0x030A, False, False),
    (0x00C1, "Aacute", ord("A"), 0x0301, True, False),
    (0x00C0, "Agrave", ord("A"), 0x0300, True, False),
    (0x00C2, "Acircumflex", ord("A"), 0x0302, True, False),
    (0x0100, "Amacron", ord("A"), 0x0304, True, False),
    (0x0102, "Abreve", ord("A"), 0x0306, True, False),
    (0x00C5, "Aring", ord("A"), 0x030A, True, False),
    (0x00E9, "eacute", ord("e"), 0x0301, False, False),
    (0x00E8, "egrave", ord("e"), 0x0300, False, False),
    (0x00EA, "ecircumflex", ord("e"), 0x0302, False, False),
    (0x0113, "emacron", ord("e"), 0x0304, False, False),
    (0x0115, "ebreve", ord("e"), 0x0306, False, False),
    (0x00C9, "Eacute", ord("E"), 0x0301, True, False),
    (0x00C8, "Egrave", ord("E"), 0x0300, True, False),
    (0x00CA, "Ecircumflex", ord("E"), 0x0302, True, False),
    (0x0112, "Emacron", ord("E"), 0x0304, True, False),
    (0x0114, "Ebreve", ord("E"), 0x0306, True, False),
    (0x00ED, "iacute", 0x0131, 0x0301, False, True),
    (0x00EC, "igrave", 0x0131, 0x0300, False, True),
    (0x00EE, "icircumflex", 0x0131, 0x0302, False, True),
    (0x012B, "imacron", 0x0131, 0x0304, False, True),
    (0x012D, "ibreve", 0x0131, 0x0306, False, True),
    (0x00CD, "Iacute", ord("I"), 0x0301, True, False),
    (0x00CC, "Igrave", ord("I"), 0x0300, True, False),
    (0x00CE, "Icircumflex", ord("I"), 0x0302, True, False),
    (0x012A, "Imacron", ord("I"), 0x0304, True, False),
    (0x012C, "Ibreve", ord("I"), 0x0306, True, False),
    (0x00F3, "oacute", ord("o"), 0x0301, False, False),
    (0x00F2, "ograve", ord("o"), 0x0300, False, False),
    (0x00F4, "ocircumflex", ord("o"), 0x0302, False, False),
    (0x014D, "omacron", ord("o"), 0x0304, False, False),
    (0x014F, "obreve", ord("o"), 0x0306, False, False),
    (0x0151, "ohungarumlaut", ord("o"), 0x030B, False, False),
    (0x00D3, "Oacute", ord("O"), 0x0301, True, False),
    (0x00D2, "Ograve", ord("O"), 0x0300, True, False),
    (0x00D4, "Ocircumflex", ord("O"), 0x0302, True, False),
    (0x014C, "Omacron", ord("O"), 0x0304, True, False),
    (0x014E, "Obreve", ord("O"), 0x0306, True, False),
    (0x0150, "Ohungarumlaut", ord("O"), 0x030B, True, False),
    (0x00FA, "uacute", ord("u"), 0x0301, False, False),
    (0x00F9, "ugrave", ord("u"), 0x0300, False, False),
    (0x00FB, "ucircumflex", ord("u"), 0x0302, False, False),
    (0x016B, "umacron", ord("u"), 0x0304, False, False),
    (0x016D, "ubreve", ord("u"), 0x0306, False, False),
    (0x016F, "uring", ord("u"), 0x030A, False, False),
    (0x0171, "uhungarumlaut", ord("u"), 0x030B, False, False),
    (0x00DA, "Uacute", ord("U"), 0x0301, True, False),
    (0x00D9, "Ugrave", ord("U"), 0x0300, True, False),
    (0x00DB, "Ucircumflex", ord("U"), 0x0302, True, False),
    (0x016A, "Umacron", ord("U"), 0x0304, True, False),
    (0x016C, "Ubreve", ord("U"), 0x0306, True, False),
    (0x016E, "Uring", ord("U"), 0x030A, True, False),
    (0x0170, "Uhungarumlaut", ord("U"), 0x030B, True, False),
    (0x00FD, "yacute", ord("y"), 0x0301, False, False),
    (0x1EF3, "ygrave", ord("y"), 0x0300, False, False),
    (0x0177, "ycircumflex", ord("y"), 0x0302, False, False),
    (0x0233, "ymacron", ord("y"), 0x0304, False, False),
    (0x1E99, "yring", ord("y"), 0x030A, False, False),
    (0x00DD, "Yacute", ord("Y"), 0x0301, True, False),
    (0x1EF2, "Ygrave", ord("Y"), 0x0300, True, False),
    (0x0176, "Ycircumflex", ord("Y"), 0x0302, True, False),
    (0x0232, "Ymacron", ord("Y"), 0x0304, True, False),
    (0x0144, "nacute", ord("n"), 0x0301, False, False),
    (0x0143, "Nacute", ord("N"), 0x0301, True, False),
    (0x01F9, "ngrave", ord("n"), 0x0300, False, False),
    (0x01F8, "Ngrave", ord("N"), 0x0300, True, False),
    (0x1E3F, "macute", ord("m"), 0x0301, False, False),
    (0x1E3E, "Macute", ord("M"), 0x0301, True, False),
]


def sample_recording_points(commands):
    """Flatten recording commands into dense polygon points for ray-casts and distance queries."""
    pts = []
    cur = (0.0, 0.0)
    for op, args in commands:
        if op == "moveTo":
            cur = args[0]
            pts.append(cur)
        elif op == "lineTo":
            nx, ny = args[0]
            for k in (0.25, 0.5, 0.75, 1.0):
                pts.append((cur[0] + (nx - cur[0]) * k, cur[1] + (ny - cur[1]) * k))
            cur = (nx, ny)
        elif op in ("curveTo", "qCurveTo") and args:
            p0 = cur
            if op == "curveTo" and len(args) == 3:
                p1, p2, p3 = args
                for step in range(1, 13):
                    k = step / 12.0
                    u = 1.0 - k
                    x = u**3 * p0[0] + 3 * u**2 * k * p1[0] + 3 * u * k**2 * p2[0] + k**3 * p3[0]
                    y = u**3 * p0[1] + 3 * u**2 * k * p1[1] + 3 * u * k**2 * p2[1] + k**3 * p3[1]
                    pts.append((x, y))
                cur = p3
            elif op == "qCurveTo":
                # Sample quadratic spline segments densely, including all-off-curve contours (args[-1] is None)
                if args[-1] is None:
                    off = args[:-1]
                    n_off = len(off)
                    if n_off >= 2:
                        prev = ((off[-1][0] + off[0][0]) * 0.5, (off[-1][1] + off[0][1]) * 0.5)
                        pts.append(prev)
                        for idx in range(n_off):
                            pt = off[idx]
                            nxt = off[(idx + 1) % n_off]
                            end_pt = ((pt[0] + nxt[0]) * 0.5, (pt[1] + nxt[1]) * 0.5)
                            for step in range(1, 7):
                                k = step / 6.0
                                u = 1.0 - k
                                pts.append((
                                    u * u * prev[0] + 2 * u * k * pt[0] + k * k * end_pt[0],
                                    u * u * prev[1] + 2 * u * k * pt[1] + k * k * end_pt[1],
                                ))
                            prev = end_pt
                        cur = prev
                else:
                    prev = cur
                    for idx, pt in enumerate(args[:-1]):
                        if pt is None:
                            continue
                        nxt = args[idx + 1]
                        if nxt is None:
                            continue
                        end_pt = nxt if idx == len(args) - 2 else ((pt[0] + nxt[0]) * 0.5, (pt[1] + nxt[1]) * 0.5)
                        for step in range(1, 7):
                            k = step / 6.0
                            u = 1.0 - k
                            pts.append((
                                u * u * prev[0] + 2 * u * k * pt[0] + k * k * end_pt[0],
                                u * u * prev[1] + 2 * u * k * pt[1] + k * k * end_pt[1],
                            ))
                        prev = end_pt
                    pts.append(args[-1])
                    cur = args[-1]
    return pts


def split_recorded_contours(commands):
    """Split a RecordingPen value list into [(bbox, commands), ...]."""
    contours, cur = [], []
    for op, args in commands:
        cur.append((op, args))
        if op in ("closePath", "endPath"):
            if cur:
                contours.append(cur)
            cur = []
    if cur:
        contours.append(cur)
    out = []
    for c in contours:
        bp = BoundsPen(None)
        for op, args in c:
            getattr(bp, op)(*args)
        if bp.bounds:
            out.append((bp.bounds, c))
    return out


def replay_commands(commands, pen):
    for op, args in commands:
        getattr(pen, op)(*args)


def transform_commands(commands, sx=1.0, sy=1.0, dx=0.0, dy=0.0):
    rp = RecordingPen()
    tp = TransformPen(rp, (sx, 0, 0, sy, dx, dy))
    replay_commands(commands, tp)
    return rp.value


class OutlineBackend:
    """Unified outline access and glyph synthesis for both glyf (TTF) and CFF (OTF)."""

    def __init__(self, font: TTFont):
        self.font = font
        self.is_cff = "CFF " in font
        self.glyf = font["glyf"] if "glyf" in font else None
        self.hmtx = font["hmtx"]
        self.vmtx = font["vmtx"] if "vmtx" in font else None
        self.upm = font["head"].unitsPerEm
        self.order = list(font.getGlyphOrder())
        self.colr_v0 = font["COLR"].ColorLayers if ("COLR" in font and font["COLR"].version == 0) else None
        if self.is_cff:
            self.cff = font["CFF "].cff
            self.top_dict = self.cff.topDictIndex[0]
            if hasattr(self.top_dict, "ROS"):
                raise ValueError(
                    "CID-keyed CFF OTFs (with ROS/FDSelect) are not supported by binary build_poj.py; "
                    "edit font sources via poj-mark-design Path A or convert to TTF/name-keyed OTF first."
                )
        self._gs = None
        self._bbox_cache = {}
        self._rec_cache = {}
        self._touched = set()

    def glyph_set(self):
        if self._gs is None:
            self._gs = self.font.getGlyphSet()
        return self._gs

    def invalidate(self, gname=None):
        self._gs = None
        if gname:
            self._bbox_cache.pop(gname, None)
            self._rec_cache.pop(gname, None)
        else:
            self._bbox_cache.clear()
            self._rec_cache.clear()

    def exists(self, gname):
        if not gname:
            return False
        if self.is_cff:
            return gname in self.top_dict.CharStrings
        return gname in self.glyf

    def is_empty(self, gname):
        if not self.exists(gname):
            return True
        if self.is_cff:
            b = self.get_bbox(gname)
            return b == (0, 0, 0, 0)
        return self.glyf[gname].numberOfContours == 0

    def record_glyph(self, gname):
        if gname not in self._rec_cache:
            if not self.exists(gname):
                self._rec_cache[gname] = []
            else:
                gs = self.glyph_set()
                rp = DecomposingRecordingPen(gs)
                gs[gname].draw(rp)
                self._rec_cache[gname] = rp.value
        return self._rec_cache[gname]

    def get_bbox(self, gname):
        if not gname or not self.exists(gname):
            return (0, 0, 0, 0)
        if gname not in self._bbox_cache:
            gs = self.glyph_set()
            bp = BoundsPen(gs)
            gs[gname].draw(bp)
            b = bp.bounds
            self._bbox_cache[gname] = tuple(int(round(v)) for v in b) if b else (0, 0, 0, 0)
        return self._bbox_cache[gname]

    def get_points(self, gname):
        cmds = self.record_glyph(gname)
        return sample_recording_points(cmds)

    def _set_cff_charstring(self, gname, cs):
        cstrs = self.top_dict.CharStrings
        if getattr(cstrs, "charStringsAreIndexed", 0):
            if gname in cstrs.charStrings:
                idx = cstrs.charStrings[gname]
                cstrs.charStringsIndex[idx] = cs
            else:
                idx = len(cstrs.charStringsIndex)
                cstrs.charStringsIndex.append(cs)
                cstrs.charStrings[gname] = idx
                if gname not in self.top_dict.charset:
                    self.top_dict.charset.append(gname)
        else:
            cstrs.charStrings[gname] = cs
            if gname not in self.top_dict.charset:
                self.top_dict.charset.append(gname)

    def add_glyph_from_commands(self, gname, commands, adv, v_metric=None, is_cubic_ccw=False):
        """Store a simple glyph from RecordingPen commands.

        is_cubic_ccw=True indicates newly synthesized CCW cubic paths (used by bar/breve/circumflex),
        which are converted via ReverseContourPen + Cu2QuPen when targeting glyf.
        """
        adv = int(round(adv))
        if self.is_cff:
            priv = getattr(self.top_dict, "Private", None)
            if priv is None and hasattr(self.top_dict, "FDArray") and self.top_dict.FDArray:
                priv = self.top_dict.FDArray[0].Private
            nom_w = getattr(priv, "nominalWidthX", 0) or 0
            def_w = getattr(priv, "defaultWidthX", 0) or 0
            cs_width = None if adv == def_w else (adv - nom_w)
            pen = T2CharStringPen(width=cs_width, glyphSet=None)
            replay_commands(commands, pen)
            cs = pen.getCharString(private=priv, globalSubrs=self.cff.GlobalSubrs)
            self._set_cff_charstring(gname, cs)
            cs_bounds = cs.calcBounds(None)
            lsb = int(round(cs_bounds[0])) if cs_bounds else 0
        else:
            tpen = TTGlyphPen(None)
            target_pen = tpen
            if is_cubic_ccw:
                target_pen = Cu2QuPen(ReverseContourPen(tpen), max_err=1.0, reverse_direction=False)
            replay_commands(commands, target_pen)
            gl = tpen.glyph()
            if gl.numberOfContours > 0 and hasattr(gl, "coordinates"):
                gl.coordinates = GlyphCoordinates([(int(round(x)), int(round(y))) for x, y in gl.coordinates])
            gl.program = ttProgram.Program()
            self.glyf[gname] = gl
            try:
                gl.recalcBounds(self.glyf)
                lsb = gl.xMin if gl.numberOfContours != 0 else 0
            except Exception:
                lsb = 0
        self.hmtx[gname] = (adv, int(round(lsb)))
        if self.vmtx is not None:
            vm = v_metric if v_metric is not None else ((0, 0) if adv == 0 else (self.upm, 0))
            self.vmtx[gname] = (int(round(vm[0])), int(round(vm[1])))
        if gname not in self.order:
            self.order.append(gname)
        self._touched.add(gname)
        self.invalidate(gname)

    def _mirror_colr_v0(self, gname, base_name, extra_comps, adv, v_m):
        if self.colr_v0 is None or base_name not in self.colr_v0:
            return
        from fontTools.ttLib.tables.C_O_L_R_ import LayerRecord

        base_layers = self.colr_v0[base_name]
        layers = [LayerRecord(lr.name, lr.colorID) for lr in base_layers]
        pal_id = base_layers[-1].colorID if base_layers else 0xFFFF
        for cname, cx, cy in extra_comps:
            if not self.exists(cname):
                continue
            m_layer = f"{gname}__colr_{cname}"
            m_cmds = transform_commands(self.record_glyph(cname), 1.0, 1.0, cx, cy)
            if m_cmds:
                self.add_glyph_from_commands(m_layer, m_cmds, adv, v_metric=v_m, is_cubic_ccw=False)
                layers.append(LayerRecord(m_layer, pal_id))
        self.colr_v0[gname] = layers

    def make_composite(self, gname, base_name, extra_comps, adv=None, mono_cell=None):
        """Build a composite glyph (or flattened CFF charstring) and sync hmtx/vmtx/COLR."""
        if not base_name or not self.exists(base_name):
            return
        if adv is None:
            adv = mono_cell if mono_cell else self.hmtx[base_name][0]
        adv = int(round(adv))
        base_ymax = self.get_bbox(base_name)[3]
        v_m = self.vmtx.metrics.get(base_name, (self.upm, 0)) if self.vmtx is not None else None
        if self.is_cff:
            cmds = list(self.record_glyph(base_name))
            for cname, cx, cy in extra_comps:
                if cname and self.exists(cname):
                    cmds.extend(transform_commands(self.record_glyph(cname), 1.0, 1.0, cx, cy))
            self.add_glyph_from_commands(gname, cmds, adv, v_metric=v_m, is_cubic_ccw=False)
            if self.vmtx is not None and v_m is not None:
                new_ymax = self.get_bbox(gname)[3]
                self.vmtx[gname] = (int(round(v_m[0])), int(round(v_m[1] - (new_ymax - base_ymax))))
            self._mirror_colr_v0(gname, base_name, extra_comps, adv, self.vmtx[gname] if self.vmtx is not None else None)
            return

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
            if not cname or not self.exists(cname):
                continue
            c = GlyphComponent()
            c.glyphName = cname
            c.x = int(round(cx))
            c.y = int(round(cy))
            c.flags = 0x0004
            comps.append(c)
        g.components = comps
        self.glyf[gname] = g
        try:
            g.recalcBounds(self.glyf)
            actual_lsb = g.xMin
            new_ymax = g.yMax
        except Exception:
            actual_lsb = self.hmtx[base_name][1]
            new_ymax = base_ymax
        self.hmtx[gname] = (adv, int(round(actual_lsb)))
        if self.vmtx is not None and v_m is not None:
            adj_vm = (int(round(v_m[0])), int(round(v_m[1] - (new_ymax - base_ymax))))
            self.vmtx[gname] = adj_vm
        else:
            adj_vm = None
        if gname not in self.order:
            self.order.append(gname)
        self._touched.add(gname)
        self.invalidate(gname)
        self._mirror_colr_v0(gname, base_name, extra_comps, adv, adj_vm)

    def make_scaled_glyph(self, gname, src_name, sx, sy, dx, dy, adv, v_metric=None):
        """Create a scaled/shifted copy (component in glyf when orthogonal, outlined in CFF)."""
        if not src_name or not self.exists(src_name):
            return
        if self.is_cff:
            cmds = transform_commands(self.record_glyph(src_name), sx, sy, dx, dy)
            self.add_glyph_from_commands(gname, cmds, adv, v_metric=v_metric, is_cubic_ccw=False)
        else:
            comp = GlyphComponent()
            comp.glyphName = src_name
            comp.flags = 0x1004  # ROUND_XY_TO_GRID | UNSCALED_COMPONENT_OFFSET
            comp.transform = ((sx, 0), (0, sy))
            comp.x = int(round(dx))
            comp.y = int(round(dy))
            gl = Glyph()
            gl.numberOfContours = -1
            gl.components = [comp]
            self.glyf[gname] = gl
            try:
                gl.recalcBounds(self.glyf)
                actual_lsb = gl.xMin
            except Exception:
                actual_lsb = 0
            self.hmtx[gname] = (int(round(adv)), int(round(actual_lsb)))
            if self.vmtx is not None:
                vm = v_metric if v_metric is not None else (self.upm, 0)
                self.vmtx[gname] = (int(round(vm[0])), int(round(vm[1])))
            if gname not in self.order:
                self.order.append(gname)
            self._touched.add(gname)
            self.invalidate(gname)

        if self.colr_v0 is not None and src_name in self.colr_v0:
            from fontTools.ttLib.tables.C_O_L_R_ import LayerRecord

            layers = []
            for idx, lr in enumerate(self.colr_v0[src_name]):
                if not self.exists(lr.name):
                    continue
                l_name = f"{gname}__colr_{idx}"
                l_cmds = transform_commands(self.record_glyph(lr.name), sx, sy, dx, dy)
                if l_cmds:
                    self.add_glyph_from_commands(l_name, l_cmds, adv, v_metric=v_metric, is_cubic_ccw=False)
                    layers.append(LayerRecord(l_name, lr.colorID))
            if layers:
                self.colr_v0[gname] = layers

    def commit(self, cmap):
        self.font.setGlyphOrder(self.order)
        if self.is_cff:
            self.top_dict.charset = list(self.order)
            all_bounds = [self.get_bbox(gn) for gn in self.order if not self.is_empty(gn)]
            if all_bounds:
                self.top_dict.FontBBox = [
                    min(b[0] for b in all_bounds),
                    min(b[1] for b in all_bounds),
                    max(b[2] for b in all_bounds),
                    max(b[3] for b in all_bounds),
                ]
        else:
            sync_lsb_gns = set(self._touched) | {
                gn for gn in self.order
                if "_uni03" in gn or gn.endswith((".pojsc", ".poj"))
            }
            for gn in sync_lsb_gns:
                if gn in self.glyf:
                    gl = self.glyf[gn]
                    if gl.numberOfContours != 0:
                        try:
                            gl.recalcBounds(self.glyf)
                            self.hmtx[gn] = (self.hmtx[gn][0], gl.xMin)
                        except Exception:
                            pass
            self.glyf.glyphOrder = self.order
        for table in self.font["cmap"].tables:
            if table.isUnicode():
                for cp, gn in cmap.items():
                    if self.exists(gn):
                        if table.format == 4 and cp > 0xFFFF:
                            continue
                        table.cmap[cp] = gn


# ── Cubic CCW shape generators (converted automatically to CW quadratic for glyf) ──

def draw_bar_ccw(xmin, ymin, xmax, ymax, slant_deg=0.0, rounded=False):
    cy = ymin
    t = math.tan(math.radians(-slant_deg))

    def sh(x, y):
        return (x + (y - cy) * t, float(y))

    rp = RecordingPen()
    w = xmax - xmin
    h = ymax - ymin
    if rounded and w >= 6 and h > w * 1.4:
        r = w * 0.5
        cx = (xmin + xmax) * 0.5
        k = 0.55228475 * r
        rp.moveTo(sh(xmin, ymin + r))
        rp.curveTo(sh(xmin, ymin + r - k), sh(cx - k, ymin), sh(cx, ymin))
        rp.curveTo(sh(cx + k, ymin), sh(xmax, ymin + r - k), sh(xmax, ymin + r))
        rp.lineTo(sh(xmax, ymax - r))
        rp.curveTo(sh(xmax, ymax - r + k), sh(cx + k, ymax), sh(cx, ymax))
        rp.curveTo(sh(cx - k, ymax), sh(xmin, ymax - r + k), sh(xmin, ymax - r))
        rp.closePath()
    else:
        rp.moveTo(sh(xmin, ymin))
        rp.lineTo(sh(xmax, ymin))
        rp.lineTo(sh(xmax, ymax))
        rp.lineTo(sh(xmin, ymax))
        rp.closePath()
    return rp.value


def draw_breve_ccw(width, height, stroke, y_bottom):
    hw = max(2.0, width / 2.0)
    st = max(1.0, min(float(stroke), max(1.0, height / 2.0)))
    yb = float(y_bottom)
    yt = yb + max(st + 2.0, float(height))
    k_out_x = hw * 0.55
    k_out_y = (yt - yb) * 0.55
    ihw = max(1.0, hw - st)
    k_in_x = ihw * 0.55
    k_in_y = max(1.0, (yt - (yb + st)) * 0.55)
    rp = RecordingPen()
    rp.moveTo((-hw, yt))
    rp.curveTo((-hw, yt - k_out_y), (-k_out_x, yb), (0.0, yb))
    rp.curveTo((k_out_x, yb), (hw, yt - k_out_y), (hw, yt))
    rp.lineTo((ihw, yt))
    rp.curveTo((ihw, yt - k_in_y), (k_in_x, yb + st), (0.0, yb + st))
    rp.curveTo((-k_in_x, yb + st), (-ihw, yt - k_in_y), (-ihw, yt))
    rp.closePath()
    return rp.value


def draw_circumflex_ccw(width, height, stroke, y_bottom):
    hw = max(2.0, width / 2.0)
    st = max(1.0, min(float(stroke), max(1.0, height / 2.0)))
    yb = float(y_bottom)
    yt = yb + max(st + 2.0, float(height))
    rp = RecordingPen()
    rp.moveTo((-hw, yb))
    rp.lineTo((-hw + st, yb))
    rp.lineTo((0.0, yt - st))
    rp.lineTo((hw - st, yb))
    rp.lineTo((hw, yb))
    rp.lineTo((0.0, yt))
    rp.closePath()
    return rp.value


def draw_ring_ccw(outer_d, stroke, y_bottom, slant_deg=0.0):
    """Hollow ring combining mark (CCW outer circle + CW inner hole for is_cubic_ccw=True)."""
    r_out = max(2.0, float(outer_d) * 0.5)
    st = max(1.0, min(float(stroke), r_out * 0.65))
    r_in = max(0.8, r_out - st)
    yb = float(y_bottom)
    cy = yb + r_out
    t = math.tan(math.radians(-slant_deg))

    def sh(x, y):
        return (x + (y - yb) * t, float(y))

    ko = 0.55228475 * r_out
    ki = 0.55228475 * r_in
    rp = RecordingPen()
    # Outer contour CCW (3 -> 12 -> 9 -> 6 -> 3)
    rp.moveTo(sh(r_out, cy))
    rp.curveTo(sh(r_out, cy + ko), sh(ko, cy + r_out), sh(0.0, cy + r_out))
    rp.curveTo(sh(-ko, cy + r_out), sh(-r_out, cy + ko), sh(-r_out, cy))
    rp.curveTo(sh(-r_out, cy - ko), sh(-ko, cy - r_out), sh(0.0, cy - r_out))
    rp.curveTo(sh(ko, cy - r_out), sh(r_out, cy - ko), sh(r_out, cy))
    rp.closePath()
    # Inner hole CW (3 -> 6 -> 9 -> 12 -> 3)
    rp.moveTo(sh(r_in, cy))
    rp.curveTo(sh(r_in, cy - ki), sh(ki, cy - r_in), sh(0.0, cy - r_in))
    rp.curveTo(sh(-ki, cy - r_in), sh(-r_in, cy - ki), sh(-r_in, cy))
    rp.curveTo(sh(-r_in, cy + ki), sh(-ki, cy + r_in), sh(0.0, cy + r_in))
    rp.curveTo(sh(ki, cy + r_in), sh(r_in, cy + ki), sh(r_in, cy))
    rp.closePath()
    return rp.value


def measure_stem_width_at_mid(backend: OutlineBackend, gname):
    cs = split_recorded_contours(backend.record_glyph(gname))
    if not cs:
        return None
    ymin = min(b[1] for b, _ in cs)
    ymax = max(b[3] for b, _ in cs)
    ymid = (ymin + ymax) * 0.50
    edges = []
    for _, cmds in cs:
        poly = []
        cur = (0.0, 0.0)
        for op, args in cmds:
            if op == "moveTo":
                cur = args[0]
                poly.append(cur)
            elif op == "lineTo":
                cur = args[0]
                poly.append(cur)
            elif op in ("curveTo", "qCurveTo") and args:
                if op == "curveTo" and len(args) == 3:
                    p0, p1, p2, p3 = cur, args[0], args[1], args[2]
                    for k in (0.25, 0.5, 0.75, 1.0):
                        u = 1.0 - k
                        poly.append((
                            u**3 * p0[0] + 3 * u**2 * k * p1[0] + 3 * u * k**2 * p2[0] + k**3 * p3[0],
                            u**3 * p0[1] + 3 * u**2 * k * p1[1] + 3 * u * k**2 * p2[1] + k**3 * p3[1],
                        ))
                    cur = p3
                else:
                    if args[-1] is None:
                        off = args[:-1]
                        n_off = len(off)
                        if n_off >= 2:
                            prev = ((off[-1][0] + off[0][0]) * 0.5, (off[-1][1] + off[0][1]) * 0.5)
                            poly.append(prev)
                            for idx in range(n_off):
                                pt = off[idx]
                                nxt = off[(idx + 1) % n_off]
                                end_pt = ((pt[0] + nxt[0]) * 0.5, (pt[1] + nxt[1]) * 0.5)
                                for k in (0.25, 0.5, 0.75, 1.0):
                                    u = 1.0 - k
                                    poly.append((
                                        u * u * prev[0] + 2 * u * k * pt[0] + k * k * end_pt[0],
                                        u * u * prev[1] + 2 * u * k * pt[1] + k * k * end_pt[1],
                                    ))
                                prev = end_pt
                            cur = prev
                    else:
                        prev = cur
                        for idx, pt in enumerate(args[:-1]):
                            if pt is None:
                                continue
                            nxt = args[idx + 1]
                            if nxt is None:
                                continue
                            end_pt = nxt if idx == len(args) - 2 else ((pt[0] + nxt[0]) * 0.5, (pt[1] + nxt[1]) * 0.5)
                            for k in (0.25, 0.5, 0.75, 1.0):
                                u = 1.0 - k
                                poly.append((
                                    u * u * prev[0] + 2 * u * k * pt[0] + k * k * end_pt[0],
                                    u * u * prev[1] + 2 * u * k * pt[1] + k * k * end_pt[1],
                                ))
                            prev = end_pt
                        poly.append(args[-1])
                        cur = args[-1]
        n = len(poly)
        for i in range(n):
            x1, y1 = poly[i]
            x2, y2 = poly[(i + 1) % n]
            if (y1 <= ymid < y2) or (y2 <= ymid < y1):
                t = (ymid - y1) / (y2 - y1)
                edges.append(x1 + t * (x2 - x1))
    edges.sort()
    spans = [edges[i + 1] - edges[i] for i in range(0, len(edges) - 1, 2) if edges[i + 1] > edges[i]]
    return min(spans) if spans else None


def has_rounded_terminals(backend: OutlineBackend, gnames):
    off_total, pt_total = 0, 0
    for gn in gnames:
        if not gn or backend.is_empty(gn):
            continue
        b = backend.get_bbox(gn)
        h = max(1, b[3] - b[1])
        for op, args in backend.record_glyph(gn):
            if op in ("curveTo", "qCurveTo"):
                for p in args[:-1]:
                    if p and (p[1] >= b[3] - h * 0.18 or p[1] <= b[1] + h * 0.18):
                        pt_total += 1
                        off_total += 1
                end = args[-1]
                if end and (end[1] >= b[3] - h * 0.18 or end[1] <= b[1] + h * 0.18):
                    pt_total += 1
            elif op == "lineTo" and args:
                p = args[0]
                if p[1] >= b[3] - h * 0.18 or p[1] <= b[1] + h * 0.18:
                    pt_total += 1
    return pt_total >= 4 and (off_total / pt_total) >= 0.30


def min_dist_to_box(pts, box):
    x0, y0, x1, y1 = box
    best = 1e9
    for x, y in pts:
        dx = max(x0 - x, 0, x - x1)
        dy = max(y0 - y, 0, y - y1)
        d = math.hypot(dx, dy)
        if d < best:
            best = d
    return best


def ensure_ot_table(font, tag):
    if tag not in font:
        tbl = newTable(tag)
        ot_cls = ot.GSUB if tag == "GSUB" else ot.GPOS
        t = ot_cls()
        t.Version = 0x00010000
        t.ScriptList = ot.ScriptList()
        recs = []
        for stag in ("DFLT", "latn"):
            sr = ot.ScriptRecord()
            sr.ScriptTag = stag
            sr.Script = ot.Script()
            sr.Script.DefaultLangSys = ot.DefaultLangSys()
            sr.Script.DefaultLangSys.LookupOrder = None
            sr.Script.DefaultLangSys.ReqFeatureIndex = 0xFFFF
            sr.Script.DefaultLangSys.FeatureIndex = []
            sr.Script.LangSysRecord = []
            sr.Script.LangSysCount = 0
            recs.append(sr)
        t.ScriptList.ScriptRecord = recs
        t.ScriptList.ScriptCount = len(recs)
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
        dflt_ls = next((sr.Script.DefaultLangSys for sr in t.ScriptList.ScriptRecord
                        if sr.ScriptTag == "DFLT" and sr.Script.DefaultLangSys), None)
        for stag in ("DFLT", "latn"):
            if not any(sr.ScriptTag == stag for sr in t.ScriptList.ScriptRecord):
                sr = ot.ScriptRecord()
                sr.ScriptTag = stag
                sr.Script = ot.Script()
                sr.Script.DefaultLangSys = ot.DefaultLangSys()
                sr.Script.DefaultLangSys.LookupOrder = None
                sr.Script.DefaultLangSys.ReqFeatureIndex = 0xFFFF
                sr.Script.DefaultLangSys.FeatureIndex = []
                if stag == "latn" and dflt_ls is not None:
                    # Latin text used DFLT until now: the new latn script must start with the same features,
                    # or the font's own kern / liga / mark silently stop applying to Latin text.
                    sr.Script.DefaultLangSys.ReqFeatureIndex = dflt_ls.ReqFeatureIndex
                    sr.Script.DefaultLangSys.FeatureIndex = list(dflt_ls.FeatureIndex or [])
                    sr.Script.DefaultLangSys.FeatureCount = len(sr.Script.DefaultLangSys.FeatureIndex)
                sr.Script.LangSysRecord = []
                sr.Script.LangSysCount = 0
                t.ScriptList.ScriptRecord.append(sr)
        t.ScriptList.ScriptRecord.sort(key=lambda sr: sr.ScriptTag)
        t.ScriptList.ScriptCount = len(t.ScriptList.ScriptRecord)
        if t.FeatureList is None:
            t.FeatureList = ot.FeatureList()
            t.FeatureList.FeatureRecord = []
        if t.LookupList is None:
            t.LookupList = ot.LookupList()
            t.LookupList.Lookup = []
    return font[tag].table


def shift_gsub_lookup_indices(gsub, shift):
    """Shift all existing LookupListIndex entries in GSUB by +shift before prepending lookups."""
    if shift <= 0:
        return
    if hasattr(gsub, "ensureDecompiled"):
        try:
            gsub.ensureDecompiled(recurse=True)
        except Exception:
            pass
    visited = set()

    def walk(obj):
        oid = id(obj)
        if oid in visited:
            return
        visited.add(oid)
        if isinstance(obj, ot.Feature):
            if obj.LookupListIndex:
                obj.LookupListIndex = [i + shift for i in obj.LookupListIndex]
        elif isinstance(obj, ot.SubstLookupRecord):
            obj.LookupListIndex += shift
        elif hasattr(ot, "SeqLookup") and isinstance(obj, ot.SeqLookup):
            obj.LookupListIndex += shift
        elif hasattr(ot, "LookupIndexList") and isinstance(obj, ot.LookupIndexList):
            if getattr(obj, "LookupIndex", None):
                obj.LookupIndex = [i + shift for i in obj.LookupIndex]
        if isinstance(obj, list):
            for x in obj:
                walk(x)
        elif isinstance(obj, dict):
            for x in obj.values():
                walk(x)
        elif hasattr(obj, "__dict__"):
            for x in obj.__dict__.values():
                walk(x)

    walk(gsub)


def _remap_feature_indices(ot_table, old_to_new: dict):
    """Remap all FeatureIndex / ReqFeatureIndex references after inserting/sorting FeatureList."""
    if ot_table.ScriptList:
        for srec in ot_table.ScriptList.ScriptRecord:
            lang_list = []
            if srec.Script.DefaultLangSys:
                lang_list.append(srec.Script.DefaultLangSys)
            for lrec in (srec.Script.LangSysRecord or []):
                lang_list.append(lrec.LangSys)
            for ls in lang_list:
                if ls.ReqFeatureIndex != 0xFFFF and ls.ReqFeatureIndex in old_to_new:
                    ls.ReqFeatureIndex = old_to_new[ls.ReqFeatureIndex]
                if ls.FeatureIndex:
                    ls.FeatureIndex = sorted(old_to_new.get(fi, fi) for fi in ls.FeatureIndex)
                    ls.FeatureCount = len(ls.FeatureIndex)
    fv = getattr(ot_table, "FeatureVariations", None)
    if fv and getattr(fv, "FeatureVariationRecord", None):
        for fvr in fv.FeatureVariationRecord:
            fts = getattr(fvr, "FeatureTableSubstitution", None)
            if fts and getattr(fts, "SubstitutionRecord", None):
                for srec in fts.SubstitutionRecord:
                    if srec.FeatureIndex in old_to_new:
                        srec.FeatureIndex = old_to_new[srec.FeatureIndex]


def attach_feature(ot_table, feat_tag, lookup_idx, prepend=False):
    """Make lookup_idx reachable through feat_tag in every DFLT/latn language system.

    Never gives a language system a second feat_tag feature (HarfBuzz uses only the first one per
    language system, so a second one hides either the font's own lookups or ours):
    - a feat_tag FeatureRecord used only by DFLT/latn gets the lookup in place;
    - one shared with other scripts is cloned (its own lookups + ours) and the clone replaces it in
      DFLT/latn only, so other scripts are untouched; FeatureVariations substitutions are mirrored;
    - DFLT/latn language systems without any feat_tag feature get one new feature holding the lookup.
    """
    import copy

    def add(flist):
        if lookup_idx not in flist:
            if prepend:
                flist.insert(0, lookup_idx)
            else:
                flist.append(lookup_idx)

    latin_srecs = [s for s in ot_table.ScriptList.ScriptRecord if s.ScriptTag in ("DFLT", "latn")]
    for srec in latin_srecs:
        if srec.Script.DefaultLangSys is None:
            dls = ot.DefaultLangSys()
            dls.LookupOrder = None
            dls.ReqFeatureIndex = 0xFFFF
            dls.FeatureIndex = []
            dls.FeatureCount = 0
            srec.Script.DefaultLangSys = dls

    def latin_langsys():
        for srec in latin_srecs:
            yield srec.Script.DefaultLangSys
            for lrec in (srec.Script.LangSysRecord or []):
                yield lrec.LangSys

    other_fidxs = set()
    for srec in ot_table.ScriptList.ScriptRecord:
        if srec.ScriptTag in ("DFLT", "latn"):
            continue
        if srec.Script.DefaultLangSys:
            other_fidxs.update(srec.Script.DefaultLangSys.FeatureIndex or [])
        for lrec in (srec.Script.LangSysRecord or []):
            other_fidxs.update(lrec.LangSys.FeatureIndex or [])

    recs = ot_table.FeatureList.FeatureRecord
    used = sorted({fi for ls in latin_langsys() for fi in (ls.FeatureIndex or [])
                   if recs[fi].FeatureTag == feat_tag})
    fv = getattr(ot_table, "FeatureVariations", None)
    fv_subs = []
    if fv and getattr(fv, "FeatureVariationRecord", None):
        for fvr in fv.FeatureVariationRecord:
            fts = getattr(fvr, "FeatureTableSubstitution", None)
            if fts and getattr(fts, "SubstitutionRecord", None):
                fv_subs.append(fts)

    # 1. Latin-only records: in place (incl. their FeatureVariations substitutions)
    for fi in used:
        if fi not in other_fidxs:
            flist = recs[fi].Feature.LookupListIndex
            add(flist)
            recs[fi].Feature.LookupCount = len(flist)
            for fts in fv_subs:
                for sub in fts.SubstitutionRecord:
                    if sub.FeatureIndex == fi and sub.Feature:
                        add(sub.Feature.LookupListIndex)
                        sub.Feature.LookupCount = len(sub.Feature.LookupListIndex)

    # 2. New records to insert: a clone per shared record, plus one for Latin langsys without feat_tag
    pending = []  # (key, Feature, source fidx or None)
    for fi in used:
        if fi in other_fidxs:
            feat = copy.deepcopy(recs[fi].Feature)
            add(feat.LookupListIndex)
            feat.LookupCount = len(feat.LookupListIndex)
            pending.append((fi, feat, fi))
    if any(not any(recs[fi].FeatureTag == feat_tag for fi in (ls.FeatureIndex or [])) for ls in latin_langsys()):
        feat = ot.Feature()
        feat.FeatureParams = None
        feat.LookupListIndex = [lookup_idx]
        feat.LookupCount = 1
        pending.append((None, feat, None))
    if not pending:
        return

    new_index = {}
    for key, feat, src in pending:
        recs = ot_table.FeatureList.FeatureRecord
        insert_pos = 0
        while insert_pos < len(recs) and recs[insert_pos].FeatureTag <= feat_tag:
            insert_pos += 1
        old_to_new = {i: (i if i < insert_pos else i + 1) for i in range(len(recs))}
        new_rec = ot.FeatureRecord()
        new_rec.FeatureTag = feat_tag
        new_rec.Feature = feat
        recs.insert(insert_pos, new_rec)
        ot_table.FeatureList.FeatureCount = len(recs)
        _remap_feature_indices(ot_table, old_to_new)
        new_index = {k: old_to_new[v] for k, v in new_index.items()}
        used = [old_to_new[f] for f in used]
        pending = [(k if k is None else old_to_new[k], f, s if s is None else old_to_new[s]) for k, f, s in pending]
        new_index[id(feat)] = insert_pos

    for key, feat, src in pending:
        ni = new_index[id(feat)]
        for ls in latin_langsys():
            fl = list(ls.FeatureIndex or [])
            if src is not None:
                if src in fl:
                    fl = [ni if f == src else f for f in fl]
            elif not any(ot_table.FeatureList.FeatureRecord[f].FeatureTag == feat_tag for f in fl):
                fl.append(ni)
            ls.FeatureIndex = sorted(set(fl))
            ls.FeatureCount = len(ls.FeatureIndex)
        if src is not None:
            for fts in fv_subs:
                for sub in list(fts.SubstitutionRecord):
                    if sub.FeatureIndex == src and sub.Feature:
                        ns = copy.deepcopy(sub)
                        ns.FeatureIndex = ni
                        add(ns.Feature.LookupListIndex)
                        ns.Feature.LookupCount = len(ns.Feature.LookupListIndex)
                        fts.SubstitutionRecord.append(ns)
                fts.SubstitutionRecord.sort(key=lambda r: r.FeatureIndex)
                fts.SubstitutionCount = len(fts.SubstitutionRecord)


def detect_monospace_cell(hmtx, cmap):
    chars = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .,!-"
    ws = {hmtx.metrics[cmap[ord(c)]][0] for c in chars if ord(c) in cmap and cmap[ord(c)] in hmtx.metrics}
    if len(ws) == 1:
        w = next(iter(ws))
        if w > 0:
            return w
    return None


def get_feature_single_subst(font, feat_tag):
    if "GSUB" not in font or not font["GSUB"].table.FeatureList:
        return [], {}
    gsub = font["GSUB"].table
    sts, merged = [], {}
    for frec in gsub.FeatureList.FeatureRecord:
        if frec.FeatureTag == feat_tag:
            for lidx in frec.Feature.LookupListIndex:
                lu = gsub.LookupList.Lookup[lidx]
                for st in lu.SubTable:
                    if lu.LookupType == 1:
                        sts.append(st)
                        merged.update(st.mapping)
                    elif lu.LookupType == 7 and st.ExtensionLookupType == 1:
                        sts.append(st.ExtSubTable)
                        merged.update(st.ExtSubTable.mapping)
    return sts, merged


def collect_feature_alternates(font, base_glyphs):
    alts = {}
    if "GSUB" not in font or not font["GSUB"].table.FeatureList:
        return alts
    gsub = font["GSUB"].table
    watch = (
        {"smcp", "c2sc", "salt", "swsh", "titl", "fina", "calt", "isol", "init", "medi"}
        | {f"ss{i:02d}" for i in range(1, 21)}
        | {f"cv{i:02d}" for i in range(1, 100)}
    )
    base_set = set(base_glyphs)
    for frec in gsub.FeatureList.FeatureRecord:
        if frec.FeatureTag not in watch:
            continue
        for lidx in frec.Feature.LookupListIndex:
            lu = gsub.LookupList.Lookup[lidx]
            for st in lu.SubTable:
                real_st = st.ExtSubTable if lu.LookupType == 7 else st
                ltype = st.ExtensionLookupType if lu.LookupType == 7 else lu.LookupType
                if ltype == 1:
                    for k, v in real_st.mapping.items():
                        if k in base_set:
                            alts.setdefault(k, set()).add(v)
                elif ltype == 3:
                    for k, vs in real_st.alternates.items():
                        if k in base_set:
                            alts.setdefault(k, set()).update(vs)
    return alts


def _collect_subst_lookup_records(real_st, ltype):
    """Extract all SubstLookupRecord objects from ContextSubst (5) or ChainContextSubst (6) Formats 1-3."""
    slrs = []
    if ltype not in (5, 6):
        return slrs
    fmt = getattr(real_st, "Format", None)
    if fmt == 3:
        slrs.extend(getattr(real_st, "SubstLookupRecord", None) or [])
    elif fmt == 1:
        sets = getattr(real_st, "SubRuleSet" if ltype == 5 else "ChainSubRuleSet", None) or []
        for rs in sets:
            if rs is None:
                continue
            rules = getattr(rs, "SubRule" if ltype == 5 else "ChainSubRule", None) or []
            for rule in rules:
                slrs.extend(getattr(rule, "SubstLookupRecord", None) or [])
    elif fmt == 2:
        sets = getattr(real_st, "SubClassSet" if ltype == 5 else "ChainSubClassSet", None) or []
        for cs in sets:
            if cs is None:
                continue
            rules = getattr(cs, "SubClassRule" if ltype == 5 else "ChainSubClassRule", None) or []
            for rule in rules:
                slrs.extend(getattr(rule, "SubstLookupRecord", None) or [])
    return slrs


def collect_case_mark_alternates(font, mark_names):
    """Find any .case / uppercase mark alternates produced by ccmp or case lookups."""
    found = {}
    if "GSUB" not in font or not font["GSUB"].table.FeatureList:
        return found
    gsub = font["GSUB"].table
    mset = set(mark_names)
    for frec in gsub.FeatureList.FeatureRecord:
        if frec.FeatureTag not in ("ccmp", "case"):
            continue
        for lidx in frec.Feature.LookupListIndex:
            lu = gsub.LookupList.Lookup[lidx]
            for st in lu.SubTable:
                real_st = st.ExtSubTable if lu.LookupType == 7 else st
                ltype = st.ExtensionLookupType if lu.LookupType == 7 else lu.LookupType
                if ltype == 1:
                    for k, v in real_st.mapping.items():
                        if k in mset and isinstance(v, str) and v != k:
                            found.setdefault(k, set()).add(v)
                elif ltype in (5, 6):
                    for slr in _collect_subst_lookup_records(real_st, ltype):
                        sub_lu = gsub.LookupList.Lookup[slr.LookupListIndex]
                        for sst in sub_lu.SubTable:
                            rs = sst.ExtSubTable if sub_lu.LookupType == 7 else sst
                            sub_ltype = sst.ExtensionLookupType if sub_lu.LookupType == 7 else sub_lu.LookupType
                            if sub_ltype == 1 and hasattr(rs, "mapping"):
                                for k, v in rs.mapping.items():
                                    if k in mset and isinstance(v, str) and v != k:
                                        found.setdefault(k, set()).add(v)
    return found


def neutralize_double_hyphen(font, g_hyphen):
    """Disable any calt/liga/clig rule that collapses `--` into a single dash."""
    removed = []
    if not g_hyphen or "GSUB" not in font or not font["GSUB"].table.FeatureList:
        return removed
    gsub = font["GSUB"].table
    dash_tags = {"calt", "liga", "clig", "dlig", "rlig"}
    target_lookups = set()
    for frec in gsub.FeatureList.FeatureRecord:
        if frec.FeatureTag in dash_tags:
            target_lookups.update(frec.Feature.LookupListIndex)
    # Include sub-lookups invoked indirectly via SubstLookupRecord in Context/ChainContext lookups
    queue = list(target_lookups)
    while queue:
        lidx = queue.pop()
        lu = gsub.LookupList.Lookup[lidx]
        for st in lu.SubTable:
            real_st = st.ExtSubTable if lu.LookupType == 7 else st
            ltype = st.ExtensionLookupType if lu.LookupType == 7 else lu.LookupType
            for slr in _collect_subst_lookup_records(real_st, ltype):
                if slr.LookupListIndex not in target_lookups:
                    target_lookups.add(slr.LookupListIndex)
                    queue.append(slr.LookupListIndex)

    for lidx in sorted(target_lookups):
        lu = gsub.LookupList.Lookup[lidx]
        kept_subtables = []
        for st in lu.SubTable:
            real_st = st.ExtSubTable if lu.LookupType == 7 else st
            ltype = st.ExtensionLookupType if lu.LookupType == 7 else lu.LookupType
            drop_st = False
            if ltype == 4 and hasattr(real_st, "ligatures") and g_hyphen in real_st.ligatures:
                before = len(real_st.ligatures[g_hyphen])
                filtered = [lg for lg in real_st.ligatures[g_hyphen] if lg.Component != [g_hyphen]]
                if len(filtered) != before:
                    removed.append(f"lookup {lidx}: ligature {g_hyphen}+{g_hyphen}")
                    if filtered:
                        real_st.ligatures[g_hyphen] = filtered
                    else:
                        del real_st.ligatures[g_hyphen]
            elif ltype == 6 and getattr(real_st, "Format", None) == 3:
                b_cov = getattr(real_st, "BacktrackCoverage", []) or []
                i_cov = getattr(real_st, "InputCoverage", []) or []
                l_cov = getattr(real_st, "LookAheadCoverage", []) or []
                b_hit = any(g_hyphen in (c.glyphs or []) for c in b_cov)
                l_hit = any(g_hyphen in (c.glyphs or []) for c in l_cov)
                i_hit = any(g_hyphen in (c.glyphs or []) for c in i_cov)
                if i_hit and (b_hit or l_hit):
                    for ic in i_cov:
                        if g_hyphen in (ic.glyphs or []):
                            ic.glyphs = [g for g in ic.glyphs if g != g_hyphen]
                            removed.append(f"lookup {lidx}: chain context on {g_hyphen}")
                            if not ic.glyphs:
                                drop_st = True
            if not drop_st:
                kept_subtables.append(st)
        if len(kept_subtables) != len(lu.SubTable):
            lu.SubTable = kept_subtables
            lu.SubTableCount = len(kept_subtables)
    return removed


def run_style_fit(dst_path: Path, src_path: Path, instantiated=None) -> dict:
    """Redraw the added marks after the font's own accents of the same case (style_fit.py), in place."""
    try:
        tools = str(Path(__file__).resolve().parent)
        if tools not in sys.path:
            sys.path.insert(0, tools)
        import style_fit
        return style_fit.apply(dst_path, dst_path, src_path, instantiated or None)
    except Exception as exc:  # the build is still valid without it; style_check.py will flag what is left
        return {"style_fit": f"error: {exc!r}"}


def run_finish(dst_path: Path, src_path: Path, instantiated=None, tone6=True) -> dict:
    """Last pass, in place (finish.py): tone 6, the hyphen after the raised n, the mark lookups behind all others."""
    try:
        tools = str(Path(__file__).resolve().parent)
        if tools not in sys.path:
            sys.path.insert(0, tools)
        import finish
        data, log = finish.run(dst_path.read_bytes(), None if instantiated else src_path, src_path.stem.split("-")[0], tone6=tone6)
        dst_path.write_bytes(data)
        return log
    except Exception as exc:  # the build is still valid without it; prepare.py will name what is left
        return {"finish": f"error: {exc!r}"}


def build_poj(src_path: Path, dst_path: Path, mode="auto", instance_spec=None, keep_double_hyphen=False, report_path=None,
              neighbor_kerns=True, style_fit=True, keep_native_overlaps=False, finish=True, tone6=True):
    font = TTFont(str(src_path))
    instantiated = None
    if "fvar" in font:
        axes = {a.axisTag: a for a in font["fvar"].axes}
        loc = {a.axisTag: a.defaultValue for a in font["fvar"].axes}
        if instance_spec:
            for item in instance_spec.split(","):
                if "=" in item:
                    k, v = item.split("=", 1)
                    if k.strip() in axes:
                        loc[k.strip()] = float(v.strip())
        elif "wght" in axes:
            a = axes["wght"]
            loc["wght"] = 400.0 if a.minValue <= 400.0 <= a.maxValue else a.defaultValue
        font = instantiateVariableFont(font, loc, inplace=True, downgradeCFF2="CFF2" in font)
        instantiated = loc
        if "glyf" in font:
            for gn in font.getGlyphOrder():
                gl = font["glyf"][gn]
                if gl.numberOfContours > 0 and hasattr(gl, "coordinates"):
                    gl.coordinates = GlyphCoordinates([(int(round(x)), int(round(y))) for x, y in gl.coordinates])
                    gl.recalcBounds(font["glyf"])
                adv_i, lsb_i = font["hmtx"][gn]
                font["hmtx"][gn] = (int(round(adv_i)), int(round(lsb_i)))
        is_upright_inst = (
            abs(float(getattr(font["post"], "italicAngle", 0.0))) < 1.5
            and loc.get("ital", 0.0) == 0.0
            and loc.get("slnt", 0.0) == 0.0
        )
        if "name" in font and loc.get("wght") == 400.0 and is_upright_inst:
            for nr in font["name"].names:
                if nr.nameID == 2:
                    nr.string = "Regular".encode(nr.getEncoding())
    elif "CFF2" in font:
        from fontTools.cffLib.CFF2ToCFF import convertCFF2ToCFF
        convertCFF2ToCFF(font)

    cmap = dict(font.getBestCmap() or {})
    cjk_count = sum(1 for cp in cmap if 0x4E00 <= cp <= 0x9FFF)
    resolved_mode = mode
    if resolved_mode == "auto":
        resolved_mode = "hanlo" if ("vmtx" in font or "vhea" in font or cjk_count >= 50) else "poj"

    had_gpos_mark = False
    if "GPOS" in font and font["GPOS"].table.FeatureList:
        had_gpos_mark = any(fr.FeatureTag == "mark" for fr in font["GPOS"].table.FeatureList.FeatureRecord)

    backend = OutlineBackend(font)
    upm = backend.upm
    u = lambda frac: max(1, int(round(upm * frac)))
    mono_cell = detect_monospace_cell(backend.hmtx, cmap)

    def name_from_cp(cp):
        gn = cmap.get(cp)
        return gn if (gn and backend.exists(gn)) else None

    g_a, g_e, g_i, g_o, g_u = (name_from_cp(ord(c)) for c in "aeiou")
    g_m, g_n, g_l, g_y, g_g = (name_from_cp(ord(c)) for c in "mnlyg")
    g_A, g_E, g_I, g_O, g_U, g_M, g_N, g_Y, g_G = (name_from_cp(ord(c)) for c in "AEIOUMNYG")
    g_j, g_J = name_from_cp(ord("j")), name_from_cp(ord("J"))
    g_hyphen = name_from_cp(ord("-"))
    g_dotlessi = name_from_cp(0x0131)
    g_dotlessj = name_from_cp(0x0237)

    o_box = backend.get_bbox(g_o)
    O_box = backend.get_bbox(g_O)
    n_box = backend.get_bbox(g_n)
    N_box = backend.get_bbox(g_N)
    u_box = backend.get_bbox(g_u)
    U_box = backend.get_bbox(g_U)

    x_height = o_box[3] if o_box[3] > 0 else u(0.50)
    cap_height = O_box[3] if O_box[3] > 0 else u(0.70)
    asc_height = max(cap_height, backend.get_bbox(name_from_cp(ord("h")) or g_l or g_O)[3])

    post_ang = float(font["post"].italicAngle) if "post" in font else 0.0
    slant_deg = post_ang if abs(post_ang) >= 1.5 else 0.0

    # 50%-height stem width (immune to serif feet)
    stems = []
    for cand in (g_l, g_I, g_n, g_i):
        if cand and not backend.is_empty(cand):
            sw = measure_stem_width_at_mid(backend, cand)
            if sw and 0 < sw < upm * 0.25:
                stems.append(sw)
    stem_w = max(1, int(round(sorted(stems)[len(stems) // 2]))) if stems else max(1, int(round((n_box[2] - n_box[0]) * 0.16)))
    is_rounded = has_rounded_terminals(backend, [g_l, g_I, name_from_cp(0x0301), name_from_cp(0x00B4)])

    lc_gap = u(0.065)
    uc_gap = u(0.055)
    for bcp, acp, is_uc in [(ord("o"), 0x00F3, False), (ord("a"), 0x00E1, False), (ord("O"), 0x00D3, True), (ord("A"), 0x00C1, True)]:
        bg, ag = name_from_cp(bcp), name_from_cp(acp)
        if bg and ag:
            bb = backend.get_bbox(bg)
            pts = backend.get_points(ag)
            hi = [p[1] for p in pts if p[1] > bb[3] + max(1, u(0.015))]
            if hi:
                g_est = min(hi) - bb[3]
                if upm * 0.03 <= g_est <= upm * 0.14:
                    if is_uc:
                        uc_gap = int(round(g_est))
                    else:
                        lc_gap = int(round(g_est))

    added_glyphs = []

    # 1. Soft-dotted dotlessi (U+0131) & dotlessj (U+0237) + tittle contour extraction
    def extract_upper_tittle(gname):
        cs = split_recorded_contours(backend.record_glyph(gname))
        if len(cs) < 2:
            return None
        stem = max(cs, key=lambda item: item[0][3] - item[0][1])
        stem_top = stem[0][3]
        above = [item for item in cs if item is not stem and item[0][1] >= stem_top - max(1.0, (stem[0][3] - stem[0][1]) * 0.04)]
        if not above:
            return None
        cmds = [cmd for _, ccmds in above for cmd in ccmds]
        xs = [item[0][0] for item in above] + [item[0][2] for item in above]
        ys = [item[0][1] for item in above] + [item[0][3] for item in above]
        return cmds, (min(xs), min(ys), max(xs), max(ys)), stem_top

    def strip_upper_tittle(gname):
        cs = split_recorded_contours(backend.record_glyph(gname))
        if len(cs) <= 1:
            return backend.record_glyph(gname)
        stem = max(cs, key=lambda item: item[0][3] - item[0][1])
        stem_h = max(1.0, stem[0][3] - stem[0][1])
        stem_top = stem[0][3]
        kept = [item for item in cs if item is stem or item[0][1] < stem_top - max(1.0, stem_h * 0.05)]
        if not kept:
            kept = [stem]
        return [cmd for _, ccmds in kept for cmd in ccmds]

    tittle_info = extract_upper_tittle(g_i) if g_i else None
    if not g_dotlessi or backend.is_empty(g_dotlessi):
        if g_i and not backend.is_empty(g_i):
            g_dotlessi = "dotlessi"
            vm = backend.vmtx.metrics.get(g_i, (upm, 0)) if backend.vmtx is not None else None
            backend.add_glyph_from_commands(g_dotlessi, strip_upper_tittle(g_i), backend.hmtx[g_i][0], v_metric=vm)
            cmap[0x0131] = g_dotlessi
            added_glyphs.append(g_dotlessi)

    if not g_dotlessj or backend.is_empty(g_dotlessj):
        if g_j and not backend.is_empty(g_j):
            g_dotlessj = "uni0237"
            vm = backend.vmtx.metrics.get(g_j, (upm, 0)) if backend.vmtx is not None else None
            backend.add_glyph_from_commands(g_dotlessj, strip_upper_tittle(g_j), backend.hmtx[g_j][0], v_metric=vm)
            cmap[0x0237] = g_dotlessj
            added_glyphs.append(g_dotlessj)

    # 2. Native dot geometry -> U+0358 (prefer true circular dotaccent U+0307 if i-tittle is angular/rectangular!)
    dot_cmds, dot_box = None, None
    c_307 = name_from_cp(0x0307)
    if c_307 and not backend.is_empty(c_307):
        tb307 = backend.get_bbox(c_307)
        w307, h307 = max(1, tb307[2] - tb307[0]), max(1, tb307[3] - tb307[1])
        if 0.75 <= (w307 / h307) <= 1.35:
            dot_cmds = list(backend.record_glyph(c_307))
            dot_box = tb307
    if dot_cmds is None and tittle_info:
        tcmds, tbox, _ = tittle_info
        if (tbox[2] - tbox[0]) <= max(1, tbox[3] - tbox[1]) * 2.2:
            dot_cmds, dot_box = tcmds, tbox
    if dot_cmds is None:
        for cp in (0x0358, 0x0307, 0x02D9, 0x002E, 0x00B7):
            cn = name_from_cp(cp)
            if cn and not backend.is_empty(cn):
                tb = backend.get_bbox(cn)
                if (tb[2] - tb[0]) <= max(1, tb[3] - tb[1]) * 2.2:
                    dot_cmds = list(backend.record_glyph(cn))
                    dot_box = tb
                    break
    if dot_cmds is None:
        dw = max(1, int(round(stem_w * 1.1)))
        if is_rounded:
            r = dw * 0.5
            k = r * 0.55228475
            dot_cmds = [
                ("moveTo", ((r, 0.0),)),
                ("curveTo", ((r + k, 0.0), (dw, r - k), (dw, r))),
                ("curveTo", ((dw, r + k), (r + k, dw), (r, dw))),
                ("curveTo", ((r - k, dw), (0.0, r + k), (0.0, r))),
                ("curveTo", ((0.0, r - k), (r - k, 0.0), (r, 0.0))),
                ("closePath", ()),
            ]
        else:
            dot_cmds = draw_bar_ccw(0, 0, dw, dw, slant_deg=0.0, rounded=False)
        if not backend.is_cff:
            rp = RecordingPen()
            replay_commands(dot_cmds, Cu2QuPen(ReverseContourPen(rp), max_err=1.0, reverse_direction=False))
            dot_cmds = rp.value
        dot_box = (0, 0, dw, dw)

    dot_w = max(1, int(round(dot_box[2] - dot_box[0])))
    dot_h = max(1, int(round(dot_box[3] - dot_box[1])))

    o_pts = backend.get_points(g_o)
    O_pts = backend.get_points(g_O)
    min_bowl_gap = 1 if upm <= 32 else max(1, int(round(max(upm * 0.056, dot_w * 0.48))))

    def find_shoulder_dot(pts, bbox):
        dy = bbox[3] - int(round(dot_h * 0.35))
        if mono_cell:
            max_x = mono_cell - dot_w - max(1, u(0.01))
            dx = min(max_x, bbox[2] + min_bowl_gap)
            while dx > bbox[0] and min_dist_to_box(pts, (dx, dy, dx + dot_w, dy + dot_h)) < min_bowl_gap:
                dy += max(1, u(0.015))
                if dy > bbox[3] + dot_h * 0.7:
                    break
            return int(round(dx)), int(round(dy))
        dx = bbox[2] + max(1, u(0.02))
        while min_dist_to_box(pts, (dx, dy, dx + dot_w, dy + dot_h)) < min_bowl_gap:
            dx += max(1, u(0.008))
            if dx > bbox[2] + dot_w * 2.2:
                break
        return int(round(dx)), int(round(dy))

    g_0358 = name_from_cp(0x0358)
    if not g_0358 or backend.is_empty(g_0358):
        dot_x_lo, dot_y_lo = find_shoulder_dot(o_pts, o_box)
        dot_x_hi, dot_y_hi = find_shoulder_dot(O_pts, O_box)
        g_0358 = "uni0358"
        shifted = transform_commands(dot_cmds, 1.0, 1.0, dot_x_lo - dot_box[0], dot_y_lo - dot_box[1])
        backend.add_glyph_from_commands(g_0358, shifted, 0)
        cmap[0x0358] = g_0358
        added_glyphs.append(g_0358)
    else:
        # Respect existing uni0358 contour position for mark anchors, zero advance width cleanly
        if backend.is_cff:
            if backend.hmtx[g_0358][0] != 0:
                backend.add_glyph_from_commands(g_0358, list(backend.record_glyph(g_0358)), 0)
        else:
            gl_358 = backend.glyf[g_0358]
            gl_358.recalcBounds(backend.glyf)
            backend.hmtx[g_0358] = (0, gl_358.xMin)
            backend._touched.add(g_0358)
            backend.invalidate(g_0358)
        b358 = backend.get_bbox(g_0358)
        dot_w = max(1, b358[2] - b358[0])
        dot_h = max(1, b358[3] - b358[1])
        min_bowl_gap = 1 if upm <= 32 else max(1, int(round(max(upm * 0.056, dot_w * 0.48))))
        if b358[0] >= o_box[2]:
            dot_x_lo, dot_y_lo = b358[0], b358[1]
        else:
            dot_x_lo, dot_y_lo = find_shoulder_dot(o_pts, o_box)
        dot_x_hi, dot_y_hi = find_shoulder_dot(O_pts, O_box)

    # 3. Vertical tone-8 line U+030D & U+030D.case
    tittle_h = (tittle_info[1][3] - tittle_info[1][1]) if tittle_info else dot_h
    tittle_gap = (tittle_info[1][1] - tittle_info[2]) if tittle_info else lc_gap

    lc_acc_h = u(0.18)
    for cp in (0x0301, 0x0300, 0x00B4):
        cn = name_from_cp(cp)
        if cn and not backend.is_empty(cn):
            b = backend.get_bbox(cn)
            h = b[3] - b[1]
            if upm * 0.10 <= h <= upm * 0.28:
                lc_acc_h = h
                break

    vline_w = 1 if upm <= 32 else max(1, int(round(stem_w * 0.90)))
    vline_h_lo = max(2, tittle_h + 1) if upm <= 32 else max(int(round(tittle_h * 1.55)), int(round(lc_acc_h * 1.02)), u(0.185))
    vline_h_hi = max(2, tittle_h + 1) if upm <= 32 else max(int(round(vline_h_lo * 0.85)), u(0.155))

    g_030D = name_from_cp(0x030D)
    synth_030D = not g_030D or backend.is_empty(g_030D)
    if synth_030D:
        g_030D = "uni030D"
        sw_half = vline_w // 2
        y_lo_030D = x_height + lc_gap
        backend.add_glyph_from_commands(
            g_030D,
            draw_bar_ccw(-sw_half, y_lo_030D, vline_w - sw_half, y_lo_030D + vline_h_lo, slant_deg=slant_deg, rounded=is_rounded),
            0,
            is_cubic_ccw=True,
        )
        cmap[0x030D] = g_030D
        added_glyphs.append(g_030D)

    g_030D_case = "uni030D.case"
    if not backend.exists(g_030D_case) or backend.is_empty(g_030D_case):
        b30d = backend.get_bbox(g_030D)
        if synth_030D:
            w30d = vline_w
            h30d = vline_h_hi
        else:
            measured_30d = measure_stem_width_at_mid(backend, g_030D)
            w30d = max(1, int(round(measured_30d))) if measured_30d else max(1, b30d[2] - b30d[0])
            h30d = max(2, int(round((b30d[3] - b30d[1]) * 0.85)))
        sw_half = w30d // 2
        y_hi_030D = cap_height + uc_gap
        backend.add_glyph_from_commands(
            g_030D_case,
            draw_bar_ccw(-sw_half, y_hi_030D, w30d - sw_half, y_hi_030D + h30d, slant_deg=slant_deg, rounded=is_rounded),
            0,
            is_cubic_ccw=True,
        )
        added_glyphs.append(g_030D_case)

    # 4. Ensure all combining marks exist (0300, 0301, 0302, 0304, 0306, 0308, 030B)
    def make_dot_pair(y_target, is_bottom=False):
        sep = max(dot_w + 1, int(round(dot_w * 1.15)))
        dcx = (dot_box[0] + dot_box[2]) * 0.5
        dy = (y_target - dot_box[3]) if is_bottom else (y_target - dot_box[1])
        c1 = transform_commands(dot_cmds, 1.0, 1.0, -dcx - sep * 0.5, dy)
        c2 = transform_commands(dot_cmds, 1.0, 1.0, -dcx + sep * 0.5, dy)
        return c1 + c2

    if not name_from_cp(0x0308) or backend.is_empty(name_from_cp(0x0308)):
        sn = name_from_cp(0x00A8)
        if sn and not backend.is_empty(sn):
            sb = backend.get_bbox(sn)
            scx = (sb[0] + sb[2]) * 0.5
            dy = (x_height + lc_gap - sb[1]) if sb[1] < x_height else 0
            cmds = transform_commands(backend.record_glyph(sn), 1.0, 1.0, -scx, dy)
        else:
            cmds = make_dot_pair(x_height + lc_gap, is_bottom=False)
        backend.add_glyph_from_commands("uni0308", cmds, 0)
        cmap[0x0308] = "uni0308"
        added_glyphs.append("uni0308")

    fallback_spacing = {
        0x0300: [0x0060],
        0x0301: [0x00B4, 0x02CA],
        0x0302: [0x02C6],
        0x0304: [0x00AF, 0x02C9],
        0x0306: [0x02D8],
        0x030A: [0x02DA],
        0x030B: [0x02DD],
    }
    for tcp, sp_list in fallback_spacing.items():
        gn = name_from_cp(tcp)
        if gn and not backend.is_empty(gn):
            continue
        gname = f"uni{tcp:04X}"
        src_sp = None
        for scp in sp_list:
            sn = name_from_cp(scp)
            if sn and not backend.is_empty(sn):
                sb = backend.get_bbox(sn)
                if (sb[3] - sb[1]) <= upm * 0.35:
                    if tcp == 0x030A and len(split_recorded_contours(backend.record_glyph(sn))) < 2:
                        continue
                    src_sp = sn
                    break
        if src_sp:
            sb = backend.get_bbox(src_sp)
            scx = (sb[0] + sb[2]) * 0.5
            dy = (x_height + lc_gap - sb[1]) if sb[1] < x_height else 0
            backend.add_glyph_from_commands(gname, transform_commands(backend.record_glyph(src_sp), 1.0, 1.0, -scx, dy), 0)
        elif tcp == 0x0306:
            bw = max(3, int(round(max(u(0.28), stem_w * 2.8))))
            bh = max(2, int(round(max(u(0.14), lc_acc_h * 0.85))))
            bst = max(1, int(round(stem_w * 0.72)))
            backend.add_glyph_from_commands(gname, draw_breve_ccw(bw, bh, bst, x_height + lc_gap), 0, is_cubic_ccw=True)
        elif tcp == 0x030A:
            outer_d = 4 if upm <= 32 else max(4, int(round(max(u(0.165), min(u(0.22), max(lc_acc_h * 1.02, tittle_h * 1.65))))))
            ring_st = 1 if upm <= 32 else max(1, min(int(round(stem_w * 0.60)), int(round(outer_d * 0.27))))
            backend.add_glyph_from_commands(
                gname,
                draw_ring_ccw(outer_d, ring_st, x_height + lc_gap, slant_deg=slant_deg),
                0,
                is_cubic_ccw=True,
            )
        elif tcp == 0x0302:
            cw = max(3, int(round(max(u(0.28), stem_w * 2.8))))
            ch = max(2, int(round(max(u(0.15), lc_acc_h * 0.90))))
            cst = max(1, int(round(stem_w * 0.75)))
            backend.add_glyph_from_commands(gname, draw_circumflex_ccw(cw, ch, cst, x_height + lc_gap), 0, is_cubic_ccw=True)
        elif tcp == 0x030B and name_from_cp(0x0301):
            an = name_from_cp(0x0301)
            ab = backend.get_bbox(an)
            aw = max(u(0.08), ab[2] - ab[0])
            dx = aw * 0.72
            acmds = backend.record_glyph(an)
            cmds = transform_commands(acmds, 1.0, 1.0, -dx * 0.5, 0) + transform_commands(acmds, 1.0, 1.0, dx * 0.5, 0)
            backend.add_glyph_from_commands(gname, cmds, 0)
        elif tcp in (0x0301, 0x0300):
            ang = -25.0 if tcp == 0x0301 else 25.0
            aw = max(1, vline_w)
            ah = max(2, int(round(vline_h_lo * 0.85)))
            backend.add_glyph_from_commands(
                gname,
                draw_bar_ccw(-aw // 2, x_height + lc_gap, aw - aw // 2, x_height + lc_gap + ah, slant_deg=ang, rounded=is_rounded),
                0,
                is_cubic_ccw=True,
            )
        elif tcp == 0x0304:
            mw = max(2, int(round(max(u(0.28), (o_box[2] - o_box[0]) * 0.65))))
            mh = max(1, int(round(stem_w * 0.75)))
            backend.add_glyph_from_commands(
                gname,
                draw_bar_ccw(-mw // 2, x_height + lc_gap, mw - mw // 2, x_height + lc_gap + mh, rounded=is_rounded),
                0,
                is_cubic_ccw=True,
            )
        cmap[tcp] = gname
        added_glyphs.append(gname)

    # 5. Coastal U+0324 + ṳ (U+1E73) + Ṳ (U+1E72)
    below_gap = 1 if upm <= 32 else max(1, u(0.065))
    g_0324 = name_from_cp(0x0324)
    if not g_0324 or backend.is_empty(g_0324):
        g_0324 = "uni0324"
        src_dia = next((name_from_cp(dcp) for dcp in (0x0308, 0x00A8) if name_from_cp(dcp) and not backend.is_empty(name_from_cp(dcp))), None)
        if src_dia:
            db = backend.get_bbox(src_dia)
            dcx = (db[0] + db[2]) * 0.5
            cmds = transform_commands(backend.record_glyph(src_dia), 1.0, 1.0, -dcx, -below_gap - db[3])
        else:
            cmds = make_dot_pair(-below_gap, is_bottom=True)
        backend.add_glyph_from_commands(g_0324, cmds, 0)
        cmap[0x0324] = g_0324
        added_glyphs.append(g_0324)

    dia_box = backend.get_bbox(g_0324)
    dia_cx = (dia_box[0] + dia_box[2]) * 0.5

    for cp, gname, bg, bb in [(0x1E73, "uni1E73", g_u, u_box), (0x1E72, "uni1E72", g_U, U_box)]:
        if (not name_from_cp(cp) or backend.is_empty(name_from_cp(cp))) and bg and backend.exists(bg):
            bcx = (bb[0] + bb[2]) * 0.5
            backend.make_composite(gname, bg, [(g_0324, bcx - dia_cx, (bb[1] - below_gap) - dia_box[3])], mono_cell=mono_cell)
            if backend.exists(gname):
                cmap[cp] = gname
                added_glyphs.append(gname)

    # 6. Superscript ⁿ (U+207F) & capital ᴺ (U+1D3A)
    def glyph_slant_slope(gn):
        pts = backend.get_points(gn)
        if not pts:
            return 0.0
        ys = [p[1] for p in pts]
        y_lo, y_hi = min(ys), max(ys)
        h = y_hi - y_lo
        if h <= 1:
            return 0.0
        top_xs = [p[0] for p in pts if p[1] >= y_lo + 0.72 * h]
        bot_xs = [p[0] for p in pts if p[1] <= y_lo + 0.28 * h]
        if not top_xs or not bot_xs:
            return 0.0
        return ((sum(top_xs) / len(top_xs)) - (sum(bot_xs) / len(bot_xs))) / h

    def sup_matches_parent(base_gn, sup_gn):
        if not sup_gn or backend.is_empty(sup_gn):
            return False
        # Skip unstyled native .sups glyphs whose slant differs sharply from base N/n (e.g. upright stub in slanted face)
        return abs(glyph_slant_slope(base_gn) - glyph_slant_slope(sup_gn)) <= 0.08

    def _first_script_sup(base_gn, sup_gn):
        # The raised N / n of the two scripts used before this tool (2026-11/12): a 0.58 copy whose side bearings were
        # taken from the advance of the FULL-SIZE letter (0.12 / 0.18, at least 48 / 72 units, or 0.10 / 0.16, 40 / 60),
        # which left a hole before the hyphen ("SIA(N)-IM"). It is our own old drawing, so draw it again.
        if mono_cell or not base_gn or not sup_gn or base_gn == sup_gn or backend.is_empty(sup_gn) or backend.is_empty(base_gn):
            return False
        a_, b_, adv_ = backend.get_bbox(sup_gn), backend.get_bbox(base_gn), backend.hmtx[base_gn][0]
        lsb_, rsb_ = a_[0], backend.hmtx[sup_gn][0] - a_[2]
        if any(abs((a_[k_ + 2] - a_[k_]) - 0.58 * (b_[k_ + 2] - b_[k_])) > 3 for k_ in (0, 1)):
            return False
        return any(abs(lsb_ - max(x_ * adv_, l_)) <= 2.5 and abs(rsb_ - max(y_ * adv_, r_)) <= 2.5
                   for x_, y_, l_, r_ in ((0.12, 0.18, 48, 72), (0.10, 0.16, 40, 60)))

    _, sups_map = get_feature_single_subst(font, "sups")
    g_207F = name_from_cp(0x207F)
    if not g_207F or backend.is_empty(g_207F) or _first_script_sup(g_n, g_207F):
        g_207F = "uni207F"
        cand_nsup = sups_map.get(g_n)
        native_nsup = cand_nsup if sup_matches_parent(g_n, cand_nsup) else None
        if native_nsup:
            nb = backend.get_bbox(native_nsup)
            adv_sup = mono_cell if mono_cell else backend.hmtx[native_nsup][0]
            dx_n = ((mono_cell - (nb[2] - nb[0])) * 0.5 - nb[0]) if mono_cell else 0
            vm = backend.vmtx.metrics.get(g_n, (upm, 0)) if backend.vmtx is not None else None
            backend.add_glyph_from_commands(g_207F, transform_commands(backend.record_glyph(native_nsup), 1.0, 1.0, dx_n, 0), adv_sup, v_metric=vm)
        else:
            sx, sy = (0.58, 0.58) if mono_cell else (0.64, 0.58)
            nw = max(1, n_box[2] - n_box[0])
            sw_s = max(1, int(round(nw * sx)))
            if mono_cell:
                adv_sup = mono_cell
                lsb_sup = max(0, (mono_cell - sw_s) // 2)
            else:
                lsb_sup = max(1, u(0.035))
                rsb_sup = max(1, u(0.045))
                adv_sup = sw_s + lsb_sup + rsb_sup
            target_top = min(asc_height, max(cap_height, int(round(x_height * 1.38))))
            n_dy = target_top - int(round(n_box[3] * sy))
            vm = backend.vmtx.metrics.get(g_n, (upm, 0)) if backend.vmtx is not None and g_n else None
            backend.make_scaled_glyph(g_207F, g_n, sx, sy, lsb_sup - int(round(n_box[0] * sx)), n_dy, adv_sup, v_metric=vm)
        if backend.exists(g_207F):
            cmap[0x207F] = g_207F
            added_glyphs.append(g_207F)

    g_1D3A = name_from_cp(0x1D3A)
    if not g_1D3A or backend.is_empty(g_1D3A) or _first_script_sup(g_N, g_1D3A):
        g_1D3A = "uni1D3A"
        cand_Nsup = sups_map.get(g_N)
        native_Nsup = cand_Nsup if sup_matches_parent(g_N, cand_Nsup) else None
        if native_Nsup:
            Nb = backend.get_bbox(native_Nsup)
            adv_Sup = mono_cell if mono_cell else backend.hmtx[native_Nsup][0]
            dx_N = ((mono_cell - (Nb[2] - Nb[0])) * 0.5 - Nb[0]) if mono_cell else 0
            vm = backend.vmtx.metrics.get(g_N, (upm, 0)) if backend.vmtx is not None and g_N else None
            backend.add_glyph_from_commands(g_1D3A, transform_commands(backend.record_glyph(native_Nsup), 1.0, 1.0, dx_N, 0), adv_Sup, v_metric=vm)
        else:
            sx, sy = (0.58, 0.58) if mono_cell else (0.64, 0.58)
            Nw = max(1, N_box[2] - N_box[0])
            sW_s = max(1, int(round(Nw * sx)))
            if mono_cell:
                adv_Sup = mono_cell
                lsb_Sup = max(0, (mono_cell - sW_s) // 2)
            else:
                lsb_Sup = max(1, u(0.032))
                rsb_Sup = max(1, u(0.032))
                adv_Sup = sW_s + lsb_Sup + rsb_Sup
            N_dy = asc_height - int(round(N_box[3] * sy))
            vm = backend.vmtx.metrics.get(g_N, (upm, 0)) if backend.vmtx is not None and g_N else None
            backend.make_scaled_glyph(g_1D3A, g_N, sx, sy, lsb_Sup - int(round(N_box[0] * sx)), N_dy, adv_Sup, v_metric=vm)
        if backend.exists(g_1D3A):
            cmap[0x1D3A] = g_1D3A
            added_glyphs.append(g_1D3A)

    # 7. Helper to place marks cleanly above any base
    def top_anchor_of(bg, is_uc=False, is_dotlessi=False):
        b = backend.get_bbox(bg)
        cx = (b[0] + b[2]) / 2.0
        gap = uc_gap if is_uc else lc_gap
        if is_dotlessi:
            gap = max(gap, min(tittle_gap, u(0.11)), u(0.075) if upm > 32 else 1)
        return cx, b[3] + gap

    def place_mark_above(lig_name, bg, mg, is_uc=False, is_dotlessi=False):
        if not bg or not mg or not backend.exists(bg) or not backend.exists(mg):
            return False
        mb = backend.get_bbox(mg)
        if mb == (0, 0, 0, 0):
            return False
        cx, ty = top_anchor_of(bg, is_uc=is_uc, is_dotlessi=is_dotlessi)
        t_sl = math.tan(math.radians(-slant_deg))
        mcx = (mb[0] + mb[2]) / 2.0
        dx = cx + (ty - backend.get_bbox(bg)[3]) * t_sl - mcx
        dy = ty - mb[1]
        backend.make_composite(lig_name, bg, [(mg, dx, dy)], mono_cell=mono_cell)
        added_glyphs.append(lig_name)
        return True

    # 8. Ensure every Unicode 17.0 mandatory precomposed codepoint exists
    synth_precomposed_ligs = []
    for cp, def_n, bcp, mcp, is_uc, is_dli in MANDATORY_PRECOMPOSED:
        bg = name_from_cp(bcp)
        mn = name_from_cp(mcp)
        existing_gn = name_from_cp(cp)
        if not existing_gn or backend.is_empty(existing_gn):
            target_n = existing_gn if existing_gn else (def_n if not backend.exists(def_n) else f"{def_n}.poj")
            if bg and mn and place_mark_above(target_n, bg, mn, is_uc=is_uc, is_dotlessi=is_dli):
                cmap[cp] = target_n
                synth_precomposed_ligs.append((bg, mn, target_n))
                if bcp == 0x0131 and g_i:
                    synth_precomposed_ligs.append((g_i, mn, target_n))
        elif not mono_cell and bg and mn and backend.hmtx[existing_gn][0] != backend.hmtx[bg][0]:
            synth_precomposed_ligs.append((bg, mn, existing_gn))
            if bcp == 0x0131 and g_i:
                synth_precomposed_ligs.append((g_i, mn, existing_gn))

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

    # 9. Tone-8, Tone-9 (i̋/I̋), PFS tone 7 ring (030A), y/Y, syllabic nasals, and coastal/PFS (o̤/O̤/ṳ/Ṳ)
    seed_case_marks = [
        m for m in [g_030D] + [name_from_cp(c) for c in (0x0300, 0x0301, 0x0302, 0x0304, 0x0306, 0x0308, 0x030A, 0x030B)]
        if m and backend.exists(m)
    ]
    early_case_alts = collect_case_mark_alternates(font, seed_case_marks)

    eighth_lo = [
        ("a_uni030D", ord("a"), False),
        ("e_uni030D", ord("e"), False),
        ("i_uni030D", 0x0131, True),
        ("o_uni030D", ord("o"), False),
        ("u_uni030D", ord("u"), False),
        ("y_uni030D", ord("y"), False),
        ("m_uni030D", ord("m"), False),
        ("n_uni030D", ord("n"), False),
    ]
    eighth_hi = [
        ("A_uni030D", ord("A")),
        ("E_uni030D", ord("E")),
        ("I_uni030D", ord("I")),
        ("O_uni030D", ord("O")),
        ("U_uni030D", ord("U")),
        ("Y_uni030D", ord("Y")),
        ("M_uni030D", ord("M")),
        ("N_uni030D", ord("N")),
    ]
    for lname, cp, is_dli in eighth_lo:
        if not backend.exists(lname):
            place_mark_above(lname, name_from_cp(cp), g_030D, is_uc=False, is_dotlessi=is_dli)
    for lname, cp in eighth_hi:
        if not backend.exists(lname):
            place_mark_above(lname, name_from_cp(cp), g_030D_case, is_uc=True)

    g_030B = name_from_cp(0x030B)
    if g_030B:
        if not backend.exists("i_uni030B"):
            place_mark_above("i_uni030B", g_dotlessi, g_030B, is_uc=False, is_dotlessi=True)
        if not backend.exists("I_uni030B"):
            place_mark_above("I_uni030B", g_I, g_030B, is_uc=True)

    g_030A = name_from_cp(0x030A)
    g_030A_case = next(iter(sorted(early_case_alts.get(g_030A, set()))), g_030A) if g_030A else None
    ring_ligs = []
    if g_030A:
        ring_lo = [
            ("e_uni030A", ord("e"), False),
            ("i_uni030A", 0x0131, True),
            ("o_uni030A", ord("o"), False),
        ]
        ring_hi = [
            ("E_uni030A", ord("E")),
            ("I_uni030A", ord("I")),
            ("O_uni030A", ord("O")),
            ("Y_uni030A", ord("Y")),
        ]
        for lname, cp, is_dli in ring_lo:
            bg = name_from_cp(cp)
            if bg and (backend.exists(lname) or place_mark_above(lname, bg, g_030A, is_uc=False, is_dotlessi=is_dli)):
                ring_ligs.append((bg, g_030A, lname))
                if cp == 0x0131 and g_i:
                    ring_ligs.append((g_i, g_030A, lname))
        for lname, cp in ring_hi:
            bg = name_from_cp(cp)
            if bg and (backend.exists(lname) or place_mark_above(lname, bg, g_030A_case or g_030A, is_uc=True)):
                for m_var in dict.fromkeys([m for m in (g_030A, g_030A_case) if m]):
                    ring_ligs.append((bg, m_var, lname))
        if g_y and name_from_cp(0x1E99):
            ring_ligs.append((g_y, g_030A, name_from_cp(0x1E99)))

    nasal_ligs = []
    for base_ch, is_uc in [("m", False), ("n", False), ("M", True), ("N", True)]:
        bg = name_from_cp(ord(base_ch))
        if not bg:
            continue
        for mcp, tag in [(0x0300, "0300"), (0x0301, "0301"), (0x0302, "0302"), (0x0304, "0304"), (0x0306, "0306"), (0x030A, "030A"), (0x030B, "030B")]:
            mn = name_from_cp(mcp)
            if not mn:
                continue
            mn_use = next(iter(sorted(early_case_alts.get(mn, set()))), mn) if is_uc else mn
            lname = f"{base_ch}_uni{tag}"
            if backend.exists(lname) or place_mark_above(lname, bg, mn_use, is_uc=is_uc):
                for m_var in dict.fromkeys([mn, mn_use] if is_uc else [mn]):
                    nasal_ligs.append((bg, m_var, lname))

    coastal_ligs = []
    for base_g, base_box, prefix, is_uc in [(g_o, o_box, "o", False), (g_O, O_box, "O", True)]:
        bcx = (base_box[0] + base_box[2]) * 0.5
        dx = bcx - dia_cx
        dy = (base_box[1] - below_gap) - dia_box[3]
        lname = f"{prefix}_uni0324"
        if not backend.exists(lname):
            backend.make_composite(lname, base_g, [(g_0324, dx, dy)], mono_cell=mono_cell)
        coastal_ligs.append((base_g, [g_0324], lname))
        for _, cp, _, mcp in (toned_O if is_uc else toned_o):
            tg = name_from_cp(cp)
            mn = name_from_cp(mcp)
            if tg:
                tlname = f"{tg}_uni0324"
                if not backend.exists(tlname):
                    backend.make_composite(tlname, tg, [(g_0324, dx, dy)], mono_cell=mono_cell)
                coastal_ligs.append((tg, [g_0324], tlname))
                if mn:
                    m_vars = dict.fromkeys([mn] + sorted(early_case_alts.get(mn, set()))) if is_uc else [mn]
                    for m_var in m_vars:
                        coastal_ligs.append((base_g, [g_0324, m_var], tlname))
                        coastal_ligs.append((base_g, [m_var, g_0324], tlname))
        for top_g, top_case_g, top_tag in [
            (f"{prefix}_uni030D", (g_030D, g_030D_case), "uni030D"),
            (f"{prefix}_uni030A", (g_030A, g_030A_case), "uni030A"),
        ]:
            if top_g and backend.exists(top_g) and top_case_g[0]:
                comp_name = f"{prefix}_uni0324_{top_tag}"
                if not backend.exists(comp_name):
                    backend.make_composite(comp_name, top_g, [(g_0324, dx, dy)], mono_cell=mono_cell)
                coastal_ligs.append((top_g, [g_0324], comp_name))
                m_vars = dict.fromkeys([m for m in top_case_g if m]) if is_uc else [top_case_g[0]]
                for m_var in m_vars:
                    coastal_ligs.append((base_g, [g_0324, m_var], comp_name))
                    coastal_ligs.append((base_g, [m_var, g_0324], comp_name))

    pre_toned_u = {
        (False, "0300"): 0x00F9, (False, "0301"): 0x00FA, (False, "0302"): 0x00FB,
        (False, "0304"): 0x016B, (False, "0306"): 0x016D, (False, "030A"): 0x016F, (False, "030B"): 0x0171,
        (True, "0300"): 0x00D9, (True, "0301"): 0x00DA, (True, "0302"): 0x00DB,
        (True, "0304"): 0x016A, (True, "0306"): 0x016C, (True, "030A"): 0x016E, (True, "030B"): 0x0170,
    }
    for u_cp, u_base_g, u_base_box, prefix, is_uc in [
        (0x1E73, g_u, u_box, "u0324", False),
        (0x1E72, g_U, U_box, "U0324", True),
    ]:
        ug = name_from_cp(u_cp)
        bcx = (u_base_box[0] + u_base_box[2]) * 0.5
        dx_d = bcx - dia_cx
        dy_d = (u_base_box[1] - below_gap) - dia_box[3]
        t8u = f"{'U' if is_uc else 'u'}_uni030D"
        if backend.exists(t8u):
            t8l = f"{prefix}_uni030D"
            if not backend.exists(t8l):
                backend.make_composite(t8l, t8u, [(g_0324, dx_d, dy_d)], mono_cell=mono_cell)
            coastal_ligs.append((t8u, [g_0324], t8l))
            if ug:
                coastal_ligs.append((ug, [g_030D], t8l))
                if is_uc:
                    coastal_ligs.append((ug, [g_030D_case], t8l))
            coastal_ligs.append((u_base_g, [g_0324, g_030D], t8l))
            coastal_ligs.append((u_base_g, [g_030D, g_0324], t8l))
            if is_uc:
                coastal_ligs.append((u_base_g, [g_0324, g_030D_case], t8l))
                coastal_ligs.append((u_base_g, [g_030D_case, g_0324], t8l))
        if ug:
            for mcp, tag in [(0x0300, "0300"), (0x0301, "0301"), (0x0302, "0302"), (0x0304, "0304"), (0x0306, "0306"), (0x030A, "030A"), (0x030B, "030B")]:
                mn = name_from_cp(mcp)
                if not mn:
                    continue
                mn_use = next(iter(sorted(early_case_alts.get(mn, set()))), mn) if is_uc else mn
                lname = f"{prefix}_uni{tag}"
                if backend.exists(lname) or place_mark_above(lname, ug, mn_use, is_uc=is_uc):
                    m_vars = dict.fromkeys([mn, mn_use]) if is_uc else [mn]
                    for m_var in m_vars:
                        coastal_ligs.append((ug, [m_var], lname))
                        coastal_ligs.append((u_base_g, [g_0324, m_var], lname))
                        coastal_ligs.append((u_base_g, [m_var, g_0324], lname))
                    pre_ug = name_from_cp(pre_toned_u.get((is_uc, tag)))
                    if pre_ug:
                        coastal_ligs.append((pre_ug, [g_0324], lname))

    # 10. Precomposed o͘ / O͘ ligatures (all tones)
    o_rsb = max(1, backend.hmtx[g_o][0] - o_box[2]) if g_o and backend.exists(g_o) else u(0.04)
    O_rsb = max(1, backend.hmtx[g_O][0] - O_box[2]) if g_O and backend.exists(g_O) else u(0.04)
    min_tone_gap = 1 if upm <= 32 else max(1, int(round(max(upm * 0.040, dot_w * 0.35))))
    b358 = backend.get_bbox(g_0358)

    def build_odot(lig_name, base_gname, base_box, default_dx, default_dy, rsb_ref, base_pts=None):
        if not base_gname or backend.exists(lig_name) or not backend.exists(base_gname):
            return
        pts = backend.get_points(base_gname)
        acc_pts = [p for p in pts if p[1] > base_box[3] + max(1, u(0.015))]
        dx, dy = default_dx, default_dy
        if acc_pts:
            if mono_cell:
                if min_dist_to_box(acc_pts, (dx, dy, dx + dot_w, dy + dot_h)) < min_tone_gap:
                    cand_dy = max(
                        base_box[1] + int(round((base_box[3] - base_box[1]) * 0.55)),
                        int(round(min(p[1] for p in acc_pts) - dot_h - min_tone_gap)),
                    )
                    ref_pts = base_pts if base_pts else [p for p in pts if p[1] <= base_box[3] + max(1, u(0.015))]
                    if not ref_pts or min_dist_to_box(ref_pts, (dx, cand_dy, dx + dot_w, cand_dy + dot_h)) >= min_bowl_gap:
                        dy = cand_dy
                    else:
                        # Keep above base bowl and shift dot right within mono_cell as far as possible
                        max_x = mono_cell - dot_w - max(1, u(0.008))
                        if max_x > dx:
                            dx = max_x
            else:
                acc_xmax_near = [p[0] for p in acc_pts if p[1] <= dy + dot_h + min_tone_gap]
                if acc_xmax_near:
                    need_x = int(round(max(acc_xmax_near) + min_tone_gap))
                    if need_x > dx:
                        dx = need_x
        if mono_cell:
            adv = mono_cell
        else:
            dot_rsb = max(u(0.025) if upm > 32 else 1, min(rsb_ref, u(0.065)))
            adv = max(backend.hmtx[base_gname][0], dx + dot_w + dot_rsb)
        backend.make_composite(lig_name, base_gname, [(g_0358, dx - b358[0], dy - b358[1])], adv=adv, mono_cell=mono_cell)
        added_glyphs.append(lig_name)

    if g_o and backend.exists(g_o):
        build_odot("o_uni0358", g_o, o_box, dot_x_lo, dot_y_lo, o_rsb, base_pts=o_pts)
        for ln, bg in [("o_uni030D_uni0358", "o_uni030D"), ("o_uni030A_uni0358", "o_uni030A")] + [(ln, name_from_cp(cp) or dn) for ln, cp, dn, _ in toned_o]:
            build_odot(ln, bg, o_box, dot_x_lo, dot_y_lo, o_rsb, base_pts=o_pts)

    if g_O and backend.exists(g_O):
        build_odot("O_uni0358", g_O, O_box, dot_x_hi, dot_y_hi, O_rsb, base_pts=O_pts)
        for ln, bg in [("O_uni030D_uni0358", "O_uni030D"), ("O_uni030A_uni0358", "O_uni030A")] + [(ln, name_from_cp(cp) or dn) for ln, cp, dn, _ in toned_O]:
            build_odot(ln, bg, O_box, dot_x_hi, dot_y_hi, O_rsb, base_pts=O_pts)

    # 11. Wire smcp / c2sc small-cap POJ/PFS composites (mapping + post-smcp .sc ligatures)
    smcp_sts, smcp_map = get_feature_single_subst(font, "smcp")
    c2sc_sts, c2sc_map = get_feature_single_subst(font, "c2sc")
    sc_toned_o_glyphs = []
    sc_lig_mirrors = {}
    if smcp_map or c2sc_map:
        o_sc = smcp_map.get(g_o) or c2sc_map.get(g_O)
        u_sc = smcp_map.get(g_u) or c2sc_map.get(g_U)
        if o_sc and backend.exists(o_sc):
            osc_box = backend.get_bbox(o_sc)
            osc_pts = backend.get_points(o_sc)
            osc_dx, osc_dy = find_shoulder_dot(osc_pts, osc_box)
            osc_rsb = max(1, backend.hmtx[o_sc][0] - osc_box[2])
            sc_map_add_smcp, sc_map_add_c2sc = {}, {}

            for ch_lo, ch_hi in [("a", "A"), ("e", "E"), ("i", "I"), ("o", "O"), ("u", "U"), ("y", "Y"), ("m", "M"), ("n", "N")]:
                g_lo, g_hi = name_from_cp(ord(ch_lo)), name_from_cp(ord(ch_hi))
                g_sc = smcp_map.get(g_lo) or c2sc_map.get(g_hi)
                if g_sc and backend.exists(g_sc):
                    sc_t8 = f"{ch_lo}_uni030D.pojsc"
                    place_mark_above(sc_t8, g_sc, g_030D_case, is_uc=True)
                    sc_map_add_smcp[f"{ch_lo}_uni030D"] = sc_t8
                    sc_map_add_c2sc[f"{ch_hi}_uni030D"] = sc_t8
                    sc_lig_mirrors.setdefault(g_sc, []).append(([g_030D], sc_t8))
                    sc_lig_mirrors[g_sc].append(([g_030D_case], sc_t8))
                    if g_030A:
                        sc_ring = f"{ch_lo}_uni030A.pojsc"
                        if place_mark_above(sc_ring, g_sc, g_030A_case or g_030A, is_uc=True):
                            sc_map_add_smcp[f"{ch_lo}_uni030A"] = sc_ring
                            sc_map_add_c2sc[f"{ch_hi}_uni030A"] = sc_ring
                            for m_var in dict.fromkeys([m for m in (g_030A, g_030A_case) if m]):
                                sc_lig_mirrors[g_sc].append(([m_var], sc_ring))
                            for cp_r_lo, cp_r_hi in [
                                ((0x00E5 if ch_lo == "a" else 0x016F if ch_lo == "u" else 0x1E99 if ch_lo == "y" else None),
                                 (0x00C5 if ch_lo == "a" else 0x016E if ch_lo == "u" else None)),
                            ]:
                                if cp_r_lo and name_from_cp(cp_r_lo) and name_from_cp(cp_r_lo) not in smcp_map:
                                    sc_map_add_smcp[name_from_cp(cp_r_lo)] = sc_ring
                                if cp_r_hi and name_from_cp(cp_r_hi) and name_from_cp(cp_r_hi) not in c2sc_map:
                                    sc_map_add_c2sc[name_from_cp(cp_r_hi)] = sc_ring

            y_sc = smcp_map.get(g_y) or c2sc_map.get(g_Y)
            if y_sc and backend.exists(y_sc):
                for cp_y_lo, cp_y_hi, mcp_y, tag_y in [
                    (0x00FD, 0x00DD, 0x0301, "0301"),
                    (0x1EF3, 0x1EF2, 0x0300, "0300"),
                    (0x0177, 0x0176, 0x0302, "0302"),
                    (0x0233, 0x0232, 0x0304, "0304"),
                ]:
                    mn_y = name_from_cp(mcp_y)
                    if mn_y:
                        sc_y = f"y_uni{tag_y}.pojsc"
                        if place_mark_above(sc_y, y_sc, mn_y, is_uc=True):
                            sc_lig_mirrors.setdefault(y_sc, []).append(([mn_y], sc_y))
                            if name_from_cp(cp_y_lo) and name_from_cp(cp_y_lo) not in smcp_map:
                                sc_map_add_smcp[name_from_cp(cp_y_lo)] = sc_y
                            if name_from_cp(cp_y_hi) and name_from_cp(cp_y_hi) not in c2sc_map:
                                sc_map_add_c2sc[name_from_cp(cp_y_hi)] = sc_y

            build_odot("o_uni0358.pojsc", o_sc, osc_box, osc_dx, osc_dy, osc_rsb)
            sc_map_add_smcp["o_uni0358"] = "o_uni0358.pojsc"
            sc_map_add_c2sc["O_uni0358"] = "o_uni0358.pojsc"
            sc_lig_mirrors.setdefault(o_sc, []).append(([g_0358], "o_uni0358.pojsc"))
            if backend.exists("o_uni030D.pojsc"):
                build_odot("o_uni030D_uni0358.pojsc", "o_uni030D.pojsc", osc_box, osc_dx, osc_dy, osc_rsb)
                sc_map_add_smcp["o_uni030D_uni0358"] = "o_uni030D_uni0358.pojsc"
                sc_map_add_c2sc["O_uni030D_uni0358"] = "o_uni030D_uni0358.pojsc"
                sc_lig_mirrors.setdefault(o_sc, []).append(([g_030D, g_0358], "o_uni030D_uni0358.pojsc"))
                sc_lig_mirrors[o_sc].append(([g_0358, g_030D], "o_uni030D_uni0358.pojsc"))
            if g_030A and backend.exists("o_uni030A.pojsc"):
                build_odot("o_uni030A_uni0358.pojsc", "o_uni030A.pojsc", osc_box, osc_dx, osc_dy, osc_rsb)
                sc_map_add_smcp["o_uni030A_uni0358"] = "o_uni030A_uni0358.pojsc"
                sc_map_add_c2sc["O_uni030A_uni0358"] = "o_uni030A_uni0358.pojsc"
                for m_var in dict.fromkeys([m for m in (g_030A, g_030A_case) if m]):
                    sc_lig_mirrors.setdefault(o_sc, []).append(([m_var, g_0358], "o_uni030A_uni0358.pojsc"))
                    sc_lig_mirrors[o_sc].append(([g_0358, m_var], "o_uni030A_uni0358.pojsc"))

            for (ln_lo, cp_lo, dn_lo, mcp), (ln_hi, cp_hi, _, _) in zip(toned_o, toned_O):
                g_lo, g_hi = name_from_cp(cp_lo), name_from_cp(cp_hi)
                t_sc = (smcp_map.get(g_lo) if g_lo else None) or (c2sc_map.get(g_hi) if g_hi else None)
                if not t_sc or not backend.exists(t_sc):
                    mn = name_from_cp(mcp)
                    if mn:
                        t_sc = f"{dn_lo}.pojsc"
                        place_mark_above(t_sc, o_sc, mn, is_uc=True)
                        if g_lo:
                            sc_map_add_smcp[g_lo] = t_sc
                        if g_hi:
                            sc_map_add_c2sc[g_hi] = t_sc
                if t_sc and backend.exists(t_sc):
                    sc_toned_o_glyphs.append(t_sc)
                    sc_dot = f"{ln_lo}.pojsc"
                    build_odot(sc_dot, t_sc, osc_box, osc_dx, osc_dy, osc_rsb)
                    sc_map_add_smcp[ln_lo] = sc_dot
                    sc_map_add_c2sc[ln_hi] = sc_dot
                    sc_lig_mirrors.setdefault(t_sc, []).append(([g_0358], sc_dot))
                    obcx = (osc_box[0] + osc_box[2]) * 0.5
                    sc_co = f"{dn_lo}_uni0324.pojsc"
                    backend.make_composite(sc_co, t_sc, [(g_0324, obcx - dia_cx, (osc_box[1] - below_gap) - dia_box[3])], mono_cell=mono_cell)
                    if g_lo and backend.exists(f"{g_lo}_uni0324"):
                        sc_map_add_smcp[f"{g_lo}_uni0324"] = sc_co
                    if g_hi and backend.exists(f"{g_hi}_uni0324"):
                        sc_map_add_c2sc[f"{g_hi}_uni0324"] = sc_co
                    sc_lig_mirrors.setdefault(t_sc, []).append(([g_0324], sc_co))

            obcx = (osc_box[0] + osc_box[2]) * 0.5
            backend.make_composite("o_uni0324.pojsc", o_sc, [(g_0324, obcx - dia_cx, (osc_box[1] - below_gap) - dia_box[3])], mono_cell=mono_cell)
            sc_map_add_smcp["o_uni0324"] = "o_uni0324.pojsc"
            sc_map_add_c2sc["O_uni0324"] = "o_uni0324.pojsc"
            sc_lig_mirrors.setdefault(o_sc, []).append(([g_0324], "o_uni0324.pojsc"))
            for top_sc_base, top_ms, top_tag in [
                ("o_uni030D.pojsc", (g_030D, g_030D_case), "uni030D"),
                ("o_uni030A.pojsc", (g_030A, g_030A_case), "uni030A"),
            ]:
                if top_ms[0] and backend.exists(top_sc_base):
                    sc_cname = f"o_uni0324_{top_tag}.pojsc"
                    backend.make_composite(sc_cname, top_sc_base, [(g_0324, obcx - dia_cx, (osc_box[1] - below_gap) - dia_box[3])], mono_cell=mono_cell)
                    for pre_lo in (f"o_uni0324_{top_tag}", f"o_{top_tag}_uni0324"):
                        if backend.exists(pre_lo):
                            sc_map_add_smcp[pre_lo] = sc_cname
                    for pre_hi in (f"O_uni0324_{top_tag}", f"O_{top_tag}_uni0324"):
                        if backend.exists(pre_hi):
                            sc_map_add_c2sc[pre_hi] = sc_cname
                    for m_var in dict.fromkeys([m for m in top_ms if m]):
                        sc_lig_mirrors.setdefault(o_sc, []).append(([g_0324, m_var], sc_cname))
                        sc_lig_mirrors[o_sc].append(([m_var, g_0324], sc_cname))

            if u_sc and backend.exists(u_sc):
                usc_box = backend.get_bbox(u_sc)
                ubcx = (usc_box[0] + usc_box[2]) * 0.5
                backend.make_composite("uni1E73.pojsc", u_sc, [(g_0324, ubcx - dia_cx, (usc_box[1] - below_gap) - dia_box[3])], mono_cell=mono_cell)
                if name_from_cp(0x1E73):
                    sc_map_add_smcp[name_from_cp(0x1E73)] = "uni1E73.pojsc"
                if name_from_cp(0x1E72):
                    sc_map_add_c2sc[name_from_cp(0x1E72)] = "uni1E73.pojsc"
                sc_lig_mirrors.setdefault(u_sc, []).append(([g_0324], "uni1E73.pojsc"))
                if backend.exists("u_uni030D.pojsc"):
                    backend.make_composite("u0324_uni030D.pojsc", "u_uni030D.pojsc", [(g_0324, ubcx - dia_cx, (usc_box[1] - below_gap) - dia_box[3])], mono_cell=mono_cell)
                    sc_map_add_smcp["u0324_uni030D"] = "u0324_uni030D.pojsc"
                    sc_map_add_c2sc["U0324_uni030D"] = "u0324_uni030D.pojsc"
                    sc_lig_mirrors.setdefault("uni1E73.pojsc", []).append(([g_030D], "u0324_uni030D.pojsc"))
                    sc_lig_mirrors["uni1E73.pojsc"].append(([g_030D_case], "u0324_uni030D.pojsc"))
                for mcp, tag in [(0x0300, "0300"), (0x0301, "0301"), (0x0302, "0302"), (0x0304, "0304"), (0x0306, "0306"), (0x030A, "030A"), (0x030B, "030B")]:
                    mn = name_from_cp(mcp)
                    if mn and place_mark_above(f"u0324_uni{tag}.pojsc", "uni1E73.pojsc", mn, is_uc=True):
                        sc_map_add_smcp[f"u0324_uni{tag}"] = f"u0324_uni{tag}.pojsc"
                        sc_map_add_c2sc[f"U0324_uni{tag}"] = f"u0324_uni{tag}.pojsc"
                        sc_lig_mirrors.setdefault("uni1E73.pojsc", []).append(([mn], f"u0324_uni{tag}.pojsc"))
                        pre_ug = name_from_cp(pre_toned_u.get((False, tag)))
                        if pre_ug and pre_ug in smcp_map:
                            sc_lig_mirrors.setdefault(smcp_map[pre_ug], []).append(([g_0324], f"u0324_uni{tag}.pojsc"))
                        pre_Ug = name_from_cp(pre_toned_u.get((True, tag)))
                        if pre_Ug and pre_Ug in c2sc_map:
                            sc_lig_mirrors.setdefault(c2sc_map[pre_Ug], []).append(([g_0324], f"u0324_uni{tag}.pojsc"))

            i_sc = smcp_map.get(g_i) or c2sc_map.get(g_I)
            if i_sc and backend.exists(i_sc) and g_030B:
                place_mark_above("i_uni030B.pojsc", i_sc, g_030B, is_uc=True)
                sc_map_add_smcp["i_uni030B"] = "i_uni030B.pojsc"
                sc_map_add_c2sc["I_uni030B"] = "i_uni030B.pojsc"
                sc_lig_mirrors.setdefault(i_sc, []).append(([g_030B], "i_uni030B.pojsc"))

            for ch_lo, ch_hi in [("m", "M"), ("n", "N")]:
                g_sc = smcp_map.get(name_from_cp(ord(ch_lo))) or c2sc_map.get(name_from_cp(ord(ch_hi)))
                if g_sc and backend.exists(g_sc):
                    for mcp, tag in [(0x0300, "0300"), (0x0301, "0301"), (0x0302, "0302"), (0x0304, "0304"), (0x0306, "0306"), (0x030A, "030A"), (0x030B, "030B")]:
                        mn = name_from_cp(mcp)
                        if mn and place_mark_above(f"{ch_lo}_uni{tag}.pojsc", g_sc, mn, is_uc=True):
                            sc_map_add_smcp[f"{ch_lo}_uni{tag}"] = f"{ch_lo}_uni{tag}.pojsc"
                            sc_map_add_c2sc[f"{ch_hi}_uni{tag}"] = f"{ch_lo}_uni{tag}.pojsc"
                            sc_lig_mirrors.setdefault(g_sc, []).append(([mn], f"{ch_lo}_uni{tag}.pojsc"))
                    for cp_p, comp_n in [(0x1E3F, "m_uni0301.pojsc"), (0x0144, "n_uni0301.pojsc"), (0x01F9, "n_uni0300.pojsc")]:
                        gp = name_from_cp(cp_p)
                        if gp and backend.exists(comp_n):
                            sc_map_add_smcp[gp] = comp_n
                    for cp_p, comp_n in [(0x1E3E, "m_uni0301.pojsc"), (0x0143, "n_uni0301.pojsc"), (0x01F8, "n_uni0300.pojsc")]:
                        gp = name_from_cp(cp_p)
                        if gp and backend.exists(comp_n):
                            sc_map_add_c2sc[gp] = comp_n

            if smcp_sts and g_o and g_o in smcp_map:
                smcp_base_letters = {
                    ch_lo for ch_lo in ("a", "e", "i", "o", "u", "y", "m", "n")
                    if name_from_cp(ord(ch_lo)) in smcp_map
                }
                for k, v in sc_map_add_smcp.items():
                    base_ch = k[0].lower() if k else ""
                    if base_ch in ("a", "e", "i", "o", "u", "y", "m", "n") and base_ch not in smcp_base_letters:
                        continue
                    if backend.exists(k) and backend.exists(v) and k not in smcp_map:
                        smcp_sts[0].mapping[k] = v
                        smcp_map[k] = v
            if c2sc_sts and g_O and g_O in c2sc_map:
                c2sc_base_letters = {
                    ch_hi for ch_hi in ("A", "E", "I", "O", "U", "Y", "M", "N")
                    if name_from_cp(ord(ch_hi)) in c2sc_map
                }
                for k, v in sc_map_add_c2sc.items():
                    base_ch = k[0].upper() if k else ""
                    if base_ch in ("A", "E", "I", "O", "U", "Y", "M", "N") and base_ch not in c2sc_base_letters:
                        continue
                    if backend.exists(k) and backend.exists(v) and k not in c2sc_map:
                        c2sc_sts[0].mapping[k] = v
                        c2sc_map[k] = v

    backend.commit(cmap)

    # 12. Build GSUB Soft_Dotted + POJ/PFS ccmp ligatures at LookupList[0..2] (before liga!)
    gsub = ensure_ot_table(font, "GSUB")
    subtable = ot.LigatureSubst()
    subtable.Format = 1
    subtable.ligatures = {}
    sc_subtable = ot.LigatureSubst()
    sc_subtable.Format = 1
    sc_subtable.ligatures = {}

    def add_lig_to(target_sub, first_g, comp_gs, out_g):
        if not first_g or not backend.exists(first_g) or not backend.exists(out_g):
            return
        if any((not c or not backend.exists(c)) for c in comp_gs):
            return
        existing = target_sub.ligatures.setdefault(first_g, [])
        if any(l.Component == list(comp_gs) for l in existing):
            return
        lig = ot.Ligature()
        lig.LigGlyph = out_g
        lig.Component = list(comp_gs)
        lig.CompCount = 1 + len(comp_gs)
        existing.append(lig)

    def add_lig(first_g, comp_gs, out_g):
        add_lig_to(subtable, first_g, comp_gs, out_g)

    for bg, t8, out_g in [
        (g_o, "o_uni030D", "o_uni030D_uni0358"),
        (g_O, "O_uni030D", "O_uni030D_uni0358"),
    ]:
        add_lig(bg, [g_030D, g_0358], out_g)
        add_lig(bg, [g_0358, g_030D], out_g)
        add_lig(t8, [g_0358], out_g)
    add_lig(g_O, [g_030D_case, g_0358], "O_uni030D_uni0358")
    add_lig(g_O, [g_0358, g_030D_case], "O_uni030D_uni0358")

    if g_030A:
        for bg, r_g, out_g, m_vars in [
            (g_o, "o_uni030A", "o_uni030A_uni0358", [g_030A]),
            (g_O, "O_uni030A", "O_uni030A_uni0358", list(dict.fromkeys([m for m in (g_030A, g_030A_case) if m]))),
        ]:
            add_lig(r_g, [g_0358], out_g)
            for m_var in m_vars:
                add_lig(bg, [m_var, g_0358], out_g)
                add_lig(bg, [g_0358, m_var], out_g)

    for ln, cp, dn, mcp in toned_o:
        gn = name_from_cp(cp) or dn
        mn = name_from_cp(mcp)
        add_lig(gn, [g_0358], ln)
        if mn:
            add_lig(g_o, [mn, g_0358], ln)
            add_lig(g_o, [g_0358, mn], ln)
    for ln, cp, dn, mcp in toned_O:
        gn = name_from_cp(cp) or dn
        mn = name_from_cp(mcp)
        add_lig(gn, [g_0358], ln)
        if mn:
            add_lig(g_O, [mn, g_0358], ln)
            add_lig(g_O, [g_0358, mn], ln)

    add_lig(g_o, [g_0358], "o_uni0358")
    add_lig(g_O, [g_0358], "O_uni0358")

    for ln, cp, _ in eighth_lo:
        add_lig(name_from_cp(cp), [g_030D], ln)
    add_lig(g_i, [g_030D], "i_uni030D")
    add_lig(g_dotlessi, [g_030D], "i_uni030D")
    for ln, cp in eighth_hi:
        add_lig(name_from_cp(cp), [g_030D], ln)
        add_lig(name_from_cp(cp), [g_030D_case], ln)

    if g_030B:
        add_lig(g_i, [g_030B], "i_uni030B")
        add_lig(g_dotlessi, [g_030B], "i_uni030B")
        add_lig(g_I, [g_030B], "I_uni030B")

    for bg, mn, ln in synth_precomposed_ligs + ring_ligs + nasal_ligs:
        add_lig(bg, [mn], ln)
    for bg, comps, ln in coastal_ligs:
        add_lig(bg, comps, ln)
    for bg, pairs in sc_lig_mirrors.items():
        for comps, ln in pairs:
            add_lig_to(sc_subtable, bg, comps, ln)

    for llist in subtable.ligatures.values():
        llist.sort(key=lambda item: len(item.Component), reverse=True)
    for llist in sc_subtable.ligatures.values():
        llist.sort(key=lambda item: len(item.Component), reverse=True)

    # Also build Soft_Dotted contextual lookup in ccmp (with UseMarkFilteringSet) for unligated i/j + top mark
    top_mark_glyphs = [
        m
        for m in [g_030D, g_030D_case] + [
            name_from_cp(c)
            for c in (0x0300, 0x0301, 0x0302, 0x0303, 0x0304, 0x0306, 0x0307, 0x0308, 0x0309, 0x030A, 0x030B, 0x030C)
        ]
        if m and backend.exists(m)
    ]
    case_alts = collect_case_mark_alternates(font, top_mark_glyphs)
    for alts in case_alts.values():
        for a in alts:
            if a not in top_mark_glyphs and backend.exists(a):
                top_mark_glyphs.append(a)

    # Neutralize `--` -> en-dash if requested
    removed_dash_rules = [] if keep_double_hyphen else neutralize_double_hyphen(font, g_hyphen)

    # Update GDEF glyph classes & MarkGlyphSetsDef (for UseMarkFilteringSet)
    created_gdef = "GDEF" not in font
    if created_gdef:
        gdef_tbl = newTable("GDEF")
        gdef_tbl.table = ot.GDEF()
        gdef_tbl.table.Version = 0x00010002
        gdef_tbl.table.GlyphClassDef = ot.GlyphClassDef()
        gdef_tbl.table.GlyphClassDef.classDefs = {}
        gdef_tbl.table.AttachList = None
        gdef_tbl.table.LigCaretList = None
        gdef_tbl.table.MarkAttachClassDef = None
        gdef_tbl.table.MarkGlyphSetsDef = None
        font["GDEF"] = gdef_tbl
    gdef_t = font["GDEF"].table
    if gdef_t.Version < 0x00010002:
        gdef_t.Version = 0x00010002
    if gdef_t.GlyphClassDef is None:
        gdef_t.GlyphClassDef = ot.GlyphClassDef()
        gdef_t.GlyphClassDef.classDefs = {}
    cdefs = gdef_t.GlyphClassDef.classDefs

    all_combining_cps = [0x0300, 0x0301, 0x0302, 0x0303, 0x0304, 0x0306, 0x0307, 0x0308, 0x0309, 0x030A, 0x030B, 0x030C, 0x030D, 0x0323, 0x0324, 0x0327, 0x0358]
    all_mark_names = set(top_mark_glyphs)
    for mcp in all_combining_cps:
        mn = name_from_cp(mcp)
        if mn and backend.exists(mn):
            all_mark_names.add(mn)
    if created_gdef:
        import unicodedata as _ud
        for cp, gn in cmap.items():
            if backend.exists(gn) and _ud.category(chr(cp)).startswith("M"):
                all_mark_names.add(gn)
    for mn in all_mark_names:
        cdefs[mn] = 3
    new_base_names = (
        set(backend._touched)
        | {gn for gn in (g_207F, g_1D3A, g_dotlessi, g_dotlessj, name_from_cp(0x1E72), name_from_cp(0x1E73)) if gn}
    ) - all_mark_names
    for gn in new_base_names:
        if backend.exists(gn):
            cdefs[gn] = 1

    # Add MarkGlyphSetsDef for @TopMarks
    if getattr(gdef_t, "MarkGlyphSetsDef", None) is None:
        gdef_t.MarkGlyphSetsDef = ot.MarkGlyphSetsDef()
        gdef_t.MarkGlyphSetsDef.MarkSetTableFormat = 1
        gdef_t.MarkGlyphSetsDef.Coverage = []
    if getattr(gdef_t.MarkGlyphSetsDef, "MarkSetTableFormat", None) is None:
        gdef_t.MarkGlyphSetsDef.MarkSetTableFormat = 1
    cov_top = ot.Coverage()
    cov_top.glyphs = sorted([m for m in top_mark_glyphs if backend.exists(m)], key=font.getGlyphID)
    top_filter_idx = len(gdef_t.MarkGlyphSetsDef.Coverage)
    gdef_t.MarkGlyphSetsDef.Coverage.append(cov_top)
    gdef_t.MarkGlyphSetsDef.MarkSetCount = len(gdef_t.MarkGlyphSetsDef.Coverage)

    # Prepend Soft_Dotted + primary POJ/PFS ccmp ligatures at GSUB LookupList[0..2] (before native liga!)
    lk_lig = ot.Lookup()
    lk_lig.LookupType = 4
    lk_lig.LookupFlag = 0
    lk_lig.SubTable = [subtable]
    lk_lig.SubTableCount = 1

    soft_map = {}
    if g_i and g_dotlessi and g_i != g_dotlessi:
        soft_map[g_i] = g_dotlessi
    if g_j and g_dotlessj and g_j != g_dotlessj:
        soft_map[g_j] = g_dotlessj
    if soft_map and cov_top.glyphs:
        st_s = ot.SingleSubst()
        st_s.Format = 2
        st_s.mapping = soft_map
        lu_s = ot.Lookup()
        lu_s.LookupType = 1
        lu_s.LookupFlag = 0
        lu_s.SubTable = [st_s]
        lu_s.SubTableCount = 1

        st_c = ot.ChainContextSubst()
        st_c.Format = 3
        st_c.BacktrackCoverage = []
        ic = ot.Coverage()
        ic.glyphs = sorted(soft_map.keys(), key=font.getGlyphID)
        st_c.InputCoverage = [ic]
        lc = ot.Coverage()
        lc.glyphs = list(cov_top.glyphs)
        st_c.LookAheadCoverage = [lc]
        slr = ot.SubstLookupRecord()
        slr.SequenceIndex = 0
        slr.LookupListIndex = 1  # lu_s sits at index 1 after prepending [lu_c, lu_s, lk_lig]
        st_c.SubstLookupRecord = [slr]
        lu_c = ot.Lookup()
        lu_c.LookupType = 6
        lu_c.LookupFlag = 0x0010  # UseMarkFilteringSet
        lu_c.MarkFilteringSet = top_filter_idx
        lu_c.SubTable = [st_c]
        lu_c.SubTableCount = 1

        front_lookups = [lu_c, lu_s, lk_lig]
        shift_gsub_lookup_indices(gsub, len(front_lookups))
        gsub.LookupList.Lookup = front_lookups + list(gsub.LookupList.Lookup)
        gsub.LookupList.LookupCount = len(gsub.LookupList.Lookup)
        attach_feature(gsub, "ccmp", 2, prepend=True)
        attach_feature(gsub, "ccmp", 0, prepend=True)
    else:
        shift_gsub_lookup_indices(gsub, 1)
        gsub.LookupList.Lookup = [lk_lig] + list(gsub.LookupList.Lookup)
        gsub.LookupList.LookupCount = len(gsub.LookupList.Lookup)
        attach_feature(gsub, "ccmp", 0, prepend=True)

    # Append small-cap .pojsc ligatures at the end of GSUB LookupList (after smcp/c2sc!)
    if sc_subtable.ligatures:
        lk_sc_lig = ot.Lookup()
        lk_sc_lig.LookupType = 4
        lk_sc_lig.LookupFlag = 0
        lk_sc_lig.SubTable = [sc_subtable]
        lk_sc_lig.SubTableCount = 1
        gsub.LookupList.Lookup.append(lk_sc_lig)
        gsub.LookupList.LookupCount = len(gsub.LookupList.Lookup)
        attach_feature(gsub, "ccmp", gsub.LookupList.LookupCount - 1, prepend=False)

    # 13. Build GPOS mark anchors (top + bottom + topright across base, *.case, feature alternates) + IgnoreMarks PairPos kerns
    gpos = ensure_ot_table(font, "GPOS")

    core_bases = [name_from_cp(ord(c)) for c in "aeiomuygAEIOMUnNYG"] + [g_dotlessi, g_dotlessj, name_from_cp(0x1E72), name_from_cp(0x1E73)]
    if not had_gpos_mark:
        # Anchor ALL Latin bases + precomposed vowels so adding GPOS never breaks HarfBuzz fallback on other marks!
        for c in "bcdfghjklpqrstvwxyzBCDFGHJKLPQRSTVWXYZ":
            gn = name_from_cp(ord(c))
            if gn:
                core_bases.append(gn)
    core_bases = [g for g in dict.fromkeys(core_bases) if g and backend.exists(g)]
    alt_map = collect_feature_alternates(font, core_bases + [name_from_cp(cp) for _, cp, _, _ in toned_o + toned_O if name_from_cp(cp)])
    all_alt_bases = set(sc_toned_o_glyphs)
    for s in alt_map.values():
        all_alt_bases.update(g for g in s if backend.exists(g))

    def build_markbase(mark_list, base_map):
        m_items = sorted([(font.getGlyphID(gn), gn, ax, ay) for gn, ax, ay in mark_list if backend.exists(gn)])
        b_items = sorted([(font.getGlyphID(gn), gn, ax, ay) for gn, (ax, ay) in base_map.items() if backend.exists(gn)])
        if not m_items or not b_items:
            return None
        st = ot.MarkBasePos()
        st.Format = 1
        st.ClassCount = 1
        st.MarkCoverage = ot.Coverage()
        st.MarkCoverage.glyphs = [x[1] for x in m_items]
        st.MarkArray = ot.MarkArray()
        st.MarkArray.MarkRecord = []
        for _, _, ax, ay in m_items:
            mr = ot.MarkRecord()
            mr.Class = 0
            anc = ot.Anchor()
            anc.Format = 1
            anc.XCoordinate = int(round(ax))
            anc.YCoordinate = int(round(ay))
            mr.MarkAnchor = anc
            st.MarkArray.MarkRecord.append(mr)
        st.MarkArray.MarkCount = len(st.MarkArray.MarkRecord)
        st.BaseCoverage = ot.Coverage()
        st.BaseCoverage.glyphs = [x[1] for x in b_items]
        st.BaseArray = ot.BaseArray()
        st.BaseArray.BaseRecord = []
        for _, _, ax, ay in b_items:
            br = ot.BaseRecord()
            anc = ot.Anchor()
            anc.Format = 1
            anc.XCoordinate = int(round(ax))
            anc.YCoordinate = int(round(ay))
            br.BaseAnchor = [anc]
            st.BaseArray.BaseRecord.append(br)
        st.BaseArray.BaseCount = len(st.BaseArray.BaseRecord)
        lk = ot.Lookup()
        lk.LookupType = 4
        lk.LookupFlag = 0
        lk.SubTable = [st]
        lk.SubTableCount = 1
        return lk

    # Top anchors (all top marks + .case forms)
    uc_anchor_bases = {
        name_from_cp(cp)
        for cp in (list(range(ord("A"), ord("Z") + 1)) + [0x1E72])
        if name_from_cp(cp)
    }
    uc_anchor_bases.update(sc_toned_o_glyphs)
    for alt_bg in all_alt_bases:
        if alt_bg and alt_bg[0].isupper():
            uc_anchor_bases.add(alt_bg)
    top_bases = {}
    for bg in core_bases + sorted(all_alt_bases):
        bb = backend.get_bbox(bg)
        if bb[3] > 0:
            is_uc = (bg in uc_anchor_bases) or (bool(bg) and bg[0].isupper() and not bg.startswith("u"))
            cx, ty = top_anchor_of(bg, is_uc=is_uc, is_dotlessi=(bg == g_dotlessi))
            top_bases[bg] = (cx, ty)

    extra_mark_cps = (0x0303, 0x0307, 0x030A, 0x030C) if not had_gpos_mark else ()
    top_mark_candidates = list(top_mark_glyphs)
    for mcp in extra_mark_cps:
        mn = name_from_cp(mcp)
        if mn and mn not in top_mark_candidates:
            top_mark_candidates.append(mn)
    top_marks = []
    for mn in dict.fromkeys(top_mark_candidates):
        if mn and backend.exists(mn):
            mb = backend.get_bbox(mn)
            if mb != (0, 0, 0, 0):
                top_marks.append((mn, (mb[0] + mb[2]) * 0.5, mb[1]))

    # Preserve pre-existing hand-tuned/italic GPOS mark anchors by only emitting uncovered (base, mark) subtables
    native_mark_bases = set()
    native_mark_glyphs = set()
    if had_gpos_mark and gpos.LookupList and gpos.LookupList.Lookup:
        for frec in gpos.FeatureList.FeatureRecord:
            if frec.FeatureTag != "mark":
                continue
            for lidx in frec.Feature.LookupListIndex:
                lu = gpos.LookupList.Lookup[lidx]
                for st in lu.SubTable:
                    real_st = st.ExtSubTable if lu.LookupType == 9 else st
                    ltype = st.ExtensionLookupType if lu.LookupType == 9 else lu.LookupType
                    if ltype == 4 and getattr(real_st, "MarkCoverage", None) and getattr(real_st, "BaseCoverage", None):
                        native_mark_glyphs.update(real_st.MarkCoverage.glyphs or [])
                        native_mark_bases.update(real_st.BaseCoverage.glyphs or [])

    if had_gpos_mark and native_mark_glyphs and native_mark_bases:
        new_top_marks = [tm for tm in top_marks if tm[0] not in native_mark_glyphs]
        existing_top_marks = [tm for tm in top_marks if tm[0] in native_mark_glyphs]
        uncovered_top_bases = {bg: pt for bg, pt in top_bases.items() if bg not in native_mark_bases}
        for sub_marks, sub_bases in ((new_top_marks, top_bases), (existing_top_marks, uncovered_top_bases)):
            lk_sub = build_markbase(sub_marks, sub_bases)
            if lk_sub:
                gpos.LookupList.Lookup.append(lk_sub)
                gpos.LookupList.LookupCount = len(gpos.LookupList.Lookup)
                attach_feature(gpos, "mark", gpos.LookupList.LookupCount - 1)
    else:
        lk_top = build_markbase(top_marks, top_bases)
        if lk_top:
            gpos.LookupList.Lookup.append(lk_top)
            gpos.LookupList.LookupCount = len(gpos.LookupList.Lookup)
            attach_feature(gpos, "mark", gpos.LookupList.LookupCount - 1)

    # Bottom anchors (U+0324 + extra below marks if GPOS-less)
    bot_bases = {}
    bot_cands = (
        [g_o, g_O, g_u, g_U, "u_uni030D", "U_uni030D"]
        + [name_from_cp(cp) for _, cp, _, _ in toned_o + toned_O]
        + [name_from_cp(cp) for cp in pre_toned_u.values()]
        + list(all_alt_bases)
    )
    if not had_gpos_mark:
        bot_cands.extend(core_bases)
    for bg in dict.fromkeys(bot_cands):
        if bg and backend.exists(bg):
            bb = backend.get_bbox(bg)
            bot_bases[bg] = ((bb[0] + bb[2]) * 0.5, bb[1] - below_gap)
    bot_marks = [(g_0324, dia_cx, dia_box[3])]
    if not had_gpos_mark:
        for mcp in (0x0323, 0x0327):
            mn = name_from_cp(mcp)
            if mn and mn != g_0324 and backend.exists(mn):
                mb = backend.get_bbox(mn)
                bot_marks.append((mn, (mb[0] + mb[2]) * 0.5, mb[3]))
    lk_bot = build_markbase(bot_marks, bot_bases)
    if lk_bot:
        gpos.LookupList.Lookup.append(lk_bot)
        gpos.LookupList.LookupCount = len(gpos.LookupList.Lookup)
        attach_feature(gpos, "mark", gpos.LookupList.LookupCount - 1)

    # Topright anchors for U+0358 (on o, O, all toned precomposed incl. ocaron/Ocaron & ring, alternates)
    tr_bases = {}
    tr_lo_set = {g_o, name_from_cp(0x01D2), "o_uni030A", "o_uni030D"} | {name_from_cp(cp) for _, cp, _, _ in toned_o}
    tr_hi_set = {g_O, name_from_cp(0x01D1), "O_uni030A", "O_uni030D"} | {name_from_cp(cp) for _, cp, _, _ in toned_O}
    tr_cands = (
        [g_o, g_O, name_from_cp(0x01D2), name_from_cp(0x01D1), "o_uni030A", "O_uni030A"]
        + [name_from_cp(cp) for _, cp, _, _ in toned_o + toned_O]
        + list(all_alt_bases)
    )
    for bg in dict.fromkeys(tr_cands):
        if bg and backend.exists(bg):
            pts = backend.get_points(bg)
            if bg in tr_lo_set and g_o and backend.exists(g_o):
                dx, dy = dot_x_lo, dot_y_lo
                acc_pts = [p for p in pts if p[1] > o_box[3] + max(1, u(0.015))]
                if acc_pts and not mono_cell:
                    near = [p[0] for p in acc_pts if p[1] <= dy + dot_h + min_tone_gap]
                    if near:
                        dx = max(dx, int(round(max(near) + min_tone_gap)))
            elif bg in tr_hi_set and g_O and backend.exists(g_O):
                dx, dy = dot_x_hi, dot_y_hi
                acc_pts = [p for p in pts if p[1] > O_box[3] + max(1, u(0.015))]
                if acc_pts and not mono_cell:
                    near = [p[0] for p in acc_pts if p[1] <= dy + dot_h + min_tone_gap]
                    if near:
                        dx = max(dx, int(round(max(near) + min_tone_gap)))
            else:
                bb = backend.get_bbox(bg)
                dx, dy = find_shoulder_dot(pts, bb)
            tr_bases[bg] = (dx, dy)
    lk_tr = build_markbase([(g_0358, b358[0], b358[1])], tr_bases)
    if lk_tr:
        gpos.LookupList.Lookup.append(lk_tr)
        gpos.LookupList.LookupCount = len(gpos.LookupList.Lookup)
        attach_feature(gpos, "mark", gpos.LookupList.LookupCount - 1)

    # IgnoreMarks PairPos kerns before ⁿ/ᴺ (and hyphen tuck after ⁿ/ᴺ)
    if not mono_cell and (not backend.is_empty(g_207F) or not backend.is_empty(g_1D3A)):
        pair_map = {}
        min_nasal_gap = 1 if upm <= 32 else max(1, u(0.038))
        cand_cps = [
            ord("i"), 0x0131,
            0x00E1, 0x00E0, 0x00E2, 0x0101, 0x0103, 0x00E5,
            0x00E9, 0x00E8, 0x00EA, 0x0113, 0x0115,
            0x00ED, 0x00EC, 0x00EE, 0x012B, 0x012D,
            0x00F3, 0x00F2, 0x00F4, 0x014D, 0x014F, 0x0151,
            0x00FA, 0x00F9, 0x00FB, 0x016B, 0x016D, 0x016F, 0x0171,
            0x00FD, 0x1EF3, 0x0177, 0x0233, 0x1E99,
        ]
        cand_glyphs = []
        for cp in cand_cps:
            gn = name_from_cp(cp)
            if gn and gn not in cand_glyphs:
                cand_glyphs.append(gn)
        for extra in (
            "i_uni030D", "i_uni030A", "e_uni030D", "e_uni030A", "o_uni030D", "o_uni030A",
            "a_uni030D", "u_uni030D", "y_uni030D", "i_uni030B", "uni1E73",
            "m_uni030D", "n_uni030D", "m_uni030A", "n_uni030A",
            "o_uni0358", "oacute_uni0358", "ograve_uni0358", "ocircumflex_uni0358", "omacron_uni0358",
            "obreve_uni0358", "ohungarumlaut_uni0358", "o_uni030D_uni0358", "o_uni030A_uni0358",
        ):
            if backend.exists(extra) and extra not in cand_glyphs:
                cand_glyphs.append(extra)

        uc_cand_cps = [
            ord("A"), ord("E"), ord("I"), ord("O"), ord("U"), ord("Y"),
            0x00C1, 0x00C0, 0x00C2, 0x0100, 0x0102, 0x00C5,
            0x00C9, 0x00C8, 0x00CA, 0x0112, 0x0114,
            0x00CD, 0x00CC, 0x00CE, 0x012A, 0x012C,
            0x00D3, 0x00D2, 0x00D4, 0x014C, 0x014E, 0x0150,
            0x00DA, 0x00D9, 0x00DB, 0x016A, 0x016C, 0x016E, 0x0170,
            0x00DD, 0x1EF2, 0x0176, 0x0232, 0x1E72,
        ]
        uc_cand_glyphs = [name_from_cp(cp) for cp in uc_cand_cps if name_from_cp(cp)]
        for extra in (
            "I_uni030D", "I_uni030A", "I_uni030B", "A_uni030D", "E_uni030D", "O_uni030D", "U_uni030D", "Y_uni030D",
            "O_uni0358", "Oacute_uni0358", "Ograve_uni0358", "Ocircumflex_uni0358", "Omacron_uni0358",
            "Obreve_uni0358", "Ohungarumlaut_uni0358", "O_uni030D_uni0358", "O_uni030A_uni0358",
        ):
            if backend.exists(extra) and extra not in uc_cand_glyphs:
                uc_cand_glyphs.append(extra)

        for sup_gn, pre_list in ((g_207F, cand_glyphs), (g_1D3A, uc_cand_glyphs)):
            if not sup_gn or backend.is_empty(sup_gn):
                continue
            sup_box = backend.get_bbox(sup_gn)
            for g1 in dict.fromkeys(pre_list):
                if not g1 or not backend.exists(g1):
                    continue
                pts1 = backend.get_points(g1)
                if not pts1:
                    continue
                adv1 = backend.hmtx[g1][0]
                ov1 = [p[0] for p in pts1 if (sup_box[1] - min_nasal_gap) <= p[1] <= (sup_box[3] + min_nasal_gap)]
                if not ov1:
                    continue
                gap = (adv1 + sup_box[0]) - max(ov1)
                if gap < min_nasal_gap:
                    need = int(round(min_nasal_gap - gap))
                    if need > 0:
                        pair_map.setdefault(g1, {})[sup_gn] = max(pair_map.get(g1, {}).get(sup_gn, 0), need)

        if g_hyphen and backend.exists(g_hyphen):
            hb_box = backend.get_bbox(g_hyphen)
            for sup_gn in dict.fromkeys(g for g in (g_207F, g_1D3A) if g):
                if not backend.exists(sup_gn):
                    continue
                sbox = backend.get_bbox(sup_gn)
                if sbox[1] > hb_box[3] + max(1, u(0.03)):
                    sup_rsb = backend.hmtx[sup_gn][0] - sbox[2]
                    room = sup_rsb + hb_box[0]
                    tuck = min(max(1, u(0.11)), int(round((sup_rsb + max(0, hb_box[0])) * 0.6)), room - max(1, u(0.02)))  # never under the raised letter
                    if tuck >= max(1, u(0.025)):
                        pair_map.setdefault(sup_gn, {})[g_hyphen] = -tuck

        if "kern" in font and not _gpos_has_kern(font):
            pair_map = {}  # only a legacy kern table: a GPOS kern feature would switch the font's own kerning off
        if pair_map:
            first_sorted = sorted(pair_map.keys(), key=font.getGlyphID)
            st = ot.PairPos()
            st.Format = 1
            st.ValueFormat1 = 4
            st.ValueFormat2 = 0
            st.Coverage = ot.Coverage()
            st.Coverage.glyphs = first_sorted
            st.PairSet = []
            for g1 in first_sorted:
                ps = ot.PairSet()
                ps.PairValueRecord = []
                for g2, val in sorted(pair_map[g1].items(), key=lambda x: font.getGlyphID(x[0])):
                    pvr = ot.PairValueRecord()
                    pvr.SecondGlyph = g2
                    vr = ot.ValueRecord()
                    vr.XAdvance = val
                    pvr.Value1 = vr
                    ps.PairValueRecord.append(pvr)
                ps.PairValueCount = len(ps.PairValueRecord)
                st.PairSet.append(ps)
            st.PairSetCount = len(st.PairSet)
            lk_k = ot.Lookup()
            lk_k.LookupType = 2
            lk_k.LookupFlag = 0x0008  # IgnoreMarks
            lk_k.SubTable = [st]
            lk_k.SubTableCount = 1
            gpos.LookupList.Lookup.append(lk_k)
            gpos.LookupList.LookupCount = len(gpos.LookupList.Lookup)
            attach_feature(gpos, "kern", gpos.LookupList.LookupCount - 1)

    dst_path.parent.mkdir(parents=True, exist_ok=True)
    font.save(str(dst_path))
    colr_warn = ("SVG " in font) or ("COLR" in font and font["COLR"].version > 0)
    summary = {
        "source": str(src_path),
        "output": str(dst_path),
        "outline_format": "CFF" if backend.is_cff else "glyf",
        "mode": resolved_mode,
        "upm": upm,
        "monospace_cell": mono_cell,
        "instantiated": instantiated,
        "had_gpos_mark": had_gpos_mark,
        "stem_w": stem_w,
        "slant_deg": slant_deg,
        "rounded_terminals": is_rounded,
        "added_glyphs_count": len(dict.fromkeys(added_glyphs)),
        "removed_double_hyphen_rules": removed_dash_rules,
        "colour_layer_review_needed": colr_warn,
    }
    font.close()
    # 13b. Style of the added marks: the font's own accent design of each case (line count, weight, size, dot shape)
    summary["style_fit"] = run_style_fit(dst_path, src_path, instantiated) if style_fit else {"style_fit": "off"}
    # 14. Tone mark vs. neighbouring letter clearance: kern apart the pairs the audit gate would flag (jī, Tī, fì, îⁿ)
    summary["neighbor_clearance"] = (fix_neighbor_clearance(dst_path, keep_native=keep_native_overlaps)
                                     if neighbor_kerns else {"status": "off"})
    # 15. Running text and Apple's engine: tone 6, hyphen after the raised n, mark lookups last. Nothing may run after it that adds a lookup.
    summary["finish"] = run_finish(dst_path, src_path, instantiated, tone6) if finish else {"finish": "off"}
    if report_path:
        Path(report_path).parent.mkdir(parents=True, exist_ok=True)
        Path(report_path).write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def _gpos_has_kern(font):
    if "GPOS" not in font or not font["GPOS"].table.FeatureList:
        return False
    return any(fr.FeatureTag == "kern" for fr in font["GPOS"].table.FeatureList.FeatureRecord)


def _append_pair_kerns(font, pair_map):
    """Append one GPOS PairPos lookup {first glyph: {second glyph: extra advance}} to the Latin `kern` feature.
    LookupFlag 0: a pair matches only when the two glyphs really stand side by side, so a kern measured for
    T + ī can never leak onto T + i or onto a cluster with another mark in between."""
    gpos = ensure_ot_table(font, "GPOS")
    first_sorted = sorted(pair_map, key=font.getGlyphID)
    st = ot.PairPos()
    st.Format = 1
    st.ValueFormat1 = 4
    st.ValueFormat2 = 0
    st.Coverage = ot.Coverage()
    st.Coverage.glyphs = first_sorted
    st.PairSet = []
    for g1 in first_sorted:
        ps = ot.PairSet()
        ps.PairValueRecord = []
        for g2, val in sorted(pair_map[g1].items(), key=lambda x: font.getGlyphID(x[0])):
            pvr = ot.PairValueRecord()
            pvr.SecondGlyph = g2
            vr = ot.ValueRecord()
            vr.XAdvance = int(val)
            pvr.Value1 = vr
            ps.PairValueRecord.append(pvr)
        ps.PairValueCount = len(ps.PairValueRecord)
        st.PairSet.append(ps)
    st.PairSetCount = len(st.PairSet)
    lk = ot.Lookup()
    lk.LookupType = 2
    lk.LookupFlag = 0
    lk.SubTable = [st]
    lk.SubTableCount = 1
    gpos.LookupList.Lookup.append(lk)
    gpos.LookupList.LookupCount = len(gpos.LookupList.Lookup)
    attach_feature(gpos, "kern", gpos.LookupList.LookupCount - 1)


def _append_context_kerns(font, rules):
    """Append contextual kerns for toned clusters that stay base + mark glyphs: `rules` is a list of
    (glyph that gets the extra advance, [glyphs that must follow it], extra advance). One ChainContextPos
    (format 3) subtable per rule, so the kern fires only before / after that exact base + mark sequence."""
    gpos = ensure_ot_table(font, "GPOS")
    lookups = gpos.LookupList.Lookup

    def cov(glyphs):
        c = ot.Coverage()
        c.glyphs = sorted(set(glyphs), key=font.getGlyphID)
        return c

    single_idx = {}
    for dx in sorted({r[2] for r in rules}):
        sp = ot.SinglePos()
        sp.Format = 1
        sp.Coverage = cov([r[0] for r in rules if r[2] == dx])
        sp.ValueFormat = 4
        sp.Value = ot.ValueRecord()
        sp.Value.XAdvance = int(dx)
        lk = ot.Lookup()
        lk.LookupType = 1
        lk.LookupFlag = 0
        lk.SubTable = [sp]
        lk.SubTableCount = 1
        lookups.append(lk)
        single_idx[dx] = len(lookups) - 1
    subtables = []
    for g1, after, dx in sorted(rules, key=lambda r: (-len(r[1]), font.getGlyphID(r[0]))):
        st = ot.ChainContextPos()
        st.Format = 3
        st.BacktrackGlyphCount = 0
        st.BacktrackCoverage = []
        st.InputGlyphCount = 1
        st.InputCoverage = [cov([g1])]
        st.LookAheadGlyphCount = len(after)
        st.LookAheadCoverage = [cov([g]) for g in after]
        rec = ot.PosLookupRecord()
        rec.SequenceIndex = 0
        rec.LookupListIndex = single_idx[dx]
        st.PosCount = 1
        st.PosLookupRecord = [rec]
        subtables.append(st)
    lk = ot.Lookup()
    lk.LookupType = 8
    lk.LookupFlag = 0
    lk.SubTable = subtables
    lk.SubTableCount = len(subtables)
    lookups.append(lk)
    gpos.LookupList.LookupCount = len(lookups)
    attach_feature(gpos, "kern", gpos.LookupList.LookupCount - 1)


def fix_neighbor_clearance(font_path: Path, out_path: Path = None, max_passes: int = 3, keep_native: bool = False):
    """Kern apart every written pair whose tone mark touches or crowds the letter beside it (jī, Tī, fì, îⁿ).

    Runs on a built font file: shapes the same pairs as the context_sweep.py `neighbor_collisions` gate with
    HarfBuzz, and for each pair closer than NEIGHBOR_TIGHT adds the smallest kern that leaves
    NEIGHBOR_CLEAR of the em between the mark and the neighbour: a GPOS pair kern when the toned cluster is
    one glyph (T + imacron), a contextual kern when it stays base + mark glyphs (T before dotlessi + ring).
    Every kern is re-measured; one that did not open the gap is taken out again. No outline is changed.
    Left alone, and reported under `left`:
      untoned         a pair without a tone mark (plain fi): the parent font's own text is never respaced
      native-overlap  only with keep_native=True: the neighbour overlaps tall letters by design (swash
                      capitals). By default such a pair is kerned like any other, because a tone mark that
                      fuses with the hook of f or the bar of a swash T cannot be read
      joined          the two letters join at or below the x-height; a kern would open the join
      too-far         needs more than NEIGHBOR_KERN_MAX of the em; narrow or move the mark instead
      unresolved      kerning does not open the gap (typically a mark that is not attached to its base)
      decomposed      neither a pair kern nor a base + mark context can single the cluster out
    Monospace fonts and fonts whose only kerning is a legacy `kern` table are never kerned.
    Returns a summary dict; `out_path` defaults to `font_path`.
    """
    import io

    tools_dir = str(Path(__file__).resolve().parent)
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    try:
        import mark_order
        import context_sweep as cs
    except Exception as exc:  # uharfbuzz missing: the build itself must still succeed
        return {"status": "skipped", "reason": f"context_sweep unavailable ({exc})"}

    font_path = Path(font_path)
    out_path = Path(out_path) if out_path else font_path
    base_data = font_path.read_bytes()
    report = {"status": "ok", "passes": 0, "kerned": {}, "left": {}}
    accepted = {}  # pair text -> [glyph sequence, total extra advance, gap measured before the last increase]
    dropped = set()  # pairs whose kern did not open the gap
    data = base_data

    def build(acc):
        if not acc:
            return base_data
        font = TTFont(io.BytesIO(base_data))
        pair_map, rules = {}, {}
        for seq, dx, _gap in acc.values():
            if len(seq) == 2:
                pair_map.setdefault(seq[0], {})[seq[1]] = max(pair_map.get(seq[0], {}).get(seq[1], 0), dx)
            else:
                key = (seq[0], tuple(seq[1:]))  # the first glyph of the pair carries the extra advance
                rules[key] = max(rules.get(key, 0), dx)
        if pair_map:
            _append_pair_kerns(font, pair_map)
        if rules:
            _append_context_kerns(font, [(g1, list(after), dx) for (g1, after), dx in rules.items()])
        mark_order.apply(font)  # Apple's engine attaches a mark at once: every kerning lookup has to come before
        buf = io.BytesIO()
        font.save(buf)
        font.close()
        return buf.getvalue()

    for attempt in range(max_passes + 1):
        font = TTFont(io.BytesIO(data))
        scan = cs.NeighborScan(data, font)
        upm = scan.upm
        clear, cap = cs.NEIGHBOR_CLEAR * upm, cs.NEIGHBOR_KERN_MAX * upm
        quant = max(1, upm // 250)
        _checked, hits = scan.scan(detail=True)
        skip_all = None
        if cs.detect_monospace_cell(scan.hb_font):
            skip_all = ("monospace", "monospace: pair kerns would break the cell grid")
        elif "kern" in font and not _gpos_has_kern(font):
            skip_all = ("legacy-kern", "legacy kern table without GPOS kern: a GPOS kern feature would switch it off")
        if skip_all:
            report.update(status="skipped", reason=skip_all[1], left={t: [h["gap"], skip_all[0]] for t, h in hits.items()})
            font.close()
            break
        report["left"] = {}
        changed = False
        for text, h in hits.items():
            why = None
            tg_marks = [scan.is_mark(x[0], x[4]) for x in h["tg"]]
            single = len(h["tg"]) == 1 and len(h["ng"]) == 1
            if text in dropped:
                why = "unresolved"
            elif h["target_nfd"] == h["target"] and len(h["target"]) == 1:
                why = "untoned"
            elif h["kind"] == "native-overlap" and keep_native:
                why = "native-overlap"
            elif not single and (len(h["ng"]) != 1 or tg_marks[0] or not all(tg_marks[1:])):
                why = "decomposed"
            elif h.get("joined") or scan.joined(h["neigh"], h["target_nfd"][0], h["side"]):
                why = "joined"
            elif text in accepted and h["gap"] <= accepted[text][2] + 1:
                why = "unresolved"  # the kern is applied but the mark did not move away: take it out again
                del accepted[text]
                dropped.add(text)
                changed = True
            else:
                dx = scan.shift_needed(h, clear, cap)
                total = (accepted[text][1] if text in accepted else 0) + (dx or 0)
                if dx is None or total > cap:
                    why = "too-far"
                    if text in accepted:
                        del accepted[text]
                        dropped.add(text)
                        changed = True
                elif attempt >= max_passes:
                    why = "unresolved"
                else:
                    if not single:
                        dx = int(math.ceil(dx / quant) * quant)
                    left_g, right_g = (h["ng"], h["tg"]) if h["side"] == "L" else (h["tg"], h["ng"])
                    seq = [scan.order[x[0]] for x in left_g + right_g]
                    accepted[text] = [seq, (accepted[text][1] if text in accepted else 0) + dx, h["gap"]]
                    changed = True
            if why:
                report["left"][text] = [h["gap"], why]
        font.close()
        if not changed:
            break
        data = build(accepted)
        report["passes"] += 1
    report["kerned"] = {t: v[1] for t, v in accepted.items()}
    if data != base_data or out_path != font_path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(data)
    report["kerned_count"] = len(report["kerned"])
    report["max_kern"] = max(report["kerned"].values(), default=0)
    report["left_count"] = len(report["left"])
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--mode", choices=("auto", "poj", "hanlo"), default="auto")
    parser.add_argument("--instance", help="Comma-separated axis location, e.g. wght=400")
    parser.add_argument("--keep-double-hyphen", action="store_true")
    parser.add_argument("--report", type=Path, help="Optional JSON summary output path")
    parser.add_argument("--no-neighbor-kerns", action="store_true",
                        help="Skip the final pass that kerns tone marks clear of the letter beside them")
    parser.add_argument("--no-style-fit", action="store_true",
                        help="Skip the pass that redraws the added marks after the font's own accents of the same case")
    parser.add_argument("--no-finish", action="store_true",
                        help="Skip the last pass (finish.py: tone 6, hyphen after the raised n, order of the mark rules)")
    parser.add_argument("--no-tone6", action="store_true", help="Do not add tone 6 (caron) letters")
    parser.add_argument("--keep-native-overlaps", action="store_true",
                        help="Do not kern a tone mark away from a neighbour that overlaps tall letters by design (swash capitals)")
    parser.add_argument("--neighbor-kerns-only", action="store_true",
                        help="INPUT is an already built font: only add the tone mark / neighbour pair kerns and write --out")
    args = parser.parse_args()
    if args.neighbor_kerns_only:
        summary = {"source": str(args.input), "output": str(args.out),
                   "neighbor_clearance": fix_neighbor_clearance(args.input, args.out, keep_native=args.keep_native_overlaps)}
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(summary, ensure_ascii=False))
        return
    summary = build_poj(
        args.input,
        args.out,
        mode=args.mode,
        instance_spec=args.instance,
        keep_double_hyphen=args.keep_double_hyphen,
        report_path=args.report,
        neighbor_kerns=not args.no_neighbor_kerns,
        style_fit=not args.no_style_fit,
        keep_native_overlaps=args.keep_native_overlaps,
        finish=not args.no_finish,
        tone6=not args.no_tone6,
    )
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
