import sys
from collections import Counter
import pymupdf
doc = pymupdf.open(sys.argv[1])
polices, vus = Counter(), 0
for page in doc:
    for b in page.get_text("rawdict", flags=pymupdf.TEXTFLAGS_WORDS)["blocks"]:
        if b["type"]:
            continue
        for li in b["lines"]:
            for s in li["spans"]:
                for ch in s["chars"]:
                    if ch["c"] == "":
                        polices[(s["font"], round(s["size"], 1))] += 1
                        if vus < 2:
                            r = pymupdf.Rect(ch["bbox"]) + (-40, -4, 40, 4)
                            page.get_pixmap(clip=r, dpi=400).save(f"{sys.argv[2]}/f0eb_{vus}.png")
                            print("page", page.number + 1, "largeur du caractère", round(ch["bbox"][2] - ch["bbox"][0], 2))
                            vus += 1
print("polices :", polices.most_common(4))
