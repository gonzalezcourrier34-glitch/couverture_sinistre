"""Vérification de la première passe, deuxième série (criteres_verification_2.md) : H, I, J.
Calcule P1 à P4 bloc par bloc ; rend les critères 2, 3, 4 ; prépare la liste à l'aveugle pour le critère 1.
N'affiche que des comptes, des numéros de page et des identifiants, jamais le texte."""
import json
import os
import random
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
GRAINE = 20261204


def invisible(span):
    return span["type"] == 3 or span.get("opacity", 1) == 0


def illisible(ch):
    """Co, Cc sauf les blancs, U+FFFD ; ni Cf, ni Cn, ni Cs (SCHEMA.md, P3)."""
    return ch == "�" or (unicodedata.category(ch) in ("Co", "Cc") and not ch.isspace())


def p3_comptes(texte):
    n, i = 0, 0
    while i < len(texte):
        if not illisible(texte[i]):
            i += 1
            continue
        j = i
        while j < len(texte) and illisible(texte[j]):
            j += 1
        av = texte[i - 1] if i else " "
        ap = texte[j] if j < len(texte) else " "
        if j - i >= 3 or (not av.isspace() and not ap.isspace()):
            n += j - i
        else:
            n += sum(1 for ch in texte[i:j] if ch == "�")
        i = j
    return n


def net(w):
    return re.sub(r"^[^\w]+|[^\w]+$", "", w)


def p4_part(mots):
    seuls = [len(net(t)) == 1 and net(t).isalpha() for t in mots]
    en_suite, i = 0, 0
    while i < len(seuls):
        j = i
        while j < len(seuls) and seuls[j]:
            j += 1
        if j - i >= 3:
            en_suite += j - i
        i = max(j, i + 1)
    return en_suite / len(mots) if mots else 0.0


ocr = None


def pp_ocr(page, nom):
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
    e = 72 / 200
    return [(pymupdf.Rect(*(v * e for v in b)), s)
            for b, s, tx in zip(o["rec_boxes"], o["rec_scores"], o["rec_texts"], strict=True) if tx.strip()], duree


blocs_tous = []          # (id, lettre, page, numéro de bloc, rectangle, déclenché par)
total = Counter()
for lettre in "hij":
    doc = pymupdf.open(next(contrats.glob(f"assureur_{lettre}_*.pdf")))
    L = lettre.upper()
    scannees = set(verite["scannees"].get(L, []))
    c, images_vues, durees, decideurs = Counter(), [], [], Counter()
    for page in doc:
        n = page.number + 1
        spans = page.get_texttrace()
        inv_rects = [pymupdf.Rect(s["bbox"]) for s in spans if invisible(s)]
        nb_inv = sum(1 for s in spans if invisible(s) for ch in s["chars"] if not chr(ch[0]).isspace())

        def cache(r):
            centre = pymupdf.Point((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2)
            return any(ir.contains(centre) for ir in inv_rects), centre

        p2 = nb_inv > 0
        c["pages"] += 1
        if p2:
            decideurs["P2 (page)"] += 1
        mots = []
        for w in page.get_text("words"):
            inv, centre = cache(pymupdf.Rect(w[:4]))
            if not inv:
                mots.append((centre, w[4], w[5]))
        par_bloc = {}
        for _, t, b in mots:
            par_bloc.setdefault(b, []).append(t)
        for b in page.get_text("rawdict", flags=pymupdf.TEXTFLAGS_WORDS)["blocks"]:
            if b["type"] != 0:
                continue
            lignes = []
            for li in b["lines"]:
                lignes.append("".join(ch["c"] for s in li["spans"] for ch in s["chars"]
                                      if not cache(pymupdf.Rect(ch["bbox"]))[0]))
            texte = " ".join(lignes)
            visibles = sum(1 for ch in texte if not ch.isspace())
            if not visibles:
                continue
            p3 = p3_comptes(texte) / visibles > 0.01
            p4 = p4_part(par_bloc.get(b["number"], [])) > 0.05
            decide = "P2" if p2 else "P3" if p3 else "P4" if p4 else None
            c["blocs_texte"] += 1
            if decide in ("P3", "P4"):
                decideurs[decide] += 1
            blocs_tous.append({"lettre": L, "page": n, "numero": b["number"], "rect": list(b["bbox"]),
                               "declenche": decide, "scannee": n in scannees})
        lignes_ocr = None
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
            recouverte = any(r.contains(ce) for ce, _, _ in mots)
            reconnue = False
            if not recouverte:
                if lignes_ocr is None:
                    lignes_ocr, d = pp_ocr(page, f"{lettre}-{n}")
                    durees.append(d)
                reconnue = any(s >= 0.60 and r.contains(pymupdf.Point((lr.x0 + lr.x1) / 2, (lr.y0 + lr.y1) / 2))
                               for lr, s in lignes_ocr)
            if reconnue:
                decideurs["P1 (image)"] += 1
            images_vues.append((ident, n, a_texte, recouverte, reconnue))
    avec = [v for v in images_vues if v[2] == "texte"]
    sans = [v for v in images_vues if v[2] == "sans"]
    manquees = [v for v in avec if not v[4]]
    fausses = [v for v in sans if v[4]]
    print(f"\n{L} : {c['pages']} pages, {c['blocs_texte']} blocs de texte ; décisions : {dict(decideurs)}")
    print(f"  placements d'images avec texte : {len(avec)}, reconnus {len(avec) - len(manquees)}, manqués "
          f"{len(manquees)} {Counter((i, 'recouverte de texte' if rec else 'PP-OCR sans ligne >= 0,60') for i, _, _, rec, _ in manquees)}")
    print(f"  placements d'images sans texte : {len(sans)}, reconnus à tort {len(fausses)} "
          f"{dict(Counter(i for i, *_ in fausses))} ; recouverts (PP-OCR non lancé) {sum(1 for v in sans if v[3])}")
    if durees:
        print(f"  PP-OCR : {len(durees)} pages, {sum(durees):.0f} s, {sum(durees) / len(durees):.1f} s/page")
    total["avec"] += len(avec)
    total["manquees"] += len(manquees)
    total["sans"] += len(sans)
    total["fausses"] += len(fausses)
    total["images_fausses"] += len({i for i, *_ in fausses})

# Critères 2, 3, 4.
print("\nCritères :")
print("  1. blocs natifs propres envoyés : après ton jugement à l'aveugle")
print("  2. non mis à l'épreuve dans cette série : aucun PDF scanné ajouté. Il reste ouvert (non testé).")
print(f"  3. images avec texte manquées : {total['manquees']} sur {total['avec']} placements (attendu 0) -> "
      f"{'ok' if total['manquees'] == 0 else 'ÉCHEC'}")
s, f = total["sans"], total["fausses"]
ok4 = f <= 1 if s < 20 else f / max(1, s) <= 0.05
print(f"  4. images sans texte reconnues : {f} sur {s} placements ({f / max(1, s):.1%}) ; "
      f"{total['images_fausses']} images différentes -> {'ok' if ok4 else 'ÉCHEC'}")

# Liste à l'aveugle pour le critère 1.
natifs = [b for b in blocs_tous if not b["scannee"]]
declenches = [b for b in natifs if b["declenche"] in ("P3", "P4")]
autres = [b for b in natifs if b["declenche"] is None]
rnd = random.Random(GRAINE)
tirage = rnd.sample(autres, min(len(autres), max(30, len(declenches))))
liste = declenches + tirage
rnd.shuffle(liste)
for k, b in enumerate(liste, start=1):
    b["id"] = f"B{k:03d}"
(travail / "liste_aveugle.json").write_text(json.dumps(liste, indent=1), encoding="utf-8")
print(f"\nListe à l'aveugle : {len(liste)} blocs ({len(declenches)} déclenchés par P3 ou P4, {len(tirage)} tirés "
      f"au hasard parmi {len(autres)} non déclenchés) -> {travail / 'liste_aveugle.json'}")
