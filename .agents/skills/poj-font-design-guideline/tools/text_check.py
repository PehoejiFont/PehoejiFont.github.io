#!/usr/bin/env python3
"""What only shows in running text: the hyphen after the raised n, dots set by an anchor, marks on the forms a letter takes inside a word, the shape
and side of the dot of o͘, the size and weight of the raised letters, tone 6.

    python3 text_check.py FONT [--original DESIGNER_FONT] [--json]          import check() for the result

hyphen_under    [text, white in em]: the hyphen starts before the raised letter ends (under it); from UNDER on a fault, less is to judge by eye.  Fonts whose plain letters
                run into the hyphen in the same way are not listed.  Letters a i u e h m n o and o͘ with its tones, small and capital.
dot_anchored    [text, white in em, aim]: the dot of o͘ is a glyph of its own set by an anchor and stands more than ANCHOR_OVER over the aim from its letter
                (dot_near.py measures only glyphs that draw the dot).
dot_shape       [what, fill of the dot, fill of the font's dots]: fill = area / box.  The font's own dots (full stop, i, ü) agree with each other, the dot of o͘ does not
                (round among square ones, a wedge among round ones).
dot_middle      [text, share]: the dot stands over the middle of the letter, not at its right: how far right of the macron of ō, as a share of the width of o; under SIDE.
raised_n_size   [letter, "size" | "thin", share]: a raised n of (nearly) full height, or ᴺ whose strokes are much thinner than those of ⁿ although N is not thinner than n.
word_marks      [text, "place" | "tittle" | "missing glyph", em sideways, em in height]: inside a word the mark stands elsewhere on its letter than the font's own acute, grave,
                circumflex and macron do there, although it is right on the letter alone (fi joined before the mark, a second form of a letter without an anchor).
                Words: the syllables of data/poj-specimens.json, and fi with every mark.
tone6_beside    [text, em]: the caron stands beside its letter: its middle is more than BESIDE from the circumflex, the acute AND the macron of the same letter.
                Mostly the letter has no anchor for the caron (M̌).  A fault, whether tone 6 is wanted or not: a font that shows it must show it on the letter.
tone6_touch     [text, pieces, pieces with the circumflex]: the caron runs into its letter: the drawn ink has fewer separate shapes than the letter with its circumflex, and
                no more than the plain letter.  To judge by eye: in pixel, chart and very heavy designs the marks touch by design.
tone6_faults    [text, what, em, em]: caron at another height or place than the circumflex, dot of ǒ͘ elsewhere than in ô͘, dot of i left, another letter than with the other tones.
tone6_missing   letters with tone 6 that the font cannot show.  Tone 6 is optional: tone6_touch, tone6_faults, tone6_missing, tone6_raised_n and
                tone6_optional are advisory.
tone6_raised_n  [text, white in em, white with the circumflex (0.03: that or more)]: the caron comes closer than NEAR_N to the raised n after it, and the circumflex does not.
tone6_optional  [feature, text]: ǒ͘ in an optional form of the letter (small capitals, final and other alternates): the dot has no place there, although ô͘ has one.
line_breaks     [text, em]: a gap in the printed writing lines of a school hand, which the plain letters n o do not show (extra space given by kerning cuts the lines).
tone6_designers ready-made letters of the designer's file (--original), same drawing, that would be in one of the lists above.  Never redrawn, listed apart.
Without --original the designer's own drawings cannot be told from added ones; ready-made ň and Ň are then listed under tone6_designers, since most fonts bring them.
What the designer's file does in the same way is not listed under hyphen_under and raised_n_size.
"""
import argparse
import json
import math
import re
import sys
import unicodedata as ud
from functools import lru_cache
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mark_place as M  # noqa: E402
from context_sweep import _row_spans  # noqa: E402

ANCHOR_OVER, SIDE, SHAPE, OWN = 0.02, 0.15, 0.07, 0.10
UNDER = -0.04                           # em
FULL, THIN = 0.80, 0.78                 # share of the height of n / of the stroke of ⁿ
WORD_X, WORD_Y = 0.10, 0.16             # em: inside a word against the letter alone
ASIDE6, HIGH6, DOT6, BESIDE = 0.08, 0.09, 0.10, 0.12  # em: tone 6
CAR, DOT, LOW = "\u030c", "\u0358", "\u0324"
NEAR_N, LINE = 0.015, 0.01              # em
REFS = "\u0301\u0300\u0302\u0304"
JOIN = ("cnct", "guide", "entr")        # joining strokes and writing lines of school hands
nfc = lambda s: ud.normalize("NFC", s)
nfd = lambda s: ud.normalize("NFD", s)


class Text:
    def __init__(self, data):
        self.S = M.Shaper(data)
        self.u = self.S.upm
        self.order = self.S.tt.getGlyphOrder()
        self.cm = self.S.tt.getBestCmap() or {}

    def shape(self, s):
        """[(glyph id, x, y, cluster)] of the glyphs that draw ink, without joining strokes; None with a missing glyph"""
        import uharfbuzz as hb
        b = hb.Buffer()
        b.add_str(s)
        b.guess_segment_properties()
        b.cluster_level = hb.BufferClusterLevel.CHARACTERS  # a contextual rule must not melt two letters into one cluster
        hb.shape(self.S.font, b)
        x, r = 0, []
        for i, p in zip(b.glyph_infos, b.glyph_positions):
            if i.codepoint == 0:
                return None
            if self.S.contours(i.codepoint) and not self.order[i.codepoint].startswith(JOIN):
                r.append((i.codepoint, x + p.x_offset, p.y_offset, i.cluster))
            x += p.x_advance
        return r

    def ink(self, g):
        return [[(x + g[1], y + g[2]) for x, y in c] for c in self.S.contours(g[0])]

    def cs(self, s):
        r = self.shape(s)
        return None if r is None else [c for g in r for c in self.ink(g)]

    def box(self, s):
        c = self.cs(s)
        return M.box(c) if c else None


def area(c):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(c, c[1:] + c[:1]))) / 2


def fill(c):
    b = M.box([c])
    return area(c) / max((b[2] - b[0]) * (b[3] - b[1]), 1)


# ---- the hyphen after the raised letter
AFTER_N = ["a", "á", "i", "î", "u", "e", "h", "m", "n", "o", "o͘", "ó͘", "ò͘", "ô͘", "ō͘", "o̍͘", "o̤", "ṳ"]


def hyphens(T):
    out = {}
    if 0x2D not in T.cm:
        return out
    for n, up in (("ⁿ", False), ("ᴺ", True)):
        if ord(n) not in T.cm:
            continue
        for t in AFTER_N:
            s = nfc(t.upper() if up else t) + n + "-"
            g = T.shape(s)
            if not g or len(g) < 2:
                continue
            a, b = M.box(T.ink(g[-2])), M.box(T.ink(g[-1]))
            out[s] = round((b[0] - a[2]) / T.u, 3)
    return out


# ---- the dot of o͘
def anchored(T, path):
    """white between letter and dot where the dot is a glyph of its own"""
    import dot_near as N
    out = []
    u = T.u
    dot = T.cm.get(0x358)
    if dot is None:
        return out
    d = None
    for V, case in (("o", "lower"), ("O", "upper")):
        plain = T.shape(V)
        if not plain:
            continue
        for t in ("", "\u0301", "\u0300", "\u0302", "\u0304", "\u030d", "\u0306"):
            for post in ("", "h" if V == "o" else "H"):
                if post and t not in ("", "\u030d"):
                    continue
                g = T.shape(nfc(V + t) + DOT + post)
                g0 = T.shape(nfc(V + t) + post)
                if not g or not g0 or len(g) <= len(g0):
                    continue
                k = [x for x in g if x[3] < len(nfc(V + t)) + 1]
                if len(k) < 2:
                    continue
                D = T.ink(k[-1])
                L = T.ink(k[0])  # with its tone where that is drawn in: the tone stands above the letter
                L = [c for c in L if M.box([c])[1] < M.box(T.ink(plain[0]))[1] + 0.4 * (M.box(T.ink(plain[0]))[3] - M.box(T.ink(plain[0]))[1])] or L
                if d is None:
                    d = N.Dot(path.read_bytes())
                try:
                    aim = d.aim(case) / u
                except Exception:
                    aim = N.AIM if V == "o" else N.AIM_UP
                br = N.body_right(L, N.TAIL_MIN * u)
                w = min(N.dist(D, N.clip_x(L, br + 0.012 * u, True), max(1, u * 0.004)), N.dist(D, L, max(1, u * 0.004)))  # body, or a joining stroke under the dot
                out.append([nfc(V + t) + DOT + post, round(w[0] / u, 3), round(aim, 3)])
    return out


def dot_of(T, b, post="", pre=""):
    """(outline of the dot, outline of the letter) in the plain o͘"""
    A, B = T.cs(pre + b + DOT + post), T.cs(pre + b + post)
    if not A or not B:
        return None
    L = max(T.cs(b) or [[]], key=area)
    if not L:
        return None
    lb = M.box([L])
    near = lambda c, d: sum(abs(x - y) for x, y in zip(M.box([c]), M.box([d]))) < 0.01 * T.u
    new = [c for c in A if not any(near(c, d) for d in B) and area(c) < 0.4 * area(L) and M.box([c])[1] > lb[1] + 0.35 * (lb[3] - lb[1])]
    return (max(new, key=lambda c: M.box([c])[2]), L, len(new)) if new else None


def dot_shape(T):
    out = []
    refs = []
    for t, n, pick in ((".", 1, lambda C: C[0]), ("i", 2, lambda C: max(C, key=lambda c: M.box([c])[1])), ("ü", 3, lambda C: sorted(C, key=lambda c: M.box([c])[1])[-1])):
        C = T.cs(t)
        if C and len(C) == n:
            refs.append(fill(pick(C)))
    if len(refs) < 2 or max(refs) - min(refs) > OWN:
        return out
    for b in "oO":
        d = dot_of(T, b)
        if d and d[2] == 1 and min(abs(fill(d[0]) - r) for r in refs) > SHAPE:
            out.append([b + DOT, round(fill(d[0]), 2), round(median(refs), 2)])
    return out


def dot_middle(T):
    out = []
    for b in "oO":
        for pre, post in (("", ""), ("h", "h") if b == "o" else ("H", "H")):
            d = dot_of(T, b, post, pre)
            A, B = T.cs(pre + nfc(b + "\u0304") + post), T.cs(pre + b + post)
            if not d or d[2] != 1 or not A or not B:
                continue
            lb = M.box([d[1]])
            near = lambda c, e: sum(abs(x - y) for x, y in zip(M.box([c]), M.box([e]))) < 0.01 * T.u
            mac = [c for c in A if not any(near(c, e) for e in B) and M.box([c])[1] > lb[1] + 0.35 * (lb[3] - lb[1]) and area(c) < 0.4 * area(d[1])]
            if len(mac) != 1:
                continue
            share = (M.midx(M.box([d[0]])) - M.midx(M.box(mac))) / max(lb[2] - lb[0], 1)
            if share < SIDE:
                out.append([pre + b + DOT + post, round(share, 2)])
    return out


# ---- the raised letters
def stem(C):
    """width of the first upright, measured at several heights"""
    if not C:
        return None
    b = M.box(C)
    R = []
    for i in range(9):
        y = b[1] + (0.40 + 0.0275 * i) * (b[3] - b[1]) + 0.013
        X = []
        for c in C:
            for (x0, y0), (x1, y1) in zip(c, c[1:] + c[:1]):
                if (y0 > y) != (y1 > y):
                    X.append((x0 + (y - y0) * (x1 - x0) / (y1 - y0), 1 if y1 > y0 else -1))
        X.sort()
        w = 0
        for x, s in X:
            if w == 0:
                a = x
            w += s
            if w == 0:
                R.append(x - a)
                break
    return median(R) if R else None


def pen(C):
    """middle width of all strokes: twice the area over the length of the outline"""
    return 2 * sum(map(area, C)) / max(sum(math.dist(a, b) for c in C for a, b in zip(c, c[1:] + c[:1])), 1)


def raised(T):
    out = []
    H = {}
    for ch, l in (("ⁿ", "n"), ("ᴺ", "N")):
        if ord(ch) not in T.cm or ord(l) not in T.cm:
            return out
        a, b = T.cs(ch), T.cs(l)
        if not a or not b:
            return out
        A, B = M.box(a), M.box(b)
        H[ch] = (A[3] - A[1]) / max(B[3] - B[1], 1), stem(a), stem(b), pen(a), pen(b)
        if H[ch][0] >= FULL:
            out.append([ch, "size", round(H[ch][0], 2)])
    (_, s, n, ps, pn), (_, S, N, pS, pN) = H["ⁿ"], H["ᴺ"]
    if s and S and n and N and S / s < THIN * min(1, N / n) and pS / ps < THIN * pN / pn:  # the uprights and the strokes as a whole
        out.append(["ᴺ", "thin", round(S / s, 2)])
    return out


# ---- marks inside words
@lru_cache(1)
def skeletons():
    """(before, letter, after) of the syllables of the specimen words, without their tone; small letters"""
    p = Path(__file__).resolve().parent.parent / "data/poj-specimens.json"
    out = {("f", "i", ""), ("f", "i", "t"), ("f", "i", "h"), ("s", "i", ""), ("k", "i", "t")}
    text = nfd(json.dumps(json.loads(p.read_text(encoding="utf-8")), ensure_ascii=False)) if p.is_file() else ""
    for w in re.split("[^A-Za-z\u0300-\u036f]+", text):
        m = re.fullmatch("([A-Za-z]{0,4})([aeioumn])([" + M.TONES + "])([aeioumnghptk]{0,3})", w)
        if m and len(w) < 8:
            out.add((m[1].lower(), m[2].lower(), m[4].lower()))
    return sorted(out)


def _marks(T, pre, l, t, post):
    """(middle of the marks from the right side of the letter, foot of the marks above the letter, number of outlines) in em"""
    g = T.shape(nfc(pre + l + t + post))
    if g is None:
        return "missing glyph"
    if post and not any(x[3] == len(pre) + len(nfc(l + t)) for x in g):
        return None  # joined with the letter after it (AI in one glyph): the right side is not that of the letter
    low = l.islower()
    top = T.box("\u0131" if l == "i" and 0x131 in T.cm else l)
    if not top:
        return None
    line = top[3] - 0.12 * T.u if low else top[3] - 0.08 * T.u
    c0 = max((x[3] for x in g if x[3] <= len(pre)), default=0)
    C = [c for x in g if x[3] == c0 or (x[3] > c0 and x[3] < len(pre) + len(nfc(l + t))) for c in T.ink(x)]
    up = [c for c in C if M.box([c])[1] > line]
    body = [c for c in C if M.box([c])[1] <= line]
    if not up or not body:
        return None
    U, B = M.box(up), M.box(body)
    return (M.midx(U) - B[2]) / T.u, (U[1] - top[3]) / T.u, len(up), (M.midx(U) - B[0]) / T.u


def words(T):
    out, seen = [], {}
    if 0x30D not in T.cm:
        return out

    def ref(pre, l, post):
        R = [r for t in REFS for r in [_marks(T, pre, l, t, post)] if isinstance(r, tuple)]
        return tuple(median(r[i] for r in R) for i in range(4)) if len(R) > 2 else None

    for up in (False, True):
        for pre, l, post in skeletons():
            if up:
                pre, l, post = pre.upper(), l.upper(), post.upper()
            if (l,) not in seen:
                seen[l,] = ref("", l, ""), {t: _marks(T, "", l, t, "") for t in M.TONES if t != CAR}
            r0, alone = seen[l,]
            r = ref(pre, l, post)
            if r is None or r0 is None:
                continue
            for t in ("\u030d",) if post[-1:] in tuple("ptkhPTKH") else tuple(x for x in M.TONES if x != CAR):
                a, m = alone.get(t), _marks(T, pre, l, t, post)
                text = nfc(pre + l + t + post)
                if m == "missing glyph":
                    if a != m:
                        out.append([text, m, 0, 0])
                    continue
                if not isinstance(a, tuple) or not isinstance(m, tuple):
                    continue
                # against the right and against the left side of the letter: a form with a longer exit stroke moves only one of them
                dx = min(((m[k] - r[k]) - (a[k] - r0[k]) for k in (0, 3)), key=abs)
                dy = (m[1] - r[1]) - (a[1] - r0[1])
                if m[2] > a[2] and l == "i":
                    out.append([text, "tittle", round(dx, 3), round(dy, 3)])
                elif abs(dx) > WORD_X or abs(dy) > WORD_Y:
                    out.append([text, "place", round(dx, 3), round(dy, 3)])
    return out


# ---- tone 6
def tone6(T):
    """({text: reason ...} as a list, letters that cannot be shown)"""
    bad, missing, off = [], [], []
    u = T.u
    ctr = lambda b: ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
    for l in "aeioumnAEIOUMN":
        t = nfc(l + CAR)
        a = T.cs(t)
        if a is None:
            missing.append(t)
            continue
        ref, base = T.cs(nfc(l + "\u0302")), T.cs("\u0131" if l == "i" and 0x131 in T.cm else l)
        if not (a and ref and base):
            continue
        bt = M.box(base)[3]
        up = lambda q: [c for c in q if M.box([c])[1] > bt - 0.12 * u]
        m, n = up(a), up(ref)
        if l == "i" and len(a) > len(base) + 1 and len(a) > len(ref) and pieces(T, t) > max(pieces(T, nfc(l + "\u0302")), pieces(T, "\u0131" if 0x131 in T.cm else l) + 1):
            bad.append([t, "dot of i left", 0, 0])
            continue
        if l not in "iI" and not m and n:
            bad.append([t, "caron in or beside the letter", 0, round((M.box(a)[3] - M.box(ref)[3]) / u, 3)])
            continue
        if not m or not n:
            continue
        A, B, R = [c for c in a if c not in m], M.box(base), None
        if A:
            R = M.box(A)
            if l not in "iI" and l.islower() and R[3] - R[1] > 1.25 * (B[3] - B[1]) and M.box(ref)[3] - M.box(ref)[1] < 1.25 * (M.box(a)[3] - M.box(a)[1]) and T.box(l.upper()) and abs((R[2] - R[0]) - (T.box(l.upper())[2] - T.box(l.upper())[0])) < 0.02 * u:
                bad.append([t, "capital instead of the small letter", 0, 0])
                continue
        p, q = M.box(m), M.box(n)
        dx, dy = (ctr(p)[0] - ctr(q)[0]) / u, (p[1] - q[1]) / u
        off.append((l.isupper(), t, dx, dy))
    for case in (False, True):  # carons that all stand a little higher (raised clear of their letters as a group) are right
        row = [o for o in off if o[0] == case]
        lift = median([o[3] for o in row]) if len(row) > 4 else 0
        lift = lift if 0 < lift < 0.15 else 0
        for _, t, dx, dy in row:
            if abs(dx) > ASIDE6 or abs(dy - lift) > HIGH6:
                bad.append([t, "aside" if abs(dx) > ASIDE6 else "height", round(dx, 3), round(dy, 3)])
    for l in "oO":
        if ord(l) in T.cm and 0x358 in T.cm and nfc(l + CAR) not in missing:
            a, b = T.cs(nfc(l + CAR) + DOT), T.cs(nfc(l + "\u0302") + DOT)
            if a and b:
                p, q = (max((M.box([c]) for c in x), key=lambda z: ctr(z)[0]) for x in (a, b))
                dx, dy = (ctr(p)[0] - ctr(q)[0]) / u, (ctr(p)[1] - ctr(q)[1]) / u
                if abs(dx) > DOT6 or abs(dy) > DOT6:
                    bad.append([nfc(l + CAR) + DOT, "dot elsewhere than in " + nfc(l + "\u0302") + DOT, round(dx, 3), round(dy, 3)])
    return bad, missing


def pieces(T, s):
    """number of separate shapes in the drawn ink of a text"""
    C = T.cs(s)
    if not C:
        return None
    rh, u = T.u / 500, T.u
    rows = _row_spans(C, rh)
    up, size, last = {}, {}, {}

    def root(k):
        while up[k] != k:
            up[k] = up[up[k]]
            k = up[k]
        return k

    for y in sorted(rows):
        now = {}
        for i, (a, b) in enumerate(rows[y]):
            k = (y, i)
            up[k], size[k], now[k] = k, (b - a) * rh, (a, b)
            for q, (c, d) in last.items():
                if c < b and a < d:
                    m, n = root(q), root(k)
                    if m != n:
                        up[n] = m
                        size[m] += size.pop(n)
        last = now if y + 1 in rows else {}
    return sum(v > 2e-5 * u * u for v in size.values())


def tone6_ink(T):
    """([letters with the caron beside them], [letters the caron runs into])"""
    aside, touch = [], []
    if 0x30C not in T.cm and not any(ord(c) in T.cm for c in "ǎěǐǒǔň"):
        return aside, touch
    for l in "aeioumnAEIOUMN":
        base = "\u0131" if l == "i" and 0x131 in T.cm else l
        B, C = T.cs(base), T.cs(nfc(l + CAR))
        if not B or not C:
            continue
        top = M.box(B)[3] - 0.12 * T.u

        def mid(t):
            X = T.cs(nfc(l + t)) or []
            up = [c for c in X if M.box([c])[1] > top] or ([c for c in X if not any(all(abs(p - q) < 0.01 * T.u for p, q in zip(M.box([c]), M.box([d]))) for d in B)] if len(X) > len(B) else [])
            return M.midx(M.box(up)) / T.u if up else None

        c, own = mid(CAR), [x for x in map(mid, "\u0302\u0301\u0304") if x is not None]
        if c is not None and own:
            dx = min((c - x for x in own), key=abs)
            if abs(dx) > BESIDE:
                aside.append([nfc(l + CAR), round(dx, 3)])
        for d in ("", DOT) if l in "oO" and 0x358 in T.cm else ("",):
            t, h, b = pieces(T, nfc(l + CAR) + d), pieces(T, nfc(l + "\u0302") + d), pieces(T, base + d)
            if t and h and b and t < h and t <= b:
                touch.append([nfc(l + CAR) + d, t, h])
    return aside, touch


# ---- the caron beside the raised n
def white(A, B, near):
    """smallest distance between two sets of outlines, exact below near (above it: at least near); 0 where they cross"""
    def seg(p, a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        k = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / ((dx * dx + dy * dy) or 1)))
        return math.hypot(p[0] - a[0] - k * dx, p[1] - a[1] - k * dy)

    def edges(C, b):  # only those that come near the box b
        return [(p, q) for c in C for p, q in zip(c, c[1:] + c[:1]) if p != q and max(p[0], q[0]) > b[0] - near and min(p[0], q[0]) < b[2] + near
                and max(p[1], q[1]) > b[1] - near and min(p[1], q[1]) < b[3] + near]

    side = lambda a, b, p: (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    P, Q = edges(A, M.box(B)), edges(B, M.box(A))
    best = near
    for a, b in P:
        x0, x1, y0, y1 = min(a[0], b[0]) - best, max(a[0], b[0]) + best, min(a[1], b[1]) - best, max(a[1], b[1]) + best
        for c, d in Q:
            if max(c[0], d[0]) < x0 or min(c[0], d[0]) > x1 or max(c[1], d[1]) < y0 or min(c[1], d[1]) > y1:
                continue
            if side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0:
                return 0
            best = min(best, seg(a, c, d), seg(b, c, d), seg(c, a, b), seg(d, a, b))
    return best


def beside_raised(T):
    out = []
    for n, letters in (("ⁿ", "aeioumnAEIOUMN"), ("ᴺ", "AEIOUMN")):
        if ord(n) not in T.cm:
            continue
        for l in letters:
            for d in ("", DOT) if l in "oO" and 0x358 in T.cm else ("",):
                w = []
                for t in (CAR, "\u0302"):
                    s = nfc(l + t) + d
                    g = T.shape(s + n)
                    a, b = ([c for x in g if (x[3] >= len(s)) == k for c in T.ink(x)] for k in (False, True)) if g else ([], [])
                    w.append(round(white(a, b, 0.03 * T.u) / T.u, 3) if a and b else None)
                    if w[-1] is None or w[0] >= NEAR_N:
                        break
                if len(w) == 2 and None not in w and w[1] >= w[0] + 0.01:
                    out.append([nfc(l + CAR) + d + n, *w])
    return out


# ---- optional forms
def glyphs(T, s, feature=None):
    """[(glyph name, x offset, y offset, advance)]"""
    import uharfbuzz as hb
    b = hb.Buffer()
    b.add_str(s)
    b.guess_segment_properties()
    hb.shape(T.S.font, b, {feature: True} if feature else {})
    return [(T.order[i.codepoint], p.x_offset, p.y_offset, p.x_advance) for i, p in zip(b.glyph_infos, b.glyph_positions)]


def optional(T):
    t = T.S.tt["GSUB"].table if "GSUB" in T.S.tt else None
    if t is None or not t.FeatureList or 0x358 not in T.cm:
        return []
    loose = lambda g: len(g) > 1 and g[-1][0].startswith(T.cm[0x358]) and not g[-1][1] and not g[-1][2]
    out = []
    for f in sorted({r.FeatureTag for r in t.FeatureList.FeatureRecord}):
        if f not in ("smcp", "c2sc", "fina", "salt") and not re.match(r"ss\d\d$", f):
            continue
        for l in "oO":
            c, h = nfc(l + CAR) + DOT, nfc(l + "\u0302") + DOT
            if loose(glyphs(T, c, f)) and not loose(glyphs(T, h, f)) and not loose(glyphs(T, c)):
                out.append([f, c])
    return out


# ---- printed writing lines
def line_breaks(T):
    memo = {}

    def lines(n):
        if n not in memo:
            r = []
            for c in T.S.contours(T.S.tt.getGlyphID(n)) or []:
                x0, y0, x1, y1 = M.box([c])
                if y1 - y0 < 0.03 * T.u and (n.startswith("guide") or x1 - x0 > 0.05 * T.u) and len(set(c)) <= 4 and x1 > x0:
                    r.append((x0, x1, round(y0)))
            memo[n] = r
        return memo[n]

    def worst(s):
        x, rows, m = 0, {}, 0
        G = glyphs(T, s)
        if any(g[0] == ".notdef" for g in G):
            return 0, 0
        for n, dx, dy, adv in G:
            for a, b, y in lines(n):
                rows.setdefault(y + dy, []).append((x + dx + a, x + dx + b))
            x += adv
        for r in rows.values():
            r.sort()
            e = r[0][1]
            for a, b in r[1:]:
                m, e = max(m, a - e), max(e, b)
        return m / T.u, len(rows)

    if any(worst(l)[1] < 2 for l in "noTki" if ord(l) in T.cm):  # lines under some letters only are part of the design
        return []
    plain = worst("no")[0]
    S = ["hōaⁿ-kin", "kó͘ⁿ-", "KÒ͘ᴺ-", "o͘t", "o̍͘h", "Tō͘"] + [nfc(p + l + CAR + q) for p in "Tkh" for l in "aeioumn" for q in ("", "ⁿ", "n")]
    return [[s, round(w, 3)] for s in S for w, _ in [worst(s)] if w > plain + LINE]


def check(path, original=None):
    path = Path(path)
    T = Text(path.read_bytes())
    O = Text(Path(original).read_bytes()) if original else None
    mono = bool(T.S.tt["post"].isFixedPitch) if "post" in T.S.tt else False
    hy, ho = hyphens(T), hyphens(O) if O else {}
    x = T.shape("n-")
    plain = round((M.box(T.ink(x[-1]))[0] - M.box(T.ink(x[0]))[2]) / T.u, 3) if x and len(x) == 2 else None
    r = {"hyphen_under": [[s, w] for s, w in hy.items() if w < min(0, (plain or 0) - 0.005) and not (s in ho and ho[s] <= w + 0.003)], "hyphen_plain": plain, "fixed_pitch": mono}
    r["dot_anchored"] = [x for x in anchored(T, path) if x[1] > x[2] + ANCHOR_OVER]
    r["dot_shape"], r["dot_middle"] = dot_shape(T), dot_middle(T)
    own = {tuple(x[:2]): x[2] for x in raised(O)} if O else {}
    r["raised_n_size"] = [x for x in raised(T) if abs(own.get(tuple(x[:2]), 9) - x[2]) > 0.02]
    r["word_marks"] = words(T)
    bad, r["tone6_missing"] = tone6(T)
    aside, touch = tone6_ink(T)
    r["tone6_raised_n"], r["tone6_optional"], r["line_breaks"] = beside_raised(T), optional(T), line_breaks(T)
    ready = {}

    def designers(t):
        """a ready-made letter with the designer's drawing"""
        c = t[0]
        if len(t) != 1 or ord(c) not in T.cm:
            return False
        if c not in ready:
            if not O:
                ready[c] = c in "ňŇ"
            else:
                a, b = T.cs(c), O.cs(c) if ord(c) in O.cm else None
                k = T.u / O.u
                ready[c] = bool(a and b) and len(a) == len(b) and all(abs(x - y * k) < 0.01 * T.u for x, y in zip(M.box(a), M.box(b)))
        return ready[c]

    named = {x[0] for x in aside}
    bad = [x for x in bad if x[0] not in named]
    r["tone6_designers"] = [[x[0], w] for w, L in (("beside", aside), ("touch", touch), ("place", bad)) for x in L if designers(x[0])]
    r["tone6_beside"], r["tone6_touch"], r["tone6_faults"] = ([x for x in L if not designers(x[0])] for L in (aside, touch, bad))
    return r


def main():
    ap = argparse.ArgumentParser(description="Faults that only show in running text. The module docstring explains every list.")
    ap.add_argument("font", nargs="+")
    ap.add_argument("--original")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    for p in a.font:
        r = check(p, a.original)
        if a.json:
            print(json.dumps({"font": p, **r}, ensure_ascii=False))
            continue
        print(Path(p).name + ": " + ("nothing found" if not any(v for k, v in r.items() if isinstance(v, list)) else ""))
        for k, v in r.items():
            if isinstance(v, list) and v:
                print(f"  {k} ({len(v)}): " + "; ".join(" ".join(map(str, x)) if isinstance(x, list) else x for x in v[:12]))


if __name__ == "__main__":
    main()
