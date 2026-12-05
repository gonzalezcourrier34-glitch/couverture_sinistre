"""Partie 1 bis de criteres_structure.md : P1 à P4 réécrits, bloc par bloc, sur E, F, G (jamais vus).
N'affiche que des comptes, des numéros de page et des identifiants d'images, jamais le texte."""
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

contrats, verite_f, travail = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
travail.mkdir(exist_ok=True)
verite = json.loads(verite_f.read_text(encoding="utf-8"))


def invisible(span):
    return span["type"] == 3 or span.get("opacity", 1) == 0


def net(w):
    return re.sub(r"^[^\w]+|[^\w]+$", "", w)


ocr = None


def pp_ocr(page, nom):
    """Lignes de PP-OCR (rectangle en points, confiance), page entière à 200 dpi, une fois par page."""
    global ocr
    if ocr is None:
        from paddleocr import PaddleOCR
        ocr = PaddleOCR(lang="fr", use_doc_orientation_classify=False, use_doc_unwarping=False,
                        use_textline_orientation=False)
    img = travail / f"{nom}.png"
    page.get_pixmap(dpi=200).save(img)
    t = time.perf_counter()
    o = list(ocr.predict(str(img)))[0]
    duree = time.perf_counter() - t
    echelle = 72 / 200
    lignes = [(pymupdf.Rect(*(v * echelle for v in b)), s)
              for b, s, tx in zip(o["rec_boxes"], o["rec_scores"], o["rec_texts"], strict=True) if tx.strip()]
    return lignes, duree


total = Counter()
for lettre in "efg":
    doc = pymupdf.open(next(contrats.glob(f"assureur_{lettre}_*.pdf")))
    L = lettre.upper()
    scannees = set(verite["scannees"].get(L, []))
    masques = {x: m for p in doc for (x, m, *_) in p.get_images(full=True)}
    c, faux_blocs, images_vues, durees = Counter(), [], [], []
    for page in doc:
        n = page.number + 1
        spans = page.get_texttrace()
        inv_rects = [pymupdf.Rect(s["bbox"]) for s in spans if invisible(s)]
        nb_inv = sum(1 for s in spans if invisible(s) for ch in s["chars"] if not chr(ch[0]).isspace())
        mots = []
        for w in page.get_text("words"):
            r = pymupdf.Rect(w[:4])
            centre = pymupdf.Point((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2)
            if not any(ir.contains(centre) for ir in inv_rects):
                mots.append((r, centre, w[4], w[5]))
        p2 = nb_inv > 0
        c["pages"] += 1
        c["pages_P2"] += p2
        # Blocs de texte : P3 et P4.
        par_bloc = {}
        for r, centre, txt, b in mots:
            par_bloc.setdefault(b, []).append(txt)
        for b, txts in par_bloc.items():
            caracteres = [ch for t in txts for ch in t if not ch.isspace()]
            illisibles = sum(1 for ch in caracteres if ch == "�" or unicodedata.category(ch) in ("Co", "Cc"))
            p3 = bool(caracteres) and illisibles / len(caracteres) > 0.01
            seuls = [len(net(t)) == 1 and net(t).isalpha() for t in txts]
            en_suite, i = 0, 0
            while i < len(seuls):
                j = i
                while j < len(seuls) and seuls[j]:
                    j += 1
                if j - i >= 3:
                    en_suite += j - i
                i = max(j, i + 1)
            p4 = en_suite / len(txts) > 0.05
            c["blocs_texte"] += 1
            if (p3 or p4) and n not in scannees:
                faux_blocs.append((n, "P3" if p3 else "P4"))
        # Images : P1.
        lignes = None
        en_ligne = 0
        for im in page.get_image_info(xrefs=True):
            r = pymupdf.Rect(im["bbox"]) & page.rect
            if r.is_empty or r.get_area() <= 0:
                continue
            x = im["xref"]
            if x:
                ident = f"{L}-{x}"
            else:
                en_ligne += 1
                ident = f"{L}-p{n}-en-ligne-{en_ligne}"
            a_texte = verite["images"].get(ident)
            if a_texte is None:
                raise SystemExit(f"{ident} absente de la vérité")
            recouverte = any(r.contains(ce) for _, ce, _, _ in mots)
            reconnue = False
            if not recouverte:
                if lignes is None:
                    lignes, d = pp_ocr(page, f"{lettre}-{n}")
                    durees.append(d)
                reconnue = any(s >= 0.60 and r.contains(pymupdf.Point((lr.x0 + lr.x1) / 2, (lr.y0 + lr.y1) / 2))
                               for lr, s in lignes)
            images_vues.append((ident, n, a_texte, recouverte, reconnue))
    print(f"\n{L} : {c['pages']} pages, {c['blocs_texte']} blocs de texte, pages P2 : {c['pages_P2']}")
    print(f"  blocs natifs envoyés en reconnaissance : {len(faux_blocs)} {Counter(k for _, k in faux_blocs)}"
          f" pages {sorted({p for p, _ in faux_blocs})}")
    avec = [v for v in images_vues if v[2] == "texte"]
    sans = [v for v in images_vues if v[2] == "sans"]
    manquees = [v for v in avec if not v[4]]
    fausses = [v for v in sans if v[4]]
    print(f"  placements d'images avec texte : {len(avec)}, reconnus {len(avec) - len(manquees)}, manqués "
          f"{[(i, p, 'texte visible par-dessus' if rec else 'PP-OCR sans ligne ≥ 0,60') for i, p, _, rec, _ in manquees]}")
    print(f"  placements d'images sans texte : {len(sans)}, reconnus à tort {len(fausses)} "
          f"{Counter(i for i, *_ in fausses)} ; recouverts de texte (PP-OCR non lancé) "
          f"{sum(1 for v in sans if v[3])}")
    if durees:
        print(f"  PP-OCR : {len(durees)} pages lues, {sum(durees):.0f} s en tout, {sum(durees) / len(durees):.1f} s/page")
    total["faux_blocs"] += len(faux_blocs)
    total["avec"] += len(avec)
    total["manquees"] += len(manquees)
    total["sans"] += len(sans)
    total["fausses"] += len(fausses)
    total["scannees_manquees"] += 0
part = total["fausses"] / max(1, total["sans"])
print("\nCritères :")
print(f"  1. blocs natifs envoyés : {total['faux_blocs']} (attendu 0) -> {'ok' if total['faux_blocs'] == 0 else 'ÉCHEC'}")
print("  2. pages scannées : aucune dans la vérité, critère non mis à l'épreuve")
print(f"  3. images avec texte manquées : {total['manquees']} sur {total['avec']} (attendu 0) -> "
      f"{'ok' if total['manquees'] == 0 else 'ÉCHEC'}")
print(f"  4. images sans texte reconnues : {total['fausses']} sur {total['sans']} ({part:.1%}, au plus 5 %) -> "
      f"{'ok' if part <= 0.05 else 'ÉCHEC'}")
