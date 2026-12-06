#!/usr/bin/env python3
"""
Split PehoejiFont's Google Fonts catalog, shortlist, and fork lists into two tracks:
  1. Han-Lo (zh-tw): Traditional Chinese families suitable for Han-Lo (漢羅) typesetting
     - 15 shortlist families with Google Fonts 'chinese-traditional' subset
     - + Noto Sans TC (OFL RFN is 'Source', so keeping 'Noto Sans TC' requires no rename)
     - + Chiron Sung HK (companion serif to Chiron Hei HK, 46,907 Traditional Chinese glyphs)
     - Note: the 3 Bpmf IVS families (Bpmf Huninn, Bpmf Iansui, Bpmf Zihi Kai Std) are tagged
       skip=True (excluded from active Han-Lo builds per project direction).
  2. Pure POJ: all remaining non-zh-tw families.

Outputs:
  data/google-fonts.json         (updated with zhtw/type flags + Noto Sans TC ren=False)
  data/google-fonts-hanlo.json
  data/google-fonts-poj.json
  data/shortlist.json            (updated with Noto Sans TC + zhtw/type/skip flags)
  data/shortlist-hanlo.json
  data/shortlist-poj.json
  data/fork-list-hanlo.tsv
  data/fork-list-poj.tsv
"""
import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[1] / "data"

HANLO_ZHTW_DIRS = {
    "ofl/bpmfhuninn",
    "ofl/bpmfiansui",
    "ofl/bpmfzihikaistd",
    "ofl/cactusclassicalserif",
    "ofl/chirongoroundtc",
    "ofl/chironheihk",
    "ofl/chironsunghk",
    "ofl/chocolateclassicalsans",
    "ofl/huninn",
    "ofl/iansui",
    "ofl/lxgwmarkergothic",
    "ofl/lxgwwenkaimonotc",
    "ofl/lxgwwenkaitc",
    "ofl/notosanstc",
    "ofl/notoseriftc",
    "ofl/uoqmunthenkhung",
    "ofl/wdxllubrifonttc",
}

SKIP_BPMF_DIRS = {
    "ofl/bpmfhuninn",
    "ofl/bpmfiansui",
    "ofl/bpmfzihikaistd",
}

NOTO_SANS_TC_SHORTLIST = {
    "name": "Noto Sans TC",
    "dir": "ofl/notosanstc",
    "license": "OFL 1.1",
    "category": "Sans Serif",
    "designer": "Google",
    "repo": "https://github.com/notofonts/noto-cjk",
    "file": "NotoSansTC[wght].ttf",
    "variable": True,
    "axes": "wght",
    "latin": True,
    "missing_poj": ["030D", "0358", "207F"],
    "missing_tone": ["0302", "0306"],
    "mark": True,
    "glyphs": 20745,
    "status": "needs-work",
}


def write_compact_json(path: Path, rows: list):
    path.write_text(
        "[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n]\n",
        encoding="utf-8",
    )


def main():
    # 1. google-fonts.json
    gf = json.loads((DATA_DIR / "google-fonts.json").read_text(encoding="utf-8"))
    gf_hanlo, gf_poj = [], []
    for r in gf:
        d = r["dir"]
        if d == "ofl/notosanstc":
            # OFL.txt reserves 'Source' (Adobe Source Han Sans), not 'Noto Sans TC'
            r["ren"] = False
        is_zhtw = d in HANLO_ZHTW_DIRS
        r["zhtw"] = is_zhtw
        r["type"] = "hanlo" if is_zhtw else "poj"
        if d in SKIP_BPMF_DIRS:
            r["skip"] = True
        else:
            r.pop("skip", None)
        if is_zhtw:
            gf_hanlo.append(r)
        else:
            gf_poj.append(r)

    write_compact_json(DATA_DIR / "google-fonts.json", gf)
    write_compact_json(DATA_DIR / "google-fonts-hanlo.json", gf_hanlo)
    write_compact_json(DATA_DIR / "google-fonts-poj.json", gf_poj)

    # 2. shortlist.json
    sl = json.loads((DATA_DIR / "shortlist.json").read_text(encoding="utf-8"))
    existing_dirs = {x["dir"] for x in sl}
    if "ofl/notosanstc" not in existing_dirs:
        sl.append(dict(NOTO_SANS_TC_SHORTLIST))
        sl.sort(key=lambda x: x["name"].lower())

    sl_hanlo, sl_poj = [], []
    hanlo_names = set()
    bpmf_names = set()
    for x in sl:
        d = x["dir"]
        is_zhtw = d in HANLO_ZHTW_DIRS
        x["zhtw"] = is_zhtw
        x["type"] = "hanlo" if is_zhtw else "poj"
        if d in SKIP_BPMF_DIRS:
            x["skip"] = True
            bpmf_names.add(x["name"])
        else:
            x.pop("skip", None)
        if is_zhtw:
            sl_hanlo.append(x)
            hanlo_names.add(x["name"])
        else:
            sl_poj.append(x)

    (DATA_DIR / "shortlist.json").write_text(
        json.dumps(sl, ensure_ascii=False, indent=0) + "\n", encoding="utf-8"
    )
    (DATA_DIR / "shortlist-hanlo.json").write_text(
        json.dumps(sl_hanlo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (DATA_DIR / "shortlist-poj.json").write_text(
        json.dumps(sl_poj, ensure_ascii=False, indent=0) + "\n", encoding="utf-8"
    )

    # 3. fork-list.tsv -> fork-list-hanlo.tsv & fork-list-poj.tsv
    forks = [
        line.rstrip("\n").split("\t")
        for line in (DATA_DIR / "fork-list.tsv").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    hanlo_forks = []
    poj_forks = []
    for up, fork_name, fams_str in forks:
        fams = [f.strip() for f in fams_str.split(";") if f.strip()]
        if up.lower() == "notofonts/noto-cjk" and "Noto Sans TC" not in fams:
            fams.append("Noto Sans TC")
            fams.sort()
        h_fams = [f for f in fams if f in hanlo_names and f not in bpmf_names]
        p_fams = [f for f in fams if f not in hanlo_names]
        if h_fams:
            hanlo_forks.append((up, fork_name, "; ".join(h_fams)))
        if p_fams:
            poj_forks.append((up, fork_name, "; ".join(p_fams)))

    (DATA_DIR / "fork-list-hanlo.tsv").write_text(
        "".join(f"{u}\t{fn}\t{fs}\n" for u, fn, fs in hanlo_forks), encoding="utf-8"
    )
    (DATA_DIR / "fork-list-poj.tsv").write_text(
        "".join(f"{u}\t{fn}\t{fs}\n" for u, fn, fs in poj_forks), encoding="utf-8"
    )

    print(f"google-fonts: total={len(gf)} | hanlo={len(gf_hanlo)} (active={sum(1 for x in gf_hanlo if not x.get('skip'))}, skipped_bpmf={sum(1 for x in gf_hanlo if x.get('skip'))}) | poj={len(gf_poj)}")
    print(f"shortlist:    total={len(sl)} | hanlo={len(sl_hanlo)} (active={sum(1 for x in sl_hanlo if not x.get('skip'))}, needs-work={sum(1 for x in sl_hanlo if not x.get('skip') and x['status']=='needs-work')}, has-poj={sum(1 for x in sl_hanlo if not x.get('skip') and x['status']=='has-poj-chars')}) | poj={len(sl_poj)}")
    print(f"forks:        hanlo={len(hanlo_forks)} repos | poj={len(poj_forks)} repos")
    for u, fn, fs in hanlo_forks:
        print(f"  hanlo fork: {u} -> {fn} ({fs})")


if __name__ == "__main__":
    main()
