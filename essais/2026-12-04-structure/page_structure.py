"""Page locale d'annotation de la mesure de structure (criteres_structure.md, version 2).
Pages anonymisées (Page 01…25, dans l'ordre tiré), lectures anonymisées (Lecture A / B, ordre tiré au hasard) :
ni le PDF, ni la page, ni la méthode ne sont montrés. La correspondance reste dans le dossier de travail
(structure/correspondance.json). N'affiche que des comptes dans le terminal."""
import json
import random
import sys
from pathlib import Path

import pymupdf

contrats, tirage_f, travail, sortie = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
dossier = sortie.with_suffix(".d")
dossier.mkdir(parents=True, exist_ok=True)
tirage = json.loads(tirage_f.read_text(encoding="utf-8"))
m = {k: json.loads((travail / f"{k}.json").read_text(encoding="utf-8"))["blocs"] for k in ("m1", "m2")}
rnd = random.Random(tirage["graine"] + 1)
docs = {}

pages, correspondance = [], {}
for k, cle in enumerate(tirage["ordre"], start=1):
    L, p = cle.split("-")
    if L not in docs:
        docs[L] = pymupdf.open(next(contrats.glob(f"assureur_{L.lower()}_*.pdf")))
    page = docs[L][int(p) - 1]
    pid = f"Page {k:02d}"
    page.get_pixmap(dpi=110).save(dossier / f"page-{k:02d}.png")
    methodes = [x for x in ("m1", "m2") if cle in m[x]]
    rnd.shuffle(methodes)
    lectures = []
    for nom, x in zip("AB", methodes, strict=False):
        lid = f"{pid} · Lecture {nom}" if len(methodes) > 1 else f"{pid} · Lecture"
        correspondance[lid] = {"page": cle, "methode": x}
        blocs = [{"type": b["type"], "zone": b["zone"], "rect": b["rect"], "grille": b.get("grille"),
                  "html": b["texte"] if x == "m2" and b["type"] == "tableau" else None} for b in m[x][cle]]
        lectures.append({"id": lid, "blocs": blocs})
    pages.append({"id": pid, "image": f"page-{k:02d}.png", "largeur": page.rect.width, "hauteur": page.rect.height,
                  "lectures": lectures})
(travail / "correspondance.json").write_text(json.dumps(correspondance, indent=1), encoding="utf-8")

HTML = r"""<!doctype html><html lang="fr"><meta charset="utf-8"><title>Structure des pages : annotation</title>
<style>
body{font:14px system-ui,sans-serif;margin:0;color:#222}
.barre{position:sticky;top:0;background:#fff;padding:8px 16px;border-bottom:1px solid #ccc;z-index:5;display:flex;gap:12px;align-items:center}
.lecture{display:grid;grid-template-columns:minmax(420px,1fr) minmax(480px,1fr);gap:16px;padding:16px;border-bottom:6px solid #ddd}
.fig{position:sticky;top:52px;align-self:start}
.fig svg{width:100%;height:auto;border:1px solid #ccc}
.fig rect{fill:none;stroke-width:1.6}
.fig rect.texte{stroke:#2563eb}.fig rect.image{stroke:#16a34a}.fig rect.tableau{stroke:#dc2626;stroke-width:2.4}
.fig rect.vu{fill:#facc1555}
.fig text{font:bold 11px system-ui;fill:#111;paint-order:stroke;stroke:#fff;stroke-width:3px}
.bloc{border:1px solid #e3e3e3;border-radius:5px;padding:6px 8px;margin:6px 0}
.bloc.fait{background:#f4fbf4}
.bloc b{display:inline-block;min-width:34px}
.bloc select{font-size:13px;margin-right:6px}
.grille{overflow:auto;max-height:340px;margin:6px 0;border:1px solid #eee}
.grille table{border-collapse:collapse;font-size:12px}.grille td,.grille th{border:1px solid #999;padding:2px 4px;vertical-align:top}
.page{padding:6px 16px;background:#f6f6f6;border-bottom:1px solid #ddd}
h2{margin:0;padding:12px 16px;background:#333;color:#fff;font-size:16px}
button{font-size:13px;padding:4px 10px}
.aide{padding:8px 16px;max-width:1100px}
</style>
<div class="barre"><b>Structure des pages</b> <span id="etat"></span> <button onclick="exporter()">Exporter</button></div>
<div class="aide">
<p>25 pages, chacune lue par une ou deux méthodes (« Lecture A », « Lecture B »), sans leur nom. Les blocs sont
dessinés et numérotés dans l'ordre de lecture : <span style="color:#2563eb">bleu</span> texte,
<span style="color:#16a34a">vert</span> image, <span style="color:#dc2626">rouge</span> tableau. Passer sur un bloc de
la liste le surligne.</p>
<p><b>Pour chaque bloc</b> : découpe (juste / coupé : un paragraphe en plusieurs blocs / fusionné : plusieurs paragraphes
dans un bloc, et si fusionné, grave : deux colonnes ou deux articles différents) ; type et zone (justes, ou le bon).
<b>Pour chaque tableau trouvé</b> : la grille (juste / cases mal placées / tableau coupé).
<b>Pour chaque lecture</b> : l'ordre du corps s'il est faux (les numéros dans le bon ordre), le texte oublié, et combien
des tableaux de la page elle a trouvés. <b>Pour chaque page, une fois</b> : combien de tableaux elle contient
(un contenu en rangées et colonnes où la place d'une case dit à quoi elle se rapporte ; pas une liste sur deux colonnes).</p>
<p>Rien n'est coché au départ. Le bouton « les blocs sans réponse sont justes » n'agit que si vous cliquez dessus.</p>
</div>
<div id="corps"></div>
<script>
const D = __DONNEES__, CLE = "structure-v1";
const v = JSON.parse(localStorage.getItem(CLE) || '{"pages":{},"lectures":{}}');
const garder = () => {localStorage.setItem(CLE, JSON.stringify(v)); etat();};
const L = id => (v.lectures[id] ??= {blocs:{}});
const B = (id, n) => (L(id).blocs[n] ??= {});
function complet(b, bl){
  if (!b.decoupe || !b.type || !b.zone) return false;
  if (b.decoupe === "fusionne" && b.grave === undefined) return false;
  if (bl.type === "tableau" && !b.grille) return false;
  return true;
}
function etat(){
  let n = 0, f = 0, l = 0, lf = 0;
  for (const p of D) for (const le of p.lectures){
    l++; const x = v.lectures[le.id] || {blocs:{}};
    if (x.ordre !== undefined && x.oubli && x.trouves !== undefined) lf++;
    le.blocs.forEach((bl, i) => {n++; if (complet(x.blocs[i+1] || {}, bl)) f++;});
  }
  const pf = D.filter(p => v.pages[p.id] !== undefined).length;
  document.getElementById("etat").textContent = `blocs ${f}/${n} · lectures ${lf}/${l} · pages (tableaux comptés) ${pf}/${D.length}`;
}
function sel(nom, options, valeur, change){
  const s = document.createElement("select"); s.title = nom;
  s.innerHTML = `<option value="">${nom} ?</option>` + options.map(([k, t]) => `<option value="${k}">${t}</option>`).join("");
  s.value = valeur ?? ""; s.onchange = () => change(s.value || undefined); return s;
}
function grille(bl){
  const d = document.createElement("div"); d.className = "grille";
  if (bl.grille){
    const t = document.createElement("table");
    for (const r of bl.grille){
      const tr = t.insertRow();
      for (const c of r){ const td = tr.insertCell(); td.textContent = c === null ? "∅ (fusionnée)" : c; td.style.whiteSpace = "pre-wrap"; }
    }
    d.append(t);
  } else if (bl.html){
    const doc = new DOMParser().parseFromString(bl.html, "text/html");
    const t = doc.querySelector("table");
    if (t){ t.querySelectorAll("*").forEach(e => [...e.attributes].forEach(a => {if (!["colspan","rowspan"].includes(a.name)) e.removeAttribute(a.name);})); d.append(t); }
    else d.textContent = "(aucune grille rendue)";
  } else d.textContent = "(aucune grille rendue)";
  return d;
}
const c = document.getElementById("corps");
for (const p of D){
  const h = document.createElement("h2"); h.textContent = p.id; c.append(h);
  const pg = document.createElement("div"); pg.className = "page";
  pg.innerHTML = `<label>Nombre de tableaux sur cette page : <input type="number" min="0" style="width:60px"></label>`;
  const ip = pg.querySelector("input"); ip.value = v.pages[p.id] ?? "";
  ip.oninput = () => {if (ip.value === "") delete v.pages[p.id]; else v.pages[p.id] = +ip.value; garder();};
  c.append(pg);
  for (const le of p.lectures){
    const d = document.createElement("div"); d.className = "lecture";
    const ech = 1;
    let svg = `<svg viewBox="0 0 ${p.largeur} ${p.hauteur}" xmlns="http://www.w3.org/2000/svg"><image href="__DOSSIER__/${p.image}" width="${p.largeur}" height="${p.hauteur}"/>`;
    le.blocs.forEach((bl, i) => {
      const [x0, y0, x1, y1] = bl.rect;
      svg += `<rect data-n="${i+1}" class="${bl.type}" x="${x0}" y="${y0}" width="${x1-x0}" height="${y1-y0}"/><text x="${x0+1}" y="${y0+10}">${i+1}</text>`;
    });
    svg += "</svg>";
    const fig = document.createElement("div"); fig.className = "fig"; fig.innerHTML = `<b>${le.id}</b><br>` + svg;
    const liste = document.createElement("div");
    liste.innerHTML = `<b>${le.id}</b> — ${le.blocs.length} blocs `;
    const tout = document.createElement("button"); tout.textContent = "les blocs sans réponse sont justes";
    liste.append(tout);
    const lignes = [];
    le.blocs.forEach((bl, i) => {
      const n = i + 1, e = document.createElement("div"); e.className = "bloc";
      const b = () => B(le.id, n);
      const maj = () => {e.classList.toggle("fait", complet(b(), bl)); garder();};
      e.innerHTML = `<b>${n}</b> ${bl.type}, ${bl.zone} `;
      const grave = sel("grave", [["oui","fusion grave"],["non","fusion pas grave"]], b().grave, x => {b().grave = x; maj();});
      const dec = sel("découpe", [["juste","juste"],["coupe","coupé"],["fusionne","fusionné"]], b().decoupe,
                      x => {b().decoupe = x; grave.style.display = x === "fusionne" ? "" : "none"; maj();});
      grave.style.display = b().decoupe === "fusionne" ? "" : "none";
      const ty = sel("type", [["juste","type juste"],["texte","devrait être texte"],["image","devrait être image"],["tableau","devrait être tableau"]], b().type, x => {b().type = x; maj();});
      const zo = sel("zone", [["juste","zone juste"],["en-tête","devrait être en-tête"],["corps","devrait être corps"],["pied","devrait être pied"]], b().zone, x => {b().zone = x; maj();});
      e.append(dec, grave, ty, zo);
      if (bl.type === "tableau"){
        e.append(grille(bl));
        e.append(sel("grille", [["juste","grille juste"],["mal_placees","cases mal placées"],["coupe","tableau coupé"]], b().grille, x => {b().grille = x; maj();}));
      }
      e.onmouseenter = () => fig.querySelector(`rect[data-n="${n}"]`)?.classList.add("vu");
      e.onmouseleave = () => fig.querySelector(`rect[data-n="${n}"]`)?.classList.remove("vu");
      e.classList.toggle("fait", complet(b(), bl));
      lignes.push({e, bl, b, dec, ty, zo, grave, maj});
      liste.append(e);
    });
    tout.onclick = () => {
      for (const x of lignes){
        const b = x.b();
        if (!b.decoupe){ b.decoupe = "juste"; x.dec.value = "juste"; }
        if (!b.type){ b.type = "juste"; x.ty.value = "juste"; }
        if (!b.zone){ b.zone = "juste"; x.zo.value = "juste"; }
        x.maj();
      }
    };
    const fin = document.createElement("div"); fin.className = "bloc";
    const lx = L(le.id);
    fin.innerHTML = `<b>Cette lecture</b><br>
      <label>Ordre du corps faux ? bon ordre des numéros (vide si juste) : <input class="o" style="width:95%"></label><br>
      <label><input type="checkbox" class="oj"> l'ordre est juste</label><br>`;
    const o = fin.querySelector(".o"), oj = fin.querySelector(".oj");
    o.value = lx.ordre && lx.ordre !== "juste" ? lx.ordre : ""; oj.checked = lx.ordre === "juste";
    o.oninput = () => {L(le.id).ordre = o.value.trim() || undefined; if (o.value.trim()) oj.checked = false; garder();};
    oj.onchange = () => {L(le.id).ordre = oj.checked ? "juste" : (o.value.trim() || undefined); garder();};
    fin.append(sel("texte oublié", [["non","aucun texte oublié"],["oui","du texte est oublié"]], lx.oubli, x => {L(le.id).oubli = x; garder();}));
    const tr = document.createElement("label");
    tr.innerHTML = ` tableaux de la page trouvés par cette lecture : <input type="number" min="0" style="width:60px">`;
    const it = tr.querySelector("input"); it.value = lx.trouves ?? "";
    it.oninput = () => {L(le.id).trouves = it.value === "" ? undefined : +it.value; garder();};
    fin.append(tr);
    liste.append(fin);
    d.append(fig, liste); c.append(d);
  }
}
etat();
function exporter(){
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify({...v, exporte_le: new Date().toISOString()}, null, 1)], {type: "application/json"}));
  a.download = "verite-structure.prive.json"; a.click();
}
</script></html>"""
sortie.write_text(HTML.replace("__DONNEES__", json.dumps(pages, ensure_ascii=False).replace("</", "<\\/")).replace("__DOSSIER__", dossier.name),
                  encoding="utf-8")
n = sum(len(le["blocs"]) for p in pages for le in p["lectures"])
print(f"{len(pages)} pages, {sum(len(p['lectures']) for p in pages)} lectures, {n} blocs ; page : {sortie}")
