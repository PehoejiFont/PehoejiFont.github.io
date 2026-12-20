---
name: poj-webfont-subsetting
description: Encode and verify Taigi POJ & Hakka Pha̍k-fa-sṳ WOFF2 webfonts, subsetted slices, unicode-range CSS, and mirror copies across browsers.
---

# Preserve POJ & Pha̍k-fa-sṳ in WOFF2 Webfonts & Subsets

Encode full or subsetted `.woff2` files cleanly while preserving Taigi POJ and Hakka Pha̍k-fa-sṳ shaping closure and keeping mirror copies byte-identical.

Consult [`references/poj-knowledge-and-issues.md`](references/poj-knowledge-and-issues.md) (Sections 1 & `I-11`) when diagnosing subset failures or planning `unicode-range` slices.

## 1. Build & verify a WOFF2 file

Run the bundled encoder and verifier using a Python 3.10+ environment with `fontTools`, `uharfbuzz`, and `brotli` (e.g. a project `.venv/bin/python`; add `lxml` when subsetting OpenType `SVG ` colour fonts):

- **Full webfont (Pure POJ `.ttf` / `.otf`)**:
  ```sh
  python3 <SKILL_DIR>/tools/sync_woff2.py SOURCE_FONT --out SITE/FONT.woff2 [--mirror FAMILY_REPO/FONT.woff2]
  ```
  Stages the encode, verifies table parity, all 89 mandatory POJ/Coastal/KPL/Pha̍k-fa-sṳ codepoints, and HarfBuzz shaping parity across NFC, NFD, dot-first, tone-first, `fi̍t`/`fi̊`, and `--`, then atomically writes the single verified `.woff2` to `--out` and every `--mirror`.

- **Subsetted webfont (Han-Lo CJK site subsets)**:
  ```sh
  python3 <SKILL_DIR>/tools/sync_woff2.py SOURCE_FONT --out SITE/FONT-subset.woff2 --text-file CHARS.txt \
    --unicodes "U+0020-024F,U+0250-02FF,U+0300-036F,U+1D00-1DBF,U+1E00-1EFF,U+2000-209F,U+25CC,U+3000-303F,U+FF01-FF5E"
  ```
  Retains `--layout-features='*'` and OpenType closure, verifying `GSUB`/`GPOS`/`GDEF` survival, `--text-file` zero `.notdef`, and HarfBuzz shaping parity. Include `U+FE00-FE0F,U+E0100-E01EF` when preserving IVS (`cmap` format 14) ruby fonts, and pass `--allow-partial` for CJK-only `unicode-range` slices that intentionally omit Latin/POJ. For a full (non-subset) font that knowingly lacks out-of-scope codepoints (e.g. U+0237, Hakka-only extras), pass `--allow-source-gaps`: mandatory codepoints absent from the SOURCE are not demanded and are listed in `source_gaps_allowed`; every other check still applies.

## 2. Verify served CSS & browser rendering

1. Keep the entire Latin + POJ/Pha̍k-fa-sṳ slice (`U+0020-024F, U+0250-02FF, U+0300-036F, U+1D00-1DBF, U+1E00-1EFF, U+2000-209F, U+25CC`) in a single `@font-face` `unicode-range` so base vowels (`o`, `O`, `u`, `i`, `y`) and combining marks (`U+0358`, `U+030D`, `U+030A`, `U+0324`) always resolve to the same `@font-face`.
2. Test positive CSS `letter-spacing` (e.g. `+0.14em`) to confirm `ccmp` keeps `o͘`, `Ó͘`, `i̍`, `fi̍t`, `fi̊`, `sṳ̊`, NFD `o + U+0301 + U+0358`, and `--` intact.
3. Verify the WOFF2 loads in a real browser (using your served page or a minimal local HTML harness declaring `@font-face { font-family: "TestPOJ"; src: url("FONT.woff2") format("woff2"); }`): confirm `document.fonts.check('16px "TestPOJ"')` is `true` via Playwright/Chrome DOM evaluation, then capture and inspect screenshots at `0em` and `+0.14em` tracking with your image-reading tool covering `o͘`, `O͘`, `i̍`, `i̋`, `ⁿ`, `ᴺ`, `o̤`, `ṳ`, `sṳ̊`, `fů`, `fi̍t`, `ŷ`, and `ẙ`.
