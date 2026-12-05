"""D-20 : la page sans cadre, et une copie avec les cadres de VL en trait fin pointillé, décalés hors du tableau."""
import json, sys
from pathlib import Path
import pymupdf
pdf, sortie = Path(sys.argv[1]), Path(sys.argv[2])
page = pymupdf.open(pdf)[19]
page.get_pixmap(dpi=130).save(sortie / "D-20_propre.png")
brut = json.loads((sortie / "brut.json").read_text(encoding="utf-8"))["D-20"]
k = 72 / 200  # pixels à 200 dpi -> points
for z in brut["zones"]:
    if z["etiquette"] == "table":
        r = pymupdf.Rect([v * k for v in z["cadre"]])
        print("zone table", z["score"], [round(v) for v in r])
        page.draw_rect(r + (-4, -4, 4, 4), color=(1, 0, 0), width=0.6, dashes="[3 3] 0")
page.get_pixmap(dpi=130).save(sortie / "D-20_cadres_fins.png")
