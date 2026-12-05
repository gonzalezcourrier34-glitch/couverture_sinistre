import sys
import pymupdf
page = pymupdf.open(sys.argv[1])[0]
print("info :", [(i["xref"], [round(v, 1) for v in i["bbox"]], i["width"], i["height"]) for i in page.get_image_info(xrefs=True)])
print("dict :", [([round(v, 1) for v in b["bbox"]], b["width"], b["height"], b["ext"]) for b in page.get_text("dict")["blocks"] if b["type"] == 1])
