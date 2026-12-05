"""Mesure jetable (critères : criteres_paddle.md). N'affiche que des comptes, jamais le texte."""
import difflib
import re
import sys
import time
from pathlib import Path

import pymupdf

PAGES = [4, 6, 7, 8, 31, 36, 53]
DPI = 200
TEXTE = {"text", "paragraph_title", "doc_title", "abstract", "content", "reference", "footnote", "header",
         "footer", "number", "aside_text", "vision_footnote", "figure_title", "table_title", "chart_title",
         "list", "formula_number", "algorithm"}
PERMIS = {"à", "a", "y"}

pdf, sortie = sys.argv[1], Path(sys.argv[2])
sortie.mkdir(exist_ok=True)
doc = pymupdf.open(pdf)

from paddleocr import PaddleOCR, PaddleOCRVL  # noqa: E402

t = time.perf_counter()
vl = PaddleOCRVL()
ocr = PaddleOCR(lang="fr", use_doc_orientation_classify=False, use_doc_unwarping=False,
                use_textline_orientation=False)
print(f"chargement des modèles : {time.perf_counter() - t:.0f} s", flush=True)


def mots(texte):
    texte = re.sub(r"[#*_|$`>\\]", " ", texte)
    return [m for m in (re.sub(r"^[^\w']+|[^\w']+$", "", w) for w in texte.split()) if m]


def isoles(ms):
    lettres = [m for m in ms if not m.isdigit()]
    seuls = [m for m in lettres if len(m) == 1 and m.isalpha() and m.lower() not in PERMIS]
    return len(seuls) / max(1, len(lettres))


def dans(b, w, h):
    x0, y0, x1, y1 = b
    return 0 <= x0 <= x1 <= w + 1 and 0 <= y0 <= y1 <= h + 1


def chevauchements(boites):
    n = 0
    for i in range(len(boites)):
        for j in range(i + 1, len(boites)):
            a, b = boites[i], boites[j]
            ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
            iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
            petit = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
            if petit > 0 and ix * iy > 0.2 * petit:
                n += 1
    return n


norm = str.lower
total = {"vl": 0.0, "ocr": 0.0}
for n in PAGES:
    page = doc[n - 1]
    img = sortie / f"p{n}.png"
    page.get_pixmap(dpi=DPI).save(img)

    t = time.perf_counter()
    r = list(vl.predict(str(img)))[0]
    t_vl = time.perf_counter() - t
    t = time.perf_counter()
    o = list(ocr.predict(str(img)))[0]
    t_ocr = time.perf_counter() - t
    total["vl"] += t_vl
    total["ocr"] += t_ocr

    j = r.json["res"] if "res" in r.json else r.json
    w, h = j["width"], j["height"]
    blocs = j["parsing_res_list"]
    q1_hors = sum(not dans(b["block_bbox"], w, h) for b in blocs)
    textes = [b for b in blocs if b["block_label"] in TEXTE and b["block_content"].strip()]
    vl_mots = [m for b in textes for m in mots(b["block_content"])]

    inv_mots = [wd[4] for wd in page.get_text("words")]
    inv_lignes = sum(1 for b in page.get_text("dict")["blocks"] if b["type"] == 0 for li in b["lines"]
                     if "".join(s["text"] for s in li["spans"]).strip())

    lignes = [(list(map(float, bx)), tx) for bx, tx in zip(o["rec_boxes"], o["rec_texts"], strict=True)
              if tx.strip()]
    q3_hors = sum(not dans(bx, w, h) for bx, _ in lignes)
    q3_chev = chevauchements([bx for bx, _ in lignes])

    # Q4 : rapprochement mot à mot, bloc par bloc
    trouves = attendus = sans_ligne = 0
    for b in textes:
        x0, y0, x1, y1 = b["block_bbox"]
        dedans = [(bx, tx) for bx, tx in lignes
                  if x0 - 5 <= (bx[0] + bx[2]) / 2 <= x1 + 5 and y0 - 5 <= (bx[1] + bx[3]) / 2 <= y1 + 5]
        dedans.sort(key=lambda e: (e[0][1], e[0][0]))
        a = [norm(m) for m in mots(b["block_content"])]
        c = [norm(m) for _, tx in dedans for m in mots(tx)]
        if not dedans:
            sans_ligne += 1
        sm = difflib.SequenceMatcher(None, a, c, autojunk=False)
        trouves += sum(bl.size for bl in sm.get_matching_blocks())
        attendus += len(a)

    labels = {}
    for b in blocs:
        labels[b["block_label"]] = labels.get(b["block_label"], 0) + 1
    print(f"p.{n}: VL {t_vl:.0f} s, OCR {t_ocr:.0f} s | Q1 blocs {len(blocs)} (texte {len(textes)}), hors page "
          f"{q1_hors}, types {labels} | Q2 isolés VL {isoles(vl_mots):.1%} ({len(vl_mots)} mots) vs invisible "
          f"{isoles(inv_mots):.1%} ({len(inv_mots)} mots) | Q3 lignes {len(lignes)}, hors page {q3_hors}, "
          f"chevauchements {q3_chev} | Q4 {trouves / max(1, attendus):.1%} des mots rapprochés, blocs sans ligne "
          f"{sans_ligne} | Q5 lignes PP-OCR {len(lignes)} vs invisible {inv_lignes} "
          f"({(len(lignes) - inv_lignes) / max(1, inv_lignes):+.0%})", flush=True)

print(f"temps moyen par page : VL {total['vl'] / len(PAGES):.0f} s, OCR {total['ocr'] / len(PAGES):.0f} s")
