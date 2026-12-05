"""Diagnostic jetable de Q4 (criteres_paddle.md) : pourquoi des mots de PaddleOCR-VL ne sont pas rapprochés des lignes
PP-OCR de leur bloc. Même rapprochement que mesure_paddle.py ; n'affiche que des comptes, jamais le texte.

Chaque mot non rapproché est classé, dans cet ordre :
  balise    : morceau de HTML ou de LaTeX (tableau, formule) rendu par PaddleOCR-VL, absent de l'image
  coupure   : mot coupé en fin de ligne chez PP-OCR (« résul- » + « tant ») et recollé chez PaddleOCR-VL
  variante  : retrouvé dans le bloc après normalisation (apostrophe ’/', ligatures, accents, NFKC)
  ordre     : présent tel quel dans le bloc, mais pas dans le même ordre (colonnes, lignes mal rangées)
  autre_bloc: présent dans les lignes PP-OCR de la page, mais rattachées à un autre bloc
  absent    : introuvable dans les lignes PP-OCR de la page (vrai désaccord de lecture)
"""
import difflib
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import pymupdf

PAGES = [4, 6, 7, 8, 31, 36, 53]
DPI = 200
TEXTE = {"text", "paragraph_title", "doc_title", "abstract", "content", "reference", "footnote", "header",
         "footer", "number", "aside_text", "vision_footnote", "figure_title", "table_title", "chart_title",
         "list", "formula_number", "algorithm"}   # mêmes types que mesure_paddle.py : les pourcentages se comparent
CAUSES = ["balise", "coupure", "variante", "ordre", "autre_bloc", "absent"]

pdf, sortie = sys.argv[1], Path(sys.argv[2])
sortie.mkdir(exist_ok=True)
doc = pymupdf.open(pdf)

from paddleocr import PaddleOCR, PaddleOCRVL  # noqa: E402

vl = PaddleOCRVL()
ocr = PaddleOCR(lang="fr", use_doc_orientation_classify=False, use_doc_unwarping=False,
                use_textline_orientation=False)


def mots(texte):
    texte = re.sub(r"[#*_|$`>\\]", " ", texte)
    return [m for m in (re.sub(r"^[^\w']+|[^\w']+$", "", w) for w in texte.split()) if m]


def normal(m):
    m = unicodedata.normalize("NFKC", m).replace("’", "'").replace("‘", "'").lower()
    return "".join(c for c in unicodedata.normalize("NFD", m) if not unicodedata.combining(c))


def est_balise(brut):
    return bool(re.search(r"</?(table|tr|td|th|thead|tbody|br|sup|sub)\b|^\\|\\(frac|text|mathrm)", brut))


total_page = {}
par_label = defaultdict(Counter)        # label -> {attendus, trouves}
par_cause = defaultdict(Counter)        # page -> cause -> nombre
cause_label = defaultdict(Counter)      # label -> cause -> nombre
for n in PAGES:
    img = sortie / f"p{n}.png"
    doc[n - 1].get_pixmap(dpi=DPI).save(img)
    r = list(vl.predict(str(img)))[0]
    o = list(ocr.predict(str(img)))[0]
    j = r.json["res"] if "res" in r.json else r.json
    (sortie / f"p{n}_vl.json").write_text(json.dumps(j, ensure_ascii=False), encoding="utf-8")
    lignes = [(list(map(float, bx)), tx) for bx, tx in zip(o["rec_boxes"], o["rec_texts"], strict=True)
              if tx.strip()]
    page_mots = [m.lower() for _, tx in lignes for m in mots(tx)]
    page_norm = {normal(m) for m in page_mots}
    att = tro = 0
    for b in j["parsing_res_list"]:
        if b["block_label"] not in TEXTE or not b["block_content"].strip():
            continue
        x0, y0, x1, y1 = b["block_bbox"]
        dedans = sorted([(bx, tx) for bx, tx in lignes
                         if x0 - 5 <= (bx[0] + bx[2]) / 2 <= x1 + 5 and y0 - 5 <= (bx[1] + bx[3]) / 2 <= y1 + 5],
                        key=lambda e: (e[0][1], e[0][0]))
        bruts = b["block_content"].split()
        a = [m.lower() for m in mots(b["block_content"])]
        c = [m.lower() for _, tx in dedans for m in mots(tx)]
        sm = difflib.SequenceMatcher(None, a, c, autojunk=False)
        pris = set()
        for bl in sm.get_matching_blocks():
            pris.update(range(bl.a, bl.a + bl.size))
        lab = b["block_label"]
        par_label[lab]["attendus"] += len(a)
        par_label[lab]["trouves"] += len(pris)
        att += len(a)
        tro += len(pris)
        c_set, c_norm = set(c), {normal(m) for m in c}
        coupes = {(c[i][:-1] + c[i + 1]) for i in range(len(c) - 1) if c[i].endswith("-")}
        coupes |= {c[i] + c[i + 1] for i in range(len(c) - 1)}
        balises = {m.lower() for w in bruts if est_balise(w) for m in mots(w)}
        for i, w in enumerate(a):
            if i in pris:
                continue
            if w in balises or est_balise(w) or w in {"td", "tr", "table", "th", "colspan", "rowspan"}:
                cause = "balise"
            elif w in coupes or w.replace("-", "") in coupes:
                cause = "coupure"
            elif w not in c_set and normal(w) in c_norm:
                cause = "variante"
            elif w in c_set:
                cause = "ordre"
            elif w in page_mots or normal(w) in page_norm:
                cause = "autre_bloc"
            else:
                cause = "absent"
            par_cause[n][cause] += 1
            cause_label[lab][cause] += 1
    total_page[n] = (att, tro)
    print(f"p.{n}: {tro / max(1, att):.1%} rapprochés ({att - tro} mots manquants) : "
          + ", ".join(f"{k} {par_cause[n][k]}" for k in CAUSES), flush=True)

print("\npar type de bloc :")
for lab, cpt in sorted(par_label.items(), key=lambda e: -e[1]["attendus"]):
    manq = cpt["attendus"] - cpt["trouves"]
    print(f"  {lab:18} {cpt['trouves'] / max(1, cpt['attendus']):6.1%} ({cpt['attendus']} mots, {manq} manquants) : "
          + ", ".join(f"{k} {cause_label[lab][k]}" for k in CAUSES if cause_label[lab][k]))
tot = Counter()
for cpt in par_cause.values():
    tot.update(cpt)
somme = sum(tot.values())
print("\ntoutes pages :", ", ".join(f"{k} {tot[k]} ({tot[k] / max(1, somme):.0%})" for k in CAUSES))
