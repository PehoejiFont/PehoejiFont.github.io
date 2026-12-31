#!/usr/bin/env python3
"""
build_skill_pages.py — Generate the bilingual visualized "Why & How" pages
for PehoejiFont.github.io (skill.html & zh-tw/skill.html) and the standalone
offline reference guide for PehoejiSkills (docs/skill-guide.html).
"""
import html
import re
from pathlib import Path

SITE_ROOT = Path(__file__).resolve().parent.parent
SVG_DIR = SITE_ROOT / "assets" / "img" / "skill"
SKILLS_GUIDE = Path("/Volumes/AI4TB/githubs/PehoejiKesi/PehoejiSkills/docs/skill-guide.html")

EXTRA_CSS = """
.doc-main { min-width: 0; max-width: 100%; }
.diagram-box {
  background: var(--svg-plate);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  padding: 14px 16px;
  margin: 16px 0 22px;
  overflow-x: auto;
  max-width: 100%;
  box-shadow: var(--shadow-sm);
}
.diagram-box svg { display: block; width: 100%; height: auto; }
.diagram-box.compact svg { max-width: 680px; }
.ba-pair {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 12px;
  margin: 10px 0 20px;
  min-width: 0;
  max-width: 100%;
}
.ba-pair .ex, pre { min-width: 0; max-width: 100%; }
.table-wrapper {
  display: block;
  width: 100%;
  max-width: 100%;
  min-width: 0;
  overflow-x: auto;
  margin: 14px 0 22px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface);
}
.table-wrapper table { margin: 0; border: 0; width: 100%; }
code.nowrap { white-space: nowrap; }
.svg-slot {
  display: block;
  width: 100%;
  max-width: 100%;
  min-width: 0;
  margin-top: 10px;
  padding: 8px 12px;
  border-radius: 6px;
  background: var(--svg-plate);
  border: 1px solid color-mix(in srgb, var(--line) 65%, transparent);
  overflow-x: auto;
}
.svg-slot svg { display: block; width: auto; max-width: 100%; height: 68px; }
.svg-slot.tall svg { height: 106px; }
.stage-cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 13px;
  margin: 16px 0 22px;
}
.stage-card {
  background: var(--surface);
  border: 1px solid var(--line);
  border-top: 4px solid var(--accent);
  border-radius: var(--radius);
  padding: 14px 16px;
  box-shadow: var(--shadow-sm);
  min-width: 0;
}
.stage-card.critic { border-top-color: var(--seal); }
.stage-card.pass { border-top-color: var(--good); }
.stage-card h3 { margin: 0 0 6px; font-size: 16.5px; color: var(--ink); }
.stage-card p { margin: 0; font-size: 14px; color: var(--muted); line-height: 1.55; }
"""


def load_svg(name: str) -> str:
    raw = (SVG_DIR / f"{name}.svg").read_text(encoding="utf-8").strip()
    return raw


def sidebar_html(lang: str) -> str:
    if lang == "zh-tw":
        return """  <aside class="sidebar" aria-label="文件導覽">
    <div class="sidebar-group">
      <div class="sidebar-heading">從這裡開始</div>
      <ul>
        <li><a href="./">首頁</a></li>
        <li><a href="maintainers.html">給字型維護者</a></li>
        <li><a href="showcase.html">1,184 套漢羅與 POJ 字型</a></li>
        <li><a href="test.html">即時 POJ 測試台</a></li>
      </ul>
    </div>
    <div class="sidebar-group">
      <div class="sidebar-heading">核心原理</div>
      <ul>
        <li><a href="letters.html">Unicode 與編碼結構</a></li>
        <li><a href="fonts.html">字型如何實作 POJ</a></li>
      </ul>
    </div>
    <div class="sidebar-group">
      <div class="sidebar-heading">字型目錄與資料</div>
      <ul>
        <li><a href="choose.html">24 款字型實測與樣張</a></li>
        <li><a href="catalog.html">Google Fonts 普查與 Fork</a></li>
      </ul>
    </div>
    <div class="sidebar-group">
      <div class="sidebar-heading">實務指南</div>
      <ul>
        <li><a href="problems.html">疑難排解與跨平台差異</a></li>
        <li><a href="makers.html">字型開發者實作指南</a></li>
        <li><a href="skill.html" aria-current="page">AI 自動精修技能</a></li>
      </ul>
    </div>
  </aside>"""
    return """  <aside class="sidebar" aria-label="Documentation navigation">
    <div class="sidebar-group">
      <div class="sidebar-heading">Start here</div>
      <ul>
        <li><a href="./">Home</a></li>
        <li><a href="maintainers.html">For font maintainers</a></li>
        <li><a href="showcase.html">1,184 Han-Lo &amp; POJ Fonts</a></li>
        <li><a href="test.html">Live POJ Test Bench</a></li>
      </ul>
    </div>
    <div class="sidebar-group">
      <div class="sidebar-heading">Core Concepts</div>
      <ul>
        <li><a href="letters.html">Unicode &amp; Encoding</a></li>
        <li><a href="fonts.html">How Fonts Implement POJ</a></li>
      </ul>
    </div>
    <div class="sidebar-group">
      <div class="sidebar-heading">Font Directory &amp; Data</div>
      <ul>
        <li><a href="choose.html">24-Font Audit &amp; Specimens</a></li>
        <li><a href="catalog.html">Google Fonts Survey &amp; Forks</a></li>
      </ul>
    </div>
    <div class="sidebar-group">
      <div class="sidebar-heading">Practical Guides</div>
      <ul>
        <li><a href="problems.html">Troubleshooting &amp; Platforms</a></li>
        <li><a href="makers.html">Font Maker’s Guide</a></li>
        <li><a href="skill.html" aria-current="page">AI Auto-Refine Skill</a></li>
      </ul>
    </div>
  </aside>"""


ISSUE_CARDS = [
    (
        "I-01", "i01", False,
        "Missing Codepoints & OS Fallback", "缺少字碼與系統補字",
        "Mandatory precomposed letters (`ā ă ē ĕ ī ĭ ū ŭ ű ń ǹ ḿ å Å ů Ů ý ỳ ŷ ȳ ẙ`) or combining marks (`U+0358`, `U+030D`, `U+030A`, `U+207F`, `U+1D3A`, `U+0324`, `U+030B`) missing from `cmap`, rendering `.notdef` tofu boxes or triggering OS font substitution.",
        "補齊全部必備 POJ／海口腔／教育部羅馬字（KPL）第九調與客語白話字（`Pha̍k-fa-sṳ`）預組字碼（含 `å Å ů Ů ý ỳ ŷ ȳ ẙ`）及核心附加字元（`U+0358`、`U+030D`、`U+030A`、`U+207F`、`U+1D3A`、`U+0324`、`U+030B`），避免豆腐字或補字。",
        "Before (B612Mono upstream): missing POJ marks render `.notdef` boxes", "After (Stage 1 built): full POJ & KPL Tone 9 repertoire in `cmap`",
        "修正前（原始 B612Mono）：缺少白話字附加符號顯示 `.notdef` 方框", "修正後（第一階段建置）：完整收錄白話字與 KPL 第九調字碼",
    ),
    (
        "I-02", "i02", False,
        "Base Letter Ambiguity & Confusables", "基礎字母混淆",
        "`i̍` (`U+0069 + U+030D`) keeps its tittle dot or has an undersized bar gap, turning words like `ji̍t` or `lô-má-jī` visually into `l`, `1`, or `I`; plain `o` has swashes mistaken for `o͘`.",
        "若 `i̍` 殘留上點或豎槓間距過小，會與 `l`、`1`、`I` 混淆；或小寫 `j` 勾尾不明顯導致 `jī` 與 `iī` 難以分辨。",
        "Before: dotted `i̍` blurs vertical rhythm alongside `i l 1 I`", "After: dotless `i̍` with crisp gap stands clear of `i l 1 I`",
        "修正前：殘留原點的 `i̍` 與豎線條間隔不清", "修正後：無點 `i̍` 留白分明，與 `l`、`1`、`I` 截然不同",
    ),
    (
        "I-03", "i03", False,
        "o͘ / O͘ Dot Placement & Tone Coexistence", "o͘／O͘ 右上圓點定位與並存",
        "Combining dot above right (`U+0358`) cuts into the upper-right bowl of `o`/`O`, floats with wide offset, or collides with overhanging macrons, circumflexes, breves, and Tone 8 bars (`ō͘`, `ô͘`, `ŏ͘`, `o̍͘`, `O̍͘`).",
        "右上點（`U+0358`）撞入 `o`/`O` 字碗右上緣、飄移過遠，或與長調號（`ō͘`、`ô͘`、`ŏ͘`、`o̍͘`、`O̍͘`）重疊碰撞。",
        "Before: `U+0358` overlaps `o` bowl edge (`min_bowl_gap` violated)", "After (Alkatra): circular shoulder dot clears bowl & every tone",
        "修正前：`U+0358` 撞入 `o` 字碗邊緣，且與調號擠碰", "修正後（Alkatra）：肩部圓點清楚分離於字碗外並與所有調號共存",
    ),
    (
        "I-04", "i04", False,
        "Superscript Nasal ⁿ / ᴺ & Spacing", "上標鼻音 ⁿ／ᴺ 與前後字距",
        "Uncompensated or unstyled `U+207F` (`ⁿ`) and `U+1D3A` (`ᴺ`) mismatch parent slant/stroke weight, collide with overhanging `íⁿ`/`îⁿ`/`īⁿ`/`i̋ⁿ`, or leave empty holes before hyphens in `siaⁿ-im` and `SIAᴺ-IM`.",
        "直接使用系統或未調校之上標 `ⁿ`/`ᴺ` 時，常見傾斜角與筆畫粗細脫節（如平直細體 `ᴺ` 混入斜體字型）、與前方 `īⁿ`/`i̋ⁿ` 調號擦撞，或在 `siaⁿ-im`、`SIAᴺ-IM` 連字號前形成明顯空洞。",
        "Before (Round 0): upright thin stub `ᴺ` & unkerned `SAᴺ-KOAN` gap", "After (Round 4 refined): slanted calligraphic `ᴺ`, bold balance & `-195u` hyphen tuck",
        "修正前（第 0 輪）：平直細長殘件 `ᴺ` 與未微調字距之 `SAᴺ-KOAN` 空隙", "修正後（第 4 輪精修）：符合原字體斜度與字重之 `ᴺ` 及精準 `-195u` 連字號負字距",
    ),
    (
        "I-05", "i05", False,
        "Soft-Dotted i/j, fi-Trap & Alternate Swaps", "i／j 去點替換、fi 衝突與變體特徵",
        "`i̍` / `i̊` retains the tittle dot under default rendering or `ss01`/`salt`/`smcp` alternates, or native `liga` (`f + i → fi`) swallows `i` ahead of `ccmp` on Hakka `fi̍t` and `fi̊`.",
        "若 `ccmp` 遺漏 `U+030D`/`U+030A` 或排在 `liga`/`ss01`/`salt`/`smcp` 之後，`i̍`/`i̊` 會殘留圓點，或客語 `fi̍t`、`fi̊` 被 `fi` 連字吞噬。",
        "Before (Allura pre-fix `ss01`): `i̍` keeps dotted alternate under `ss01`", "After (fixed `Allura` `ss01`): dotless `i̍` triggers before `ss01` swaps",
        "修正前（Allura 開啟 `ss01`）：`i̍` 被換成帶點變體字形", "修正後（修補後之 `ss01`）：優先完成無點替換，各變體組皆維持無點 `i̍`",
    ),
    (
        "I-06", "i06", False,
        "Tone Geometry & Parent-Style Fidelity", "調號幾何與原字型風格一致性",
        "Synthesized Tone 8 vertical bar (`U+030D`), hollow Hailu ring (`U+030A`, never solid dot), breve (`U+0306` vs caron V `U+030C`), circumflex, macron, or double acute mismatch the parent font's stem weight, italic slant, rounded/sharp terminals, or cap vs x-height bands.",
        "調號（包含第八調豎槓 `U+030D`、中空海陸第七調上圓圈 `U+030A`、真正圓弧短音符 `U+0306` 非 V 型、長音符 `U+0304`、雙銳音 `U+030B`）筆畫過細、圓圈實心化或點陣格錯畫，或未依大小寫高度分層。",
        "Before (BitcountGridSingle): V-shaped macron & cramped cap `I̋`", "After (refined pixel grid): authentic pixel macron & stepped-down `I̍`/`I̋` body",
        "修正前（BitcountGridSingle）：V 型長音符與擠壓之大寫 `I̋`", "修正後：符合點陣像素網格之平坦長音符與縮短字身之 `I̍`/`I̋`",
    ),
    (
        "I-07", "i07", False,
        "Syllabic Nasals (m, n, ng & Caps)", "成音節鼻音（m、n、ng 與大寫）",
        "Base glyphs `m`, `M`, `n`, `N` omitted from uppercase/lowercase top mark lookups or `ng` digraph context, causing tones (`Ḿ`, `M̀`, `M̂`, `M̍`, `N̍g`) to float onto the following letter instead of centering on `m`/`M`/`n`/`N`.",
        "字型原本的重音定位表經常收錄 `A`、`E`、`O` 卻遺漏大寫 `M`、`N`，導致 `Ḿ`、`M̀`、`M̂`、`M̍` 或 `N̍g` 的聲調符號滑落至下一個字母上方。",
        "Before (BagelFatOne upstream): `M` missing from cap accent lookup pushes tone right", "After (fixed): `Ḿ M̀ M̂ Ń` centered cleanly over `M` and `N`",
        "修正前（原始 BagelFatOne）：大寫 `M` 缺漏錨點導致 `Ḿ`、`M̀`、`M̂` 右偏", "修正後：大寫 `M` 與 `N` 皆對齊字寬正中",
    ),
    (
        "I-08", "i08", False,
        "Coastal & Pha̍k-fa-sṳ Vowels (o̤, O̤, ṳ, Ṳ) & Stacking", "海口腔與客語白話字元音（o̤, ṳ）雙重堆疊",
        "Combining diaeresis below (`U+0324`) drops off center, lacks bottom anchors, or strips `.case` top tone marks (including `U+030A` and `U+030D` on `ṳ̂ ṳ̀ ṳ́ ṳ̊ ṳ̍`, `Ṳ̊`, `O̤̍`) when stacking vertically or under `c2sc`.",
        "海口腔與客語白話字字母（`o̤`、`O̤`、`ṳ`、`Ṳ`）下方雙點 `U+0324` 偏移或缺乏下錨點，造成同時疊加上調號（如 `kŏ̤`、`sṳ̊`、`sṳ̍t`、`O̤̍`、`Ṳ̊`、`Ṳ̍`）或啟用小型大寫 `c2sc` 時上方調號脫落。",
        "Before (`c2sc` missing small-cap coastal stack): `O̤̍` loses top Tone 8 bar", "After (CactusClassicalSerif `c2sc`): intact small-cap `O̤̍` and `Ṳ̍` dual stacking",
        "修正前（缺少小型大寫組合字形）：`O̤̍` 於 `c2sc` 下遺失上方豎槓調號", "修正後（源石古典明體 `c2sc`）：上下附加符號皆完整對齊不撞框",
    ),
    (
        "I-09", "i09", True,
        "Unicode Normalization Parity & Mandatory ccmp", "Unicode 正規化一致與強制 ccmp",
        "NFC, NFD (`ccc=230` tone before `ccc=232` dot; `U+0324` before `U+030A`), IME dot-first (`o + U+0358 + tone`), and tone-first (`ů + U+0324`) diverge in shape or width because rules sit in `liga` or after `liga` in `LookupList`.",
        "NFC、NFD、輸入法先點後調（`o+0358+調`）與先調後點（`ů+0324`）渲染結果不同，或組字規則誤置於 `liga`／排於 `LookupList` 後段，或 `hmtx.lsb` 未對齊 `xMin`。",
        "Before (legacy build): NFC / NFD / dot-first diverge across normalization rows", "After (Athiti OTF): identical HarfBuzz contour & advance width across all three forms",
        "修正前（舊版未補齊正規化）：NFC、NFD 與先點後調三列呈現迥異", "修正後（Athiti OTF）：三種碼序輪廓與進距完全一致",
    ),
    (
        "I-10", "i10", False,
        "Double Hyphens (--), Feature Retention & fi-Ligatures", "連字號（--）、特徵保留與 fi 連字保護",
        "Discretionary `calt`/`liga` rules collapse neutral-tone `--` (`tńg--khì`) into an en-dash (`–`), `liga` (`f + i → fi`) consumes `i` ahead of `ccmp` on `fi̍t`/`fi̊`, or rebuilding drops original `latn` lookups.",
        "`calt`/`liga` 誤將 `--` 併成短破折號（`–`）、`fi` 連字吞噬客語 `fi̍t`/`fi̊`、或重建 OpenType 表時誤刪原始 `kern`/`liga`/`ss##` 功能。",
        "Before (Borel upstream `calt`): `tńg--khì` collapses `--` into single en-dash", "After (Borel fixed): neutral-tone double hyphens preserved as two distinct glyphs",
        "修正前（原始 Borel `calt`）：`tńg--khì` 被合併成單一條破折號", "修正後（修補後 Borel）：忠實保留兩條獨立連字號",
    ),
    (
        "I-11", "i11", True,
        "CJK Vertical Metrics, Monospace Grid, Variable & Webfont", "漢羅垂直度量、等寬格、可變與網頁字型",
        "Han-Lo CJK fonts miss `vmtx` entries on new Latin glyphs, monospace fonts break their fixed cell width (`adv != cell_width`), variable fonts lack static/axis mark alignment, or WOFF2 subsetting strips `U+0358`/`U+030D`/`U+207F`.",
        "漢羅字型新增字形遺漏 `vmtx` 垂直度量、等寬字型破壞單一寬度網格（`adv != cell_width`）、可變字型極端字重碰撞，或 WOFF2 子集化刪落組合符號。",
        "Before (B612Mono upstream): missing POJ cells fall off 1300u fixed grid alignment", "After (B612Mono fixed): every POJ & `ⁿ` cell locks strictly to 1300u grid",
        "修正前（原始 B612Mono）：缺失 POJ 字符使等寬網格錯位", "修正後（修補後 B612Mono）：全數 POJ 與 `ⁿ` 精準鎖定於 1300 單位等寬格",
    ),
]


def build_failure_gallery(lang: str) -> str:
    blocks = []
    for gid, slug, is_tall, en_t, zh_t, en_why, zh_why, en_b, en_a, zh_b, zh_a in ISSUE_CARDS:
        title = f"{gid} · {zh_t if lang == 'zh-tw' else en_t}"
        desc = zh_why if lang == "zh-tw" else en_why
        b_lbl = zh_b if lang == "zh-tw" else en_b
        a_lbl = zh_a if lang == "zh-tw" else en_a
        b_tag = "修正前 / 問題" if lang == "zh-tw" else "Before / Defect"
        a_tag = "修正後 / 通過" if lang == "zh-tw" else "After / Pass"
        svg_b = load_svg(f"{slug}_before")
        svg_a = load_svg(f"{slug}_after")
        slot_cls = "svg-slot tall" if is_tall else "svg-slot"
        desc_html = re.sub(r"`([^`]+)`", r"<code>\1</code>", html.escape(desc))
        b_html = re.sub(r"`([^`]+)`", r"<code>\1</code>", html.escape(b_lbl))
        a_html = re.sub(r"`([^`]+)`", r"<code>\1</code>", html.escape(a_lbl))
        blocks.append(f"""      <h3 id="{gid.lower()}">{html.escape(title)}</h3>
      <p>{desc_html}</p>
      <div class="ba-pair">
        <div class="ex bad">
          <div class="label"><span class="tag bad">{b_tag}</span>{b_html}</div>
          <div class="{slot_cls}">{svg_b}</div>
        </div>
        <div class="ex good">
          <div class="label"><span class="tag good">{a_tag}</span>{a_html}</div>
          <div class="{slot_cls}">{svg_a}</div>
        </div>
      </div>""")
    return "\n".join(blocks)


def render_en(offline: bool = False) -> str:
    arch_svg = load_svg("architecture")
    geom_svg = load_svg("geometry")
    pfs_tones_svg = load_svg("pfs_tones")
    pfs_fi_before = load_svg("pfs_fi_before")
    pfs_fi_after = load_svg("pfs_fi_after")
    gallery = build_failure_gallery("en")

    head_links = """<link rel="stylesheet" href="assets/site.css">
<link rel="icon" type="image/svg+xml" href="assets/img/logo.svg">
<link rel="alternate" hreflang="zh-Hant-TW" href="zh-tw/skill.html">""" if not offline else f"<style>\n{inline_offline_css()}\n</style>"

    chrome_top = """<header class="topbar">
  <div class="topbar-inner">
    <button class="menu-btn" id="menu-toggle" type="button" aria-label="Toggle navigation">☰</button>
    <a class="brand" href="./">
      <span class="brand-mark" aria-hidden="true"></span>
      <span>PehoejiFont</span>
      <span class="brand-badge">Docs</span>
    </a>
    <div class="topbar-spacer"></div>
    <button class="search-trigger" id="search-trigger" type="button">
      <span>⌕</span>
      <span class="search-label">Search docs…</span>
      <span class="kbd">⌘K</span>
    </button>
    <a class="icon-btn lang-switch" href="zh-tw/skill.html" hreflang="zh-Hant-TW" lang="zh-Hant-TW">繁體中文</a>
    <button class="icon-btn" id="theme-toggle" type="button">☾ Dark</button>
    <a class="icon-btn gh-link" href="https://github.com/PehoejiFont/PehoejiFont.github.io">GitHub</a>
  </div>
</header>""" if not offline else """<header class="topbar">
  <div class="topbar-inner">
    <span class="brand"><span class="brand-mark poj">o͘</span><span>PehoejiSkills</span><span class="brand-badge">Offline Guide</span></span>
  </div>
</header>"""

    shell_open = f"""<div class="sidebar-backdrop" id="sidebar-backdrop"></div>
<div class="doc-shell">
{sidebar_html("en")}
  <main class="doc-main">
    <div class="breadcrumb"><a href="./">Home</a> › <span>Practical Guides</span> › <span>AI Auto-Refine Skill</span></div>""" if not offline else """<div class="doc-shell single">
  <main class="doc-main">
    <div class="breadcrumb"><span>PehoejiSkills</span> › <span>POJ Font Engineering</span> › <span>Why &amp; How Architecture Guide</span></div>"""

    pager = """    <nav class="doc-pager" aria-label="Pagination">
      <a class="pager-link prev" href="makers.html">
        <span class="pager-dir">← Previous</span>
        <span class="pager-title">Font Maker’s Guide</span>
      </a>
      <a class="pager-link next" href="test.html">
        <span class="pager-dir">Next →</span>
        <span class="pager-title">Live POJ Test Bench</span>
      </a>
    </nav>""" if not offline else ""

    toc_and_tail = """  <aside class="toc" aria-label="On this page">
    <div class="toc-title">On this page</div>
    <ul id="toc-list"></ul>
  </aside>
</div>
<script src="assets/docs.js"></script>""" if not offline else """</div>"""

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AI Auto-Refine Skill (Why &amp; How) — POJ Font Documentation</title>
<meta name="description" content="Complete technical guide to the PehoejiSkills 3-stage closed-loop POJ font pipeline: Unicode &amp; shaping background, all 11 visual defect categories (I-01–I-11), 10 HarfBuzz audit plates, PojTofuTrap, and fresh-critic AI refinement.">
{head_links}
<style>{EXTRA_CSS}</style>
</head>
<body>
{chrome_top}

{shell_open}
    <h1>AI Auto-Refine Skill: Why &amp; How</h1>
    <p class="lead">Why arbitrary Latin and Han-Lo CJK fonts silently break Taigi Pe̍h-ōe-jī (POJ), Coastal vowels, KPL Tone 9, and Hakka Pha̍k-fa-sṳ (客語白話字)—and how the five-skill <code>PehoejiSkills</code> closed loop builds, inspects, and iteratively refines any font until all 11 checks pass.</p>

    <h2 id="why">Why: What Breaks Taigi &amp; Hakka Roman Orthography in Fonts</h2>
    <p>Standard Unicode fonts handle French or Vietnamese out of the box because accented letters exist as single precomposed code points. Taigi Pe̍h-ōe-jī (POJ) and Hakka Pha̍k-fa-sṳ both rely on arbitrary combining sequences (`o͘`, `◌̍`, `ṳ̊`, `Ṳ̍`, `i̊`) that never received single precomposed code points—forcing shaper pipelines, OpenType lookups, and glyph designers to coordinate every boundary.</p>

    <div class="table-wrapper" tabindex="0" role="region" aria-label="Technical root causes in POJ font rendering">
      <table>
        <thead>
          <tr><th scope="col">Root Cause</th><th scope="col">Unicode / OpenType Mechanism</th><th scope="col">What Fails in Unmodified Fonts</th></tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">Unicode 17.0 Stability Policy</th>
            <td>No precomposed <code>o͘</code> (`U+006F+U+0358`) or Tone 8 vertical line (`U+030D`) will ever be added post-2001/2005 freeze.</td>
            <td>Glyph coverage checks checking only BMP Latin-1 / Extended-A miss <code>o̍͘</code>, <code>a̍ e̍ i̍ o̍ u̍ m̍ n̍</code>, and <code>O̤̍</code>/<code>Ṳ̍</code> completely.</td>
          </tr>
          <tr>
            <th scope="row"><code>ccc=230</code> vs <code>ccc=232</code> Ordering</th>
            <td>Tone marks (`ccc=230`) canonically sort before dot above right (`U+0358`, `ccc=232`), while IMEs sometimes emit dot-first (`o + U+0358 + tone`).</td>
            <td>Lookups written only for one order leave dot-first or NFD sequences broken; optional `liga`/`clig` breaks when CSS sets `letter-spacing != 0`.</td>
          </tr>
          <tr>
            <th scope="row">HarfBuzz All-or-Nothing Positioning</th>
            <td>If a cluster holds any combining mark missing from `GPOS mark`/`mkmk`, HarfBuzz skips automatic mark positioning across the cluster.</td>
            <td>One unanchored mark drops `ó͘` or `ó̤` onto the baseline or into the letter bowl even when other marks appear anchored.</td>
          </tr>
          <tr>
            <th scope="row"><code>Soft_Dotted</code> `i` &amp; `j` (`U+0131` / `U+0237`)</th>
            <td>Tone marks including `U+030D`, `U+030B`, and `U+0306` require `ccmp` substitution from `i` to `dotlessi` before stylistic sets (`ss01`, `salt`).</td>
            <td>Tittle dot remains trapped under vertical bars (`i̍`) or breves (`ĭ`), blurring `i̍` with `l`, `1`, and `I`.</td>
          </tr>
          <tr>
            <th scope="row">Superscript Nasal `ⁿ` / `ᴺ` &amp; NFKC</th>
            <td>`U+207F` (`ⁿ`) and `U+1D3A` (`ᴺ`) have no case mapping, flatten under NFKC (`thiⁿ` → `thin`), and sit high above hyphens (`siaⁿ-im`).</td>
            <td>Generic upright `N.sups` stubs clash with italic/display parents, overhang tones (`īⁿ`, `i̋ⁿ`) collide, and unkerned hyphens leave awkward pockets.</td>
          </tr>
          <tr>
            <th scope="row">Neutral-Tone Double Hyphen (`--`)</th>
            <td>Clitics in POJ and KPL write `chhui--loeh` and `o̍h--o͘h` with two ASCII hyphens (`U+002D U+002D`).</td>
            <td>Discretionary `calt`/`liga` contextual rules collapse `--` into an en-dash (`–`), altering orthography semantics.</td>
          </tr>
          <tr>
            <th scope="row">Silent Browser Fallback Masking</th>
            <td>Web browsers per-character substitute missing `U+0358`, `U+030D`, or `U+207F` from OS fallback fonts without throwing errors.</td>
            <td>Inspectors assume the candidate font passed until printed in Print/PDF or trapped explicitly via a dedicated fallback blocker.</td>
          </tr>
        </tbody>
      </table>
    </div>

    <h3 id="scope">Repertoire Scope (Mandatory vs. Supplementary)</h3>
    <ul>
      <li><strong>Mandatory scope:</strong> Core POJ vowels (`a, e, i, o, u, o͘`), Hakka Pha̍k-fa-sṳ initials &amp; vowels (`f, v, y, ngi, ṳ/Ṳ`, Unicode `y`-tones `ŷ ỳ ý ȳ ẙ y̍`), syllabic nasals (`m, n, ng` + uppercase `M, N, Ng, NG`), tones 1–8 (`◌́ ◌̀ ◌̂ ◌̄ ◌̍` &amp; `◌̆` U-breve), Hailu tone 7 combining ring above (`U+030A`, `◌̊`), superscript nasals (`ⁿ` `U+207F`, `ᴺ` `U+1D3A`), Coastal `o̤, O̤, ṳ, Ṳ` (`U+0324`), KPL Tone 9 double acute (`U+030B`), and all <strong>89</strong> mandatory Unicode 17.0 `cmap` entries (`10` combining marks, `6` special bases, `73` precomposed letters).</li>
      <li><strong>Supplementary optional:</strong> Historical Tone 6 caron (`U+030C`: `ǎ ǐ ǔ ě ǒ`) — rendered in parentheses when supported and flagged purely as advisory when absent. PUA code points (`U+E400–E435`) and dingbat/arrow stylistic sets (`ss##`) remain out of scope.</li>
    </ul>

    <h2 id="phak-fa-su">Hakka Pha̍k-fa-sṳ (客語白話字) Support</h2>
    <p>Extending full support to Hakka Roman Orthography (Sixian 6-tone, Hailu 7-tone, and Taiwanese Hakka Bible usage) introduces four distinct Unicode and OpenType challenges beyond Taigi POJ:</p>
    <div class="diagram-box" aria-label="Hakka Pha̍k-fa-sṳ 7-tone paradigm specimen">
      {pfs_tones_svg}
    </div>
    <div class="table-wrapper" tabindex="0" role="region" aria-label="Hakka Pha̍k-fa-sṳ tone diacritic matrix across Sixian and Hailu">
      <table>
        <thead>
          <tr><th scope="col">Hakka Tone</th><th scope="col">Sixian / Hailu Pitch</th><th scope="col">Diacritic &amp; Codepoint</th><th scope="col">`fu` Series</th><th scope="col">`sṳ` Series</th></tr>
        </thead>
        <tbody>
          <tr><th scope="row">Tone 1</th><td>Sixian 24 / Hailu 53</td><td>Circumflex `◌̂` (`U+0302`)</td><td>`fû` (夫)</td><td>`sṳ̂` (詩)</td></tr>
          <tr><th scope="row">Tone 2</th><td>Sixian 31 / Hailu 24</td><td>Acute `◌́` (`U+0301`)</td><td>`fú` (府)</td><td>`sṳ́` (史)</td></tr>
          <tr><th scope="row">Tone 3</th><td>Sixian 55 / Hailu 11</td><td>Unmarked</td><td>`fu` (富)</td><td>`sṳ` (試)</td></tr>
          <tr><th scope="row">Tone 4</th><td>Sixian 2 / Hailu 5 (`-p -t -k`)</td><td>Unmarked</td><td>`fuk` (福)</td><td>`sṳt` (識)</td></tr>
          <tr><th scope="row">Tone 5</th><td>Sixian 11 / Hailu 55</td><td>Grave `◌̀` (`U+0300`)</td><td>`fù` (扶)</td><td>`sṳ̀` (時)</td></tr>
          <tr><th scope="row">Tone 7</th><td>Hailu <strong>33</strong> (mid level)</td><td><strong>Ring Above `◌̊` (`U+030A`)</strong> <em>(or `◌̄`)</em></td><td><strong>`fů`</strong> (護)</td><td><strong>`sṳ̊`</strong> (寺)</td></tr>
          <tr><th scope="row">Tone 8</th><td>Sixian 5 / Hailu 2 (`-p -t -k`)</td><td><strong>Vertical Line `◌̍` (`U+030D`)</strong></td><td><strong>`fu̍k`</strong> (服)</td><td><strong>`sṳ̍t`</strong> (食)</td></tr>
        </tbody>
      </table>
    </div>
    <ul>
      <li><strong>Hollow ring `◌̊` (`U+030A`) &amp; dotless `i̊`:</strong> `build_poj.py` checks `0x02DA` (`ring`) for ≥ 2 contours before reuse, or draws `draw_ring_ccw` with `ring_st ≤ 0.27 × outer_d` so small sizes never plug into a solid dot, while `ccmp` swaps `i → dotlessi` before `U+030A`.</li>
      <li><strong>Signature `ṳ / Ṳ` (`U+1E73 / U+1E72`) 3-way normalization:</strong> Supports NFC (`ṳ + U+030A`), NFD (`u + U+0324 + U+030A`, since <code>ccc 220 &lt; 230</code>), and IME tone-first inputs (`ů + U+0324`, `ú + U+0324`, `u + U+030D + U+0324`) in `ccmp`, plus `y / Y` tones (`ý ỳ ŷ ȳ ẙ y̍`).</li>
      <li><strong>The `fi` Ligature Trap (`fi̍t`, `fi̊`):</strong> Unlike Taigi POJ, Hakka Pha̍k-fa-sṳ uses initial `f`. HarfBuzz executes `ccmp` and `liga` together in ascending `GSUB.LookupList` index order: if `ccmp` sits after `liga`, `f + i → f_i` runs first and strands `U+030D`/`U+030A` at `(0,0)`. Placing `Soft_Dotted` and primary `ccmp` ligatures at <strong>`LookupList[0..2]`</strong> protects `fi̍t` and `fi̊` while preserving `fit` and `ffi`.</li>
    </ul>
    <div class="ba-pair">
      <div class="ex bad">
        <div class="label"><span class="tag bad">Before / Defect</span>Upstream `Amiri` (`liga` runs before `ccmp`): `fi̍t` &amp; `fi̊` swallow `i` into `f_i`</div>
        <div class="svg-slot">{pfs_fi_before}</div>
      </div>
      <div class="ex good">
        <div class="label"><span class="tag good">After / Pass</span>Rebuilt (`LookupList[0..2]` `ccmp`): dotless `i̍` &amp; `i̊` compose cleanly ahead of `liga`</div>
        <div class="svg-slot">{pfs_fi_after}</div>
      </div>
    </div>

    <h2 id="failure-gallery">All 11 Issue Categories (`I-01`–`I-11`) · Real Before &amp; After</h2>
    <p>Every item below is rendered straight from real OpenType outlines shaped through HarfBuzz (`SVGPathPen`), pairing real defects caught during batch audits or refinement rounds against passing builds. These 11 categories define the exact inspection rubric shared across all five skills.</p>
{gallery}

    <h2 id="how">How: The Three-Stage Closed-Loop Skill System</h2>
    <p>Five coordinated skills in <a href="https://github.com/PehoejiKesi/PehoejiSkills">PehoejiSkills</a> turn single-shot guessing into a reproducible engineering loop with hard deterministic gates and an isolated AI visual critic.</p>

    <div class="diagram-box" aria-label="Three-stage POJ skill workflow diagram">
      {arch_svg}
    </div>

    <div class="stage-cards">
      <div class="stage-card">
        <h3>Stage 1 · Build &amp; Repair</h3>
        <p><code>poj-mark-design</code> (`build_poj.py`) analyzes stem width, italic slant, circular dot style, and `vmtx`/`hmtx`/monospaced constraints to build matched glyphs across `glyf` TTF, `CFF ` OTF, Han-Lo CJK, Variable, Monospace, and `COLR` v0 fonts.</p>
      </div>
      <div class="stage-card">
        <h3>Stage 2 · Evidence &amp; 2-Part Report</h3>
        <p><code>poj-font-design-guideline</code> + <code>poj-shaping-audit</code> + <code>poj-webfont-subsetting</code> run 11 deterministic checks, render 10 fallback-free HarfBuzz PNG plates (`prepare.py`), embed <code>PojTofuTrap</code> live testing, and compile the 2-part report (`report.py`).</p>
      </div>
      <div class="stage-card critic">
        <h3>Stage 3 · Fresh-Critic Auto-Loop</h3>
        <p><code>poj-auto-refine</code> (`loop_runner.py`) locks original backups, dispatches a brand-new read-only visual critic subagent each round (`I-01`–`I-11`), runs idempotent `round_N_fix.py` scripts, and repeats (max 5 rounds) until <code>0</code> issues pass.</p>
      </div>
    </div>

    <h3 id="stage-1">Stage 1: Automated Style Geometry (`poj-mark-design`)</h3>
    <p>Rather than pasting static marks across every typeface, `build_poj.py` extracts parent geometry directly from native glyph contours before synthesizing missing marks:</p>
    <ul>
      <li><strong>Optical stroke &amp; slant extraction:</strong> Ray-casts horizontally across base stem mid-heights (`50%` vertical slice), reads `post.italicAngle` plus top/bottom contour medians, and checks `native_nsup`/`native_Nsup` slant parity (`|Δslope| ≤ 0.08`) so unstyled `sups` stubs (such as upright `N.sups` in slanted faces) are automatically rejected and synthesized from `N`.</li>
      <li><strong>Shoulder dot &amp; bowl clearance:</strong> Prefers native circular `U+0307` (`dotaccentcomb`) copied unscaled, enforces `min_bowl_gap = max(0.056 * UPM, 0.48 * dot_w)` outside `o`/`O` bowls, and generates dot-first ligatures alongside canonical `ccmp`.</li>
      <li><strong>OpenType `LookupList[0]` &amp; `IgnoreMarks` kerning:</strong> Prepends `Soft_Dotted` and primary `ccmp` ligatures at `GSUB.LookupList[0..2]` (shifting all existing lookup indices via `shift_gsub_lookup_indices`) ahead of `liga` so `fi̍t`/`fi̊` never collapse into `f_i`, guards partial `smcp`/`c2sc` lookups, adds `IgnoreMarks` `PairPos` kerns after overhanging `íⁿ`/`i̋ⁿ` and hyphen tucks under `ⁿ`/`ᴺ`, enforces `hmtx.lsb == glyf.xMin`, strips `--` ligatures, and preserves all `latn` features.</li>
    </ul>

    <div class="diagram-box compact" aria-label="POJ geometry clearances diagram">
      {geom_svg}
    </div>

    <h3 id="stage-2">Stage 2: 10 HarfBuzz Plates, `PojTofuTrap` &amp; 2-Part Report</h3>
    <p>Each audit generates a self-contained two-part HTML report unlocked only when the `evidence.json` SHA-256 hash, all 10 PNG plate hashes, and all 11 deterministic hard gates align. One of them measures every tone mark on every letter against the place of the font's own accents, so a mark that stands beside its letter, runs into it, or sits higher, lower or further aside than the other accents stops the report (`mark_place.py`). Two more rows of the gate table are advisory and never block the report: how far the raised `ⁿ` / `ᴺ` stands from its letter (`sup_near.py`), and how far the dot of `o͘` / `O͘` stands from its letter (`dot_near.py`). Further rows look at running text and at Apple's engine: the hyphen after `ⁿ`, marks on the forms a letter takes inside a word, and tone 6 (`text_check.py`), and whether Safari and other Mac programs set the same text in the same way (`apple_check.py`). A clear fault there stops the report too. The builder ends with a last pass that repairs these points (`finish.py`).</p>
    <div class="table-wrapper" tabindex="0" role="region" aria-label="Ten HarfBuzz specimen plates in Part 1 of the audit report">
      <table>
        <thead>
          <tr><th scope="col">Plate</th><th scope="col">Purpose</th><th scope="col">Critical Checks Covered</th></tr>
        </thead>
        <tbody>
          <tr><th scope="row">Plate 1 · <code>01-alphabet.png</code></th><td>All POJ consonants, digraphs, vowels (`o͘`), nasals (`m n ng ⁿ ᴺ`) and the ambiguity strip (`i ı j l 1`, `o o͘`, `n ⁿ`).</td><td><code>I-01</code>, <code>I-02</code>, <code>I-05</code>, original donor comparison with red `NOTDEF` row badges; `I-06` style of every added mark beside the font's own accent of the same case.</td></tr>
          <tr><th scope="row">Plate 2 · <code>02-tone-variants.png</code></th><td>Every POJ tone-bearing base (`a i u o͘ e o m n ng`, lc &amp; UC) across Tones 1–9, plus a height band.</td><td><code>I-03</code>, <code>I-05</code>, <code>I-06</code>, <code>I-07</code>, <code>I-08</code> height band.</td></tr>
          <tr><th scope="row">Plate 3 · <code>03-spotlight-ou-nasal.png</code></th><td>68pt zoom on `o͘/O͘` (all tones) and `n ⁿ piⁿ íⁿ îⁿ īⁿ i̍ⁿh N ᴺ SIᴺ SIAᴺ-IM`, plus stop consonants, tone marks beside neighbouring letters (`jī lī tī kī Jī Tī Kī Pî chiū lâi īⁿ`) &amp; monospace grid alignment.</td><td><code>I-03</code>, <code>I-04</code> (`o͘` bowl clearance, `ⁿ`/`ᴺ` weight &amp; slant, hyphen tuck), <code>I-06</code> (tone mark clear of the dot of `j`, the bar of `T`, ascenders), <code>I-11</code> mono grid.</td></tr>
          <tr><th scope="row">Plate 4 · <code>04-combined-words.png</code></th><td>Attested ChhoeTaigi⁺ dictionary words across every POJ vowel, `m`/`ng`, and `ⁿ` compounds (`Khak-si̍t`, `nŏ͘-sín`).</td><td><code>I-01</code>, <code>I-03</code>, <code>I-04</code>, <code>I-05</code>, <code>I-07</code>, <code>I-08</code> real word rhythm.</td></tr>
          <tr><th scope="row">Plate 5 · <code>05-normalization.png</code></th><td>Stacking parity across `NFC`, `NFD` and IME `dot-first` (`o + U+0358 + tone`) input.</td><td><code>I-09</code> mandatory `ccmp` &amp; `mark`/`mkmk` parity regardless of input sequence.</td></tr>
          <tr><th scope="row">Plate 6 · <code>06-sentences.png</code></th><td>Connected POJ sentences (`o̍h--o͘h`), 16pt reading rows, and Taigi Han-Lo text.</td><td><code>I-04</code>, <code>I-08</code>, <code>I-10</code>, <code>I-11</code> line height &amp; Han-Lo balance.</td></tr>
          <tr><th scope="row">Plate 7 · <code>07-features.png</code></th><td>Every OpenType feature exposed by the font (`c2sc`, `smcp`, `salt`, `swsh`, `ss01–ss20`, `cv##`) shaped across POJ triggers.</td><td><code>I-05</code>, <code>I-07</code>, <code>I-10</code> catching alternate `i` dot leakage and small-cap Coastal/tone drops.</td></tr>
          <tr><th scope="row">Plate 8 · <code>08-special-poj.png</code></th><td>Special POJ, differences only: coastal accent `o̤ ṳ` (`kó̤-tiám`, `lṳ́-sài`) and traditional format with `ⁿ` after `o͘` or `h` (`hò͘ⁿ-hiân`, `ho͘hⁿ`).</td><td><code>I-01</code>, <code>I-03</code>, <code>I-04</code>, <code>I-06</code>, <code>I-08</code>, <code>I-09</code>.</td></tr>
          <tr><th scope="row">Plate 9 · <code>09-kpl.png</code></th><td>KPL, differences only: `ts tsh oo nn`, tone 9 double acute (`iő-káng`, `nőo-sín`) and the optional tone 6 caron.</td><td><code>I-01</code>, <code>I-05</code>, <code>I-06</code>, <code>I-07</code>, <code>I-09</code>.</td></tr>
          <tr><th scope="row">Plate 10 · <code>10-pfs.png</code></th><td>Hakka Pha̍k-fa-sṳ, differences only: `f v y ngi`, ring above (`fů`, `sṳ̊`), all `ṳ` tones, the `fi̍t` / `fi̊` hazard, sentences and Hakka Han-Lo.</td><td><code>I-01</code>, <code>I-05</code>, <code>I-06</code>, <code>I-07</code>, <code>I-08</code>, <code>I-09</code> ring hollowness.</td></tr>
        </tbody>
      </table>
    </div>
    <p>Beneath the 10 static HarfBuzz plates, Part 1 mounts a live editable specimen powered by <code>PojTofuTrap</code>—an in-memory TrueType font mapping `U+0021–036F`, `U+1D00–1EFF`, and `U+2010–209F` to unmistakable crossed tofu boxes placed immediately behind the audited webfont—plus interactive `letter-spacing` toggles (`0em`, `+0.06em`, `+0.14em`) to expose any dependency on optional ligatures or missing glyphs. Part 2 pairs the 11 automated verification gates (`context_sweep.py`, `mark_place.py`, `style_check.py`) with the AI inspection cards and copyable repair prompts.</p>

    <h3 id="stage-3">Stage 3: Closed-Loop Case Study (`Alkatra` Round 0 → Pass)</h3>
    <p>Rather than trusting the builder's own assumptions, <code>loop_runner.py</code> enforces strict role separation: each round generates fresh evidence plates and launches a brand-new read-only visual critic subagent with zero memory of how the fix was coded.</p>
    <ol>
      <li><strong>Round 0 (Discovery):</strong> Even when all deterministic checks passed on `Alkatra`, the fresh critic visually spotted `I-04` defects missed in naive metrics: upstream's `N.sups` stub gave an upright, unslanted sans `ᴺ` next to Alkatra's slanted calligraphic `S I A K O N`, and wide sidebearings left pockets before hyphens in `SAᴺ-KOAN` and `saⁿ-koan`. (`loop_runner.py record` exited `2`.)</li>
      <li><strong>Rounds 1–3 (Targeted Precision Iteration):</strong> Early fixes rebuilt `ᴺ` from native `N` and added `-88u` / `-160u` hyphen kerns, while fresh critics caught contour chamfering on tips, slightly squat cap aspect ratio, and tight `i̋ⁿ` clearance (`i_uni030B` overhangs `+67u` past advance width).</li>
      <li><strong>Final Convergence &amp; WOFF2 Parity:</strong> Measuring exact `BoundsPen` coordinates yielded `uni1D3A` scaled `(0.55, 0.48)` with `+0.045` shear and `+8.5u` stem compensation, `+145u` PairPos clearance on `i̋ⁿ` (`90u+` open daylight), and `-195u` `IgnoreMarks` hyphen tucks under both `ⁿ` and `ᴺ`. `sync_woff2.py` stages a deterministic encode, verifies semantic `glyf` + OpenType table parity, all 89 mandatory codepoints, and HarfBuzz shaping parity with `0` `.notdef`, and atomically mirrors to distribution targets.</li>
    </ol>

    <h3 id="quick-run">Running the Pipeline</h3>
    <pre><code># 1. Start closed-loop Stage 1 -&gt; Stage 2 workspace (max 5 evaluations)
python3 poj-auto-refine/tools/loop_runner.py init MyFont-Regular.ttf --work work/myfont

# 2. Record fresh critic review.json (exit 2 -&gt; suggests fixes/round_N_fix.py; exit 0 -&gt; pass + HTML/WOFF2)
python3 poj-auto-refine/tools/loop_runner.py record work/myfont \
  --review work/myfont/rounds/round-0/review.json \
  --report-out reports/MyFont-Regular.html \
  --woff2-out dist/MyFont-Regular.woff2

# 3. Apply idempotent fix script and generate Round N+1 evidence plates
python3 poj-auto-refine/tools/loop_runner.py apply-fix work/myfont \
  --script work/myfont/fixes/round_1_fix.py \
  --summary "Matched U+1D3A slant/weight and added i̋ⁿ / hyphen PairPos kerns"</code></pre>

{pager}

    <footer class="doc-footer">
      PehoejiFont project · Source on <a href="https://github.com/PehoejiFont/PehoejiFont.github.io">PehoejiFont.github.io</a> &amp; <a href="https://github.com/PehoejiKesi/PehoejiSkills">PehoejiSkills</a>
    </footer>
  </main>

{toc_and_tail}
</body>
</html>
"""


def render_zh() -> str:
    arch_svg = load_svg("architecture")
    geom_svg = load_svg("geometry")
    pfs_tones_svg = load_svg("pfs_tones")
    pfs_fi_before = load_svg("pfs_fi_before")
    pfs_fi_after = load_svg("pfs_fi_after")
    gallery = build_failure_gallery("zh-tw")

    return f"""<!doctype html>
<html lang="zh-Hant-TW">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AI 自動精修技能（原理與流程） — 白話字（POJ）字型技術文件</title>
<meta name="description" content="完整圖解 PehoejiSkills 三階段閉環台語白話字（POJ）字型工程技能：Unicode 與整形原理、11 大視覺故障對照圖庫（I-01–I-11）、10 張 HarfBuzz 檢驗圖版、PojTofuTrap 與獨立 AI 視覺審查精修流程。">
<link rel="stylesheet" href="../assets/site.css">
<link rel="icon" type="image/svg+xml" href="../assets/img/logo.svg">
<link rel="alternate" hreflang="en" href="../skill.html">
<style>{EXTRA_CSS}</style>
</head>
<body>
<header class="topbar">
  <div class="topbar-inner">
    <button class="menu-btn" id="menu-toggle" type="button" aria-label="開啟導覽選單">☰</button>
    <a class="brand" href="./">
      <span class="brand-mark" aria-hidden="true"></span>
      <span>PehoejiFont</span>
      <span class="brand-badge">文件</span>
    </a>
    <div class="topbar-spacer"></div>
    <button class="search-trigger" id="search-trigger" type="button">
      <span>⌕</span>
      <span class="search-label">搜尋文件…</span>
      <span class="kbd">⌘K</span>
    </button>
    <a class="icon-btn lang-switch" href="../skill.html" hreflang="en" lang="en">EN</a>
    <button class="icon-btn" id="theme-toggle" type="button">☾ 暗色</button>
    <a class="icon-btn gh-link" href="https://github.com/PehoejiFont/PehoejiFont.github.io">GitHub</a>
  </div>
</header>

<div class="sidebar-backdrop" id="sidebar-backdrop"></div>

<div class="doc-shell">
{sidebar_html("zh-tw")}

  <main class="doc-main">
    <div class="breadcrumb"><a href="./">首頁</a> › <span>實務指南</span> › <span>AI 自動精修技能</span></div>
    <h1>AI 自動精修技能：核心原理與閉環流程</h1>
    <p class="lead">為什麼一般拉丁與漢字字型在寫台語白話字（POJ）、海口腔字母、教育部羅馬字（KPL）第九調以及客語白話字（<code>Pha̍k-fa-sṳ</code>）時經常靜悄悄地破版——以及新版五合一 <code>PehoejiSkills</code> 技能組如何透過三階段閉環自動補齊、檢驗並反覆精修字型直到全數通過。</p>

    <h2 id="why">為什麼（Why）：台語與客語羅馬字在字型裡究竟破在哪裡？</h2>
    <p>常見歐文字型（如法語、越南語）之所以直接就能顯示，是因為它們多半擁有獨立的 Unicode 預組字元（Precomposed）。然而台語白話字（POJ）與客語白話字（Pha̍k-fa-sṳ）都必須仰賴動態「組合附加符號（Combining Marks）」（如 `o͘`、`◌̍`、`ṳ̊`、`Ṳ̍`、`i̊`），這會同時考驗 Unicode 碼序、字型 OpenType 查找表順序與各作業系統整形引擎的協調能力。</p>

    <div class="table-wrapper" tabindex="0" role="region" aria-label="POJ 字型渲染故障技術根因">
      <table>
        <thead>
          <tr><th scope="col">技術根因</th><th scope="col">Unicode / OpenType 機制</th><th scope="col">未修改字型的實際失效表現</th></tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">Unicode 17.0 穩定性凍結政策</th>
            <td>自 2001/2005 政策凍結後，Unicode 永遠不會再為 `o͘`（`o+U+0358`）與第八調豎槓（`U+030D`）新增單一預組字碼。</td>
            <td>只覆蓋 Latin-1 / Extended-A 的字型會直接遺失 `o̍͘`、`a̍ e̍ i̍ o̍ u̍ m̍ n̍` 與 `O̤̍`／`Ṳ̍`。</td>
          </tr>
          <tr>
            <th scope="row"><code>ccc=230</code> 與 <code>ccc=232</code> 標準順序</th>
            <td>上方聲調（`ccc=230`）依正規化永遠排在右上圓點（`U+0358`、`ccc=232`）之前；但輸入法有時產生「先點後調」。</td>
            <td>規則若僅寫單一順序，NFD 或先點後調立即錯位；規則誤放選用 `liga`/`clig` 時，只要 CSS 設定 `letter-spacing` 便整個解體。</td>
          </tr>
          <tr>
            <th scope="row">HarfBuzz 全有或全無定位法則</th>
            <td>只要同一音節叢集（Cluster）中有任何符號缺乏 `mark`/`mkmk` 錨點，引擎就會放棄該音節所有附加符號定位。</td>
            <td>只要缺了一個錨點，原本有錨點的 `ó͘` 或 `ó̤` 也會整組掉回基線撞在一起。</td>
          </tr>
          <tr>
            <th scope="row"><code>Soft_Dotted</code> `i`／`j` 無點替換</th>
            <td>所有帶調小寫 `i`（含 `U+030D`、`U+030B`、`U+0306`）必須先經由 `ccmp` 換成無點 `ı`（`U+0131`），且優先於 `ss01`/`salt`。</td>
            <td>`i̍` 頭上同時頂著圓點與豎槓（或短音弧），遠看極易誤認成 `l`、`1` 或 `I`。</td>
          </tr>
          <tr>
            <th scope="row">上標鼻音 `ⁿ`／`ᴺ` 與 NFKC 破壞</th>
            <td>`U+207F`（`ⁿ`）與 `U+1D3A`（`ᴺ`）沒有大小寫對應，遇 NFKC 正規化會退化成普通 `n`（`thiⁿ` 變 `thin`）。</td>
            <td>偷懶沿用字型裡殘存的直立細體 `N.sups` 會與斜體母字風格衝突，`īⁿ`/`i̋ⁿ` 調號擦撞，且 `siaⁿ-im` 連字號前會留下顯眼空洞。</td>
          </tr>
          <tr>
            <th scope="row">輕聲雙連字號（`--`）保護</th>
            <td>白話字與 KPL 輕聲使用兩個相連連字號（如 `chhui--loeh`、`o̍h--o͘h`）。</td>
            <td>字型內建的 `calt`/`liga` 常自動將 `--` 合併成單條短破折號 `–`，改變正寫法結構。</td>
          </tr>
          <tr>
            <th scope="row">瀏覽器逐字補字盲區（`PojTofuTrap`）</th>
            <td>瀏覽器遇到字型缺字時會靜默借用作業系統他款字型補上，造成表面看似正常的錯覺。</td>
            <td>唯有在 CSS 字型堆疊中將待測字型與系統字型之間夾入「交叉豆腐陷穽字型」`PojTofuTrap`，缺字才無所遁形。</td>
          </tr>
        </tbody>
      </table>
    </div>

    <h3 id="scope">收錄標準範圍（必備與補充）</h3>
    <ul>
      <li><strong>核心必備範圍：</strong>全部台語 POJ 母音（`a, e, i, o, u, o͘`）、客語白話字聲母與母音（`f, v, y, ngi, ṳ/Ṳ` 及 `ŷ ỳ ý ȳ ẙ y̍`）、成音節鼻音（`m, n, ng` 與大寫 `M, N, Ng, NG`）、第一至第八調（`◌́ ◌̀ ◌̂ ◌̄ ◌̍` 與圓弧短音符 `◌̆`）、客語海陸第七調上圓圈（`U+030A` `◌̊`）、上標鼻音（`ⁿ` `U+207F`、`ᴺ` `U+1D3A`）、泉腔／海口腔及客語共用下雙點（`o̤, O̤, ṳ, Ṳ` 搭配 `U+0324`）、KPL 第九調雙銳音（`U+030B`），以及全數 <strong>89</strong> 個必備 Unicode 17.0 `cmap` 字碼（10 個組合調號、6 個特殊字基與 73 個預組字母）。</li>
      <li><strong>補充與排除：</strong>歷史第六調抑揚符（`U+030C`：`ǎ ǐ ǔ ě ǒ`）列為補充參考；舊式私用區 PUA（`U+E400–E435`）與箭頭／圖示型 `ss##` 變體明確排除。</li>
    </ul>

    <h2 id="phak-fa-su">客語白話字（Pha̍k-fa-sṳ）完整支援與工程關鍵</h2>
    <p>納入客家語羅馬字正寫法（四縣六調、海陸七調與客語聖經拼字傳統）後，字型除了共用台語 POJ 的第八調豎槓 `U+030D` 與下雙點 `ṳ/Ṳ` 之外，還必須解決四項客語特有的字形與 OpenType 難題：</p>
    <div class="diagram-box" aria-label="客語白話字七調變化展示（fu 與 sṳ）">
      {pfs_tones_svg}
    </div>
    <div class="table-wrapper" tabindex="0" role="region" aria-label="客語白話字四縣與海陸調號對照表">
      <table>
        <thead>
          <tr><th scope="col">客語聲調</th><th scope="col">四縣 / 海陸調值</th><th scope="col">調號與 Unicode 碼位</th><th scope="col">`fu` 調型範例</th><th scope="col">`sṳ` 調型範例</th></tr>
        </thead>
        <tbody>
          <tr><th scope="row">第一調</th><td>四縣 24 / 海陸 53</td><td>抑揚號 `◌̂`（`U+0302`）</td><td>`fû`（夫）</td><td>`sṳ̂`（詩）</td></tr>
          <tr><th scope="row">第二調</th><td>四縣 31 / 海陸 24</td><td>銳音號 `◌́`（`U+0301`）</td><td>`fú`（府）</td><td>`sṳ́`（史）</td></tr>
          <tr><th scope="row">第三調</th><td>四縣 55 / 海陸 11</td><td>無附加符號</td><td>`fu`（富）</td><td>`sṳ`（試）</td></tr>
          <tr><th scope="row">第四調</th><td>四縣 2 / 海陸 5（`-p -t -k`）</td><td>無附加符號</td><td>`fuk`（福）</td><td>`sṳt`（識）</td></tr>
          <tr><th scope="row">第五調</th><td>四縣 11 / 海陸 55</td><td>重音號 `◌̀`（`U+0300`）</td><td>`fù`（扶）</td><td>`sṳ̀`（時）</td></tr>
          <tr><th scope="row">第七調</th><td>海陸 <strong>33（中平調）</strong></td><td><strong>上圓圈 `◌̊`（`U+030A`）</strong> <em>（或 `◌̄`）</em></td><td><strong>`fů`</strong>（護）</td><td><strong>`sṳ̊`</strong>（寺）</td></tr>
          <tr><th scope="row">第八調</th><td>四縣 5 / 海陸 2（`-p -t -k`）</td><td><strong>上豎槓 `◌̍`（`U+030D`）</strong></td><td><strong>`fu̍k`</strong>（服）</td><td><strong>`sṳ̍t`</strong>（食）</td></tr>
        </tbody>
      </table>
    </div>
    <ul>
      <li><strong>中空上圓圈 `◌̊`（`U+030A`）與去點 `i̊`：</strong>`build_poj.py` 先檢查 `U+02DA`（`ring`）是否具備雙層中空輪廓，若缺少則呼叫 `draw_ring_ccw` 以壁厚上限 `≤ 0.27 × outer_d` 繪製清晰中空圓環，避免縮小時實心化成黑點；`ccmp` 亦同步將 `i̊` 轉為無點 `dotlessi`。</li>
      <li><strong>客語核心母音 `ṳ / Ṳ`（`U+1E73 / U+1E72`）三序一致與 `y / Y` 帶調字母：</strong>由於 `U+0324`（`ccc=220`）小於上方調號（`ccc=230`），同時支援 NFC（`ṳ+030A`）、NFD（`u+0324+030A`）與先圈後點（`ů+0324`、`ú+0324`），並補齊 `ŷ ỳ ý ȳ ẙ y̍` 大小寫。</li>
      <li><strong>客語 `fi` 連字衝突陷阱（`fi̍t`、`fi̊`）：</strong>不同於台語 POJ，客語大量使用聲母 `f`。HarfBuzz 在單一階段內係依照 <strong>`GSUB.LookupList` 索引由小到大</strong>依序執行 `ccmp` 與 `liga`：若新增的 `ccmp` 查找表排在字型原有的 `liga`（`f + i → f_i`）之後，`f + i` 會先被合併並把 `U+030D`/`U+030A` 遺棄在原點 `(0,0)`。本技能將 `Soft_Dotted` 與主要連字移至 <strong>`LookupList[0..2]`</strong>，讓 `fi̍t`、`fi̊` 先於 `liga` 合成無點音節，同時保留英文 `fit` 與 `ffi` 的連字美感。</li>
    </ul>
    <div class="ba-pair">
      <div class="ex bad">
        <div class="label"><span class="tag bad">修正前 / 問題</span>原始 `Amiri`（`liga` 早於 `ccmp`）：`fi̍t`、`fi̊` 被 `f_i` 連字吞噬並遺落調號</div>
        <div class="svg-slot">{pfs_fi_before}</div>
      </div>
      <div class="ex good">
        <div class="label"><span class="tag good">修正後 / 通過</span>重排 `GSUB LookupList[0..2]`：`fi̍t`、`fi̊` 優先去點組字，並搭配中空 `fů`、`sṳ̊`</div>
        <div class="svg-slot">{pfs_fi_after}</div>
      </div>
    </div>

    <h2 id="failure-gallery">十一大視覺缺陷分類圖庫（`I-01`–`I-11`）真實前後對照</h2>
    <p>以下全部圖例皆由實際字型檔透過 HarfBuzz 與 `SVGPathPen` 即時渲染輸出，並列呈現工程精修過程中實際攔截到的原始缺陷（左／紅標）與修復後結果（右／綠標），也是五項技能共同遵循的檢查基準。</p>
{gallery}

    <h2 id="how">怎麼做（How）：三階段閉環自動精修系統</h2>
    <p><a href="https://github.com/PehoejiKesi/PehoejiSkills">PehoejiSkills</a> 將原本仰賴人工試誤的修字流程整合為五項協作技能，形成結合「幾何樣式自動建置 ＋ 確定性程式門檻 ＋ 獨立上下文 AI 視覺審查」的閉環管線。</p>

    <div class="diagram-box" aria-label="三階段 POJ 字型工程閉環架構圖">
      {arch_svg}
    </div>

    <div class="stage-cards">
      <div class="stage-card">
        <h3>第一階段 · 風格化建置</h3>
        <p><code>poj-mark-design</code>（`build_poj.py`）自動量測筆寬、斜度、圓點風格與等寬／可變／漢羅 `vmtx` 限制，統一支援 `glyf` TTF、`CFF ` OTF、漢羅、可變與 `COLR` 字型。</p>
      </div>
      <div class="stage-card">
        <h3>第二階段 · 雙部報告與檢驗</h3>
        <p><code>poj-font-design-guideline</code> ＋ <code>poj-shaping-audit</code> ＋ <code>poj-webfont-subsetting</code> 執行 11 道程式門檻、輸出 10 張零補字 HarfBuzz 圖版、嵌入 <code>PojTofuTrap</code> 互動區並編譯雙部 HTML 報告。</p>
      </div>
      <div class="stage-card critic">
        <h3>第三階段 · 獨立審查閉環</h3>
        <p><code>poj-auto-refine</code>（`loop_runner.py`）鎖定原始備份檔，每輪派出「全新唯讀 AI 視覺審查子代理」獨立看圖驗收（`I-01`–`I-11`），撰寫可重跑修補腳本並循環精修（上限 5 輪）至 `0` 問題。</p>
      </div>
    </div>

    <h3 id="stage-1">第一階段：風格幾何自動量測（`poj-mark-design`）</h3>
    <ul>
      <li><strong>筆畫粗細與傾斜一致性：</strong>在字身 50% 高度處掃描水平筆畫寬度、讀取 <code>post.italicAngle</code> 與輪廓上下四分位斜率，並驗證原生 <code>sups</code> 字符斜度誤差（<code>|Δslope| ≤ 0.08</code>），自動剔除風格不符的殘件 <code>N.sups</code>，改由母字 <code>N</code>/<code>n</code> 精準合成。</li>
      <li><strong>肩部圓點與字碗間距：</strong>優先採用母字形圓形 `U+0307`（依比例縮放），強制設定 `o`/`O` 字碗右上間隙 `min_bowl_gap ≥ max(0.056 UPM, 0.48 * dot_w)`，並同時註冊 `ccmp` 標準順序與先點後調連字。</li>
      <li><strong>`GSUB LookupList[0]` 與 `IgnoreMarks` 字距微調：</strong>將 `Soft_Dotted` 與 POJ／客語主要連字插入 `GSUB.LookupList[0..2]`（先於 `liga` 以守護 `fi̍t`/`fi̊`）、驗證完整小寫 `smcp`/`c2sc` 才寫入小型大寫映射、為 `īⁿ`/`i̋ⁿ` 加入字距緩衝及 `ⁿ`/`ᴺ` 後方負向內縮、強制 `hmtx.lsb == glyf.xMin`、去除 `--` 合併規則，同時完整保留原始 `kern`、`liga` 與 `ss##`。</li>
    </ul>

    <div class="diagram-box compact" aria-label="POJ 關鍵間距與基線結構圖">
      {geom_svg}
    </div>

    <h3 id="stage-2">第二階段：10 張 HarfBuzz 檢驗圖版、`PojTofuTrap` 與雙部報告</h3>
    <p>每份離線 HTML 報告均綁定 `evidence.json` 與 10 張圖版的 SHA-256 指紋，唯有與審核當下字型完全一致時才可編譯輸出。門檻表另有兩列僅供參考、不影響報告輸出：上標 `ⁿ`／`ᴺ` 與前一字母的距離（`sup_near.py`），以及 `o͘`／`O͘` 右上點與字母的距離（`dot_near.py`）。</p>
    <div class="table-wrapper" tabindex="0" role="region" aria-label="第一部 10 張 HarfBuzz 檢驗圖版一覽表">
      <table>
        <thead>
          <tr><th scope="col">檢驗圖版</th><th scope="col">呈現內容與重點範圍</th><th scope="col">對應問題分類</th></tr>
        </thead>
        <tbody>
          <tr><th scope="row">圖版 1 · <code>01-alphabet.png</code></th><td>全體 POJ 子音、雙字母、母音（含 `o͘`）、鼻音（`m n ng ⁿ ᴺ`）與易混淆對照組（`i ı j l 1`、`o o͘`、`n ⁿ`）。</td><td><code>I-01</code>、<code>I-02</code>、<code>I-05</code>，並標示原始未修字型之紅底 `NOTDEF` 缺字列；`I-06` 逐一並列新增調號與原字型同大小寫之調號，比對風格。</td></tr>
          <tr><th scope="row">圖版 2 · <code>02-tone-variants.png</code></th><td>所有 POJ 可帶調字母（`a i u o͘ e o m n ng` 大小寫）涵蓋 1–9 調，並附高度帶對照。</td><td><code>I-03</code>、<code>I-05</code>、<code>I-06</code>、<code>I-07</code>、<code>I-08</code> 高度帶。</td></tr>
          <tr><th scope="row">圖版 3 · <code>03-spotlight-ou-nasal.png</code></th><td>特寫放大（68pt）全調號 `o͘`/`O͘` 與 `n ⁿ piⁿ íⁿ îⁿ īⁿ i̍ⁿh N ᴺ SIᴺ SIAᴺ-IM`，另含閉口音節、調號與鄰字間距列（`jī lī tī kī Jī Tī Kī Pî chiū lâi īⁿ`）與等寬網格測試列。</td><td><code>I-03</code>、<code>I-04</code>（圓點 clearance、`ⁿ`/`ᴺ` 字距與字重）、<code>I-06</code>（調號不可碰到 `j` 的點、`T` 的橫畫或升部）、<code>I-11</code> 等寬格。</td></tr>
          <tr><th scope="row">圖版 4 · <code>04-combined-words.png</code></th><td>精選自 ChhoeTaigi⁺ 辭典之 POJ 字詞（`Khak-si̍t`、`nŏ͘-sín` 等），涵蓋每個母音、`m`/`ng` 與 `ⁿ` 組合。</td><td><code>I-01</code>、<code>I-03</code>、<code>I-04</code>、<code>I-05</code>、<code>I-07</code>、<code>I-08</code>。</td></tr>
          <tr><th scope="row">圖版 5 · <code>05-normalization.png</code></th><td>並列比較 <code>NFC</code>、<code>NFD</code> 與輸入法<code>先點後調（dot-first）</code>。</td><td><code>I-09</code> 強制 `ccmp` 與組字順序一致性。</td></tr>
          <tr><th scope="row">圖版 6 · <code>06-sentences.png</code></th><td>台語連續文句、輕聲 `--`（`o̍h--o͘h`）、16pt 內文大小與台語漢羅混排範例。</td><td><code>I-04</code>、<code>I-08</code>、<code>I-10</code>、<code>I-11</code> 行距與字級可讀性。</td></tr>
          <tr><th scope="row">圖版 7 · <code>07-features.png</code></th><td>針對字型實際暴露之全部 OpenType 功能（`c2sc`、`smcp`、`salt`、`swsh`、`ss01–ss20`、`cv##`）逐一渲染對照。</td><td><code>I-05</code>、<code>I-07</code>、<code>I-10</code> 抓出變體切換漏點與小型大寫掉調號。</td></tr>
          <tr><th scope="row">圖版 8 · <code>08-special-poj.png</code></th><td>特殊 POJ，只列差異：海口腔 `o̤ ṳ`（`kó̤-tiám`、`lṳ́-sài`）與傳統寫法，`ⁿ` 接在 `o͘` 或 `h` 之後（`hò͘ⁿ-hiân`、`ho͘hⁿ`）。</td><td><code>I-01</code>、<code>I-03</code>、<code>I-04</code>、<code>I-06</code>、<code>I-08</code>、<code>I-09</code>。</td></tr>
          <tr><th scope="row">圖版 9 · <code>09-kpl.png</code></th><td>KPL，只列差異：`ts tsh oo nn`、第 9 調雙銳音符（`iő-káng`、`nőo-sín`）與選用的第 6 調 `◌̌`。</td><td><code>I-01</code>、<code>I-05</code>、<code>I-06</code>、<code>I-07</code>、<code>I-09</code>。</td></tr>
          <tr><th scope="row">圖版 10 · <code>10-pfs.png</code></th><td>客語白話字，只列差異：`f v y ngi`、上圓圈（`fů`、`sṳ̊`）、`ṳ` 全調、`fi̍t`／`fi̊` 連字風險、文句與客語漢羅。</td><td><code>I-01</code>、<code>I-05</code>、<code>I-06</code>、<code>I-07</code>、<code>I-08</code>、<code>I-09</code> 圓圈中空度。</td></tr>
        </tbody>
      </table>
    </div>
    <p>第一部報告下方隨附由 <code>PojTofuTrap</code> 保護之即時測試區（將拉丁與組合音調區全部對映至交叉豆腐字，置於待測字型正後方作為補字陷阱）與 `letter-spacing` 切換鈕；第二部則包含 11 項確定性自動化檢查表（其中 `mark_place.py` 量測每個聲調符號是否對準字母，高度與左右位置是否與其他符號一致；`text_check.py` 檢查連續文字中 `ⁿ` 後的連字號、字詞內的聲調符號與第六調；`apple_check.py` 比對 Apple 排版引擎的結果；建置最後由 `finish.py` 修正這些問題）、11 類 AI 視覺檢驗卡片、可直接複製之修復提示詞，以及跨輪數 96pt 前後放大對比圖。</p>

    <h3 id="stage-3">第三階段：閉環實戰範例（`Alkatra` 第 0 輪 → 全數通過）</h3>
    <ol>
      <li><strong>第 0 輪偵錯（發現實質風格差異）：</strong>當程式門檻全部通過時，全新上下文的唯讀視覺審查代理仍一眼抓出 `I-04` 問題：上游 `Alkatra` 內藏一個平直細長的無襯線 `N.sups` 殘件（導致 `ᴺ` 與原字體斜體書法感 `S I A K O N` 格格不入），且 `SAᴺ-KOAN`、`saⁿ-koan` 的連字號前出現明顯空白口袋。</li>
      <li><strong>第 1 至 3 輪精修對焦：</strong>初步修補雖重繪了 `ᴺ` 並加上基本字距，後續獨立視覺代理仍精準點出輪廓外擴造成筆端鈍化、`ᴺ` 外框比過於方寬，以及 `i_uni030B` 右伸筆鋒過近 `ⁿ`（`i̋ⁿ` 視覺緊迫）。</li>
      <li><strong>最終收斂通過與 WOFF2 雙向驗證：</strong>依據 `BoundsPen` 實測調整 `uni1D3A` 比例為 `(0.55, 0.48)`（斜切 `+0.045`、筆寬補償 `+8.5u`）、將 `i_uni030B → uni207F` 調至 `+145u`（留出逾 90 單位清晰空間），並以 `-195u` 讓連字號自然收進 `ⁿ`/`ᴺ` 下方。最後由 `sync_woff2.py` 單次編碼 WOFF2、驗證語意 `glyf` 與 OpenType 表一致、89 個必備碼位與 HarfBuzz 組字一致且 0 個 `.notdef` 後完成發佈。</li>
    </ol>

    <h3 id="quick-run">快速執行指令（Running the Pipeline）</h3>
    <pre><code># 1. 初始化閉環精修工作區（預設上限 5 輪評估）
python3 poj-auto-refine/tools/loop_runner.py init MyFont-Regular.ttf --work work/myfont

# 2. 寫入全新審查代理之 review.json（exit 2 產生修復腳本；exit 0 輸出報告與 WOFF2）
python3 poj-auto-refine/tools/loop_runner.py record work/myfont \
  --review work/myfont/rounds/round-0/review.json \
  --report-out reports/MyFont-Regular.html \
  --woff2-out dist/MyFont-Regular.woff2

# 3. 套用可重跑修補腳本並產出下一輪檢驗圖版
python3 poj-auto-refine/tools/loop_runner.py apply-fix work/myfont \
  --script work/myfont/fixes/round_1_fix.py \
  --summary "Matched U+1D3A slant/weight and added i̋ⁿ / hyphen PairPos kerns"</code></pre>

    <nav class="doc-pager" aria-label="上下頁導覽">
      <a class="pager-link prev" href="makers.html">
        <span class="pager-dir">← 上一頁</span>
        <span class="pager-title">字型開發者實作指南</span>
      </a>
      <a class="pager-link next" href="test.html">
        <span class="pager-dir">下一頁 →</span>
        <span class="pager-title">即時 POJ 測試台</span>
      </a>
    </nav>

    <footer class="doc-footer">
      PehoejiFont 計畫 · 全站文字採用 But Ko 製作之 <a href="https://github.com/ButTaiwan/genyo-font">源樣明體（GenYo Min）</a> · <a href="https://github.com/PehoejiKesi/PehoejiSkills">PehoejiSkills 原始碼</a>
    </footer>
  </main>

  <aside class="toc" aria-label="本頁目錄">
    <div class="toc-title">本頁目錄</div>
    <ul id="toc-list"></ul>
  </aside>
</div>

<script src="../assets/docs.js"></script>
</body>
</html>
"""


def inline_offline_css() -> str:
    return """
:root {
  color-scheme: light dark;
  --bg: light-dark(#faf8f4, #0f141c);
  --surface: light-dark(#ffffff, #171e29);
  --surface-alt: light-dark(#f2efe8, #1d2634);
  --svg-plate: light-dark(#fcfbf8, #131b26);
  --ink: light-dark(#1d1d1f, #e8ecf2);
  --muted: light-dark(#57606a, #9baab9);
  --line: light-dark(#ded9cf, #2a3444);
  --line-strong: light-dark(#c4bfb5, #3d4b61);
  --accent: light-dark(#0f4c81, #5ea5e8);
  --seal: light-dark(#c4320a, #ff7a45);
  --seal-soft: light-dark(#fce8e2, #381e17);
  --good: light-dark(#126e3d, #48d18b);
  --good-soft: light-dark(#e6f4ea, #143222);
  --bad: light-dark(#b42318, #ff7875);
  --bad-soft: light-dark(#fdecec, #3b191a);
  --radius: 10px;
  --shadow-sm: 0 1px 2px rgba(0, 0, 0, .06);
  --font-sans: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}
* { box-sizing: border-box; }
body { margin: 0; font-family: var(--font-sans); background: var(--bg); color: var(--ink); line-height: 1.66; }
.topbar { border-bottom: 1px solid var(--line); background: var(--surface); padding: 12px 24px; position: sticky; top: 0; z-index: 10; }
.topbar-inner { max-width: 1040px; margin: 0 auto; display: flex; align-items: center; }
.brand { display: inline-flex; align-items: center; gap: 8px; font-weight: 700; font-size: 18px; }
.brand-mark { width: 28px; height: 28px; border-radius: 6px; display: inline-flex; align-items: center; justify-content: center; background: var(--accent); color: #fff; font-weight: 700; }
.brand-badge { font-size: 12px; font-weight: 600; padding: 2px 8px; border-radius: 99px; background: var(--surface-alt); border: 1px solid var(--line); color: var(--muted); }
.doc-shell.single { max-width: 1040px; margin: 0 auto; padding: 24px 20px 64px; }
.breadcrumb { font-size: 13px; color: var(--muted); margin-bottom: 8px; }
h1 { margin: 6px 0 10px; font-size: clamp(26px, 3.2vw, 34px); line-height: 1.2; }
h2 { margin: 34px 0 12px; padding-top: 12px; border-top: 1px solid var(--line); font-size: 22px; }
h3 { margin: 24px 0 8px; font-size: 17.5px; color: var(--accent); }
.lead { font-size: 17px; color: var(--muted); max-width: 78ch; }
code, pre { font-family: ui-monospace, Menlo, monospace; }
code { background: var(--surface-alt); padding: 1px 5px; border-radius: 4px; font-size: 0.9em; }
pre { background: var(--surface-alt); border: 1px solid var(--line); padding: 14px; border-radius: 8px; overflow-x: auto; font-size: 13px; }
.table-wrapper { overflow-x: auto; border: 1px solid var(--line); border-radius: var(--radius); margin: 14px 0 22px; background: var(--surface); }
table { width: 100%; border-collapse: collapse; font-size: 14.5px; }
th, td { text-align: left; vertical-align: top; padding: 10px 13px; border-bottom: 1px solid var(--line); }
thead th { background: var(--surface-alt); font-weight: 700; }
.ex { background: var(--surface); border: 1px solid var(--line); border-left: 4px solid var(--line-strong); border-radius: var(--radius); padding: 13px 16px 15px; }
.ex.good { border-left-color: var(--good); }
.ex.bad { border-left-color: var(--bad); }
.ex .label { font-size: 14px; color: var(--muted); }
.tag { display: inline-block; font-size: 12px; font-weight: 700; padding: 1.5px 8px; border-radius: 99px; margin-right: 6px; }
.tag.good { background: var(--good-soft); color: var(--good); }
.tag.bad { background: var(--bad-soft); color: var(--bad); }
a { color: var(--accent); }
.doc-footer { margin-top: 40px; padding-top: 16px; border-top: 1px solid var(--line); font-size: 13.5px; color: var(--muted); }
"""


def convert_backticks(html_doc: str) -> str:
    # Convert inline markdown backticks outside <pre>/<style>/<svg> into <code>...</code>
    parts = re.split(r"(<pre>.*?</pre>|<style>.*?</style>|<svg[\s\S]*?</svg>)", html_doc, flags=re.DOTALL)
    out = []
    for i, part in enumerate(parts):
        if i % 2 == 1:
            out.append(part)
        else:
            replaced = re.sub(r"`([^`\n<>]+)`", lambda m: f'<code class="nowrap">{m.group(1)}</code>' if m.group(1) == "--" else f"<code>{m.group(1)}</code>", part)
            out.append(replaced)
    return "".join(out)


def main():
    en_out = SITE_ROOT / "skill.html"
    zh_out = SITE_ROOT / "zh-tw" / "skill.html"
    en_out.write_text(convert_backticks(render_en(offline=False)), encoding="utf-8")
    zh_out.write_text(convert_backticks(render_zh()), encoding="utf-8")
    SKILLS_GUIDE.parent.mkdir(parents=True, exist_ok=True)
    SKILLS_GUIDE.write_text(convert_backticks(render_en(offline=True)), encoding="utf-8")
    print("Wrote:", en_out)
    print("Wrote:", zh_out)
    print("Wrote:", SKILLS_GUIDE)


if __name__ == "__main__":
    main()
