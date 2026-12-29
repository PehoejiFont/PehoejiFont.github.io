#!/usr/bin/env python3
"""Build the Part-1 live interactive HTML specimen with a PojTofuTrap fallback blocker."""
import base64
import json
import subprocess
import sys
import unicodedata as ud
from html import escape
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
from tofu_font import build_tofu_trap_data_uri

MARKS = {2: "\u0301", 3: "\u0300", 5: "\u0302", 7: "\u0304", 8: "\u030d", 9: "\u0306"}
SET_LANG = {"pfs": "hak-Latn"}


def find_specimens_path() -> Path:
    p = TOOLS_DIR.parent / "data/poj-specimens.json"
    if p.is_file():
        return p
    raise FileNotFoundError("Cannot locate data/poj-specimens.json")


def marked_rows(matrix):
    for row in matrix:
        base = ud.normalize("NFD", row["base"])
        cases = (base, "Ng", "NG") if base == "ng" else (base, base.upper())
        for case in cases:
            forms = []
            tones_seen = []
            for sample in row["samples"]:
                t = sample["tone"]
                if t in MARKS and t not in tones_seen:
                    tones_seen.append(t)
                    forms.append(ud.normalize("NFC", case[0] + MARKS[t] + case[1:]))
            for t in (9,):
                if t not in tones_seen:
                    tones_seen.append(t)
                    forms.append(ud.normalize("NFC", case[0] + MARKS[t] + case[1:]))
            if forms:
                yield " ".join(forms)


def neighbor_reference_rows(spec: dict | None = None) -> list:
    """Rows of plate 03 that set tone marks beside neighbouring letters (sections of kind 'neighbors')."""
    if spec is None:
        spec = json.loads(find_specimens_path().read_text(encoding="utf-8"))
    return [r for sec in spec["plates"]["03-spotlight-ou-nasal"]["sections"] if sec.get("kind") == "neighbors"
            for r in sec["rows"]]


def demo_sections(font_path: Path, extra_text: str = ""):
    spec = json.loads(find_specimens_path().read_text(encoding="utf-8"))
    demo = spec["demo"]
    matrix = spec["plates"]["04-combined-words"]["matrix"]
    text_pool = []

    def specimen(value, lang="nan-Latn", cls="specimen"):
        text_pool.append(value)
        return f'<p class="{cls}" lang="{lang}">{escape(value)}</p>'

    inventory = "".join(
        f'<h3>{escape(label)}</h3>' + specimen("  ".join(items))
        for label, items in demo["inventory"].items()
    )
    tones = "".join(specimen(value) for value in marked_rows(matrix))
    words = specimen("  ".join(demo["words"]))
    neighbors = "".join(f'<h3>{escape(r["label"])}</h3>' + specimen(r["text"]) for r in neighbor_reference_rows(spec))
    article = demo["article"]

    versions = (
        f'<article><h3>POJ / Pe̍h-ōe-jī</h3>{specimen(article["poj"], "nan-Latn", "specimen poj-only")}</article>'
        f'<article><h3>Han-Lo / 漢羅</h3>{specimen(article["hanlo"], "nan-Hant", "specimen hanlo-mix")}</article>'
    )
    pfs_article = (
        (f'<article><h3>Hakka Pha̍k-fa-sṳ</h3>{specimen(article["pfs"], "hak-Latn", "specimen poj-only")}</article>' if article.get("pfs") else "")
        + (f'<article><h3>Hakka Han-Lo / 客語漢羅</h3>{specimen(article["pfs_hanlo"], "hak-Hant", "specimen hanlo-mix")}</article>' if article.get("pfs_hanlo") else "")
    )
    # Separate sets (special POJ, KPL, PFS): only what differs from POJ, from plates 08-10
    other_sets = ""
    for cfg in spec["plates"].values():
        if "set" not in cfg:
            continue
        lang = SET_LANG.get(cfg["set"], "nan-Latn")
        rows = "".join(
            f'<h3>{escape(r["label"])}</h3>' + specimen(r["text"], lang)
            for sec in cfg["sections"] if sec["size"] > 16 for r in sec["rows"]
        )
        other_sets += (
            f'<div class="subblock" id="set-{cfg["set"]}"><h4>{escape(cfg["title"])}</h4>{rows}'
            + (pfs_article if cfg["set"] == "pfs" else "") + '</div>'
        )

    sections = (
        '<section id="live-demo">'
        '<div class="demo-head">'
        '<div><h3>Interactive Live Specimen (Tofu-Trapped)</h3>'
        '<p class="muted">Missing Latin/POJ glyphs hit the embedded <code>PojTofuTrap</code> fallback font (crossed box) rather than silently borrowing OS fonts. Hanji characters in the Han-Lo sample use system CJK fallback on Pure-POJ faces.</p></div>'
        '<div class="demo-controls" role="group" aria-label="Specimen display controls">'
        '<span class="ctrl-label">Size:</span>'
        '<button type="button" class="ctrl-btn" data-size="1.15rem" aria-pressed="false">18px</button>'
        '<button type="button" class="ctrl-btn active" data-size="1.45rem" aria-pressed="true">23px</button>'
        '<button type="button" class="ctrl-btn" data-size="2rem" aria-pressed="false">32px</button>'
        '<span class="ctrl-label">Tracking:</span>'
        '<button type="button" class="ctrl-btn active" data-ls="0em" aria-pressed="true">0em</button>'
        '<button type="button" class="ctrl-btn" data-ls="0.06em" aria-pressed="false">+0.06em</button>'
        '<button type="button" class="ctrl-btn" data-ls="0.14em" aria-pressed="false">+0.14em (liga-off test)</button>'
        '</div></div>'
        '<div id="live-stage">'
        '<div class="subblock"><h4>POJ: consonants, finals &amp; nasals</h4>'
        + inventory
        + f'<p class="muted">Inventory reference: <a href="{escape(demo["source"])}">SiangSiangTuiTui symbol sets</a></p></div>'
        '<div class="subblock" id="tones"><h4>POJ: all tone-bearing letters (lower &amp; upper)</h4>' + tones + '</div>'
        '<div class="subblock" id="spacing"><h4>POJ: combined words, o͘ &amp; ⁿ spacing</h4>' + words + '</div>'
        '<div class="subblock" id="neighbors"><h4>POJ: tone marks beside neighbouring letters</h4>' + neighbors + '</div>'
        f'<div class="subblock" id="article"><h4>{escape(article["source"])}</h4>' + versions + '</div>'
        + other_sets
        + '</div></section>'
    )

    corpus = "\n".join(text_pool) + "\n" + extra_text + "\nO\u0358\u0131\u0237"
    chars = set(corpus + ud.normalize("NFD", corpus))
    unicodes = ",".join(f"{ord(c):X}" for c in sorted(chars))
    subset = subprocess.run(
        ["hb-subset", str(font_path), "--unicodes=" + unicodes, "--layout-features=*", "-o", "-"],
        check=True,
        capture_output=True,
        timeout=60,
    ).stdout
    if subset[:4] not in (b"OTTO", b"\x00\x01\x00\x00"):
        raise ValueError("Invalid specimen font subset")
    mime = "font/otf" if subset.startswith(b"OTTO") else "font/ttf"
    demo_uri = f"data:{mime};base64," + base64.b64encode(subset).decode("ascii")
    tofu_uri = build_tofu_trap_data_uri()
    return sections, demo_uri, tofu_uri
