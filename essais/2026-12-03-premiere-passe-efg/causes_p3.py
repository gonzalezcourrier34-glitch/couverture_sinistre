"""Causes de P3 sur E : quels caractères, quelle police, combien par bloc. Codes et comptes seulement."""
import sys, unicodedata
from collections import Counter
import pymupdf
doc = pymupdf.open(sys.argv[1])
codes, polices, par_bloc, seuls_dans_mot, total_car = Counter(), Counter(), [], Counter(), 0
for page in doc:
    for b in page.get_text("rawdict")["blocks"]:
        if b["type"]: continue
        car = [(c["c"], s["font"]) for l in b["lines"] for s in l["spans"] for c in s["chars"] if not c["c"].isspace()]
        mauvais = [(ch, f) for ch, f in car if ch == "�" or unicodedata.category(ch) in ("Co", "Cc")]
        total_car += len(car)
        if car and len(mauvais) / len(car) > 0.01:
            par_bloc.append(len(mauvais) / len(car))
        for ch, f in mauvais:
            codes[f"U+{ord(ch):04X} {unicodedata.category(ch)}"] += 1
            polices[f] += 1
print("caractères illisibles par code :", codes.most_common(8))
print("par police :", polices.most_common(5))
s = sorted(par_bloc)
print(f"blocs au-dessus de 1 % : {len(s)} ; part illisible dans ces blocs : min {s[0]:.1%}, médiane {s[len(s)//2]:.1%}, max {s[-1]:.1%}")
print("caractères visibles en tout :", total_car, "; illisibles :", sum(codes.values()))
