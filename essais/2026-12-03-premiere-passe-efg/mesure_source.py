"""Partie 1 de criteres_structure.md : P1 à P4 classent-ils bien chaque page en native ou à reconnaître ?
N'affiche que des numéros de page et des comptes, jamais le texte."""
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

import pymupdf

dossier = Path(sys.argv[1])
SCANNEES_C = {4, 6, 7, 8, 31, 36, 53}
PERMIS = {"à", "a", "y"}


def invisible(span):
    return span["type"] == 3 or span.get("opacity", 1) == 0


def mots(texte):
    return [m for m in (re.sub(r"^[^\w']+|[^\w']+$", "", w) for w in texte.split()) if m]


def isoles(ms):
    lettres = [m for m in ms if not m.isdigit()]
    seuls = [m for m in lettres if len(m) == 1 and m.isalpha() and m.lower() not in PERMIS]
    return len(seuls) / max(1, len(lettres))


def controles(page):
    cadre = page.rect
    visibles, nb_invisibles, textes = [], 0, []
    for span in page.get_texttrace():
        car = [c for c in span["chars"]]
        if invisible(span):
            nb_invisibles += sum(1 for c in car if not chr(c[0]).isspace())
            continue
        textes.append("".join(chr(c[0]) for c in car))
        for c in car:
            ch = chr(c[0])
            if not ch.isspace():
                x0, y0, x1, y1 = c[3]
                visibles.append((ch, ((x0 + x1) / 2, (y0 + y1) / 2)))
    declenches = {}
    # P1
    surfaces = []
    for im in page.get_image_info():
        r = pymupdf.Rect(im["bbox"]) & cadre
        if r.is_empty or r.get_area() <= 0:
            continue
        if not any(r.contains(pymupdf.Point(*centre)) for _, centre in visibles):
            surfaces.append(r.get_area() / cadre.get_area())
    if surfaces:
        declenches["P1"] = surfaces
    # P2
    if nb_invisibles:
        declenches["P2"] = nb_invisibles
    # P3
    illisibles = sum(1 for ch, _ in visibles
                     if ch == "�" or unicodedata.category(ch) in ("Co", "Cc"))
    if visibles and illisibles / len(visibles) > 0.01:
        declenches["P3"] = illisibles / len(visibles)
    # P4
    part = isoles(mots(" ".join(textes)))
    if part > 0.05:
        declenches["P4"] = part
    return declenches


bilan = Counter()
for nom in ("assureur_a_habitation_2025", "assureur_b_habitation_2017", "assureur_c_habitation_2025",
            "assureur_d_habitation_2026"):
    doc = pymupdf.open(dossier / f"{nom}.pdf")
    lettre = nom.split("_")[1].upper()
    faux_scan, manquees, trouvees, par_controle, surfaces_p1 = [], [], [], Counter(), []
    for i, page in enumerate(doc, start=1):
        d = controles(page)
        scannee = lettre == "C" and i in SCANNEES_C
        a_reconnaitre = bool(d)
        for k in d:
            par_controle[k] += 1
        if "P1" in d:
            surfaces_p1 += d["P1"]
        if a_reconnaitre and not scannee:
            faux_scan.append((i, sorted(d)))
        elif scannee and not a_reconnaitre:
            manquees.append(i)
        elif scannee:
            trouvees.append((i, sorted(d)))
    print(f"\n{lettre} : {len(doc)} pages")
    print(f"  pages natives classées à reconnaître : {len(faux_scan)}")
    for i, k in faux_scan:
        print(f"    p.{i} : {', '.join(k)}")
    if lettre == "C":
        print(f"  pages scannées trouvées : {len(trouvees)} sur {len(SCANNEES_C)}")
        for i, k in trouvees:
            print(f"    p.{i} : {', '.join(k)}")
        print(f"  pages scannées manquées : {manquees}")
    print(f"  déclenchements par contrôle (pages) : {dict(par_controle)}")
    if surfaces_p1:
        s = sorted(surfaces_p1)
        print(f"  P1 : {len(s)} images sans texte visible ; part de la page : min {s[0]:.1%}, "
              f"médiane {s[len(s) // 2]:.1%}, max {s[-1]:.1%} ; au moins 50 % : {sum(x >= 0.5 for x in s)}")
    bilan["faux"] += len(faux_scan)
    bilan["manquees"] += len(manquees)
print(f"\nCritère : aucune page native à reconnaître ({bilan['faux']}) et aucune page scannée manquée "
      f"({bilan['manquees']}) -> {'RÉUSSI' if bilan['faux'] == 0 and bilan['manquees'] == 0 else 'ÉCHOUÉ'}")
