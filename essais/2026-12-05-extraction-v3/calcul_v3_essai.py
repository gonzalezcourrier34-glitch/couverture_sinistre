"""Essai de calcul_v3.py avant tout passage d'outil : on fabrique, à partir de la vérité elle-même, de fausses sorties
d'outils aux formats de M1 (grilles extract()), M2 (HTML, étiquettes) et M3 (grilles, titres avec niveau).
1. « copie » : la vérité rendue telle quelle (les symboles écrits ✔), qui doit tout réussir ;
2. « abîmée » : la même avec des erreurs posées exprès, qui doivent échouer là où on l'attend, et seulement là.
Les fausses sorties vont dans un dossier de travail (elles contiennent le texte des CG) ; n'affiche que des nombres.
Usage : calcul_v3_essai.py <vérité> <dossier de travail>"""
import copy
import json
import subprocess
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
verite_f, travail = Path(sys.argv[1]), Path(sys.argv[2])
V = json.loads(verite_f.read_text(encoding="utf-8"))


def ecrit(t):
    return (t or "").replace("[coche]", "✔")


def grille_pleine(T):
    """Positions -> (origine, texte) d'un tableau de la vérité, avec les textes connus placés à leur place."""
    n, m = T["rangees"], T["colonnes"]
    orig = {}
    for r, c, h, larg in T["fusions"]:
        for a in range(r - 1, r - 1 + h):
            for b in range(c - 1, c - 1 + larg):
                orig[(a, b)] = (r - 1, c - 1, r - 1 + h, c - 1 + larg)
    for a in range(n):
        for b in range(m):
            orig.setdefault((a, b), (a, b, a + 1, b + 1))
    texte = {}

    def poser(pos, t):
        t = (t or "").strip()     # comme la normalisation : une espace de bord ne compte pas
        o = orig[pos][:2]
        if t and texte.get(o, t) == t:
            texte[o] = t
            return True
        return not t

    for k in T["cases"]:
        poser((k["rangee"] - 1, k["colonne"] - 1), "" if k.get("vide") else ecrit(k["texte"]))
    for k in T["cases"]:
        r, c = k["rangee"] - 1, k["colonne"] - 1
        if k["entete_rangee"] and not any(texte.get(orig[(r, b)][:2]) == k["entete_rangee"].strip() for b in range(c + 1)):
            assert any(poser((r, b), k["entete_rangee"]) for b in range(c, -1, -1)), "en-tête de rangée sans place"
        if k["entete_colonne"] and not any(texte.get(orig[(a, c)][:2]) == k["entete_colonne"].strip() for a in range(r + 1)):
            assert any(poser((a, c), k["entete_colonne"]) for a in range(r + 1)), "en-tête de colonne sans place"
    cases = sorted({o for o in orig.values()})
    return n, m, [(o, texte.get(o[:2], "")) for o in cases]


def en_m1(T):
    n, m, cases = grille_pleine(T)
    g = [[None] * m for _ in range(n)]
    for (r0, c0, _, _), t in cases:
        g[r0][c0] = t
    return {"type": "tableau", "zone": "corps", "rect": [0, 0, 1, 1], "grille": g}


def en_html_rangees(T):
    n, _m, cases = grille_pleine(T)
    return [[{"texte": t, "rangees": r1 - r0, "colonnes": c1 - c0} for (r0, c0, r1, c1), t in cases if r0 == r]
            for r in range(n)]


def en_html(T):
    return "<table>" + "".join("<tr>" + "".join(f'<td rowspan="{x["rangees"]}" colspan="{x["colonnes"]}">{x["texte"]}</td>'
                                               for x in rang) + "</tr>" for rang in en_html_rangees(T)) + "</table>"


def bloc_titre(t, outil):
    if outil == "m3":
        return {"type": "titre", "zone": "corps", "rect": [0, 0, 1, 1], "texte": t["texte"], "niveau": t["niveau"]}
    if outil == "m2":
        return {"type": "texte", "zone": "corps", "etiquette": "paragraph_title", "rect": [0, 0, 1, 1],
                "texte": t["texte"]}
    return {"type": "texte", "zone": "corps", "etiquette": "text", "rect": [0, 0, 1, 1], "texte": t["texte"]}


def page(Vp, outil):
    """Une ligne qui est aussi un titre n'est rendue qu'une fois, comme titre, à sa place dans l'ordre."""
    lignes = {r["n"]: r["texte"] for r in Vp["reperes"] if r["statut"] == "ligne"}
    restants = list(Vp["titres"])
    corps = []
    for n in Vp["ordre"]:
        t = next((x for x in restants if x["texte"].strip() == lignes[n].strip()), None)
        if t is not None:
            restants.remove(t)
            corps.append(bloc_titre(t, outil))
        else:
            corps.append({"type": "texte", "zone": "corps", "etiquette": "text", "rect": [0, 0, 1, 1],
                          "texte": lignes[n]})
    blocs = [bloc_titre(t, outil) for t in restants if outil in ("m2", "m3")] + corps
    for T in Vp["tableaux"]:
        if outil in ("m1", "m1max"):
            blocs.append(en_m1(T))
        elif outil == "m3":
            blocs.append({"type": "tableau", "zone": "corps", "rect": [0, 0, 1, 1], "grille": en_html_rangees(T),
                          "texte": ""})
        else:
            blocs.append({"type": "tableau", "zone": "corps", "etiquette": "table", "rect": [0, 0, 1, 1],
                          "texte": en_html(T)})
    return blocs


def lancer(dossier, outils, nom):
    r = subprocess.run([sys.executable, "-I", "-X", "utf8", "-W", "ignore", str(ICI / "calcul_v3.py"), str(verite_f), str(dossier),
                        str(dossier / "resultats.json"), *outils],
                       check=False, capture_output=True, text=True, encoding="utf-8")
    print(f"===== {nom} =====")
    print(r.stdout[-6000:], r.stderr[-3000:])
    return json.loads((dossier / "resultats.json").read_text(encoding="utf-8"))


# 1. copie fidèle, aux trois formats
d1 = travail / "copie"
d1.mkdir(parents=True, exist_ok=True)
for o in ("m1", "m2", "m3"):
    (d1 / f"{o}.json").write_text(json.dumps({"blocs": {p: page(V["pages"][p], o) for p in V["ordre"]},
                                              "durees": {p: 1.0 for p in V["ordre"]}}, ensure_ascii=False),
                                  encoding="utf-8")
R1 = lancer(d1, ["m1", "m2", "m3"], "copie fidèle (tout doit passer ; T échoue d'office pour m1)")

# 2. copie abîmée (format M3), une erreur par page choisie
blocs = {p: page(V["pages"][p], "m3") for p in V["ordre"]}
attendu = []


def premier(p, typ):
    return next(i for i, b in enumerate(blocs[p]) if b["type"] == typ)


p = "E-98"   # N1 : une ligne retirée -> L manquante (rien rendu)
lig = [i for i, b in enumerate(blocs[p]) if b["type"] == "texte"]
del blocs[p][lig[0]]
attendu.append("N1 : L échoue (1 manquante)")
p = "B-74"   # N2 : deux lignes échangées -> O ; un chiffre changé si possible -> grave
lig = [i for i, b in enumerate(blocs[p]) if b["type"] == "texte"]
blocs[p][lig[0]], blocs[p][lig[1]] = blocs[p][lig[1]], blocs[p][lig[0]]
attendu.append("N2 : O échoue (1 ligne à déplacer)")
p = "F-17"   # N2 : un titre retiré, un niveau faux
t = [i for i, b in enumerate(blocs[p]) if b["type"] == "titre"]
blocs[p][t[1]]["niveau"] = 1 if blocs[p][t[1]]["niveau"] != 1 else 2
del blocs[p][t[0]]
attendu.append("N2 : T, 1 titre non trouvé, 1 niveau faux")
p = "A-11"   # N3 : une rangée ajoutée au tableau -> G (compte faux)
i = premier(p, "tableau")
blocs[p][i]["grille"].append([{"texte": "", "rangees": 1, "colonnes": 1}] * 2)
attendu.append("N3 : G échoue (rangées en trop)")
p = "F-13"   # N4 : la coche rendue « ✓ » (doit rester juste), une case changée (doit être fausse)
i = premier(p, "tableau")
for rang in blocs[p][i]["grille"]:
    for x in rang:
        if x["texte"] == "✔":
            x["texte"] = "✓"
p = "G-5"
i = premier(p, "tableau")
k = V["pages"][p]["tableaux"][0]["cases"][0]
for rang in blocs[p][i]["grille"]:
    for x in rang:
        if x["texte"] == k["texte"]:
            x["texte"] = x["texte"] + " faux"
attendu.append("N4 : C échoue (1 case fausse en G-5) ; les coches ✓ de F-13 restent justes")
p = "J-4"   # N4 : un faux tableau ajouté
blocs[p].append({"type": "tableau", "zone": "corps", "rect": [0, 0, 1, 1], "texte": "",
                 "grille": [[{"texte": "zzz", "rangees": 1, "colonnes": 1}] * 2] * 2})
attendu.append("N4 : 1 faux tableau (toléré : au plus 1)")
d2 = travail / "abimee"
d2.mkdir(parents=True, exist_ok=True)
(d2 / "m3.json").write_text(json.dumps({"blocs": blocs, "durees": {p: 1.0 for p in V["ordre"]}}, ensure_ascii=False),
                            encoding="utf-8")
R2 = lancer(d2, ["m3"], "copie abîmée (erreurs attendues : " + " | ".join(attendu) + ")")
_ = copy
