#!/usr/bin/env python3
"""
Generate lightweight Han-Lo WOFF2 preview subsets (assets/fonts/hanlo/), render fresh
HarfBuzz outline specimens (assets/img/hanlo/) from the fonts in the PehoejiFont family repo
checkouts next to this repo (data/hanlo_pushed.json; Huninn/Iansui from bpmfvs/srcfonts), verify every WOFF2 subset with HarfBuzz,
and write data/hanlo_results.json for showcase.html / zh-tw/showcase.html.
"""
import io
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from fontTools.ttLib import TTFont
import uharfbuzz as hb_mod

PYTHON = sys.executable
REPO_ROOT = Path(__file__).resolve().parent.parent
FORKS_ROOT = REPO_ROOT.parent  # PehoejiFont family repos are checked out next to the site repo
# Upstream-ready fonts (Huninn, Iansui): local copies tracked in the bpmfvs fork
UPSTREAM_DIR = FORKS_ROOT / "bpmfvs" / "srcfonts"

# Forked/pushed repaired fonts: tracked in the repo (was a scratch file until 2026-12-21)
PUSHED = json.loads((REPO_ROOT / "data" / "hanlo_pushed.json").read_text(encoding="utf-8"))


def pushed_ttf(info):
    """Local checkout path of a pushed font, derived from its raw_url (…/raw/<branch>/<path>)."""
    rel = info["raw_url"].split(f"/raw/{info['branch']}/", 1)[1]
    return FORKS_ROOT / info["repo"] / rel


OUT_FONTS = REPO_ROOT / "assets/fonts/hanlo"
OUT_IMGS = REPO_ROOT / "assets/img/hanlo"
OUT_FONTS.mkdir(parents=True, exist_ok=True)
OUT_IMGS.mkdir(parents=True, exist_ok=True)

# Characters to preserve in the lightweight Han-Lo preview WOFF2 subset:
# Basic Latin, Latin-1, Latin Ext-A, POJ/KPL/coastal marks, CJK punctuation, and ~260 common Han-Lo Hanji
HANLO_SAMPLE_TEXT = (
    "台灣臺灣話白話字漢羅用羅馬字寫台語臺語有真優點第一伊完全正確表達講出來讀第二容易學字母曉聲調準已經人幾點鐘日"
    "漢字比起天差地中國話台文臺文將來應該全合理而且各種國際語言文字咱毋佇攏啥按怎欲閣猶誠足無未袂吃食看聽說學教"
    "家國山海風雨春夏秋冬天地人心水火木金土大中小上下左右前後東西南北一二三四五六七八九十百千萬億年日時分秒"
    "好歹新舊長短高低多寡快慢冷熱明暗紅黃藍綠黑白開關進出往來去留坐立行走跑跳笑哭愛恨喜怒哀樂平安快樂感謝再見"
    "早安午安晚安你好朋友老師學生父母兄弟姊妹阿公阿嬤厝邊頭尾故鄉土地海洋花草樹木鳥獸魚蟲日頭月娘天星雲霧雷電"
    "書冊筆墨紙硯詩歌音樂畫圖故事歷史文化傳統現代未來世界地球社會生活工作時間空間自然科學技術藝術教育健康幸福"
    # every Hanji of sample-text.txt
    "一世主也人伙來做先免冬利力原又台史命咱大好字學實寫少強思性惱想數文族是時曉會有款正歷油法灣無煩獻現白益看確祖符第素緊羅群聲能號表角言記話語讀超趕輕過量門間音頭額馬"
    "（）「」『』《》、。，；：！？—…　"
)

UNICODES = ",".join([
    "U+0020-007E",
    "U+00A0-017F",
    "U+0180-024F",  # Latin Extended-B (ǹ ȳ ȷ and the other precomposed POJ/coastal/Hakka letters)
    "U+02BC-02DC",
    "U+0300-030F",
    "U+0324",
    "U+0358",
    "U+1D3A",
    "U+1E00-1EFF",  # Latin Extended Additional (ḿ ṳ ẙ ỳ …)
    "U+2010-2026",
    "U+207F",
    "U+3000-303F",
    "U+FF00-FFEF",
])

FAMILIES = [
    # 5 upgraded from needs-work
    ("chiron-goround-tc", "Chiron GoRound TC", "ChironGoRoundTC-Regular.ttf", "Chiron GoRound TC POJ", "Sans Serif", "Chiron Fonts", "upgraded", "Rounded geometric Traditional Chinese sans upgraded with full Technique B + A POJ"),
    ("lxgw-marker-gothic", "LXGW Marker Gothic", "LXGWMarkerGothic-Regular.ttf", "LXGW Marker Gothic POJ", "Sans Serif", "LXGW", "upgraded", "Marker-style Traditional Chinese gothic upgraded with U+0358, ⁿ, ᴺ, and GPOS/ccmp POJ"),
    ("noto-sans-tc", "Noto Sans TC", "NotoSansTC-Regular.ttf", "Noto Sans TC POJ", "Sans Serif", "Google", "upgraded", "Standard Taiwan Traditional Chinese sans upgraded with full Technique B + A POJ"),
    ("noto-serif-tc", "Noto Serif TC", "NotoSerifTC-Regular.ttf", "Noto Serif TC POJ", "Serif", "Google", "upgraded", "Standard Taiwan Traditional Chinese Ming/serif upgraded with full Technique B + A POJ"),
    ("uoqmunthenkhung", "UoqMunThenKhung", "UoqMunThenKhung-Regular.ttf", "UoqMunThenKhung POJ", "Serif", "MoonlitOwen", "upgraded", "Classical woodblock Traditional Chinese serif upgraded with full POJ & GPOS mark tables"),
    # 6 repaired from has-poj-chars
    ("cactus-classical-serif", "Cactus Classical Serif", "CactusClassicalSerif-Regular.ttf", "Cactus Classical Serif POJ", "Serif", "MoonlitOwen", "repaired", "Classical Traditional Chinese serif repaired for o͘h/o͘ⁿ clearance and coastal ṳ/Ṳ"),
    ("chiron-hei-hk", "Chiron Hei HK", "ChironHeiHK-Regular.ttf", "Chiron Hei HK POJ", "Sans Serif", "Chiron Fonts", "repaired", "Modern Traditional Chinese sans repaired for unanchored ŏ͘/Ŏ͘ and o͘h/o͘ⁿ clearance"),
    ("chiron-sung-hk", "Chiron Sung HK", "ChironSungHK-Regular.ttf", "Chiron Sung HK POJ", "Serif", "Chiron Fonts", "repaired", "Modern Traditional Chinese serif repaired for o͘h/o͘ⁿ clearance, ᴺ, and coastal ṳ/Ṳ"),
    ("chocolate-classical-sans", "Chocolate Classical Sans", "ChocolateClassicalSans-Regular.ttf", "Chocolate Classical Sans POJ", "Sans Serif", "MoonlitOwen", "repaired", "Classical Traditional Chinese sans repaired for unanchored ŏ͘/Ŏ͘ and o͘h/o͘ⁿ clearance"),
    ("lxgw-wenkai-tc", "LXGW WenKai TC", "LXGWWenKaiTC-Regular.ttf", "LXGW WenKai TC POJ", "Handwriting", "LXGW", "repaired", "Kai-style Traditional Chinese font repaired with GPOS mark, dotless i̍/i̋, and anchored O͘"),
    ("lxgw-wenkai-mono-tc", "LXGW WenKai Mono TC", "LXGWWenKaiMonoTC-Regular.ttf", "LXGW WenKai Mono TC POJ", "Monospace", "LXGW", "repaired", "Monospace Kai Traditional Chinese font repaired with GPOS mark, dotless i̍/i̋, and anchored O͘"),
    # upstream POJ ready (WDXL was moved to repaired: fork PehoejiFont/WDXL-Lubrifont, entry in data/hanlo_pushed.json)
    ("huninn", "Huninn", "Huninn-Regular.ttf", "Huninn POJ", "Sans Serif", "justfont", "repaired", "jf open 粉圓 — Taiwan rounded Han-Lo font; upstream POJ extended for Hakka ẙ, coastal marks, all input orders and Apple programs"),
    ("iansui", "Iansui", "Iansui-Regular.ttf", "Iansui POJ", "Handwriting", "But Ko (ButTaiwan)", "repaired", "芫荽 — Taiwan MoE Kai Han-Lo font; upstream POJ extended for coastal o̤/ṳ, Hakka ů/ẙ, all input orders and Apple programs"),
    ("wdxl-lubrifont-tc", "WDXL Lubrifont TC", "WDXLLubrifontTC-Regular.ttf", "WDXL Lubrifont TC POJ", "Display", "NightFurySL2001", "repaired", "滑油字 — Display Traditional Chinese Han-Lo font repaired for coastal o̤/ṳ, stacked Ŏ̤/O̤̍, and Hakka ů/ẙ"),
]

UPSTREAM_URLS = {
    "Huninn-Regular.ttf": (
        "https://github.com/justfont/Huninn",
        "https://github.com/google/fonts/raw/main/ofl/huninn/Huninn-Regular.ttf",
    ),
    "Iansui-Regular.ttf": (
        "https://github.com/ButTaiwan/iansui",
        "https://github.com/google/fonts/raw/main/ofl/iansui/Iansui-Regular.ttf",
    ),
    "WDXLLubrifontTC-Regular.ttf": (
        "https://github.com/NightFurySL2001/WD-XL-font",
        "https://github.com/google/fonts/raw/main/ofl/wdxllubrifonttc/WDXLLubrifontTC-Regular.ttf",
    ),
}

results = []
for fid, family, ttf_name, css_name, cat, designer, mode, desc in FAMILIES:
    if mode == "upstream-ready":
        src_ttf = UPSTREAM_DIR / ttf_name
        repo_url, ttf_url = UPSTREAM_URLS[ttf_name]
    else:
        info = PUSHED[ttf_name]
        src_ttf = pushed_ttf(info)
        repo_url = info["repo_url"]
        ttf_url = info["raw_url"]

    woff2_name = ttf_name.replace(".ttf", ".woff2")
    spec_name = ttf_name.replace(".ttf", ".png")
    out_woff2 = OUT_FONTS / woff2_name
    out_spec = OUT_IMGS / spec_name

    # Subset to lightweight Han-Lo WOFF2 preserving ALL OpenType layout features
    subprocess.run(
        [
            PYTHON, "-m", "fontTools.subset", str(src_ttf),
            f"--output-file={out_woff2}",
            "--flavor=woff2",
            f"--unicodes={UNICODES}",
            f"--text={HANLO_SAMPLE_TEXT}",
            "--layout-features=*",
            "--no-hinting",
            "--desubroutinize",
        ],
        check=True,
    )

    # Verify WOFF2 subset shapes POJ + Han-Lo with zero notdefs
    tf_sub = TTFont(str(out_woff2))
    tf_sub.flavor = None
    buf_bytes = io.BytesIO()
    tf_sub.save(buf_bytes)
    face = hb_mod.Face(buf_bytes.getvalue())
    hfont = hb_mod.Font(face)
    hbuf = hb_mod.Buffer()
    hbuf.add_str("Ŏ͘！原來白話字是咱世間頭1款台語正寫法。確實，chit款羅馬字tùi咱人讀寫有大利益，m̄ thang看輕--i。白話字是1款音素文字，符號少，好記好學。咱人ê語言，SIAᴺ-IM是主角。Pe̍h-ōe-jī表現聲音ê能力強，也免煩惱chhōe無字thang寫。又koh咱祖先有kō͘白話字kā語言、歷史、思想寫--lo̍h-來。時間超過150冬，是台語文獻數量第一chē--ê。學白話字，chiū是teh學咱族群ka-tī ê語言hâm歷史。會曉讀白話字，chiū是好額人。會曉寫白話字，chiū是hâm咱台灣人ê歷史kap性命khiā做伙。咱hăn-tó͘-luh hōaⁿ ho͘ tiâu，油門chhui--loeh，趕緊tâng-chê來o̍h--o͘h！")
    hbuf.guess_segment_properties()
    hb_mod.shape(hfont, hbuf)
    notdefs = sum(1 for info in hbuf.glyph_infos if info.codepoint == 0)
    if notdefs:
        raise RuntimeError(f"WOFF2 subset {woff2_name} has {notdefs} notdefs!")

    # Fresh HarfBuzz outline specimen from the same source font
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([PYTHON, str(REPO_ROOT / "tools/poj_specimen.py"), tmp, str(src_ttf)], check=True,
                       stdout=subprocess.DEVNULL)
        pngs = sorted(Path(tmp).glob("*.png"))
        if len(pngs) != 1:
            raise RuntimeError(f"expected one specimen PNG for {ttf_name}, got {[p.name for p in pngs]}")
        shutil.copy2(pngs[0], out_spec)

    rec = {
        "id": fid,
        "family": family,
        "css_name": css_name,
        "category": cat,
        "designer": designer,
        "mode": mode,
        "desc": desc,
        "ttf_name": ttf_name,
        "woff2_name": woff2_name,
        "spec_name": spec_name,
        "ttf_size_mb": round(src_ttf.stat().st_size / (1024 * 1024), 1),
        "woff2_size_kb": round(out_woff2.stat().st_size / 1024),
        "ttf_url": ttf_url,
        "repo_url": repo_url,
    }
    results.append(rec)
    print(f"  OK {family:26s} | mode={mode:14s} | subset={rec['woff2_size_kb']:4d} KB | full={rec['ttf_size_mb']:4.1f} MB")

(REPO_ROOT / "data/hanlo_results.json").write_text(
    json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
)
print(f"\nGenerated {len(results)} Han-Lo WOFF2 subsets + specimens + data/hanlo_results.json!")
