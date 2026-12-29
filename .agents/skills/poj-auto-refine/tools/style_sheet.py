#!/usr/bin/env python3
"""Style sheet: the font's own marks beside the marks the build added, per case, large enough to compare strokes.

  style_sheet.py BUILT --original ORIGINAL --out sheet.png [--style style.json] [--title NAME] [--no-notes]
  style_sheet.py --brief        print the brief for a reviewer who judges such sheets by eye

--no-notes leaves the checker's lines off the sheet: a reviewer who has not done the work should not see them.
"""
import argparse, json, subprocess, sys, unicodedata as ud
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, str(Path(__file__).resolve().parent))
import style_check as sc

OWN = {"lower": ["á", "à", "â", "ã", "ä", "å", "ė", "ā", "ă", "ǎ", "ő"], "upper": ["Á", "À", "Â", "Ã", "Ä", "Å", "Ė", "Ā", "Ă", "Ǎ", "Ő"]}
ADD = {"lower": ["a̍", "ā", "ă", "a̋", "ǎ", "å", "o͘", "ó͘", "o̤", "ṳ", "aⁿ"], "upper": ["A̍", "Ā", "Ă", "A̋", "Ǎ", "Å", "O͘", "Ó͘", "O̤", "Ṳ", "Aᴺ"]}
PAIRS = {"lower": [("á", "a̍"), ("à", "ā"), ("â", "ă"), ("ä", "o̤"), ("ė", "o͘"), ("ª", "aⁿ")],
         "upper": [("Á", "A̍"), ("À", "Ā"), ("Â", "Ă"), ("Ä", "O̤"), ("Ė", "O͘"), ("ª", "Aᴺ")]}
WORDS = "Pe̍h-ōe-jī  hăn-tó͘-luh  kóaⁿ-kín  o̍h--o͘h    PE̍H-ŌE-JĪ  HĂN-TÓ͘-LUH  SIAᴺ-IM  O̍H--O͘H"

BRIEF = """Style review by eye: added POJ marks against the font's own accents

You judge only what you see on the sheet. Do not measure the font and do not read the notes of whoever did the work.

The sheet, per case (lower, upper):
  OWN          accents the original designer drew (rendered with the ORIGINAL file): a-acute, grave, circumflex,
               tilde, diaeresis, ring, dot accent, macron, breve, caron, double acute. Short or empty when the
               original has few accents.
  ADDED        marks added for Pe̍h-ōe-jī (rendered with the built font): the upright bar of tone 8, macron, breve,
               double acute, the dot above right, two dots below, the raised n / N.
  own|added    pairs, the own accent first and the added mark second: acute|bar, grave|macron, circumflex|breve,
               diaeresis|dots below, dot accent|dot above right, ª|raised letter.
  in words     a line of text in both cases.

The question: do the ADDED marks look as if the same designer had drawn them, in the same case?
  - bar, macron, breve, double acute against the own accents of that case: stroke weight, taper or even width, ends
    (round, cut, pointed, brushed), lean, height against the acute, texture (rough, hollow, striped, several lines,
    pixels), and the size change between lowercase and capitals;
  - the bar reads as an upright line and differs from acute and grave; the breve is a bowl, not a v;
  - the dot above right against the own accent dots (dot accent, the dots of the diaeresis) of that case and
    against the dot of i: shape, size, hollow or solid;
  - the dots below against the own diaeresis of that case;
  - the raised letter against ª and against the full-size n or N: not bolder, not a hairline, the same
    construction as the letter (swash, serif, pixel, texture);
  - in words: no added mark stands out as a foreign body, collides, or sits far off its letter.
A plain upright bar is normal in a text face whose own macron and hyphen are plain strokes: do not report it.

Answer per face as JSON:
  {"face": "...", "verdict": "ok" | "issue",
   "items": [{"mark": "bar|macron|breve|double acute|dot|dots below|raised n|raised N",
              "case": "lower|upper|both", "severity": "clear|slight", "what": "one plain sentence"}]}
clear = a reader would notice at text size; slight = visible when you look for it. A slight finding from a small
sheet needs a second look at large size before anyone acts on it: about one in five does not hold up.
"""


def label_font(px):
    for cand in ("/System/Library/Fonts/Menlo.ttc", "/System/Library/Fonts/Helvetica.ttc", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"):
        if Path(cand).is_file():
            try: return ImageFont.truetype(cand, px)
            except Exception: pass
    return ImageFont.load_default()

def hbview(font, text, size, out, variations=None):
    cmd = ["hb-view", str(font), f"--font-size={size}", "--margin=14", "--background=ffffff", "--foreground=111618", "--text-file=/dev/stdin", "-o", str(out)]
    if variations: cmd.insert(2, "--variations=" + ",".join(f"{k}={v}" for k, v in variations.items()))
    subprocess.run(cmd, input=text, text=True, encoding="utf-8", check=True, timeout=60, capture_output=True)
    return Image.open(out).convert("RGB")

def rows_for(built_face, orig_face):
    """-> list of (which font, label, size, text). Own rows hold only what the original draws itself; added rows only
    what the original could not draw."""
    rows = []
    for case in ("lower", "upper"):
        own = [t for t in OWN[case] if orig_face is not None and sc.can_render(orig_face, t)]
        add = [t for t in ADD[case] if sc.can_render(built_face, t) and not (orig_face is not None and sc.can_render(orig_face, t))]
        if own: rows.append(("orig", f"OWN {case}", 104, "  ".join(own)))
        if add: rows.append(("built", f"ADDED {case}", 104, "  ".join(add)))
        pair = []
        for o, a in PAIRS[case]:
            if sc.can_render(built_face, o) and sc.can_render(built_face, a) and not (orig_face is not None and sc.can_render(orig_face, a)):
                pair.append(o + a)
        if pair: rows.append(("built", f"own|added {case}", 104, "   ".join(pair)))
    rows.append(("built", "in words", 52, WORDS))
    return rows

def make_sheet(built, original, out, style=None, title=None, variations=None):
    if variations is None and original: variations = sc.auto_variations(built, original)   # static build of a variable original
    bf = sc.Face(built); of = sc.Face(original, variations) if original else None
    rows = rows_for(bf, of)
    lf, sf = label_font(15), label_font(13)
    ims = []
    with TemporaryDirectory() as tmp:
        for i, (which, label, size, text) in enumerate(rows):
            try:
                im = hbview(built if which == "built" else original, ud.normalize("NFC", text), size, Path(tmp) / f"r{i}.png", variations if which == "orig" else None)
            except Exception as e:
                im = Image.new("RGB", (400, 40), (255, 235, 235))
            ims.append((which, label, im))
    notes = []
    if style:
        for code, case, detail in style.get("style_mismatches", []): notes.append(("MISMATCH " + code + ": " + detail, (176, 32, 32)))
        for code, case, detail in style.get("style_advisory", []): notes.append(("advisory " + code + ": " + detail, (150, 100, 20)))
        if not notes: notes.append(("style check: no mismatch measured", (40, 110, 60)))
    lw = 170
    W = max(1100, lw + max(im.width for _, _, im in ims) + 16)
    H = 34 + sum(im.height + 6 for _, _, im in ims) + 20 * len(notes) + 12
    cv = Image.new("RGB", (W, H), (255, 255, 255)); d = ImageDraw.Draw(cv)
    d.rectangle([0, 0, W, 30], fill=(30, 40, 38)); d.text((10, 7), title or Path(built).stem, fill=(255, 255, 255), font=lf)
    y = 34
    for which, label, im in ims:
        bg = (238, 244, 255) if which == "orig" else (246, 248, 247)
        d.rectangle([0, y, lw - 2, y + im.height + 5], fill=bg)
        d.text((8, y + im.height // 2 - 8), label, fill=(40, 60, 110) if which == "orig" else (60, 80, 72), font=lf)
        cv.paste(im, (lw + 4, y + 3)); y += im.height + 6
        d.line([0, y - 1, W, y - 1], fill=(226, 230, 228))
    for txt, col in notes:
        d.text((10, y + 3), txt[:190], fill=col, font=sf); y += 20
    Path(out).parent.mkdir(parents=True, exist_ok=True); cv.save(out)
    return cv.size

if __name__ == "__main__":
    if "--brief" in sys.argv[1:]:
        print(BRIEF); sys.exit(0)
    ap = argparse.ArgumentParser(); ap.add_argument("font"); ap.add_argument("--original"); ap.add_argument("--out", required=True); ap.add_argument("--style"); ap.add_argument("--title")
    ap.add_argument("--no-notes", action="store_true", help="leave the checker's mismatch and advisory lines off the sheet")
    a = ap.parse_args()
    st = None if a.no_notes else (json.loads(Path(a.style).read_text()) if a.style else (sc.style_audit(a.font, a.original) if a.original else None))
    print(make_sheet(a.font, a.original, a.out, st, a.title))
