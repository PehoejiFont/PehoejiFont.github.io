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

For variable fonts, inspect the default instance and instantiate any non-default target instances (e.g. via `fontTools.varLib.instancer`) before passing them to `prepare.py`. `prepare.py` writes `WORK/<FACE>/evidence.json` and the 7 annotated HarfBuzz PNG plates (`01-alphabet.png` through `07-features.png`).

## 2. Inspect every plate visually (AI evaluation)

Open **all 10 PNG plates** (`01`–`07` POJ, then only the differences: `08` special POJ, `09` KPL, `10` PFS) with your image-reading tool and inspect `evidence.json["deterministic_gates"]`. Render targeted `hb-view` crops for any subtle warning or feature signal before deciding. Read the tone-mark/neighbour rows closely: plate `03` sets the reference pairs (`jī lī tī kī Jī Tī Kī Pî chiū lâi īⁿ`), and plates `07`–`10` end with one `TOUCH` / `TIGHT` / `NATIVE` zoom row for each pair the neighbour gate flagged. A mark that touches or visually merges with the letter beside it is an `I-06` issue (`I-04` beside `ⁿ`, `I-03` for the `o͘` dot, `I-07` on `m`/`n`).

Evaluate every category `I-01` through `I-11` against [`references/poj-knowledge-and-issues.md`](references/poj-knowledge-and-issues.md) Sections 1 & 3: record every `deterministic_gates` failure plus any visible plate defects within the mandatory scope as `"issue"` with a matching entry in `findings`.

## 3. Write `review.json` & compile the 2-part HTML report

Write `WORK/<FACE>/review.json` conforming to [`references/poj-knowledge-and-issues.md`](references/poj-knowledge-and-issues.md) Section 4, then compile (pass `--font` if `INPUT` moved since Step 1):

```sh
python3 <SKILL_DIR>/tools/report.py WORK/<FACE>/evidence.json WORK/<FACE>/review.json --out REPORTS/<STEM>.html [--font INPUT] [--rounds ROUNDS.json] [--scope SCOPE.json]
```

`--scope SCOPE.json` (optional) records an audit-scope decision instead of hand-editing evidence: keys `rule`, `out_of_scope_codepoints` (list or `"all"`), `out_of_scope_features`, `out_of_scope_chars`, and `visual_false_positives` (`{feature, text, reason, evidence}`, reason required; use feature `neighbor` with the pair as `text`, e.g. `Tī`, for a tone-mark/neighbour item). `out_of_scope_chars` also drops the tone-mark/neighbour pairs that contain them. Matching gate items move to `deterministic_gates.scope_exclusions`, hard failures are recomputed, and the gate table shows a *Scope exclusions* row. Use it only for items you verified visually or that the brief puts out of scope.

## 4. Completion criteria

Verify the finished HTML report by capturing and inspecting screenshots (e.g., via headless Chrome or Playwright covering the top header/plates, `#live-demo` `PojTofuTrap` bench, and `#part-2-ai-audit` cards — plus `#findings` when issues exist) with your image-reading tool to confirm zero tofu boxes, intact layout, and clean Part 2 verdicts.
