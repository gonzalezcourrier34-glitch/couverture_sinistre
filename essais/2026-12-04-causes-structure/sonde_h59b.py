"""H-59, suite : couleurs des traits du grand tableau, et find_tables sur une copie de la page réduite au bas."""
import sys
from collections import Counter

import pymupdf

doc = pymupdf.open(sys.argv[1])
page = doc[58]
coul = Counter()
for d in page.get_drawings():
    for it in d["items"]:
        if it[0] == "re" and it[1].y0 > 440 and (it[1].height < 2 or it[1].width < 2):
            coul[(tuple(round(c, 2) for c in d["fill"] or ()), d.get("fill_opacity"))] += 1
print("couleurs des traits du grand tableau :", dict(coul))
copie = pymupdf.open()
p2 = copie.new_page(width=page.rect.width, height=page.rect.height)
p2.show_pdf_page(p2.rect, doc, 58, clip=pymupdf.Rect(0, 440, page.rect.width, page.rect.height))
print("copie du bas, find_tables :", [(round(t.bbox[1]), t.row_count, t.col_count) for t in p2.find_tables().tables])
haut = pymupdf.open()
p3 = haut.new_page(width=page.rect.width, height=page.rect.height)
p3.show_pdf_page(p3.rect, doc, 58, clip=pymupdf.Rect(0, 0, page.rect.width, 440))
print("copie du haut, find_tables :", [(round(t.bbox[1]), t.row_count, t.col_count) for t in p3.find_tables().tables])
