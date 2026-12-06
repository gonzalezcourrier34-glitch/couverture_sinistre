"""Liste des pages vues après le tirage v3, pour les mesures futures (protocole_tirage.md, § 4) : les pages de
exclues.json (vues avant le tirage) et toutes les pages montrées pendant le tirage, retenues ou écartées.
exclues.json ne change pas (son empreinte est notée dans tirage.json). Numéros de pages seulement, aucun texte.
Usage : python vues_apres_v3.py <dossier de l'essai> <sortie>"""
import hashlib
import json
import sys
from pathlib import Path

dossier, sortie = Path(sys.argv[1]), Path(sys.argv[2])
exclues_b = (dossier / "exclues.json").read_bytes()
tirage_b = (dossier / "tirage.json").read_bytes()
exclues, tirage = json.loads(exclues_b), json.loads(tirage_b)
assert tirage["exclues_sha256"] == hashlib.sha256(exclues_b).hexdigest(), "exclues.json a changé depuis le tirage"

vues = {k: list(v) for k, v in exclues["pages"].items()}
for rang, c in enumerate(tirage["classements"], 1):
    sort = "retenue (mesure v3)" if c["sort"] == "retenue" else c["sort"]
    vues.setdefault(c["page"], []).append(f"2026-12-05-extraction-v3 (tirage, rang {rang} : {c['reponse']}, {sort})")

out = {"regle": ("Pages déjà vues : à exclure de toute mesure future. Pour C, seules ses 7 pages scannées sont vues ; "
                 "ses 46 pages natives n'ont jamais été montrées (le protocole du tirage v3 a exclu toute la CG C en la "
                 "croyant entièrement scannée : c'était une erreur, voir protocole_tirage.md)."),
       "sources": {"exclues.json": hashlib.sha256(exclues_b).hexdigest(),
                   "tirage.json": hashlib.sha256(tirage_b).hexdigest()},
       "pages": dict(sorted(vues.items(), key=lambda x: (x[0][0], int(x[0][2:]))))}
sortie.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
par = {}
for k in out["pages"]:
    par[k[0]] = par.get(k[0], 0) + 1
print(f"{len(out['pages'])} pages vues : {dict(sorted(par.items()))}")
