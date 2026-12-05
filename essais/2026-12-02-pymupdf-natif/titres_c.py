import sys
import pymupdf
doc = pymupdf.open(sys.argv[1])
for n in (4, 6, 8, 31, 36, 53):
    lignes = [l.replace(" ", "") for l in doc[n - 1].get_text().splitlines() if l.strip()]
    print(n, "|", " / ".join(lignes[1:6])[:220])
