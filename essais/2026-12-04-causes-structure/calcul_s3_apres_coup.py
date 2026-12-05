"""S3 recalculé avec les corrections après coup, à côté du S3 d'origine. Comptes seulement."""
import json, sys
from pathlib import Path
travail, verite_f = Path(sys.argv[1]), Path(sys.argv[2])
corr = json.loads((travail / "correspondance.json").read_text(encoding="utf-8"))
m = {k: json.loads((travail / f"{k}.json").read_text(encoding="utf-8"))["blocs"] for k in ("m1", "m2")}
v = json.loads(verite_f.read_text(encoding="utf-8"))
cor = json.loads((travail / "corrections.json").read_text(encoding="utf-8"))
tirage = json.loads((travail.parent / "tirage_structure.json").read_text(encoding="utf-8"))
scannees = {f"{L}-{p}" for L, ps in tirage["scannees"].items() for p in ps}
ap = cor["apres_coup"]

def s3(meth, genre, apres, m1_d20=None):
    page_t = trouv = faux = 0
    for lid, c in corr.items():
        if c["methode"] != meth or (c["page"] in scannees) != (genre == "scannées"):
            continue
        pid = lid.split(" · ")[0]
        rouges = sum(1 for b in m[meth][c["page"]] if b["type"] == "tableau")
        t = cor["trouves"].get(lid, v["lectures"][lid].get("trouves"))
        n = v["pages"][pid]
        if apres:
            t = ap["trouves"].get(lid, t)
            n = ap["tableaux_page"].get(pid, n)
            if lid == "Page 12 · Lecture B" and m1_d20 is not None:
                t = m1_d20
        page_t += n; trouv += t; faux += max(0, rouges - t)
    ok = trouv == page_t and faux <= 1
    return f"{trouv} trouvés sur {page_t} ; faux tableaux {faux} -> {'réussi' if ok else 'ÉCHEC'}"

for meth, genre in (("m1", "natives"), ("m2", "natives"), ("m2", "scannées")):
    print(f"{meth.upper()} {genre}")
    print("   origine    :", s3(meth, genre, False))
    if meth == "m1":
        for h in (1, 0):
            print(f"   après coup (D-20 trouvés {h}) :", s3(meth, genre, True, h))
    else:
        print("   après coup :", s3(meth, genre, True))
