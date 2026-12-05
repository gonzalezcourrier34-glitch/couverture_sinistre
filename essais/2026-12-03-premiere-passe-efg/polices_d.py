import sys
from collections import Counter
from pathlib import Path
import pymupdf
from mesure_source import invisible
doc = pymupdf.open(Path(sys.argv[1]) / "assureur_d_habitation_2026.pdf")
c = Counter()
for n in (4, 5, 6, 7):
    for s in doc[n - 1].get_texttrace():
        if invisible(s):
            continue
        t = "".join(chr(ch[0]) for ch in s["chars"])
        for i, ch in enumerate(t):
            if ch in "pP" and (i == 0 or not t[i - 1].isalnum()) and (i + 1 == len(t) or not t[i + 1].isalnum()):
                c[(ch, s["font"], f"avant={repr(t[i-1]) if i else 'début'}", f"après={repr(t[i+1]) if i + 1 < len(t) else 'fin'}")] += 1
print(c.most_common(6))
