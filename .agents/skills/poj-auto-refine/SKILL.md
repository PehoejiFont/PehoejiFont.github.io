---
name: poj-auto-refine
description: Autonomous multi-round closed-loop workflow to onboard or refine Taigi POJ, Coastal, KPL, and Hakka Pha̍k-fa-sṳ support in a TTF/OTF font binary until all I-01..I-11 visual and deterministic checks pass.
---

# Stage 3 · Closed-Loop POJ & Pha̍k-fa-sṳ Auto-Refinement

Run the complete build → 7-plate visual render → fresh-context AI critic → idempotent fix loop until every check across `I-01`–`I-11` passes (`0` findings).

In the commands below, `<FACE>` is the font filename with extension (e.g. `Alice-Regular.ttf`) and `<STEM>` is the filename without extension (e.g. `Alice-Regular`).

## 1. Initialize workspace & Stage 1 build (Round 0)

Initialize an isolated loop workspace using a Python 3.10+ environment with `fontTools`, `uharfbuzz`, `Pillow`, and `brotli` (e.g. a project `.venv/bin/python`), plus `hb-view`/`hb-shape`/`hb-subset` on `PATH` (add `--audit-only` if inspecting an already-built POJ font without running `build_poj.py` first):

```sh
python3 <SKILL_DIR>/tools/loop_runner.py init INPUT_FONT --work WORK_DIR [--original ORIG] [--mode auto|poj|hanlo] [--instance wght=400] [--audit-only] [--deep] [--max-rounds 5]
```

This snapshots an untouched backup, builds POJ/Pha̍k-fa-sṳ support via Stage 1 (`build_poj.py`), and generates `WORK_DIR/rounds/round-0/prep/<FACE>/evidence.json` + all 7 Part-1 HarfBuzz PNG plates (`01-alphabet.png` through `07-features.png`).

## 2. Independent AI visual critic (Mandatory fresh context)

Dispatch a **fresh read-only subagent** isolated from the patch-writing context (omit prior-round verdicts and fix summaries so the critic evaluates the current renders blind). Pass **absolute paths** to:
- `WORK_DIR/rounds/round-k/prep/<FACE>/evidence.json`
- all 7 PNG plates (`01-alphabet.png`..`07-features.png`)
- `<SKILL_DIR>/references/poj-knowledge-and-issues.md`

Instruct the critic to inspect all 7 plates with its image-reading tool, evaluate `I-01`–`I-11` against visible quality and `deterministic_gates`, and return the complete `review.json` JSON object (conforming to `references/poj-knowledge-and-issues.md` Section 4) in its reply. If the critic needs extra `hb-view` zoom crops before deciding, have it request those crops *without* emitting a final `review.json` yet; render and send the crops, then receive the final JSON and save it to `WORK_DIR/rounds/round-k/review.json`.

## 3. Record verdict & check completion gate

Compile the 2-part HTML report (embedding loop history and Before/After 96pt zoom crops; `--woff2-out` emits a full WOFF2) and evaluate exit status:

```sh
python3 <SKILL_DIR>/tools/loop_runner.py record WORK_DIR --review WORK_DIR/rounds/round-k/review.json --report-out OUT/<STEM>.html [--font-out OUT/<FACE>] [--woff2-out OUT/<STEM>.woff2 [--mirror MIRROR.woff2]]
```

- **Exit `0` (`passed`)**: `0` deterministic failures and `0` AI findings. Capture and inspect screenshots of `OUT/<STEM>.html` (covering plates, `#live-demo`, and `#part-2-ai-audit`) with your image-reading tool to verify the final report layout, then finish.
- **Exit `2` (`needs_refinement`)**: Proceed to Step 4.
- **Exit `3` (`blocked`)**: Reached `--max-rounds` (default 5 evaluations: `round-0`..`round-4`, i.e. 4 fix scripts) or received `"inconclusive"` checks with `0` findings; report exact blockers and preserved Before/After zooms (when present) to the user and stop.

## 4. Write idempotent fix script & advance round

Read [`references/poj-knowledge-and-issues.md`](references/poj-knowledge-and-issues.md) for the relevant `I-01`–`I-11` invariants, then edit the generated stub `WORK_DIR/fixes/round_{k+1}_fix.py` (preserving the stub's `sys.argv[1]`/`sys.argv[2]` `SRC`/`DST` contract so `apply-fix` can stage and verify cleanly). Apply it and regenerate Round `k+1` plates:

```sh
python3 <SKILL_DIR>/tools/loop_runner.py apply-fix WORK_DIR --script WORK_DIR/fixes/round_{k+1}_fix.py --summary "Fixed <defect>" [--deep]
```

Return immediately to **Step 2** with a **new** fresh-context critic subagent until Exit `0` (`passed`) or Exit `3` (`blocked`).
