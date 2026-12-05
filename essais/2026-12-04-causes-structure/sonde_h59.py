"""H-59 : comment sont dessinés les bords du grand tableau (sous y = 440) ? Comptes seulement."""
import sys
from collections import Counter

import pymupdf

page = pymupdf.open(sys.argv[1])[58]
haut, bas = Counter(), Counter()
for d in page.get_drawings():
    for it in d["items"]:
        if it[0] != "re":
            continue
        r = it[1]
        forme = "trait h" if r.height < 2 and r.width > 2 else "trait v" if r.width < 2 and r.height > 2 else \
            "point" if r.width < 2 and r.height < 2 else "aplat"
        (haut if r.y1 < 260 else bas if r.y0 > 440 else Counter())[(forme, d["type"])] += 1
print("tableau du haut :", dict(haut))
print("grand tableau   :", dict(bas))
for snap in (3, 6):
    t = page.find_tables(snap_tolerance=snap, join_tolerance=snap).tables
    print(f"essai tolérances {snap} :", [(round(x.bbox[1]), x.row_count, x.col_count) for x in t])
t = page.find_tables(clip=pymupdf.Rect(0, 440, page.rect.width, page.rect.height)).tables
print("essai limité au bas de la page :", [(round(x.bbox[1]), x.row_count, x.col_count) for x in t])
