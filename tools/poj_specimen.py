"""Render comprehensive test strings (All Letters & Full Sentences across NFC & NFD)
with HarfBuzz positions + fontTools outlines to PNG.
"""
import sys, unicodedata as ud
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.pens.basePen import BasePen
from PIL import Image, ImageChops, ImageDraw, ImageFilter

SAMPLES = [
    ("Vowels and dotted o", "a e i o u | o͘ ó͘ ò͘ ô͘ ō͘ ŏ͘ ő͘ o̍͘ | O͘ Ó͘ Ò͘ Ô͘ Ō͘ Ŏ͘ Ő͘ O̍͘"),
    ("Tone 8", "a̍ e̍ i̍ o̍ u̍ m̍ n̍g | A̍ E̍ I̍ O̍ U̍ M̍ N̍g"),
    ("Nasals and tone 9", "ḿ m̀ m̂ m̄ ǹ n̂ n̄ | iⁿ sⁿ o͘ⁿ i̋ I̋"),
    ("Connected text", "Lán hăn-tó͘-luh hōaⁿ ho͘ tiâu, iû-mn̂g chhui--loeh, kóaⁿ-kín tâng-chê lâi o̍h--o͘h!"),
    ("Connected text", "Ŏ͘! Goân-lâi Pe̍h-ōe-jī sī lán sè-kan thâu 1 khoán Tâi-gí chèng-siá-hoat. SIAᴺ-IM, Khak-si̍t!"),
]

class Poly(BasePen):
    def __init__(s, gs, tf):
        super().__init__(gs)
        s.tf = tf
        s.polys = []
        s.cur = []

    def _moveTo(s, p):
        s.cur = [s.tf(p)]

    def _lineTo(s, p):
        s.cur.append(s.tf(p))

    def _curveToOne(s, a, b, c):
        p0 = s.cur[-1]
        a, b, c = s.tf(a), s.tf(b), s.tf(c)
        for i in range(1, 9):
            t = i / 8
            u = 1 - t
            s.cur.append(tuple(u**3*p0[k] + 3*u*u*t*a[k] + 3*u*t*t*b[k] + t**3*c[k] for k in (0, 1)))

    def _qCurveToOne(s, a, b):
        p0 = s.cur[-1]
        a, b = s.tf(a), s.tf(b)
        for i in range(1, 7):
            t = i / 6
            u = 1 - t
            s.cur.append(tuple(u*u*p0[k] + 2*u*t*a[k] + t*t*b[k] for k in (0, 1)))

    def _closePath(s):
        s.polys.append(s.cur)
        s.cur = []

    _endPath = _closePath

def draw_layers(img, layers, make_pen):
    """Outline of all colour layers together (COLR v0): the plain glyph may hold only a part, as M in Coral Pixels."""
    mask = Image.new('L', img.size, 0)
    for glyph in layers:
        pen = make_pen()
        glyph.draw(pen)
        shape = Image.new('L', img.size, 0)
        for poly in pen.polys:
            if len(poly) > 2:
                one = Image.new('L', img.size, 0)
                ImageDraw.Draw(one).polygon(poly, fill=255)
                shape = ImageChops.difference(shape, one)
        mask = ImageChops.lighter(mask, shape)
    edge = ImageChops.subtract(mask, mask.filter(ImageFilter.MinFilter(3)))
    img.paste(0, (0, 0), edge)

def render(path, out, label):
    tt = TTFont(path, fontNumber=0)
    gs = tt.getGlyphSet()
    order = tt.getGlyphOrder()
    colr = tt['COLR'].ColorLayers if 'COLR' in tt and tt['COLR'].version == 0 else {}
    upm = tt['head'].unitsPerEm
    sc = 64 / upm
    font = hb.Font(hb.Face(hb.Blob.from_file_path(path)))

    rows = []
    heights = []
    max_ink_x = 0
    for _, text in SAMPLES:
        if ord('|') not in tt.getBestCmap():
            text = text.replace('|', ' ')   # only a divider between groups; Qahiri has no such glyph
        for form in ('NFC', 'NFD'):
            buf = hb.Buffer()
            buf.add_str(ud.normalize(form, text))
            buf.guess_segment_properties()
            hb.shape(font, buf)
            glyphs = []
            advance = 0
            up = down = 0
            for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
                x = advance + pos.x_offset
                bounds = font.get_glyph_extents(info.codepoint)
                if bounds:
                    max_ink_x = max(max_ink_x, x + bounds.x_bearing + bounds.width)
                    up = max(up, (pos.y_offset + bounds.y_bearing) * sc)
                    down = max(down, -(pos.y_offset + bounds.y_bearing + bounds.height) * sc)
                glyphs.append((info.codepoint, x, pos.y_offset))
                advance += pos.x_advance
            rows.append(glyphs)
            heights.append((up, down))

    # The usual spacing, and more of it only for fonts so tall or deep that two lines would touch
    up, down = (max(h[k] for h in heights) for k in (0, 1))
    first = 92 if up <= 70 else round(up) + 28
    line_height = 88 if all(max(a[1], b[1]) + max(a[0], b[0]) <= 88 for a, b in zip(heights[::2], heights[1::2])) else round(up + down) + 8
    left, group_height = 76, first + line_height + (26 if down <= 26 else round(down) + 8)
    width = left + round(max_ink_x * sc) + 32
    img = Image.new('L', (width, 44 + len(SAMPLES) * group_height), 255)
    d = ImageDraw.Draw(img)
    d.text((14, 12), f"{label} - POJ outline specimen", fill=0, font_size=18)

    for group, (title, _) in enumerate(SAMPLES):
        top = 44 + group * group_height
        d.line((14, top, width - 14, top), fill=200)
        d.text((14, top + 6), title, fill=0, font_size=16)
        for row, form in enumerate(('NFC', 'NFD')):
            base = top + first + row * line_height
            d.text((14, base - 14), form, fill=0, font_size=14)

            for gid, x, y in rows[group * 2 + row]:
                gx, gy = left + x * sc, y * sc
                make_pen = lambda: Poly(gs, lambda q: (gx + q[0] * sc, base - gy - q[1] * sc))
                if order[gid] in colr:
                    draw_layers(img, [gs[layer.name] for layer in colr[order[gid]]], make_pen)
                    continue
                pen = make_pen()
                gs[order[gid]].draw(pen)
                for poly in pen.polys:
                    if len(poly) > 2:
                        d.polygon(poly, outline=0)
                if gid == 0:
                    d.rectangle([gx, base - 26, gx + 16, base], outline=0)

    img.save(out)

if __name__ == '__main__':
    for path in sys.argv[2:]:
        name = path.split('/')[-1].rsplit('.', 1)[0]
        render(path, f"{sys.argv[1]}/{name}.png", name)
