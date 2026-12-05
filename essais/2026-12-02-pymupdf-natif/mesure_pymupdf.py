"""Mesure jetable : ce que PyMuPDF voit des règles « PDF natifs seulement » (décision 27)."""
import sys
from collections import Counter
import pymupdf

SEUIL = 0.9


def mesurer(doc, nom):
    meta = doc.metadata or {}
    print(f"\n{nom} | pages {doc.page_count} | mot de passe {doc.needs_pass} | chiffré {doc.is_encrypted}"
          f" | producteur {meta.get('producer')!r} | créateur {meta.get('creator')!r}")
    invisibles, refus, signal, modes, rotations = {}, [], [], Counter(), Counter()
    for page in doc:
        rotations[page.rotation] += 1
        inv = vis = 0
        for span in page.get_texttrace():
            n = sum(1 for c in span["chars"] if chr(c[0]).strip())
            modes[(span["type"], span.get("opacity", 1) == 0)] += n
            if span["type"] == 3 or span.get("opacity", 1) == 0:
                inv += n
            else:
                vis += n
        aire = page.rect.width * page.rect.height
        pleine = False
        for im in page.get_image_info():
            r = pymupdf.Rect(im["bbox"]) & page.rect
            if not r.is_empty and r.width * r.height >= SEUIL * aire:
                pleine = True
        n = page.number + 1
        if inv:
            invisibles[n] = inv
            refus.append(f"p.{n} texte invisible ({inv})")
        if pleine and not vis:
            refus.append(f"p.{n} image pleine page sans texte")
        elif pleine:
            signal.append(f"p.{n} image de fond")
        elif not vis:
            signal.append(f"p.{n} sans texte")
    print(f"   caractères par (mode de rendu, opacité nulle) : {dict(modes)} | rotations : {dict(rotations)}")
    print(f"   REFUS : {refus or 'aucun'}")
    print(f"   signalés : {signal or 'aucun'}")


print("PyMuPDF", pymupdf.__version__)
# Témoin : un PDF fabriqué ici, page 1 en texte normal, page 2 en texte invisible (mode 3, comme un scan + OCR).
temoin = pymupdf.open()
temoin.new_page().insert_text((72, 72), "Texte visible du contrat")
p2 = temoin.new_page()
p2.insert_image(p2.rect, stream=pymupdf.Pixmap(pymupdf.csGRAY, pymupdf.IRect(0, 0, 50, 70), 0).tobytes("png"))
p2.insert_text((72, 72), "Texte reconnu par OCR", render_mode=3)
mesurer(pymupdf.open("pdf", temoin.tobytes()), "TÉMOIN fabriqué (p.2 = scan simulé)")
for chemin in sys.argv[1:]:
    mesurer(pymupdf.open(chemin), chemin.split("/")[-1])
