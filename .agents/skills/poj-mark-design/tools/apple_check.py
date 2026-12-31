#!/usr/bin/env python3
"""The same text in Apple's engine (CoreText: Safari, Pages, Notes, iPhone) and in HarfBuzz (Chrome, Firefox, Android, LibreOffice).

    python3 apple_check.py FONT [--json]                 macOS only; import check() for the result

Both engines read the same tables, but not in the same way, and tests with HarfBuzz alone do not see it:
  - Apple places a mark at the moment its lookup is reached; HarfBuzz ties all marks to their letters at the end.  A kerning or single adjustment
    that comes after the mark lookups, and is reached through a context rule, moves the letter away under its mark.  Cure: mark and mkmk lookups last in the list (mark_order.py).
  - Apple does not apply a pair that is listed glyph by glyph (PairPos format 1) when the number of its second glyph is 32768 or more (large CJK
    fonts); class pairs (format 2) work.  Cure: bigkern.py.
  - A mark without a rule is guessed onto its letter by browsers; Apple leaves it beside the letter.  Cure: ready-made letters (premade.py) or anchors.

TEXT      every cluster that is written (mark_place.clusters() without those of unwritten(), no tone 6), alone, after T, K and n, before h, n, a, the hyphen and
          the raised n, and the words of data/poj-specimens.json.  Features: the default ones.
RESULT    {"checked": True, "marks": [[text, glyph, em sideways, em in height]], "white": [[text, em]], "glyphs": [text], "fallback": [text], "worst": em}
          marks     the mark stands more than SEEN from its place in HarfBuzz, measured from its letter
          white     the glyphs of a word stand more than SEEN nearer or further from each other
          glyphs    other glyphs were chosen, and the picture is not the same
          fallback  Apple took a glyph from another font
          "worst" >= HARD, or anything in "glyphs" / "fallback", is a fault that a reader sees.
Elsewhere than on macOS, or without the Swift compiler (xcode-select --install), the result is {"checked": False, "why": ...}: nothing is said about Apple then.
The Swift program below is compiled once into the temporary folder of the user.  The font is read from its file; it is not installed.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata as ud
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
SEEN, HARD = 0.015, 0.05  # em

SWIFT = r"""
// font.ttf, strings.json -> stdout: [[[glyph, cluster, x, y, advance] ...], another font was used] per string, font units
import Foundation
import CoreText
let a = CommandLine.arguments
let S = try! JSONSerialization.jsonObject(with: Data(contentsOf: URL(fileURLWithPath: a[2]))) as! [String]
guard let d = try? Data(contentsOf: URL(fileURLWithPath: a[1])), let desc = CTFontManagerCreateFontDescriptorFromData(d as CFData) else {
  FileHandle.standardError.write("Apple cannot load this font\n".data(using: .utf8)!); exit(3)
}
let probe = CTFontCreateWithFontDescriptor(desc, 12, nil), upm = CGFloat(CTFontGetUnitsPerEm(probe))
let f = CTFontCreateWithFontDescriptor(desc, upm, nil), ps = CTFontCopyPostScriptName(f) as String
var R: [[Any]] = []
for s in S { autoreleasepool {
  let line = CTLineCreateWithAttributedString(NSAttributedString(string: s, attributes: [NSAttributedString.Key(kCTFontAttributeName as String): f]))
  var G: [[Double]] = []; var other = false
  for r in CTLineGetGlyphRuns(line) as! [CTRun] {
    let n = CTRunGetGlyphCount(r), all = CFRange(location: 0, length: 0)
    let rf = (CTRunGetAttributes(r) as NSDictionary)[kCTFontAttributeName as String] as! CTFont
    if (CTFontCopyPostScriptName(rf) as String) != ps { other = true }
    var g = [CGGlyph](repeating: 0, count: n), q = [CGPoint](repeating: .zero, count: n), w = [CGSize](repeating: .zero, count: n), c = [CFIndex](repeating: 0, count: n)
    CTRunGetGlyphs(r, all, &g); CTRunGetPositions(r, all, &q); CTRunGetAdvances(r, all, &w); CTRunGetStringIndices(r, all, &c)
    for i in 0..<n { G.append([Double(g[i]), Double(c[i]), Double((q[i].x * 100).rounded() / 100), Double((q[i].y * 100).rounded() / 100), Double((w[i].width * 100).rounded() / 100)]) }
  }
  R.append([G, other]) } }
FileHandle.standardOutput.write(try! JSONSerialization.data(withJSONObject: R))
"""


def tool():
    """(path of the compiled program, None) or (None, why not)"""
    if sys.platform != "darwin":
        return None, "Apple's text engine runs on macOS only"
    folder = Path(tempfile.gettempdir()) / f"poj-apple-check-{os.getuid()}"
    exe = folder / hashlib.sha256(SWIFT.encode()).hexdigest()[:16]
    if exe.is_file():
        return exe, None
    if not shutil.which("swiftc") or subprocess.run(["xcrun", "--find", "swiftc"], capture_output=True).returncode:
        return None, "the Swift compiler is not installed (xcode-select --install)"
    folder.mkdir(mode=0o700, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:  # compiled apart and moved in one step: several checks may start at once
        src = Path(tmp) / "ct.swift"
        src.write_text(SWIFT, encoding="utf-8")
        run = subprocess.run(["swiftc", "-O", str(src), "-o", str(Path(tmp) / "ct")], capture_output=True, text=True, timeout=300)
        if run.returncode:
            return None, "the Swift program could not be compiled: " + run.stderr.strip()[-300:]
        os.replace(Path(tmp) / "ct", exe)
    return exe, None


def strings():
    from mark_place import CARON, DOT, LOW, clusters, unwritten
    out = []
    for c in ["o" + DOT, "O" + DOT] + [c for c in clusters() if not unwritten(c) and CARON not in c]:
        up = c[0].isupper()
        s = ud.normalize("NFC", c)
        out += [s, c]
        around = ["T" + s, ("K" if up else "k") + s, ("N" if up else "n") + s, s + ("H" if up else "h"), s + ("N" if up else "n"), s + ("A" if up else "a"),
                  s + "-", s + "!", s + ("\u1d3a" if up else "\u207f"), s + ("\u1d3a-" if up else "\u207f-")]
        out += [x for x in around if not unwritten(x)]
    p = Path(__file__).resolve().parent.parent / "data/poj-specimens.json"
    if p.is_file():
        words = []

        def walk(v):
            if isinstance(v, dict):
                for k, x in v.items():
                    if k in ("text", "strings", "rows", "sections", "matrix", "samples", "plates", "extra_rows") or isinstance(x, dict):
                        walk(x)
            elif isinstance(v, list):
                for x in v:
                    walk(x)
            elif isinstance(v, str):
                words.extend(re.findall(r"[^\s|]+", v))
        walk(json.loads(p.read_text(encoding="utf-8"))["plates"])
        out += [w for w in words if any(ud.combining(c) or c in "\u207f\u1d3a" for c in ud.normalize("NFD", w)) and CARON not in ud.normalize("NFD", w) and not unwritten(w)]
    return list(dict.fromkeys(out))


def check(path):
    exe, why = tool()
    if not exe:
        return {"checked": False, "why": why}
    import io
    import uharfbuzz as hb
    from fontTools.ttLib import TTFont
    data = Path(path).read_bytes()
    F, ft = hb.Font(hb.Face(data)), TTFont(io.BytesIO(data), lazy=True)
    u, order, cmap = F.face.upem, ft.getGlyphOrder(), ft.getBestCmap() or {}
    classes = ft["GDEF"].table.GlyphClassDef.classDefs if "GDEF" in ft and ft["GDEF"].table.GlyphClassDef else {}
    S = [s for s in strings() if all(ord(c) in cmap for c in ud.normalize("NFC", s))]  # what is missing is named by context_sweep.py
    with tempfile.TemporaryDirectory() as tmp:
        q = Path(tmp) / "s.json"
        q.write_text(json.dumps(S), encoding="utf-8")
        run = subprocess.run([str(exe), str(Path(path).resolve()), str(q)], capture_output=True, timeout=300)
    if run.returncode:
        return {"checked": False, "why": run.stderr.decode(errors="replace").strip()[-300:] or f"the Swift program ended with {run.returncode}"}
    marks, white, glyphs, fallback = [], [], [], []
    boxes = {}

    def picture(G):
        r = []
        for g in G:
            if g[0] not in boxes:
                boxes[g[0]] = F.get_glyph_extents(int(g[0]))
            e = boxes[g[0]]
            if e and e.width:
                r.append((round((g[2] + e.x_bearing) / u, 2), round((g[3] + e.y_bearing) / u, 2), round(e.width / u, 2), round(e.height / u, 2)))
        return sorted(r)

    same = lambda a, b: len(a) == len(b) and all(abs(x - y) <= 0.0151 for p, q in zip(a, b) for x, y in zip(p, q))
    for s, (c, other) in zip(S, json.loads(run.stdout)):
        if other:
            fallback.append(s)
            continue
        B = hb.Buffer()
        B.add_str(s)
        B.guess_segment_properties()
        hb.shape(F, B)
        x, h = 0, []
        for i, p in zip(B.glyph_infos, B.glyph_positions):
            h.append((i.codepoint, i.cluster, x + p.x_offset, p.y_offset, p.x_advance))
            x += p.x_advance
        c = [g for g in c if g[0] != 65535]
        if [g[0] for g in h] != [int(g[0]) for g in c]:
            if not same(picture(h), picture(c)):
                glyphs.append(s)
            continue
        mark = lambda g: classes.get(order[g[0]]) == 3 or (order[g[0]] not in classes and g[4] == 0)
        base, last, moved = None, None, 0.0
        for g, d in zip(h, c):
            if not mark(g):
                if last:
                    dx = ((d[2] - last[1][2]) - (g[2] - last[0][2])) / u
                    moved = max(moved, dx, key=abs)
                base = last = (g, d)
            elif base and picture([g]):
                dx, dy = ((d[k] - base[1][k]) / u - (g[k] - base[0][k]) / u for k in (2, 3))
                if max(abs(dx), abs(dy)) > SEEN:
                    marks.append([s, order[g[0]], round(dx, 3), round(dy, 3)])
        if abs(moved) > SEEN:
            white.append([s, round(moved, 3)])
    worst = max([max(abs(m[2]), abs(m[3])) for m in marks] + [abs(w[1]) for w in white] + [0.0])
    return {"checked": True, "strings": len(S), "marks": marks, "white": white, "glyphs": glyphs, "fallback": fallback, "worst": worst}


def main():
    ap = argparse.ArgumentParser(description="Apple's text engine against HarfBuzz: marks, white and glyphs that differ. The module docstring explains it.")
    ap.add_argument("font", nargs="+")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    for p in a.font:
        r = check(p)
        if a.json:
            print(json.dumps({"font": p, **r}, ensure_ascii=False))
        elif not r["checked"]:
            print(f"{Path(p).name}: not checked: {r['why']}")
        else:
            print(f"{Path(p).name}: {r['strings']} strings, " + ", ".join(f"{k} {len(r[k])}" for k in ("marks", "white", "glyphs", "fallback")) + f", worst {r['worst']:.3f} em")
            for k in ("marks", "white", "glyphs", "fallback"):
                if r[k]:
                    print(f"  {k}: " + "; ".join(" ".join(map(str, x)) if isinstance(x, list) else x for x in r[k][:10]) + (" ..." if len(r[k]) > 10 else ""))


if __name__ == "__main__":
    main()
