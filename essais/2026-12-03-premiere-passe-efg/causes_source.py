"""Causes des échecs de la partie 1 : formes des lettres isolées (P4), pages de C où P1 se déclenche.
N'affiche que des comptes, des lettres seules et des formes (« x) », « x. »), jamais le texte."""
import re
import sys
from collections import Counter
from pathlib import Path

import pymupdf

from mesure_source import PERMIS, controles, invisible  # noqa: F401

dossier = Path(sys.argv[1])


def forme(brut):
    """La forme d'un mot brut d'une lettre : la lettre remplacée par x, ponctuation gardée."""
    return re.sub(r"[^\W\d_]", "x", brut)


for nom, pages in (("assureur_b_habitation_2017", [5, 80, 82, 88, 107]),
                   ("assureur_d_habitation_2026", [4, 5, 6, 7])):
    doc = pymupdf.open(dossier / f"{nom}.pdf")
    print(f"\n{nom[:10].upper()} (P4)")
    for n in pages:
        texte = " ".join("".join(chr(c[0]) for c in s["chars"]) for s in doc[n - 1].get_texttrace()
                         if not invisible(s))
        bruts = texte.split()
        nets = [(b, re.sub(r"^[^\w']+|[^\w']+$", "", b)) for b in bruts]
        mots = [m for _, m in nets if m and not m.isdigit()]
        seuls = [(b, m) for b, m in nets if len(m) == 1 and m.isalpha() and m.lower() not in PERMIS]
        formes = Counter(forme(b) for b, _ in seuls)
        # Suites de lettres isolées consécutives (« C o n d ») : signe d'un texte espacé.
        suites, courant = 0, 0
        for b, m in nets:
            if len(m) == 1 and m.isalpha():
                courant += 1
            else:
                suites += courant >= 3
                courant = 0
        print(f"  p.{n} : {len(mots)} mots, {len(seuls)} lettres isolées ({len(seuls) / max(1, len(mots)):.1%}) ; "
              f"lettres {Counter(m for _, m in seuls).most_common(6)} ; formes {formes.most_common(4)} ; "
              f"suites d'au moins 3 lettres isolées : {suites}")

doc = pymupdf.open(dossier / "assureur_c_habitation_2025.pdf")
print("\nC (P1, pages non listées comme scannées)")
for n in (1, 11, 41, 4):
    page = doc[n - 1]
    vis = sum(sum(1 for c in s["chars"] if not chr(c[0]).isspace()) for s in page.get_texttrace()
              if not invisible(s))
    inv = sum(sum(1 for c in s["chars"] if not chr(c[0]).isspace()) for s in page.get_texttrace() if invisible(s))
    images = sorted((round((pymupdf.Rect(i["bbox"]) & page.rect).get_area() / page.rect.get_area(), 3))
                    for i in page.get_image_info())
    print(f"  p.{n} : caractères visibles {vis}, invisibles {inv}, images (part de la page) {images}, "
          f"déclenchés {sorted(controles(page))}")
