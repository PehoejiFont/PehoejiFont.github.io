#!/usr/bin/env python3
"""
context_sweep.py — Deterministic POJ & Pha̍k-fa-sṳ context x feature shaping & table-invariant verifier.

Runs HarfBuzz context shaping across POJ + Pha̍k-fa-sṳ prefixes + OpenType GSUB features and checks:
  - cmap completeness against mandatory POJ/Coastal/KPL/Pha̍k-fa-sṳ repertoire (I-01)
  - NFC == NFD == dot-first == tone-first advance & visual equivalence (I-09)
  - context x feature defects: notdef, inside, far, tittle (I-05, I-07, I-10); bbox-inside hits whose ink is
    clear of the base and not enclosed are reported separately as non-hard context_sweep_advisory (inside-clear)
  - stale hmtx.lsb on non-POJ upstream glyphs: advisory lsb_mismatches_other_*
  - tone mark vs. neighbouring letter clearance on real syllable pairs (jī, Tī, chiū, īⁿ, o͘h): a mark whose ink
    touches the letter beside it is a hard neighbor_collisions item; a mark closer than NEIGHBOR_TIGHT is advisory
  - neutral-tone double hyphen `--` & fi̍t/fi̊ ligature shield preservation (I-10); another form of the hyphen is right as long as two
    strokes with white between them are drawn
  - hmtx.lsb == glyf.xMin, vmtx completeness, monospace cell width, original feature retention (I-09, I-11); when the original is another
    version of the font, no feature is called lost: original_differs says so instead
Clusters that no orthography writes (mark_place.unwritten) never fail the sweep: context_sweep_advisory lists them as "unwritten: ...".
In joined school hands the joining strokes and writing lines (cnct..., guide..., entr...) are not taken for the letter under a mark.
"""
import argparse
import json
import math
import re
import sys
import unicodedata as ud
from pathlib import Path

from fontTools.pens.basePen import BasePen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont
import uharfbuzz as hb


MANDATORY_CPS = (
    [0x0358, 0x030D, 0x030A, 0x207F, 0x1D3A, 0x0131, 0x0237, 0x0324, 0x1E72, 0x1E73,
     0x0300, 0x0301, 0x0302, 0x0304, 0x0306, 0x030B]
    + [0x00E1, 0x00E0, 0x00E2, 0x0101, 0x0103, 0x00E5, 0x00C1, 0x00C0, 0x00C2, 0x0100, 0x0102, 0x00C5,
       0x00E9, 0x00E8, 0x00EA, 0x0113, 0x0115, 0x00C9, 0x00C8, 0x00CA, 0x0112, 0x0114,
       0x00ED, 0x00EC, 0x00EE, 0x012B, 0x012D, 0x00CD, 0x00CC, 0x00CE, 0x012A, 0x012C,
       0x00F3, 0x00F2, 0x00F4, 0x014D, 0x014F, 0x0151, 0x00D3, 0x00D2, 0x00D4, 0x014C, 0x014E, 0x0150,
       0x00FA, 0x00F9, 0x00FB, 0x016B, 0x016D, 0x016F, 0x0171, 0x00DA, 0x00D9, 0x00DB, 0x016A, 0x016C, 0x016E, 0x0170,
       0x00FD, 0x1EF3, 0x0177, 0x0233, 0x1E99, 0x00DD, 0x1EF2, 0x0176, 0x0232,
       0x0144, 0x0143, 0x01F9, 0x01F8, 0x1E3F, 0x1E3E]
)

LOWER_T = [
    "o͘", "ó͘", "ò͘", "ô͘", "ō͘", "ŏ͘", "ő͘", "o̊͘", "o̍͘",
    "a̍", "e̍", "i̍", "o̍", "u̍", "m̍", "n̍", "y̍",
    "í", "ì", "î", "ī", "ĭ", "i̊", "i̋", "á", "ā", "ă", "å",
    "e̊", "ó", "ō", "ŏ", "o̊", "ő", "ú", "ū", "ŭ", "ů", "ű",
    "ý", "ỳ", "ŷ", "ȳ", "ẙ",
    "ḿ", "m̀", "m̂", "m̄", "m̊", "m̆", "ń", "ǹ", "n̂", "n̄", "n̊", "n̆",
    "o̤", "ó̤", "ò̤", "ô̤", "ō̤", "o̤̊", "ŏ̤", "o̤̍",
    "ṳ", "ṳ́", "ṳ̀", "ṳ̂", "ṳ̄", "ṳ̊", "ṳ̍", "ṳ̆",
]
UPPER_T = [
    "O͘", "Ó͘", "Ò͘", "Ô͘", "Ō͘", "Ŏ͘", "Ő͘", "O̊͘", "O̍͘",
    "A̍", "E̍", "I̍", "O̍", "U̍", "M̍", "N̍", "Y̍",
    "Ḿ", "M̀", "M̂", "M̄", "M̊", "M̆", "Ń", "Ǹ", "N̂", "N̄", "N̊", "N̆",
    "Å", "E̊", "Í", "Ī", "Ĭ", "I̊", "I̋", "O̊", "Ů", "Ý", "Ỳ", "Ŷ", "Ȳ", "Y̊",
    "Ṳ", "Ṳ́", "Ṳ̀", "Ṳ̂", "Ṳ̄", "Ṳ̊", "Ṳ̍", "Ṳ̆",
    "O̤", "Ó̤", "Ò̤", "Ô̤", "Ō̤", "O̤̊", "O̤̍", "Ŏ̤",
]
POJ = "abcefghijklmnopstuvy"
PREFIX_L = [""] + list(POJ) + ["ch", "kh", "ng", "ph", "th", "chh", "si", "ti", "pi", "ki", "mi", "fi", "vi", "yi", "ngi", "sh", "zh", "rh", "ts", "tsh", "ny"]
PREFIX_U = ["", "-"] + list(POJ.upper()) + list(POJ)
TOP_MARKS = {0x300, 0x301, 0x302, 0x304, 0x306, 0x308, 0x30A, 0x30B, 0x30D}

# Tone mark vs. neighbouring letter clearance (default features). Only pairs the orthographies really write:
# the letter before a toned vowel/nasal is the end of an initial or a medial vowel (jī, tī, chiū, Tī, Iū),
# the letter after it is a vowel, nasal or ⁿ (lâi, īⁿ); stop finals follow only tone 8 (o̍h, le̍k) and o͘ (o͘h).
NEIGHBOR_TOUCH = 0.010  # x UPM: mark ink closer than this to the neighbouring letter = collision (hard)
NEIGHBOR_TIGHT = 0.025  # x UPM: closer than this = advisory, review visually at reading size
NEIGHBOR_CLEAR = 0.030  # x UPM: clearance build_poj.py kerns a touching / tight pair out to
NEIGHBOR_KERN_MAX = 0.150  # x UPM: largest pair kern build_poj.py will add; beyond it the mark itself must change
NB_CONS = "bghjklmnpst"  # last letter of a Taigi POJ / KPL / shared Pha̍k-fa-sṳ initial
NB_PFS_CONS = "fvy"  # Pha̍k-fa-sṳ only: never beside tone 9 (U+0306 / U+030B) or the o͘ dot
NB_MEDIALS = "iou"
# Untoned pairs measured the same way, the dot of i standing in for the tone mark: the hook of f over i (Pha̍k-fa-sṳ fi)
NB_PLAIN_PAIRS = [("f", "i")]


def neighbor_contexts(tn: str, upper: bool):
    """Letters that can really stand before / after one toned cluster (NFD) -> ([lefts], [rights]).
    Lower-case clusters also get capital lefts (Tī, Jī, Iū); all-caps clusters get capital neighbours only."""
    base, marks = tn[0].lower(), set(tn[1:])
    if (base == "y" or ("\u0358" in marks and marks & {"\u030a", "\u030b"})
            or (base == "o" and {"\u0324", "\u030a"} <= marks)):
        return [], []  # y tones, ring / double acute + o͘ dot and ring + o̤ are stress clusters, not written syllables
    cons = NB_CONS + ("" if marks & {"\u0306", "\u030b", "\u0358"} else NB_PFS_CONS)
    if base in "mn":
        lefts = [c for c in cons if c != base]  # hm̄, sn̂g, mn̂g
        rights = ["g"] if base == "n" else (["h"] if "\u030d" in marks else [])  # n̄g, hm̍h
    else:
        lefts = list(cons) + [v for v in NB_MEDIALS if v != base]
        if "\u0358" in marks:
            rights = ["h", "\u207f"]  # o͘h, o͘ⁿ
        else:
            rights = [v for v in "aeiou" if v != base or base == "o"] + ["m", "n"]  # KPL óo keeps o
            if not marks & {"\u030a", "\u030b"}:
                rights.append("\u207f")  # ⁿ is POJ: never after the Pha̍k-fa-sṳ ring or the KPL double acute
            if "\u030d" in marks:
                rights += list("ptkh")
    if upper:
        return [c.upper() for c in lefts], [("\u1d3a" if c == "\u207f" else c.upper()) for c in rights]
    return lefts + [c.upper() for c in lefts], rights

def neighbor_set(text: str) -> str:
    """Test set a tone-mark/neighbour pair belongs to: 'poj', 'special-poj', 'kpl' or 'pfs' (plates 07-10)."""
    n = ud.normalize("NFD", text)
    if "\u030a" in n or any(c in "fvyFVY" for c in n):
        return "pfs"
    if "\u030b" in n or "\u030c" in n:
        return "kpl"
    if "\u0324" in n or ("\u0358" in n and ("\u207f" in n or "\u1d3a" in n)):
        return "special-poj"
    return "poj"


JOINING = ("cnct", "guide", "entr")  # glyphs of joined school hands that are drawn between a letter and its marks

SKIP_FEATS = {
    "aalt", "frac", "numr", "dnom", "sups", "subs", "sinf", "ordn", "zero", "tnum", "pnum", "lnum", "onum",
    "ccmp", "locl", "rlig", "calt", "liga", "clig", "rclt", "kern", "mark", "mkmk", "dist", "abvm", "blwm",
    "akhn", "blwf", "half", "haln", "nukt", "pres", "pstf", "psts", "rphf", "abvs", "blws", "cjct", "rkrf",
    "vatu", "pref", "abvf", "cfar", "init", "medi", "isol", "fina2", "fina3", "med2", "curs", "vert", "vrt2",
    "vkna", "hkna", "pwid", "hwid", "qwid", "twid", "fwid", "halt", "palt", "vhal", "vpal", "ruby", "jp78",
    "jp83", "jp90", "jp04", "nlck", "trad", "smpl", "expt", "hngl", "ljmo", "vjmo", "tjmo", "valt", "dlig",
    "hlig", "case", "nalt", "ornm",
}


def _collect_script_features(table):
    if not table or not table.ScriptList or not table.FeatureList:
        return set()
    tags = set()
    for sr in table.ScriptList.ScriptRecord:
        if sr.ScriptTag not in ("latn", "DFLT"):
            continue
        langs = []
        if sr.Script.DefaultLangSys:
            langs.append(sr.Script.DefaultLangSys)
        for lr in (sr.Script.LangSysRecord or []):
            langs.append(lr.LangSys)
        for ls in langs:
            if ls.ReqFeatureIndex != 0xFFFF and ls.ReqFeatureIndex < len(table.FeatureList.FeatureRecord):
                tags.add(table.FeatureList.FeatureRecord[ls.ReqFeatureIndex].FeatureTag)
            for i in (ls.FeatureIndex or []):
                if i < len(table.FeatureList.FeatureRecord):
                    tags.add(table.FeatureList.FeatureRecord[i].FeatureTag)
    return {t for t in tags if t.isascii()}


def _latin_text_features(font: TTFont, tag: str):
    """Feature tags HarfBuzz applies to Latin text by default: the default language system of `latn`, or of
    `DFLT` when the table has no `latn` script."""
    if tag not in font or not font[tag].table.ScriptList or not font[tag].table.FeatureList:
        return set()
    table = font[tag].table
    scripts = {sr.ScriptTag: sr.Script for sr in table.ScriptList.ScriptRecord}
    script = scripts.get("latn") or scripts.get("DFLT")
    ls = script.DefaultLangSys if script else None
    if ls is None:
        return set()
    recs = table.FeatureList.FeatureRecord
    idx = list(ls.FeatureIndex or []) + ([ls.ReqFeatureIndex] if ls.ReqFeatureIndex != 0xFFFF else [])
    return {recs[i].FeatureTag for i in idx if i < len(recs) and recs[i].FeatureTag.isascii()}


def all_gsub_features(font: TTFont):
    if "GSUB" not in font:
        return set()
    return _collect_script_features(font["GSUB"].table)


def user_gsub_features(font: TTFont):
    return sorted(t for t in all_gsub_features(font) if t not in SKIP_FEATS)


def all_gpos_features(font: TTFont):
    if "GPOS" not in font:
        return set()
    return _collect_script_features(font["GPOS"].table)


def detect_monospace_cell(hb_font: hb.Font):
    ws = set()
    for ch in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .,!-":
        buf = hb.Buffer()
        buf.add_str(ch)
        buf.guess_segment_properties()
        hb.shape(hb_font, buf, {})
        infos = buf.glyph_infos
        poss = buf.glyph_positions
        if infos and infos[0].codepoint != 0:
            ws.add(sum(p.x_advance for p in poss))
    if len(ws) == 1:
        w = next(iter(ws))
        if w > 0:
            return w
    return None


# 'inside' confirmation on rasterized ink (see truly_inside); tune with care -- validated on the PehoejiFont corpus
INSIDE_MIN_SIDES = 3
INSIDE_TOUCH_CELLS = 1
_INSIDE_DEBUG = None  # set to a list to record (sides, gap_cells) per candidate


class _FlattenPen(BasePen):
    """Collect glyph contours as flattened polylines (font units)."""

    def __init__(self, glyphSet, steps=8):
        super().__init__(glyphSet)
        self.contours, self.cur, self.steps = [], [], steps

    def _moveTo(self, pt):
        self.cur = [pt]

    def _lineTo(self, pt):
        self.cur.append(pt)

    def _curveToOne(self, p1, p2, p3):
        p0 = self._getCurrentPoint()
        for i in range(1, self.steps + 1):
            t = i / self.steps
            mt = 1 - t
            self.cur.append((mt**3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t**3 * p3[0],
                             mt**3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t**3 * p3[1]))

    def _qCurveToOne(self, p1, p2):
        p0 = self._getCurrentPoint()
        for i in range(1, self.steps + 1):
            t = i / self.steps
            mt = 1 - t
            self.cur.append((mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0],
                             mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1]))

    def _closePath(self):
        if len(self.cur) > 2:
            self.contours.append(self.cur)
        self.cur = []

    _endPath = _closePath


def _raster_cells(contours, cell):
    """Even-odd scanline fill -> set of (ix, iy) cells of size `cell` (glyph origin at 0,0)."""
    cells = set()
    if not contours:
        return cells
    ys = [p[1] for c in contours for p in c]
    edges = [(c[i - 1], c[i]) for c in contours for i in range(len(c))]
    for iy in range(int(min(ys) // cell), int(max(ys) // cell) + 1):
        yc = (iy + 0.5) * cell
        xs = sorted(a[0] + (yc - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
                    for a, b in edges if (a[1] <= yc < b[1]) or (b[1] <= yc < a[1]))
        for x0, x1 in zip(xs[0::2], xs[1::2]):
            for ix in range(int(round(x0 / cell)), int(round(x1 / cell))):
                cells.add((ix, iy))
    return cells


def _row_spans(contours, rh):
    """Non-zero-winding scanline fill -> {row: [(x0, x1), ...]} with exact x in font units, rows of height `rh`."""
    rows = {}
    if not contours:
        return rows
    ys = [p[1] for c in contours for p in c]
    edges = [(c[i - 1], c[i]) for c in contours for i in range(len(c)) if c[i - 1][1] != c[i][1]]
    for iy in range(int(math.floor(min(ys) / rh)), int(math.floor(max(ys) / rh)) + 1):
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
                if spans and start <= spans[-1][1]:
                    spans[-1] = (spans[-1][0], max(spans[-1][1], x))
                else:
                    spans.append((start, x))
        if spans:
            rows[iy] = spans
    return rows


def _span_gap(a, b, rh, limit):
    """Smallest distance (font units) between two row-span inks, capped at `limit`; 0 = touching or overlapping."""
    best = limit
    if not a or not b:
        return best
    reach = int(limit / rh) + 1
    for r, aspans in a.items():
        for r2 in range(r - reach, r + reach + 1):
            bspans = b.get(r2)
            if not bspans:
                continue
            dy = abs(r2 - r) * rh
            if dy >= best:
                continue
            for a0, a1 in aspans:
                for b0, b1 in bspans:
                    dx = max(b0 - a1, a0 - b1, 0.0)
                    d = math.hypot(dx, dy)
                    if d < best:
                        best = d
                        if best <= 0:
                            return 0.0
    return best


def _sub_spans(a, b, pad, rows=1):
    """Row-span ink `a` without what lies within `pad` units (and `rows` rows) of ink `b`."""
    if not a or not b:
        return a
    out = {}
    for r, spans in a.items():
        cut = sorted((b0 - pad, b1 + pad) for r2 in range(r - rows, r + rows + 1) for b0, b1 in b.get(r2, ()))
        if not cut:
            out[r] = list(spans)
            continue
        keep = []
        for s0, s1 in spans:
            x = s0
            for c0, c1 in cut:
                if c1 <= x or c0 >= s1:
                    continue
                if c0 > x:
                    keep.append((x, c0))
                x = max(x, c1)
                if x >= s1:
                    break
            if x < s1:
                keep.append((x, s1))
        if keep:
            out[r] = keep
    return out


def _without_guide_lines(contours, upm):
    """Leave out printed guide lines ('Guides' school fonts): three or more flat bars that start at the glyph's origin.
    They are paper, not ink: they run on under the next letter, so they would count as a touch everywhere."""
    def rule(c):
        xs, ys = [p[0] for p in c], [p[1] for p in c]
        return max(xs) - min(xs) > 0.1 * upm and max(ys) - min(ys) < 0.03 * upm and min(xs) <= 0.01 * upm
    lines = [bool(c) and rule(c) for c in contours]
    return [c for c, line in zip(contours, lines) if not line] if sum(lines) >= 3 else contours


class NeighborScan:
    """Tone mark vs. neighbouring letter clearance on one built font, default features (I-03, I-04, I-06, I-07).

    audit_font() uses scan() for the neighbor_collisions gate; build_poj.py uses scan(detail=True) and
    shift_needed() to derive the pair kerns that clear it. Both therefore measure the same ink the same way."""

    def __init__(self, data: bytes, ft: TTFont):
        self.order = ft.getGlyphOrder()
        self.gs = ft.getGlyphSet()
        self.gdef = {}
        if "GDEF" in ft and ft["GDEF"].table.GlyphClassDef:
            self.gdef = ft["GDEF"].table.GlyphClassDef.classDefs
        self.hb_font = hb.Font(hb.Face(data))
        self.upm = ft["head"].unitsPerEm
        self.rh = self.upm / 400.0
        self.touch, self.tight = NEIGHBOR_TOUCH * self.upm, NEIGHBOR_TIGHT * self.upm
        self._rows, self._top, self._native, self._ext, self._joined = {}, {}, {}, {}, {}
        self._conn = {}
        self._filler = {}

    def shape(self, text):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.hb_font, buf, {})
        out, x = [], 0
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            out.append((info.codepoint, info.cluster, x + pos.x_offset, pos.y_offset, pos.x_advance))
            x += pos.x_advance
        return out

    def is_mark(self, gid, adv):
        c = self.gdef.get(self.order[gid]) if gid < len(self.order) else None
        return c == 3 or (c is None and adv == 0)

    def ext(self, gid):
        if gid not in self._ext:
            e = self.hb_font.get_glyph_extents(gid)
            self._ext[gid] = None if (e is None or e.width == 0) else (
                e.x_bearing, e.y_bearing + e.height, e.x_bearing + e.width, e.y_bearing
            )
        return self._ext[gid]

    def rows(self, gid):
        if gid not in self._rows:
            pen = _FlattenPen(self.gs)
            try:
                self.gs[self.order[gid]].draw(pen)
            except Exception:
                pass
            self._rows[gid] = _row_spans(_without_guide_lines(pen.contours, self.upm), self.rh)
        return self._rows[gid]

    def placed(self, glyphs, min_y=None, min_x=None):
        """Merge the ink of shaped glyphs at their positions; keep only ink above min_y / right of min_x if given."""
        out = {}
        for gid, _cl, x, y, _adv in glyphs:
            dy = int(round(y / self.rh))
            for iy, spans in self.rows(gid).items():
                r = iy + dy
                if min_y is not None and (r + 0.5) * self.rh < min_y:
                    continue
                for s0, s1 in spans:
                    s0, s1 = s0 + x, s1 + x
                    if min_x is not None:
                        if s1 <= min_x:
                            continue
                        s0 = max(s0, min_x)
                    out.setdefault(r, []).append((s0, s1))
        return out

    def bbox(self, glyphs):
        """Union ink box (x0, y0, x1, y1) of shaped glyphs at their positions; None when they draw nothing."""
        box = None
        for gid, _cl, x, y, _adv in glyphs:
            e = self.ext(gid)
            if e is None:
                continue
            b = (min(e[0], e[2]) + x, min(e[1], e[3]) + y, max(e[0], e[2]) + x, max(e[1], e[3]) + y)
            box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
        return box

    def base_box(self, ch):
        """(ink top, ink right) of the bare base letter, dotless for i/j; None when the font cannot draw it."""
        if ch not in self._top:
            box = None
            for cand in ({"i": "\u0131", "j": "\u0237"}.get(ch, ch), ch):
                g = self.shape(cand)
                if g and g[0][0] != 0 and self.rows(g[0][0]):
                    r = self.rows(g[0][0])
                    box = ((max(r) + 1) * self.rh + g[0][3], max(s1 for sp in r.values() for _s0, s1 in sp) + g[0][2])
                    break
            self._top[ch] = box
        return self._top[ch]

    def is_filler(self, gid, adv):
        """A spacing glyph that draws nothing but full-width horizontal rules: the guide-line filler that a
        'Guides' school font puts after o͘ to carry its ruled lines under the dot. Never mark ink."""
        if gid not in self._filler:
            rows = self.rows(gid)
            tol = 0.01 * self.upm
            self._filler[gid] = bool(rows) and adv > 0 and all(
                len(sp) == 1 and sp[0][0] <= tol and sp[0][1] >= adv - tol for sp in rows.values())
        return self._filler[gid]

    def _upper(self, bases, top, right, origin_x, dot_right):
        """What base glyphs draw above the bare letter's top (with dot_right: also right of its right edge)."""
        slack = 0.015 * self.upm
        ink = {}
        for r, spans in self.placed(bases, min_y=top + slack).items():
            ink.setdefault(r, []).extend(spans)
        if dot_right:
            for r, spans in self.placed(bases, min_y=0.5 * top, min_x=origin_x + right + slack).items():
                ink.setdefault(r, []).extend(spans)
        return ink

    def connector(self, text, c0, tlen, target_nfd, toned):
        """Joining stroke of the base letter in a connected script -> (ink, glyph ids). It belongs to the
        letter, not to the tone mark. Found from the *untoned* letter in this same context: (a) zero-width
        glyphs that the untoned letter gets as well (Playwrite draws o -> t as a separate connector glyph),
        (b) what the untoned letter draws above its bare top (for U+0358: right of it) in context but not
        when it stands alone. Ink is at the toned cluster's position; empty in ordinary fonts."""
        key = (text, c0)
        if key in self._conn:
            return self._conn[key]
        out, gids = {}, frozenset()
        base = target_nfd[0]
        box = self.base_box(base)
        toned_bases = [x for x in toned if not self.is_mark(x[0], x[4])]
        g = self.shape(text[:c0] + base + text[c0 + tlen:]) if box and toned_bases else None
        if g and not any(x[0] == 0 for x in g) and any(x[1] != c0 for x in g):
            gids = frozenset(x[0] for x in g if x[1] == c0 and self.is_mark(x[0], x[4]))
            out = self.placed([x for x in toned if x[0] in gids and self.is_mark(x[0], x[4])])
            tg = [x for x in g if x[1] == c0 and not self.is_mark(x[0], x[4])]
            alone = [x for x in (self.shape(base) or []) if not self.is_mark(x[0], x[4])]
            if tg and alone and tuple(x[0] for x in tg) != tuple(x[0] for x in alone):
                top, right = box
                dot_right = "\u0358" in target_nfd
                o = min(x[2] for x in tg)
                up = self._upper(tg, top, right, o, dot_right)
                if up:
                    a0 = min(x[2] for x in alone)
                    own = self._upper([(x[0], x[1], x[2] - a0 + o, x[3], x[4]) for x in alone], top, right, o, dot_right)
                    up = _sub_spans(up, own, 0.006 * self.upm)  # the dot of i / j is the letter's own, not a join
                    dx = min(x[2] for x in toned_bases) - o
                    for r, sp in up.items():
                        out.setdefault(r, []).extend((s0 + dx, s1 + dx) for s0, s1 in sp)
        self._conn[key] = (out, gids)
        return self._conn[key]

    def mark_ink(self, tg, target_nfd, origin_x, conn=None, conn_gids=()):
        """Ink of the tone mark / o͘ dot inside the target cluster: the mark glyphs, plus whatever a precomposed
        or ligature glyph draws above the top (for U+0358: right) of its bare base letter. For a plain i this
        is its dot. `conn` / `conn_gids` (see connector) are the letter's joining stroke and are left out."""
        box = self.base_box(target_nfd[0])
        if box is None:
            return None
        top, right = box
        marks = [x for x in tg if self.is_mark(x[0], x[4]) and x[0] not in conn_gids]
        bases = [x for x in tg if not self.is_mark(x[0], x[4]) and not self.is_filler(x[0], x[4])]
        ink = self.placed(marks, min_y=0.5 * top)
        up = self._upper(bases, top, right, origin_x, "\u0358" in target_nfd)
        if conn:
            up = _sub_spans(up, conn, 0.006 * self.upm)
        for r, spans in up.items():
            ink.setdefault(r, []).extend(spans)
        return ink

    def _split(self, text, cut):
        g = self.shape(text)
        if not g or any(x[0] == 0 for x in g):
            return None, None
        first, second = [x for x in g if x[1] < cut], [x for x in g if x[1] >= cut]
        return (first, second) if first and second else (None, None)

    def native(self, neigh, side, nb_gids):
        """True when this neighbour, drawn with the same glyph(s) `nb_gids` as in the pair being judged, already
        touches the upper ink of a plain l or i beside it (script joins, swash capitals): the design overlaps
        tall neighbours by itself, so a mark hit there is advisory. A contextual form that the toned pair does
        not get (f.l before l, the fi ligature) proves nothing about the pair and is ignored."""
        key = (neigh, side, nb_gids)
        if key not in self._native:
            hit = False
            xh = self.base_box("i")
            if xh is not None:
                for ref in ("l", "i"):
                    first, second = self._split(neigh + ref if side == "L" else ref + neigh, len(neigh) if side == "L" else len(ref))
                    if first is None:
                        continue
                    ref_g, nb_g = (second, first) if side == "L" else (first, second)
                    if tuple(x[0] for x in nb_g) != nb_gids:
                        continue
                    upper = self.placed(ref_g, min_y=xh[0] + 0.015 * self.upm)
                    if upper and _span_gap(upper, self.placed(nb_g), self.rh, self.touch) < self.touch:
                        hit = True
                        break
            self._native[key] = hit
        return self._native[key]

    def joined(self, neigh, base, side):
        """True when the neighbour and the untoned base letter already touch at or below the x-height
        (connected scripts, overlapping serifs): kerning that pair apart would open the join."""
        key = (neigh, base, side)
        if key not in self._joined:
            first, second = self._split(neigh + base if side == "L" else base + neigh, len(neigh) if side == "L" else len(base))
            xh = self.base_box("i") or self.base_box("x")
            hit = False
            if first and xh is not None:
                low = lambda ink: {r: sp for r, sp in ink.items() if (r + 0.5) * self.rh <= xh[0]}
                lim = 0.004 * self.upm
                hit = _span_gap(low(self.placed(first)), low(self.placed(second)), self.rh, lim) < lim
            self._joined[key] = hit
        return self._joined[key]

    def measure(self, text, c0, tlen, target_nfd, limit=None):
        """Shape `text` whose characters [c0, c0+tlen) are the toned cluster -> None when the pair cannot be
        told apart or is further apart than `limit`, else {gap, tg, ng, mark, nb, joined}; `joined` is True
        when the letter's joining stroke reaches the neighbour (a connected script: never kern that open)."""
        limit = self.tight if limit is None else limit
        g = self.shape(text)
        if not g or any(x[0] == 0 for x in g):
            return None
        tg = [x for x in g if c0 <= x[1] < c0 + tlen]
        ng = [x for x in g if not (c0 <= x[1] < c0 + tlen)]
        if not tg or not ng:
            return None  # ligated across the pair; nothing to tell apart
        res = {"gap": limit, "tg": tg, "ng": ng, "mark": None, "nb": None, "joined": False}
        tb, nbx = self.bbox(tg), self.bbox(ng)
        if tb is None or nbx is None or max(nbx[0] - tb[2], tb[0] - nbx[2], nbx[1] - tb[3], tb[1] - nbx[3]) >= limit:
            return res  # the two clusters' boxes are already further apart than the limit
        conn, conn_gids = self.connector(text, c0, tlen, target_nfd, tg)
        mark = self.mark_ink(tg, target_nfd, min(x[2] for x in tg), conn, conn_gids)
        if not mark:
            return res
        nb = self.placed(ng)
        lim = 0.004 * self.upm
        res.update(gap=_span_gap(mark, nb, self.rh, limit), mark=mark, nb=nb,
                   joined=bool(conn) and _span_gap(conn, nb, self.rh, lim) < lim)
        return res

    def pairs(self):
        """Every written pair -> (text, side, neigh, target NFC, target NFD); side is where the neighbour stands."""
        for targets, upper in ((LOWER_T, False), (UPPER_T, True)):
            for t in targets:
                tn = ud.normalize("NFD", t)
                if not any(ord(c) in TOP_MARKS or c == "\u0358" for c in tn):
                    continue
                tc = ud.normalize("NFC", t)
                lefts, rights = neighbor_contexts(tn, upper)
                for n in lefts:
                    yield n + tc, "L", n, tc, tn
                for n in rights:
                    yield tc + n, "R", n, tc, tn
        for n, tc in NB_PLAIN_PAIRS:
            yield n + tc, "L", n, tc, tc

    def scan(self, detail=False):
        """-> (pairs checked, {text: (gap, kind)}); kind is 'touch', 'tight' or 'native-overlap'.
        With detail=True the values are dicts that also carry the shaped clusters and both inks."""
        hits, checked = {}, 0
        for text, side, neigh, tc, tn in self.pairs():
            m = self.measure(text, len(neigh) if side == "L" else 0, len(tc), tn)
            if m is None:
                continue
            checked += 1
            d = m["gap"]
            if d >= self.tight:
                continue
            if d < self.touch:
                kind = "native-overlap" if self.native(neigh, side, tuple(x[0] for x in m["ng"])) else "touch"
            else:
                kind = "tight"
            if detail:
                m.update(gap=int(round(d)), kind=kind, side=side, neigh=neigh, target=tc, target_nfd=tn)
                hits[text] = m
            else:
                hits[text] = (int(round(d)), kind)
        return checked, hits

    def shift_needed(self, hit, clear, cap):
        """Smallest extra advance (font units, whole) between the two clusters that leaves `clear` units between
        the mark and the neighbour; None when even `cap` is not enough."""
        mark, nb = hit["mark"], hit["nb"]
        sign = 1.0 if hit["side"] == "R" else -1.0  # the right-hand cluster moves right

        def ok(dx):
            moved = {r: [(a + sign * dx, b + sign * dx) for a, b in sp] for r, sp in nb.items()}
            return _span_gap(mark, moved, self.rh, clear) >= clear

        step = max(1.0, self.upm * 0.005)
        dx = step
        while dx <= cap and not ok(dx):
            dx += step
        if dx > cap:
            return None
        lo, hi = dx - step, dx
        while hi - lo > 1.0:
            mid = (lo + hi) / 2.0
            if ok(mid):
                hi = mid
            else:
                lo = mid
        return int(math.ceil(hi))


def audit_font(path: Path, original: Path = None, deep_prefixes: bool = False):
    from mark_place import unwritten  # here, because mark_place.py imports this module

    data = Path(path).read_bytes()
    ft = TTFont(str(path), lazy=True)
    cmap = ft.getBestCmap() or {}
    order = ft.getGlyphOrder()
    gdef_cls = {}
    if "GDEF" in ft and ft["GDEF"].table.GlyphClassDef:
        gdef_cls = ft["GDEF"].table.GlyphClassDef.classDefs

    hb_face = hb.Face(data)
    hb_font = hb.Font(hb_face)
    feats = [None] + user_gsub_features(ft)
    mono_cell = detect_monospace_cell(hb_font)

    def shape(text, feat=None):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(hb_font, buf, {feat: True} if feat else {})
        out, x = [], 0
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            out.append((info.codepoint, info.cluster, x + pos.x_offset, pos.y_offset, pos.x_advance))
            x += pos.x_advance
        return out

    ext_cache = {}

    def ext(gid):
        if gid not in ext_cache:
            e = hb_font.get_glyph_extents(gid)
            ext_cache[gid] = None if (e is None or e.width == 0) else (
                e.x_bearing, e.y_bearing + e.height, e.x_bearing + e.width, e.y_bearing
            )
        return ext_cache[gid]

    def is_mark(gid, adv):
        c = gdef_cls.get(order[gid]) if gid < len(order) else None
        return c == 3 or (c is None and adv == 0)

    gs = ft.getGlyphSet()
    dot_cache = {}

    def has_tittle(gid):
        if gid not in dot_cache:
            pen = DecomposingRecordingPen(gs)
            gs[order[gid]].draw(pen)
            contours, cur = [], []
            for op, args in pen.value:
                cur.append((op, args))
                if op in ("closePath", "endPath"):
                    contours.append(cur)
                    cur = []
            if cur:
                contours.append(cur)
            boxes = []
            for c in contours:
                bp = BoundsPen(gs)
                for op, args in c:
                    getattr(bp, op)(*args)
                if bp.bounds:
                    boxes.append(bp.bounds)
            if len(boxes) >= 2:
                stem = max(boxes, key=lambda b: b[3] - b[1])
                dot_cache[gid] = any(
                    b is not stem
                    and b[1] > stem[3] - 1
                    and min(b[2], stem[2]) - max(b[0], stem[0]) > 0
                    for b in boxes
                )
            else:
                dot_cache[gid] = False
        return dot_cache[gid]

    # 1. cmap missing codepoints (I-01)
    missing_cps = [f"U+{cp:04X}" for cp in MANDATORY_CPS if cp not in cmap]

    # 2. Normalization equivalence across NFC, NFD, dot-first, tone-first (I-09)
    norm_checks = [
        "kō͘ hōaⁿ", "im-sò͘", "chó͘-sian", "kō͘", "hăn-tó͘-luh",
        "Ó͘", "Ō͘", "Ŏ͘", "O̍͘", "ó͘", "ò͘", "ô͘", "ō͘", "ŏ͘", "o̍͘",
        "Khak-si̍t", "si̍t", "ĭ", "Ĭ", "i̋", "I̋", "M̄", "ḿ", "Ḿ",
        "ǹ", "Ǹ", "iû-mn̂g", "n̄g", "kó̤", "kŏ̤", "o̤̍", "Ŏ̤", "O̤̍", "ṳ̂iⁿ", "Ṳ̍",
        "Pha̍k-fa-sṳ", "fů", "sṳ̊", "Ṳ̊", "sṳ̍t", "fi̍t", "fi̊", "ẙ", "y̍", "Y̊",
        "ṳ́", "ṳ̀", "ṳ̄", "ṳ̆", "Ṳ́", "Ṳ̀", "Ṳ̂", "Ṳ̄", "Ṳ̆",
    ]
    norm_failures = {}
    norm_warnings = {}
    for s in norm_checks:
        nfd = ud.normalize("NFD", s)
        forms = {"NFC": ud.normalize("NFC", s), "NFD": nfd}
        dot_first = re.sub("([\u0300-\u030d])\u0358", "\u0358\\1", nfd)
        if dot_first != nfd:
            forms["dot-first"] = dot_first
        tone_first_pre = re.sub(
            "([ouOU])\u0324([\u0300-\u030d])",
            lambda m: ud.normalize("NFC", m.group(1) + m.group(2)) + "\u0324",
            nfd,
        )
        if tone_first_pre != nfd:
            forms["tone-first"] = tone_first_pre
        tone_first_nfd = re.sub("([ouOU])\u0324([\u0300-\u030d])", "\\1\\2\u0324", nfd)
        if tone_first_nfd != nfd and tone_first_nfd != tone_first_pre:
            forms["tone-first-nfd"] = tone_first_nfd
        ref_adv = None
        ref_glyphs = None
        for fname, val in forms.items():
            sh = shape(val)
            adv = sum(g[4] for g in sh)
            if any(g[0] == 0 for g in sh):
                norm_failures.setdefault(s, {})[fname] = "missing glyph"
                continue
            if ref_adv is None:
                ref_adv = adv
                ref_glyphs = [(g[0], g[2], g[3], g[4]) for g in sh]
            elif adv != ref_adv:
                norm_failures.setdefault(s, {})[fname] = f"advance {adv} != NFC {ref_adv}"
            elif [(g[0], g[2], g[3], g[4]) for g in sh] != ref_glyphs:
                norm_warnings.setdefault(s, {})[fname] = "glyph/offset differs (same advance)"

    # 3. Double hyphen check `--` (I-10)
    h1 = shape("-")
    h1_gid = h1[0][0] if h1 else 0
    dh_seq = shape("--")
    dh_word = shape("o̍h--o͘h")
    double_hyphen_ok = (
        h1_gid != 0
        and len(dh_seq) == 2
        and all(g[0] == h1_gid for g in dh_seq)
        and sum(1 for g in dh_word if g[0] == h1_gid) >= 2
    )
    if h1_gid != 0 and not double_hyphen_ok:
        # two hyphens drawn in another way (closer together, one glyph for both, a second form): right if two strokes with white between them remain
        def strokes(glyphs):
            """Sideways extent of every separate piece of ink."""
            pieces = []
            for g in glyphs:
                pen = _FlattenPen(gs)
                gs[order[g[0]]].draw(pen)
                pieces += [(min(p[0] for p in c) + g[2], max(p[0] for p in c) + g[2]) for c in pen.contours]
            merged = []
            for a, b in sorted(pieces):
                if merged and a <= merged[-1][1] + 0.01 * ft["head"].unitsPerEm:
                    merged[-1][1] = max(merged[-1][1], b)
                else:
                    merged.append([a, b])
            return merged

        word = "o\u030dh--o\u0358h"
        start = word.index("-")
        one = strokes(h1)
        double_hyphen_ok = all(
            not any(g[0] == 0 for g in run) and len(strokes(run)) == 2 * len(one) > 0
            and all(b - a > 0.5 * (one[0][1] - one[0][0]) for a, b in strokes(run)[::max(1, len(one))])
            for run in (dh_seq, [g for g in shape(word) if start <= g[1] < start + 2])
        )

    # 4. Monospace cell-width check (I-11)
    mono_mismatches = {}
    if mono_cell:
        for ch in [
            "o͘", "O͘", "ó͘", "ò͘", "ô͘", "ō͘", "ŏ͘", "ő͘", "o̍͘", "Ó͘", "Ò͘", "Ô͘", "Ō͘", "Ŏ͘", "Ő͘", "O̍͘",
            "a̍", "e̍", "i̍", "o̍", "u̍", "m̍", "n̍", "y̍", "A̍", "E̍", "I̍", "O̍", "U̍", "M̍", "N̍", "Y̍",
            "i̋", "I̋", "ı", "ȷ", "ⁿ", "ᴺ", "o̤", "O̤",
            "ṳ", "Ṳ", "ṳ̊", "Ṳ̊", "ṳ̍", "Ṳ̍", "å", "ů", "i̊", "e̊", "ẙ",
        ]:
            sh = shape(ch)
            if unwritten(ch) or any(g[0] == 0 for g in sh):
                continue
            w = sum(g[4] for g in sh)
            if w != mono_cell:
                mono_mismatches[ch] = w

    # 5. Table integrity checks: hmtx.lsb == glyf.xMin (I-09), vmtx coverage (I-11), original feature retention (I-10)
    lsb_mismatches = []
    lsb_mismatches_other = []
    if "glyf" in ft:
        ft_full = TTFont(str(path))
        glyf = ft_full["glyf"]
        hmtx = ft_full["hmtx"]
        mandatory_gns = {cmap[cp] for cp in MANDATORY_CPS if cp in cmap}
        orig_gns = None
        if original and original.is_file():
            try:
                orig_gns = set(TTFont(str(original), lazy=True).getGlyphOrder())
            except Exception:
                orig_gns = None
            if orig_gns is not None and len(orig_gns & set(order)) < 0.5 * len(orig_gns):
                orig_gns = None  # glyph names were not preserved (e.g. CID -> glyf); cannot tell new glyphs apart
        for gn in order:
            gl = glyf[gn]
            if gl.numberOfContours == 0:
                continue
            try:
                gl.recalcBounds(glyf)
                bad = hmtx[gn][1] != gl.xMin
            except Exception:
                continue
            if not bad:
                continue
            # Hard: POJ-named glyphs and every glyph that is new relative to --original (added by the build).
            # Advisory: other stale upstream glyphs (lsb_mismatches_other) -- they still overprint in renderers
            # that trust hmtx, so fix them when practical, but they are not POJ build defects.
            if (
                (orig_gns is not None and gn not in orig_gns)
                or gn in mandatory_gns
                or "_uni03" in gn
                or gn.startswith(("o_", "O_", "a_", "e_", "i_", "u_", "m_", "n_", "y_", "M_", "N_", "Y_", "I_", "A_", "E_", "U_", "uni03", "uni1E", "uni207F", "uni1D3A", "dotless", "u0324", "U0324"))
                or ".poj" in gn
            ):
                lsb_mismatches.append([gn, hmtx[gn][1], gl.xMin])
            else:
                lsb_mismatches_other.append([gn, hmtx[gn][1], gl.xMin])
        ft_full.close()

    vmtx_missing = []
    if "vmtx" in ft:
        try:
            vmetrics = ft["vmtx"].metrics
            vmtx_missing = [gn for gn in order if gn not in vmetrics]
        except Exception as exc:
            vmtx_missing = [f"vmtx_decompile_error: {exc}"]

    lost_features = []
    original_differs = None
    if original and original.is_file():
        orig_ft = TTFont(str(original), lazy=True)
        orig_gsub = all_gsub_features(orig_ft)
        orig_gpos = all_gpos_features(orig_ft)
        cand_gsub = all_gsub_features(ft)
        cand_gpos = all_gpos_features(ft)
        lost = {f"GSUB:{t}" for t in (orig_gsub - cand_gsub)} | {f"GPOS:{t}" for t in (orig_gpos - cand_gpos)}
        for tag in ("GSUB", "GPOS"):  # still listed somewhere, but no longer reached by Latin text
            lost |= {f"{tag}:{t}" for t in (_latin_text_features(orig_ft, tag) - _latin_text_features(ft, tag))}
        lost_features = sorted(lost)
        # Another version of the font (its number, or glyphs that this font never had: a build adds glyphs and removes none) has other features of its own
        revision = [round(f["head"].fontRevision, 3) for f in (ft, orig_ft)]
        names = set(orig_ft.getGlyphOrder())
        gone = len(names - set(order))
        renamed = gone > 0.5 * len(names)  # glyph names were not kept: nothing to learn from them
        if revision[0] != revision[1] or (lost and gone and not renamed):
            original_differs = {"font": f"{revision[0]:.3f}", "original": f"{revision[1]:.3f}", "glyphs_only_in_original": 0 if renamed else gone, "features_not_compared": len(lost)}
            lost_features = []
        orig_ft.close()

    # 6. Context x feature sweep (I-05, I-07, I-10)
    upm = ft["head"].unitsPerEm
    cell = upm / 150.0
    ink_cache = {}

    def ink(gid):
        if gid not in ink_cache:
            pen = _FlattenPen(gs)
            try:
                gs[order[gid]].draw(pen)
            except Exception:
                pass
            adv = hb_font.get_glyph_h_advance(gid)
            box = lambda c: (min(p[1] for p in c), max(p[1] for p in c), max(p[0] for p in c) - min(p[0] for p in c))
            rules = [c for c in pen.contours if adv > 0 and box(c)[1] - box(c)[0] < 0.03 * upm and box(c)[2] >= 0.9 * adv]
            if not any(abs(box(c)[0]) < 0.03 * upm for c in rules):
                rules = []  # writing lines of a ruled school hand always include the base line
            ink_cache[gid] = _raster_cells([c for c in pen.contours if c not in rules], cell)
        return ink_cache[gid]

    def truly_inside(bgid, bx, by, mgid, mx, my, key=None):
        """Confirm a bbox 'inside' hit on real ink: the mark touches the base ink (1-cell clearance),
        or base ink encloses the mark on >= 3 of 4 sides (e.g. a ring dropped between the stems of U).
        Script/swash bases whose bbox merely spans a clear mark are not flagged."""
        sbx, sby, smx, smy = (int(round(v / cell)) for v in (bx, by, mx, my))
        base = {(i + sbx, j + sby) for i, j in ink(bgid)}
        mark = {(i + smx, j + smy) for i, j in ink(mgid)}
        if not base or not mark:
            return True
        mxs = [i for i, _ in mark]
        mys = [j for _, j in mark]
        x0, x1, y0, y1 = min(mxs), max(mxs), min(mys), max(mys)
        row = [i for i, j in base if y0 <= j <= y1]
        col = [j for i, j in base if x0 <= i <= x1]
        sides = (any(i < x0 for i in row) + any(i > x1 for i in row)
                 + any(j < y0 for j in col) + any(j > y1 for j in col))
        near = [(a, b) for a, b in base if x0 - 12 <= a <= x1 + 12 and y0 - 12 <= b <= y1 + 12]
        gap = min((max(abs(i - a), abs(j - b)) for i, j in mark for a, b in near), default=99)
        if _INSIDE_DEBUG is not None:
            _INSIDE_DEBUG.append((key, sides, gap))
        return gap <= INSIDE_TOUCH_CELLS or sides >= INSIDE_MIN_SIDES

    pref_l = ([""] + list(POJ) + [a + b for a in POJ for b in POJ]) if deep_prefixes else PREFIX_L
    flags = {}
    advisory = {}

    def flag(feat, text, cluster, reason):
        if unwritten(cluster):
            advisory.setdefault((feat or "default", cluster, "unwritten: " + reason), text)
            return
        flags.setdefault((feat or "default", cluster, reason), text)

    for feat in feats:
        # Check whether bare ASCII letters in this feature are non-alphabetic dingbats/arrows
        bare_a = shape("a", feat)
        if feat and bare_a and bare_a[0][0] != 0 and bare_a == shape("e", feat):
            continue
        for targets, prefixes in ((LOWER_T, pref_l), (UPPER_T, PREFIX_U)):
            for t in targets:
                tn = ud.normalize("NFD", t)
                forms = [t, tn]
                df = re.sub("([\u0300-\u030d])\u0358", "\u0358\\1", tn)
                if df != tn:
                    forms.append(df)
                tf = re.sub(
                    "([ouOU])\u0324([\u0300-\u030d])",
                    lambda m: ud.normalize("NFC", m.group(1) + m.group(2)) + "\u0324",
                    tn,
                )
                if tf != tn and tf not in forms:
                    forms.append(tf)
                for p in prefixes:
                    for frm in forms:
                        text = p + frm + "h"
                        g = shape(text, feat)
                        if any(x[0] == 0 for x in g):
                            flag(feat, text, t, "notdef")
                            continue
                        base = None
                        for gid, cl, x, y, adv in g:
                            e = ext(gid)
                            if order[gid].startswith(JOINING):
                                continue  # neither the letter nor a mark
                            if not is_mark(gid, adv):
                                base = (gid, x, y, e)
                                continue
                            if e is None or base is None or base[3] is None:
                                continue
                            bx0, by0, bx1, by1 = base[3][0] + base[1], base[3][1] + base[2], base[3][2] + base[1], base[3][3] + base[2]
                            mx0, my0, mx1, my1 = e[0] + x, e[1] + y, e[2] + x, e[3] + y
                            bw, bh = max(bx1 - bx0, 1), max(by1 - by0, 1)
                            mh = max(my1 - my0, 1)
                            mc = (mx0 + mx1) / 2
                            if mc < bx0 - 0.35 * bw or mc > bx1 + 0.45 * bw or my0 > by1 + 0.9 * bh or my1 < by0 - 0.9 * bh:
                                flag(feat, text, t, "far")
                            ov = min(my1, by1) - max(my0, by0)
                            hov = min(mx1, bx1) - max(mx0, bx0)
                            if (ov > 0.6 * mh and hov > 0.5 * max(mx1 - mx0, 1) and my1 > by0 + 1
                                    and (feat or "default", t, "inside") not in flags
                                    and (feat or "default", t, "unwritten: inside") not in advisory):
                                if truly_inside(base[0], base[1], base[2], gid, x, y, (feat or "default", text)):
                                    flag(feat, text, t, "inside")
                                else:
                                    # bbox says inside but the ink is clear and not enclosed (typically a swash
                                    # or script loop widening the bbox): advisory only -- review visually, since
                                    # a crowded-but-clear mark can still be a placement defect
                                    advisory.setdefault((feat or "default", t, "inside-clear"), text)
                        if tn[0] == "i" and len(tn) > 1 and ord(tn[1]) in TOP_MARKS:
                            bare = shape(p + "i", feat)
                            bare_dli = shape(p + "\u0131", feat)
                            gi = bare[-1][0] if bare else None
                            gdli = bare_dli[-1][0] if bare_dli else None
                            # Detect prefix+i ligature swallowing (e.g. f+i -> f_i before tone mark)
                            if p and len(bare) < len(shape(p, feat)) + 1 and gi is not None:
                                for idx_g, item in enumerate(g[:-1]):
                                    if item[0] == gi and is_mark(g[idx_g + 1][0], g[idx_g + 1][4]):
                                        flag(feat, text, t, "tittle")
                                        break
                            elif gi is not None and gi != gdli:
                                target_cl = len(p)
                                for idx_g, item in enumerate(g[:-1]):
                                    if item[0] == gi and item[1] == target_cl and is_mark(g[idx_g + 1][0], g[idx_g + 1][4]) and has_tittle(gi):
                                        flag(feat, text, t, "tittle")
                                        break

    # 7. Tone mark vs. neighbouring letter clearance (I-03, I-04, I-06, I-07), default features
    nb_scan = NeighborScan(data, ft)
    nb_touch, nb_tight = nb_scan.touch, nb_scan.tight
    neighbor_pairs, neighbor_hits = nb_scan.scan()

    neighbor_collisions = sorted(([t, d] for t, (d, k) in neighbor_hits.items() if k == "touch"), key=lambda x: (x[1], x[0]))
    neighbor_advisory = sorted(([t, d, k] for t, (d, k) in neighbor_hits.items() if k != "touch"), key=lambda x: (x[1], x[0]))

    ft.close()
    sweep_flags = [[f, txt, r] for (f, _, r), txt in sorted(flags.items())]
    sweep_advisory = [[f, txt, r] for (f, c, r), txt in sorted(advisory.items()) if (f, c, "inside") not in flags]
    return {
        "font": path.name,
        "path": str(path.resolve()),
        "monospace_cell": mono_cell,
        "features": [f for f in feats if f],
        "missing_codepoints": missing_cps,
        "normalization_failures": norm_failures,
        "normalization_warnings": norm_warnings,
        "double_hyphen_preserved": double_hyphen_ok,
        "monospace_mismatches": mono_mismatches,
        "lsb_mismatches": lsb_mismatches,
        "lsb_mismatches_other_count": len(lsb_mismatches_other),
        "lsb_mismatches_other_sample": lsb_mismatches_other[:10],
        "vmtx_missing_count": len(vmtx_missing),
        "vmtx_missing_sample": vmtx_missing[:10],
        "lost_original_features": lost_features,
        "original_differs": original_differs,
        "context_sweep_flags": sweep_flags,
        "context_sweep_advisory": sweep_advisory,
        "neighbor_pairs_checked": neighbor_pairs,
        "neighbor_touch_units": round(nb_touch, 1),
        "neighbor_tight_units": round(nb_tight, 1),
        "neighbor_collisions": neighbor_collisions,
        "neighbor_advisory": neighbor_advisory,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fonts", nargs="+", type=Path)
    parser.add_argument("--original", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--deep", action="store_true", help="Exhaustive 2-letter POJ prefix sweep")
    args = parser.parse_args()
    if args.original and not args.original.is_file():
        parser.error(f"--original is not a file: {args.original}")
    results = {}
    flagged = 0
    for fp in args.fonts:
        res = audit_font(fp, original=args.original, deep_prefixes=args.deep)
        results[fp.stem] = res
        has_issue = bool(
            res["missing_codepoints"]
            or res["normalization_failures"]
            or not res["double_hyphen_preserved"]
            or res["monospace_mismatches"]
            or res["lsb_mismatches"]
            or res["vmtx_missing_count"]
            or res["lost_original_features"]
            or res["context_sweep_flags"]
            or res["neighbor_collisions"]
        )
        if has_issue:
            flagged += 1
    out_json = json.dumps(results, ensure_ascii=False, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(out_json, encoding="utf-8")
    else:
        print(out_json)
    print(f"{flagged}/{len(results)} faces flagged", file=sys.stderr)


if __name__ == "__main__":
    main()
