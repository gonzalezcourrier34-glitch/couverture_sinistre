import sys
import pymupdf
doc = pymupdf.open(sys.argv[1])
page = doc[111]
print("page", page.rect, "rotation", page.rotation)
print("get_image_info:")
for im in page.get_image_info(xrefs=True):
    print("  xref", im["xref"], "bbox", [round(v, 1) for v in im["bbox"]], "w×h", im["width"], im["height"],
          "transform", [round(v, 2) for v in im["transform"]], "has-mask", im.get("has-mask"))
print("get_images:", page.get_images(full=True))
print("blocs image (dict):")
for b in page.get_text("dict")["blocks"]:
    if b["type"] == 1:
        print("  bbox", [round(v, 1) for v in b["bbox"]], "w×h", b["width"], b["height"], "ext", b["ext"],
              "mask", b.get("mask") is not None)
# toutes les images sans xref dans le document
n0 = sum(1 for p in doc for im in p.get_image_info(xrefs=True) if im["xref"] == 0)
print("placements sans xref (images en ligne) dans tout le PDF :", n0)
