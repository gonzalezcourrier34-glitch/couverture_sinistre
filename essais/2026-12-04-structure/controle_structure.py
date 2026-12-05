"""Contrôle de l'export de la structure avant tout calcul : complétude et cohérence, sans rien dire des méthodes."""
import json
import re
import sys
from pathlib import Path

travail, verite_f = Path(sys.argv[1]), Path(sys.argv[2])
corr = json.loads((travail / "correspondance.json").read_text(encoding="utf-8"))
m = {k: json.loads((travail / f"{k}.json").read_text(encoding="utf-8"))["blocs"] for k in ("m1", "m2")}
v = json.loads(verite_f.read_text(encoding="utf-8"))
print("clés :", list(v), "; exporté le", v.get("exporte_le"))
manque = []
pages = sorted({lid.split(" · ")[0] for lid in corr})
for pid in pages:
    if pid not in v["pages"]:
        manque.append(f"{pid} : nombre de tableaux de la page")
for lid, c in corr.items():
    blocs = m[c["methode"]][c["page"]]
    x = v["lectures"].get(lid, {"blocs": {}})
    for i, bl in enumerate(blocs, start=1):
        b = x["blocs"].get(str(i), {})
        trous = [k for k in ("decoupe", "type", "zone") if not b.get(k)]
        if b.get("decoupe") == "fusionne" and not b.get("grave"):
            trous.append("grave")
        if bl["type"] == "tableau" and not b.get("grille"):
            trous.append("grille")
        if trous:
            manque.append(f"{lid}, bloc {i} : {', '.join(trous)}")
    for k in ("ordre", "oubli", "trouves"):
        if x.get(k) is None:
            manque.append(f"{lid} : {k}")
    if x.get("ordre") not in (None, "juste"):
        nums = [int(n) for n in re.findall(r"\d+", x["ordre"])]
        hors = [n for n in nums if not 1 <= n <= len(blocs)]
        doubles = sorted({n for n in nums if nums.count(n) > 1})
        if hors or doubles:
            manque.append(f"{lid} : ordre, numéros hors liste {hors} ou répétés {doubles}")
    n_tab = sum(1 for bl in blocs if bl["type"] == "tableau")
    if x.get("trouves") is not None and x["trouves"] > n_tab:
        manque.append(f"{lid} : {x['trouves']} tableaux trouvés, mais {n_tab} bloc(s) tableau")
    pid = lid.split(" · ")[0]
    if x.get("trouves") is not None and pid in v["pages"] and x["trouves"] > v["pages"][pid]:
        manque.append(f"{lid} : {x['trouves']} trouvés pour {v['pages'][pid]} tableau(x) sur la page")
print(f"{len(manque)} manques ou incohérences :")
for t in manque:
    print("  -", t)

# Notes de Stéphane : les réponses correspondent-elles ?
def b(lid, n):
    return v["lectures"].get(lid, {"blocs": {}})["blocs"].get(str(n), {})


print("\nNotes :")
print("  P01 B bloc 3 :", b("Page 01 · Lecture B", 3))
print("  P04 A bloc 4 :", b("Page 04 · Lecture A", 4), "; bloc 5 :", b("Page 04 · Lecture A", 5))
for k in "AB":
    lid = f"Page 06 · Lecture {k}"
    if lid in corr:
        print(f"  P06 {k} bloc 7 :", b(lid, 7), "; ordre :", v["lectures"].get(lid, {}).get("ordre"))
print("  P08 B : blocs fusionnés", [n for n, x in v["lectures"].get("Page 08 · Lecture B", {"blocs": {}})["blocs"].items()
                                     if x.get("decoupe") == "fusionne"])
print("  P12 A : blocs tableau",
      [(i, b("Page 12 · Lecture A", i)) for i, bl in enumerate(m[corr["Page 12 · Lecture A"]["methode"]]
                                                                   [corr["Page 12 · Lecture A"]["page"]], 1)
       if bl["type"] == "tableau"])
p17 = [b("Page 17 · Lecture A", i) for i in range(10, 37)]
autres = [i for i, x in zip(range(10, 37), p17, strict=True) if (x.get("decoupe"), x.get("type")) != ("coupe", "tableau")]
print("  P17 A blocs 10-36 : différents de « coupé / devrait être tableau » :", autres)
