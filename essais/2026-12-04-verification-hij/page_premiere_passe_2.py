"""Page locale d'annotation pour la vérification de la première passe (E, F, G).
Chaque image différente, une fois ; une vignette de chaque page, pour cocher les pages scannées.
N'affiche aucun résultat des règles P1 à P4. Rien n'est lu ni affiché dans le terminal, sauf des comptes."""
import json
import sys
from pathlib import Path

import pymupdf

contrats, sortie = Path(sys.argv[1]), Path(sys.argv[2])
dossier = sortie.with_suffix(".d")          # premiere-passe.prive.d : ignoré par git (data/lecture/*.prive.*)
dossier.mkdir(parents=True, exist_ok=True)

donnees = []
for lettre in sys.argv[3]:
    chemin = next(contrats.glob(f"assureur_{lettre}_*.pdf"))
    doc = pymupdf.open(chemin)
    images, vues = [], {}
    masques = {x: m for p in doc for (x, m, *_) in p.get_images(full=True)}
    for page in doc:
        en_ligne = 0
        for im in page.get_image_info(xrefs=True):
            r = pymupdf.Rect(im["bbox"]) & page.rect
            if r.is_empty or r.get_area() <= 0:
                continue
            x = im["xref"]
            if x:
                cle, ident = x, f"{lettre.upper()}-{x}"
            else:   # image écrite dans la page elle-même (sans xref) : une par placement, jamais regroupées
                en_ligne += 1
                cle = ident = f"{lettre.upper()}-p{page.number + 1}-en-ligne-{en_ligne}"
            if cle not in vues:
                vues[cle] = {"id": ident, "pages": [], "part": 0.0, "points": [round(r.width, 1), round(r.height, 1)],
                             "pixels": [im["width"], im["height"]], "masque": bool(masques.get(x))}
                if x:
                    pix = pymupdf.Pixmap(doc, x)
                    if pix.alpha:
                        pix = pymupdf.Pixmap(pix, 0)
                    if pix.colorspace and pix.colorspace.n not in (1, 3):
                        pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
                    if masques.get(x):   # masque de transparence : appliqué, sur fond blanc, comme à l'affichage
                        pix = pymupdf.Pixmap(pix, pymupdf.Pixmap(doc, masques[x]))
                else:
                    # Image écrite dans la page : on prend l'image elle-même (bloc image de get_text("dict"), même
                    # rectangle), jamais une découpe du rendu, qui montrerait le texte natif posé par-dessus.
                    # Même rang dans les deux listes (même ordre de dessin), et même taille en pixels.
                    tous = [b for b in page.get_text("dict")["blocks"] if b["type"] == 1]
                    rang = page.get_image_info(xrefs=True).index(im)
                    blocs = [tous[rang]] if rang < len(tous) and (tous[rang]["width"], tous[rang]["height"]) == \
                        (im["width"], im["height"]) else []
                    if not blocs:
                        raise SystemExit(f"{ident} : image introuvable dans les blocs de la page")
                    pix = pymupdf.Pixmap(blocs[0]["image"])
                    if pix.alpha:
                        pix = pymupdf.Pixmap(pix, 0)
                    if pix.colorspace and pix.colorspace.n not in (1, 3):
                        pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
                    if blocs[0].get("mask"):
                        pix = pymupdf.Pixmap(pix, pymupdf.Pixmap(blocs[0]["mask"]))
                    vues[cle]["masque"] = bool(blocs[0].get("mask"))
                nom = f"image-{ident.lower()}.png"
                pix.save(dossier / nom)
                vues[cle]["fichier"] = nom
            vues[cle]["pages"].append(page.number + 1)
            vues[cle]["part"] = max(vues[cle]["part"], r.get_area() / page.rect.get_area())
    for v in vues.values():
        images.append(v)
    pages = []
    for page in doc:
        n = page.number + 1
        page.get_pixmap(dpi=30).save(dossier / f"vignette-{lettre}-{n}.png")
        page.get_pixmap(dpi=100).save(dossier / f"page-{lettre}-{n}.png")
        pages.append(n)
    donnees.append({"lettre": lettre.upper(), "pages": pages, "images": images})
    print(f"{lettre.upper()} : {len(pages)} pages, {len(images)} images différentes", flush=True)

HTML = """<!doctype html><html lang="fr"><meta charset="utf-8"><title>Vérité de la première passe (__TITRE__)</title>
<style>
body{font:15px system-ui,sans-serif;margin:24px;max-width:1200px;color:#222}
h2{margin-top:40px;border-bottom:1px solid #ccc}
.image{display:flex;gap:16px;align-items:flex-start;border:1px solid #ddd;padding:12px;margin:12px 0;border-radius:6px}
.image img{max-width:420px;max-height:300px;min-width:120px;min-height:40px;object-fit:contain;
  image-rendering:pixelated;border:1px solid #eee;background:#fff}
.grille{display:flex;flex-wrap:wrap;gap:6px}
.vig{border:3px solid transparent;cursor:pointer;text-align:center;font-size:12px}
.vig.scan{border-color:#c0392b;background:#fbe9e7}
.vig img{display:block;width:90px}
#zoom{position:fixed;inset:0;background:#000c;display:none;align-items:center;justify-content:center}
#zoom img{max-height:95vh;max-width:95vw;background:#fff}
.barre{position:sticky;top:0;background:#fff;padding:8px 0;border-bottom:1px solid #ccc;z-index:2}
button{font-size:15px;padding:6px 14px}
</style>
<div class="barre"><b>Première passe : la vérité</b> — <span id="etat"></span>
<button onclick="exporter()">Exporter</button></div>
<p>Pour chaque <b>image</b> : contient-elle du texte, quel qu'il soit (logo compris) ? Pour chaque PDF : cliquez sur
les <b>pages scannées</b> (bord rouge) ; un double-clic agrandit la page. Aucun résultat des règles n'est montré.</p>
<div id="corps"></div><div id="zoom" onclick="this.style.display='none'"><img></div>
<script>
const D = __DONNEES__, CLE = "premiere-passe-" + "__LETTRES__" + "-v1";
const v = JSON.parse(localStorage.getItem(CLE) || '{"images":{},"scannees":{},"fini":{}}');
function garder(){localStorage.setItem(CLE, JSON.stringify(v)); etat();}
function etat(){
  const n = D.reduce((s,d)=>s+d.images.length,0), f = Object.keys(v.images).length;
  const fini = D.filter(d=>v.fini[d.lettre]).map(d=>d.lettre).join(", ") || "aucun";
  document.getElementById("etat").textContent = `images jugées ${f}/${n} ; PDF dont les pages sont vues : ${fini}`;
}
function rendre(){
  const c = document.getElementById("corps");
  for (const d of D){
    const h = document.createElement("h2"); h.textContent = "PDF " + d.lettre; c.append(h);
    const t = document.createElement("h3"); t.textContent = "Images différentes (" + d.images.length + ")"; c.append(t);
    for (const im of d.images){
      const b = document.createElement("div"); b.className = "image";
      const pages = im.pages.length > 8 ? im.pages.slice(0,8).join(", ") + ` … (${im.pages.length} pages)` : im.pages.join(", ");
      b.innerHTML = `<img src="${DOSSIER}/${im.fichier}"><div><b>${im.id}</b><br>pages : ${pages}<br>
        taille : ${im.points[0]} × ${im.points[1]} points (${im.pixels[0]} × ${im.pixels[1]} pixels)
        ${im.masque ? "; masque de transparence appliqué" : ""}<br>
        part de la page : ${(im.part*100).toFixed(2)} %<br><br>
        <label><input type="radio" name="${im.id}" value="texte"> contient du texte</label><br>
        <label><input type="radio" name="${im.id}" value="sans"> pas de texte</label></div>`;
      for (const r of b.querySelectorAll("input")){
        r.checked = v.images[im.id] === r.value;
        r.onchange = () => {v.images[im.id] = r.value; garder();};
      }
      c.append(b);
    }
    const t2 = document.createElement("h3"); t2.textContent = "Pages (" + d.pages.length + ") : cliquez les pages scannées"; c.append(t2);
    const g = document.createElement("div"); g.className = "grille";
    const sc = new Set(v.scannees[d.lettre] || []);
    for (const n of d.pages){
      const e = document.createElement("div"); e.className = "vig" + (sc.has(n) ? " scan" : "");
      e.innerHTML = `<img loading="lazy" src="${DOSSIER}/vignette-${d.lettre.toLowerCase()}-${n}.png">p.${n}`;
      e.onclick = () => {sc.has(n) ? sc.delete(n) : sc.add(n); e.classList.toggle("scan");
                         v.scannees[d.lettre] = [...sc].sort((a,b)=>a-b); garder();};
      e.ondblclick = () => {const z = document.getElementById("zoom");
                            z.querySelector("img").src = `${DOSSIER}/page-${d.lettre.toLowerCase()}-${n}.png`; z.style.display = "flex";};
      g.append(e);
    }
    c.append(g);
    const f = document.createElement("label");
    f.innerHTML = `<br><input type="checkbox"> J'ai vu toutes les pages de ${d.lettre} (aucune case rouge = aucune page scannée)`;
    const cb = f.querySelector("input"); cb.checked = !!v.fini[d.lettre];
    cb.onchange = () => {v.fini[d.lettre] = cb.checked; garder();};
    c.append(f);
  }
  etat();
}
function exporter(){
  const n = D.reduce((s,d)=>s+d.images.length,0);
  if (Object.keys(v.images).length < n || D.some(d=>!v.fini[d.lettre])) {
    if (!confirm("Tout n'est pas jugé. Exporter quand même ?")) return;
  }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify({...v, exporte_le: new Date().toISOString()}, null, 1)],
                                        {type: "application/json"}));
  a.download = "verite-premiere-passe-__LETTRES__.prive.json"; a.click();
}
const DOSSIER = "__DOSSIER__";
rendre();
</script></html>"""
sortie.write_text(HTML.replace("__DONNEES__", json.dumps(donnees)).replace("__DOSSIER__", dossier.name),
                  encoding="utf-8")
print("page :", sortie)
t = sortie.read_text(encoding="utf-8")
t = t.replace("__LETTRES__", sys.argv[3]).replace("__TITRE__", ", ".join(sys.argv[3].upper()))
sortie.write_text(t, encoding="utf-8")
