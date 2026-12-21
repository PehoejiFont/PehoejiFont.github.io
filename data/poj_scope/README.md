# POJ audit scope files

Pass one of these to the audit report tool so known out-of-scope items and visually verified false positives
do not fail the gate:

    report.py evidence.json review.json --scope data/poj_scope/<Face>.json   # if the face has its own file
    report.py evidence.json review.json --scope data/poj_scope/COMMON.json   # every other face

- `COMMON.json`: the shared scope rules (positional/ornament features, f/y/Y contexts, the Hakka ring U+030A).
- `<Face>.json`: COMMON plus that face's waivers. Every `visual_false_positives` entry was checked by eye; its
  image is in `evidence/`. New waivers need the maintainer's sign-off before they are added here.
