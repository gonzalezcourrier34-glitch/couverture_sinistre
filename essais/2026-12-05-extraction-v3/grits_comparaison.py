"""Compare notre GriTS-Top (grits_essai.py, réécriture) à l'implémentation de référence (table-transformer,
src/grits.py) sur les grilles d'essai, sans texte de CG. Voir grits_reference_verification.md.
La référence n'est pas modifiée : chaque case de grille lui est passée comme une liste (PyMuPDF 2.2 refuse un
tableau numpy là où l'ancienne version de fitz, pour laquelle elle a été écrite, l'acceptait).
Usage : uv run --no-project --python 3.12 --with pymupdf==2.2 --with numpy python -I -W ignore grits_comparaison.py
        <grits.py de référence> <dossier de grits_essai.py>"""
import contextlib
import importlib.util
import io
import sys

import numpy as np


def charger(nom, chemin):
    s = importlib.util.spec_from_file_location(nom, chemin)
    m = importlib.util.module_from_spec(s)
    with contextlib.redirect_stdout(io.StringIO()):   # grits_essai.py affiche ses essais au chargement
        s.loader.exec_module(m)
    return m


def objet(g):
    """Grille en tableau numpy d'objets, chaque case étant une liste [c0, r0, c1, r1]."""
    a = np.empty((len(g), len(g[0])), dtype=object)
    for i, ligne in enumerate(g):
        for j, v in enumerate(ligne):
            a[i, j] = list(v)
    return a


ref = charger("grits_ref", sys.argv[1])
ess = charger("grits_essai", sys.argv[2].rstrip("\\/") + "/grits_essai.py")
cas = [(n, ess.VRAIE, r) for n, (r, _) in ess.ESSAIS.items()]
for larg in (2, 3, 6):
    cas.append((f"en-tête sur {larg} colonnes rendu en {larg} cases",
                ess.grille_top(ess.simples(5, 6, [(0, 6 - larg, 1, 6)]), 5, 6), ess.grille_top(ess.simples(5, 6), 5, 6)))
cas.append(("15 rangées, deux rangées confondues",
            ess.grille_top(ess.simples(15, 6), 15, 6), ess.grille_top(ess.simples(14, 6), 14, 6)))
cas.append(("10 rangées, case fusionnée décalée d'une rangée",
            ess.grille_top(ess.simples(10, 6, [(3, 0, 5, 1)]), 10, 6),
            ess.grille_top(ess.simples(10, 6, [(2, 0, 4, 1)]), 10, 6)))
ecart = 0.0
for n, v, r in cas:
    a = ess.grits_top(v, r)
    b = ref.grits_top(objet(v), objet(r))[0]
    ecart = max(ecart, abs(a - b))
    print(f"{a:.4f}  {b:.4f}  {'=' if abs(a - b) < 1e-9 else 'DIFFÉRENT'}  {n}")
print("écart maximal :", ecart)
