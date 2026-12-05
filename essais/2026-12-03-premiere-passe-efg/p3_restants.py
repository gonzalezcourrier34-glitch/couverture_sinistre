import sys, unicodedata
import pymupdf
from p3_corrige_e import illisible, compte
doc = pymupdf.open(sys.argv[1])
for page in doc:
    for b in page.get_text("rawdict")["blocks"]:
        if b["type"]:
            continue
        texte = " ".join("".join(c["c"] for s in l["spans"] for c in s["chars"]) for l in b["lines"])
        vis = sum(1 for ch in texte if not ch.isspace())
        if vis and compte(texte) / vis > 0.01:
            forme = "".join(f"[U+{ord(ch):04X}]" if illisible(ch) else ("_" if ch.isspace() else unicodedata.category(ch)[0])
                            for ch in texte)
            print(f"p.{page.number + 1} : {vis} caractères ; forme (L = lettre, _ = espace) : {[forme[max(0,m.start()-12):m.end()+12] for m in __import__("re").finditer(r"([U+[0-9A-F]{4}])+", forme)]}")
