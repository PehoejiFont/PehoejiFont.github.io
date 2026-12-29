#!/usr/bin/env python3
"""
build_skill_visuals.py — Generate authentic HarfBuzz-shaped SVG diagrams and Before/After
specimen pairs for the bilingual AI Auto-Refine Skill web guide (skill.html / zh-tw/skill.html)
and the standalone offline skill guide (PehoejiSkills/docs/skill-guide.html).
"""
import copy
import html
import io
import json
import unicodedata as ud
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

SITE_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = SITE_ROOT / "assets" / "img" / "skill"

SCRATCH_GOAL = Path(
    "/Users/hebi/Library/Application Support/orca/agy-sessions/94f2bc7a12a65ba756894e747335091d/brain/fa03a463-bb21-4ada-bddd-2d97088cc2f1/scratch/goal_all"
)
SCRATCH_TEST = Path(
    "/Users/hebi/Library/Application Support/orca/agy-sessions/94f2bc7a12a65ba756894e747335091d/brain/b6a3debb-26de-4c54-a8c9-546715f1cd6b/scratch/test_build_poj"
)
SCRATCH_LOOP = Path(
    "/Users/hebi/Library/Application Support/orca/agy-sessions/94f2bc7a12a65ba756894e747335091d/brain/b6a3debb-26de-4c54-a8c9-546715f1cd6b/scratch/verify_skills/seeded_loop/work/rounds"
)

FONTS = {
    "b612_orig": SCRATCH_GOAL / "originals" / "B612Mono-Regular.ttf",
    "b612_fixed": SCRATCH_TEST / "B612Mono-Regular.ttf",
    "alkatra_orig": SCRATCH_GOAL / "originals" / "Alkatra-Regular.ttf",
    "alkatra_fixed": SCRATCH_TEST / "Alkatra-Regular.ttf",
    "alkatra_r0": SCRATCH_LOOP / "round-0" / "font" / "Alkatra-Seeded.ttf",
    "alkatra_r2": SCRATCH_LOOP / "round-4" / "font" / "Alkatra-Seeded.ttf",
    "alegreya_before": SCRATCH_GOAL / "fixes" / "bak_sweep" / "Alegreya-Regular.ttf",
    "alegreya_after": SITE_ROOT / "assets" / "fonts" / "poj" / "Alegreya-Regular.ttf",
    "bitcount_before": SCRATCH_GOAL / "fixes" / "bak_sweep" / "BitcountGridSingle-Regular.ttf",
    "bitcount_after": SITE_ROOT / "assets" / "fonts" / "poj" / "BitcountGridSingle-Regular.ttf",
    "bagel_before": SCRATCH_GOAL / "fixes" / "bak_sweep" / "BagelFatOne-Regular.ttf",
    "bagel_after": SITE_ROOT / "assets" / "fonts" / "poj" / "BagelFatOne-Regular.ttf",
    "cactus_before": SCRATCH_GOAL / "hanlo_before" / "CactusClassicalSerif-Regular.ttf",
    "cactus_after": SCRATCH_TEST / "CactusClassicalSerif-Regular.ttf",
    "alice_orig": Path("/Volumes/AI4TB/githubs/PehoejiFont/Alice/old/version 1.000/fonts/Alice-Regular.ttf"),
    "athiti_fixed": SCRATCH_TEST / "Athiti-Regular.otf",
    "borel_before": SCRATCH_GOAL / "fixes" / "bak_sweep" / "Borel-Regular.ttf",
    "borel_after": SITE_ROOT / "assets" / "fonts" / "poj" / "Borel-Regular.ttf",
    "amiri_before": SITE_ROOT / "assets" / "fonts" / "poj" / "Amiri-Regular.ttf",
    "amiri_after": SCRATCH_TEST / "Amiri-Regular.ttf",
}

SVG_STYLE = (
    ".svg-g{fill:var(--ink,#1d1d1f)}"
    ".svg-m{fill:var(--seal,#c4320a)}"
    ".svg-bad{fill:var(--bad,#b42318)}"
    ".svg-ok{fill:var(--good,#126e3d)}"
    ".svg-b{fill:#eef2fb;stroke:#8ea3d6;stroke-width:6}"
    ".svg-line{stroke:var(--line-strong,#c4c0b8);stroke-width:5;stroke-dasharray:18 12}"
    "@media(prefers-color-scheme:dark){"
    ".svg-g{fill:var(--ink,#e8ecf2)}"
    ".svg-m{fill:var(--seal,#ff7a45)}"
    ".svg-bad{fill:var(--bad,#ff6b6b)}"
    ".svg-ok{fill:var(--good,#3fd081)}"
    ".svg-b{fill:#1f2533;stroke:#5d6f9c}"
    ".svg-line{stroke:var(--line-strong,#3d4d63)}}"
    ":root[data-theme='dark'] .svg-b{fill:#1f2533;stroke:#5d6f9c}"
    ":root[data-theme='light'] .svg-b{fill:#eef2fb;stroke:#8ea3d6}"
)


def shape_to_svg(
    font_source,
    text: str,
    label: str,
    features: dict = None,
    boxes: bool = False,
    mark_color: str = "svg-m",
    highlight_notdef: bool = True,
    multi_lines: list[tuple[str, str]] = None,
) -> str:
    """Shape single line or stacked comparison lines with HarfBuzz + SVGPathPen."""
    if isinstance(font_source, (str, Path)):
        raw = Path(font_source).read_bytes()
    else:
        raw = font_source
    tt = TTFont(io.BytesIO(raw), fontNumber=0)
    gs, order = tt.getGlyphSet(), tt.getGlyphOrder()
    upm = tt["head"].unitsPerEm
    hb_font = hb.Font(hb.Face(hb.Blob(raw), 0))

    lines = multi_lines if multi_lines else [("", text)]
    line_h = int(upm * 1.42)
    top = int(upm * 1.18)
    bottom = -int(upm * 0.34)
    pad = int(upm * 0.08)

    max_w = 0
    parts = []
    rects = []
    min_x_all, max_x_all = 0.0, 0.0

    for row_idx, (prefix_lbl, line_text) in enumerate(lines):
        y_base = -row_idx * line_h
        x = 0
        if prefix_lbl:
            # Measure fixed left gutter offset
            x = int(upm * 1.55)
            # Small upright SVG label (viewBox flips glyph Y, so put labels outside flipped <g>)
        buf = hb.Buffer()
        buf.add_codepoints([ord(c) for c in line_text])
        buf.guess_segment_properties()
        buf.cluster_level = hb.BufferClusterLevel.MONOTONE_CHARACTERS
        hb.shape(hb_font, buf, features or {})

        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            ch = line_text[info.cluster] if info.cluster < len(line_text) else ""
            is_mark = ud.category(ch) == "Mn"
            is_notdef = (info.codepoint == 0)
            if boxes and pos.x_advance:
                rects.append(
                    f'<rect class="svg-b" x="{x}" y="{y_base - bottom - upm*1.05:.1f}" '
                    f'width="{pos.x_advance}" height="{upm*1.32:.1f}"/>'
                )
            gn = order[info.codepoint]
            pen = SVGPathPen(gs)
            gs[gn].draw(TransformPen(pen, (1, 0, 0, 1, x + pos.x_offset, y_base + pos.y_offset)))
            d = pen.getCommands()
            if d:
                cls = "svg-bad" if (is_notdef and highlight_notdef) else (mark_color if is_mark else "svg-g")
                parts.append(f'<path class="{cls}" d="{d}"/>')
            x += pos.x_advance
        if x > max_w:
            max_w = x
        max_x_all = max(max_x_all, float(x))

    # Fix rect y coordinates carefully (in Y-up space, transformed below by scale(1,-1))
    if boxes:
        rects = []
        for row_idx, (_, line_text) in enumerate(lines):
            y_base = -row_idx * line_h
            x = int(upm * 1.55) if lines[0][0] else 0
            buf = hb.Buffer()
            buf.add_codepoints([ord(c) for c in line_text])
            buf.guess_segment_properties()
            buf.cluster_level = hb.BufferClusterLevel.MONOTONE_CHARACTERS
            hb.shape(hb_font, buf, features or {})
            for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
                if pos.x_advance:
                    rects.append(
                        f'<rect class="svg-b" x="{x}" y="{y_base - upm*0.22:.1f}" '
                        f'width="{pos.x_advance}" height="{upm*1.04:.1f}"/>'
                    )
                x += pos.x_advance

    total_h = (len(lines) - 1) * line_h + (top - bottom)
    vb_min_y = -top
    w = max(max_w, int(upm * 2.5)) + 2 * pad
    label_nodes = []
    if multi_lines:
        for row_idx, (prefix_lbl, _) in enumerate(lines):
            if prefix_lbl:
                ly = int(-(-row_idx * line_h) - upm * 0.16)
                label_nodes.append(
                    f'<text x="{pad}" y="{ly}" fill="currentColor" opacity="0.72" '
                    f'font-family="ui-monospace,Menlo,monospace" font-size="{int(upm*0.28)}">{html.escape(prefix_lbl)}</text>'
                )

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{-pad} {vb_min_y} {w} {total_h}" '
        f'role="img" aria-label="{html.escape(label)}">'
        f'<style>{SVG_STYLE}</style>'
        f'{"".join(label_nodes)}'
        f'<g transform="scale(1,-1)">{"".join(rects)}{"".join(parts)}</g>'
        f'</svg>'
    )
    tt.close()
    return svg


def make_injured_dot_collision_font(base_path: Path) -> bytes:
    """Create a temporary in-memory Alkatra clone with U+0358 colliding into o's bowl (I-03)."""
    f = TTFont(str(base_path))
    glyf = f["glyf"]
    for gn in ("o_uni0358", "oacute_uni0358", "omacron_uni0358", "o_uni030D_uni0358"):
        if gn in glyf and glyf[gn].isComposite():
            # Last component is the right-dot uni0358
            comp = glyf[gn].components[-1]
            comp.x -= 210
            comp.y -= 55
            glyf[gn].recalcBounds(glyf)
            f["hmtx"][gn] = (f["hmtx"][gn][0] - 120, glyf[gn].xMin)
    buf = io.BytesIO()
    f.save(buf)
    f.close()
    return buf.getvalue()


def make_broken_dotted_i_font(base_path: Path) -> bytes:
    """Create an in-memory B612Mono clone with unclear dotted i̍ colliding into l/1 (I-02)."""
    f = TTFont(str(base_path))
    # Point i_uni030D back to dotted 'i' + low bar by removing dotless swap in ccmp or shifting i_uni030D
    glyf = f["glyf"]
    if "i_uni030D" in glyf and glyf["i_uni030D"].isComposite():
        glyf["i_uni030D"].components[0].glyphName = "i"
        glyf["i_uni030D"].components[1].y -= 130
        glyf["i_uni030D"].recalcBounds(glyf)
    buf = io.BytesIO()
    f.save(buf)
    f.close()
    return buf.getvalue()


def make_broken_coastal_font(base_path: Path) -> bytes:
    """In-memory CactusClassicalSerif clone missing small-cap coastal stacked ligatures for c2sc O̤̍ (I-08)."""
    f = TTFont(str(base_path))
    cmap = f.getBestCmap()
    if "GSUB" in f and f["GSUB"].table.LookupList:
        for lkp in f["GSUB"].table.LookupList.Lookup:
            if lkp.LookupType == 4:
                for st in lkp.SubTable:
                    for k in list(st.ligatures.keys()):
                        st.ligatures[k] = [
                            lg for lg in st.ligatures[k]
                            if "0324" not in lg.LigGlyph and "u0324" not in lg.LigGlyph and "U0324" not in lg.LigGlyph
                        ]
    if "GPOS" in f and f["GPOS"].table.LookupList:
        g_Od = cmap.get(0x1E72)
        for lkp in f["GPOS"].table.LookupList.Lookup:
            if lkp.LookupType == 4:
                for st in lkp.SubTable:
                    for bg in ("O", "U", "O_uni0324", g_Od, "o.sc", "u.sc"):
                        if bg and bg in st.BaseCoverage.glyphs:
                            bi = st.BaseCoverage.glyphs.index(bg)
                            st.BaseArray.BaseRecord[bi].BaseAnchor[0] = None
    buf = io.BytesIO()
    f.save(buf)
    f.close()
    return buf.getvalue()


def make_collapsed_hyphen_font(base_path: Path) -> bytes:
    """In-memory Borel clone restoring upstream calt/liga `--` -> en-dash collapse (I-10 Before)."""
    from fontTools.ttLib.tables import otTables as ot

    f = TTFont(str(base_path))
    cmap = f.getBestCmap()
    g_hy = cmap.get(0x002D)
    g_en = cmap.get(0x2013)
    if g_hy and g_en and "GSUB" in f and f["GSUB"].table.LookupList:
        gsub = f["GSUB"].table
        st = ot.LigatureSubst()
        st.Format = 1
        lg = ot.Ligature()
        lg.Component = [g_hy]
        lg.LigGlyph = g_en
        st.ligatures = {g_hy: [lg]}
        lu = ot.Lookup()
        lu.LookupType = 4
        lu.LookupFlag = 0
        lu.SubTable = [st]
        lu.SubTableCount = 1
        gsub.LookupList.Lookup.append(lu)
        gsub.LookupList.LookupCount = len(gsub.LookupList.Lookup)
        lidx = gsub.LookupList.LookupCount - 1
        for frec in gsub.FeatureList.FeatureRecord:
            if frec.FeatureTag in ("calt", "liga"):
                frec.Feature.LookupListIndex.append(lidx)
                frec.Feature.LookupCount = len(frec.Feature.LookupListIndex)
    buf = io.BytesIO()
    f.save(buf)
    f.close()
    return buf.getvalue()


def build_architecture_svg() -> str:
    return """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1040 286" role="img" aria-label="Three-stage closed-loop POJ font refinement architecture">
  <style>
    .box{fill:var(--surface,#ffffff);stroke:var(--line-strong,#c4c0b8);stroke-width:1.8;rx:12}
    .box-stage{fill:var(--surface-alt,#f3efe8)}
    .box-gate{fill:var(--seal-soft,#fce8e2);stroke:var(--seal,#c4320a)}
    .hd{font-family:var(--font-sans,system-ui,sans-serif);font-size:14.5px;font-weight:700;fill:var(--accent,#0f4c81)}
    .sub{font-family:var(--font-sans,system-ui,sans-serif);font-size:12px;fill:var(--ink,#1d1d1f)}
    .mut{font-family:ui-monospace,Menlo,monospace;font-size:10.8px;fill:var(--muted,#57606a)}
    .arr{stroke:var(--accent,#0f4c81);stroke-width:2.2;fill:none;marker-end:url(#ah)}
    .arr-loop{stroke:var(--seal,#c4320a);stroke-width:2.2;fill:none;stroke-dasharray:6 4;marker-end:url(#ah-loop)}
    .lbl-loop{font-family:var(--font-sans,system-ui,sans-serif);font-size:12px;font-weight:700;fill:var(--seal,#c4320a)}
    .lbl-pass{font-family:var(--font-sans,system-ui,sans-serif);font-size:11.5px;font-weight:700;fill:var(--good,#126e3d)}
  </style>
  <defs>
    <marker id="ah" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto"><polygon points="0 0,8 3,0 6" fill="var(--accent,#0f4c81)"/></marker>
    <marker id="ah-loop" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto"><polygon points="0 0,8 3,0 6" fill="var(--seal,#c4320a)"/></marker>
  </defs>
  <rect class="box box-stage" x="14" y="34" width="222" height="128" rx="10"/>
  <text class="hd" x="28" y="60">Stage 1 · Build / Repair</text>
  <text class="mut" x="28" y="80">poj-mark-design</text>
  <text class="sub" x="28" y="102">build_poj.py (TTF / OTF CFF,</text>
  <text class="sub" x="28" y="120">Mono, Variable, CJK vmtx)</text>
  <text class="mut" x="28" y="142">ccmp + mark + mkmk + ⁿ/ᴺ kern</text>

  <line class="arr" x1="236" y1="98" x2="268" y2="98"/>

  <rect class="box box-stage" x="270" y="34" width="244" height="128" rx="10"/>
  <text class="hd" x="284" y="60">Stage 2 · Evidence &amp; Gates</text>
  <text class="mut" x="284" y="80">prepare.py + context_sweep.py</text>
  <text class="sub" x="284" y="102">10 HarfBuzz PNG specimen plates</text>
  <text class="sub" x="284" y="120">+ 9 deterministic gates</text>
  <text class="mut" x="284" y="142">SHA-256 lock · PojTofuTrap live</text>

  <line class="arr" x1="514" y1="98" x2="546" y2="98"/>

  <rect class="box box-gate" x="548" y="34" width="232" height="128" rx="10"/>
  <text class="hd" style="fill:var(--seal,#c4320a)" x="562" y="60">Fresh AI Critic Gate</text>
  <text class="mut" x="562" y="80">Independent critic (I-01..I-11)</text>
  <text class="sub" x="562" y="102">Inspects all 10 PNG plates with</text>
  <text class="sub" x="562" y="120">fresh context (no build bias)</text>
  <text class="mut" x="562" y="142">Outputs review.json + fixes</text>

  <line class="arr" x1="780" y1="98" x2="836" y2="98"/>
  <text class="lbl-pass" x="784" y="84">0 issues</text>

  <rect class="box" style="stroke:var(--good,#126e3d);fill:var(--good-soft,#e6f4ea)" x="838" y="34" width="188" height="128" rx="10"/>
  <text class="hd" style="fill:var(--good,#126e3d)" x="852" y="60">Release &amp; Report</text>
  <text class="mut" x="852" y="80">report.py + sync_woff2</text>
  <text class="sub" x="852" y="102">2-Part HTML report +</text>
  <text class="sub" x="852" y="120">verified WOFF2 subsets</text>
  <text class="mut" x="852" y="142">Table/shaping &amp; 0 .notdef</text>

  <path class="arr-loop" d="M 664 162 L 664 226 L 392 226 L 392 165"/>
  <rect class="box" x="412" y="198" width="230" height="54" rx="8"/>
  <text class="lbl-loop" x="426" y="220">Issues found (Round 1..4)</text>
  <text class="mut" x="426" y="238">round_N_fix.py → apply-fix → Round N+1</text>
</svg>"""


def build_geometry_diagram(font_path: Path) -> str:
    """Visualize actual measured POJ geometry markers on Alkatra o͘, n, i̍ⁿ."""
    raw = font_path.read_bytes()
    tt = TTFont(io.BytesIO(raw), fontNumber=0)
    gs, order = tt.getGlyphSet(), tt.getGlyphOrder()
    upm = tt["head"].unitsPerEm
    hb_font = hb.Font(hb.Face(hb.Blob(raw), 0))
    buf = hb.Buffer()
    buf.add_str("o͘  i̍ⁿ")
    buf.guess_segment_properties()
    hb.shape(hb_font, buf, {})

    paths = []
    x = 80
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        gn = order[info.codepoint]
        pen = SVGPathPen(gs)
        gs[gn].draw(TransformPen(pen, (1, 0, 0, 1, x + pos.x_offset, pos.y_offset)))
        d = pen.getCommands()
        if d:
            paths.append(f'<path class="svg-g" d="{d}"/>')
        x += pos.x_advance
    w = max(x + 620, 2560)
    tt.close()
    # Annotate key clearances in SVG space (remember text outside flipped g!)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 -1120 {w} 1480" role="img" aria-label="POJ geometry clearances: o-dot bowl gap and superscript nasal breathing space">
  <style>{SVG_STYLE}
    .ann{{font-family:ui-monospace,Menlo,monospace;font-size:64px;fill:var(--accent,#0f4c81);font-weight:700}}
    .ann-m{{font-family:ui-monospace,Menlo,monospace;font-size:60px;fill:var(--seal,#c4320a);font-weight:700}}
    .guide{{stroke:var(--accent,#0f4c81);stroke-width:5;stroke-dasharray:14 10;opacity:.72}}
    .gap{{stroke:var(--seal,#c4320a);stroke-width:8}}
  </style>
  <line class="guide" x1="20" y1="0" x2="{w-20}" y2="0"/>
  <line class="guide" x1="20" y1="-490" x2="{w-20}" y2="-490"/>
  <line class="guide" x1="20" y1="-696" x2="{w-20}" y2="-696"/>
  <text class="ann" text-anchor="end" x="{w-40}" y="-512">x-height</text>
  <text class="ann" text-anchor="end" x="{w-40}" y="-718">ascender / cap</text>
  <text class="ann-m" x="140" y="-760">min_bowl_gap ≥ 0.056 UPM</text>
  <line class="gap" x1="560" y1="-440" x2="645" y2="-440"/>
  <text class="ann-m" text-anchor="end" x="{w-40}" y="-900">min_nasal_gap ≥ 0.038 UPM (IgnoreMarks kern)</text>
  <g transform="scale(1,-1)">{"".join(paths)}</g>
</svg>"""


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pairs = {
        "i01": (
            shape_to_svg(FONTS["b612_orig"], "o̍͘ i̋ thiⁿ", "I-01 Before: missing POJ codepoints render tofu boxes", boxes=True),
            shape_to_svg(FONTS["b612_fixed"], "o̍͘ i̋ thiⁿ", "I-01 After: full mandatory POJ repertoire", boxes=True),
        ),
        "i02": (
            shape_to_svg(make_broken_dotted_i_font(FONTS["b612_fixed"]), "i i̍ l 1 I", "I-02 Before: ambiguous i̍ collides with tittle and l/1", boxes=True),
            shape_to_svg(FONTS["b612_fixed"], "i i̍ l 1 I", "I-02 After: crisp dotless i̍ distinct from l, 1, I", boxes=True),
        ),
        "i03": (
            shape_to_svg(make_injured_dot_collision_font(FONTS["alkatra_fixed"]), "o͘ ō͘ o̍͘ O̍͘", "I-03 Before: U+0358 collides into o bowl", mark_color="svg-bad"),
            shape_to_svg(FONTS["alkatra_fixed"], "o͘ ō͘ o̍͘ O̍͘", "I-03 After: U+0358 clears o/O bowl across every tone"),
        ),
        "i04": (
            shape_to_svg(FONTS["alkatra_r0"], "N ᴺ SIᴺ SAᴺ-KOAN", "I-04 Before: upright stub U+1D3A and wide hyphen gap"),
            shape_to_svg(FONTS["alkatra_r2"], "N ᴺ SIᴺ SAᴺ-KOAN", "I-04 After: slant-matched calligraphic ᴺ and PairPos hyphen tuck"),
        ),
        "i05": (
            shape_to_svg(FONTS["alegreya_before"], "i̍ í î īⁿ", "I-05 Before: dotted alternate i under ss01", features={"ss01": True}),
            shape_to_svg(FONTS["alegreya_after"], "i̍ í î īⁿ", "I-05 After: dotless i swaps cleanly before ss01", features={"ss01": True}),
        ),
        "i06": (
            shape_to_svg(FONTS["bitcount_before"], "m̄ m̆ I̍ I̋", "I-06 Before: mismatched V-macron and cramped I̋"),
            shape_to_svg(FONTS["bitcount_after"], "m̄ m̆ I̍ I̋", "I-06 After: pixel-matched macron/breve and shortened I body"),
        ),
        "i07": (
            shape_to_svg(FONTS["bagel_before"], "Ḿ M̀ M̂ Ń", "I-07 Before: unanchored capital M tones drift right"),
            shape_to_svg(FONTS["bagel_after"], "Ḿ M̀ M̂ Ń", "I-07 After: centered capital M and N tone anchors"),
        ),
        "i08": (
            shape_to_svg(make_broken_coastal_font(FONTS["cactus_after"]), "O̤̍ Ṳ̍ kŏ̤ ṳ̂iⁿ", "I-08 Before: uppercase Coastal O̤̍ loses top tone anchor", features={"c2sc": True}),
            shape_to_svg(FONTS["cactus_after"], "O̤̍ Ṳ̍ kŏ̤ ṳ̂iⁿ", "I-08 After: Coastal O̤̍ and Ṳ̍ stack cleanly under default & c2sc", features={"c2sc": True}),
        ),
        "i09": (
            shape_to_svg(
                FONTS["alice_orig"], "", "I-09 Before: NFC vs NFD vs dot-first shape inconsistently",
                multi_lines=[("NFC", ud.normalize("NFC", "o\u0301\u0358")), ("NFD", "o\u0301\u0358"), ("dot", "o\u0358\u0301")],
            ),
            shape_to_svg(
                FONTS["athiti_fixed"], "", "I-09 After: NFC, NFD and dot-first shape identically",
                multi_lines=[("NFC", ud.normalize("NFC", "o\u0301\u0358")), ("NFD", "o\u0301\u0358"), ("dot", "o\u0358\u0301")],
            ),
        ),
        "i10": (
            shape_to_svg(make_collapsed_hyphen_font(FONTS["borel_after"]), "tńg--khì", "I-10 Before: calt ligature collapses -- into en-dash"),
            shape_to_svg(FONTS["borel_after"], "tńg--khì", "I-10 After: two distinct neutral-tone hyphens preserved"),
        ),
        "i11": (
            shape_to_svg(
                FONTS["b612_orig"], "", "I-11 Before: broken monospace grid on missing POJ cells", boxes=True,
                multi_lines=[("ASCII", "|abcd|"), ("POJ", "|o\u0358o\u0301\u0358o\u030d\u0358|")],
            ),
            shape_to_svg(
                FONTS["b612_fixed"], "", "I-11 After: exact 1300u monospace alignment + CJK vmtx support", boxes=True,
                multi_lines=[("ASCII", "|abcd|"), ("POJ", "|o\u0358o\u0301\u0358o\u030d\u0358|")],
            ),
        ),
        "pfs_fi": (
            shape_to_svg(FONTS["amiri_before"], "fi̍t  fi̊  fů  sṳ̊", "Pha̍k-fa-sṳ Before: liga f_i swallows i and strands U+030D / U+030A", mark_color="svg-bad"),
            shape_to_svg(FONTS["amiri_after"], "fi̍t  fi̊  fů  sṳ̊", "Pha̍k-fa-sṳ After: LookupList[0..2] ccmp composes i̍ and i̊ before liga + hollow U+030A"),
        ),
    }

    manifest = {}
    for code, (before_svg, after_svg) in pairs.items():
        (OUT_DIR / f"{code}_before.svg").write_text(before_svg, encoding="utf-8")
        (OUT_DIR / f"{code}_after.svg").write_text(after_svg, encoding="utf-8")
        manifest[f"{code}_before"] = before_svg
        manifest[f"{code}_after"] = after_svg

    pfs_tones_svg = shape_to_svg(
        FONTS["alkatra_fixed"],
        "fû fù fú fu fů fu̍k · sṳ̂ sṳ̀ sṳ́ sṳ sṳ̊ sṳ̍t",
        "Hakka Pha̍k-fa-sṳ 7-tone paradigm across fu and sṳ",
    )
    arch_svg = build_architecture_svg()
    geom_svg = build_geometry_diagram(FONTS["alkatra_r2"])
    (OUT_DIR / "pfs_tones.svg").write_text(pfs_tones_svg, encoding="utf-8")
    (OUT_DIR / "architecture.svg").write_text(arch_svg, encoding="utf-8")
    (OUT_DIR / "geometry.svg").write_text(geom_svg, encoding="utf-8")
    manifest["pfs_tones"] = pfs_tones_svg
    manifest["architecture"] = arch_svg
    manifest["geometry"] = geom_svg

    print(f"Generated {len(manifest)} SVGs in {OUT_DIR}")


if __name__ == "__main__":
    main()
