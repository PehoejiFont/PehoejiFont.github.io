#!/usr/bin/env python3
"""
report.py — Validate evidence + AI review against I-01..I-11 and compile the
self-contained 2-Part offline HTML report (with optional Auto-Refinement Loop history).
"""
import argparse
import base64
import hashlib
import json
import os
import subprocess
import sys
from html import escape
from pathlib import Path
from string import Template
from tempfile import NamedTemporaryFile

TOOLS_DIR = Path(__file__).resolve().parent
TEMPLATE = TOOLS_DIR.parent / "templates/report.html"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
from demo import demo_sections

LABELS = {"pass": "All Pass", "issue": "Issues Found", "inconclusive": "Inconclusive"}
ISSUE_IDS = [f"I-{i:02d}" for i in range(1, 12)]

# Map hard deterministic gate keys -> issue category IDs (context_sweep_flags handled per-flag below)
HARD_GATE_ISSUE_MAP = [
    ("missing_codepoints", "I-01"),
    ("normalization_failures", "I-09"),
    ("double_hyphen_preserved", "I-10"),
    ("monospace_mismatches", "I-11"),
    ("lsb_mismatches", "I-09"),
    ("vmtx_missing_count", "I-11"),
    ("lost_original_features", "I-10"),
]


def validate_sweep_gate_flags(sweep_flags: list, checks: dict) -> None:
    """Ensure every context_sweep flag is reflected as an 'issue' in its appropriate category."""
    for feat, text, reason in sweep_flags:
        if feat != "default":
            if checks["I-10"]["status"] != "issue":
                raise ValueError(f"Feature context_sweep flag '{feat}:{reason}({text})' requires I-10 to be marked 'issue'")
        elif reason == "notdef":
            if checks["I-01"]["status"] != "issue":
                raise ValueError(f"Default context_sweep flag 'default:notdef({text})' requires I-01 to be marked 'issue'")
        elif reason == "tittle":
            if checks["I-05"]["status"] != "issue":
                raise ValueError(f"Default context_sweep flag 'default:tittle({text})' requires I-05 to be marked 'issue'")
        else:
            allowed = ("I-03", "I-06", "I-07", "I-08", "I-10")
            if not any(checks[gid]["status"] == "issue" for gid in allowed):
                raise ValueError(
                    f"Default context_sweep flag 'default:{reason}({text})' requires one of {list(allowed)} to be marked 'issue'"
                )


def apply_scope(gates: dict, scope: dict) -> dict:
    """Move out-of-scope gate items into gates['scope_exclusions'] and recompute hard failures.

    scope (JSON, all keys optional):
      rule                       free-text reference for the scope decision (shown in the report)
      out_of_scope_codepoints    ["U+0237", ...] or "all": missing codepoints not demanded for this audit
      out_of_scope_features      ["fina", "ornm", ...]: context flags under these features are excluded
      out_of_scope_chars         "yYfF̊": flags / normalization / monospace items whose NFD text
                                 contains any of these characters are excluded
      visual_false_positives     [{"feature": "ss02", "text": "E̍h", "reason": "...", "evidence": "img.png"}]
                                 individually verified bbox-heuristic flags ("text" may be omitted
                                 to cover every flag of that feature; "reason" is required)
    Existing gates['scope_exclusions'] (e.g. written by an earlier scope script) are kept and merged."""
    import unicodedata as ud
    from prepare import compute_hard_failures

    ex = gates.setdefault("scope_exclusions", {})
    if scope.get("rule"):
        ex["rule"] = scope["rule"]
    chars = scope.get("out_of_scope_chars", "")
    feats = set(scope.get("out_of_scope_features", []))
    oos_text = lambda t: bool(chars) and any(c in ud.normalize("NFD", t) for c in chars)

    cps = scope.get("out_of_scope_codepoints", [])
    miss = gates.get("missing_codepoints", [])
    drop = list(miss) if cps == "all" else [c for c in miss if c.upper() in {x.upper() for x in cps}]
    if drop:
        ex.setdefault("missing_codepoints", []).extend(drop)
        gates["missing_codepoints"] = [c for c in miss if c not in drop]

    fps = scope.get("visual_false_positives", [])
    for fp in fps:
        if not str(fp.get("reason", "")).strip():
            raise ValueError(f"visual_false_positives entry needs a reason: {fp}")
    kept, moved_oos, moved_fp = [], [], []
    for flag in gates.get("context_sweep_flags", []):
        feat, text, _reason = flag
        hit = next((fp for fp in fps if fp.get("feature") == feat and fp.get("text", text) == text), None)
        if hit:
            moved_fp.append({"flag": flag, "reason": hit["reason"], "evidence": hit.get("evidence", "")})
        elif feat in feats or oos_text(text):
            moved_oos.append(flag)
        else:
            kept.append(flag)
    gates["context_sweep_flags"] = kept
    if moved_oos:
        ex.setdefault("context_sweep_flags", []).extend(moved_oos)
    if moved_fp:
        ex.setdefault("visual_false_positives", []).extend(moved_fp)

    for key in ("normalization_failures", "monospace_mismatches"):
        val = gates.get(key)
        if isinstance(val, dict) and chars:
            out = {k: v for k, v in val.items() if oos_text(k)}
            if out:
                ex.setdefault(key, {}).update(out)
                gates[key] = {k: v for k, v in val.items() if k not in out}

    gates["hard_failures"] = compute_hard_failures(gates)
    gates["has_hard_failures"] = bool(gates["hard_failures"])
    return gates


def scope_note(gates: dict) -> str:
    ex = gates.get("scope_exclusions") or {}
    parts = []
    if ex.get("missing_codepoints"):
        parts.append(f"{len(ex['missing_codepoints'])} out-of-scope codepoint(s) excluded: {', '.join(ex['missing_codepoints'][:10])}")
    if ex.get("context_sweep_flags"):
        parts.append(f"{len(ex['context_sweep_flags'])} out-of-scope context flag(s) excluded")
    if ex.get("visual_false_positives"):
        parts.append(f"{len(ex['visual_false_positives'])} visually verified false-positive flag(s) excluded")
    for key, label in (("normalization_failures", "normalization"), ("monospace_mismatches", "monospace")):
        if ex.get(key):
            parts.append(f"{len(ex[key])} out-of-scope {label} item(s) excluded")
    return "; ".join(parts)


def required(text: str) -> str:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Expected non-empty review text")
    return escape(text)


def prompt_block(index, text: str) -> str:
    return (
        f'<details><summary>Repair prompt</summary>'
        f'<pre id="prompt-{index}"><code>{escape(text)}</code></pre>'
        f'<button type="button" data-prompt="prompt-{index}">Copy prompt</button></details>'
    )


def build_deterministic_table(gates: dict, meta: dict | None = None) -> str:
    has_orig = bool((meta or {}).get("original"))
    is_glyf = ((meta or {}).get("architecture", {}).get("outline_format", "glyf") == "glyf")
    norm_fail = gates["normalization_failures"]
    if norm_fail:
        norm_detail = "; ".join(
            f"{w}: " + ", ".join(f"{k}={v}" for k, v in d.items()) if isinstance(d, dict) else f"{w}: {d}"
            for w, d in list(norm_fail.items())[:5]
        )
    else:
        norm_detail = "Equal advance width across all tested normalization forms."
    rows = [
        ("Mandatory cmap (I-01)", "Pass" if not gates["missing_codepoints"] else f"Fail ({len(gates['missing_codepoints'])} missing)", not gates["missing_codepoints"], ", ".join(gates["missing_codepoints"][:10]) or ("All in-scope POJ codepoints mapped (" + str(len(gates["scope_exclusions"]["missing_codepoints"])) + " out-of-scope excluded: " + ", ".join(gates["scope_exclusions"]["missing_codepoints"][:10]) + ")." if (gates.get("scope_exclusions") or {}).get("missing_codepoints") else "All mandatory POJ/Coastal/KPL/Pha̍k-fa-sṳ codepoints mapped.")),
        ("NFC / NFD / dot-first / tone-first parity (I-09)", "Pass" if not norm_fail else f"Fail ({len(norm_fail)})", not norm_fail, norm_detail),
        ("Neutral-tone double hyphen (--) preservation (I-10)", "Pass" if gates["double_hyphen_preserved"] else "Fail", bool(gates["double_hyphen_preserved"]), "Two separate hyphen glyphs preserved in tńg--khì." if gates["double_hyphen_preserved"] else "Double hyphen (--) collapsed into a single glyph."),
        ("Context × feature sweep (I-01/I-03/I-05–I-10)", "Pass" if not gates["context_sweep_flags"] else f"Flagged ({len(gates['context_sweep_flags'])})", not gates["context_sweep_flags"], f"{len(gates['features'])} exposed features checked." if not gates["context_sweep_flags"] else "; ".join(f"{f}:{r}({t})" for f, t, r in gates["context_sweep_flags"][:5])),
        ("Composite hmtx.lsb == xMin (I-09)", ("N/A" if not is_glyf else ("Pass" if not gates["lsb_mismatches"] else f"Fail ({len(gates['lsb_mismatches'])})")), not gates["lsb_mismatches"], "Non-glyf (CFF) font (N/A)." if not is_glyf else ("All POJ glyphs aligned to actual bounds." if not gates["lsb_mismatches"] else str(gates["lsb_mismatches"][:4]))),
        ("Original latn features kept (I-10)", ("N/A" if not has_orig else ("Pass" if not gates["lost_original_features"] else "Fail")), not gates["lost_original_features"], "No --original reference provided (N/A)." if not has_orig else ("All original GSUB/GPOS features intact." if not gates["lost_original_features"] else ", ".join(gates["lost_original_features"]))),
        ("Monospace cell width (I-11)", "Pass" if not gates["monospace_mismatches"] else "Fail", not gates["monospace_mismatches"], (f"Fixed {gates['monospace_cell']} units." if gates["monospace_cell"] else "Proportional font (N/A).") if not gates["monospace_mismatches"] else str(gates["monospace_mismatches"])),
        ("CJK vmtx coverage (I-11)", "Pass" if not gates["vmtx_missing_count"] else f"Fail ({gates['vmtx_missing_count']})", not gates["vmtx_missing_count"], "All glyphs have vertical metrics (or non-CJK font)." if not gates["vmtx_missing_count"] else str(gates["vmtx_missing_sample"])),
    ]
    adv = gates.get("context_sweep_advisory") or []
    lsb_other = gates.get("lsb_mismatches_other_count") or 0
    if adv or lsb_other:
        bits = []
        if adv:
            bits.append(f"{len(adv)} inside-clear context flag(s) (bbox overlap, ink clear): "
                        + "; ".join(f"{f}:{t}" for f, t, _r in adv[:6]) + " — review visually")
        if lsb_other:
            bits.append(f"{lsb_other} non-POJ upstream glyph(s) with stale hmtx.lsb")
        rows.append(("Advisory (not gating)", "Review", True, ". ".join(bits) + "."))
    note = scope_note(gates)
    if note:
        ex = gates["scope_exclusions"]
        fp_txt = "".join(f" [{fp['flag'][0]}:{fp['flag'][1]}] {fp['reason']}" for fp in ex.get("visual_false_positives", [])[:4])
        rows.append(("Scope exclusions", "Excluded", True, (ex.get("rule", "") + ": " if ex.get("rule") else "") + note + "." + fp_txt))
    trs = []
    for label, status_txt, ok, detail in rows:
        badge_cls = "pass" if ok else "issue"
        trs.append(f'<tr><th scope="row">{escape(label)}</th><td><span class="badge {badge_cls}">{escape(status_txt)}</span></td><td>{escape(detail)}</td></tr>')
    return (
        '<div class="table-wrapper" tabindex="0" role="region" aria-label="Deterministic verification gates">'
        '<table><thead><tr><th>Check</th><th>Gate Status</th><th>Detail</th></tr></thead>'
        f'<tbody>{"".join(trs)}</tbody></table></div>'
    )


def render_loop_history(rounds_data: list | None, base_dir: Path | None = None) -> tuple[str, str]:
    if not rounds_data:
        return "", ""
    if not isinstance(rounds_data, list):
        raise ValueError("rounds data must be a JSON array")
    nav_link = '<a href="#loop-history">Auto-Refinement Loop History</a>'
    items = []
    for rnd in rounds_data:
        if not isinstance(rnd, dict):
            raise ValueError("Each round entry in rounds.json must be an object")
        rnum = escape(str(rnd.get("round", 0)))
        verdict = rnd.get("verdict", "issue")
        if verdict not in LABELS:
            verdict = "issue"
        f_cnt = escape(str(rnd.get("findings_count", 0)))
        note = str(rnd.get("summary") or "")
        script = rnd.get("fix_script")
        zoom_html = []
        for z in (rnd.get("zooms") or []):
            if not isinstance(z, dict):
                continue
            b64_before = z.get("before_b64")
            b64_after = z.get("after_b64")
            for key, attr in (("before_png", "before"), ("after_png", "after")):
                raw_p = z.get(key)
                if raw_p and ((attr == "before" and not b64_before) or (attr == "after" and not b64_after)):
                    cand = Path(raw_p)
                    if not cand.is_absolute() and base_dir is not None and (base_dir / cand).is_file():
                        cand = base_dir / cand
                    if cand.is_file():
                        val = base64.b64encode(cand.read_bytes()).decode("ascii")
                        if attr == "before":
                            b64_before = val
                        else:
                            b64_after = val
            if isinstance(b64_before, str) and isinstance(b64_after, str) and b64_before and b64_after:
                b64_b_safe = escape("".join(b64_before.split()), quote=True)
                b64_a_safe = escape("".join(b64_after.split()), quote=True)
                z_label = str(z.get("label") or z.get("sample") or "")
                z_sample = str(z.get("sample") or "")
                zoom_html.append(
                    f'<div class="zoom-box"><strong>{escape(z_label)}</strong>'
                    '<div class="zoom-pair">'
                    f'<div><small>Before</small><img alt="Before {escape(z_sample, quote=True)}" src="data:image/png;base64,{b64_b_safe}"></div>'
                    f'<div><small>After</small><img alt="After {escape(z_sample, quote=True)}" src="data:image/png;base64,{b64_a_safe}"></div>'
                    '</div></div>'
                )
        script_html = f' · Fix script: <code>{escape(str(script))}</code>' if script else ""
        zooms_block = f'<div class="zoom-grid">{"".join(zoom_html)}</div>' if zoom_html else ""
        items.append(
            f'<div class="round-row"><span class="badge {verdict}">Round {rnum} · {f_cnt} findings</span>'
            f'{script_html}<p>{escape(note)}</p>{zooms_block}</div>'
        )
    sec = f'<div id="loop-history"><h3>2D. Auto-Refinement Loop History</h3>{"".join(items)}</div>'
    return nav_link, sec


def render(evidence_path: Path, review_path: Path, font_override: Path = None, rounds_path: Path = None, scope_path: Path = None) -> str:
    raw = evidence_path.read_bytes()
    meta = json.loads(raw)
    review = json.loads(review_path.read_text(encoding="utf-8"))
    if not isinstance(meta, dict) or not isinstance(review, dict):
        raise ValueError("evidence.json and review.json must be JSON objects")
    if review.get("evidence_sha256") != hashlib.sha256(raw).hexdigest():
        raise ValueError("Review and evidence SHA-256 fingerprints differ")

    checks = review.get("checks")
    if not isinstance(checks, dict):
        raise ValueError("review.json 'checks' must be an object")
    missing_ids = [gid for gid in ISSUE_IDS if gid not in checks]
    extra_ids = [gid for gid in checks if gid not in ISSUE_IDS]
    if missing_ids or extra_ids:
        raise ValueError(f"Review checks must have exact keys I-01..I-11 (missing={missing_ids}, extra={extra_ids})")
    for gid in ISSUE_IDS:
        if not isinstance(checks[gid], dict):
            raise ValueError(f"Check entry for {gid} must be an object")

    findings_list = review.get("findings")
    if not isinstance(findings_list, list):
        raise ValueError("review.json 'findings' must be a list")

    gates = meta["deterministic_gates"]
    if scope_path is not None:
        apply_scope(gates, json.loads(Path(scope_path).read_text(encoding="utf-8")))
    for key, issue_id in HARD_GATE_ISSUE_MAP:
        failed = (not gates[key]) if key == "double_hyphen_preserved" else bool(gates[key])
        if failed and checks[issue_id]["status"] != "issue":
            raise ValueError(f"Hard deterministic gate '{key}' failed, so {issue_id} must be marked 'issue'")
    validate_sweep_gate_flags(gates.get("context_sweep_flags", []), checks)

    for idx, f in enumerate(findings_list, 1):
        if not isinstance(f, dict):
            raise ValueError(f"Finding #{idx} must be an object")
        grps = f.get("groups")
        if not isinstance(grps, list) or not grps or any(g not in ISSUE_IDS for g in grps):
            raise ValueError(f"Finding #{idx} must have non-empty 'groups' containing valid I-01..I-11 IDs: {grps!r}")
        required(f.get("sample", ""))

    issue_groups = {g for f in review["findings"] for g in f["groups"]}
    marked_issues = {g for g, c in checks.items() if c["status"] == "issue"}
    if issue_groups != marked_issues:
        raise ValueError(f"Every 'issue' category requires a matching finding: marked={sorted(marked_issues)}, findings={sorted(issue_groups)}")

    issues_meta = meta["issues_meta"]
    cards = []
    for gid in ISSUE_IDS:
        c = checks[gid]
        state = c["status"]
        if state not in LABELS:
            raise ValueError(f"Invalid status '{state}' for {gid}")
        title = issues_meta[gid]["title"][0]
        plate_links = " ".join(
            f'<a href="#plate-{meta["images"].index(p) + 1}">Plate {meta["images"].index(p) + 1}</a>'
            for p in issues_meta[gid]["plates"] if p in meta["images"]
        )
        cards.append(
            f'<article class="card {state}"><span class="badge {state}">{gid} · {LABELS[state]}</span>'
            f'<h3>{escape(title)}</h3><p>{required(c["observation"])}</p>'
            f'<small>{plate_links}</small></article>'
        )

    all_states = [checks[gid]["status"] for gid in ISSUE_IDS]
    verdict = next((s for s in ("issue", "inconclusive") if s in all_states), "pass")
    issue_count = sum(1 for s in all_states if s == "issue")

    plates = []
    for num, name in enumerate(meta["images"], 1):
        if Path(name).name != name or not name.endswith(".png"):
            raise ValueError(f"Invalid plate filename: {name}")
        data = (evidence_path.parent / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != meta["image_hashes"][name]:
            raise ValueError(f"Specimen plate modified since preparation: {name}")
        w, h = meta.get("image_dimensions", {}).get(name, [1000, 300])
        caption = escape(name[:-4].replace("-", " ").title())
        rows = meta["rows"][name]
        listing = "".join("<li><code>" + escape(r) + "</code></li>" for r in rows)
        plates.append(
            f'<figure class="plate-fig" id="plate-{num}">'
            f'<figcaption><span>Plate {num} · {caption}</span><small>{w}×{h}px (click to enlarge)</small></figcaption>'
            f'<img alt="Plate {num}: {caption}" width="{w}" height="{h}" src="data:image/png;base64,{base64.b64encode(data).decode()}">'
            f'<details><summary>Specimen strings in row order ({len(rows)} rows)</summary><ol>{listing}</ol></details></figure>'
        )

    findings_html, prompts = [], []
    for num, item in enumerate(review["findings"], 1):
        sample = item["sample"]
        if item["image"] not in meta["images"]:
            raise ValueError(f"Finding image '{item['image']}' not in manifest images")
        location = meta["images"].index(item["image"]) + 1
        codes = " ".join(f"U+{ord(c):04X}" for c in sample)
        for field in ("observation", "fix", "retest"):
            required(item[field])
        groups_str = ", ".join(item["groups"])
        prompt = (
            f"Repair {meta['font']} ({meta['instance']}, SHA-256 {meta['sha256']}).\n"
            f"Categories: {groups_str}\nSpecimen: {sample} ({codes})\n"
            f"Observation: {item['observation']}\nFix: {item['fix']}\nAcceptance test: {item['retest']}"
        )
        prompts.append(prompt)
        findings_html.append(
            f'<article class="card issue"><span class="badge issue">{escape(groups_str)}</span>'
            f'<h3>{escape(sample)}</h3><code>{codes}</code>'
            f'<p>{escape(item["observation"])}</p><p><strong>Fix:</strong> {escape(item["fix"])}</p>'
            f'<p><strong>Retest:</strong> {escape(item["retest"])}</p>'
            f'<p><a href="#plate-{location}">Jump to Plate {location}</a></p>{prompt_block(num, prompt)}</article>'
        )

    arch = meta["architecture"]
    pills = [
        f'<span class="pill">{escape(arch["outline_format"])}</span>',
        f'<span class="pill">UPM {arch["upm"]}</span>',
        f'<span class="pill">{"Han-Lo CJK (" + str(arch["cjk_count"]) + " Hanji)" if arch["has_cjk"] else "Pure POJ Latin"}</span>',
    ]
    if arch.get("monospace_cell"):
        pills.append(f'<span class="pill">Monospace {arch["monospace_cell"]}u</span>')
    if arch.get("has_colr") or arch.get("has_svg"):
        pills.append('<span class="pill">Colour</span>')
    if meta["features"]:
        pills.append(f'<span class="pill">Features: {escape(", ".join(meta["features"]))}</span>')

    candidate = Path(font_override or meta["candidate_path"])
    if not candidate.is_file():
        if font_override is not None:
            raise FileNotFoundError(f"Specified --font file does not exist: {candidate}")
        raise ValueError("Supply the audited TTF/OTF with --font to build the live specimen")
    if hashlib.sha256(candidate.read_bytes()).hexdigest() != meta["sha256"]:
        raise ValueError("Specimen font SHA-256 differs from reviewed font")

    demo_html, demo_uri, tofu_uri = demo_sections(candidate)
    if rounds_path is not None:
        if not rounds_path.is_file():
            raise FileNotFoundError(f"Specified --rounds file does not exist: {rounds_path}")
        rounds_data = json.loads(rounds_path.read_text(encoding="utf-8"))
        rounds_base = rounds_path.parent
    else:
        rounds_data = review.get("rounds")
        rounds_base = review_path.parent
    loop_nav, loop_sec = render_loop_history(rounds_data, base_dir=rounds_base)
    hard_list = gates.get("hard_failures", [])
    failures_html = (
        "<details open><summary>Deterministic Gate Failures</summary><ul>"
        + "".join(f"<li>{escape(str(x))}</li>" for x in hard_list)
        + "</ul></details>"
    ) if hard_list else ""

    sections = {
        "font": escape(meta["font"]),
        "verdict": verdict,
        "label": LABELS[verdict],
        "summary": required(review["summary"]),
        "sha": escape(meta["sha256"]),
        "instance": escape(meta["instance"]),
        "renderer": escape(meta["renderer"]),
        "original": escape("Original: " + meta["original"] if meta.get("original") else "Original face unavailable"),
        "arch_pills": "".join(pills),
        "issue_count": str(issue_count),
        "plates": "".join(plates),
        "demo": demo_html,
        "demo_font": demo_uri,
        "tofu_font": tofu_uri,
        "deterministic_table": build_deterministic_table(gates, meta=meta),
        "checks": "".join(cards),
        "findings": f'<div id="findings"><h3>2C. Actionable Findings &amp; Repair Prompts</h3><div class="grid">{"".join(findings_html)}</div></div>' if findings_html else "",
        "combined": f'<div id="combined-prompt"><h3>Combined Repair Prompt</h3>{prompt_block("all", chr(10).join(prompts))}</div>' if prompts else "",
        "loop_nav": loop_nav,
        "loop_section": loop_sec,
        "limitations": required(review["limitations"]),
        "failures": failures_html,
    }
    return Template(TEMPLATE.read_text(encoding="utf-8")).substitute(sections)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("review", type=Path)
    parser.add_argument("--font", type=Path, help="Audited font if evidence was relocated")
    parser.add_argument("--rounds", type=Path, help="Optional rounds.json from poj-auto-refine")
    parser.add_argument("--scope", type=Path, help="Optional scope JSON (out-of-scope codepoints/features/chars, "
                        "visually verified false positives); see apply_scope()")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        html = render(args.evidence, args.review, args.font, args.rounds, args.scope)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = None
        try:
            with NamedTemporaryFile(mode="w", encoding="utf-8", dir=args.out.parent, delete=False) as f:
                tmp_path = Path(f.name)
                f.write(html)
            os.chmod(tmp_path, 0o644)
            tmp_path.replace(args.out)
        except BaseException:
            if tmp_path is not None:
                tmp_path.unlink(missing_ok=True)
            raise
        print(args.out)
    except (KeyError, IndexError, TypeError, ValueError, OSError, subprocess.SubprocessError) as err:
        parser.exit(1, f"Cannot build report: {err}\n")


if __name__ == "__main__":
    main()
