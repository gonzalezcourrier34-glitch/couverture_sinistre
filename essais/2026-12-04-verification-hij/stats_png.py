import sys
from pathlib import Path
import pymupdf
for f in sorted(Path(sys.argv[1]).glob("image-*.png")):
    p = pymupdf.Pixmap(str(f))
    s = p.samples
    vals = s[:: max(1, len(s) // 20000)]
    moy = sum(vals) / max(1, len(vals))
    print(f"{f.name:34} {p.width:5}x{p.height:<5} canaux {p.n} moyenne {moy:5.0f} {'UNIFORME ?' if max(vals) - min(vals) < 10 else ''}")
