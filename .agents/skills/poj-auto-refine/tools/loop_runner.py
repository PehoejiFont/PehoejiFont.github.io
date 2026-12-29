#!/usr/bin/env python3
"""
loop_runner.py — Closed-loop Stage 3 orchestrator for adding POJ & Pha̍k-fa-sṳ support,
running Stage 2 visual/deterministic audits, tracking multi-round fixes,
generating Before/After zoom crops, and capping at max_rounds (default 5).
"""
import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
from build_poj import build_poj
from prepare import prepare_evidence
from report import render as render_report, ISSUE_IDS
from sync_woff2 import build_and_verify_woff2


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as f:
            tmp_path = Path(f.name)
            f.write(text)
        os.chmod(tmp_path, 0o644)
        tmp_path.replace(path)
    except BaseException:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
        raise


def render_zoom_png(font: Path, sample: str, out_png: Path, feature: str = None):
    out_png.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "hb-view",
        str(font),
        "--font-size=96",
        "--margin=14",
        "--background=ffffff",
        "--foreground=111618",
        "--text-file=/dev/stdin",
        "-o",
        str(out_png),
    ]
    if feature:
        cmd.insert(2, f"--features={feature}")
    subprocess.run(
        cmd,
        input=sample,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=30,
        capture_output=True,
    )
    return base64.b64encode(out_png.read_bytes()).decode("ascii")


def extract_feature_from_sample(item: dict) -> str | None:
    retest = item.get("retest") or ""
    obs = item.get("observation") or ""
    # Prefer explicit --features=<spec> or --features <spec> (including quotes, multi-tag, =N)
    for text in (retest, obs):
        m = re.search(
            r"""--features(?:=|\s+)["']?([+\-~]?(?:[a-z0-9]{4}(?:=\d+)?)(?:,[+\-~]?[a-z0-9]{4}(?:=\d+)?)*)["']?""",
            text,
            re.IGNORECASE,
        )
        if m:
            return m.group(1)
    # Fallback to explicit feature-context phrasing, checking retest before observation
    known = r"(?:smcp|c2sc|pcap|c2pc|salt|swsh|cswh|titl|fina|unic|hist|mgrk|ornm|ss\d\d|cv\d\d)"
    for text in (retest, obs):
        m = re.search(rf"\b(?:under|with|feature|feat:)\s*`?({known})`?\b", text, re.IGNORECASE)
        if m:
            return m.group(1).lower()
    return None


def cmd_init(args):
    if args.max_rounds < 1:
        raise ValueError(f"--max-rounds must be >= 1, got {args.max_rounds}")
    if args.audit_only and args.instance:
        raise ValueError("--audit-only cannot be combined with --instance (instantiate the variable font first)")

    work = args.work.resolve()
    font_path = args.font.resolve()
    if not font_path.is_file():
        raise FileNotFoundError(f"Font not found: {font_path}")
    orig_arg = args.original.resolve() if args.original else None
    if orig_arg is not None and not orig_arg.is_file():
        raise FileNotFoundError(f"Original font not found: {orig_arg}")

    # Snapshot source bytes before cleaning WORK_DIR (safe even if font_path lived inside WORK_DIR)
    font_bytes = font_path.read_bytes()
    orig_bytes = orig_arg.read_bytes() if orig_arg is not None else None

    for sub in ("backup", "current", "fixes", "rounds"):
        p = work / sub
        if p.exists():
            shutil.rmtree(p)
    stale_build = work / "build.json"
    if stale_build.exists():
        stale_build.unlink()

    backup_dir = work / "backup"
    current_dir = work / "current"
    fixes_dir = work / "fixes"
    r0_dir = work / "rounds/round-0"
    for d in (backup_dir, current_dir, fixes_dir, r0_dir / "font", r0_dir / "prep"):
        d.mkdir(parents=True, exist_ok=True)

    backup_font = backup_dir / font_path.name
    backup_font.write_bytes(font_bytes)

    if orig_arg is not None:
        orig_ref = backup_dir / f"original__{orig_arg.name}" if orig_arg.parent == backup_dir else orig_arg
        if orig_ref != orig_arg:
            orig_ref.write_bytes(orig_bytes)
    else:
        orig_ref = None if args.audit_only else backup_font

    curr_font = current_dir / font_path.name
    build_summary = None
    if args.audit_only:
        shutil.copy2(backup_font, curr_font)
    else:
        build_summary = build_poj(
            backup_font,
            curr_font,
            mode=args.mode,
            instance_spec=args.instance,
            report_path=work / "build.json",
        )

    r0_font = r0_dir / "font" / font_path.name
    shutil.copy2(curr_font, r0_font)

    prep_dest = r0_dir / "prep" / font_path.name
    prep_dest.mkdir(parents=True, exist_ok=True)
    ev, imgs = prepare_evidence(curr_font, orig_ref, prep_dest, deep_sweep=args.deep)

    state = {
        "font_name": font_path.name,
        "backup_font": str(backup_font),
        "original_font": str(orig_ref) if orig_ref else None,
        "current_font": str(curr_font),
        "current_round": 0,
        "max_rounds": args.max_rounds,
        "audit_only": args.audit_only,
        "mode": "audit-only" if args.audit_only else args.mode,
        "deep": bool(args.deep),
        "status": "awaiting_review",
        "build_summary": build_summary,
        "pending_fix_script": None,
        "pending_fix_summary": None,
    }
    atomic_write_text(work / "state.json", json.dumps(state, ensure_ascii=False, indent=2))
    atomic_write_text(work / "rounds.json", "[]")

    out = {
        "status": "awaiting_review",
        "round": 0,
        "max_rounds": args.max_rounds,
        "work_dir": str(work),
        "current_font": str(curr_font),
        "evidence_json": str(prep_dest / "evidence.json"),
        "plates": [str(p) for p in imgs],
        "deterministic_hard_failures": ev["deterministic_gates"]["hard_failures"],
        "next_action": (
            "Dispatch a fresh read-only visual critic subagent with absolute paths to all 10 plates, "
            "evidence.json, and references/poj-knowledge-and-issues.md, and have it return the "
            "review.json JSON object for the parent to save."
        ),
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))


def write_fix_stub(work: Path, next_round: int, prev_font: Path, curr_font: Path, findings: list):
    stub_path = work / "fixes" / f"round_{next_round}_fix.py"
    if stub_path.exists():
        return stub_path
    comment_lines = [
        f"# Auto-refinement Round {next_round} fix script (idempotent).",
        f"# Input:  {prev_font}",
        f"# Output: {curr_font}",
        "#",
        "# Findings to resolve:",
    ]
    for f in findings:
        grps = ", ".join(str(g) for g in (f.get("groups") or []))
        samp = str(f.get("sample") or "").replace("\r", " ").replace("\n", " ")
        fix_txt = str(f.get("fix") or "").replace("\r", " ").replace("\n", " ")
        comment_lines.append(f"#   - [{grps}] {samp}: {fix_txt}")
    header_comments = "\n".join(comment_lines)
    content = (
        "#!/usr/bin/env python3\n"
        f"{header_comments}\n"
        "import sys\n"
        "from pathlib import Path\n"
        "from fontTools.ttLib import TTFont\n\n"
        f"SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path({str(prev_font)!r})\n"
        f"DST = Path(sys.argv[2]) if len(sys.argv) > 2 else Path({str(curr_font)!r})\n\n\n"
        "def apply_fix(src_path: Path, dst_path: Path):\n"
        "    font = TTFont(str(src_path))\n"
        "    # TODO: Implement targeted fix matching parent font stem width, slant, and terminals.\n"
        "    dst_path.parent.mkdir(parents=True, exist_ok=True)\n"
        "    font.save(str(dst_path))\n"
        "    font.close()\n\n\n"
        'if __name__ == "__main__":\n'
        "    apply_fix(SRC, DST)\n"
    )
    atomic_write_text(stub_path, content)
    return stub_path


def cmd_record(args):
    if args.mirror and not args.woff2_out:
        raise ValueError("--mirror requires --woff2-out")

    work = args.work.resolve()
    state = json.loads((work / "state.json").read_text(encoding="utf-8"))
    rounds = json.loads((work / "rounds.json").read_text(encoding="utf-8"))
    r = state["current_round"]
    font_name = state["font_name"]
    r_dir = work / "rounds" / f"round-{r}"
    ev_path = r_dir / "prep" / font_name / "evidence.json"
    rev_path = args.review.resolve()
    curr_font = Path(state["current_font"])

    ev = json.loads(ev_path.read_text(encoding="utf-8"))
    rev = json.loads(rev_path.read_text(encoding="utf-8"))
    if not isinstance(rev, dict) or not isinstance(rev.get("checks"), dict) or not isinstance(rev.get("findings"), list):
        raise ValueError("review.json must be an object with 'checks' (dict) and 'findings' (list)")
    if rev.get("evidence_sha256") != sha256(ev_path):
        raise ValueError("Review evidence_sha256 does not match current round evidence.json")
    if not curr_font.is_file() or sha256(curr_font) != ev["sha256"]:
        raise ValueError(f"Current font {curr_font} SHA-256 does not match round-{r} evidence.json")

    missing_ids = [gid for gid in ISSUE_IDS if gid not in rev["checks"] or not isinstance(rev["checks"][gid], dict)]
    if missing_ids:
        raise ValueError(f"review.json missing check objects for: {missing_ids}")

    # Build Before/After zooms comparing round-(r-1) vs round-r on prior round's findings
    zooms = []
    prev_entry = next((entry for entry in rounds if entry.get("round") == r - 1), None)
    if r > 0 and prev_entry:
        prev_font = work / "rounds" / f"round-{r - 1}" / "font" / font_name
        prev_findings = prev_entry.get("findings", [])
        zoom_dir = r_dir / "zooms"
        seen = set()
        for idx, item in enumerate(prev_findings, 1):
            samp = item.get("sample", "")
            if not samp:
                continue
            feat = extract_feature_from_sample(item)
            key = (samp, feat)
            if key in seen:
                continue
            seen.add(key)
            try:
                b64_before = render_zoom_png(prev_font, samp, zoom_dir / f"z{idx}_before.png", feature=feat)
                b64_after = render_zoom_png(curr_font, samp, zoom_dir / f"z{idx}_after.png", feature=feat)
            except (subprocess.SubprocessError, OSError) as exc:
                err_msg = getattr(exc, "stderr", "") or str(exc)
                print(f"Warning: failed to render zoom crop for {samp!r} (feat={feat}): {err_msg}", file=sys.stderr)
                continue
            feat_lbl = f" [{feat}]" if feat else ""
            zooms.append({
                "label": f"{', '.join(item.get('groups', []))}{feat_lbl} · {samp}",
                "sample": samp,
                "before_b64": b64_before,
                "after_b64": b64_after,
            })

    all_states = [rev["checks"][gid].get("status") for gid in ISSUE_IDS]
    verdict = next((s for s in ("issue", "inconclusive") if s in all_states), "pass")
    findings = rev["findings"]

    # Stage updated rounds.json and validate full report compilation BEFORE mutating persistent files
    candidate_rounds = [entry for entry in rounds if entry.get("round") != r]
    candidate_rounds.append({
        "round": r,
        "verdict": verdict,
        "findings_count": len(findings),
        "findings": findings,
        "summary": rev.get("summary", ""),
        "fix_script": state.get("pending_fix_script"),
        "fix_summary": state.get("pending_fix_summary"),
        "zooms": zooms,
    })

    with TemporaryDirectory(dir=work) as tmp:
        tmp_rounds = Path(tmp) / "rounds.json"
        tmp_rounds.write_text(json.dumps(candidate_rounds, ensure_ascii=False, indent=2), encoding="utf-8")
        html = render_report(ev_path, rev_path, font_override=curr_font, rounds_path=tmp_rounds)

    # Report validation succeeded — now handle WOFF2/font outputs before committing state
    hard_fail = ev["deterministic_gates"].get("has_hard_failures", False)
    passed = (verdict == "pass" and not findings and not hard_fail)
    woff2_rep = None
    if passed and args.woff2_out:
        woff2_out = args.woff2_out.resolve()
        woff2_out.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=woff2_out.parent) as wtmp:
            staged_woff2 = Path(wtmp) / woff2_out.name
            woff2_rep = build_and_verify_woff2(curr_font, staged_woff2, mirrors=args.mirror)
            staged_woff2.replace(woff2_out)

    # Commit rounds.json, review.json, report_out, and optional font_out atomically
    rounds_path = work / "rounds.json"
    atomic_write_text(rounds_path, json.dumps(candidate_rounds, ensure_ascii=False, indent=2))
    saved_rev = r_dir / "review.json"
    if rev_path != saved_rev:
        shutil.copy2(rev_path, saved_rev)

    report_out = args.report_out.resolve()
    atomic_write_text(report_out, html)

    if passed:
        if args.font_out:
            font_out = args.font_out.resolve()
            if font_out != curr_font.resolve():
                font_out.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(curr_font, font_out)
        state["status"] = "passed"
        atomic_write_text(work / "state.json", json.dumps(state, ensure_ascii=False, indent=2))
        print(json.dumps({
            "status": "passed",
            "round": r,
            "report_out": str(report_out),
            "font_out": str(args.font_out.resolve()) if args.font_out else str(curr_font),
            "woff2": woff2_rep,
        }, ensure_ascii=False, indent=2))
        sys.exit(0)

    if verdict == "inconclusive" and not findings and not hard_fail:
        state["status"] = "blocked"
        atomic_write_text(work / "state.json", json.dumps(state, ensure_ascii=False, indent=2))
        print(json.dumps({
            "status": "blocked",
            "round": r,
            "findings_count": 0,
            "report_out": str(report_out),
            "message": "Review marked checks 'inconclusive' with 0 findings; resolve inconclusive checks before continuing.",
        }, ensure_ascii=False, indent=2))
        sys.exit(3)

    if r + 1 < state["max_rounds"]:
        next_r = r + 1
        r_font = r_dir / "font" / font_name
        stub = write_fix_stub(work, next_r, r_font, curr_font, findings)
        state["status"] = "needs_refinement"
        atomic_write_text(work / "state.json", json.dumps(state, ensure_ascii=False, indent=2))
        print(json.dumps({
            "status": "needs_refinement",
            "round": r,
            "findings_count": len(findings),
            "report_out": str(report_out),
            "suggested_fix_script": str(stub),
            "next_action": f"Edit and run apply-fix with {stub} to advance to round {next_r}.",
        }, ensure_ascii=False, indent=2))
        sys.exit(2)

    state["status"] = "blocked"
    atomic_write_text(work / "state.json", json.dumps(state, ensure_ascii=False, indent=2))
    print(json.dumps({
        "status": "blocked",
        "round": r,
        "findings_count": len(findings),
        "report_out": str(report_out),
        "message": f"Reached max_rounds ({state['max_rounds']}) with unresolved findings.",
    }, ensure_ascii=False, indent=2))
    sys.exit(3)


def cmd_apply_fix(args):
    work = args.work.resolve()
    state = json.loads((work / "state.json").read_text(encoding="utf-8"))
    if state.get("status") != "needs_refinement":
        raise RuntimeError(
            f"Cannot apply-fix while status is {state.get('status')!r}; run 'record' on round {state.get('current_round')} first."
        )
    prev_r = state["current_round"]
    next_r = prev_r + 1
    if next_r >= state["max_rounds"]:
        raise RuntimeError(f"Cannot exceed max_rounds={state['max_rounds']}")

    font_name = state["font_name"]
    prev_font = work / "rounds" / f"round-{prev_r}" / "font" / font_name
    curr_font = Path(state["current_font"])
    script = args.script.resolve()
    if not script.is_file():
        raise FileNotFoundError(f"Fix script not found: {script}")

    prev_sha = sha256(prev_font)
    orig_ref = Path(state["original_font"]) if state.get("original_font") else None
    deep_sweep = bool(args.deep or state.get("deep", False))
    next_dir = work / "rounds" / f"round-{next_r}"

    # Stage fix execution and evidence preparation in a temporary directory before committing
    with TemporaryDirectory(dir=work) as tmp:
        tmp_dir = Path(tmp)
        staged_font = tmp_dir / font_name
        shutil.copy2(prev_font, staged_font)
        subprocess.run([sys.executable, str(script), str(prev_font), str(staged_font)], check=True)
        if not staged_font.is_file():
            raise RuntimeError(f"Fix script {script} did not create output font {staged_font}")
        if sha256(staged_font) == prev_sha:
            raise RuntimeError(f"Fix script {script} produced output identical to round-{prev_r} font {prev_font}")

        staged_prep = tmp_dir / "prep" / font_name
        staged_prep.mkdir(parents=True, exist_ok=True)
        ev, _ = prepare_evidence(staged_font, orig_ref, staged_prep, deep_sweep=deep_sweep)

        # Commit staged font and round-{next_r} directory atomically
        if next_dir.exists():
            shutil.rmtree(next_dir)
        (next_dir / "font").mkdir(parents=True, exist_ok=True)
        shutil.copy2(staged_font, curr_font)
        shutil.copy2(staged_font, next_dir / "font" / font_name)
        shutil.move(str(tmp_dir / "prep"), str(next_dir / "prep"))

    prep_dest = next_dir / "prep" / font_name
    # Update candidate_path in committed evidence.json to point at curr_font (not deleted tmp dir)
    ev_file = prep_dest / "evidence.json"
    ev["candidate_path"] = str(curr_font.resolve())
    atomic_write_text(ev_file, json.dumps(ev, ensure_ascii=False, indent=2))
    imgs = [prep_dest / name for name in ev["images"]]

    state["current_round"] = next_r
    state["status"] = "awaiting_review"
    state["pending_fix_script"] = str(script.name)
    state["pending_fix_summary"] = args.summary or f"Applied {script.name}"
    atomic_write_text(work / "state.json", json.dumps(state, ensure_ascii=False, indent=2))

    print(json.dumps({
        "status": "awaiting_review",
        "round": next_r,
        "current_font": str(curr_font),
        "evidence_json": str(ev_file),
        "plates": [str(p) for p in imgs],
        "deterministic_hard_failures": ev["deterministic_gates"]["hard_failures"],
        "next_action": (
            "Dispatch a NEW fresh read-only visual critic subagent with absolute paths to all 10 plates, "
            "evidence.json, and references/poj-knowledge-and-issues.md, and have it return the "
            "review.json JSON object for the parent to save."
        ),
    }, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init")
    p_init.add_argument("font", type=Path)
    p_init.add_argument("--work", type=Path, required=True)
    p_init.add_argument("--original", type=Path)
    p_init.add_argument("--mode", choices=("auto", "poj", "hanlo"), default="auto")
    p_init.add_argument("--instance")
    p_init.add_argument("--audit-only", action="store_true")
    p_init.add_argument("--deep", action="store_true")
    p_init.add_argument("--max-rounds", type=int, default=5)
    p_init.set_defaults(func=cmd_init)

    p_rec = sub.add_parser("record")
    p_rec.add_argument("work", type=Path)
    p_rec.add_argument("--review", type=Path, required=True)
    p_rec.add_argument("--report-out", type=Path, required=True)
    p_rec.add_argument("--font-out", type=Path)
    p_rec.add_argument("--woff2-out", type=Path)
    p_rec.add_argument("--mirror", action="append", type=Path, default=[])
    p_rec.set_defaults(func=cmd_record)

    p_fix = sub.add_parser("apply-fix")
    p_fix.add_argument("work", type=Path)
    p_fix.add_argument("--script", type=Path, required=True)
    p_fix.add_argument("--summary", default="")
    p_fix.add_argument("--deep", action="store_true")
    p_fix.set_defaults(func=cmd_apply_fix)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
