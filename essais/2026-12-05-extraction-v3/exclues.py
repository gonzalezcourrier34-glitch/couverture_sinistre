"""Liste des pages exclues du tirage v3 (protocole_tirage.md) : toutes les pages déjà vues, avec l'essai d'où elles
viennent. Écrit exclues.json (numéros de pages seulement, aucun texte). À lancer une fois, avant le tirage.
Sources : les tirages versionnés des essais, et les images de pages (ou de morceaux de pages) gardées dans
data/essais/ : une page dont une image a été faite a pu être montrée, elle est exclue (au plus prudent).
Usage : python exclues.py <racine du projet> <sortie exclues.json>"""
import json
import re
import sys
from pathlib import Path

racine, sortie = Path(sys.argv[1]), Path(sys.argv[2])
exclues = {}


def ajouter(L, p, raison):
    exclues.setdefault(f"{L.upper()}-{int(p)}", set()).add(raison)


# 1. Tirages versionnés.
reg = json.loads((racine / "essais/2026-12-03-reglages/tirage_pages.json").read_text(encoding="utf-8"))
for nom, pages in reg["pages"].items():
    for p in pages:
        ajouter(re.match(r"assureur_([a-j])_", nom).group(1), p, "2026-12-03-reglages (tirage)")
st = json.loads((racine / "essais/2026-12-04-structure/tirage_structure.json").read_text(encoding="utf-8"))
for groupe in ("natives", "tableaux", "scannees"):
    for L, pages in st[groupe].items():
        for p in pages:
            ajouter(L, p, "2026-12-04-structure (tirage ; mise au point de M3)")

# 2. Blocs jugés à l'aveugle (H, I, J) : la page de chaque bloc.
liste = racine / "data/essais/2026-12-04-verification-hij/verification_2/liste_aveugle.json"
for b in json.loads(liste.read_text(encoding="utf-8")):
    ajouter(b["lettre"], b["page"], "2026-12-04-verification-hij (blocs à l'aveugle)")

# 3. Images de pages gardées dans data/essais/.
FORMES = [
    (r"^([a-jA-J])-(\d+)\.png$", None),                      # pages de première passe ; pages des causes (A-3…)
    (r"^assureur_([a-j])_p(\d+)_\d+\.png$", None),           # réglages
    (r"^m2_([A-J])-(\d+)\.png$", None),                      # structure
    (r"^([A-J])-(\d+)_.*\.png$", None),                      # causes (D-20_propre…)
    (r"^c_p(\d+)\.png$", "C"),                               # sonde PyMuPDF sur C
    (r"^p(\d+)\.png$", "C"),                                 # désaccords PaddleOCR sur C
]
for f in (racine / "data/essais").rglob("*.png"):
    essai = f.relative_to(racine / "data/essais").parts[0]
    for motif, lettre in FORMES:
        m = re.match(motif, f.name)
        if m:
            L, p = (lettre, m.group(1)) if lettre else (m.group(1), m.group(2))
            ajouter(L, p, f"{essai} (image de page)")
            break

# 4. Morceaux de pages regardés pendant la recherche des causes (scripts versionnés).
ajouter("E", 2, "2026-12-03-premiere-passe-efg (crop_bel.py : morceau de la page)")
ajouter("E", 112, "2026-12-03-premiere-passe-efg (sonde_e112.py)")
# crop_f0eb.py : les deux premiers caractères U+F0EB de H (pages 5 et 9, retrouvées en refaisant sa recherche).
ajouter("H", 5, "2026-12-04-verification-hij (crop_f0eb.py : morceau de la page)")
ajouter("H", 9, "2026-12-04-verification-hij (crop_f0eb.py : morceau de la page)")

out = {"regle": "Toute page de C est exclue (pages scannées, N5 non testé) ; les autres pages listées ici ont été vues.",
       "pages": {k: sorted(v) for k, v in sorted(exclues.items(), key=lambda x: (x[0][0], int(x[0][2:])))}}
sortie.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
par_lettre = {}
for k in out["pages"]:
    par_lettre[k[0]] = par_lettre.get(k[0], 0) + 1
print(f"{len(out['pages'])} pages exclues : {dict(sorted(par_lettre.items()))}")
