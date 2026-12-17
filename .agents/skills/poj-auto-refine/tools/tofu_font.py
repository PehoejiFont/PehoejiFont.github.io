#!/usr/bin/env python3
"""Generate a minimal embedded TrueType tofu-trap fallback font (PojTofuTrap).

Used in HTML specimen demos right behind the audited @font-face so any missing glyph
renders as an unmistakable crossed tofu box instead of silently borrowing from OS fonts.
"""
import base64
import io

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen


def build_tofu_trap_data_uri() -> str:
    upm = 1000
    fb = FontBuilder(upm, isTTF=True)
    fb.setupGlyphOrder([".notdef", "space", "tofu"])

    skip_cps = set(range(0x007F, 0x00A0)) | {0x00AD} | set(range(0x2028, 0x202F)) | set(range(0x2060, 0x2070))
    cmap = {0x0020: "space", 0x00A0: "space"}
    for lo, hi in [(0x0021, 0x036F), (0x1D00, 0x1EFF), (0x2010, 0x209F)]:
        for cp in range(lo, hi + 1):
            if cp not in skip_cps:
                cmap[cp] = "tofu"
    fb.setupCharacterMap(cmap)

    def draw_tofu(pen, width=620):
        # Outer box CW (filled)
        x0, y0, x1, y1 = 60, 0, width - 60, 720
        pen.moveTo((x0, y0)); pen.lineTo((x0, y1)); pen.lineTo((x1, y1)); pen.lineTo((x1, y0)); pen.closePath()
        # Inner cutout CCW (hole)
        t = 48
        pen.moveTo((x0 + t, y0 + t)); pen.lineTo((x1 - t, y0 + t)); pen.lineTo((x1 - t, y1 - t)); pen.lineTo((x0 + t, y1 - t)); pen.closePath()
        # Diagonal X bars CW (filled inside cutout)
        d = 28
        pen.moveTo((x0 + t, y0 + t + d)); pen.lineTo((x1 - t - d, y1 - t)); pen.lineTo((x1 - t, y1 - t - d)); pen.lineTo((x0 + t + d, y0 + t)); pen.closePath()
        pen.moveTo((x0 + t + d, y1 - t)); pen.lineTo((x1 - t, y0 + t + d)); pen.lineTo((x1 - t - d, y0 + t)); pen.lineTo((x0 + t, y1 - t - d)); pen.closePath()

    glyf_map = {}
    for gname, w in ((".notdef", 600), ("tofu", 620)):
        p = TTGlyphPen(None)
        draw_tofu(p, w)
        glyf_map[gname] = p.glyph()
    empty = TTGlyphPen(None)
    glyf_map["space"] = empty.glyph()
    fb.setupGlyf(glyf_map)
    fb.setupHorizontalMetrics({".notdef": (600, 60), "space": (300, 0), "tofu": (620, 60)})
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable({"familyName": "PojTofuTrap", "styleName": "Regular"})
    fb.setupOS2(sTypoAscender=800, sTypoDescender=-200, usWinAscent=800, usWinDescent=200, fsSelection=0x40)
    fb.setupPost()
    fb.setupMaxp()

    buf = io.BytesIO()
    fb.font.save(buf)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:font/ttf;base64,{b64}"


if __name__ == "__main__":
    uri = build_tofu_trap_data_uri()
    print("PojTofuTrap URI bytes:", len(uri))
