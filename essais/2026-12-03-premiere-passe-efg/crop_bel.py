import sys
import pymupdf
doc = pymupdf.open(sys.argv[1])
doc[1].get_pixmap(clip=pymupdf.Rect(70, 88, 200, 110), dpi=300).save(sys.argv[2])
