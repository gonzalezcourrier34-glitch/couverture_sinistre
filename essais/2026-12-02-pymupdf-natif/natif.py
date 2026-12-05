import sys
import pdfplumber
for chemin in sys.argv[1:]:
    with pdfplumber.open(chemin) as pdf:
        doc = pdf.doc
        chiffre = bool(getattr(doc, "encryption", None))
        info = doc.info[0] if doc.info else {}
        def v(k):
            x = info.get(k)
            x = x.resolve() if hasattr(x, "resolve") else x
            return x.decode("latin-1", "replace") if isinstance(x, bytes) else x
        sans_texte, pleine = [], []
        for p in pdf.pages:
            if not any(c["text"].strip() for c in p.chars):
                sans_texte.append(p.page_number)
            aire = float(p.width * p.height)
            for im in p.images:
                w = min(im["x1"], p.width) - max(im["x0"], 0)
                h = min(im["bottom"], p.height) - max(im["top"], 0)
                if w > 0 and h > 0 and w * h >= 0.9 * aire:
                    pleine.append((p.page_number, len(p.chars)))
                    break
        print(chemin.split("/")[-1], "| pages", len(pdf.pages), "| chiffre", chiffre,
              "| Producer", repr(v("Producer")), "| Creator", repr(v("Creator")))
        print("   sans texte :", sans_texte, "| image >= 90 % de la page (page, nb caracteres) :", pleine)
