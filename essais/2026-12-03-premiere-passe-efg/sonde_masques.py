import sys
from pathlib import Path
import pymupdf
for lettre in "efg":
    doc = pymupdf.open(next(Path(sys.argv[1]).glob(f"assureur_{lettre}_*.pdf")))
    vus = set()
    for page in doc:
        for (xref, smask, w, h, bpc, cs, *_ ) in page.get_images(full=True):
            if xref in vus: continue
            vus.add(xref)
            info = [i for i in page.get_image_info(xrefs=True) if i["xref"] == xref][0]
            b = pymupdf.Rect(info["bbox"])
            print(lettre.upper(), xref, "pixels", w, h, "masque", smask, "espace", cs, "points", round(b.width, 1), round(b.height, 1))
