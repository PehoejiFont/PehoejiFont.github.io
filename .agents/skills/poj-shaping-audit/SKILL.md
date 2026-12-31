---
name: poj-shaping-audit
description: Run fast CLI HarfBuzz shaping and table diagnostics on built TTF/OTF Taigi POJ & Hakka Pha̍k-fa-sṳ fonts. Use for cmap, normalization parity, fi-ligature, and feature-sweep checks during debugging or CI.
---

# Audit POJ & Pha̍k-fa-sṳ Shaping & Invariants

Diagnose Taigi POJ and Hakka Pha̍k-fa-sṳ rendering deterministically across Unicode input forms, OpenType GSUB/GPOS features, and font architecture tables.

Consult [`references/poj-knowledge-and-issues.md`](references/poj-knowledge-and-issues.md) when diagnosing flagged defects or checking gate-to-category mappings (`I-01`–`I-11`).

## 1. Run deterministic shaping & context × feature sweep

Execute against any built `.ttf` or `.otf` (using a Python 3.10+ environment with `fontTools` and `uharfbuzz`, e.g. a project `.venv/bin/python`):

```sh
python3 <SKILL_DIR>/tools/context_sweep.py FONT [--original ORIG_FONT] --out sweep.json [--deep]
```

`context_sweep.py` always exits `0`, prints `X/N faces flagged` to stderr, and writes `sweep.json` keyed by font stem (`{ "<stem>": { ... } }`), reporting `missing_codepoints`, `normalization_failures`, `normalization_warnings`, `double_hyphen_preserved`, `monospace_mismatches`, `lsb_mismatches`, `vmtx_missing_count`, `lost_original_features`, `context_sweep_flags`, and `neighbor_collisions` (a tone mark whose ink touches the letter beside it in a written pair such as `jī`, `Tī`, `chiū`, `īⁿ`; items are `[pair, gap in font units]`) (mapped to `I-01`–`I-11` per `references/poj-knowledge-and-issues.md` Section 4). Non-gating extras: `neighbor_advisory` (`tight`: a tone mark within 2.5% of the em of its neighbour; `native-overlap`: a touching pair whose neighbour already overlaps a plain `l` or `i`; review both at reading size), `context_sweep_advisory` (`inside-clear`: the mark is inside the base bbox but its rasterized ink is clear of the base and not enclosed on ≥3 sides — usually a swash/script loop; review visually, since a crowded mark can still be a defect) and `lsb_mismatches_other_count/_sample` (stale lsb on upstream non-POJ glyphs; with `--original`, any glyph new to the build is checked as hard `lsb_mismatches`).

To check only whether the added marks are drawn like the font's own (line count, weight, size class, dot shape, per case), run the style gate on its own; it prints each `MISMATCH` / `advisory` item to stderr and always exits `0`; marks it could not measure are listed as `not compared`, which is not a pass:

```sh
python3 <SKILL_DIR>/tools/style_check.py FONT --original ORIG_FONT --out style.json
```

To check whether every tone mark stands on its letter (tones on `A E I O U M N Y`, `o͘`, `o̤`, `ṳ`, `fi̍t`, small capitals and stylistic sets included), and in line with the font's other accents, run the mark place gate. A mark beside or in its letter, too high, too low or aside is a `FAULT`; with `--original`, marks that stand where the designer has them are not; coverage and normalization checks do not see it:

```sh
python3 <SKILL_DIR>/tools/mark_place.py FONT [--original ORIG_FONT] [--json]
```

To check what only shows in running text (the hyphen after `ⁿ`, marks on the forms a letter takes inside words, the dot and the raised letters, tone 6), and whether Apple's engine sets the text as HarfBuzz does (macOS with the Swift compiler; elsewhere it says `not checked`, which is not a pass):

```sh
python3 <SKILL_DIR>/tools/text_check.py FONT [--original ORIG_FONT] [--json]
python3 <SKILL_DIR>/tools/apple_check.py FONT [--json]
```

In `sweep.json`, `original_differs` means that the original is another version of the font: get the designer's file of the same version before you call a feature lost.

## 2. Generate visual plates & targeted zooms

When `sweep.json` flags a defect, shows `normalization_warnings`, or you need visual proof of spacing/style behavior (requires `Pillow` plus `hb-view`/`hb-shape` on `PATH`):

```sh
python3 <SKILL_DIR>/tools/prepare.py FONT [--original ORIG_FONT] --out WORK
```

For targeted inspection of a failing cluster under a specific feature, render a zoomed strip via `hb-view`:

```sh
hb-view FONT --font-size=96 --features=ss01 --margin=12 -o zoom.png "Khak-si̍t siaⁿ-im"
```

When comparing HarfBuzz against CoreText or DirectWrite, normalize test strings with **NFC** so `U+207F` (`ⁿ`) stays intact.

## 3. Completion criteria

1. Inspect `sweep.json` (checking all 9 gate fields plus `normalization_warnings`, the faults of `mark_place.py`, the tenth gate, and `style_mismatches` from `style_check.py`, the eleventh, whenever the original font is at hand, and the output of `text_check.py` and `apple_check.py`) and account for every flagged item.
2. Inspect rendered `prepare.py` plates (`01-alphabet.png`–`10-pfs.png`) or targeted `hb-view` zoom PNGs with your image-reading tool whenever defects or visual warnings are investigated.
3. Report every unresolved failure with its failing cluster, OpenType feature, gate field, and visual observation.
