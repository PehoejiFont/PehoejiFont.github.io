# Upstream pull request template

Use this body for every pull request that adds POJ to an upstream font. Replace each `<...>` before sending. The "What changed" numbers come from diffing the old and new font (see `tools/poj_shape_test.py` and the batch result files in `data/`).

Title: **Add Pe̍h-ōe-jī (POJ) support for Taigi**

---

## Summary

This adds the few characters needed to write Taigi in Pe̍h-ōe-jī (POJ), a Latin-script orthography used in Taiwan since 1865. The new marks are drawn from <Font>’s own glyphs so they match the design. Why we’re doing this, and how to review it: https://pehoejifont.github.io/maintainers.html

```diff
 cmap
+  U+0358  COMBINING DOT ABOVE RIGHT          o͘
+  U+030D  COMBINING VERTICAL LINE ABOVE      a̍
+  U+207F  SUPERSCRIPT LATIN SMALL LETTER N   ⁿ
+  U+1D3A  MODIFIER LETTER CAPITAL N          ᴺ
 glyphs
+  <N> new: o_uni0358, oacute_uni0358 … a_uni030D, i_uni030D (dotless) … and capitals
 GSUB ccmp
+  compose each POJ cluster typed as NFC, NFD, or with marks in reverse order
 GPOS mark / mkmk
+  anchors for U+0358 and U+030D
 GDEF
+  classes for the new marks and glyphs
```

Unchanged: outlines and advance widths of existing glyphs, kerning, vertical metrics, hinting, names, version, license.
Existing glyphs redrawn: <none | e.g. `uni207F`, sized for footnotes, too small for POJ>

Files changed: <fonts/ttf/Font-Regular.ttf>. If you build from `.glyphs` / `.ufo` sources, tell us and we’ll port the change there instead.

## Evidence

- **Before:** <specimen image of the original font: dot missing or misplaced>
  **After:** <specimen image from docs/img/…: NFC and NFD rows identical>
- HarfBuzz shaping test: **26/26** POJ clusters pass in both NFC and NFD (no `.notdef`, no stray marks).

## Merge Danger

**Door:** two-way

Additive change to the compiled font. Reverting the commit restores the previous file exactly.

**Blast Radius:** additive

Only text containing the new characters, or a redrawn glyph listed above, renders differently. All other text keeps the same glyphs and the same positions.
