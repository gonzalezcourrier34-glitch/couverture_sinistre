"""Mesure jetable des réglages R0, R1, R2 (criteres_reglages.md) sur les 30 pages natives tirées (tirage_pages.json).
La vérité est le texte natif du PDF. N'affiche que des comptes et des pourcentages, jamais le texte."""
import json
import re
import sys
import time
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import pymupdf

dossier, sortie = Path(sys.argv[1]), Path(sys.argv[2])
sortie.mkdir(exist_ok=True)
tirage = json.loads(Path("tirage_pages.json").read_text(encoding="utf-8"))["pages"]
TEXTE = {"text", "paragraph_title", "doc_title", "abstract", "content", "reference", "footnote", "header",
         "footer", "number", "aside_text", "vision_footnote", "figure_title", "table_title", "chart_title",
         "list", "formula_number", "algorithm", "table"}

from paddleocr import PaddleOCR, PaddleOCRVL  # noqa: E402

vl = PaddleOCRVL()
ocr = {False: PaddleOCR(lang="fr", use_doc_orientation_classify=False, use_doc_unwarping=False,
                        use_textline_orientation=False),
       True: PaddleOCR(lang="fr", use_doc_orientation_classify=False, use_doc_unwarping=False,
                       use_textline_orientation=True)}


def typo(w):
    return unicodedata.normalize("NFKC", w).replace("’", "'").replace("‘", "'")


def mots(texte):
    texte = re.sub(r"<[^>]+>", " ", texte)
    texte = re.sub(r"[#*_|$`>\\]", " ", texte)
    return [typo(m) for m in (re.sub(r"^[^\w'’]+|[^\w'’]+$", "", w) for w in texte.split()) if m]


def sans_accent(w):
    return "".join(c for c in unicodedata.normalize("NFD", w) if not unicodedata.combining(c))


def erreurs(verite, lu):
    v, l_ = Counter(verite), Counter(lu)
    manques, trop = v - l_, l_ - v
    accents = sum((Counter(sans_accent(w) for w in manques.elements())
                   & Counter(sans_accent(w) for w in trop.elements())).values()) * 2
    return sum(manques.values()), sum(trop.values()), accents


REGLAGES = {"R0": (200, False), "R1": (200, True), "R2": (300, False)}
cumul = {r: defaultdict(Counter) for r in REGLAGES}    # réglage -> outil -> compteurs
par_pdf = {r: defaultdict(Counter) for r in REGLAGES}  # réglage -> pdf -> compteurs (somme des deux outils)
brut = []
for nom, pages in tirage.items():
    doc = pymupdf.open(dossier / f"{nom}.pdf")
    for n in pages:
        page = doc[n - 1]
        natifs = [(pymupdf.Rect(w[:4]), m) for w in page.get_text("words") for m in mots(w[4])]
        verite = [m for _, m in natifs]
        vl_par_dpi = {}
        for reglage, (dpi, orientation) in REGLAGES.items():
            img = sortie / f"{nom[:10]}_p{n}_{dpi}.png"
            if not img.exists():
                page.get_pixmap(dpi=dpi).save(img)
            echelle = 72 / dpi
            if dpi not in vl_par_dpi:
                t = time.perf_counter()
                r = list(vl.predict(str(img)))[0]
                duree_vl = time.perf_counter() - t
                j = r.json["res"] if "res" in r.json else r.json
                lu_vl = [m for b in j["parsing_res_list"] if b["block_label"] in TEXTE
                         for m in mots(b["block_content"])]
                vl_par_dpi[dpi] = (lu_vl, duree_vl)
            lu_vl, duree_vl = vl_par_dpi[dpi]
            t = time.perf_counter()
            o = list(ocr[orientation].predict(str(img)))[0]
            duree_ocr = time.perf_counter() - t
            lignes = [(pymupdf.Rect(*(v * echelle for v in bx)), mots(tx))
                      for bx, tx in zip(o["rec_boxes"], o["rec_texts"], strict=True) if tx.strip()]
            lu_ocr = [m for _, ms in lignes for m in ms]
            justes = 0
            for rect, ms in lignes:
                dedans = sorted([(r_.x0, m) for r_, m in natifs
                                 if rect.contains(pymupdf.Point((r_.x0 + r_.x1) / 2, (r_.y0 + r_.y1) / 2))])
                justes += [m for _, m in dedans] == ms
            for outil, lu in (("paddleocr_vl", lu_vl), ("pp_ocr", lu_ocr)):
                manques, trop, accents = erreurs(verite, lu)
                c = cumul[reglage][outil]
                c["natifs"] += len(verite)
                c["manques"] += manques
                c["trop"] += trop
                c["accents"] += accents
                par_pdf[reglage][nom]["natifs"] += len(verite)
                par_pdf[reglage][nom][f"err_{outil}"] += manques + trop
            cumul[reglage]["pp_ocr"]["lignes"] += len(lignes)
            cumul[reglage]["pp_ocr"]["lignes_justes"] += justes
            cumul[reglage]["paddleocr_vl"]["duree"] += duree_vl
            cumul[reglage]["pp_ocr"]["duree"] += duree_ocr
            cumul[reglage]["pp_ocr"]["pages"] += 1
            brut.append({"pdf": nom, "page": n, "reglage": reglage, "duree_vl": duree_vl, "duree_ocr": duree_ocr,
                         "natifs": len(verite), "lignes": len(lignes), "lignes_justes": justes})
        print(f"{nom[:12]} p.{n} : fait", flush=True)

(sortie / "brut.json").write_text(json.dumps(brut, indent=1), encoding="utf-8")
print("\nRésultats (30 pages) :")
for reglage, (dpi, orientation) in REGLAGES.items():
    pages = cumul[reglage]["pp_ocr"]["pages"]
    for outil in ("paddleocr_vl", "pp_ocr"):
        c = cumul[reglage][outil]
        err = (c["manques"] + c["trop"]) / c["natifs"]
        ligne = (f"  {reglage} ({dpi} dpi, orientation {'oui' if orientation else 'non'}) {outil:13} erreurs {err:6.2%}"
                 f" (manqués {c['manques']}, en trop {c['trop']}, dont accents {c['accents']}, sur {c['natifs']} mots)")
        if outil == "pp_ocr":
            ligne += f" | M3 lignes justes {c['lignes_justes'] / max(1, c['lignes']):.1%} ({c['lignes']} lignes)"
        dvl = cumul[reglage]["paddleocr_vl"]["duree"] / pages
        docr = cumul[reglage]["pp_ocr"]["duree"] / pages
        ligne += f" | durée {dvl if outil == 'paddleocr_vl' else docr:.1f} s/page"
        print(ligne)
print("\nPar PDF (erreurs PaddleOCR-VL / PP-OCR) :")
for reglage in REGLAGES:
    print("  " + reglage + " : " + " ; ".join(
        f"{nom[:12]} {c['err_paddleocr_vl'] / c['natifs']:.2%} / {c['err_pp_ocr'] / c['natifs']:.2%}"
        for nom, c in par_pdf[reglage].items()))
