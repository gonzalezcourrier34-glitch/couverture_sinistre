import sys
import pymupdf
print("TEXTFLAGS_WORDS", getattr(pymupdf, "TEXTFLAGS_WORDS", None), "TEXTFLAGS_RAWDICT", getattr(pymupdf, "TEXTFLAGS_RAWDICT", None))
doc = pymupdf.open(sys.argv[1])
ecarts = 0
for page in doc:
    blocs = {b["number"]: pymupdf.Rect(b["bbox"]) for b in page.get_text("rawdict", flags=pymupdf.TEXTFLAGS_WORDS)["blocks"] if b["type"] == 0}
    for w in page.get_text("words"):
        r = pymupdf.Rect(w[:4])
        c = pymupdf.Point((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2)
        if w[5] not in blocs or not (blocs[w[5]] + (-1, -1, 1, 1)).contains(c):
            ecarts += 1
print("mots hors de leur bloc :", ecarts)
