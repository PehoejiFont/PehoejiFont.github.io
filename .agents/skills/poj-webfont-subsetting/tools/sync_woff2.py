#!/usr/bin/env python3
"""
sync_woff2.py — Encode full or subsetted POJ & Pha̍k-fa-sṳ WOFF2 webfonts once,
verify semantic table parity and HarfBuzz shaping equivalence across NFC/NFD/dot-first/tone-first,
and atomically copy the exact single verified WOFF2 to --out and all --mirror targets.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import unicodedata as ud
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory

from fontTools.ttLib import TTFont
import uharfbuzz as hb

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
from context_sweep import MANDATORY_CPS

EXACT_KEY_TABLES = ("cmap", "CFF ", "hmtx", "GSUB", "GPOS", "GDEF", "COLR", "CPAL")
PRESENCE_TABLES = ("CFF2", "fvar", "gvar", "SVG ", "vmtx", "vhea")

POJ_VERIFY_STRINGS = [
    "Lán hăn-tó͘-luh hōaⁿ ho͘ tiâu, iû-mn̂g chhui--loeh, kóaⁿ-kín tâng-chê lâi o̍h--o͘h!",
    "O͘ Ó͘ Ò͘ Ô͘ Ō͘ Ŏ͘ Ő͘ O̊͘ O̍͘  o͘ ó͘ ò͘ ô͘ ō͘ ŏ͘ ő͘ o̊͘ o̍͘",
    "a̍ e̍ i̍ o̍ u̍ m̍ n̍ y̍  A̍ E̍ I̍ O̍ U̍ M̍ N̍ Y̍  ĭ Ĭ i̋ I̋ ⁿ ᴺ ı ȷ",
    "kŏ̤ Ŏ̤ O̤̍ ṳ̂iⁿ Ṳ̍  Pha̍k-fa-sṳ fû fù fú fu fů fuk fu̍k sṳ̂ sṳ̀ sṳ́ sṳ sṳ̊ sṳt sṳ̍t fi̍t fi̊ ŷ ỳ ý ȳ ẙ y̍",
    "á à â ā ă å Á À Â Ā Ă Å é è ê ē ĕ É È Ê Ē Ĕ í ì î ī Í Ì Î Ī ó ò ô ō ŏ ő Ó Ò Ô Ō Ŏ Ő ú ù û ū ŭ ů ű Ú Ù Û Ū Ŭ Ů Ű Ý Ỳ Ŷ Ȳ ḿ Ḿ ń Ń ǹ Ǹ",
    # Explicit NFD, IME dot-first, and tone-first shaping sequences
    ud.normalize("NFD", "kō͘ hōaⁿ Khak-si̍t sṳ̊ sṳ̍t fi̍t fi̊"),
    "o\u0358\u0301 O\u0358\u0304 u\u030a\u0324 \u016f\u0324 o\u030d\u0324",
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def atomic_copy_bytes(data: bytes, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = None
    try:
        with NamedTemporaryFile(mode="wb", dir=dst.parent, delete=False) as f:
            tmp_path = Path(f.name)
            f.write(data)
        os.chmod(tmp_path, 0o644)
        tmp_path.replace(dst)
    except BaseException:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
        raise


def shape_signature(hb_font: hb.Font, text: str):
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(hb_font, buf, {})
    notdefs = sum(1 for info in buf.glyph_infos if info.codepoint == 0)
    positions = [(pos.x_advance, pos.x_offset, pos.y_offset) for pos in buf.glyph_positions]
    return notdefs, positions


def glyf_semantic_equal(sf: TTFont, df: TTFont) -> bool:
    """Compare glyf tables semantically so WOFF2 padding differences (1 vs 4 bytes) never false-fail."""
    if sf.getGlyphOrder() != df.getGlyphOrder():
        return False
    sg, dg = sf["glyf"], df["glyf"]
    for gn in sf.getGlyphOrder():
        a, b = sg[gn], dg[gn]
        if a.numberOfContours != b.numberOfContours:
            return False
        if a.numberOfContours > 0:
            if list(a.coordinates) != list(b.coordinates) or list(a.flags) != list(b.flags) or list(a.endPtsOfContours) != list(b.endPtsOfContours):
                return False
        elif a.numberOfContours == -1:
            ac = [(c.glyphName, getattr(c, "x", None), getattr(c, "y", None), getattr(c, "transform", None)) for c in a.components]
            bc = [(c.glyphName, getattr(c, "x", None), getattr(c, "y", None), getattr(c, "transform", None)) for c in b.components]
            if ac != bc:
                return False
    return True


def build_and_verify_woff2(
    src_font: Path,
    out_woff2: Path,
    mirrors: list[Path] | None = None,
    subset_text: Path | None = None,
    unicodes: str | None = None,
    allow_partial: bool = False,
    allow_source_gaps: bool = False,
) -> dict:
    src_font = src_font.resolve()
    out_woff2 = out_woff2.resolve()
    if not src_font.is_file():
        raise FileNotFoundError(f"Source font not found: {src_font}")
    if subset_text is not None:
        subset_text = subset_text.resolve()
        if not subset_text.is_file():
            raise FileNotFoundError(f"Subset --text-file not found: {subset_text}")
    if unicodes is not None and not unicodes.strip():
        raise ValueError("--unicodes must not be empty")

    is_subset = bool(subset_text is not None or unicodes is not None)

    with TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        staged_woff2 = tmp_dir / out_woff2.name

        if is_subset:
            cmd = [
                sys.executable, "-m", "fontTools.subset", str(src_font),
                f"--output-file={staged_woff2}",
                "--flavor=woff2",
                "--layout-features=*",
            ]
            if subset_text is not None:
                cmd.append(f"--text-file={subset_text}")
            if unicodes is not None:
                cmd.append(f"--unicodes={unicodes}")
            try:
                subprocess.run(cmd, check=True, capture_output=True, text=True, encoding="utf-8", errors="replace")
            except subprocess.CalledProcessError as exc:
                detail = (exc.stderr or exc.stdout or "").strip()
                raise RuntimeError(f"fontTools.subset failed (exit {exc.returncode}): {detail}") from exc
        else:
            ft = TTFont(str(src_font), recalcBBoxes=False, recalcTimestamp=False)
            ft.flavor = "woff2"
            ft.save(str(staged_woff2))
            ft.close()

        # Decode staged WOFF2 back to SFNT and verify before touching --out or --mirror
        decoded = tmp_dir / "decoded.ttf"
        wf = TTFont(str(staged_woff2), recalcBBoxes=False, recalcTimestamp=False)
        wf.flavor = None
        wf.flavorData = None
        wf.save(str(decoded))
        wf.close()

        sf = TTFont(str(src_font), recalcBBoxes=False, recalcTimestamp=False)
        df = TTFont(str(decoded), recalcBBoxes=False, recalcTimestamp=False)
        mismatched_tables = []
        if not is_subset:
            for tbl in EXACT_KEY_TABLES:
                if (tbl in sf) != (tbl in df):
                    mismatched_tables.append(tbl)
                elif tbl in sf and sf.getTableData(tbl) != df.getTableData(tbl):
                    mismatched_tables.append(tbl)
            if ("glyf" in sf) != ("glyf" in df):
                mismatched_tables.append("glyf")
            elif "glyf" in sf and not glyf_semantic_equal(sf, df):
                mismatched_tables.append("glyf")
            for tbl in PRESENCE_TABLES:
                if (tbl in sf) != (tbl in df):
                    mismatched_tables.append(tbl)
        else:
            for tbl in ("cmap", "hmtx"):
                if tbl not in df:
                    mismatched_tables.append(tbl)
            for tbl in ("GSUB", "GPOS", "GDEF"):
                if (tbl in sf) and (tbl not in df):
                    mismatched_tables.append(f"dropped:{tbl}")

        decoded_cmap = df.getBestCmap() or {}
        sf.close()
        df.close()

        src_hb = hb.Font(hb.Face(src_font.read_bytes()))
        dec_hb = hb.Font(hb.Face(decoded.read_bytes()))

        verify_strings = list(POJ_VERIFY_STRINGS)
        source_cmap = TTFont(str(src_font), lazy=True).getBestCmap() or {}
        source_gaps = []
        if allow_source_gaps:
            # Full fonts that knowingly lack out-of-scope codepoints (Hakka/KPL extras, U+0237, U+030A...):
            # do not demand what the SOURCE itself lacks, and skip verify strings the SOURCE cannot shape.
            # Every other check (table parity, glyf equality, shaping parity) still applies.
            source_gaps = [f"U+{cp:04X}" for cp in MANDATORY_CPS if cp not in source_cmap]
            verify_strings = [s for s in verify_strings if shape_signature(src_hb, s)[0] == 0]
        if allow_partial and is_subset:
            # On partial/CJK-only slices, verify only strings whose codepoints are in the subset cmap
            verify_strings = [
                s for s in verify_strings
                if all(ord(c) in decoded_cmap or c.isspace() for c in s)
            ]
        if subset_text is not None:
            txt_sample = subset_text.read_text(encoding="utf-8").strip()
            if txt_sample:
                verify_strings.append(txt_sample)

        nd = 0
        shaping_diffs = []
        for s in verify_strings:
            src_nd, src_pos = shape_signature(src_hb, s)
            dec_nd, dec_pos = shape_signature(dec_hb, s)
            nd += dec_nd
            if src_nd == 0 and dec_pos != src_pos:
                shaping_diffs.append(s[:40])

        missing_mandatory = []
        if not (allow_partial and is_subset):
            missing_mandatory = [
                f"U+{cp:04X}" for cp in MANDATORY_CPS
                if cp not in decoded_cmap and not (allow_source_gaps and cp not in source_cmap)
            ]

        if mismatched_tables or nd or shaping_diffs or missing_mandatory:
            raise RuntimeError(
                f"WOFF2 verification failed: mismatched_tables={mismatched_tables}, "
                f"notdef={nd}, shaping_diffs={shaping_diffs}, missing_mandatory={missing_mandatory[:10]}"
            )

        woff2_bytes = staged_woff2.read_bytes()
        h_out = hashlib.sha256(woff2_bytes).hexdigest()

        # Commit --out and deduplicated --mirror targets atomically
        atomic_copy_bytes(woff2_bytes, out_woff2)
        seen_targets = {out_woff2}
        synced_mirrors = []
        for m in (mirrors or []):
            m_res = m.resolve()
            if m_res in seen_targets:
                continue
            if m_res.exists() and os.path.samefile(out_woff2, m_res):
                seen_targets.add(m_res)
                continue
            atomic_copy_bytes(woff2_bytes, m_res)
            if sha256(m_res) != h_out:
                raise RuntimeError(f"Mirror hash mismatch after write: {m_res}")
            seen_targets.add(m_res)
            synced_mirrors.append(str(m_res))

        report = {
            "source": str(src_font),
            "output": str(out_woff2),
            "size_bytes": len(woff2_bytes),
            "sha256": h_out,
            "is_subset": is_subset,
            "mismatched_tables": mismatched_tables,
            "poj_notdef_count": nd,
            "shaping_diffs": shaping_diffs,
            "missing_mandatory_count": len(missing_mandatory),
            "source_gaps_allowed": source_gaps,
            "mirrors": synced_mirrors,
            "ok": True,
        }
        return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--mirror", action="append", type=Path, default=[])
    parser.add_argument("--text-file", type=Path)
    parser.add_argument("--unicodes")
    parser.add_argument("--allow-partial", action="store_true", help="Allow partial/CJK-only slices without full POJ repertoire")
    parser.add_argument("--allow-source-gaps", action="store_true",
                        help="Full fonts only: accept mandatory codepoints the SOURCE font itself lacks (out-of-scope gaps); "
                             "they are listed in source_gaps_allowed")
    args = parser.parse_args()
    rep = build_and_verify_woff2(
        args.source,
        args.out,
        mirrors=args.mirror,
        subset_text=args.text_file,
        unicodes=args.unicodes,
        allow_partial=args.allow_partial,
        allow_source_gaps=args.allow_source_gaps,
    )
    print(json.dumps(rep, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
