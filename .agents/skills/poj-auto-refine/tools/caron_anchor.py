#!/usr/bin/env python3
"""A caron (tone 6) that has no anchor on a letter: it stands beside the letter, although the other marks stand on it.

apply(f) -> [(text, mark whose place it takes, letter glyph, caron glyph)]
Fonts write the anchors of their marks in several rules, and a caron is often in fewer of them than the breve or the circumflex: M̌ of Arizonia stood to the
right of M.  Only letters are touched where the centre of the caron is more than BESIDE from the circumflex, acute AND macron of the same letter and
where the caron is a glyph of its own.  It gets the anchor of the breve (else of the circumflex) on that letter: same middle, same line.
Ready-made letters (ǎ, ň ...) are not touched: they are drawings, see tone6.py."""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
BESIDE = 0.12  # em
CAR = "\u030c"


def beside(ink, l):
    """em from the caron to the nearest of the font's own circumflex, acute and macron on the letter l; None if it cannot be measured"""
    from ink_area import nfc
    base = ink.text("\u0131" if l == "i" and 0x131 in ink.cmap else l).buffer(0.004 * ink.u)
    at = []
    for m in CAR + "\u0302\u0301\u0304":
        d = ink.text(nfc(l + m)).difference(base)
        at.append(None if d.is_empty or d.area < 1e-5 * ink.u ** 2 else (d.bounds[0] + d.bounds[2]) / 2 / ink.u)
    own = [x for x in at[1:] if x is not None]
    return None if at[0] is None or not own else min((at[0] - x for x in own), key=abs)


def apply(f):
    from ink_area import Ink, nfc
    import tone6
    done = []
    if "GPOS" not in f or 0x30C not in (f.getBestCmap() or {}):
        return done
    ink = Ink(tone6.dump(f))
    for l in "aeioumnAEIOUMN":
        run = ink.run(nfc(l + CAR))
        if len(run) != 2 or run[0][0] == ".notdef" or not ink.conts(run[1][0]):
            continue
        dx = beside(ink, l)
        if dx is None or abs(dx) <= BESIDE:
            continue
        letter, caron = run[0][0], run[1][0]
        for m in "\u0306\u0302":
            r = ink.run(nfc(l + m))
            if len(r) == 1:  # drawn into the letter: the same pair without the ready-made letter cannot be asked for
                own = [g for g in _marks_like(f, ink, caron, m)]
            else:
                own = [r[1][0]] if r[0][0] == letter else []
            if own and _give(f, ink, letter, caron, own[0]):
                done.append((nfc(l + CAR), "breve" if m == "\u0306" else "circumflex", letter, caron))
                break
    return done


def _marks_like(f, ink, caron, m):
    """the glyph of the mark m of the same kind (.case) as this caron"""
    g = ink.cmap.get(ord(m))
    tail = caron[caron.index("."):] if "." in caron[1:] else ""
    return [n for n in (g and g.split(".")[0] + tail, g) if n in ink.gid]


def _give(f, ink, letter, caron, own):
    for lk in f["GPOS"].table.LookupList.Lookup:
        for i, x in enumerate(lk.SubTable):
            s = getattr(x, "ExtSubTable", x)
            if s.LookupType != 4 or own not in s.MarkCoverage.glyphs or letter not in s.BaseCoverage.glyphs:
                continue
            rec = copy.deepcopy(s.MarkArray.MarkRecord[s.MarkCoverage.glyphs.index(own)])
            anchor = s.BaseArray.BaseRecord[s.BaseCoverage.glyphs.index(letter)].BaseAnchor[rec.Class]
            if anchor is None:
                continue
            a, b = ink.area(own).bounds, ink.area(caron).bounds
            k = rec.MarkAnchor
            k.Format = 1
            for name in ("AnchorPoint", "XDeviceTable", "YDeviceTable"):
                k.__dict__.pop(name, None)
            k.XCoordinate += round((b[0] + b[2] - a[0] - a[2]) / 2)
            if abs(b[1] - a[1]) > 0.05 * ink.u:  # marks of one design stand on one line, give or take the shape: leave that
                k.YCoordinate += round(b[1] - a[1])
            rec.Class = 0
            n = copy.deepcopy(s)
            n.MarkCoverage.glyphs, n.MarkArray.MarkRecord, n.MarkArray.MarkCount, n.ClassCount = [caron], [rec], 1, 1
            base = copy.deepcopy(s.BaseArray.BaseRecord[0])
            base.BaseAnchor = [copy.deepcopy(anchor)]
            n.BaseCoverage.glyphs, n.BaseArray.BaseRecord, n.BaseArray.BaseCount = [letter], [base], 1
            if s is not x:
                y = copy.deepcopy(x)
                y.ExtSubTable = n
                n = y
            lk.SubTable.insert(i, n)
            lk.SubTableCount = len(lk.SubTable)
            return True
    return False
