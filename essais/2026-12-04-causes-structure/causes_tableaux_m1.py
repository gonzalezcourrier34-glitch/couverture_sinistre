"""Étape 2 : pourquoi find_tables() rate ou mélange les tableaux de H-59, I-10, A-3. Diagnostic seulement, rien n'est
réglé. Traits et rectangles dessinés, tableaux trouvés (réglage par défaut, puis à titre d'essai la stratégie
« text »), et une image de chaque page avec les cadres, pour la regarder. Comptes et coordonnées seulement."""
import sys
from pathlib import Path

import pymupdf

contrats, sortie = Path(sys.argv[1]), Path(sys.argv[2])
sortie.mkdir(exist_ok=True)
for cle in sys.argv[3:]:
    L, p = cle.split("-")
    page = pymupdf.open(next(contrats.glob(f"assureur_{L.lower()}_*.pdf")))[int(p) - 1]
    dessins = page.get_drawings()
    h_traits = v_traits = rects_pleins = rects_vides = 0
    for d in dessins:
        for it in d["items"]:
            if it[0] == "l":
                a, b = it[1], it[2]
                if abs(a.y - b.y) < 1 and abs(a.x - b.x) > 5:
                    h_traits += 1
                elif abs(a.x - b.x) < 1 and abs(a.y - b.y) > 5:
                    v_traits += 1
            elif it[0] in ("re", "qu"):
                if d.get("fill") is not None and d.get("color") is None:
                    rects_pleins += 1
                else:
                    rects_vides += 1
    print(f"\n{cle} : {len(dessins)} dessins ; traits horizontaux {h_traits}, verticaux {v_traits} ; "
          f"rectangles remplis sans bord {rects_pleins}, avec bord {rects_vides}")
    pix = page.get_pixmap(dpi=100)
    pix.save(sortie / f"{cle}.png")
    img = pymupdf.open()
    ip = img.new_page(width=page.rect.width, height=page.rect.height)
    ip.insert_image(ip.rect, filename=str(sortie / f"{cle}.png"))
    couleurs = {"lines": (1, 0, 0), "text": (0, 0, 1), "lines_strict": (0, 0.6, 0)}
    for strat in ("lines", "lines_strict", "text"):
        try:
            tabs = page.find_tables(strategy=strat).tables
        except Exception as e:  # noqa: BLE001
            print(f"  {strat} : erreur {type(e).__name__}")
            continue
        desc = []
        for t in tabs:
            r = pymupdf.Rect(t.bbox)
            desc.append(f"[{r.x0:.0f},{r.y0:.0f} {r.width:.0f}x{r.height:.0f} ; {t.row_count}x{t.col_count}]")
            ip.draw_rect(r, color=couleurs[strat], width=2 if strat == "lines" else 1)
        print(f"  {strat:12} : {len(tabs)} tableau(x) {' '.join(desc)}")
    img.save(sortie / f"{cle}_cadres.pdf")
    img[0].get_pixmap(dpi=100).save(sortie / f"{cle}_cadres.png")
