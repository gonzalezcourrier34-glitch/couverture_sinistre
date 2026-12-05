import sys
import pymupdf
doc = pymupdf.open(sys.argv[1])
for n in (4, 7):
    page = doc[n - 1]
    for im in page.get_image_info(xrefs=True):
        print(f"p.{n} image {im['width']}x{im['height']} px, bbox {[round(v) for v in im['bbox']]}, page {page.rect}")
    invisibles = [s for s in page.get_texttrace() if s["type"] == 3]
    print(f"p.{n} polices du texte invisible : {sorted({s['font'] for s in invisibles})}")
    print(f"p.{n} texte (début) : {page.get_text()[:300]!r}")
    page.get_pixmap(dpi=60).save(f"{sys.argv[2]}/c_p{n}.png")
