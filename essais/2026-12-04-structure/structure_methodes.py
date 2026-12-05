"""Mesure de structure (criteres_structure.md, version 2) : lance M1 (PyMuPDF) ou M2 (PaddleOCR-VL) sur les pages
tirées (tirage_structure.json), et garde les blocs dans un fichier JSON du dossier de travail.
N'affiche que des comptes et des durées, jamais le texte. Usage : structure_methodes.py m1|m2 contrats tirage sortie"""
import json
import os
import re
import sys
import time
import unicodedata
from collections import Counter
from pathlib import Path

os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
import pymupdf  # noqa: E402

methode, contrats, tirage_f, sortie = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
sortie.mkdir(exist_ok=True)
tirage = json.loads(tirage_f.read_text(encoding="utf-8"))
natives = [(L, p) for g in ("natives", "tableaux") for L, ps in tirage[g].items() for p in ps]
scannees = [(L, p) for L, ps in tirage["scannees"].items() for p in ps]
docs = {}


def doc(L):
    if L not in docs:
        docs[L] = pymupdf.open(next(contrats.glob(f"assureur_{L.lower()}_*.pdf")))
    return docs[L]


def signature(t):
    """Texte sans les chiffres, ni accents, ni casse, ni espaces en trop (règle de l'ancien chargement.py)."""
    t = "".join(c for c in unicodedata.normalize("NFKD", t.lower()) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"\d+", "#", t)).strip()


def texte_bloc(b):
    return "\n".join("".join(s["text"] for s in li["spans"]) for li in b["lines"])


def bords(d):
    """Signatures des blocs de texte dans les 8 % du haut ou du bas, sur au moins 40 % des pages du PDF."""
    compte = Counter()
    for page in d:
        h = page.rect.height
        vues = {signature(texte_bloc(b)) for b in page.get_text("dict")["blocks"]
                if b["type"] == 0 and (b["bbox"][3] <= 0.08 * h or b["bbox"][1] >= 0.92 * h)}
        compte.update(v for v in vues if v)
    return {s for s, k in compte.items() if k >= 0.4 * len(d)}


def m1(L, p, repetes):
    page = doc(L)[p - 1]
    h = page.rect.height
    tables = list(page.find_tables().tables)
    rects_t = [pymupdf.Rect(t.bbox) for t in tables]
    blocs, places = [], set()
    for b in page.get_text("dict")["blocks"]:
        r = pymupdf.Rect(b["bbox"])
        if b["type"] == 0:
            centre = pymupdf.Point((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2)
            k = next((i for i, rt in enumerate(rects_t) if rt.contains(centre)), None)
            if k is not None:
                if k not in places:      # le tableau prend la place de son premier bloc
                    places.add(k)
                    blocs.append(("tableau", k))
                continue
            t = texte_bloc(b)
            haut_bas = r.y1 <= 0.08 * h or r.y0 >= 0.92 * h
            zone = ("en-tête" if r.y1 <= 0.08 * h else "pied") if haut_bas and signature(t) in repetes else "corps"
            blocs.append({"type": "texte", "zone": zone, "rect": list(r), "texte": t})
        else:
            blocs.append({"type": "image", "zone": "corps", "rect": list(r)})
    sortie_blocs = []
    for b in blocs:
        if isinstance(b, tuple):
            t = tables[b[1]]
            b = {"type": "tableau", "zone": "corps", "rect": list(t.bbox), "grille": t.extract()}
        sortie_blocs.append(b)
    for k, t in enumerate(tables):   # tableau sans bloc de texte dedans : rangé selon sa hauteur
        if k not in places:
            b = {"type": "tableau", "zone": "corps", "rect": list(t.bbox), "grille": t.extract()}
            i = next((i for i, x in enumerate(sortie_blocs) if x["rect"][1] > t.bbox[1]), len(sortie_blocs))
            sortie_blocs.insert(i, b)
    return sortie_blocs


ETIQUETTES = {"header": ("texte", "en-tête"), "footer": ("texte", "pied"), "number": ("texte", "pied"),
              "table": ("tableau", "corps"), "image": ("image", "corps"), "chart": ("image", "corps")}

resultats, durees = {}, {}
if methode == "m1":
    repetes = {L: bords(doc(L)) for L in {L for L, _ in natives}}
    for L, p in natives:
        t = time.perf_counter()
        resultats[f"{L}-{p}"] = m1(L, p, repetes[L])
        durees[f"{L}-{p}"] = time.perf_counter() - t
else:
    from paddleocr import PaddleOCRVL
    vl = PaddleOCRVL()
    for L, p in natives + scannees:
        img = sortie / f"m2_{L}-{p}.png"
        doc(L)[p - 1].get_pixmap(dpi=200).save(img)
        t = time.perf_counter()
        r = list(vl.predict(str(img)))[0]
        durees[f"{L}-{p}"] = time.perf_counter() - t
        j = r.json["res"] if "res" in r.json else r.json
        e = 72 / 200
        blocs = []
        for b in j["parsing_res_list"]:
            type_bloc, zone = ETIQUETTES.get(b["block_label"], ("texte", "corps"))
            blocs.append({"type": type_bloc, "zone": zone, "etiquette": b["block_label"],
                          "rect": [v * e for v in b["block_bbox"]], "texte": b.get("block_content", "")})
        resultats[f"{L}-{p}"] = blocs
        print(f"{L}-{p} : {durees[f'{L}-{p}']:.0f} s", flush=True)

(sortie / f"{methode}.json").write_text(json.dumps({"blocs": resultats, "durees": durees}, ensure_ascii=False, indent=1),
                                        encoding="utf-8")
n = sum(len(v) for v in resultats.values())
types = Counter(b["type"] for v in resultats.values() for b in v)
print(f"{methode.upper()} : {len(resultats)} pages, {n} blocs {dict(types)} ; durée {sum(durees.values()):.0f} s, "
      f"{sum(durees.values()) / len(durees):.1f} s/page")
