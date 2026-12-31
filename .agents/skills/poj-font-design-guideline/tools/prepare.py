#!/usr/bin/env python3
"""
prepare.py — Generate the 10 fallback-free HarfBuzz specimen plates (Part 1: 01-07 POJ,
08 special POJ, 09 KPL, 10 PFS; 08-10 hold only what differs from POJ) and
deterministic verification gates (for Part 2) from a built TTF or OTF font.

Every tone mark on every letter of Taigi and Hakka, with and without the letter features of the font, is
measured against the place where the font puts its own accents (mark_place.py): gate "marks_misplaced"
(hard) lists the marks that stand beside their letter or run into it.

The white before the raised n / N is measured against the white between the font's ordinary
letters (sup_near.py): gate "raised_n_far" (advisory) lists the pairs that stand too far,
"raised_n_touch" (advisory) the pairs where the raised letter touches the letter before it, and
"raised_n_loose" (advisory) the clusters in which a tone mark is not placed on its letter by any rule.

The white between o / O and the dot above right drawn beside it is measured against what type designers keep there
(dot_near.py): gate "dot_far" (advisory) lists the glyphs whose dot stands too far, "dot_held" (advisory) those
that a tone mark or a stroke keeps further off, and "dot_touch" (advisory) those with less than 0.02 em left.

What only shows in running text (text_check.py), gate "text": the hyphen that starts under the raised n (hard from 0.04 em on), marks that stand elsewhere
on the forms a letter takes inside words (hard), a caron beside its letter (hard, named by letter); advisory: a dot of o͘ that an anchor sets
too far off, a dot of another shape than the font's own dots or over the middle of the letter, a raised n of full height, a raised N
with thin strokes, gaps in printed writing lines, and the other faults of tone 6, which is optional.

The same text in Apple's engine (apple_check.py), gate "apple": hard when a mark, the white or a glyph differs from HarfBuzz by 0.05 em or more.  On other
systems than macOS, or without the Swift compiler, the gate says that it was not checked; it never passes silently.

With --original, the added marks are also measured against the font's own marks of the same
case (style_check.py): gates "style_mismatches" / "style_advisory", the full measurements in
style.json, and on plate 01 the rows "Style pairs", "Original marks" and one "STYLE ..." row
per item.
"""
import argparse
import hashlib
import json
import re
import struct
import subprocess
import unicodedata as ud
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont

TOOLS_DIR = Path(__file__).resolve().parent
SKILL_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
from context_sweep import audit_font, neighbor_set
from mark_place import check as mark_place_check, issue_of as mark_issue_of, names as mark_names
from style_check import issue_of, sample_for, style_audit
try:
    from sup_near import check as raised_n_check
except ImportError:  # a skill package without the tool: the gate is skipped, see "raised_n_checked"
    raised_n_check = None
try:
    from dot_near import check as dot_check
except ImportError:  # a skill package without the tool: the gate is skipped, see "dot_checked"
    dot_check = None
try:
    import text_check
except ImportError:  # a skill package without the tool: the gate is skipped, see gates["text"]["checked"]
    text_check = None
try:
    import apple_check
except ImportError:
    apple_check = None


def find_specimens_path() -> Path:
    for p in (
        SKILL_ROOT / "data/poj-specimens.json",
        TOOLS_DIR.parent / "data/poj-specimens.json",
    ):
        if p.is_file():
            return p
    raise FileNotFoundError("Cannot locate data/poj-specimens.json relative to prepare.py")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def shape_notdef_flags(font: Path, lines: list[str], features: str = None) -> list[bool]:
    if not lines:
        return []
    safe_lines = [ln.replace("\n", " ") if ln else " " for ln in lines]
    cmd = ["hb-shape", str(font), "-O", "json", "--no-glyph-names", "--text-file=/dev/stdin"]
    if features:
        cmd.insert(2, "--features=" + features)
    run = subprocess.run(cmd, input="\n".join(safe_lines) + "\n", capture_output=True, text=True, encoding="utf-8", check=True, timeout=30)
    out_lines = run.stdout.splitlines()
    if len(out_lines) != len(safe_lines):
        return [False] * len(lines)
    flags = []
    for orig, raw in zip(lines, out_lines):
        if not orig or not raw.strip():
            flags.append(False)
            continue
        glyphs = json.loads(raw)
        flags.append(any(g.get("g", 0) == 0 for g in glyphs))
    return flags


def load_label_font(px: int = 13):
    for cand in (
        "/System/Library/Fonts/Menlo.ttc",
        "/System/Library/Fonts/SFNSMono.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    ):
        if Path(cand).is_file():
            try:
                return ImageFont.truetype(cand, px)
            except Exception:
                pass
    return ImageFont.load_default()


def render_annotated_plate(
    out_path: Path,
    specs: list[tuple[Path, str, int, str, str | None]],
):
    """Render each (font_path, label, size, text, features) via hb-view and compose a labeled plate."""
    label_font = load_label_font(13)
    badge_font = load_label_font(11)
    # Check .notdef presence per font+feature batch
    notdef_map = {}
    groups = {}
    for idx, (fp, _, _, txt, feat) in enumerate(specs):
        groups.setdefault((fp, feat), []).append((idx, txt))
    for (fp, feat), items in groups.items():
        if not fp or not fp.is_file():
            continue
        flags = shape_notdef_flags(fp, [t for _, t in items], features=feat)
        for (idx, _), fl in zip(items, flags):
            notdef_map[idx] = fl

    rendered = []
    with TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        for idx, (fp, label, size, txt, feat) in enumerate(specs):
            if not fp or not fp.is_file():
                raise FileNotFoundError(f"Font file not found for plate row '{label}': {fp}")
            png = tmp_dir / f"r{idx}.png"
            cmd = [
                "hb-view",
                str(fp),
                f"--font-size={size}",
                "--margin=10",
                "--background=ffffff",
                "--foreground=111618",
                "--text-file=/dev/stdin",
                "-o",
                str(png),
            ]
            if feat:
                cmd.insert(2, "--features=" + feat)
            subprocess.run(cmd, input=txt, text=True, encoding="utf-8", check=True, timeout=30, capture_output=True)
            im = Image.open(png).convert("RGB")
            rendered.append((label, im, notdef_map.get(idx, False)))

    label_col_w = 228
    pad_right = 18
    row_pad_y = 6
    max_img_w = max((im.width for _, im, _ in rendered), default=400)
    canvas_w = max(920, label_col_w + max_img_w + pad_right)
    row_heights = [max(im.height + row_pad_y * 2, 34) for _, im, _ in rendered]
    canvas_h = sum(row_heights) + 8
    canvas = Image.new("RGB", (canvas_w, canvas_h), (255, 255, 255))
    draw = ImageDraw.Draw(canvas)

    y = 4
    for idx, ((label, im, has_nd), rh) in enumerate(zip(rendered, row_heights)):
        bg_label = (255, 236, 236) if has_nd else (246, 248, 247)
        draw.rectangle([0, y, label_col_w - 2, y + rh - 1], fill=bg_label)
        if idx > 0:
            draw.line([0, y, canvas_w, y], fill=(230, 234, 232), width=1)
        draw.line([label_col_w - 2, y, label_col_w - 2, y + rh - 1], fill=(214, 222, 218), width=1)
        lbl_y = y + max(6, (rh - 16) // 2)
        lbl_col = (160, 32, 32) if has_nd else (72, 88, 82)
        shown_lbl = (label[:17] + "…") if (has_nd and len(label) > 18) else label[:26]
        draw.text((12, lbl_y), shown_lbl, fill=lbl_col, font=label_font)
        if has_nd:
            draw.rectangle([label_col_w - 64, lbl_y - 1, label_col_w - 10, lbl_y + 15], fill=(176, 32, 32))
            draw.text((label_col_w - 59, lbl_y), "NOTDEF", fill=(255, 255, 255), font=badge_font)
        img_y = y + (rh - im.height) // 2
        canvas.paste(im, (label_col_w + 6, img_y))
        y += rh

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)
    return canvas.width, canvas.height


def inspect_architecture(font_path: Path, mono_cell):
    ft = TTFont(str(font_path), lazy=True)
    cmap = ft.getBestCmap() or {}
    cjk_count = sum(1 for cp in cmap if 0x4E00 <= cp <= 0x9FFF)
    arch = {
        "outline_format": "CFF2" if "CFF2" in ft else ("CFF" if "CFF " in ft else "glyf"),
        "upm": int(ft["head"].unitsPerEm),
        "italic_angle": float(ft["post"].italicAngle) if "post" in ft else 0.0,
        "has_cjk": bool(cjk_count >= 50),
        "cjk_count": cjk_count,
        "has_vmtx": "vmtx" in ft,
        "has_gpos": "GPOS" in ft,
        "has_gsub": "GSUB" in ft,
        "has_colr": "COLR" in ft,
        "has_svg": "SVG " in ft,
        "has_bitmap_colour": ("CBDT" in ft or "sbix" in ft),
        "is_variable": "fvar" in ft,
        "monospace_cell": mono_cell,
    }
    ft.close()
    return arch


def text_faults(gates: dict) -> list[tuple]:
    """Hard items of the gates "text" and "apple": [(kind for a scope entry, category, what is wrong, [texts])]."""
    out = []
    t = gates.get("text") or {}
    nasal = lambda s: ud.normalize("NFD", s)[0] in "mnMN"
    under = [x[0] for x in t.get("hyphen_under") or [] if x[1] <= t.get("under", -0.04)]
    if under:
        out.append(("hyphen", "I-04", "the hyphen starts under the raised letter", under))
    words = t.get("word_marks") or []
    tittle, place = [x[0] for x in words if x[1] == "tittle"], [x[0] for x in words if x[1] != "tittle"]
    if tittle:
        out.append(("word", "I-05", "inside a word the dot of i stays under the mark, or the mark is lost behind joined letters", tittle))
    if place:
        out.append(("word", "I-06", "inside a word the mark stands elsewhere on its letter than the font's own accents", place))
    for gid, items in (("I-06", [x[0] for x in t.get("tone6_beside") or [] if not nasal(x[0])]), ("I-07", [x[0] for x in t.get("tone6_beside") or [] if nasal(x[0])])):
        if items:
            out.append(("tone6", gid, "the caron (tone 6) stands beside its letter", items))
    a = gates.get("apple") or {}
    if a.get("checked"):
        far = [m[0] for m in a["marks"] if max(abs(m[2]), abs(m[3])) >= a["hard"]] + [w[0] for w in a["white"] if abs(w[1]) >= a["hard"]] + a["glyphs"] + a["fallback"]
        if far:
            out.append(("apple", "I-06", "in Apple's engine (Safari, Pages, iPhone) the text looks different", list(dict.fromkeys(far))))
    return out


def text_flag_rows(gates: dict, font: Path, set_name: str, size: int = 44) -> list:
    """Zoom rows for the findings in running text, each in the plate of its writing system."""
    t = gates.get("text") or {}
    acute = lambda s: ud.normalize("NFC", re.sub("[\u0300-\u0304\u0306\u030a-\u030d]", "\u0301", ud.normalize("NFD", s)))
    rows = []
    for key, label, cap, show in (
            ("hyphen_under", "HYPHEN under", 4, lambda x: f"{x[0]}im   {x[0][:-2]}-im"), ("word_marks", "MARK in word", 6, lambda x: f"{x[0]}   {acute(x[0])}"),
            ("tone6_beside", "TONE 6 beside", 6, lambda x: f"{x[0]}   {acute(x[0])}"), ("tone6_touch", "tone 6 touches?", 4, lambda x: f"{x[0]}   {acute(x[0])}"),
            ("tone6_faults", "tone 6 place?", 4, lambda x: f"{x[0]}   {acute(x[0])}"), ("dot_anchored", "dot far?", 3, lambda x: f"{x[0]}   ho͘"),
            ("dot_shape", "dot shape?", 2, lambda x: f"{x[0]}   i ü ."), ("dot_middle", "dot over middle?", 3, lambda x: x[0]),
            ("raised_n_size", "raised letter?", 2, lambda x: "siaⁿ   nⁿ   SIAᴺ   Nᴺ")):
        items = [x for x in t.get(key) or [] if neighbor_set(x[0]) == set_name]
        rows += [(font, label, size, show(x), None) for x in items[:cap]]
    return rows


def compute_hard_failures(gates: dict) -> list[str]:
    """Hard deterministic gate failures (also re-run by report.py after --scope exclusions)."""
    hard_failures = []
    if gates["missing_codepoints"]:
        hard_failures.append(f"I-01: {len(gates['missing_codepoints'])} missing mandatory codepoints ({', '.join(gates['missing_codepoints'][:8])})")
    if gates["normalization_failures"]:
        hard_failures.append(f"I-09: normalization failures on {list(gates['normalization_failures'])}")
    if not gates["double_hyphen_preserved"]:
        hard_failures.append("I-10: double hyphen `--` collapsed into single glyph")
    if gates["monospace_mismatches"]:
        hard_failures.append(f"I-11: monospace cell-width mismatch {gates['monospace_mismatches']}")
    if gates["lsb_mismatches"]:
        hard_failures.append(f"I-09: hmtx.lsb != glyf.xMin on {len(gates['lsb_mismatches'])} glyphs")
    if gates["vmtx_missing_count"]:
        hard_failures.append(f"I-11: {gates['vmtx_missing_count']} glyphs missing vmtx entries")
    if gates["lost_original_features"]:
        hard_failures.append(f"I-10: lost original features {gates['lost_original_features']}")
    if gates["context_sweep_flags"]:
        def_notdef = [x for x in gates["context_sweep_flags"] if x[0] == "default" and x[2] == "notdef"]
        def_tittle = [x for x in gates["context_sweep_flags"] if x[0] == "default" and x[2] == "tittle"]
        def_other = [x for x in gates["context_sweep_flags"] if x[0] == "default" and x[2] not in ("notdef", "tittle")]
        feat_flags = [x for x in gates["context_sweep_flags"] if x[0] != "default"]
        if def_notdef:
            hard_failures.append(f"I-01: {len(def_notdef)} default context sweep notdef flags")
        if def_tittle:
            hard_failures.append(f"I-05: {len(def_tittle)} default context sweep tittle/fi-ligature flags")
        if def_other:
            hard_failures.append(f"I-03/I-06/I-07/I-08/I-10: {len(def_other)} default context sweep placement flags")
        if feat_flags:
            hard_failures.append(f"I-10: {len(feat_flags)} feature-scoped context sweep flags")
    nb = gates.get("neighbor_collisions") or []
    if nb:
        hard_failures.append(
            f"I-03/I-04/I-06/I-07: {len(nb)} tone mark(s) touching the letter beside them "
            f"({', '.join(f'{t} {d}u' for t, d in nb[:8])})"
        )
    mp = gates.get("marks_misplaced") or []
    if mp:
        ids = "/".join(sorted({mark_issue_of(i) for i in mp}))
        hard_failures.append(f"{ids}: tone mark(s) standing beside or in the letter: {mark_names(mp)}")
    if gates.get("marks_error"):
        hard_failures.append(f"I-06: the place of the marks could not be measured ({gates['marks_error']})")
    for _key, gid, what, items in text_faults(gates):
        hard_failures.append(f"{gid}: {what}: {', '.join(items[:8])}" + (f" ... ({len(items)} in all)" if len(items) > 8 else ""))
    for key, what in (("text", "running text"), ("apple", "Apple's engine")):
        if (gates.get(key) or {}).get("error"):
            hard_failures.append(f"I-06: {what} could not be measured ({gates[key]['error']})")
    sm = gates.get("style_mismatches") or []
    if sm:
        ids = "/".join(sorted({issue_of(code) for code, _case, _detail in sm}))
        hard_failures.append(
            f"{ids}: {len(sm)} added mark(s) not drawn like the font's own marks of the same case "
            f"({'; '.join(detail for _code, _case, detail in sm[:3])})"
        )
    if gates.get("style_error"):
        hard_failures.append(f"I-06: the style check could not be run ({gates['style_error']})")
    return hard_failures


def style_rows(font: Path, original: Path | None, gates: dict, cfg: dict) -> list:
    """Plate 01 rows that set every added mark beside the font's own mark of the same case.

    "Style pairs": own accent, then the added mark, pair by pair, in the built font. "Original marks": the same own
    accents in the untouched font. Then one zoom row per style item: STYLE (hard) / style? (advisory)."""
    if not cfg:
        return []
    def cmap_of(path):
        ft = TTFont(str(path), lazy=True)
        cps = set(ft.getBestCmap() or {})
        ft.close()
        return cps

    def has(cps, text):
        return all(ord(c) in cps for c in ud.normalize("NFC", text))

    size = cfg.get("size", 64)
    built_cps = cmap_of(font)
    orig_cps = cmap_of(original) if (original and original.is_file()) else None
    rows = []
    for case, label in (("lower", "lc"), ("upper", "UC")):
        pairs = cfg.get(case) or []
        text = "   ".join((own if has(built_cps, own) else "") + added for own, added in pairs)
        rows.append((font, f"Style pairs ({label})", size, text, None))
    if orig_cps is not None:
        for case, label in (("lower", "lc"), ("upper", "UC")):
            owns = list(dict.fromkeys(own for own, _added in cfg.get(case) or [] if has(orig_cps, own)))
            if owns:
                rows.append((original, f"Original marks ({label})", size, "   ".join(owns), None))
    seen = set()
    for kind, key, cap in (("STYLE", "style_mismatches", 8), ("style?", "style_advisory", 5)):
        shown = 0
        for code, case, detail in gates.get(key) or []:
            text = sample_for(code, case, detail)
            text = " ".join(t for t in text.split(" ") if not t or has(built_cps, t))
            if (kind, code, text) in seen or shown >= cap:
                continue
            seen.add((kind, code, text))
            shown += 1
            rows.append((font, f"{kind} {code} ({'UC' if case == 'upper' else 'lc'})", size, text, None))
    return rows


def neighbor_flag_rows(gates: dict, font: Path, set_name: str, size: int = 44) -> list:
    """Zoom rows for the tone marks that touch (TOUCH) or crowd (TIGHT / NATIVE) the letter beside them,
    each next to its untoned pair. `set_name` keeps every writing system in its own plate."""
    def bare(txt):
        return "".join(c for c in ud.normalize("NFD", txt) if not ud.combining(c))

    rows = []
    hard = [x for x in gates.get("neighbor_collisions") or [] if neighbor_set(x[0]) == set_name]
    soft = [x for x in gates.get("neighbor_advisory") or [] if neighbor_set(x[0]) == set_name]
    def pair_row(txt):
        return txt if bare(txt) == txt else f"{txt}   {bare(txt)}"  # an untoned pair (fi) has no other form

    for txt, gap in hard[:10]:
        rows.append((font, f"TOUCH gap {gap}u", size, pair_row(txt), None))
    for txt, gap, kind in soft[:6]:
        rows.append((font, f"{'NATIVE' if kind == 'native-overlap' else 'TIGHT'} gap {gap}u", size, pair_row(txt), None))
    return rows


def mark_flag_rows(gates: dict, font: Path, set_name: str, size: int = 44) -> list:
    """Zoom rows for the marks that stand beside or in their letter: the letter with the acute, then as it is drawn."""
    seen, rows = set(), []
    for feat, text, *_rest in gates.get("marks_misplaced") or []:
        if neighbor_set(text) != set_name or (feat, text) in seen:
            continue
        seen.add((feat, text))
        own = ud.normalize("NFC", ud.normalize("NFD", text)[:-1 if text[0] == "f" else 1] + "\u0301")
        rows.append((font, "MISPLACED" + ("" if feat == "default" else f" ({feat})"), size, f"{own}   {text}   {text}n", None if feat == "default" else feat))
    return rows[:10]


def prepare_evidence(font: Path, original: Path | None, dest: Path, deep_sweep: bool = False):
    specimens = json.loads(find_specimens_path().read_text(encoding="utf-8"))
    plates_cfg = specimens["plates"]

    gates = audit_font(font, original=original, deep_prefixes=deep_sweep)
    arch = inspect_architecture(font, gates["monospace_cell"])

    # Style of the added marks against the font's own marks of the same case (needs the original)
    gates["style_checked"] = False
    gates["style_mismatches"], gates["style_advisory"] = [], []
    gates["style_compared"], gates["style_not_compared"] = [], []
    if original and original.is_file():
        try:
            style = style_audit(font, original)
            gates["style_checked"] = True
            for key in ("style_mismatches", "style_advisory", "style_compared", "style_not_compared"):
                gates[key] = style[key]
            dest.mkdir(parents=True, exist_ok=True)
            (dest / "style.json").write_text(json.dumps(style, ensure_ascii=False, indent=1), encoding="utf-8")
        except Exception as exc:  # must not stop the other gates; compute_hard_failures() reports it
            gates["style_error"] = repr(exc)

    # Place of every tone mark on every letter against the font's own accents (mark_place.py). Hard: "marks_misplaced"
    # lists [feature or "default", cluster, input order, unplaced / beside / into / spaced / joined / uneven / aside / ink / shifted, tone / dot / dots below, em sideways, em in height].
    gates["marks_checked"] = False
    gates["marks_misplaced"] = []
    try:
        place = mark_place_check(font, original=original if original and original.is_file() else None)
        gates["marks_checked"] = True
        gates["marks_misplaced"] = place["faults"]
        gates["marks_advisory"] = place["unwritten"] + place["low"] + place["slight"]
        gates["marks_not_measured"] = [f"{t} ({f})" if f else t for f, t, _why in place["unmeasured"]]
    except Exception as exc:  # must not stop the other gates; compute_hard_failures() reports it
        gates["marks_error"] = repr(exc)

    # White before the raised n / N against the white between the font's ordinary letters (sup_near.py).
    # Advisory: "raised_n_far" lists [text, group, em over the aim, white in em]; "raised_n_touch" lists
    # [text, group, white in em, em to the right that clears it]; "raised_n_loose" lists [text, group] where a
    # mark between the letter and the raised letter hangs on the advance (no anchor). Fixed-pitch fonts are not listed.
    gates["raised_n_checked"] = False
    gates["raised_n_far"] = []
    gates["raised_n_touch"] = []
    gates["raised_n_loose"] = []
    if raised_n_check is not None:
        try:
            near = raised_n_check(font)
            gates["raised_n_checked"] = True
            gates["raised_n_white"] = near["groups"]
            gates["raised_n_fixed_pitch"] = bool(near["mono"])
            gates["raised_n_far"] = [] if near["mono"] else near["far"][:40]
            gates["raised_n_touch"] = [] if near["mono"] else near.get("touch", [])[:40]
            gates["raised_n_loose"] = [] if near["mono"] else near.get("loose", [])[:40]
            gates["raised_n_ruled"] = bool(near.get("ruled"))
            # the lists above are cut at 40 rows each; these are the full numbers
            gates["raised_n_counts"] = {k: 0 if near["mono"] else len(near.get(k, [])) for k in ("far", "touch", "loose")}
        except Exception as exc:
            gates["raised_n_error"] = repr(exc)

    # White between o / O and the dot above right that is drawn beside it (dot_near.py), against what type designers
    # keep there. Advisory: "dot_far" lists [glyph, white in em, em over the aim, white in em that dot_near.py --out
    # would leave]; "dot_held" lists [glyph, white in em, what keeps the dot off: mark, stroke, centre, hull, most];
    # "dot_touch" lists [glyph, white in em] where less than 0.02 em is left. Only glyphs that draw the dot are measured.
    gates["dot_checked"] = False
    gates["dot_far"] = []
    gates["dot_held"] = []
    gates["dot_touch"] = []
    if dot_check is not None:
        try:
            dots = dot_check(str(font))
            gates["dot_checked"] = True
            gates["dot_has"] = bool(dots["has_dot"])
            gates["dot_forms"] = dots["forms"]
            gates["dot_judged"] = dots["judged"]
            gates["dot_own_rule"] = dots["own_rule"]
            gates["dot_aim"] = dots["aim"]
            gates["dot_fixed_pitch"] = bool(dots["mono"])
            gates["dot_plain"] = dots["plain"]
            gates["dot_far"] = dots["far"][:40]
            gates["dot_held"] = dots["held"][:40]
            gates["dot_touch"] = dots["touch"][:40]
            # the lists above are cut at 40 rows each; these are the full numbers
            gates["dot_counts"] = {k: len(dots[k]) for k in ("far", "held", "touch")}
        except Exception as exc:
            gates["dot_error"] = repr(exc)

    # Running text (text_check.py) and Apple's engine (apple_check.py).  The lists are explained in the docstrings of the two tools; they are cut at
    # 40 rows each, "counts" has the full numbers.  text_faults() says which of them are hard.
    for key, tool, args in (("text", text_check, (font, original if original and original.is_file() else None)), ("apple", apple_check, (font,))):
        if tool is None:
            gates[key] = {"checked": False, "why": f"{key}_check.py is not part of this package"}
            continue
        try:
            found = tool.check(*args)
            found["counts"] = {k: len(v) for k, v in found.items() if isinstance(v, list)}
            if key == "text":  # the worst first, before the lists are cut
                found["checked"], found["under"] = True, tool.UNDER
                found["hyphen_under"].sort(key=lambda x: x[1])
            else:
                found["hard"] = tool.HARD
                if found["checked"]:
                    found["marks"].sort(key=lambda x: -max(abs(x[2]), abs(x[3])))
                    found["white"].sort(key=lambda x: -abs(x[1]))
            gates[key] = {k: v[:40] if isinstance(v, list) else v for k, v in found.items()}
        except Exception as exc:  # must not stop the other gates; compute_hard_failures() reports it
            gates[key] = {"checked": False, "error": repr(exc)}

    images = []
    image_dims = {}
    rows_meta = {}

    def build_plate(name: str, row_specs: list[tuple[Path, str, int, str, str | None]]):
        out_p = dest / f"{name}.png"
        w, h = render_annotated_plate(out_p, row_specs)
        images.append(out_p)
        image_dims[out_p.name] = [w, h]
        rows_meta[out_p.name] = [f"{lbl}: {txt}" for _, lbl, _, txt, _ in row_specs]

    # Plate 1: All POJ letters, digraphs, bases & donor reference
    p1_cfg = plates_cfg["01-alphabet"]
    p1_specs = [(font, r["label"], p1_cfg["size"], r["text"], None) for r in p1_cfg["rows"]]
    if original and original.is_file():
        for r in p1_cfg["original_rows"]:
            p1_specs.append((original, r["label"], p1_cfg["size"], r["text"], None))
    p1_specs += style_rows(font, original, gates, p1_cfg.get("style_pairs"))
    build_plate("01-alphabet", p1_specs)

    # Plate 2: Every tone-bearing letter across all tone variants (lc & UC)
    p2_cfg = plates_cfg["02-tone-variants"]
    build_plate("02-tone-variants", [(font, r["label"], p2_cfg["size"], r["text"], None) for r in p2_cfg["rows"]])

    # Plate 3: Enlarged & reading-size spotlight on o͘ / O͘ and ⁿ / ᴺ spacing
    p3_cfg = plates_cfg["03-spotlight-ou-nasal"]
    p3_specs = []
    for sec in p3_cfg["sections"]:
        for r in sec["rows"]:
            p3_specs.append((font, r["label"], sec["size"], r["text"], None))
    if arch["monospace_cell"]:
        for r in p3_cfg["monospace_rows"]:
            p3_specs.append((font, r["label"], 36, r["text"], None))
    build_plate("03-spotlight-ou-nasal", p3_specs)

    # Plate 4: Combined-Unicode POJ dictionary words & spacing clusters
    p4_cfg = plates_cfg["04-combined-words"]
    p4_specs = []
    base_label_map = {"o\u0358": "ou", "o\u0324": "o-dotbelow", "u\u0324": "u-dotbelow"}
    for entry in p4_cfg["matrix"]:
        line = "   ".join(s["text"] for s in entry["samples"])
        b_lbl = base_label_map.get(ud.normalize("NFD", entry["base"]), entry["base"])
        p4_specs.append((font, f"Words ({b_lbl})", p4_cfg["size"], line, None))
    for r in p4_cfg["extra_rows"]:
        p4_specs.append((font, r["label"], p4_cfg["size"], r["text"], None))
    build_plate("04-combined-words", p4_specs)

    # Plate 5: NFC vs NFD vs dot-first / tone-first visual & advance equivalence
    def normalization_specs(strings, size):
        specs = []
        for idx, s in enumerate(strings, 1):
            nfd = ud.normalize("NFD", s)
            nfc = ud.normalize("NFC", s)
            df = re.sub("([\u0300-\u030d])\u0358", "\u0358\\1", nfd)
            tf = re.sub(
                "([ouOU])\u0324([\u0300-\u030d])",
                lambda m: ud.normalize("NFC", m.group(1) + m.group(2)) + "\u0324",
                nfd,
            )
            specs.append((font, f"#{idx} NFC", size, nfc, None))
            specs.append((font, f"#{idx} NFD", size, nfd, None))
            if df != nfd:
                specs.append((font, f"#{idx} dot-first", size, df, None))
            if tf != nfd:
                specs.append((font, f"#{idx} tone-first", size, tf, None))
        return specs

    p5_cfg = plates_cfg["05-normalization"]
    build_plate("05-normalization", normalization_specs(p5_cfg["strings"], p5_cfg["size"]))

    # Plate 6: Connected sentences, letter/word spacing, line-wrap & Han-Lo
    p6_cfg = plates_cfg["06-sentences"]
    p6_specs = []
    for sec in p6_cfg["sections"]:
        for r in sec["rows"]:
            p6_specs.append((font, r["label"], sec["size"], r["text"], None))
    if arch["has_cjk"]:
        for r in p6_cfg["hanlo_rows"]:
            p6_specs.append((font, r["label"], 22, r["text"], None))
    build_plate("06-sentences", p6_specs)

    # Plate 7: OpenType feature variants & context sweeps
    p7_cfg = plates_cfg["07-features"]
    p7_specs = [(font, "default", p7_cfg["size"], p7_cfg["sample"], None)]
    for tag in gates["features"]:
        p7_specs.append((font, f"feat: {tag}", p7_cfg["size"], p7_cfg["sample"], tag))
    prioritized_flags = sorted(
        gates["context_sweep_flags"],
        key=lambda x: (0 if x[0] == "default" else 1, x[0], x[1], x[2]),
    )
    for feat, txt, reason in prioritized_flags[:12]:
        farg = None if feat == "default" else feat
        p7_specs.append((font, f"FLAG {feat} ({reason})", 40, txt, farg))
    if not gates["features"]:
        p7_specs.append((font, "double-hyphen check", p7_cfg["size"], "siá--lo̍h-lâi  chē--ê  chhui--loeh  o̍h--o͘h", None))
    p7_specs += mark_flag_rows(gates, font, "poj") + neighbor_flag_rows(gates, font, "poj") + text_flag_rows(gates, font, "poj")
    build_plate("07-features", p7_specs)

    # Plates 8-10: separate test sets (special POJ, KPL, PFS), only what differs from POJ
    for name, cfg in plates_cfg.items():
        if "set" not in cfg:
            continue
        specs = [(font, r["label"], sec["size"], r["text"], None) for sec in cfg["sections"] for r in sec["rows"]]
        if arch["has_cjk"]:
            specs += [(font, r["label"], 22, r["text"], None) for r in cfg.get("hanlo_rows", [])]
        if arch["monospace_cell"]:
            specs += [(font, r["label"], 36, r["text"], None) for r in cfg.get("monospace_rows", [])]
        specs += normalization_specs(cfg["strings"], cfg["strings_size"])
        for tag in gates["features"]:
            specs.append((font, f"feat: {tag}", p7_cfg["size"], cfg["feature_sample"], tag))
        specs += mark_flag_rows(gates, font, cfg["set"]) + neighbor_flag_rows(gates, font, cfg["set"]) + text_flag_rows(gates, font, cfg["set"])
        if original and original.is_file():
            specs += [(original, r["label"], 36, r["text"], None) for r in cfg.get("original_rows", [])]
        build_plate(name, specs)

    gates["hard_failures"] = compute_hard_failures(gates)
    gates["has_hard_failures"] = bool(gates["hard_failures"])

    issues_meta = {
        it["id"]: {
            "id": it["id"],
            "slug": it["slug"],
            "title": it["title"],
            "plates": it["plates"],
            "check": it["check"][0],
            "fix": it["fix"][0],
            "samples": it["samples"],
        }
        for it in specimens["issues"]
    }

    meta = {
        "schema_version": 2,
        "candidate_path": str(font.resolve()),
        "font": font.name,
        "sha256": digest(font),
        "original": original.name if (original and original.is_file()) else None,
        "original_sha256": digest(original) if (original and original.is_file()) else None,
        "instance": "default",
        "renderer": "HarfBuzz",
        "architecture": arch,
        "features": gates["features"],
        "deterministic_gates": gates,
        "issues_meta": issues_meta,
        "images": [p.name for p in images],
        "image_titles": {f"{k}.png": v["title"] for k, v in plates_cfg.items()},
        "image_dimensions": image_dims,
        "image_hashes": {p.name: digest(p) for p in images},
        "rows": rows_meta,
    }
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "evidence.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta, images


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--original", type=Path, help="Original font file or directory for donor comparison")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--deep", action="store_true")
    args = parser.parse_args()

    folder = args.input.is_dir()
    candidates = sorted(args.input.rglob("*")) if folder else [args.input]
    candidates = [p for p in candidates if p.is_file() and p.suffix.lower() in {".otf", ".ttf"}]
    if not candidates:
        parser.error("No TTF or OTF files found.")
    if args.original and not args.original.exists():
        parser.error(f"--original path does not exist: {args.original}")
    if folder and args.original and not args.original.is_dir():
        parser.error("For a folder input, supply an original directory with matching relative paths.")

    if args.original and args.original.is_dir():
        # without its original a face loses the style and lost-feature gates: never let that pass unnoticed
        lost = [r for r in ((f.relative_to(args.input) if folder else Path(f.name)) for f in candidates)
                if not (args.original / r).is_file()]
        if lost:
            parser.error(f"No original in {args.original} for: {', '.join(map(str, lost))}")

    for font in candidates:
        rel = font.relative_to(args.input) if folder else Path(font.name)
        orig = (args.original / rel) if (args.original and args.original.is_dir()) else args.original
        dest = args.out / rel
        dest.mkdir(parents=True, exist_ok=True)
        prepare_evidence(font, orig, dest, deep_sweep=args.deep)
        print(dest / "evidence.json")


if __name__ == "__main__":
    main()
