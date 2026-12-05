"""Tirage des 25 pages de la mesure de structure (criteres_structure.md, version 2). Une seule fois.
N'affiche que des numéros de page et des comptes."""
import json
import random
import sys
from pathlib import Path

import pymupdf

GRAINE = 20261204
contrats, reglages_f, liste_f, verite_f, sortie = (Path(a) for a in sys.argv[1:6])
exclues = {k.split("_")[1].upper(): set(v) for k, v in json.loads(reglages_f.read_text(encoding="utf-8"))["pages"].items()}
rnd = random.Random(GRAINE)
tirage = {"graine": GRAINE, "natives": {}, "tableaux": {}, "scannees": {"C": [4, 6, 7, 8, 31, 36, 53]}}

# 12 pages natives : 2 par PDF parmi A, B, D, E, F, G, pages d'au moins 50 mots, hors pages du choix des réglages.
for L in "ABDEFG":
    doc = pymupdf.open(next(contrats.glob(f"assureur_{L.lower()}_*.pdf")))
    candidates = sorted(p.number + 1 for p in doc
                        if len(p.get_text("words")) >= 50 and p.number + 1 not in exclues.get(L, set()))
    tirage["natives"][L] = sorted(rnd.sample(candidates, 2))
    print(f"{L} : {len(candidates)} pages candidates -> {tirage['natives'][L]}")

# 6 pages avec tableaux : parmi les pages des blocs marqués « abîmés » (tous des tableaux mal ordonnés, selon Stéphane).
liste = {b["id"]: b for b in json.loads(liste_f.read_text(encoding="utf-8"))}
jug = json.loads(verite_f.read_text(encoding="utf-8"))["jugements"]
for L, n in (("H", 3), ("I", 2), ("J", 1)):
    candidates = sorted({liste[i]["page"] for i, r in jug.items() if r == "abime" and liste[i]["lettre"] == L})
    tirage["tableaux"][L] = sorted(rnd.sample(candidates, min(n, len(candidates))))
    print(f"{L} : {len(candidates)} pages avec tableau -> {tirage['tableaux'][L]}")

# Ordre de présentation des 25 pages, tiré au hasard (même graine).
pages = [(L, p) for g in ("natives", "tableaux", "scannees") for L, ps in tirage[g].items() for p in ps]
rnd.shuffle(pages)
tirage["ordre"] = [f"{L}-{p}" for L, p in pages]
sortie.write_text(json.dumps(tirage, indent=1), encoding="utf-8")
print(f"{len(pages)} pages -> {sortie}")
