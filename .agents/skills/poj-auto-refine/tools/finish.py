#!/usr/bin/env python3
"""The last pass over a built font: what has to be right in running text and in Apple's engine.

    python3 finish.py FONT --out DST [--original DESIGNER_FONT] [--no-tone6] [--no-hyphen] [--no-anchored-dot]

Runs in this order, each step only where the font needs it (build_poj.py calls it at the end of a build):
  dot_anchor.py   the dot of o͘ in joined school hands that set it by an anchor (Playwrite): to the right shoulder of the letter
  tone6.py        tone 6 (caron) wherever the font has tone 5 (circumflex); TrueType outlines only
  hyphen.py       the hyphen after the raised n starts beside it, never under it
  caron_anchor.py a caron without an anchor on a letter gets one, as the breve or the circumflex has it there
  caron_lift.py   a caron drawn by tone6.py that runs into its letter: all of the small (or capital) letters go up by the same amount
  premade.py      one glyph per written letter with its marks, in fonts that have no rules for placing marks at all
  caron_room.py   a little more space for a pair where the caron runs into the letter beside it and the font's own circumflex does not; joined letters are left alone
  guide_lines.py  the same space, and the room of the anchored dot, in fonts with printed guide lines: kerning would cut the lines, so the first letter gets a wider copy with longer lines
  optional_forms.py  ǒ͘ ǒ̤ ṳ̌ in an optional form of the letter (small capitals, final and other alternates) where the last mark has no place and ô͘ ô̤ ṳ̂ have one
  bigkern.py      our own kerning pairs as a class table where a glyph number is 32768 or more (Apple's engine does not find the pair otherwise);
                  needs --original, so that the designer's pairs stay as they are
  boxes()         the stored box of letters built from a mark that was changed
  mark_order.py   the lookups that attach marks after all lookups that change an advance width (always the last step): Apple's engine attaches a mark at once and does not move it later
Needs shapely and skia-pathops besides fontTools and uharfbuzz; without them only mark_order.py and bigkern.py run ("skipped" in the log).
Prints a JSON log.  Outlines, widths and rules that no step names stay as they are.
"""
import argparse
import io
import json
import sys
from pathlib import Path

from fontTools.ttLib import TTFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bigkern  # noqa: E402
import mark_order  # noqa: E402


def _tags(f, table):
    t = f[table].table if table in f else None
    return {r.FeatureTag for r in t.FeatureList.FeatureRecord} if t is not None and t.FeatureList else set()


def boxes(f):
    """Letters built from a mark that was changed keep their old stored box, and renderers cut the ink off at it: store the box of the parts.  -> number of glyphs"""
    from fontTools.misc.roundTools import otRound
    g, m, n = f["glyf"], f["hmtx"], 0
    for k in f.getGlyphOrder():
        x = g[k]
        if not x.isComposite() or not hasattr(x, "xMin"):
            continue
        c = x.getCoordinates(g)[0]
        if not len(c):
            continue
        X, Y = [p[0] for p in c], [p[1] for p in c]
        t = [otRound(v) for v in (min(X), min(Y), max(X), max(Y))]
        if all(abs(a - b) <= 1 for a, b in zip(t, (x.xMin, x.yMin, x.xMax, x.yMax))):
            continue
        if m[k][1] == x.xMin:
            m[k] = (m[k][0], t[0])
        x.xMin, x.yMin, x.xMax, x.yMax = t
        n += 1
    return n


def joined_anchored_dot(f):
    """A joined school hand (joining strokes as glyphs of their own) that sets U+0358 by an anchor."""
    cm = f.getBestCmap() or {}
    order = f.getGlyphOrder()
    if 0x358 not in cm or "GPOS" not in f or not any(n.startswith("cnct") for n in order):
        return False
    for lk in f["GPOS"].table.LookupList.Lookup:
        for st in lk.SubTable:
            st = getattr(st, "ExtSubTable", st)
            if type(st).__name__ == "MarkBasePos" and cm[0x358] in st.MarkCoverage.glyphs:
                return True
    return False


def run(data, original=None, family=None, tone6=True, hyphen=True, anchored_dot=True, tone6_redo=""):
    """font data -> (font data, log)"""
    log = {}
    open_ = lambda b: TTFont(io.BytesIO(b), recalcBBoxes=False)
    f = open_(data)
    glyf = "glyf" in f
    touched = False
    try:
        import tone6 as T6
        import hyphen as HY
        import premade as PM
        import caron_anchor
        import caron_lift
        import caron_room
        import guide_lines
        import optional_forms
    except ImportError as exc:
        T6 = None
        log["skipped"] = f"dot_anchor, tone6, caron_anchor, caron_lift, caron_room, guide_lines, optional_forms, premade, hyphen: {exc}"
    if T6 and glyf and "gvar" not in f:
        if anchored_dot and joined_anchored_dot(f):
            import dot_anchor
            f, log["dot_anchor"] = dot_anchor.fit(data)
            data = T6.dump(f)
        if tone6:
            d6, log["tone6"] = T6.solve(data, redo=tone6_redo, fam=family or "")
            if log["tone6"].get("glyphs") or log["tone6"].get("new") or T6.changed(data, d6):
                data = d6
        f = T6.openf(data)
        if hyphen and "GPOS" in f and not f["post"].isFixedPitch:
            log["hyphen"] = HY.apply(f)
            if log["hyphen"].get("done"):
                data = T6.dump(f)
                f = T6.openf(data)
        if tone6:
            log["caron_anchor"] = caron_anchor.apply(f)
            if log["caron_anchor"]:
                data = T6.dump(f)
                f = T6.openf(data)
            # letters with a caron that are ours: drawn just now, or not in the designer's file
            ours = set(log["tone6"].get("new") or []) | set(log["tone6"].get("redo") or "")
            if original is not None:
                own = (original if isinstance(original, TTFont) else TTFont(str(original), lazy=True)).getBestCmap() or {}
                ours |= {c for c in "ǎěǐǒǔňǍĚǏǑǓŇ" if ord(c) not in own}
            log["caron_lift"] = caron_lift.apply(f, ours, family or "")
            if log["caron_lift"]:
                data = T6.dump(f)
                f = T6.openf(data)
        # a font without GPOS or without a mark feature: browsers guess the place, Apple's engine does not
        if "GSUB" in f and "mark" not in _tags(f, "GPOS"):
            keep, PM.FONTS = PM.FONTS, (family or "",)
            only, PM.ONLY = PM.ONLY, {}
            try:
                log["premade"] = PM.apply(f, family or "")
            finally:
                PM.FONTS, PM.ONLY = keep, only
            data = T6.dump(f)
            f = T6.openf(data)
        lines = (log.get("dot_anchor") or {}).get("lines")
        if (tone6 or lines) and guide_lines.has(f):
            log["guide_lines"] = guide_lines.apply(f, family or "", lines)
            if log["guide_lines"]:
                data = T6.dump(f)
                f = T6.openf(data)
        elif tone6 and ("GPOS" in f or "kern" in f) and not f["post"].isFixedPitch:
            log["caron_room"] = caron_room.apply(f)
            if log["caron_room"]:
                data = T6.dump(f)
                f = T6.openf(data)
        if tone6 and "ccmp" in _tags(f, "GSUB"):
            log["optional_forms"] = optional_forms.apply(f)
            if log["optional_forms"]:
                data = T6.dump(f)
                f = T6.openf(data)
        log["boxes"] = boxes(f)
        touched |= bool(log["boxes"])
    elif T6:
        log["skipped"] = "dot_anchor, tone6, caron_anchor, caron_lift, caron_room, guide_lines, optional_forms, premade: only for static TrueType outlines"
    if T6 and hyphen and not f["post"].isFixedPitch and "GPOS" in f and "hyphen" not in log:  # outlines that the steps above cannot change
        log["hyphen"] = HY.apply(f)
        touched |= bool(log["hyphen"].get("done"))
    if original is not None and "GPOS" in f and f["maxp"].numGlyphs > 32768:
        orig = original if isinstance(original, TTFont) else TTFont(str(original), lazy=True)
        if "GPOS" in orig:
            log["bigkern"] = bigkern.apply(f, orig)
            touched |= bool(log["bigkern"])
    log["mark_order"] = mark_order.apply(f)
    if touched or log["mark_order"]:
        b = io.BytesIO()
        if T6 and glyf:
            data = T6.dump(f)
        else:
            f.save(b)
            data = b.getvalue()
    return data, log


def main():
    ap = argparse.ArgumentParser(description="Last pass over a built font: tone 6, hyphen after the raised n, order of the mark rules. The module docstring has the steps.")
    ap.add_argument("font", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--original", type=Path, help="the designer's file (static, same style)")
    ap.add_argument("--no-tone6", action="store_true")
    ap.add_argument("--no-hyphen", action="store_true")
    ap.add_argument("--no-anchored-dot", action="store_true")
    a = ap.parse_args()
    data, log = run(a.font.read_bytes(), a.original, a.font.stem.split("-")[0], not a.no_tone6, not a.no_hyphen, not a.no_anchored_dot)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_bytes(data)
    print(json.dumps(log, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
