"""Étape 1 de la recherche des causes : inventaire de chaque défaut jugé, par méthode et par page.
Identifiants, numéros de blocs, types, zones et tailles seulement ; jamais le texte."""
import json
import sys
from collections import defaultdict
from pathlib import Path

travail, verite_f = Path(sys.argv[1]), Path(sys.argv[2])
corr = json.loads((travail / "correspondance.json").read_text(encoding="utf-8"))
m = {k: json.loads((travail / f"{k}.json").read_text(encoding="utf-8"))["blocs"] for k in ("m1", "m2")}
v = json.loads(verite_f.read_text(encoding="utf-8"))
cor = json.loads((travail / "corrections.json").read_text(encoding="utf-8"))
par_meth = defaultdict(list)
for lid, c in sorted(corr.items(), key=lambda x: (x[1]["methode"], x[1]["page"])):
    page, pid, meth = c["page"], lid.split(" · ")[0], c["methode"]
    blocs, x = m[meth][page], v["lectures"][lid]
    lignes = []
    for i, bl in enumerate(blocs, start=1):
        b = x["blocs"].get(str(i), {})
        d = []
        if b.get("decoupe") == "fusionne":
            d.append("fusionné" + (" GRAVE" if b.get("grave") == "oui" else ""))
        if b.get("decoupe") == "coupe":
            d.append("coupé")
        if b.get("type") not in (None, "juste"):
            d.append(f"type {bl['type']} -> {b['type']}")
        if b.get("zone") not in (None, "juste"):
            d.append(f"zone {bl['zone']} -> {b['zone']}")
        if bl["type"] == "tableau" and b.get("grille") != "juste":
            d.append(f"grille {b.get('grille')}")
        if d:
            r = bl["rect"]
            taille = f"{r[2] - r[0]:.0f}x{r[3] - r[1]:.0f} pt"
            etiq = f" [{bl['etiquette']}]" if "etiquette" in bl else ""
            lignes.append(f"bloc {i} ({bl['type']}, {bl['zone']}{etiq}, {taille}) : {', '.join(d)}")
    rouges = sum(1 for bl in blocs if bl["type"] == "tableau")
    trouves = cor["trouves"].get(lid, x.get("trouves"))
    if rouges or v["pages"][pid]:
        if rouges != trouves or trouves != v["pages"][pid]:
            lignes.append(f"tableaux : page {v['pages'][pid]}, blocs rouges {rouges}, trouvés {trouves}")
    if x.get("oubli") == "oui":
        lignes.append("texte oublié")
    o = cor["ordre"].get(lid, x.get("ordre"))
    if o != "juste":
        lignes.append("ordre : corrigé (voir corrections)" if lid in cor["ordre"] else "ordre : non chiffré")
    if lignes:
        par_meth[meth].append((f"{page} ({lid}, {len(blocs)} blocs)", lignes))
for meth, pages in par_meth.items():
    print(f"\n===== {meth.upper()} =====")
    for titre, lignes in pages:
        print(titre)
        for li in lignes:
            print("   ", li)
