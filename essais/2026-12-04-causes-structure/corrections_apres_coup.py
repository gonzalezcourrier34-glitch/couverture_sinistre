"""Corrections après coup (recherche des causes, étape 3), écrites à part dans corrections.json :
les corrections d'origine et la mesure d'origine ne sont pas touchées."""
import json, sys
S = sys.argv[1] + "/structure/corrections.json"
c = json.load(open(S, encoding="utf-8"))
c["apres_coup"] = {
    "source": "Réponses de Stéphane, 2026-12-04, pendant la recherche des causes (étape 3), après le calcul de S1 à S7.",
    "tableaux_page": {"Page 12": 2},
    "trouves": {"Page 12 · Lecture A": 2, "Page 17 · Lecture B": 2},
    "notes": {
        "Page 12": "D-20 : deux tableaux distincts, chacun avec sa rangée d'en-tête, séparés par une bande blanche (vu sur la page sans cadre).",
        "Page 17 · Lecture B": "H-59, M2 : « les deux sont justes » ; les deux tableaux sont trouvés.",
        "Page 12 · Lecture B": "D-20, M1 : un seul bloc tableau qui couvre les deux tableaux ; trouvés 0 ou 1 : à trancher par Stéphane.",
    },
}
json.dump(c, open(S, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
