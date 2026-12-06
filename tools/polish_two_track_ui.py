#!/usr/bin/env python3
"""Polish site-wide UI for the 2-track split (14 Han-Lo zh-tw + 87 Pure POJ = 101 fonts)."""
import json
import re
from pathlib import Path

REPO_ROOT = Path("/Volumes/AI4TB/githubs/PehoejiFont/PehoejiFont.github.io")
HANLO = json.loads((REPO_ROOT / "data/hanlo_results.json").read_text(encoding="utf-8"))

# 1. Update sidebar / breadcrumb / pager labels across all EN and zh-tw HTML pages
for p in sorted(REPO_ROOT.glob("*.html")):
    txt = p.read_text(encoding="utf-8")
    new_txt = txt.replace("87 POJ Fonts Showcase", "101 Han-Lo &amp; POJ Fonts")
    if new_txt != txt:
        p.write_text(new_txt, encoding="utf-8")
        print(f"Updated nav in {p.name}")

for p in sorted((REPO_ROOT / "zh-tw").glob("*.html")):
    txt = p.read_text(encoding="utf-8")
    new_txt = txt.replace("87 套 POJ 字型展示", "101 套漢羅與 POJ 字型")
    if new_txt != txt:
        p.write_text(new_txt, encoding="utf-8")
        print(f"Updated nav in zh-tw/{p.name}")

# 2. Add track filter bar & updated lead copy to showcase.html and zh-tw/showcase.html
def polish_showcase(path: Path, is_zh: bool):
    txt = path.read_text(encoding="utf-8")
    if is_zh:
        txt = txt.replace(
            "此頁面為本專案完成台語白話字（POJ）原生支援升級的87 套 Google Fonts 開源字型家族（共 9 批完成）。每套字型均嚴格依照本專案推薦的<strong>方式 B + A</strong>（<code>ccmp</code> 連字字形 + GPOS <code>mark</code> 錨點防護網）構建，並在 HarfBuzz 引擎下 100% 通過全套 26 組 POJ 壓力測試音節（包含 NFC 與 NFD）。",
            "本展示頁分為兩條建置軌道：<strong>14 套漢羅（<code>zh-tw</code> 繁體中文＋POJ）</strong>字型與 <strong>87 套純白話字（POJ Only）</strong>字型，共 <strong>101 套</strong>開源字型。每套字型皆採 <strong>方式 B + A</strong>（<code>ccmp</code> 連字＋GPOS <code>mark</code> 錨點）建置並通過 HarfBuzz NFC／NFD 驗證。"
        )
        txt = txt.replace("即時預覽文字（87 套字型同步渲染）：", "即時預覽文字（101 套字型同步渲染）：")
        filter_html = """      <div class="showcase-toolbar" style="margin-top:10px; padding-top:10px; border-top:1px dashed var(--line);">
        <strong style="color:var(--ink);">篩選軌道：</strong>
        <button class="btn primary" type="button" data-track-filter="all" onclick="filterTrack('all', this)">全部（101）</button>
        <button class="btn" type="button" data-track-filter="hanlo" onclick="filterTrack('hanlo', this)">漢羅 zh-tw（14）</button>
        <button class="btn" type="button" data-track-filter="poj-only" onclick="filterTrack('poj-only', this)">純 POJ（87）</button>
      </div>"""
    else:
        txt = txt.replace(
            "Here are 87 Google Fonts open-source families upgraded across 9 batches with native Taiwanese Pe̍h-ōe-jī (POJ) support. Each font implements the project's recommended <strong>Technique B + A</strong> (robust <code>ccmp</code> ligatures + GPOS <code>mark</code> anchors) and has been 100% verified across all 26 POJ test clusters in both NFC and NFD.",
            "This showcase is organized into two tracks: <strong>14 Han-Lo (<code>zh-tw</code> Traditional Chinese + POJ)</strong> families and <strong>87 Pure POJ</strong> families (<strong>101 open-source fonts</strong> total). Each build implements <strong>Technique B + A</strong> (<code>ccmp</code> ligatures + GPOS <code>mark</code> anchors) and is verified in HarfBuzz across NFC and NFD."
        )
        txt = txt.replace("Test text across all 87 fonts:", "Test text across all 101 fonts:")
        filter_html = """      <div class="showcase-toolbar" style="margin-top:10px; padding-top:10px; border-top:1px dashed var(--line);">
        <strong style="color:var(--ink);">Track filter:</strong>
        <button class="btn primary" type="button" data-track-filter="all" onclick="filterTrack('all', this)">All (101)</button>
        <button class="btn" type="button" data-track-filter="hanlo" onclick="filterTrack('hanlo', this)">Han-Lo zh-tw (14)</button>
        <button class="btn" type="button" data-track-filter="poj-only" onclick="filterTrack('poj-only', this)">POJ Only (87)</button>
      </div>"""

    if "data-track-filter" not in txt:
        txt = txt.replace(
            '      </div>\n    </div>\n\n\n    <!-- HANLO-SECTION-START -->',
            f'      </div>\n{filter_html}\n    </div>\n\n\n    <!-- HANLO-SECTION-START -->',
            1,
        )

    js_snippet = """
  window.filterTrack = function(track, btn) {
    document.querySelectorAll('[data-track-filter]').forEach(function(b) { b.classList.remove('primary'); });
    if (btn) btn.classList.add('primary');
    document.querySelectorAll('.showcase-section').forEach(function(sec) {
      var g = sec.getAttribute('data-group');
      sec.style.display = (track === 'all' || track === g) ? '' : 'none';
    });
  };
"""
    if "window.filterTrack" not in txt:
        txt = txt.replace("</script>\n</body>", js_snippet + "</script>\n</body>", 1)

    path.write_text(txt, encoding="utf-8")
    print(f"Polished {path}")

polish_showcase(REPO_ROOT / "showcase.html", is_zh=False)
polish_showcase(REPO_ROOT / "zh-tw/showcase.html", is_zh=True)

# 3. Add 14 Han-Lo fonts to test.html & zh-tw/test.html
def polish_test(path: Path, is_zh: bool):
    txt = path.read_text(encoding="utf-8")
    prefix = "../" if is_zh else ""
    faces = "\n".join(
        f"@font-face {{ font-family: '{item['css_name']}'; src: url('{prefix}assets/fonts/hanlo/{item['woff2_name']}') format('woff2'); font-display: swap; }}"
        for item in HANLO
    )
    style_block = f"<style>\n/* HANLO-TEST-FACES */\n{faces}\n</style>\n</head>"
    if "/* HANLO-TEST-FACES */" not in txt:
        txt = txt.replace("</head>", style_block, 1)

    label = "14 套漢羅（zh-tw）字型" if is_zh else "14 Han-Lo (zh-tw) Fonts"
    opts = "\n".join(
        f'              <option value=\'"{item["css_name"]}", sans-serif\'>{item["family"]} ({item["category"]})</option>'
        for item in HANLO
    )
    optgroup = f'            <optgroup label="{label}">\n{opts}\n            </optgroup>\n'
    if label not in txt:
        txt = re.sub(
            r'(<optgroup label="(?:First 10 Patched Fonts|首批 10 套修補字型)">)',
            optgroup + r'            \1',
            txt,
            count=1,
        )
    path.write_text(txt, encoding="utf-8")
    print(f"Updated {path} with 14 Han-Lo fonts")

polish_test(REPO_ROOT / "test.html", is_zh=False)
polish_test(REPO_ROOT / "zh-tw/test.html", is_zh=True)
