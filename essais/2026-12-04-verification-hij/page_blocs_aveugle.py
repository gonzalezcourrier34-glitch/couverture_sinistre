"""Page locale du jugement à l'aveugle (critère 1) : chaque bloc de la liste, son image et le texte extrait.
La page ne contient ni la règle qui a décidé, ni si le bloc a été déclenché : seulement un identifiant (B001…).
Les caractères qu'on ne voit pas (catégories Co, Cc, Cf, Cn, Cs, et U+FFFD) sont montrés par leur code, tous de la
même façon, qu'ils comptent pour P3 ou non. N'affiche que des comptes dans le terminal."""
import html
import json
import sys
import unicodedata
from pathlib import Path

import pymupdf

contrats, liste_f, sortie = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
dossier = sortie.with_suffix(".d")
dossier.mkdir(parents=True, exist_ok=True)
liste = json.loads(liste_f.read_text(encoding="utf-8"))
docs = {L: pymupdf.open(next(contrats.glob(f"assureur_{L.lower()}_*.pdf"))) for L in {b["lettre"] for b in liste}}


def invisible(span):
    return span["type"] == 3 or span.get("opacity", 1) == 0


def montrer(ch):
    if ch == "�" or unicodedata.category(ch) in ("Co", "Cc", "Cf", "Cn", "Cs") and ch not in "\n":
        return f'<span class="code">U+{ord(ch):04X}</span>'
    return html.escape(ch)


items = []
for b in liste:
    page = docs[b["lettre"]][b["page"] - 1]
    inv = [pymupdf.Rect(s["bbox"]) for s in page.get_texttrace() if invisible(s)]
    bloc = next(x for x in page.get_text("rawdict", flags=pymupdf.TEXTFLAGS_WORDS)["blocks"]
                if x["type"] == 0 and x["number"] == b["numero"])
    lignes = []
    for li in bloc["lines"]:
        cars = [ch["c"] for s in li["spans"] for ch in s["chars"]
                if not any(r.contains(pymupdf.Point((ch["bbox"][0] + ch["bbox"][2]) / 2,
                                                    (ch["bbox"][1] + ch["bbox"][3]) / 2)) for r in inv)]
        lignes.append("".join(montrer(ch) for ch in cars))
    r = pymupdf.Rect(b["rect"]) + (-4, -4, 4, 4)
    page.get_pixmap(clip=r & page.rect, dpi=150).save(dossier / f"{b['id']}.png")
    items.append({"id": b["id"], "texte": "<br>".join(lignes)})

HTML = """<!doctype html><html lang="fr"><meta charset="utf-8"><title>Blocs H, I, J : propre ou abîmé ?</title>
<style>
body{font:15px system-ui,sans-serif;margin:24px;max-width:1300px;color:#222}
.bloc{display:grid;grid-template-columns:1fr 1fr 170px;gap:14px;border:1px solid #ddd;border-radius:6px;padding:10px;margin:10px 0}
.bloc img{max-width:100%;border:1px solid #eee}
.texte{font-family:ui-monospace,Consolas,monospace;font-size:13px;white-space:normal;background:#fafafa;padding:6px}
.code{background:#ffe9a8;border:1px solid #d9b44a;border-radius:3px;font-size:11px;padding:0 2px;margin:0 1px}
.barre{position:sticky;top:0;background:#fff;padding:8px 0;border-bottom:1px solid #ccc;z-index:2}
button{font-size:15px;padding:6px 14px}
</style>
<div class="barre"><b>Propre ou abîmé ?</b> — <span id="etat"></span> <button onclick="exporter()">Exporter</button></div>
<p>À gauche, le bloc tel qu'il est imprimé ; au milieu, le texte que PyMuPDF en tire (un caractère qu'on ne voit pas
est montré par son code, <span class="code">U+XXXX</span>, quel qu'il soit).</p>
<p><b>Abîmé</b> : des mots ou des lettres du texte imprimé sont faux, manquants, ou remplacés par des signes.
<b>Propre</b> : les mots sont justes ; un signe de puce ou de mise en page codé autrement (un code à la place
d'une puce, d'une tabulation) ne compte pas.</p>
<div id="corps"></div>
<script>
const D = __DONNEES__, CLE = "blocs-hij-aveugle-v1";
const v = JSON.parse(localStorage.getItem(CLE) || "{}");
function etat(){document.getElementById("etat").textContent = `blocs jugés ${Object.keys(v).length}/${D.length}`;}
const c = document.getElementById("corps");
for (const b of D){
  const e = document.createElement("div"); e.className = "bloc";
  e.innerHTML = `<div><b>${b.id}</b><br><img loading="lazy" src="__DOSSIER__/${b.id}.png"></div>
    <div class="texte">${b.texte}</div>
    <div><label><input type="radio" name="${b.id}" value="propre"> propre</label><br>
         <label><input type="radio" name="${b.id}" value="abime"> abîmé</label></div>`;
  for (const r of e.querySelectorAll("input")){
    r.checked = v[b.id] === r.value;
    r.onchange = () => {v[b.id] = r.value; localStorage.setItem(CLE, JSON.stringify(v)); etat();};
  }
  c.append(e);
}
etat();
function exporter(){
  if (Object.keys(v).length < D.length && !confirm("Tout n'est pas jugé. Exporter quand même ?")) return;
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify({jugements: v, exporte_le: new Date().toISOString()}, null, 1)],
                                        {type: "application/json"}));
  a.download = "verite-blocs-hij.prive.json"; a.click();
}
</script></html>"""
sortie.write_text(HTML.replace("__DONNEES__", json.dumps(items, ensure_ascii=False)).replace("__DOSSIER__", dossier.name),
                  encoding="utf-8")
print(f"{len(items)} blocs ; page : {sortie}")
