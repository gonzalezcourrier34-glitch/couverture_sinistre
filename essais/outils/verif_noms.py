"""Cherche les vrais noms d'assureurs (noms.prive.json) dans les fichiers donnés, sans jamais les afficher."""
import json, sys
from pathlib import Path
noms = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
def valeurs(x):
    if isinstance(x, dict):
        for k, v in x.items():
            if k != "par":  # « par » est le remplacement anonyme (« Assureur A »), pas un vrai nom
                yield from valeurs(v)
    elif isinstance(x, list):
        for v in x:
            yield from valeurs(v)
    elif isinstance(x, str) and len(x) >= 3 and not x.startswith("assureur"):
        yield x
mots = {v.lower() for v in valeurs(noms)}
print(len(mots), "noms ou variantes cherchés")
for f in sys.argv[2:]:
    t = Path(f).read_text(encoding="utf-8", errors="replace").lower()
    n = sum(t.count(m) for m in mots)
    if n:
        print("TROUVÉ dans", f, ":", n)
print("fin")
