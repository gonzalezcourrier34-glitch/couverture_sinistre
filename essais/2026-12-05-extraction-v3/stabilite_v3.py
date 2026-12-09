"""Stabilité (critères v3, « Mesures ») : compare la 1re et la 2e passe de chaque outil sur les pages de
pages_stabilite.json (graine 20261209). Écrit avant la 2e passe. N'affiche que des nombres, jamais le texte.
Pour chaque outil et chaque page : même nombre de blocs ; texte identique, sinon le nombre de caractères qui diffèrent
(distance d'édition entre les textes des deux passes, blocs mis bout à bout dans leur ordre) ; grilles des tableaux
identiques (même nombre de tableaux et mêmes grilles, textes des cases compris).
Usage : stabilite_v3.py <sorties 1re passe> <sorties 2e passe> <pages_stabilite.json> <outil> [<outil>…]"""
import json
import sys
from pathlib import Path


def texte(blocs):
    morceaux = []
    for b in blocs:
        if b["type"] == "tableau":
            morceaux.append(json.dumps(b.get("grille") or b.get("texte"), ensure_ascii=False))
        else:
            morceaux.append(b.get("texte") or "")
    return "\n".join(morceaux)


def grilles(blocs):
    return [json.dumps(b.get("grille") or b.get("texte"), ensure_ascii=False, sort_keys=True)
            for b in blocs if b["type"] == "tableau"]


def lev(a, b):
    if a == b:
        return 0
    if len(a) < len(b):
        a, b = b, a
    prec = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cour = [i]
        for j, cb in enumerate(b, 1):
            cour.append(min(prec[j] + 1, cour[j - 1] + 1, prec[j - 1] + (ca != cb)))
        prec = cour
    return prec[-1]


d1, d2, pages_f, outils = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4:]
pages = json.loads(pages_f.read_text(encoding="utf-8"))["ordre"]
resultat = {}
for o in outils:
    s1 = json.loads((d1 / f"{o}.json").read_text(encoding="utf-8"))["blocs"]
    s2 = json.loads((d2 / f"{o}.json").read_text(encoding="utf-8"))["blocs"]
    resultat[o] = {}
    for p in pages:
        b1, b2 = s1.get(p, []), s2.get(p, [])
        t1, t2 = texte(b1), texte(b2)
        r = {"blocs": [len(b1), len(b2)], "texte_identique": t1 == t2, "caracteres_differents": lev(t1, t2),
             "longueur": len(t1), "grilles_identiques": grilles(b1) == grilles(b2),
             "tableaux": [len(grilles(b1)), len(grilles(b2))]}
        resultat[o][p] = r
        print(f"{o.upper():6} {p:5} blocs {r['blocs'][0]}/{r['blocs'][1]} ; texte "
              f"{'identique' if r['texte_identique'] else str(r['caracteres_differents']) + ' car. différents sur ' + str(r['longueur'])}"
              f" ; tableaux {r['tableaux'][0]}/{r['tableaux'][1]} {'identiques' if r['grilles_identiques'] else 'DIFFÉRENTS'}")
(d2 / "stabilite.json").write_text(json.dumps(resultat, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
