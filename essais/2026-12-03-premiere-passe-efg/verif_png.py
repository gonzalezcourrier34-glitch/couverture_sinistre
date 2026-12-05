import sys
import pymupdf
for f in sys.argv[1:]:
    p = pymupdf.Pixmap(f)
    print(f.split("/")[-1], p.width, p.height, "canaux", p.n, "alpha", p.alpha)
