"""Liste jetable des désaccords de lecture entre PaddleOCR-VL et PP-OCR (pages scannées du PDF C), pour que Stéphane
tranche lui-même. Produit une page HTML locale (images découpées incluses) ; n'affiche que des comptes.

Un désaccord est un écart de l'alignement mot à mot, bloc par bloc (même rapprochement que mesure_paddle.py), qui
reste après avoir écarté :
- les écarts seulement typographiques (apostrophe ’/', ligatures, NFKC ; la casse est ignorée comme dans Q4) ;
- les coupures en fin de ligne (« résul- » + « tant » = « résultant ») ;
- les mots seulement rangés ailleurs (même mots dans un autre ordre, ou présents dans un autre bloc de la page).
Les écarts d'accent ou de lettre, et les mots lus par un seul outil, restent.
"""
import base64
import difflib
import html
import io
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

import pymupdf
from PIL import Image

PAGES = [4, 6, 7, 8, 31, 36, 53]
DPI = 200
PT = 72 / DPI
MARGE = 12
TEXTE = {"text", "paragraph_title", "doc_title", "abstract", "content", "reference", "footnote", "header",
         "footer", "number", "aside_text", "vision_footnote", "figure_title", "table_title", "chart_title",
         "list", "formula_number", "algorithm"}

pdf, sortie = sys.argv[1], Path(sys.argv[2])
sortie.mkdir(exist_ok=True)
doc = pymupdf.open(pdf)

from paddleocr import PaddleOCR, PaddleOCRVL  # noqa: E402

vl = PaddleOCRVL()
ocr = PaddleOCR(lang="fr", use_doc_orientation_classify=False, use_doc_unwarping=False,
                use_textline_orientation=False)
versions = {}
try:
    import paddleocr
    versions["paddleocr"] = paddleocr.__version__
except Exception:  # noqa: BLE001
    pass


def mots(texte):
    texte = re.sub(r"[#*_|$`>\\]", " ", texte)
    return [m for m in (re.sub(r"^[^\w'’]+|[^\w'’]+$", "", w) for w in texte.split()) if m]


def typo(s):
    """Forme sans les écarts typographiques : NFKC, apostrophes, casse. Les accents restent."""
    return unicodedata.normalize("NFKC", s).replace("’", "'").replace("‘", "'").lower()


def colle(s):
    return re.sub(r"[\s\-]", "", typo(s))


def decoupe(img, rect):
    x0, y0, x1, y1 = rect
    x0, y0 = max(0, int(x0) - MARGE), max(0, int(y0) - MARGE)
    x1, y1 = min(img.width, int(x1) + MARGE), min(img.height, int(y1) + MARGE)
    tampon = io.BytesIO()
    img.crop((x0, y0, x1, y1)).save(tampon, format="PNG")
    return base64.b64encode(tampon.getvalue()).decode("ascii"), (x0, y0, x1, y1)


def union(boites):
    return (min(b[0] for b in boites), min(b[1] for b in boites), max(b[2] for b in boites), max(b[3] for b in boites))


items, compte = [], Counter()
for n in PAGES:
    page = doc[n - 1]
    chemin = sortie / f"p{n}.png"
    page.get_pixmap(dpi=DPI).save(chemin)
    img = Image.open(chemin).convert("RGB")
    r = list(vl.predict(str(chemin)))[0]
    o = list(ocr.predict(str(chemin)))[0]
    j = r.json["res"] if "res" in r.json else r.json
    lignes = [(list(map(float, bx)), tx, float(sc)) for bx, tx, sc
              in zip(o["rec_boxes"], o["rec_texts"], o["rec_scores"], strict=True) if tx.strip()]
    (sortie / f"p{n}.json").write_text(json.dumps({"vl": j, "ocr": [{"boite": b, "texte": t, "score": s}
                                                                     for b, t, s in lignes]},
                                                  ensure_ascii=False), encoding="utf-8")
    mots_ocr_page = {typo(m) for _, tx, _ in lignes for m in mots(tx)}
    blocs = [b for b in j["parsing_res_list"] if b["block_label"] in TEXTE and b["block_content"].strip()]
    mots_vl_page = {typo(m) for b in blocs for m in mots(b["block_content"])}
    invisibles = page.get_text("words")
    for b in blocs:
        x0, y0, x1, y1 = b["block_bbox"]
        dedans = sorted([li for li in lignes
                         if x0 - 5 <= (li[0][0] + li[0][2]) / 2 <= x1 + 5 and y0 - 5 <= (li[0][1] + li[0][3]) / 2 <= y1 + 5],
                        key=lambda e: (e[0][1], e[0][0]))
        a = mots(b["block_content"])
        c, c_ligne = [], []
        for k, (_, tx, _) in enumerate(dedans):
            for m in mots(tx):
                c.append(m)
                c_ligne.append(k)
        sm = difflib.SequenceMatcher(None, [typo(m) for m in a], [typo(m) for m in c], autojunk=False)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                continue
            lu_vl, lu_ocr = " ".join(a[i1:i2]), " ".join(c[j1:j2])
            if colle(lu_vl) == colle(lu_ocr):
                compte["écarté : typographie ou coupure"] += 1
                continue
            if sorted(typo(m) for m in a[i1:i2]) == sorted(typo(m) for m in c[j1:j2]):
                compte["écarté : ordre"] += 1
                continue
            if tag == "delete" and all(typo(m) in mots_ocr_page for m in a[i1:i2]):
                compte["écarté : rangé dans un autre bloc"] += 1
                continue
            if tag == "insert" and all(typo(m) in mots_vl_page for m in c[j1:j2]):
                compte["écarté : rangé dans un autre bloc"] += 1
                continue
            # La zone : les lignes PP-OCR touchées, sinon la ligne voisine, sinon le bloc.
            touchees = sorted(set(c_ligne[j1:j2]))
            if not touchees and c_ligne:
                touchees = [c_ligne[min(j1, len(c_ligne) - 1)]]
            zone = union([dedans[k][0] for k in touchees]) if touchees else (x0, y0, x1, y1)
            image, zone_px = decoupe(img, zone)
            rect_pt = pymupdf.Rect(*(v * PT for v in zone_px))
            temoin = " ".join(w[4] for w in invisibles if pymupdf.Rect(w[:4]).intersects(rect_pt))
            scores = [dedans[k][2] for k in touchees]
            nature = {"replace": "lectures différentes", "delete": "lu par PaddleOCR-VL seul",
                      "insert": "lu par PP-OCR seul"}[tag]
            compte[nature] += 1
            items.append({"id": f"p{n}-{len(items) + 1}", "page": n, "type_bloc": b["block_label"], "nature": nature,
                          "paddleocr_vl": lu_vl, "pp_ocr": lu_ocr, "couche_invisible": temoin,
                          "score_pp_ocr": round(min(scores), 3) if scores else None,
                          "zone_px_200dpi": zone_px, "zone_pt": [round(v, 1) for v in rect_pt], "image": image})
    print(f"p.{n}: {sum(1 for i in items if i['page'] == n)} désaccords", flush=True)

print("comptes :", dict(compte))
(sortie / "desaccords.json").write_text(json.dumps([{k: v for k, v in i.items() if k != "image"} for i in items],
                                                   ensure_ascii=False, indent=1), encoding="utf-8")

# --- page HTML locale : Stéphane tranche, les réponses restent dans le navigateur et s'exportent en JSON ---------
lignes_html = []
for i in items:
    e = html.escape
    lignes_html.append(f"""
<article id="{e(i['id'])}" data-id="{e(i['id'])}">
  <header><b>{e(i['id'])}</b> · page {i['page']} · bloc « {e(i['type_bloc'])} » · {e(i['nature'])}
  {f"· confiance PP-OCR {i['score_pp_ocr']}" if i['score_pp_ocr'] is not None else ""}</header>
  <img src="data:image/png;base64,{i['image']}" alt="zone de la page {i['page']}">
  <table>
    <tr><th>PaddleOCR-VL</th><td class="lu">{e(i['paddleocr_vl']) or '<i>(rien)</i>'}</td></tr>
    <tr><th>PP-OCR</th><td class="lu">{e(i['pp_ocr']) or '<i>(rien)</i>'}</td></tr>
    <tr><th>Couche invisible (indice)</th><td class="indice">{e(i['couche_invisible']) or '<i>(rien)</i>'}</td></tr>
  </table>
  <fieldset>
    <label><input type="radio" name="{e(i['id'])}" value="paddleocr_vl"> PaddleOCR-VL est juste</label>
    <label><input type="radio" name="{e(i['id'])}" value="pp_ocr"> PP-OCR est juste</label>
    <label><input type="radio" name="{e(i['id'])}" value="aucun"> Aucun des deux</label>
    <label><input type="radio" name="{e(i['id'])}" value="illisible"> Illisible sur l'image</label>
    <label class="juste">Lecture juste (si « aucun ») : <input type="text" name="{e(i['id'])}-texte"></label>
  </fieldset>
</article>""")

PAGE = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Désaccords de lecture — PDF C, pages scannées</title>
<style>
 body { font: 15px/1.45 system-ui, sans-serif; max-width: 980px; margin: 0 auto; padding: 1rem 1.25rem 4rem;
        color: #1b1b1b; background: #fafaf8; }
 h1 { font-size: 1.35rem; margin: .5rem 0; }
 .barre { position: sticky; top: 0; background: #fafaf8; padding: .6rem 0; border-bottom: 1px solid #ddd;
          display: flex; gap: 1rem; align-items: center; z-index: 1; }
 article { background: #fff; border: 1px solid #ddd; border-radius: 6px; padding: .8rem 1rem; margin: 1rem 0; }
 article.fait { border-left: 5px solid #2e7d32; }
 header { color: #555; font-size: .9rem; margin-bottom: .5rem; }
 img { max-width: 100%; border: 1px solid #ccc; display: block; margin: .4rem 0; image-rendering: auto; }
 table { border-collapse: collapse; width: 100%; margin: .4rem 0; }
 th { text-align: left; width: 13rem; font-weight: 600; color: #333; padding: .2rem .5rem .2rem 0; vertical-align: top; }
 td.lu { font: 16px/1.4 ui-monospace, Consolas, monospace; padding: .2rem 0; }
 td.indice { color: #777; font: 14px ui-monospace, Consolas, monospace; }
 fieldset { border: none; padding: 0; display: flex; flex-wrap: wrap; gap: .4rem 1.2rem; }
 label.juste input { width: 18rem; }
 button { font: inherit; padding: .35rem .8rem; }
</style></head><body>
<h1>Désaccords de lecture : PaddleOCR-VL et PP-OCR — PDF C, pages scannées</h1>
<p>Pour chaque zone, choisis la lecture juste d'après l'image. La couche invisible du PDF n'est qu'un indice (souvent
fautive). Les réponses sont gardées dans ce navigateur ; « Exporter » les enregistre dans un fichier JSON.</p>
<div class="barre"><span id="avance"></span><button id="exporter">Exporter les réponses (JSON)</button></div>
__ITEMS__
<script>
const CLE = "desaccords-pdf-c-v1";
const DONNEES = __DONNEES__;
const reponses = JSON.parse(localStorage.getItem(CLE) || "{}");
function maj() {
  let faits = 0;
  for (const a of document.querySelectorAll("article")) {
    const r = reponses[a.dataset.id];
    const ok = r && r.choix && (r.choix !== "aucun" || (r.texte || "").trim());
    a.classList.toggle("fait", !!ok);
    if (ok) faits++;
  }
  document.getElementById("avance").textContent = faits + " / " + DONNEES.length + " tranchés";
}
for (const a of document.querySelectorAll("article")) {
  const id = a.dataset.id, r = reponses[id] || {};
  if (r.choix) a.querySelector(`input[value="${r.choix}"]`).checked = true;
  if (r.texte) a.querySelector(`input[name="${id}-texte"]`).value = r.texte;
  a.addEventListener("input", () => {
    const choix = a.querySelector("input[type=radio]:checked");
    reponses[id] = { choix: choix ? choix.value : null, texte: a.querySelector(`input[name="${id}-texte"]`).value };
    localStorage.setItem(CLE, JSON.stringify(reponses));
    maj();
  });
}
document.getElementById("exporter").onclick = () => {
  const sortie = DONNEES.map(d => ({ ...d, reponse: reponses[d.id] || null }));
  const blob = new Blob([JSON.stringify(sortie, null, 1)], { type: "application/json" });
  const lien = Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob),
                                                             download: "verite-desaccords-pdf-c.prive.json" });
  lien.click();
};
maj();
</script></body></html>"""

donnees = json.dumps([{k: v for k, v in i.items() if k != "image"} for i in items], ensure_ascii=False)
(sortie / "desaccords.html").write_text(
    PAGE.replace("__ITEMS__", "".join(lignes_html)).replace("__DONNEES__", donnees.replace("</", "<\\/")),
    encoding="utf-8")
print(f"{len(items)} désaccords écrits dans desaccords.html")
