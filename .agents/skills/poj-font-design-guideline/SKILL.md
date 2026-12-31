---
name: poj-font-design-guideline
description: Generate a standalone 2-part offline HTML visual audit report and I-01..I-11 review for a built TTF/OTF Taigi POJ & Hakka Pha̍k-fa-sṳ font. Use when producing full 10-plate specimen reports, PojTofuTrap live benches, and repair prompts.
---

# Stage 2 · Visual POJ & Pha̍k-fa-sṳ Font Audit & 2-Part Report

Read [`references/poj-knowledge-and-issues.md`](references/poj-knowledge-and-issues.md) for the mandatory 89-codepoint repertoire (Section 1), failure taxonomy `I-01`–`I-11` (Section 3), and `review.json` schema (Section 4).

In the commands below, `<FACE>` is the font filename with extension (e.g. `Alice-Regular.ttf`) and `<STEM>` is the filename without extension (e.g. `Alice-Regular`).

## 1. Prepare Part 1 visual evidence & deterministic gates

Run the preparation script using a Python 3.10+ environment with `fontTools`, `uharfbuzz`, and `Pillow` (e.g. a project `.venv/bin/python`), plus `hb-view`, `hb-shape`, and `hb-subset` on `PATH`:

```sh
python3 <SKILL_DIR>/tools/prepare.py INPUT [--original ORIGINAL] --out WORK
```

For variable fonts, inspect the default instance and instantiate any non-default target instances (e.g. via `fontTools.varLib.instancer`) before passing them to `prepare.py`. `prepare.py` writes `WORK/<FACE>/evidence.json` and the 10 annotated HarfBuzz PNG plates (`01-alphabet.png` through `10-pfs.png`).

## 2. Inspect every plate visually (AI evaluation)

Open **all 10 PNG plates** (`01`–`07` POJ, then only the differences: `08` special POJ, `09` KPL, `10` PFS) with your image-reading tool and inspect `evidence.json["deterministic_gates"]`. Render targeted `hb-view` crops for any subtle warning or feature signal before deciding. Read the tone-mark/neighbour rows closely: plate `03` sets the reference pairs (`jī lī tī kī Jī Tī Kī Pî chiū lâi īⁿ`), and plates `07`–`10` end with one `TOUCH` / `TIGHT` / `NATIVE` zoom row for each pair the neighbour gate flagged and one `MISPLACED` row for each mark that stands beside or in its letter (gate `marks_misplaced`; the font's own acute on that letter is set first; `I-05` for `fi̍`, `I-07` on `m`/`n`, `I-03` for the `o͘` dot, `I-08` for the two dots below, else `I-06`). A mark that touches or visually merges with the letter beside it is an `I-06` issue (`I-04` beside `ⁿ`, `I-03` for the `o͘` dot, `I-07` on `m`/`n`).

**Judge the style case by case.** Always pass `--original`: plate `01` then ends with `Style pairs (lc)` and `Style pairs (UC)` (the font's own accent, then the added mark, pair by pair: `áa̍ àā âă ée̋ ėo͘ äo̤ nⁿ`), `Original marks (lc / UC)` from the untouched font, and one `STYLE <code>` / `style? <code>` zoom row per item of the style gate. Compare each added mark with the font's own accent of the **same case**, not with the stem: same number of parallel lines (a capital acute drawn as a double line needs a double-line `A̍` and `Ā`), same stroke weight, same size class (capital accents are often larger), same edge texture and terminals, the tone-8 bar inside the height band of that case's acute, the `o͘` dot the same kind of dot as `ė`. Judge also what the gate does not measure: a raised `ⁿ` / `ᴺ` as bold as the letter beside the font's own `ª`, a bar well over 1.5x the own acute, an even rod or pill beside pen-cut or brushed accents, a geometric U as breve in a hand-drawn face, a dot copied from a slash-shaped tittle, and a bar that differs from letter to letter within one case (`a̍ e̍ i̍ o̍ u̍ m̍ n̍`). `tools/style_sheet.py FONT --original ORIG --out sheet.png` gives the same comparison on one sheet when many faces are judged in a row (`--no-notes` for a reviewer who must not see the checker's lines, `--brief` for the reviewer's instructions). `evidence.json` also carries `raised_n_far`: the vowels after which `ⁿ` / `ᴺ` stands more than 0.05 em further off than the font's ordinary letters stand from each other (advisory, under `I-04`; empty for monospaced fonts, where the raised letter is centred in its cell by design), `raised_n_touch`: the pairs where the raised letter touches the letter before it, and `raised_n_loose`: the clusters in which a tone mark has no anchor on that form of its letter and hangs after it. `dot_far` lists the glyphs in which the dot of `o͘` / `O͘` stands more than 0.01 em further from the body of its letter than type designers set it (advisory, under `I-03`), `dot_held` those that a tone mark or a stroke keeps further off, and `dot_touch` those with less than 0.02 em left; a font whose dot is placed only by a mark rule is not measured, so judge `o͘ ó͘ ò͘ ô͘ ō͘ o̍͘ ŏ͘` by eye there: the dot belongs on the upper right corner of the letter, at one place in every tone, and `o͘` is no wider than `o`. Every `style_mismatches` item and every `STYLE` row is an issue (`I-06`; `I-03` for the dot, `I-04` for `ⁿ`/`ᴺ`); `style?` rows are yours to judge. A font can pass every position gate and still fail here. Without `--original` the style gate and the lost-feature gate do not run (the report shows `N/A`), and marks listed under `style_not_compared` were not checked either: say so in `limitations` and judge them by eye. The ring `U+030A` is never compared by the gate.

Two more gates look at running text. `deterministic_gates.text` holds the hyphen under `ⁿ`, marks inside words and carons beside their letter (hard, rows `HYPHEN under`, `MARK in word`, `TONE 6 beside`), and advice on the dot, the raised letters and tone 6 (rows that end in `?`). `deterministic_gates.apple` compares Apple's engine with HarfBuzz; `checked: false` means that nobody has looked, so write it under `limitations`.

Evaluate every category `I-01` through `I-11` against [`references/poj-knowledge-and-issues.md`](references/poj-knowledge-and-issues.md) Sections 1 & 3: record every `deterministic_gates` failure plus any visible plate defects within the mandatory scope as `"issue"` with a matching entry in `findings`.

## 3. Write `review.json` & compile the 2-part HTML report

Write `WORK/<FACE>/review.json` conforming to [`references/poj-knowledge-and-issues.md`](references/poj-knowledge-and-issues.md) Section 4, then compile (pass `--font` if `INPUT` moved since Step 1):

```sh
python3 <SKILL_DIR>/tools/report.py WORK/<FACE>/evidence.json WORK/<FACE>/review.json --out REPORTS/<STEM>.html [--font INPUT] [--rounds ROUNDS.json] [--scope SCOPE.json]
```

`--scope SCOPE.json` (optional) records an audit-scope decision instead of hand-editing evidence: keys `rule`, `out_of_scope_codepoints` (list or `"all"`), `out_of_scope_features`, `out_of_scope_chars`, and `visual_false_positives` (`{feature, text, reason, evidence}`, reason required; use feature `neighbor` with the pair as `text`, e.g. `Tī`, for a tone-mark/neighbour item, feature `mark` with the cluster, e.g. `M̋`, for a mark place item, and `hyphen`, `word`, `tone6` or `apple` with the listed text for the gates `text` and `apple`). `out_of_scope_chars` also drops the tone-mark/neighbour pairs that contain them. Matching gate items move to `deterministic_gates.scope_exclusions`, hard failures are recomputed, and the gate table shows a *Scope exclusions* row. Use it only for items you verified visually or that the brief puts out of scope.

## 4. Completion criteria

Verify the finished HTML report by capturing and inspecting screenshots (e.g., via headless Chrome or Playwright covering the top header/plates, `#live-demo` `PojTofuTrap` bench, and `#part-2-ai-audit` cards — plus `#findings` when issues exist) with your image-reading tool to confirm zero tofu boxes, intact layout, and clean Part 2 verdicts.
