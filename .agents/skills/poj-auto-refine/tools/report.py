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
import unicodedata
from html import escape
from pathlib import Path
from string import Template
from tempfile import NamedTemporaryFile

TOOLS_DIR = Path(__file__).resolve().parent
TEMPLATE = TOOLS_DIR.parent / "templates/report.html"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
from demo import demo_sections, neighbor_reference_rows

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


NEIGHBOR_ISSUES = ("I-03", "I-04", "I-06", "I-07")


def _units(gates: dict, key: str) -> str:
    """Neighbour threshold in font units, without a trailing .0."""
    val = gates.get(key)
    return "?" if val is None else f"{val:g}"


def validate_neighbor_gate(gates: dict, checks: dict) -> None:
    """A tone mark touching the letter beside it must surface as an 'issue' in a placement category."""
    nb = gates.get("neighbor_collisions") or []
    if nb and not any(checks[gid]["status"] == "issue" for gid in NEIGHBOR_ISSUES):
        raise ValueError(
            f"Tone mark touches a neighbouring letter ({', '.join(t for t, _d in nb[:5])}), "
            f"so one of {list(NEIGHBOR_ISSUES)} must be marked 'issue'"
        )


def validate_marks_gate(gates: dict, checks: dict) -> None:
    """A tone mark that stands beside or in its letter must surface as an 'issue' in its category."""
    from mark_place import issue_of
    for item in gates.get("marks_misplaced") or []:
        gid = issue_of(item)
        if checks[gid]["status"] != "issue":
            raise ValueError(f"The mark of '{item[1]}' ({item[0]}) stands off its place (beside, in, too high or too low, or aside), so {gid} must be marked 'issue'")
    if gates.get("marks_error") and checks["I-06"]["status"] == "pass":
        raise ValueError("The place of the marks could not be measured, so I-06 cannot be marked 'pass'")


def marks_gate_row(gates: dict) -> tuple:
    """Gate-table row for the place of every tone mark against the font's own accents."""
    from mark_place import names
    label = "Tone marks on their letters (I-03/I-05/I-06/I-07/I-08)"
    if "marks_misplaced" not in gates:
        return (label, "N/A", True, "Not measured: this evidence predates the mark place gate; run prepare.py again.")
    if gates.get("marks_error"):
        return (label, "Not run", False, f"The measure stopped with an error: {gates['marks_error']}")
    bad, adv, missed = gates["marks_misplaced"], gates.get("marks_advisory") or [], gates.get("marks_not_measured") or []
    tail = f" To judge by eye: {names(adv)}." if adv else ""
    if missed:
        tail += f" Not measured, judge by eye: {', '.join(dict.fromkeys(missed[:12]))}" + (f" … ({len(missed)} in all)." if len(missed) > 12 else ".")
    if bad:
        return (label, f"Fail ({len({(b[0], b[1]) for b in bad})})", False,
                f"Beside or in the letter, or not in line with the font's other accents: {names(bad)}. Each needs an anchor (GPOS mark) or a composed glyph where the font puts its own accents on that letter; a mark that is listed as spaced needs the GDEF mark class and no advance, and fi̍ a lookup before f and i are joined." + tail)
    return (label, "Pass", True, "Every tone mark stands where the font puts its own accents, in every input order and every letter feature." + tail)


def validate_text_gate(gates: dict, checks: dict) -> None:
    """Hard findings in running text and in Apple's engine must surface as an 'issue' in their category."""
    from prepare import text_faults
    for _kind, gid, what, items in text_faults(gates):
        if checks[gid]["status"] != "issue":
            raise ValueError(f"{what} ({', '.join(items[:5])}), so {gid} must be marked 'issue'")
    for key in ("text", "apple"):
        if (gates.get(key) or {}).get("error") and checks["I-06"]["status"] == "pass":
            raise ValueError(f"The gate '{key}' could not be measured, so I-06 cannot be marked 'pass'")


def text_gate_rows(gates: dict) -> list:
    """Gate-table rows for running text (text_check.py) and Apple's engine (apple_check.py)."""
    from prepare import text_faults
    hyphen, inside, six, drawn, apple = ("Hyphen after the raised ⁿ / ᴺ (I-04)", "Tone marks inside words (I-05/I-06)", "Tone 6, caron (I-06/I-07, optional tone)",
                                         "Dot of o͘ and raised letters drawn like the font (I-03/I-04, advisory)", "Same text in Apple's engine (I-06)")
    old = "Not measured: this evidence predates the check; run prepare.py again."
    hard = {}
    for kind, _gid, what, items in text_faults(gates):
        hard.setdefault(kind, []).append(f"{what}: {', '.join(items[:8])}" + (f" … ({len(items)})" if len(items) > 8 else ""))
    rows = []
    t = gates.get("text")
    if not t or not t.get("checked"):
        why = old if not t else f"The measure stopped with an error: {t['error']}" if t.get("error") else "Not measured: " + t.get("why", "")
        rows += [(label, "Not run" if t and t.get("error") else "N/A", not (t and t.get("error")), why) for label in (hyphen, inside, six, drawn)]
    else:
        n = t.get("counts") or {}
        names = lambda key, f=lambda x: str(x[0]): ", ".join(f(x) for x in t[key][:8]) + (" …" if n.get(key, 0) > 8 else "")
        first = lambda s: s[:1].upper() + s[1:]
        if "hyphen" in hard:
            rows.append((hyphen, f"Fail ({n.get('hyphen_under', len(t['hyphen_under']))})", False, first(hard["hyphen"][0]) + f", up to {-t['hyphen_under'][0][1]:.3f} em. finish.py gives the hyphen its room."))
        elif t["hyphen_under"]:
            rows.append((hyphen, "Review", True, f"The hyphen starts up to {-t['hyphen_under'][0][1]:.3f} em before the raised letter ends: {names('hyphen_under')}."))
        else:
            rows.append((hyphen, "Pass", True, "After every letter the hyphen starts beside the raised letter (siaⁿ-im, SIAᴺ-IM)."))
        if "word" in hard:
            rows.append((inside, f"Fail ({n.get('word_marks', len(t['word_marks']))})", False, ". ".join(map(first, hard["word"])) + ". The form that the letter takes in the word needs an anchor of its own."))
        else:
            rows.append((inside, "Pass", True, "Every mark stands on the forms its letter takes inside words (fi, joined and alternate forms) as the font's own accents do."))
        notes = [f"The caron may run into its letter: {names('tone6_touch')}."] if t["tone6_touch"] else []
        notes += [f"Other place than the circumflex: {names('tone6_faults', lambda x: f'{x[0]} ({x[1]})')}."] if t["tone6_faults"] else []
        notes += [f"Cannot be shown: {names('tone6_missing', str)}."] if t["tone6_missing"] else []
        notes += [f"The caron comes too close to the raised letter: {names('tone6_raised_n')}."] if t.get("tone6_raised_n") else []
        notes += [f"In optional forms the dot of ǒ͘ has no place: {names('tone6_optional', lambda x: f'{x[1]} ({x[0]})')}."] if t.get("tone6_optional") else []
        own = f" The designer's own ready-made letters, not judged: {names('tone6_designers')}." if t["tone6_designers"] else ""
        if "tone6" in hard:
            rows.append((six, f"Fail ({n.get('tone6_beside', len(t['tone6_beside']))})", False, " ".join([". ".join(map(first, hard["tone6"])) + ". The letter has no anchor for the caron."] + notes) + own))
        else:
            rows.append((six, "Review" if notes else "Pass", True, (" ".join(notes) or "Every caron stands on its letter, clear of it, where the circumflex stands.") + own))
        notes = [f"The dot is set by an anchor and stands too far off: {names('dot_anchored', lambda x: f'{x[0]} {x[1]:.3f} em')}."] if t["dot_anchored"] else []
        notes += [f"The dot has another shape than the full stop and the dots of i and ü: {names('dot_shape')}."] if t["dot_shape"] else []
        notes += [f"The dot stands over the middle of the letter, not at its right: {names('dot_middle')}."] if t["dot_middle"] else []
        size, thin = ([x for x in t["raised_n_size"] if x[1] == k] for k in ("size", "thin"))
        notes += [f"Raised letter of nearly full height: {', '.join(x[0] for x in size)}."] if size else []
        notes += [f"The strokes of ᴺ have {thin[0][2]:.0%} of the width of those of ⁿ."] if thin else []
        notes += [f"The printed writing lines have gaps: {names('line_breaks', lambda x: f'{x[0]} {x[1]:.3f} em')}."] if t.get("line_breaks") else []
        rows.append((drawn, "Review" if notes else "Pass", True, " ".join(notes) or "The dot has the shape of the font's dots and stands at the right; ⁿ and ᴺ are small and of one weight."))
    a = gates.get("apple")
    if not a or not a.get("checked"):
        err = bool(a and a.get("error"))
        rows.append((apple, "Not run", not err, old if not a else f"The measure stopped with an error: {a['error']}" if err else f"Not checked: {a.get('why', '')}. Look at the font in Safari or Pages on a Mac before it is published."))
    elif "apple" in hard:
        rows.append((apple, "Fail", False, f"{hard['apple'][0][:1].upper() + hard['apple'][0][1:]}, up to {a['worst']:.3f} em. Mark lookups have to come after all lookups that change a width (mark_order.py), and every written letter needs an anchor."))
    elif a["marks"] or a["white"]:
        rows.append((apple, "Review", True, f"Small differences, up to {a['worst']:.3f} em: " + ", ".join(list(dict.fromkeys(x[0] for x in a["marks"] + a["white"]))[:8]) + "."))
    else:
        rows.append((apple, "Pass", True, f"{a['strings']} letters and words look the same in Apple's engine and in HarfBuzz."))
    return rows


def validate_style_gate(gates: dict, checks: dict) -> None:
    """An added mark that is not drawn like the font's own marks must surface as an 'issue' in its category."""
    from style_check import issue_of
    for code, _case, detail in gates.get("style_mismatches") or []:
        gid = issue_of(code)
        if checks[gid]["status"] != "issue":
            raise ValueError(f"Style mismatch '{code}: {detail}' requires {gid} to be marked 'issue'")
    if gates.get("style_error") and checks["I-06"]["status"] == "pass":
        raise ValueError("The style check could not be run, so I-06 cannot be marked 'pass'")


def style_gate_row(gates: dict) -> tuple:
    """Gate-table row for the style of the added marks against the font's own marks."""
    label = "Added marks vs. the font's own marks, per case (I-03/I-04/I-06)"
    if "style_mismatches" not in gates:
        return (label, "N/A", True, "Not measured: this evidence predates the style gate; run prepare.py again.")
    if gates.get("style_error"):
        return (label, "Not run", False, f"The style check stopped with an error: {gates['style_error']}")
    if not gates.get("style_checked"):
        return (label, "N/A", True, "No --original reference provided (N/A): nothing to compare the added marks with.")
    sm, adv = gates["style_mismatches"], gates.get("style_advisory") or []
    if sm:
        return (label, f"Fail ({len(sm)})", False, "; ".join(d for _c, _k, d in sm[:4]) + (" …" if len(sm) > 4 else ""))
    tail = f" {len(adv)} smaller difference(s) to judge by eye on plate 01: " + "; ".join(d for _c, _k, d in adv[:2]) + (" …" if len(adv) > 2 else "") if adv else ""
    missed = gates.get("style_not_compared") or []
    if missed:
        tail += " Not compared, judge by eye: " + "; ".join(f"{n} ({c}): {why}" for n, c, why in missed) + "."
    done = gates.get("style_compared")
    if done == []:
        lead = "No added mark could be compared." if missed else "Nothing was added: the original already has these marks."
        return (label, "N/A", True, lead + tail)
    what = "The added marks" if done is None else f"{len(done)} added mark(s) ({', '.join(done)})"
    return (label, "Pass", True,
            what + " follow the line count, weight, size class and dot shape of the font's own marks of the same case."
            + tail)


def dot_gate_row(gates: dict) -> tuple:
    """Gate-table row for the white between o / O and the dot above right beside it (advisory, never gating)."""
    label = "Dot of o͘ / O͘ beside its letter (I-03, advisory)"
    if "dot_far" not in gates:
        return (label, "N/A", True, "Not measured: this evidence predates the dot measure; run prepare.py again.")
    if gates.get("dot_error"):
        return (label, "Not run", True, f"The measure stopped with an error: {gates['dot_error']}")
    if not gates.get("dot_checked"):
        return (label, "N/A", True, "Not measured: dot_near.py is not part of this package.")
    if not gates.get("dot_has"):
        return (label, "N/A", True, "The font has no dot above right (U+0358) to measure.")
    if not gates.get("dot_forms"):
        return (label, "N/A", True, "Not measured: no glyph draws the dot beside its letter (a mark rule places it, or the "
                "outlines are not TrueType). Judge o͘ ó͘ ò͘ ô͘ ō͘ o̍͘ ŏ͘ and the capitals by eye.")
    own = " and ".join({"lower": "o͘", "upper": "O͘"}[c] for c in gates.get("dot_own_rule") or [])
    if gates.get("dot_judged", 1) == 0:
        return (label, "N/A", True, f"Not judged: the font sets {own} by a mark rule of its own, so text does not show the drawn "
                "forms. Judge o͘ ó͘ ò͘ ô͘ ō͘ o̍͘ ŏ͘ and the capitals by eye.")
    aim = gates.get("dot_aim") or {}
    aims = ", ".join(f"{'o' if k == 'lower' else 'O'} {v:.3f} em" for k, v in aim.items())
    far, held, touch = gates["dot_far"], gates.get("dot_held") or [], gates.get("dot_touch") or []
    counts = gates.get("dot_counts") or {"far": len(far), "held": len(held), "touch": len(touch)}
    names = lambda rows: ", ".join(str(r[0]) for r in rows[:8]) + (" ..." if len(rows) > 8 else "")
    why = {"mark": "the tone mark", "stroke": "a stroke of the letter", "centre": "it stands over the letter already",
           "hull": "the opening of the letter", "most": "the most a dot is moved"}
    kept = f" {own} is set by a mark rule of the font and was not judged: look at it." if own else ""
    if held:
        reasons = sorted({why.get(r[2], "no place nearer") for r in held})
        kept += (f" {counts['held']} form(s) stand further off and cannot come nearer ({'; '.join(reasons)}): {names(held)}."
                " Look at them: where a wide tone mark holds the dot, it stands at another place than on the plain letter.")
    if far or touch:
        parts = []
        if far:
            parts.append(f"The dot stands further from its letter than type designers set it (aim: {aims}; white now up to "
                         f"{max(r[1] for r in far):.3f} em) in {counts['far']} form(s): {names(far)}.")
        if touch:
            parts.append(f"Less than 0.02 em is left between the dot and its letter in {counts['touch']} form(s): {names(touch)}.")
        return (label, f"Review ({counts['far'] + counts['touch']})", True,
                " ".join(parts) + kept + " Look at ho͘ kō͘ chó͘-sian sò͘-liōng hăn-tó͘-luh; `dot_near.py FONT --out DST` moves the dot "
                "to its letter, shortens the advance by what the dot gave up and keeps what follows clear of the dot.")
    return (label, "Pass", True,
            f"In {gates.get('dot_judged', gates['dot_forms']) - counts['held']} of the {gates.get('dot_judged', gates['dot_forms'])} glyph(s) that draw the dot, it stands no more than 0.01 em further from the body of its "
            f"letter than the aim ({aims}); nowhere is it nearer than 0.02 em." + kept
            + (" Fixed-pitch font: the dot was measured inside the cell." if gates.get("dot_fixed_pitch") else ""))


def raised_n_gate_row(gates: dict) -> tuple:
    """Gate-table row for the white between a letter and the raised nasal letter after it (advisory, never gating)."""
    label = "Raised ⁿ / ᴺ beside its letter (I-04, advisory)"
    if "raised_n_far" not in gates:
        return (label, "N/A", True, "Not measured: this evidence predates the raised-letter measure; run prepare.py again.")
    if gates.get("raised_n_error"):
        return (label, "Not run", True, f"The measure stopped with an error: {gates['raised_n_error']}")
    if not gates.get("raised_n_checked"):
        return (label, "N/A", True, "Not measured: sup_near.py is not part of this package.")
    white = gates.get("raised_n_white") or {}
    if not white or not any(v.get("pairs") for v in white.values()):
        return (label, "N/A", True, "The font has no raised nasal letter to measure.")
    aims = ", ".join(f"{k} {v['aim']:.3f} em" for k, v in white.items())
    if gates.get("raised_n_fixed_pitch"):
        return (label, "N/A", True, "Fixed-pitch font: the raised letter keeps its place in the cell, as designers set their own.")
    far = gates["raised_n_far"]
    touch = gates.get("raised_n_touch") or []
    loose = gates.get("raised_n_loose") or []
    manner = [k for k, v in white.items() if v.get("joined")]
    if far or touch or loose:
        def letters(rows, value):
            """One entry per letter and raised letter: the tone forms of a letter are counted, not listed."""
            seen = {}
            for row in rows:
                key = "".join(c for c in unicodedata.normalize("NFD", row[0]) if not unicodedata.combining(c) or c in "\u0358\u0324")
                key = unicodedata.normalize("NFC", key)
                if key not in seen:
                    seen[key] = [row[0], value(row), 0]
                seen[key][2] += 1
            out = [(f"{key if n > 1 else t} {v}".strip()) + (f" ({n} tone forms)" if n > 1 else "") for key, (t, v, n) in list(seen.items())[:8]]
            return "; ".join(out) + (" …" if len(seen) > 8 else "")
        parts = []
        dotted = lambda r: "\u0324" in unicodedata.normalize("NFD", r[0])
        far_poj, far_low = [r for r in far if not dotted(r)], [r for r in far if dotted(r)]
        if far_poj:
            parts.append("Further from its letter than the font's ordinary letters stand from each other (that white: " + aims + "): "
                         + letters(far_poj, lambda r: f"+{r[2]:.3f} em") + ".")
        if far_low:
            parts.append("Further from o̤ or ṳ than from the plain letter: " + letters(far_low, lambda r: f"+{r[2]:.3f} em") + ".")
        if touch:
            parts.append("Touching the letter before it: " + letters(touch, lambda r: f"(clear after {r[3]:.3f} em)") + "."
                         + (" This face draws writing rules with every glyph: a move to the right by kerning would break them. After o̤ and ṳ, sup_near.py --out extends the filler rules (guidefill.N) that the font has for o and u; other touching pairs stay."
                            if gates.get("raised_n_ruled") else ""))
        if loose:
            parts.append("A tone mark is not placed on its letter by any rule and hangs after it: " + letters(loose, lambda r: "")
                         + ". Kerning would carry the mark along; it needs an anchor on this form of the letter.")
        counts = gates.get("raised_n_counts") or {"far": len(far), "touch": len(touch), "loose": len(loose)}
        if sum(counts.values()) > len(far) + len(touch) + len(loose):
            parts.append(f"(In all {counts['far']} too far, {counts['touch']} touching, {counts['loose']} loose; evidence.json lists the first 40 of each.)")
        return (label, f"Review ({sum(counts.values())})", True,
                " ".join(parts) + " Look at khòaⁿ siaⁿ-im sìⁿ-miâ SIAᴺ-IM; `sup_near.py FONT --out DST` moves the far and the touching pairs by kerning.")
    return (label, "Pass", True,
            "After every vowel with every tone, and after h, the raised letter stands no more than 0.05 em further off "
            "than the font's ordinary letters stand from each other (that white: " + aims + "), except under the diagonal of A and "
            "where it has no room to come nearer, "
            + ("and the letters of this font touch each other by design, the raised letter too."
               if manner else "and it touches none of them."))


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
                                 to cover every flag of that feature; "reason" is required).
                                 Use feature "neighbor" with the pair as text (e.g. "Tī") for a verified
                                 neighbor_collisions item, feature "mark" with the cluster as text (e.g. "M̋") for a
                                 verified marks_misplaced item, and feature "style" with the style code as text
                                 (e.g. "weight") for a verified style_mismatches item.
                                 The items of the gates "text" and "apple" have the features "hyphen", "word", "tone6"
                                 and "apple", with the text as it is listed.
    out_of_scope_chars also drops neighbor_collisions / neighbor_advisory pairs that contain them.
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
    nb_kept, nb_oos = [], []
    for item in gates.get("neighbor_collisions") or []:
        hit = next((fp for fp in fps if fp.get("feature") == "neighbor" and fp.get("text", item[0]) == item[0]), None)
        if hit:
            moved_fp.append({"flag": ["neighbor", item[0], "touch"], "reason": hit["reason"], "evidence": hit.get("evidence", "")})
        elif oos_text(item[0]):
            nb_oos.append(item)
        else:
            nb_kept.append(item)
    if "neighbor_collisions" in gates:
        gates["neighbor_collisions"] = nb_kept
        gates["neighbor_advisory"] = [a for a in gates.get("neighbor_advisory") or [] if not oos_text(a[0])]
    mp_kept, mp_oos = [], []
    for item in gates.get("marks_misplaced") or []:
        hit = next((fp for fp in fps if fp.get("feature") == "mark" and fp.get("text", item[1]) == item[1]), None)
        if hit:
            moved_fp.append({"flag": ["mark", item[1], item[3]], "reason": hit["reason"], "evidence": hit.get("evidence", "")})
        elif item[0] in feats or oos_text(item[1]):
            mp_oos.append(item)
        else:
            mp_kept.append(item)
    if "marks_misplaced" in gates:
        gates["marks_misplaced"] = mp_kept
    if mp_oos:
        ex.setdefault("marks_misplaced", []).extend(mp_oos)
    for feat, gate, keys in (("hyphen", "text", ("hyphen_under",)), ("word", "text", ("word_marks",)), ("tone6", "text", ("tone6_beside",)),
                             ("apple", "apple", ("marks", "white", "glyphs", "fallback"))):
        for key in keys:
            rows, kept = (gates.get(gate) or {}).get(key), []
            for item in rows or []:
                text = item if isinstance(item, str) else item[0]
                hit = next((fp for fp in fps if fp.get("feature") == feat and fp.get("text", text) == text), None)
                if hit:
                    moved_fp.append({"flag": [feat, text, key], "reason": hit["reason"], "evidence": hit.get("evidence", "")})
                elif oos_text(text):
                    ex.setdefault(gate, []).append([key, text])
                else:
                    kept.append(item)
            if rows:
                gates[gate][key] = kept
    st_kept = []
    for item in gates.get("style_mismatches") or []:
        hit = next((fp for fp in fps if fp.get("feature") == "style" and fp.get("text", item[0]) == item[0]), None)
        if hit:
            moved_fp.append({"flag": ["style", item[0], item[2]], "reason": hit["reason"], "evidence": hit.get("evidence", "")})
        else:
            st_kept.append(item)
    if "style_mismatches" in gates:
        gates["style_mismatches"] = st_kept
    if nb_oos:
        ex.setdefault("neighbor_collisions", []).extend(nb_oos)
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
    if ex.get("neighbor_collisions"):
        parts.append(f"{len(ex['neighbor_collisions'])} out-of-scope tone-mark/neighbour pair(s) excluded")
    if ex.get("marks_misplaced"):
        parts.append(f"{len(ex['marks_misplaced'])} out-of-scope mark place item(s) excluded")
    for key, label in (("text", "running-text"), ("apple", "Apple-engine")):
        if ex.get(key):
            parts.append(f"{len(ex[key])} out-of-scope {label} item(s) excluded")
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
        ("Neutral-tone double hyphen (--) preservation (I-10)", "Pass" if gates["double_hyphen_preserved"] else "Fail", bool(gates["double_hyphen_preserved"]), "Two separate hyphen glyphs preserved in o̍h--o͘h." if gates["double_hyphen_preserved"] else "Double hyphen (--) collapsed into a single glyph."),
        ("Context × feature sweep (I-01/I-03/I-05–I-10)", "Pass" if not gates["context_sweep_flags"] else f"Flagged ({len(gates['context_sweep_flags'])})", not gates["context_sweep_flags"], f"{len(gates['features'])} exposed features checked." if not gates["context_sweep_flags"] else "; ".join(f"{f}:{r}({t})" for f, t, r in gates["context_sweep_flags"][:5])),
        marks_gate_row(gates),
        neighbor_gate_row(gates),
        style_gate_row(gates),
        raised_n_gate_row(gates),
        dot_gate_row(gates),
        *text_gate_rows(gates),
        ("Composite hmtx.lsb == xMin (I-09)", ("N/A" if not is_glyf else ("Pass" if not gates["lsb_mismatches"] else f"Fail ({len(gates['lsb_mismatches'])})")), not gates["lsb_mismatches"], "Non-glyf (CFF) font (N/A)." if not is_glyf else ("All POJ glyphs aligned to actual bounds." if not gates["lsb_mismatches"] else str(gates["lsb_mismatches"][:4]))),
        ("Original latn features kept (I-10)", ("N/A" if not has_orig else ("Review" if gates.get("original_differs") else "Pass" if not gates["lost_original_features"] else "Fail")), not gates["lost_original_features"], "No --original reference provided (N/A)." if not has_orig else (f"The original is another version of this font ({gates['original_differs']['original']}, here {gates['original_differs']['font']}; {gates['original_differs']['glyphs_only_in_original']} glyph(s) only in the original): its features cannot be called lost. Compare with the designer's file of the same version." if gates.get("original_differs") else "All original GSUB/GPOS features intact." if not gates["lost_original_features"] else ", ".join(gates["lost_original_features"]))),
        ("Monospace cell width (I-11)", "Pass" if not gates["monospace_mismatches"] else "Fail", not gates["monospace_mismatches"], (f"Fixed {gates['monospace_cell']} units." if gates["monospace_cell"] else "Proportional font (N/A).") if not gates["monospace_mismatches"] else str(gates["monospace_mismatches"])),
        ("CJK vmtx coverage (I-11)", "Pass" if not gates["vmtx_missing_count"] else f"Fail ({gates['vmtx_missing_count']})", not gates["vmtx_missing_count"], "All glyphs have vertical metrics (or non-CJK font)." if not gates["vmtx_missing_count"] else str(gates["vmtx_missing_sample"])),
    ]
    adv = gates.get("context_sweep_advisory") or []
    lsb_other = gates.get("lsb_mismatches_other_count") or 0
    nb_adv = gates.get("neighbor_advisory") or []
    if adv or lsb_other or nb_adv:
        bits = []
        nb_tight = [a for a in nb_adv if a[2] == "tight"]
        nb_native = [a for a in nb_adv if a[2] != "tight"]
        if nb_tight:
            bits.append(f"{len(nb_tight)} tone mark(s) within {_units(gates, 'neighbor_tight_units')}u of the letter beside them: "
                        + "; ".join(f"{t} {d}u" for t, d, _k in nb_tight[:6]) + " — review at reading size")
        if nb_native:
            bits.append(f"{len(nb_native)} tone mark(s) touching a neighbour that already overlaps a plain l or i "
                        "(script join or swash): " + "; ".join(t for t, _d, _k in nb_native[:6]) + " — review visually")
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


def neighbor_gate_row(gates: dict) -> tuple:
    """Gate-table row for the tone mark vs. neighbouring letter clearance."""
    label = "Tone mark vs. neighbouring letters (I-03/I-04/I-06/I-07)"
    if "neighbor_collisions" not in gates:
        return (label, "N/A", True, "Not measured: this evidence predates the neighbour-clearance gate; run prepare.py again.")
    nb = gates["neighbor_collisions"]
    touch = _units(gates, "neighbor_touch_units")
    if nb:
        return (label, f"Fail ({len(nb)})", False,
                f"Mark ink closer than {touch}u to the letter beside it: " + "; ".join(f"{t} {d}u" for t, d in nb[:8])
                + (" …" if len(nb) > 8 else ""))
    return (label, "Pass", True,
            f"{gates.get('neighbor_pairs_checked', 0)} written syllable pairs checked (jī, Tī, chiū, īⁿ, o͘h …): "
            f"no tone mark within {touch}u of the letter beside it.")


def neighbor_section(gates: dict, spec_rows: list) -> tuple[str, str]:
    """Live 'tone mark vs. neighbouring letter' block for Part 2A -> (html, text the specimen font must cover)."""
    if "neighbor_collisions" not in gates:
        return "", ""
    import unicodedata as ud

    def bare(txt):
        return "".join(c for c in ud.normalize("NFD", txt) if not ud.combining(c))

    cards, pool = [], []
    items = [(t, d, "touch") for t, d in gates["neighbor_collisions"][:24]]
    items += [tuple(a) for a in (gates.get("neighbor_advisory") or [])[:12]]
    kinds = {"touch": ("issue", "Touching"), "tight": ("inconclusive", "Tight"), "native-overlap": ("inconclusive", "Native overlap")}
    for text, gap, kind in items:
        cls, word = kinds.get(kind, ("inconclusive", kind))
        pool.append(text + bare(text))
        ref = "" if bare(text) == text else f'<span class="pair-ref">{escape(bare(text))}</span>'  # fi has no other form
        cards.append(
            f'<div class="pair-card {cls}"><p class="specimen pair-glyphs" lang="nan-Latn">{escape(text)}{ref}</p>'
            f'<span class="badge {cls}">{word} · {gap}u</span></div>'
        )
    strips = []
    for row in spec_rows:
        pool.append(row["text"])
        strips.append(f'<h4>{escape(row["label"])}</h4><p class="specimen pair-strip" lang="nan-Latn">{escape(row["text"])}</p>')
    touch, tight = _units(gates, "neighbor_touch_units"), _units(gates, "neighbor_tight_units")
    n_hard = len(gates["neighbor_collisions"])
    n_soft = len(gates.get("neighbor_advisory") or [])
    if cards:
        lead = (f"{n_hard} touching and {n_soft} advisory pair(s) out of {gates.get('neighbor_pairs_checked', 0)} checked. "
                "Each card sets the pair in the audited font beside its untoned form (grey).")
    else:
        lead = (f"{gates.get('neighbor_pairs_checked', 0)} written syllable pairs checked; no tone mark comes within "
                f"{tight}u of the letter beside it.")
    html = (
        '<div id="neighbor-clearance"><h3>2A · Tone Mark vs. Neighbouring Letters</h3>'
        f'<p class="muted">A tone mark must not touch or crowd the letter beside it: the dot of <code>j</code> under the macron '
        f'in <code>jī</code>, the bar of <code>T</code> in <code>Tī</code>, the dot of <code>i</code> in <code>chiū</code> and '
        f'<code>lâi</code>, <code>ⁿ</code> in <code>īⁿ</code>, the hook of <code>f</code> in <code>fì</code> and plain <code>fi</code>. Ink closer than {touch}u (1% of the em) fails the gate; closer than {tight}u (2.5%) is '
        f'listed for review at reading size. <code>build_poj.py</code> kerns such pairs apart automatically '
        f'(<code>--neighbor-kerns-only</code> on a built font). {lead}</p>'
        + (f'<div class="pair-grid">{"".join(cards)}</div>' if cards else "")
        + f'<details{"" if cards else " open"}><summary>Reference pairs in the audited font</summary>{"".join(strips)}</details>'
        '</div>'
    )
    return html, "\n".join(pool)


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
    validate_marks_gate(gates, checks)
    validate_text_gate(gates, checks)
    validate_neighbor_gate(gates, checks)
    validate_style_gate(gates, checks)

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
        caption = escape(meta.get("image_titles", {}).get(name) or name[:-4].replace("-", " ").title())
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

    nb_html, nb_text = neighbor_section(gates, neighbor_reference_rows())
    demo_html, demo_uri, tofu_uri = demo_sections(candidate, extra_text=nb_text)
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
        "neighbor_section": nb_html,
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
