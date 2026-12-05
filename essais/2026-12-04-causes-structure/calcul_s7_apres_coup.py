"""S3 et S7 recalculés avec les corrections après coup, à côté des chiffres d'origine. Comptes seulement."""
import json, sys
from collections import Counter
from pathlib import Path
travail, verite_f = Path(sys.argv[1]), Path(sys.argv[2])
corr = json.loads((travail / "correspondance.json").read_text(encoding="utf-8"))
m = {k: json.loads((travail / f"{k}.json").read_text(encoding="utf-8"))["blocs"] for k in ("m1", "m2")}
v = json.loads(verite_f.read_text(encoding="utf-8"))
cor = json.loads((travail / "corrections.json").read_text(encoding="utf-8"))
tirage = json.loads((travail.parent / "tirage_structure.json").read_text(encoding="utf-8"))
scannees = {f"{L}-{p}" for L, ps in tirage["scannees"].items() for p in ps}
ap = cor["apres_coup"]

def calcul(meth, genre, apres):
    page_t = trouv = faux = 0
    g = Counter()
    for lid, c in corr.items():
        if c["methode"] != meth or (c["page"] in scannees) != (genre == "scannées"):
            continue
        pid = lid.split(" · ")[0]
        x = v["lectures"][lid]
        t = cor["trouves"].get(lid, x.get("trouves"))
        n = v["pages"][pid]
        if apres:
            t = ap["trouves"].get(lid, t)
            n = ap["tableaux_page"].get(pid, n)
        rouges = 0
        for i, bl in enumerate(m[meth][c["page"]], start=1):
            if bl["type"] != "tableau":
                continue
            rouges += 1
            gr = x["blocs"].get(str(i), {}).get("grille")
            if apres:
                gr = ap.get("grilles", {}).get(lid, {}).get(str(i), gr)
            g[str(gr)] += 1
        page_t += n; trouv += t; faux += max(0, rouges - t)
    s3 = trouv == page_t and faux <= 1
    tot = sum(g.values())
    s7 = g["juste"] == tot
    return (f"S3 {trouv}/{page_t}, faux {faux} -> {'réussi' if s3 else 'ÉCHEC'} | "
            f"S7 {g['juste']}/{tot} justes {dict(g)} -> {'réussi' if s7 else 'ÉCHEC'}")

for meth, genre in (("m1", "natives"), ("m2", "natives"), ("m2", "scannées")):
    print(f"{meth.upper()} {genre}\n   origine    : {calcul(meth, genre, False)}\n   après coup : {calcul(meth, genre, True)}")
