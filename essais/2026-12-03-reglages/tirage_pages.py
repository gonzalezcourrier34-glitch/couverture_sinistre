"""Tirage, une fois pour toutes, de 10 pages natives par PDF (A, B, D) pour choisir les réglages de reconnaissance.
Éligible : au moins 50 mots de texte visible, aucun texte invisible. Graine fixe. N'affiche que des numéros."""
import json
import random
import sys
from pathlib import Path

import pymupdf

GRAINE = 20261203
dossier = Path(sys.argv[1])
tirage = {}
for nom in ("assureur_a_habitation_2025", "assureur_b_habitation_2017", "assureur_d_habitation_2026"):
    doc = pymupdf.open(dossier / f"{nom}.pdf")
    eligibles = []
    for i, page in enumerate(doc, start=1):
        invisibles = sum(1 for s in page.get_texttrace() if s["type"] == 3)
        if invisibles == 0 and len(page.get_text("words")) >= 50:
            eligibles.append(i)
    pages = sorted(random.Random(f"{GRAINE}-{nom}").sample(eligibles, 10))
    tirage[nom] = pages
    print(f"{nom}: {len(doc)} pages, {len(eligibles)} éligibles, tirées : {pages}")
Path(sys.argv[2]).write_text(json.dumps({"graine": GRAINE, "pages": tirage}, indent=1), encoding="utf-8")
