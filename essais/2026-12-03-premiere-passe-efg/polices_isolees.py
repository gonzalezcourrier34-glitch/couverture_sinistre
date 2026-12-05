"""Polices des lettres isolées (P4) et coupures de mots entre deux morceaux de texte. Comptes seulement."""
import sys
from collections import Counter
from pathlib import Path
import pymupdf
from mesure_source import invisible
d = Path(sys.argv[1])
for nom, pages in (("assureur_b_habitation_2017", [5, 80, 82, 88, 107]), ("assureur_d_habitation_2026", [4, 5, 6, 7])):
    doc = pymupdf.open(d / f"{nom}.pdf")
    polices, apos = Counter(), 0
    for n in pages:
        spans = [s for s in doc[n - 1].get_texttrace() if not invisible(s)]
        for i, s in enumerate(spans):
            t = "".join(chr(c[0]) for c in s["chars"]).strip()
            if len(t) == 1 and t.isalpha():
                polices[(t, s["font"])] += 1
            if t.endswith("’") and i + 1 < len(spans):
                apos += 1
    print(nom[:10], "lettre seule dans un morceau à elle (lettre, police) :", polices.most_common(5),
          "| morceaux finissant par une apostrophe :", apos)
