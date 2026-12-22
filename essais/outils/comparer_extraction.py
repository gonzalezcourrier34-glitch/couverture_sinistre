"""Comparer ce que pdfplumber extrait de nos PDF de CG avant et après une mise à jour (pdfplumber, pdfminer.six…).

Ne tourne que sur le poste : les PDF des assureurs ne sont pas dans le dépôt (`data/contrats/`, non versionné).
N'affiche jamais de contenu : ni texte, ni mot, ni caractère des pages. Il n'écrit et ne montre que des empreintes
(SHA-256) par page, la lettre du contrat (A à J, d'après le nom anonymisé du fichier), des comptes et des numéros de page.

Quatre lectures sont comparées, page par page :
  - `texte_1col` : le texte de `lire_pages` (une colonne), comme l'ingestion de la v4 ;
  - `texte_2col` : le texte lu colonne après colonne (`colonnes=2`, profil d'assureur) ;
  - `mots`       : `extract_words()` avec les positions, comme la lecture des tableaux des formules ;
  - `caracteres` : chaque caractère avec sa position, sa police et sa taille.

Utilisation, une fois dans chaque environnement (l'actuel, puis une copie jetable avec la nouvelle version) :

  uv run python essais/outils/comparer_extraction.py relever avant.json
  uv run python essais/outils/comparer_extraction.py relever apres.json
  uv run python essais/outils/comparer_extraction.py comparer avant.json apres.json

`relever --temoin` change volontairement la tolérance d'espacement : la comparaison doit alors trouver des pages
différentes (sinon elle ne prouverait rien).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from importlib.metadata import version
from pathlib import Path

LECTURES = ("texte_1col", "texte_2col", "mots", "caracteres")
NOM = re.compile(r"^assureur_([a-j])_")


def _empreinte(valeur) -> str:
    return hashlib.sha256(json.dumps(valeur, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def _lettre(fichier: Path) -> str:
    m = NOM.match(fichier.name)
    if m is None:
        raise SystemExit(f"Nom de fichier non anonymisé ({len(fichier.name)} caractères) : arrêt, rien n'est lu.")
    return m.group(1).upper()


def relever(dossier: Path, sortie: Path, temoin: bool) -> None:
    import pdfplumber

    from couverture.contrat.chargement import _deux_colonnes, _ecart

    fichiers = sorted(dossier.glob("*.pdf"))
    if not fichiers:
        raise SystemExit(f"Aucun PDF dans {dossier} : ce script ne tourne que sur le poste.")
    releve = {"pdfplumber": version("pdfplumber"), "pdfminer.six": version("pdfminer.six"), "temoin": temoin,
              "contrats": {}}
    for f in fichiers:
        lettre = _lettre(f)
        pages = []
        with pdfplumber.open(str(f)) as pdf:
            for p in pdf.pages:
                ecart = _ecart(p)
                if temoin:   # tolérance quadruplée, qu'elle soit fixe ou proportionnelle à la taille des caractères
                    ecart = {k: v * 4 for k, v in ecart.items()}
                mots = p.extract_words(**ecart)
                pages.append({
                    "texte_1col": _empreinte(p.extract_text(**ecart) or ""),
                    "texte_2col": _empreinte(_deux_colonnes(p)),
                    "mots": _empreinte([(m["text"], m["x0"], m["x1"], m["top"], m["bottom"]) for m in mots]),
                    "caracteres": _empreinte([(c["text"], c["x0"], c["top"], c["fontname"], c["size"])
                                              for c in p.chars]),
                })
        releve["contrats"][lettre] = pages
        print(f"{lettre} : {len(pages)} pages relevées")
    sortie.write_text(json.dumps(releve, indent=1) + "\n", encoding="utf-8")
    print(f"pdfplumber {releve['pdfplumber']}, pdfminer.six {releve['pdfminer.six']}"
          f"{' (témoin)' if temoin else ''}, écrit dans {sortie}")


def comparer(avant: Path, apres: Path) -> int:
    a, b = (json.loads(x.read_text(encoding="utf-8")) for x in (avant, apres))
    print(f"avant : pdfplumber {a['pdfplumber']}, pdfminer.six {a['pdfminer.six']}{' (témoin)' if a['temoin'] else ''}")
    print(f"après : pdfplumber {b['pdfplumber']}, pdfminer.six {b['pdfminer.six']}{' (témoin)' if b['temoin'] else ''}")
    if set(a["contrats"]) != set(b["contrats"]):
        print(f"Contrats différents : {sorted(a['contrats'])} / {sorted(b['contrats'])}")
        return 1
    total = 0
    for lettre in sorted(a["contrats"]):
        pa, pb = a["contrats"][lettre], b["contrats"][lettre]
        if len(pa) != len(pb):
            print(f"{lettre} : nombre de pages différent ({len(pa)} / {len(pb)})")
            total += 1
            continue
        ecarts = {lecture: [i + 1 for i, (x, y) in enumerate(zip(pa, pb, strict=True)) if x[lecture] != y[lecture]]
                  for lecture in LECTURES}
        n = len({i for pages in ecarts.values() for i in pages})
        total += n
        detail = " ; ".join(f"{lecture} : pages {pages}" for lecture, pages in ecarts.items() if pages)
        print(f"{lettre} : {len(pa)} pages, {len(pa) - n} identiques, {n} différentes{' (' + detail + ')' if n else ''}")
    print("Extraction identique." if total == 0 else f"{total} page(s) différente(s).")
    return 0 if total == 0 else 1


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sous = p.add_subparsers(dest="action", required=True)
    r = sous.add_parser("relever")
    r.add_argument("sortie", type=Path)
    r.add_argument("--dossier", type=Path, default=Path("data/contrats"))
    r.add_argument("--temoin", action="store_true")
    c = sous.add_parser("comparer")
    c.add_argument("avant", type=Path)
    c.add_argument("apres", type=Path)
    a = p.parse_args()
    if a.action == "relever":
        relever(a.dossier, a.sortie, a.temoin)
        return 0
    return comparer(a.avant, a.apres)


if __name__ == "__main__":
    sys.exit(main())
