#!/usr/bin/env python3
"""Inject the 14 Han-Lo (zh-tw) fonts section and @font-face rules into showcase.html and zh-tw/showcase.html."""
import html
import json
import re
from pathlib import Path

REPO_ROOT = Path("/Volumes/AI4TB/githubs/PehoejiFont/PehoejiFont.github.io")
HANLO = json.loads((REPO_ROOT / "data/hanlo_results.json").read_text(encoding="utf-8"))

HANLO_SAMPLE = "台灣話（Tâi-oân-ōe）ê 白話字（Pe̍h-ōe-jī），Chhù-piⁿ tńg--khì-o͘h！"

MODE_LABEL_EN = {
    "upgraded": "Upgraded POJ",
    "repaired": "Repaired POJ",
    "upstream-ready": "Upstream POJ Ready",
}
MODE_LABEL_ZH = {
    "upgraded": "全新補完 POJ",
    "repaired": "修復 POJ 塑形",
    "upstream-ready": "上游已支援 POJ",
}
CAT_ZH = {
    "Sans Serif": "無襯線",
    "Serif": "襯線",
    "Handwriting": "手寫／楷體",
    "Monospace": "等寬",
    "Display": "展示體",
}


def build_font_faces(prefix: str) -> str:
    lines = ["/* HANLO-FONT-FACES-START */"]
    for item in HANLO:
        lines.append(
            f"@font-face {{ font-family: '{item['css_name']}'; "
            f"src: url('{prefix}assets/fonts/hanlo/{item['woff2_name']}') format('woff2'); "
            f"font-display: swap; }}"
        )
    lines.append(".font-badge.hanlo { background: var(--good-soft); color: var(--good); border-color: color-mix(in srgb, var(--good) 35%, transparent); font-weight: 700; }")
    lines.append("/* HANLO-FONT-FACES-END */")
    return "\n  ".join(lines)


def build_section_en() -> str:
    cards = []
    for item in HANLO:
        fallback = "serif" if item["category"] == "Serif" else ("monospace" if item["category"] == "Monospace" else "sans-serif")
        badge_mode = MODE_LABEL_EN[item["mode"]]
        cards.append(f"""      <div class="font-card" data-script="hanlo">
        <div class="font-header">
          <div>
            <span class="font-title">{html.escape(item['family'])}</span>
            <span style="color:var(--muted); font-size:14px; margin-left:8px;">by {html.escape(item['designer'])}</span>
          </div>
          <div class="font-badges">
            <span class="font-badge hanlo">Han-Lo (zh-tw)</span>
            <span class="font-badge">{html.escape(badge_mode)}</span>
            <span class="font-badge">{html.escape(item['category'])}</span>
            <span class="font-badge">SIL OFL 1.1</span>
            <span class="font-badge success">✓ POJ + Han-Lo OK</span>
          </div>
        </div>
        <div class="font-preview" id="prev-{item['id']}" style="font-family:'{item['css_name']}', {fallback}; font-size:30px;">
          {HANLO_SAMPLE}
        </div>
        <details style="margin: 8px 0 12px; font-size: 13px; color: var(--muted);">
          <summary style="cursor: pointer; user-select: none;">View HarfBuzz Outline Specimen (NFC vs NFD)</summary>
          <div style="margin-top: 8px; border: 1px solid var(--line); border-radius: 8px; padding: 10px; background: #fff; overflow-x: auto;">
            <img src="assets/img/hanlo/{item['spec_name']}" alt="HarfBuzz specimen for {html.escape(item['family'])}" style="max-width: 100%; height: auto; display: block;">
          </div>
          <a class="specimen-link" href="assets/img/hanlo/{item['spec_name']}" target="_blank" rel="noopener">Open full-size specimen</a>
        </details>
        <div class="font-meta">
          <span>{html.escape(item['desc'])}</span>
          <div class="font-actions">
            <a class="btn-download" href="assets/fonts/hanlo/{item['woff2_name']}" download>Preview WOFF2 ({item['woff2_size_kb']} KB)</a>
            <a class="btn-download" href="{html.escape(item['ttf_url'])}" target="_blank" rel="noopener">Full TTF ({item['ttf_size_mb']} MB) ↗</a>
            <a class="btn-download" href="{html.escape(item['repo_url'])}" target="_blank" rel="noopener">Repo ↗</a>
          </div>
        </div>
      </div>""")

    return f"""    <!-- HANLO-SECTION-START -->
    <section class="showcase-section" data-group="hanlo" id="section-hanlo">
      <div class="showcase-section-header">
        <div>
          <h2>Han-Lo (zh-tw) — {len(HANLO)} Fonts</h2>
          <p class="showcase-section-desc">Traditional Chinese (Taiwan <code>zh-tw</code>) + POJ fonts for mixed Han-Lo (漢羅) typesetting (Bpmf IVS fonts skipped). Includes 5 upgraded <code>needs-work</code> families, 6 repaired families, and 3 native upstream POJ families. Live previews use lightweight Han-Lo WOFF2 subsets; full CJK + POJ TTFs are hosted in each <code>PehoejiFont</code> fork.</p>
        </div>
      </div>
      <div class="showcase-grid">
{chr(10).join(cards)}
      </div>
    </section>
    <!-- HANLO-SECTION-END -->
"""


def build_section_zh() -> str:
    cards = []
    for item in HANLO:
        fallback = "serif" if item["category"] == "Serif" else ("monospace" if item["category"] == "Monospace" else "sans-serif")
        badge_mode = MODE_LABEL_ZH[item["mode"]]
        cat_label = CAT_ZH.get(item["category"], item["category"])
        cards.append(f"""      <div class="font-card" data-script="hanlo">
        <div class="font-header">
          <div>
            <span class="font-title">{html.escape(item['family'])}</span>
            <span style="color:var(--muted); font-size:14px; margin-left:8px;">設計：{html.escape(item['designer'])}</span>
          </div>
          <div class="font-badges">
            <span class="font-badge hanlo">漢羅（zh-tw）</span>
            <span class="font-badge">{html.escape(badge_mode)}</span>
            <span class="font-badge">{html.escape(cat_label)}</span>
            <span class="font-badge">SIL OFL 1.1</span>
            <span class="font-badge success">✓ POJ＋漢羅驗證通過</span>
          </div>
        </div>
        <div class="font-preview" id="prev-{item['id']}" style="font-family:'{item['css_name']}', {fallback}; font-size:30px;">
          {HANLO_SAMPLE}
        </div>
        <details style="margin: 8px 0 12px; font-size: 13px; color: var(--muted);">
          <summary style="cursor: pointer; user-select: none;">檢視 HarfBuzz 輪廓樣張（NFC vs NFD）</summary>
          <div style="margin-top: 8px; border: 1px solid var(--line); border-radius: 8px; padding: 10px; background: #fff; overflow-x: auto;">
            <img src="../assets/img/hanlo/{item['spec_name']}" alt="{html.escape(item['family'])} HarfBuzz 樣張" style="max-width: 100%; height: auto; display: block;">
          </div>
          <a class="specimen-link" href="../assets/img/hanlo/{item['spec_name']}" target="_blank" rel="noopener">開啟原尺寸樣張</a>
        </details>
        <div class="font-meta">
          <span>{html.escape(item['desc'])}</span>
          <div class="font-actions">
            <a class="btn-download" href="../assets/fonts/hanlo/{item['woff2_name']}" download>預覽子集 WOFF2（{item['woff2_size_kb']} KB）</a>
            <a class="btn-download" href="{html.escape(item['ttf_url'])}" target="_blank" rel="noopener">完整 TTF（{item['ttf_size_mb']} MB）↗</a>
            <a class="btn-download" href="{html.escape(item['repo_url'])}" target="_blank" rel="noopener">儲存庫 ↗</a>
          </div>
        </div>
      </div>""")

    return f"""    <!-- HANLO-SECTION-START -->
    <section class="showcase-section" data-group="hanlo" id="section-hanlo">
      <div class="showcase-section-header">
        <div>
          <h2>漢羅（zh-tw）— {len(HANLO)} 套</h2>
          <p class="showcase-section-desc">支援台灣繁體中文（<code>zh-tw</code>）與台語白話字（POJ）的漢羅混排字型（已略過注音 IVS 字型）。包含 5 套全新補完 POJ、6 套修復塑形缺陷，以及 3 套上游已完整支援 POJ 的字型。網頁預覽採用輕量漢羅 WOFF2 子集，完整 CJK＋POJ TTF 託管於各 <code>PehoejiFont</code> Fork 儲存庫。</p>
        </div>
      </div>
      <div class="showcase-grid">
{chr(10).join(cards)}
      </div>
    </section>
    <!-- HANLO-SECTION-END -->
"""


def patch_file(path: Path, is_zh: bool):
    text = path.read_text(encoding="utf-8")
    prefix = "../" if is_zh else ""
    faces = build_font_faces(prefix)

    # Inject or replace @font-face block
    if "/* HANLO-FONT-FACES-START */" in text:
        text = re.sub(r"/\* HANLO-FONT-FACES-START \*/.*?/\* HANLO-FONT-FACES-END \*/", faces, text, flags=re.S)
    else:
        text = text.replace("</style>", f"  {faces}\n</style>", 1)

    # Inject or replace Han-Lo section right before section-poj-only
    section = build_section_zh() if is_zh else build_section_en()
    if "<!-- HANLO-SECTION-START -->" in text:
        text = re.sub(r"    <!-- HANLO-SECTION-START -->.*?<!-- HANLO-SECTION-END -->\n", section, text, flags=re.S)
    else:
        marker = '    <section class="showcase-section" data-group="poj-only" id="section-poj-only">'
        if marker not in text:
            raise RuntimeError(f"Marker not found in {path}")
        text = text.replace(marker, section + "\n" + marker, 1)

    # Update top title / heading counts cleanly
    if is_zh:
        text = text.replace("<title>87 套支援 POJ 的開源字型展示 — PehoejiFont</title>", "<title>14 套漢羅＋87 套純 POJ 開源字型展示 — PehoejiFont</title>")
        text = text.replace("<h1>87 套升級支援白話字（POJ）的開源字型</h1>", "<h1>14 套漢羅（zh-tw）＋87 套純 POJ 開源字型</h1>")
    else:
        text = text.replace("<title>87 POJ Supported Fonts — PehoejiFont</title>", "<title>14 Han-Lo + 87 Pure POJ Fonts — PehoejiFont</title>")
        text = text.replace("<h1>87 Open-Source Fonts Upgraded with POJ</h1>", "<h1>14 Han-Lo (zh-tw) + 87 Pure POJ Fonts</h1>")

    path.write_text(text, encoding="utf-8")
    print(f"Updated {path}")


if __name__ == "__main__":
    patch_file(REPO_ROOT / "showcase.html", is_zh=False)
    patch_file(REPO_ROOT / "zh-tw/showcase.html", is_zh=True)
