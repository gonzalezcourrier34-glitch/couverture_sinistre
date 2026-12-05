"""Étape 3 : à quelle étape PaddleOCR-VL coupe ou double les tableaux ? Zones brutes de la mise en page
(layout_det_res : étiquette, score, cadre) comparées aux blocs rendus (parsing_res_list), et forme du HTML de chaque
tableau (rangées, cases). Images de chaque page avec les cadres, pour les regarder. Comptes et coordonnées seulement."""
import json
import os
import re
import sys
import time
from pathlib import Path

os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
import pymupdf  # noqa: E402
from paddleocr import PaddleOCRVL  # noqa: E402

images, sortie = Path(sys.argv[1]), Path(sys.argv[2])
sortie.mkdir(exist_ok=True)
vl = PaddleOCRVL()
brut = {}
for cle in sys.argv[3:]:
    img = images / f"m2_{cle}.png"
    t = time.perf_counter()
    r = list(vl.predict(str(img)))[0]
    duree = time.perf_counter() - t
    j = r.json["res"] if "res" in r.json else r.json
    zones = [{"etiquette": b["label"], "score": round(b["score"], 2), "cadre": [round(v) for v in b["coordinate"]]}
             for b in j.get("layout_det_res", {}).get("boxes", [])]
    blocs = [{"etiquette": b["block_label"], "cadre": [round(v) for v in b["block_bbox"]],
              "rangees": len(re.findall(r"<tr", b.get("block_content", ""))),
              "cases": len(re.findall(r"<t[dh][ >]", b.get("block_content", ""))),
              "fusions": len(re.findall(r"(?:col|row)span", b.get("block_content", "")))}
             for b in j["parsing_res_list"]]
    brut[cle] = {"duree": duree, "zones": zones, "blocs": blocs}
    print(f"\n{cle} ({duree:.0f} s) — zones de mise en page liées aux tableaux :")
    for z in zones:
        if z["etiquette"] in ("table", "table_title", "figure_title", "image", "chart", "text"):
            if z["etiquette"] != "text" or z["score"] < 0.6:
                print(f"   zone {z['etiquette']:12} score {z['score']:.2f} cadre {z['cadre']}")
    for b in blocs:
        if b["etiquette"] == "table":
            print(f"   bloc table cadre {b['cadre']} : {b['rangees']} rangées, {b['cases']} cases, {b['fusions']} fusions")
    pix = pymupdf.Pixmap(str(img))
    dessin = pymupdf.open()
    p = dessin.new_page(width=pix.width, height=pix.height)   # coordonnées en pixels, comme celles de VL
    p.insert_image(p.rect, pixmap=pix)
    for z in zones:
        if z["etiquette"] == "table":
            p.draw_rect(pymupdf.Rect(z["cadre"]), color=(1, 0, 0), width=4)
        elif z["etiquette"] in ("table_title", "figure_title"):
            p.draw_rect(pymupdf.Rect(z["cadre"]), color=(0, 0, 1), width=3)
    p.get_pixmap(dpi=36).save(sortie / f"{cle}_zones.png")
    (sortie / "brut.json").write_text(json.dumps(brut, indent=1), encoding="utf-8")
(sortie / "brut.json").write_text(json.dumps(brut, indent=1), encoding="utf-8")
