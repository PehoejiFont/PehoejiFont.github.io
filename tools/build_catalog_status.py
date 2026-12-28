#!/usr/bin/env python3
"""Work out which shortlisted families have a published fixed version, and fill in every count that depends on it.

data/shortlist.json keeps the survey result for the original Google Fonts files ("needs-work" there means the original lacks
POJ characters). A family counts as fixed when the original needs work, its name is not in data/reserved-names.json, and
  - its font is on a showcase card (static card, data/hanlo_results.json or data/batch10_results.json), or
  - a font with all three POJ characters is hosted in assets/fonts/poj/.
The family name is read from the font file. The script stops if a card, its font style, its sample text or its row in
data/batch*_results.json is named after another family than the font it holds ("Anton SC" for a file that holds Anton), so a
sibling family without a fixed version is never shown as fixed.

Writes data/fixed-fonts.json (family -> "showcase" or the hosted file), which catalog.html and zh-tw/catalog.html read for
their labels, and the numbers in elements marked data-n="..." on every page, the home page progress bar, docs.js and README.md.
Run it after adding or removing fonts. With --check it changes nothing and exits 1 if anything is out of date.

  python3 tools/build_catalog_status.py [--check]        (needs fonttools and brotli)
"""
import json, re, sys
from pathlib import Path
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
CHECK = "--check" in sys.argv[1:]
POJ = (0x0358, 0x030D, 0x207F)
# name inside the font file -> family name in Google Fonts
FAMILY_IN_CATALOG = {"Cambay Devanagari": "Cambay", "Ballet 72pt": "Ballet", "AR One Sans Retina": "AR One Sans", "CaramelPro": "Caramel",
                     "knsw_HachiMaruPop": "Hachi Maru Pop", "Hina-Mincho": "Hina Mincho", "站酷小薇体": "ZCOOL XiaoWei",
                     "WD-XL Lubrifont TC": "WDXL Lubrifont TC"}
NOT_IN_CATALOG = {"Agrave Pro SC"}  # hosted with Agrave Pro, not a Google Fonts family


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


def family(path):
    n = TTFont(path, lazy=True)["name"]
    name = n.getDebugName(16) or n.getDebugName(1)
    return FAMILY_IN_CATALOG.get(name, name)


def check_card_names():
    """Every card must carry the family name of the font file it shows and offers."""
    faces, wrong = {}, []
    for sheet in ("site.css", "showcase.css"):
        css = (ROOT / "assets" / sheet).read_text(encoding="utf-8")
        faces.update(re.findall(r"""font-family:\s*["']([^"']+) POJ["'];?[^}]*?url\(["']?([^"')]+\.woff2)""", css))
    want = [(f"data/batch10_results.json: {v['family']}", v["family"], ROOT / "assets" / faces[v["family"]]) for v in load("batch10_results.json")["verified"]]
    for i in range(2, 10):
        rows = load(f"batch{i}_results.json")
        for v in rows if isinstance(rows, list) else rows["verified"]:
            want.append((f"data/batch{i}_results.json: {v['family']}", v["family"], ROOT / "assets/fonts/poj" / v["ttf_name"]))
    for page in ("showcase.html", "zh-tw/showcase.html"):
        for card in re.split(r'(?=<div class="font-card)', (ROOT / page).read_text(encoding="utf-8"))[1:]:
            title = re.search(r'font-title">([^<]+)<', card)[1]
            shown = re.search(r"""class="font-preview"[^>]*font-family:\s*'([^']+) POJ'""", card)[1]
            if shown != title:
                wrong.append(f"{page}: card {title} is shown in {shown}")
            if title in faces:
                want.append((f"{page}: font style of {title}", title, ROOT / "assets" / faces[title]))
            for rel in set(re.findall(r'href="(?:\.\./)?(assets/fonts/[^"]+\.(?:woff2|ttf))"', card)):
                want.append((f"{page}: card {title}", title, ROOT / rel))
    names = {p: re.sub(r" (Thin|ExtraLight)$", "", family(p)) for p in {p for _, _, p in want}}
    wrong += [f"{where}, but {p.name} holds {names[p]}" for where, title, p in want if names[p] != title]
    if wrong:
        raise SystemExit("cards named after another family:\n" + "\n".join(wrong))


check_card_names()
shortlist = load("shortlist.json")
reserved = {f for x in load("reserved-names.json") for f in x["families"]}
missing = {x["name"]: x for x in shortlist if x["status"] == "needs-work"}

names = {x["name"] for x in shortlist}
showcase = (ROOT / "showcase.html").read_text(encoding="utf-8")
batch10 = load("batch10_results.json")["verified"]
hanlo = {v["family"] for v in load("hanlo_results.json")}
on_card = set(re.findall(r'href="(assets/fonts/poj/[^"]+\.ttf)"', showcase))
hosted, carded = {}, hanlo | {v["family"] for v in batch10}
for p in sorted((ROOT / "assets/fonts/poj").glob("*.ttf")):
    f = TTFont(p, lazy=True)
    name, rel = family(p), p.relative_to(ROOT).as_posix()
    if all(c in f.getBestCmap() for c in POJ) and name not in NOT_IN_CATALOG:
        hosted[name] = rel
        if rel in on_card:
            carded.add(name)
    elif rel in on_card:
        raise SystemExit(f"card with a font that lacks POJ characters: {rel}")
if reserved & (carded | set(hosted)):
    raise SystemExit(f"reserved-name fonts are published: {sorted(reserved & (carded | set(hosted)))}")
if (carded | set(hosted)) - names:
    raise SystemExit(f"fonts without a shortlist entry: {sorted((carded | set(hosted)) - names)}")
cards = len(re.findall(r'class="font-title">', showcase)) + len(batch10)
if cards != len(carded):
    raise SystemExit(f"{cards} cards, but {len(carded)} different families on them")

fixed = {n: "showcase" if n in carded else hosted[n] for n in sorted(missing) if n in carded or n in hosted}
by = lambda s: sum(x["status"] == s for x in shortlist)
N = {
    "shortlist": len(shortlist), "missing": len(missing), "fixed": len(fixed), "todo": len(missing) - len(fixed),
    "fixed-card": sum(v == "showcase" for v in fixed.values()), "fixed-file": sum(v != "showcase" for v in fixed.values()),
    "cards": cards, "cards-poj": cards - len(hanlo), "cards-ready": len(carded - set(missing)),
    "reserved": len(reserved & set(missing)), "skipped": sum(bool(x.get("skip")) for x in missing.values()),
    "ready": by("has-poj-chars"), "not-latin": by("not-latin"),
    "missing-hanlo": sum(x["zhtw"] and not x.get("skip") for x in missing.values()), "missing-poj": sum(not x["zhtw"] for x in missing.values()),
    "fixed-hanlo": sum(missing[n]["zhtw"] for n in fixed), "fixed-poj": sum(not missing[n]["zhtw"] for n in fixed),
    "no-poj-char": sum(len(x["missing_poj"]) == 3 for x in missing.values()), "no-tone": sum(bool(x["missing_tone"]) for x in missing.values()),
    "no-mark": sum(not x["mark"] for x in missing.values()),
}
F, M = f"{N['fixed']:,}", f"{N['missing']:,}"
stale = []


def write(path, text):
    old = path.read_text(encoding="utf-8") if path.exists() else None
    if old != text:
        stale.append(path.relative_to(ROOT).as_posix())
        if not CHECK:
            path.write_text(text, encoding="utf-8")


def swap(rel, pairs):
    s = (ROOT / rel).read_text(encoding="utf-8")
    for pattern, new in pairs:
        s, n = re.subn(pattern, new, s)
        if not n:
            raise SystemExit(f"{rel}: not found: {pattern}")
    write(ROOT / rel, s)


write(ROOT / "data/fixed-fonts.json", json.dumps(fixed, ensure_ascii=False, indent=0) + "\n")
bar = f'style="width:{100 * N["fixed"] / N["missing"]:.1f}%"'
swap("index.html", [(r'aria-label="[\d,]+ of [\d,]+ fonts fixed"><i style="width:[\d.]+%"', f'aria-label="{F} of {M} fonts fixed"><i {bar}')])
swap("zh-tw/index.html", [(r'aria-label="[\d,]+ 套中已修好 [\d,]+ 套"><i style="width:[\d.]+%"', f'aria-label="{M} 套中已修好 {F} 套"><i {bar}')])
swap("assets/docs.js", [(r"(progress|進度) \d+ \d+'", rf"\g<1> {N['fixed']} {N['missing']}'"), (r"[\d,]+(-family shortlist| 款候選)", rf"{N['shortlist']:,}\1"),
                        (r"(Browser \(|filter all )[\d,]+", rf"\g<1>{N['shortlist']:,}"), (r"(篩選全部 )[\d,]+", rf"\g<1>{N['shortlist']:,}")])
swap("README.md", [(r"(\| Fixed \| )[\d,]+", rf"\g<1>{F}"), (r"(\| Needs work \| )[\d,]+", rf"\g<1>{N['todo']:,}")])
for p in sorted([*ROOT.glob("*.html"), *(ROOT / "zh-tw").glob("*.html")]):
    s = p.read_text(encoding="utf-8")
    write(p, re.sub(r'(data-n="([\w-]+)"[^>]*>[^<\d]*)[\d,]+', lambda m: f"{m[1]}{N[m[2]]:,}", s))

print(json.dumps(N))
print(("out of date: " if CHECK else "changed: ") + (", ".join(stale) or "nothing"))
sys.exit(1 if CHECK and stale else 0)
