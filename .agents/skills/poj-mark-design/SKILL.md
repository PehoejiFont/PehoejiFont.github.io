---
name: poj-mark-design
description: Add or repair Taigi POJ, Coastal, KPL, and Hakka Pha̍k-fa-sṳ glyphs and OpenType tables in font sources (.glyphs, .ufo, .designspace) or single-pass binary builds and targeted glyph/lookup repairs (.ttf, .otf). Use for Soft_Dotted swaps, ccmp/mark anchors, or fi-ligature LookupList ordering.
---

# Stage 1 · Add & Repair POJ & Pha̍k-fa-sṳ Font Support

Add complete Taigi Roman Orthography (**Pe̍h-ōe-jī / POJ** + Coastal + KPL Tone 9) and Hakka Roman Orthography (**Pha̍k-fa-sṳ**, Sixian & Hailu) support to an existing font, matching the parent font's exact stroke weight, slant, terminals, and OpenType architecture.

## 1. Preserve a backup snapshot

Copy the untouched input font to a backup path before writing edits so every build or patch script remains idempotent and re-runnable.

## 2. Build or repair POJ & Pha̍k-fa-sṳ support

### Path A — Editable font sources (`.glyphs`, `.ufo`, `.designspace`) or custom binary fixes
Read [`references/poj-knowledge-and-issues.md`](references/poj-knowledge-and-issues.md) first for the 89-codepoint mandatory repertoire and `I-01`–`I-11` invariants.

Measure native donors directly from the parent font: horizontal stem thickness at 50% height on `l`/`I`/`n`/`i` (ignoring serif feet), `post.italicAngle` (upright faces get strictly `0°` vertical `U+030D` bars), terminal roundness, `i` tittle contour, `sups` superior `n`, and existing `latn`/`DFLT` GSUB features (`smcp`, `c2sc`, `salt`, `swsh`, `titl`, `fina`, `ss01`–`ss20`, `cv01`–`cv99`).

Trace one working accented vowel through the family's normal build, then extend every master:
- Draw `uni0358` (`U+0358`), `uni030D` (`U+030D`, plus `.case`), `uni030A` (hollow ring `U+030A` with open interior counter), `uni207F` (`ⁿ`), `uni1D3A` (`ᴺ`), `uni0324` (`U+0324` for `o̤/O̤/ṳ/Ṳ`), `dotlessi`/`uni0237`, `y/Y` tones (`ŷ ỳ ý ȳ ẙ y̍` / `Ŷ Ỳ Ý Ȳ Y̊ Y̍`), and all missing mandatory precomposed letters using the family's native dots, stems, and superior proportions.
- Wire `Soft_Dotted` substitution (`UseMarkFilteringSet @TopMarks` including `U+030A`) and longest-first `ccmp` ligatures at **`GSUB LookupList[0..2]` ahead of `liga`** (so `i + U+030D`/`U+030A` composes before `liga` turns `f + i` into `fi`) covering **NFC**, **NFD**, **IME dot-first**, and **tone-first** (`ů/ú + U+0324` and decomposed `u + tone + U+0324`) mark orders, plus contextual `.case` mark swaps inside mandatory `ccmp`.
- Add `GPOS` `mark` (`top`, `topright`, `bottom` on all uncovered bases, toned `ó..ő / Ó..Ő`, `.case` marks, and stylistic/small-cap alternates while preserving native hand-tuned anchors), `mkmk`, `IgnoreMarks` `PairPos` kerns around `ⁿ` and `ᴺ`, and positive pair kerns wherever a tone mark touches the letter beside it (`j + ī`, `T + ī`, `f + ì`).

### Path B — Single-pass binary build (`.ttf` / `.otf`)
Run the bundled builder using a Python 3.10+ environment with `fontTools` and `uharfbuzz` (e.g. a project `.venv/bin/python`):

```sh
python3 <SKILL_DIR>/tools/build_poj.py BACKUP_FONT --out OUTPUT_FONT --report build.json
```

`build_poj.py` logs detected architecture, stem width, slant, and features in `build.json` and automatically instantiates variable fonts at `wght=400` (pass `--instance wght=700` etc. for other coordinates). CID-keyed CFF OTFs (`ROS`/`FDSelect`) require Path A source editing or prior conversion to TTF/name-keyed OTF. For targeted repairs from a Stage 2 finding, write a standalone idempotent `fontTools` fix script that reads the prior snapshot and writes a fresh `OUTPUT_FONT`.

The last build step kerns tone marks clear of the letter beside them (`jī`, `Tī`, `fì`, `îⁿ`) and records it in `build.json` → `neighbor_clearance` (`kerned`, `left` with the reason each remaining pair was not kerned). To apply only that pass to an already built font:

```sh
python3 <SKILL_DIR>/tools/build_poj.py BUILT_FONT --out OUTPUT_FONT --neighbor-kerns-only --report kerns.json
```

Pairs under `left` (`joined` scripts, `too-far`, `native-overlap`, monospace) need the mark itself narrowed or moved; pass `--no-neighbor-kerns` to build without the pass.

## 3. Stage 1 completion criteria

Confirm all checks below pass before handing the font to Stage 2 visual reporting (`poj-font-design-guideline`):

1. **Mandatory coverage (`I-01`)**: All 89 mandatory POJ, Coastal, KPL, and Pha̍k-fa-sṳ codepoints in [`references/poj-knowledge-and-issues.md`](references/poj-knowledge-and-issues.md) Section 1 mapped.
2. **Metric & table integrity (`I-09`, `I-11`)**: `hmtx.lsb == glyf.xMin` on every touched/POJ `glyf` glyph; `vmtx` populated for every glyph on CJK fonts while preserving all existing Hanji glyphs unmodified; exact ASCII `cell_width` preserved on monospace fonts; `COLR` v0 composite layers mirrored (review `COLR` v1 / `SVG` / newly synthesized colour glyphs manually when present).
3. **OpenType preservation (`I-10`)**: `--` renders as two separate hyphens (`o̍h--o͘h`); `fi̍t` and `fi̊` compose ahead of native `fi` ligatures; all pre-existing `latn`/`DFLT` features survive; `smcp`/`c2sc`/`ss##`/`salt`/`fina` keep marks attached and `i` dotless.
4. **Deterministic sweep clean**: Run `python3 <SKILL_DIR>/tools/context_sweep.py OUTPUT_FONT --original BACKUP_FONT --out sweep.json` (`context_sweep.py` always exits `0`) and confirm `0/1 faces flagged` on stderr, all gate arrays empty (`missing_codepoints`, `normalization_failures`, `monospace_mismatches`, `lsb_mismatches`, `vmtx_missing_count == 0`, `lost_original_features`, `context_sweep_flags`, `neighbor_collisions`), and `double_hyphen_preserved: true`. `neighbor_collisions` lists tone marks that touch the letter beside them (`jī`, `Tī`, `chiū`, `īⁿ`): `build_poj.py` kerns these apart itself (`--neighbor-kerns-only` for an already built font); for the pairs it reports under `neighbor_clearance.left`, narrow or move the mark until the list is empty, and look at every `neighbor_advisory` pair at reading size.
