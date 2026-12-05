"""Sonde jetable : forme des réponses PaddleOCR-VL et PP-OCR sur une page. N'affiche que des clés et des comptes."""
import json
import sys
import time
from pathlib import Path

import pymupdf

pdf, sortie = sys.argv[1], Path(sys.argv[2])
sortie.mkdir(exist_ok=True)
doc = pymupdf.open(pdf)
img = sortie / "p4.png"
doc[3].get_pixmap(dpi=200).save(img)

from paddleocr import PaddleOCR, PaddleOCRVL  # noqa: E402


def forme(o, prof=0):
    if isinstance(o, dict):
        return {k: forme(v, prof + 1) for k, v in o.items()} if prof < 3 else "dict"
    if isinstance(o, list):
        return [f"list[{len(o)}]", forme(o[0], prof + 1) if o else None]
    return type(o).__name__


t = time.perf_counter()
vl = PaddleOCRVL()
print("chargement VL", round(time.perf_counter() - t, 1), "s")
t = time.perf_counter()
res = list(vl.predict(str(img)))
print("VL page", round(time.perf_counter() - t, 1), "s")
res[0].save_to_json(str(sortie))
j = json.loads(next(sortie.glob("*p4*.json")).read_text(encoding="utf-8"))
print(json.dumps(forme(j), indent=1)[:3000])

t = time.perf_counter()
ocr = PaddleOCR(lang="fr", use_doc_orientation_classify=False, use_doc_unwarping=False, use_textline_orientation=False)
print("chargement OCR", round(time.perf_counter() - t, 1), "s")
t = time.perf_counter()
r = list(ocr.predict(str(img)))
print("OCR page", round(time.perf_counter() - t, 1), "s")
print(sorted(r[0].keys()) if hasattr(r[0], "keys") else type(r[0]))
print("lignes", len(r[0]["rec_texts"]), "boxes", getattr(r[0]["rec_boxes"], "shape", None))
