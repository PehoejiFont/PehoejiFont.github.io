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
- Draw `uni0358` (`U+0358`), `uni030D` (`U+030D`, plus `.case`), `uni030A` (hollow ring `U+030A` with open interior counter), `uni207F` (`ⁿ`), `uni1D3A` (`ᴺ`), `uni0324` (`U+0324` for `o̤/O̤/ṳ/Ṳ`), `dotlessi`/`uni0237`, `y/Y` tones (`ŷ ỳ ý ȳ ẙ y̍` / `Ŷ Ỳ Ý Ȳ Y̊ Y̍`), and all missing mandatory precomposed letters using the family's native dots, stems, and superior proportions; draw each mark like the family's own accents of the same case (capital accents drawn in two lines or at a larger size need `.case` marks drawn the same way).
- Wire `Soft_Dotted` substitution (`UseMarkFilteringSet @TopMarks` including `U+030A`) and longest-first `ccmp` ligatures at **`GSUB LookupList[0..2]` ahead of `liga`** (so `i + U+030D`/`U+030A` composes before `liga` turns `f + i` into `fi`) covering **NFC**, **NFD**, **IME dot-first**, and **tone-first** (`ů/ú + U+0324` and decomposed `u + tone + U+0324`) mark orders, plus contextual `.case` mark swaps inside mandatory `ccmp`.
- Add `GPOS` `mark` (`top`, `topright`, `bottom` on all uncovered bases, toned `ó..ő / Ó..Ő`, `.case` marks, and stylistic/small-cap alternates while preserving native hand-tuned anchors), `mkmk`, `IgnoreMarks` `PairPos` kerns around `ⁿ` and `ᴺ`, and positive pair kerns wherever a tone mark touches the letter beside it (`j + ī`, `T + ī`, `f + ì`).

### Path B — Single-pass binary build (`.ttf` / `.otf`)
Run the bundled builder using a Python 3.10+ environment with `fontTools` and `uharfbuzz` (e.g. a project `.venv/bin/python`):

```sh
python3 <SKILL_DIR>/tools/build_poj.py BACKUP_FONT --out OUTPUT_FONT --report build.json
```

`build_poj.py` logs detected architecture, stem width, slant, and features in `build.json` and automatically instantiates variable fonts at `wght=400` (pass `--instance wght=700` etc. for other coordinates). Checked against a variable original that has `rvrn`, such an instance is reported as `lost_original_features: GSUB:rvrn`: the instancer has already applied that feature, so confirm it and say so instead of repairing it. CID-keyed CFF OTFs (`ROS`/`FDSelect`) require Path A source editing or prior conversion to TTF/name-keyed OTF. For targeted repairs from a Stage 2 finding, write a standalone idempotent `fontTools` fix script that reads the prior snapshot and writes a fresh `OUTPUT_FONT`.

Before that, the builder runs `style_fit.py`: it measures the acute, grave, tilde and dot accent the source font draws for lowercase and for capitals and redraws an added tone-8 bar, macron, breve, double acute, `U+0358` dot or `U+0324` dots that differ in line count (double-line capital accents), weight, capital size class, height band or dot shape (`build.json` → `style_fit`: `changed`, and `left` for what must be drawn by hand; `--no-style-fit` switches it off). Check the result, or any already built font, against its original:

```sh
python3 <SKILL_DIR>/tools/style_check.py OUTPUT_FONT --original BACKUP_FONT --out style.json
python3 <SKILL_DIR>/tools/style_fit.py BUILT_FONT OUTPUT_FONT --original BACKUP_FONT --report style_fit.json
```

`style_mismatches` must be empty before the font goes to review: draw what `style_fit.py` could not (textured, pixel, outlined and shadowed faces, the weight of `ⁿ`/`ᴺ`) from the font's own acute, hyphen or dot outlines, never from a plain rectangle. For the tone-8 bar the bundled tool does this:

```sh
python3 <SKILL_DIR>/tools/bar_from_own.py BUILT_FONT OUTPUT_FONT BACKUP_FONT [--height 1.3] [--turn shear] [--lean DEG] [--fit trim]
python3 <SKILL_DIR>/tools/style_sheet.py OUTPUT_FONT --original BACKUP_FONT --out style-sheet.png
```

An empty `style_mismatches` does not end the style work. Open `style-sheet.png` (the original's own accents, the added marks, then own and added side by side, per case) and compare at that size: the measurements pass raised letters as bold as the letter, bars up to 2.4x the own acute, rods beside pen-cut accents and dots copied from a slash-shaped tittle, and a reader sees all of them. The knowledge file lists the hand techniques per mark and the faults a style repair itself introduces (bar variants left behind, new neighbour collisions, stale side bearings).

Known limits of `style_fit.py`: capitals that take the lowercase mark glyph through `GPOS` (no precomposed composite) cannot get their own drawing and are listed under `left`; CFF fonts (`.otf`) are checked but never fitted, so every style item there is hand work. The gate still flags both.

The last build step kerns tone marks clear of the letter beside them (`jī`, `Tī`, `fì`, `îⁿ`) and records it in `build.json` → `neighbor_clearance` (`kerned`, `left` with the reason each remaining pair was not kerned). To apply only that pass to an already built font:

```sh
python3 <SKILL_DIR>/tools/build_poj.py BUILT_FONT --out OUTPUT_FONT --neighbor-kerns-only --report kerns.json
```

After that the builder runs `finish.py`, the last pass: the dot of `o͘` in joined school hands, tone 6 (caron), the hyphen after `ⁿ`, ready-made letters for fonts without mark rules, and the order of the lookups for Apple's engine (`build.json` → `finish`; `--no-tone6` leaves tone 6 out, `--no-finish` the whole pass). It needs `shapely` and `skia-pathops`; without them only the kerning table and the lookup order are repaired, and the log says so under `skipped`. For a font that is already built:

```sh
python3 <SKILL_DIR>/tools/finish.py BUILT_FONT --out OUTPUT_FONT --original BACKUP_FONT
```

Any later patch that adds kerning or adjustment lookups has to call `mark_order.apply(font)` again before it saves: the mark lookups come last.

Pairs under `left` (`joined` scripts, `too-far`, `unresolved`, monospace) need the mark itself narrowed or moved; untoned `fi` is never respaced. Pass `--keep-native-overlaps` to leave designed overlaps (swash capitals) alone, or `--no-neighbor-kerns` to build without the pass.

## 3. Stage 1 completion criteria

Confirm all checks below pass before handing the font to Stage 2 visual reporting (`poj-font-design-guideline`):

1. **Mandatory coverage (`I-01`)**: All 89 mandatory POJ, Coastal, KPL, and Pha̍k-fa-sṳ codepoints in [`references/poj-knowledge-and-issues.md`](references/poj-knowledge-and-issues.md) Section 1 mapped.
2. **Metric & table integrity (`I-09`, `I-11`)**: `hmtx.lsb == glyf.xMin` on every touched/POJ `glyf` glyph; `vmtx` populated for every glyph on CJK fonts while preserving all existing Hanji glyphs unmodified; exact ASCII `cell_width` preserved on monospace fonts; `COLR` v0 composite layers mirrored (review `COLR` v1 / `SVG` / newly synthesized colour glyphs manually when present).
3. **OpenType preservation (`I-10`)**: `--` renders as two separate hyphens (`o̍h--o͘h`); `fi̍t` and `fi̊` compose ahead of native `fi` ligatures; all pre-existing `latn`/`DFLT` features survive; `smcp`/`c2sc`/`ss##`/`salt`/`fina` keep marks attached and `i` dotless.
4. **Deterministic sweep clean**: Run `python3 <SKILL_DIR>/tools/context_sweep.py OUTPUT_FONT --original BACKUP_FONT --out sweep.json` (`context_sweep.py` always exits `0`) and confirm `0/1 faces flagged` on stderr, all gate arrays empty (`missing_codepoints`, `normalization_failures`, `monospace_mismatches`, `lsb_mismatches`, `vmtx_missing_count == 0`, `lost_original_features`, `context_sweep_flags`, `neighbor_collisions`), and `double_hyphen_preserved: true`. `neighbor_collisions` lists tone marks that touch the letter beside them (`jī`, `Tī`, `chiū`, `īⁿ`): `build_poj.py` kerns these apart itself (`--neighbor-kerns-only` for an already built font); for the pairs it reports under `neighbor_clearance.left`, narrow or move the mark until the list is empty, and look at every `neighbor_advisory` pair at reading size.
5. **Every mark on its letter (`I-06`, `I-07`, `I-03`, `I-08`)**: Run `python3 <SKILL_DIR>/tools/mark_place.py OUTPUT_FONT --original BACKUP_FONT` and confirm `0 misplaced mark(s)`. It measures every tone on every letter, `M m N n Y y` and the small capitals and stylistic sets included, against the place of the font's own accents. A mark it names has no anchor there (or a wrong one): add it to the font's `mark` feature at that place. `uneven`, `aside`, `ink` and `shifted` name a mark that is higher, lower or further aside than the others: move that one only. `joined` (`fi̍t`) needs a lookup before the font's f and i joining instead (`I-05`).
6. **Style of the added marks (`I-06`, `I-03`, `I-04`)**: Run `style_check.py` as above (`context_sweep.py` does not include it) and confirm `0 style mismatch(es)`; judge by eye every `advisory` and `not compared` line, and then the style sheet of the face as a whole (`style_sheet.py`): a clean report is not a judgement of the drawing. Then run `dot_near.py OUTPUT_FONT`: it lists every glyph in which the dot of `o͘` / `O͘` stands further from its letter than type designers set it (about 0.05 em), those a tone mark or a stroke holds further off, and those where it touches; `dot_near.py OUTPUT_FONT --out FIXED_FONT` moves the dot to its letter, shortens the advance by what the dot gave up and keeps what follows clear. Look at `ho͘ kō͘ chó͘-sian sò͘-liōng hăn-tó͘-luh` before and after, in every tone (`o͘ ó͘ ò͘ ô͘ ō͘ o̍͘ ŏ͘`), and run it before `sup_near.py`, because the raised letter is measured from the dot. Then run `sup_near.py OUTPUT_FONT`: it lists every vowel after which `ⁿ` / `ᴺ` stands further off than the font's ordinary letters stand from each other, and every pair where it touches the letter before it; `sup_near.py OUTPUT_FONT --out FIXED_FONT` moves those by kerning (monospaced fonts are left alone). Look at `khòaⁿ siaⁿ-im sìⁿ-miâ SIAᴺ-IM` before and after.
7. **Running text (`I-03`–`I-07`)**: Run `python3 <SKILL_DIR>/tools/text_check.py OUTPUT_FONT --original BACKUP_FONT`. `hyphen_under`, `word_marks` and `tone6_beside` must be empty; judge the other lists by eye (dot of another shape or over the middle, raised letters of unequal weight, tone 6). After any change of the raised `n`, check `ⁿ` beside `F`, `T`, `f`, `Y` and after `o̤`, `ṳ` with their tones.
8. **Apple's engine (`I-06`)**: On a Mac, run `python3 <SKILL_DIR>/tools/apple_check.py OUTPUT_FONT` and confirm `worst` under 0.05 em. `not checked` (another system, no Swift compiler) is not a pass: say so in the report.
