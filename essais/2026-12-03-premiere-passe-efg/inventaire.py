import sys
from pathlib import Path
import pymupdf
for p in sorted(Path(sys.argv[1]).glob("assureur_[efg]_*.pdf")):
    doc = pymupdf.open(p)
    placements, xrefs = 0, set()
    for page in doc:
        for im in page.get_image_info(xrefs=True):
            r = pymupdf.Rect(im["bbox"]) & page.rect
            if not r.is_empty and r.get_area() > 0:
                placements += 1
                xrefs.add(im["xref"])
    print(p.name, "| pages", len(doc), "| placements d'images", placements, "| images différentes", len(xrefs))
