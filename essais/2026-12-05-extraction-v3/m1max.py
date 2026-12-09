"""M1-max (critères v3, « Outils mesurés ») : M1 de la version 2 (essais/2026-12-04-structure/structure_methodes.py,
fonction m1, recopiée telle quelle) où seul le choix des tableaux change, selon la règle de la thèse (3.5.1) figée
dans les critères : find_tables() essayé avec les stratégies `lines`, `lines_strict`, `text`, dans cet ordre, avec
snap_tolerance et join_tolerance à 5,0 points et edge_min_length à 3,0 points ; pour chaque page, on garde la
stratégie qui rend le plus de tableaux ayant au moins une rangée de données non vide (à égalité, la première).
« Rangée de données » : toute rangée sauf la première (décision de Stéphane, 9 déc. 2026, avant tout passage).
Écrit le 9 déc. 2026, après le verrou de la vérité et avant tout passage d'outil ; aucun réglage.
N'affiche que des comptes et des durées, jamais le texte. Usage : m1max.py contrats pages_v3.json sortie"""
import json
import re
import sys
import time
import unicodedata
from collections import Counter
from pathlib import Path

import pymupdf

STRATEGIES = ("lines", "lines_strict", "text")
REGLAGES = {"snap_tolerance": 5.0, "join_tolerance": 5.0, "edge_min_length": 3.0}

contrats, pages_f, sortie = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
sortie.mkdir(exist_ok=True)
pages = json.loads(pages_f.read_text(encoding="utf-8"))
natives = [(L, p) for g in ("natives", "tableaux") for L, ps in pages[g].items() for p in ps]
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


def utiles(tables):
    """Nombre de tableaux ayant au moins une rangée de données (toute rangée sauf la première) non vide."""
    return sum(1 for t in tables
               if any(any(c is not None and str(c).strip() for c in rangee) for rangee in t.extract()[1:]))


def choisir_tables(page):
    """La règle de M1-max : la stratégie qui rend le plus de tableaux utiles ; à égalité, la première."""
    meilleure, tables_m, n_m = None, [], -1
    for s in STRATEGIES:
        tables = list(page.find_tables(strategy=s, **REGLAGES).tables)
        n = utiles(tables)
        if n > n_m:
            meilleure, tables_m, n_m = s, tables, n
    return meilleure, tables_m


def m1max(L, p, repetes):
    page = doc(L)[p - 1]
    h = page.rect.height
    strategie, tables = choisir_tables(page)          # seule différence avec m1 (version 2)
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
    return strategie, sortie_blocs


resultats, durees, strategies = {}, {}, {}
repetes = {L: bords(doc(L)) for L in {L for L, _ in natives}}
for L, p in natives:
    t = time.perf_counter()
    strategies[f"{L}-{p}"], resultats[f"{L}-{p}"] = m1max(L, p, repetes[L])
    durees[f"{L}-{p}"] = time.perf_counter() - t

(sortie / "m1max.json").write_text(json.dumps({"blocs": resultats, "durees": durees, "strategies": strategies},
                                              ensure_ascii=False, indent=1), encoding="utf-8")
n = sum(len(v) for v in resultats.values())
types = Counter(b["type"] for v in resultats.values() for b in v)
print(f"M1-MAX : {len(resultats)} pages, {n} blocs {dict(types)} ; stratégies {dict(Counter(strategies.values()))} ; "
      f"durée {sum(durees.values()):.0f} s, {sum(durees.values()) / len(durees):.1f} s/page")
