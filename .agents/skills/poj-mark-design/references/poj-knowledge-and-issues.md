# Taigi POJ & Hakka Pha̍k-fa-sṳ Font Knowledge Base & Issue Taxonomy (`I-01`–`I-11`)

Single canonical reference for Taigi Latin-script Orthography (**Pe̍h-ōe-jī / POJ** and **KPL — Kàu-io̍k Pō͘ Lô-má-jī**) and Hakka Latin-script Orthography (**Pha̍k-fa-sṳ / PFS**, Sixian, Hailu & Taiwanese Hakka Bible) font engineering, visual auditing, and automated refinement.

---

## 1. Mandatory vs. Supplementary Orthography Repertoire

### Mandatory Must-Pass Scope
Every font claiming full Taigi POJ & Hakka Pha̍k-fa-sṳ support must render both lowercase and uppercase forms cleanly without `.notdef`, OS fallback, collisions, or normalization drift:

| Category | Required Characters & Marks |
|---|---|
| **POJ initials & digraphs** | `p, ph, m, b, t, th, n, l, k, kh, ng, g, h, ch, chh, s, j` (Titlecase `Ph, Th, Kh, Ng, Ch, Chh`; UPPERCASE `PH, TH, KH, NG, CH, CHH`) |
| **Pha̍k-fa-sṳ (Hakka) initials & glides** | Shared POJ initials plus **`f, v, y, ngi`** (and regional/historical `sh, zh, rh, ts, tsh, ny`; Titlecase `F, V, Y, Ngi`; UPPERCASE `F, V, Y, NGI`), creating **`fi` / `fl` ligature collision hazards** on `fi̍t` and `fi̊` |
| **Core vowels & finals** | POJ `a, i, u, o͘, e, o` (`A, I, U, O͘, E, O`); Hakka Pha̍k-fa-sṳ `a, e, i, o, u, ṳ` (with initial glide `y`; Unicode `y`-tone stress/precomposed targets `ŷ, ỳ, ý, y, ẙ, ȳ, y̍` & `Ŷ, Ỳ, Ý, Y, Y̊, Ȳ, Y̍`); finals `-p, -t, -k, -h, -m, -n, -ng` |
| **Syllabic nasals** | `m, n, ng` (`M, N, Ng, NG`), incl. Hakka `m̀, ńg, ǹg, n̂g, n̊g, n̍g` (`M̀, Ńg, Ǹg, N̂g, N̊g, N̍g`) |
| **Superscript nasals (Lm)** | `ⁿ` (`U+207F` lowercase) **and** `ᴺ` (`U+1D3A` all-caps) |
| **Soft-dotted bases** | `i` (`U+0069`) / `ı` (`U+0131` `dotlessi`); `j` (`U+006A`) / `ȷ` (`U+0237` `uni0237`) |
| **Coastal & Pha̍k-fa-sṳ vowels** | `o̤ / O̤` (`o/O` + `U+0324` combining diaeresis below) and **`ṳ / Ṳ`** (`U+1E73 / U+1E72` and `u/U + U+0324`, central high vowel used across every Pha̍k-fa-sṳ tone: `ṳ̂ ṳ̀ ṳ́ ṳ ṳ̊ ṳ̄ ṳ̍` & `Ṳ̂ Ṳ̀ Ṳ́ Ṳ Ṳ̊ Ṳ̄ Ṳ̍`) |
| **Mandatory tone marks** | T1 (unmarked), T2 (`U+0301` `◌́`), T3 (PFS T5; `U+0300` `◌̀`), T5 (PFS T1; `U+0302` `◌̂`), T7 (`U+0304` `◌̄`), **Hailu T7 Ring Above (`U+030A` `◌̊`, e.g. `fů, sṳ̊, shů, thåi, vůi, fi̊, å, e̊, i̊, o̊, m̊, n̊, ẙ`)**, T8 (`U+030D` `◌̍` vertical line above, e.g. `Pha̍k, sṳ̍t, ngi̍p, fi̍t`), POJ T9 (`U+0306` `◌̆` curved U-breve), **KPL T9** (`U+030B` `◌̋` double acute, incl. `i̋ / I̋`, `őo / Őo`, `ű / Ű`, and cross-system stress cluster `ő͘ / Ő͘`) |
| **Precomposed Unicode 17.0 `cmap`** | All **89** unique mandatory codepoints (`10` combining marks + `6` modifier/special bases `ı ȷ ⁿ ᴺ ṳ Ṳ` + `73` precomposed letters): `á à â ā ă å`, `é è ê ē ĕ`, `í ì î ī ĭ`, `ó ò ô ō ŏ ő`, `ú ù û ū ŭ ů ű`, **`ý ỳ ŷ ȳ ẙ`**, `ḿ`, `ń ǹ` (plus uppercase `Á..Å, É..Ĕ, Í..Ĭ, Ó..Ő, Ú..Ű, Ý Ỳ Ŷ Ȳ, Ḿ, Ń Ǹ`) |

### Hakka Pha̍k-fa-sṳ 7-Tone Diacritic System (Sixian & Hailu)

| Hakka Tone | Sixian Contour | Hailu Contour | Diacritic | Codepoint (`ccc=230`) | `fu` Paradigm | `sṳ` Paradigm |
|---|---|---|---|---|---|---|
| **Tone 1** | 24 (rising) | 53 (falling) | Circumflex `◌̂` | `U+0302` | `fû` (夫) | `sṳ̂` (詩) |
| **Tone 2** | 31 (low falling) | 24 (rising) | Acute `◌́` | `U+0301` | `fú` (府) | `sṳ́` (史) |
| **Tone 3** | 55 (high level) | 11 (low level) | Unmarked | — | `fu` (富) | `sṳ` (試/事) |
| **Tone 4** | 2 (short low) | 5 (short high) | Unmarked (`-p/-t/-k`) | — | `fuk` (福) | `sṳt` (識) |
| **Tone 5** | 11 (low level) | 55 (high level) | Grave `◌̀` | `U+0300` | `fù` (扶) | `sṳ̀` (時) |
| **Tone 7** | *(merged with Tone 3)* | **33 (mid level)** | **Ring Above `◌̊`** *(or `◌̄`)* | **`U+030A`** *(or `U+0304`)* | **`fů`** (護) | **`sṳ̊`** (寺/字) |
| **Tone 8** | **5 (short high)** | **2 (short low)** | **Vertical Line Above `◌̍`** | **`U+030D`** | **`fu̍k`** (服) | **`sṳ̍t`** (食) |

### Supplementary & Out-of-Scope Boundaries
- **Supplementary (advisory)**: Dialect Tone 6 caron (`U+030C` `◌̌`: `ǎ ě ǐ ǒ ǔ m̌ ň`, `Ǎ Ě Ǐ Ǒ Ǔ M̌ Ň`). Record clearly if missing/colliding without blocking a core pass unless requested.
- **Separate test sets**: Plates `01`–`07` hold standard POJ only. `08-special-poj` (coastal accent `o̤ ṳ`; traditional format with `ⁿ` after `o͘` or after `h`: `o͘ⁿ`, `ho͘hⁿ`), `09-kpl` (`ts tsh oo nn`, tone 9 `◌̋`, optional tone 6 `◌̌`) and `10-pfs` (`f v y`, ring `◌̊`, `ṳ`, `fi̍t`) show only what differs from POJ. Keep new samples in the right set; never mix systems in one row.
- **Checked syllables (POJ sample text)**: a syllable ending in `-p, -t, -k, -h` carries only tone 4 (no mark: `o͘h`) or tone 8 (`U+030D`: `o̍͘h`). Never write examples with any other tone mark on one (e.g. acute or breve before `-h`).
- **Explicitly out-of-scope (do not synthesize or penalize)**:
  - Legacy Private Use Area slots (`U+E400–E435`) — modern standard Unicode only.
  - Deliberate non-alphabetic/dingbat stylistic sets (e.g., an intentional arrow `ss02` set where ASCII letters themselves turn into symbols).
  - Test artifacts caused by forcing `--features=case` onto lowercase letters or disabling mandatory `ccmp`/`liga`.

---

## 2. Unicode, Normalization & Shaping Engine Mechanics

1. **Why `o͘` and Tone 8 Have No Precomposed Codepoints**:
   - Under Unicode's Normalization Stability Policy (2001) and Unicode 4.1 (2005, encoding `U+0358`), UTC will never encode precomposed `o͘`, `ó͘..o̍͘`, or tone-8 (`a̍..u̍`) codepoints. Fonts MUST compose them via OpenType `ccmp` + `mark`/`mkmk`.
2. **Three Equivalent Input Sequences (`NFC`, `NFD`, `dot-first` / `tone-first`)**:
   - Top tone marks (including `U+030A` and `U+030D`) carry Canonical Combining Class **`ccc = 230`**, `U+0358` carries **`ccc = 232`**, and `U+0324` carries **`ccc = 220`**.
   - Therefore canonical normalization orders marks as `base + U+0324 + tone(230) + U+0358(232)`.
   - Real text arrives in **three** sequences for multi-mark vowels (both Taigi `ó͘` and Hakka `ṳ̊` / `sṳ̍t` / `o̤̍`):
     1. **NFC**: `ó (U+00F3) + U+0358` or `ṳ (U+1E73) + U+030A` (web copy, NFC normalizers).
     2. **NFD**: `o + U+0301 + U+0358` or `u + U+0324 + U+030A` (macOS HFS/APFS filenames, PDF copy-out).
     3. **Non-canonical IME order (`dot-first` / `tone-first`)**: `o + U+0358 + U+0301`, or for `ṳ`, `u + tone + U+0324` and partially precomposed `ů (U+016F) + U+0324` / `ú + U+0324` (when the user types tone before diaeresis below).
   - **Rule**: HarfBuzz reorders by `ccc` and recomposes via `cmap` before `GSUB`, whereas DirectWrite / non-normalizing contexts may pass raw `NFD` or `dot-first`/`tone-first` directly to `GSUB`. Fonts MUST support all orders in `ccmp` (longest sequences first) and `GPOS` `mark` so every input produces identical ink and advance width.
3. **`Soft_Dotted` `i` & `j` and the `fi` Ligature Hazard (`fi̍t`, `fi̊`)**:
   - Unicode classifies `i` and `j` as `Soft_Dotted`: any above-mark (`ccc=230`, including `U+030D`, `U+030A`, `U+030B`, `U+0306`) replaces `i → dotlessi` (`U+0131`) and `j → uni0237` (`U+0237`) before attaching the tone.
   - Never type `U+0131` in running text; implement the substitution in `ccmp` using `UseMarkFilteringSet @TopMarks` (skipping intervening below-marks like `U+0324`/`U+0323`) and ensure stylistic alternates (`.ss##`, `.salt`, `.cv##`) run *after* or compose cleanly from `dotlessi` / `i_uni030D` / `i_uni030A`.
   - **Critical Pha̍k-fa-sṳ `LookupList[0]` Rule (`fi̍t`, `fi̊`)**: Unlike Taigi POJ, Hakka Pha̍k-fa-sṳ frequently uses initial `f + i` with unprecomposed tone marks (`fi̍t`, `fi̊`, `fĭ`, `fi̋`). HarfBuzz executes `ccmp` and `liga` together in **ascending `GSUB.LookupList` index order** (not `FeatureList` order). If our `Soft_Dotted` and `ccmp` ligature lookups sit at a *higher* `LookupList` index than a font's native `liga` (`f + i -> f_i`) lookup, `liga` runs first, collapses `f + i` into `f_i`, and strands `U+030D` or `U+030A` at `(0,0)`. Always insert primary `Soft_Dotted` + `ccmp` ligatures at **`LookupList[0..2]`** (shifting all prior `LookupListIndex` references cleanly) so `i + uni030D -> i_uni030D` and `i + uni030A -> i_uni030A` compose **before** `liga` sees `f + i`! Meanwhile, plain `fit` and `ffi` retain their native `f_i`/`f_f_i` ligatures.
4. **Superscript Nasal `ⁿ` (`U+207F`) & the `NFKC` Trap**:
   - `U+207F` and `U+1D3A` are spacing modifier letters (`Lm`), **not** combining marks (`Mn`). They own their advance width.
   - Compatibility normalization (`NFKC`/`NFKD`) decomposes `<super> n` into ASCII `n`, turning `thiⁿ` into `thin`. Text pipelines must use **NFC**, never `NFKC`.
5. **Mandatory `ccmp` vs. Optional `liga` / `case`**:
   - CSS Text 3 disables `liga`/`clig` whenever `letter-spacing != 0`, and Microsoft Word leaves `liga` off by default. `case` is also off by default (`text-transform: uppercase` does NOT enable `case`).
   - All POJ ligatures, soft-dotted swaps, and contextual uppercase mark swaps (`A..Z / O̤ / Ṳ + mark → mark.case`) MUST live inside **mandatory `ccmp`**.
6. **GPOS All-or-Nothing Fallback Hazard**:
   - HarfBuzz applies bounding-box fallback mark placement *only* when a font has zero GPOS `mark` lookups. Adding even one `mark` (or `kern`-only `GPOS`) table disables HarfBuzz's fallback everywhere else in the font, leaving unanchored marks at `(0, 0)`. Always anchor every combining mark and base (including precomposed `ó..ő / Ó..Ő, ů / Ů` and feature alternates).

---

## 3. Complete 11-Category Issue Taxonomy (`I-01`–`I-11`)

### `I-01` · Missing Codepoints & Silent Fallback (`cmap`)
- **Failure modes**: Missing `U+0358`, `U+030D`, `U+030A`, `U+207F`, `U+1D3A`, `U+0324`, `U+0300, U+0301, U+0302, U+0304, U+0306, U+030B`, `ı`, `ȷ`, `ṳ`, `Ṳ`, or Unicode 17.0 precomposed letters (`å Å ů Ů ý Ý ỳ Ỳ ŷ Ŷ ȳ Ȳ ẙ ḿ Ḿ ǹ Ǹ ń Ń ă ĕ ĭ ŏ ŭ ő Ő ű Ű Ā Ē Ī Ō Ū`), causing `.notdef` tofu boxes in HarfBuzz or single-letter OS fallback font mismatches in CoreText/DirectWrite.
- **Check in Plates**: `01-alphabet`, `02-tone-variants`, `04-combined-words`, `05-normalization`, `06-sentences` (plus live `PojTofuTrap` in HTML report), `08-special-poj`, `09-kpl`, `10-pfs`.

### `I-02` · Base Letter Ambiguity
- **Failure modes**: Lowercase `j` lacks a descender and looks identical to `i` (`lô-má-jī` reads `lô-má-iī`); plain `o` carries an upper-right ornament/swash confused with `o͘`; `i̍` visually collides with `l`, `I`, or `1`.
- **Check in Plates**: `01-alphabet`, `06-sentences`, `10-pfs`.

### `I-03` · `o͘ / O͘` (`U+0358`) Dot Placement & Coexistence
- **Failure modes**:
  1. Unanchored `(0,0)` overstrike landing inside `o` or far to the right.
  2. GPOS-less shaper fallback lifting `U+0358` above the entire ink box of `Ó͘ / Ō͘` (floating sky-high).
  3. Physical contact or optical merge between the dot and the `o/O` shoulder bowl at reading size (`< max(4.2% UPM, 0.35 * dot_w)`).
  4. Detached dot drifting horizontally away from the upper-right shoulder.
  5. Collision or inadequate separation between wide tones (`ō͘ ô͘ ŏ͘ Ō͘ Ô͘ Ŏ͘`) and `U+0358`.
  6. Right-side collision or awkward hole before tall following letters or punctuation (`o͘h, o̍͘h, mo̍͘h, o͘k, o͘t, O͘H, o͘ⁿ, "o͘", (ō͘)`).
- **Check in Plates**: `01-alphabet`, `02-tone-variants`, `03-spotlight-ou-nasal`, `04-combined-words`, `06-sentences`, `08-special-poj`.

### `I-04` · Superscript Nasal `ⁿ / ᴺ` (`U+207F / U+1D3A`)
- **Failure modes**:
  1. Uncompensated stroke weight (simply shrinking `n` by `0.6x` makes stems faint/spindly) or misaligned vertical cap/ascender band.
  2. Overhanging preceding tone colliding with `ⁿ` (`íⁿ, ìⁿ, îⁿ, īⁿ, i̍ⁿ, ĭⁿ, i̋ⁿ, éⁿ, óⁿ, o͘ⁿ, ō͘ⁿ`) due to missing `IgnoreMarks` `PairPos` kerns.
  3. Visible whitespace gap before hyphen (`siaⁿ-im`, `kóaⁿ-kín`) when `ⁿ` sits high and hyphen lacks negative tuck kern, or right-side crowding against following letters/quotes.
  4. Missing `ᴺ` (`U+1D3A`) for all-caps nasalization (`SIAᴺ-IM SÌᴺ-MIÂ`).
- **Check in Plates**: `01-alphabet`, `03-spotlight-ou-nasal`, `04-combined-words`, `06-sentences`, `08-special-poj`.

### `I-05` · Soft-Dotted `i / j` & Tittle Removal
- **Failure modes**:
  1. Retained `i` dot underneath `i̍`, `i̊`, `ĭ`, or `i̋` (looks like stacked `:` or `=` over `i`), either in default features or under `ss##`/`salt`.
  2. Multi-contour tittle on inline/stencil/layered `i` leaving partial dot fragments on `dotlessi`.
  3. Cramped vertical gap between `dotlessi` stem and `U+030D` or `U+030A`, making `i̍` read as `l`, `í`, or plain `i` in `Khak-si̍t`, `fi̍t`, and `fi̊`.
  4. Native `liga` (`f + i -> fi`) running ahead of `ccmp` in `GSUB.LookupList` order and stranding `U+030D` / `U+030A` at `(0,0)` on Pha̍k-fa-sṳ `fi̍t` / `fi̊`.
- **Check in Plates**: `01-alphabet`, `02-tone-variants`, `04-combined-words`, `06-sentences`, `07-features`, `09-kpl`, `10-pfs`.

### `I-06` · Tone Mark Geometry, Parent-Style Fidelity & Clearance from Neighbouring Letters
- **Failure modes**:
  1. Off-weight `U+030D`, `U+030A`, or synthesized marks (measuring serif feet instead of 50%-height stem ray-cast width).
  2. False backward/forward slant on upright faces (inferred from serif tails instead of `|post.italicAngle| >= 1.5°`).
  3. Mismatched terminal style (sharp corners on rounded/brush fonts, or pill ends on crisp geometric/serif fonts).
  4. Malformed accents: `U+0306` breve drawn as a sharp V-caron, **`U+030A` ring above filled solid (looking like `U+0307` dot instead of hollow ring `◌̊` on `fů`, `sṳ̊`, `Ṳ̊`)** or oversized into the base, `U+0302` circumflex copied from unscaled ASCII `^`, `U+0304` macron drawn as V, `U+030D` drawn as dot/ring/acute, or double acute (`U+030B`) missing/colliding.
  5. Uneven vertical accent height band or poor optical centering across narrow (`i̍ I̍ I̋ i̊`), wide (`m̍ M̍ m̊`), or descending (`y̍ ý ỳ ŷ ȳ ẙ Y̍ Y̊`) bases.
  6. **Added marks in another design than the font's own accents of the same case.** One stem weight is not a style: many display faces draw capital accents differently from lowercase ones. Zen Tokyo Zoo draws its capital acute in two parallel lines at twice the lowercase size; a build that gives `A̍` and `Ā` one thin lowercase-size line passes every position check and is still plainly wrong beside `Á`. The same class of defect: a hairline macron beside wedge accents in a high-contrast serif, a tone-8 bar three times as tall as the accents of a script face, a round `U+0358` dot in a face of square or hollow dots, a clean bar in a face whose own accents have a rough or eroded edge, smooth curves in a pixel face.
  7. A tone mark touching or crowding the letter beside it. A wide mark on narrow `i` overhangs its own advance, so in `jī` the macron merges with the dot of `j`, in `Tī` / `Kī` / `Pî` it runs into the capital, in `lī` / `tī` / `kī` into the ascender; the dot of `i` does the same to a mark on the vowel beside it (`chiū`, `lâi`), and `ⁿ` to a mark before it (`īⁿ`, `îⁿ`).
- **Style gate (`style_check.py`, needs `--original`)**: every ADDED mark is isolated from its HarfBuzz-shaped cluster and measured against its nearest relative among the ORIGINAL font's own marks, lowercase and capitals apart: bar `U+030D` and macron against acute / grave (parallel line count, stroke weight, edge texture, terminals; the bar also against their height band), breve and caron against tilde / circumflex (weight, capital-to-lowercase size class), the `U+0358` dot against the dot accent, then the tittle of `i` (hollow or solid, round / square / diamond, size), `U+0324` against the diaeresis, `ⁿ` / `ᴺ` against the letters `n` / `N`. Clear-cut breaks are hard `style_mismatches` items `[code, case, detail]`; smaller differences are `style_advisory`. Codes: `lines`, `weight`, `texture`, `pixel`, `size`, `case-size`, `sup-weight` (hard or advisory by degree), `dot` (hard on clean solid dots), `below` (hard for hollow against solid), `dot-size`, `sup-shape`, `terminals` (advisory). The double acute is compared with two of the font's own acutes. `style_compared` lists the marks that were compared and `style_not_compared` those that could not be isolated or have no relative in the original: no item about them is not a pass. The ring `U+030A` is never compared. If the check itself stops with an error, `style_error` is a hard failure. Thresholds were calibrated on 1,108 Google Fonts faces: bar / macron lighter than 0.70x the lighter third of the own acute / grave stroke (a macron may be as light as the font's own hyphen) or heavier than 1.60x its thickest part; bar under 0.5x or over 3x the height of the own acute of its case, or less than 1.25x as tall as wide (it reads as a dot); a capital-to-lowercase size ratio of the own accents of 1.6 or more that the added marks do not follow; own marks with 12 or more changes of bending direction per contour beside an added mark with a third of that; a mark with curved or slanted edges in a face drawn only with horizontal and vertical edges. A reference that could only be cut out of its letter (`how: clipped`, the font fuses mark and letter) is advisory only. `prepare.py` writes the items to `deterministic_gates`, the measurements to `style.json`, and adds to plate `01` the rows `Style pairs (lc / UC)` (own accent, then added mark, pair by pair), `Original marks (lc / UC)` and one `STYLE <code>` (hard) or `style? <code>` (advisory) zoom row per item.
- **Automatic style fix (`style_fit.py`, run by `build_poj.py` after the outlines are written)**: redraws an added bar / macron in as many parallel strokes as the own acute / grave of that case with the same stroke and gap; gives capitals their own `<mark>.case` glyphs at the capital size class (bar as tall as the capital acute, macron and breve scaled like the capital tilde) and re-points every added capital composite to them with the same centre and bottom line; scales a too light or too heavy single-stroke bar / macron to the middle of the own stroke (the outline is scaled as a whole and its straight middle is then shortened or lengthened, so terminals keep their shape; a heavier bar stays at least 2x as long as thick); shortens a bar over 2x the own acute height (1.5x in a face with capital-size accents) to 1.6x, never below 2.4x its thickness or 12% of the em; replaces a `U+0358` dot of another kind by the font's own dot outline (from `ė ż ċ ġ`, then the tittle of `i`, then the full stop) at the same silhouette area and centre; builds the double acute from two of the font's own acutes and hollow or solid `U+0324` dots from its own diaeresis. Marks the original already had are never touched; glyf fonts only; `--no-style-fit` switches it off. `build.json` → `style_fit` lists `changed` and `left`.
- **Known limits of the style step**: (1) capitals whose marks come through `GPOS` on the lowercase mark glyph, without a precomposed composite, are not fitted; `left` names them and the gate still flags them. (2) CFF fonts are checked but not fitted. (3) It repairs style only: a fault that comes with the source font stays. Halant, for example, fails `I-09` with and without this step, because one POJ glyph of the original already has an `hmtx.lsb` one unit off its `xMin`; correct that value in the built font before release.
- **Manual style work for what is left** (the gate still flags it): textured, eroded, outlined, shadowed and layered faces (derive the mark from the font's own acute, hyphen or straight quote outline, so the texture comes with it); pixel faces (build the mark from the font's own pixel step); breve weight; superscript `ⁿ` / `ᴺ` weight (scale down from `n` / `N`, then restore the stem to at least 0.62x of the letter's). Never waive a style item because every position gate passes.
- **Neighbour gate (`context_sweep.py`, default features)**: every toned cluster is shaped beside each letter the orthographies really write next to it (the end of an initial or a medial vowel before it; a vowel, nasal or `ⁿ` after it; stop finals only after tone 8 and `o͘`; `f v y` never beside tone 9 or `o͘`; capital initials for `Tī`, `Jī`, `Iū`). The ink of the mark is measured against the ink of the neighbour. Closer than **1% of the em** (`neighbor_touch_units`) is a hard `neighbor_collisions` item `[pair, gap]`; closer than **2.5%** (`neighbor_tight_units`) is a `neighbor_advisory` item `[pair, gap, "tight"]` to judge at 16pt. A touching pair whose neighbour, drawn with the same glyph, already overlaps the upper ink of a plain `l` or `i` (script joins, swash capitals) is advisory `"native-overlap"`; a contextual form the toned pair does not get (`f.l` before `l`, the `fi` ligature) excuses nothing. The untoned pair `fi` is measured the same way, the dot of `i` against the hook of `f`, and is advisory only (it is the parent font's own drawing; a ligated `fi` is one glyph and has nothing to measure), while `f` + toned `i` (`fì`, `fî`, `fī`) is a hard item because the tone breaks the ligature that hid the clash. Plate `03` shows the reference pairs; plates `07`–`10` end with a `TOUCH` / `TIGHT` / `NATIVE` zoom row per flagged pair beside its untoned form.
- **Automatic fix (`build_poj.py`)**: the last build step, `fix_neighbor_clearance()`, shapes the same pairs on the built font and, for each one closer than 2.5% of the em, adds the smallest kern that leaves **3%** (`NEIGHBOR_CLEAR`): a `GPOS` `PairPos` (`LookupFlag 0`, so `T + ī` never leaks onto `T + i`) when the toned cluster is one glyph, a `ChainContextPos` rule when it stays base + mark glyphs (`T` before `dotlessi` + ring). Lookups are appended to `kern`; no outline changes. `--neighbor-kerns-only` runs just this pass on an already built font, `--no-neighbor-kerns` switches it off, and `build.json` → `neighbor_clearance` lists `kerned` `{pair: units}` and `left` `{pair: [gap, reason]}`. A touching pair the audit lists as `native-overlap` is kerned like any other (a tone mark fused with the hook of `f` or the bar of a swash `T` cannot be read); `--keep-native-overlaps` leaves those alone. Never kerned: `untoned` pairs (plain `fi`: the parent font's own text is not respaced); `joined` (the two letters join at or below the x-height, connected scripts); `too-far` (needs more than 15% of the em, `NEIGHBOR_KERN_MAX`); `decomposed` (the cluster cannot be singled out); monospace fonts; fonts whose only kerning is a legacy `kern` table.
- **Manual fix order for what is left**: (1) narrow or re-centre the mark over narrow `i` (short macron, narrow circumflex and breve on `ī î ĭ`, in the precomposed glyphs too); (2) add positive `GPOS` `PairPos` kerning for the pairs that still touch (`j + ī`, `T + ī`, `K + ī`, `f + î`), in a lookup appended to `kern` so existing kerning stays; (3) on connected scripts, move the mark instead of opening the join. Never fix it by lowering the mark into the base or by dropping the dot of `j`.
- **Check in Plates**: `01-alphabet`, `02-tone-variants`, `03-spotlight-ou-nasal`, `06-sentences`, `07-features`, `08-special-poj`, `09-kpl`, `10-pfs`.

### `I-07` · Syllabic Nasals (`m, n, ng` & Capitals)
- **Failure modes**:
  1. Missing `top` anchors or `.case` mark coverage on `m, n, M, N` (e.g., lookup covering `A N O` but omitting `M`, throwing `Ḿ M̀ M̂` onto the next glyph), or missing `m̊/M̊`, `n̊/N̊`, `g/G`.
  2. `ccmp` swapping `.case` tone marks after capitals without adding GPOS anchors for those `.case` marks.
  3. Visible horizontal gap splitting toned `n` from `g` in `chia̍h-pn̄g`, `n̍g`, `n̊g`, `N̍g`.
- **Check in Plates**: `02-tone-variants`, `04-combined-words`, `06-sentences`, `07-features`, `09-kpl`, `10-pfs`.

### `I-08` · Coastal & Pha̍k-fa-sṳ Vowels (`o̤, O̤, ṳ, Ṳ`) & Dual Stacking
- **Failure modes**:
  1. Missing `bottom` anchor for `U+0324` (`◌̤`) on `o, O, u, U` and precomposed `ó..ů..ő / Ó..Ů..Ő`.
  2. Lost attachment or missing `.case` swap when both top tone (including Hailu `U+030A` and tone 8 `U+030D`) and bottom diaeresis stack (`kŏ̤, Ŏ̤, O̤̍, ṳ̂ ṳ̀ ṳ́ ṳ̊ ṳ̄ ṳ̍, sṳ̍t, chhṳ̊, Ṳ̊, Ṳ̍, ṳ̂iⁿ, tiān-chṳ́-gia̍p`).
  3. Vertical metrics (`usWinAscent`/`usWinDescent`, `hhea.ascender`/`descender`) clipping low `U+0324` or stacked uppercase marks across wrapped lines.
- **Check in Plates**: `01-alphabet`, `02-tone-variants`, `04-combined-words`, `05-normalization`, `06-sentences`, `08-special-poj`, `10-pfs`.

### `I-09` · Normalization Equivalence (`NFC / NFD / dot-first / tone-first`) & Mandatory `ccmp`
- **Failure modes**:
  1. Different visual glyph rendering, mark offsets, or total advance width across `NFC`, `NFD`, `dot-first` (`o + 0358 + tone`), and `tone-first` (`ů + 0324`, `ú + 0324`).
  2. Composite `hmtx.lsb != glyf.xMin` shifting wide precomposed glyphs (`ī, î, ĭ, i̋, I̋, y̍, Y̊`) horizontally.
  3. POJ/PFS composition placed in `liga`/`clig` or capital marks placed only in `case`, or `ccmp` placed after `liga` in `GSUB.LookupList`.
- **Check in Plates**: `05-normalization`, `08-special-poj`, `09-kpl`, `10-pfs`, plus live `letter-spacing` test in report HTML.

### `I-10` · Hyphens, Double Hyphens (`--`) & OpenType Feature Interactions
- **Failure modes**:
  1. `calt`/`liga` collapsing neutral-tone `--` into an en-dash (`o̍h--o͘h` → `o̍h–o͘h`), or hyphens touching/having excessive gap.
  2. Native `liga` (`f + i -> fi`) swallowing `i` before `ccmp` can compose `i_uni030D`/`i_uni030A`, breaking `fi̍t` / `fi̊`.
  3. Patching `GSUB`/`GPOS` dropping existing `latn`/`DFLT` features (`kern`, `liga`, `ss##`).
  4. `smcp`/`c2sc` detaching marks, ignoring `Obreve`/`ṳ`/`ṳ̊`/`ḿ`/`ǹ`/`ŷ`, or leaving zero empty row / cramped tittle on `.sc` `i̍ / i̋ / i̊`.
  5. `ss01–ss20`, `cv01–cv99`, `salt`, `swsh`, `titl` swapping dotted `i` back onto `i̍`/`i̊`, or lacking anchors on `.cv04`/`.salt` alternates.
  6. Contextual `fina` firing word-final swashes mid-word before combining marks or `ⁿ` (`IgnoreMarks` missing).
- **Check in Plates**: `06-sentences`, `07-features`, `08-special-poj`, `09-kpl`, `10-pfs`, plus `context_sweep` zoom rows.

### `I-11` · Architecture-Specific Integrity (CJK Han-Lo, Monospace, Variable, Colour, Webfont)
- **Failure modes**:
  1. **Han-Lo CJK**: Missing `vmtx`/`vhea` entries for new POJ glyphs, mismatched Latin/Hanji optical scale, accidental edits to Hanji glyphs.
  2. **Monospace**: Any `o͘/O͘` cluster, toned vowel, or `ⁿ/ᴺ` breaking the fixed ASCII cell width (note: the full-cell whitespace around monospace `ⁿ` is expected by design).
  3. **Variable (`fvar`/`gvar`)**: Uninstantiated `glyf` edits corrupting `gvar` deltas or missing anchor interpolation across masters.
  4. **Colour (`COLR`/`CPAL`, `SVG`)**: Outlines/advances updated in `glyf` without mirroring `COLR` layers or `SVG` documents.
  5. **Webfont (`.woff2`)**: `pyftsubset` missing `--layout-features='*'` or `unicode-range` splitting base `o` from `U+0358`, or family mirrors drifting from canonical TTF.
- **Check in Plates**: `03-spotlight-ou-nasal` (monospace grid), `06-sentences` (Han-Lo mixed text), `08-special-poj`, `09-kpl`, `10-pfs`, `evidence.json` deterministic gates.

---

## 4. Canonical `review.json` Schema (Validated by `report.py`)

Both Stage 2 (`poj-font-design-guideline`) and Stage 3 (`poj-auto-refine`) validate `review.json` strictly before compiling the HTML report:

- `evidence_sha256` *(string, required)*: exact lowercase hex SHA-256 of the raw `evidence.json` bytes.
- `summary` *(non-empty string, required)*: concise overall verdict naming renderer (`HarfBuzz`), font architecture, and key findings or clean pass confirmation.
- `limitations` *(non-empty string, required)*: explicit scope notes (e.g., renderer used, donor availability, uninspected instances).
- `checks` *(object, required)*: must contain **all 11 keys** `"I-01"` through `"I-11"`, each mapping to `{"status": "pass" | "issue" | "inconclusive", "observation": "<non-empty string>"}`.
  - Any failed item in `evidence.json["deterministic_gates"]` **must** mark its mapped category `"issue"` (`missing_codepoints` → `I-01`; `normalization_failures`, `lsb_mismatches` → `I-09`; `double_hyphen_preserved`, `lost_original_features`, feature-scoped `context_sweep_flags` → `I-10`; `default:notdef` → `I-01`, `default:tittle` → `I-05`, `default:far`/`inside` → one of `I-03`/`I-06`/`I-07`/`I-08`/`I-10`; `neighbor_collisions` → one of `I-03`/`I-04`/`I-06`/`I-07`; `style_mismatches` → `I-06`, except code `dot` → `I-03` and `sup-weight` → `I-04`; `monospace_mismatches`, `vmtx_missing_count` → `I-11`).
- `findings` *(array, required)*: `[]` when all 11 checks pass (or when checks are `"inconclusive"` with no `"issue"` categories); otherwise every category marked `"issue"` in `checks` must appear in at least one finding's `groups` list, and every category listed in `findings[*].groups` must be marked `"issue"` in `checks` (`issue_groups == marked_issues`). Each finding requires:
  - `groups`: non-empty list of `"I-##"` IDs
  - `sample`: exact failing Unicode string (used for 96pt Before/After zoom crops)
  - `image`: plate filename (`"01-alphabet.png"`..`"10-pfs.png"`)
  - `observation`: visible defect description
  - `fix`: actionable engineering repair prompt
  - `retest`: exact `hb-view` / feature verification command or criterion (include the OpenType tag such as `--features=smcp`, `ss01`, `cv04` when feature-specific)

```json
{
  "evidence_sha256": "<sha256 of evidence.json>",
  "summary": "HarfBuzz audit of Example-Regular.ttf (proportional glyf TTF): all 11 checks pass.",
  "limitations": "Evaluated with HarfBuzz on Regular weight only.",
  "checks": {
    "I-01": { "status": "pass", "observation": "All 89 mandatory POJ and Pha̍k-fa-sṳ codepoints mapped." },
    "I-02": { "status": "pass", "observation": "Base j, o, i, l, 1 remain distinct." },
    "I-03": { "status": "pass", "observation": "o͘/O͘ shoulder dots clear bowls and tones cleanly." },
    "I-04": { "status": "pass", "observation": "Superscript ⁿ/ᴺ match weight and kern cleanly." },
    "I-05": { "status": "pass", "observation": "Soft_Dotted i/j drop tittles and fi̍t/fi̊ stay intact." },
    "I-06": { "status": "pass", "observation": "Added bar, macron and breve match the font's own acute and tilde in both cases; hollow U+030A rings." },
    "I-07": { "status": "pass", "observation": "Syllabic m/n/ng and uppercase M/N center tones cleanly." },
    "I-08": { "status": "pass", "observation": "Coastal o̤/O̤ and Pha̍k-fa-sṳ ṳ/Ṳ stack cleanly." },
    "I-09": { "status": "pass", "observation": "NFC, NFD, dot-first, and tone-first shape identically." },
    "I-10": { "status": "pass", "observation": "Double hyphens (--) and exposed features stay intact." },
    "I-11": { "status": "pass", "observation": "Architecture metrics (glyf/CFF/vmtx/monospace) verified." }
  },
  "findings": []
}
```
