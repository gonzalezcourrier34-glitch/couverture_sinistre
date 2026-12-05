"""Où se trouve U+0007 dans E : entre quelles sortes de caractères. Catégories seulement, jamais le texte."""
import sys, unicodedata
from collections import Counter
import pymupdf
doc = pymupdf.open(sys.argv[1])
voisins, premiers = Counter(), []
for page in doc:
    for b in page.get_text("rawdict")["blocks"]:
        if b["type"]: continue
        for l in b["lines"]:
            cs = [c for s in l["spans"] for c in s["chars"]]
            t = "".join(c["c"] for c in cs)
            for i, ch in enumerate(t):
                if ch == "\x07":
                    av = unicodedata.category(t[i-1]) if i else "début"
                    ap = unicodedata.category(t[i+1]) if i + 1 < len(t) else "fin"
                    voisins[(av, ap)] += 1
                    if len(premiers) < 3:
                        premiers.append((page.number + 1, [round(v) for v in cs[i]["bbox"]]))
print("voisins (avant, après) :", voisins.most_common(8))
print("premiers : page, rectangle", premiers)
