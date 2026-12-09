"""Page d'annotation de la vérité de la mesure v3 (criteres_extraction_v3.md, « Annotation »), validée par Stéphane le
6 déc. 2026 : repère sans ligne dessous retiré (« marge ») ; corrections permises jusqu'à « page finie », puis page
verrouillée, avec un historique daté ; contrôle de forme avant « finie ».

  annotation.py <tirage.json> <dossier des images> <verite-extraction.prive.json> [port]

Sert la page sur http://127.0.0.1:<port> (8766 par défaut), en local seulement. Montre l'image seule des 21 pages
retenues, jamais une sortie d'outil. Chaque enregistrement est écrit aussitôt ; on peut arrêter (Ctrl+C) et reprendre.
N'affiche dans le terminal que des numéros de pages et des comptes.
Lancement : uv run --no-project --python 3.12 python annotation.py …  (aucune dépendance hors de Python)"""
import hashlib
import json
import os
import random
import sys
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

GRAINE = 20261206
NB_REPERES, NB_CASES = 8, 5
STATUTS = ("ligne", "tableau", "marge", "doublon")   # « doublon » : précision 7 (annotation_precisions.md)


def maintenant():
    return datetime.now().isoformat(timespec="seconds")


def ecrire(chemin, donnees):
    tmp = Path(str(chemin) + ".tmp")
    tmp.write_text(json.dumps(donnees, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, chemin)


def reperes(page):
    """8 points tirés au hasard sur toute la page (fractions de la largeur et de la hauteur), graine fixe par page."""
    r = random.Random(f"{GRAINE}-{page}")
    return [{"n": i + 1, "x": round(r.random(), 4), "y": round(r.random(), 4), "statut": "", "texte": ""}
            for i in range(NB_REPERES)]


def nouvelle(page):
    return {"etat": "à faire", "reperes": reperes(page), "ordre": [], "titres": [], "aucun_titre": False,
            "tableaux": [], "aucun_tableau": False, "historique": []}


# ---------- grilles ----------

def erreurs_grille(t):
    """Contrôle de forme d'une grille : rangées, colonnes, fusions (rangée, colonne, hauteur, largeur ; à partir de 1)."""
    e = []
    R, C = t.get("rangees"), t.get("colonnes")
    if not (isinstance(R, int) and isinstance(C, int) and R >= 1 and C >= 1):
        return ["nombre de rangées ou de colonnes manquant"]
    pris = {}
    for k, f in enumerate(t.get("fusions", []), 1):
        if not (isinstance(f, list) and len(f) == 4 and all(isinstance(v, int) for v in f)):
            e.append(f"fusion {k} : quatre nombres attendus")
            continue
        r, c, h, l = f
        if r < 1 or c < 1 or h < 1 or l < 1 or (h, l) == (1, 1):
            e.append(f"fusion {k} : valeurs impossibles (une fusion couvre au moins deux positions)")
            continue
        if r + h - 1 > R or c + l - 1 > C:
            e.append(f"fusion {k} : dépasse de la grille")
            continue
        for i in range(r, r + h):
            for j in range(c, c + l):
                if (i, j) in pris:
                    e.append(f"fusion {k} : chevauche la fusion {pris[(i, j)]}")
                    break
                pris[(i, j)] = k
    return e


def cases_de(t):
    """Les cases de la grille, chacune par sa position de départ (une case fusionnée compte une fois)."""
    couvertes, cases = set(), []
    for r, c, h, l in t.get("fusions", []):
        cases.append((r, c))
        couvertes |= {(i, j) for i in range(r, r + h) for j in range(c, c + l)}
    cases += [(i, j) for i in range(1, t["rangees"] + 1) for j in range(1, t["colonnes"] + 1) if (i, j) not in couvertes]
    return sorted(cases)


def signature(t):
    return json.dumps([t["rangees"], t["colonnes"], sorted(t.get("fusions", []))])


def tirer_cases(page, k, t):
    """5 cases au hasard parmi celles de la grille (toutes s'il y en a moins), graine fixe : page, tableau, grille."""
    toutes = cases_de(t)
    r = random.Random(f"{GRAINE}-{page}-tableau{k}-{signature(t)}")
    choisies = sorted(r.sample(toutes, min(NB_CASES, len(toutes))))
    return [{"rangee": i, "colonne": j, "texte": "", "vide": False, "entete_rangee": "", "entete_rangee_vide": False,
             "entete_colonne": "", "entete_colonne_vide": False}
            for i, j in choisies]


# ---------- contrôle avant « finie » ----------

def erreurs_page(p):
    e = []
    gardees = []
    for rp in p["reperes"]:
        if rp["statut"] not in STATUTS:
            e.append(f"repère {rp['n']} : choisir « ligne », « dans un tableau », « marge » ou « doublon »")
        elif rp["statut"] == "ligne":
            gardees.append(rp["n"])
            if not rp["texte"].strip():
                e.append(f"repère {rp['n']} : ligne vide")
    for rp in p["reperes"]:
        if rp["statut"] == "doublon":
            de = next((x for x in p["reperes"] if x["n"] == rp.get("de")), None)
            if de is None or de["statut"] != "ligne" or de["n"] >= rp["n"]:
                e.append(f"repère {rp['n']} : un doublon renvoie à un repère de plus petit numéro dont la ligne est "
                         "gardée (précision 7)")
    if sorted(p["ordre"]) != sorted(gardees):
        e.append("ordre de lecture : il doit contenir chaque ligne gardée, une fois")
    if p["aucun_titre"] == bool(p["titres"]):
        e.append("titres : en écrire au moins un, ou cocher « aucun titre » (pas les deux)")
    for k, ti in enumerate(p["titres"], 1):
        if not ti.get("texte", "").strip() or ti.get("niveau") not in (1, 2, 3):
            e.append(f"titre {k} : texte et niveau (1, 2 ou 3) attendus")
    if p["aucun_tableau"] == bool(p["tableaux"]):
        e.append("tableaux : en décrire au moins un, ou cocher « aucun tableau » (pas les deux)")
    for k, t in enumerate(p["tableaux"], 1):
        eg = erreurs_grille(t)
        e += [f"tableau {k} : {x}" for x in eg]
        if not eg and t.get("signature") != signature(t):
            e.append(f"tableau {k} : la grille a changé, enregistrer pour tirer les cases")
        for c in t.get("cases", []):
            if c.get("vide") and c["texte"].strip():
                e.append(f"tableau {k}, case rangée {c['rangee']} colonne {c['colonne']} : cochée « case vide » mais "
                         "le texte est rempli")
            elif not c.get("vide") and not c["texte"].strip():
                e.append(f"tableau {k}, case rangée {c['rangee']} colonne {c['colonne']} : texte vide (cocher "
                         "« case vide » si la case l'est vraiment, précision 13)")
            for champ, nom in (("entete_rangee", "en-tête de rangée"), ("entete_colonne", "en-tête de colonne")):
                coche, vide = c.get(champ + "_vide"), not c.get(champ, "").strip()
                if coche and not vide:
                    e.append(f"tableau {k}, case rangée {c['rangee']} colonne {c['colonne']} : cochée « {nom} vide » "
                             "mais l'en-tête est rempli")
                elif vide and not coche:
                    e.append(f"tableau {k}, case rangée {c['rangee']} colonne {c['colonne']} : {nom} vide (cocher "
                             f"« {nom} vide » s'il l'est vraiment, précisions 14 et 18)")
    return e


# ---------- page web ----------

HTML = r"""<!doctype html><html lang="fr"><meta charset="utf-8"><title>Vérité v3</title>
<style>
body{font-family:system-ui,sans-serif;margin:0;display:flex;height:100vh;font-size:14px}
#liste{width:150px;overflow:auto;border-right:1px solid #ccc;padding:6px;box-sizing:border-box}
#liste div{padding:3px 5px;cursor:pointer;border-radius:3px}#liste div.cur{background:#dde}
.finie{color:#070}.encours{color:#a60}
#img{flex:1;overflow:auto;background:#ccc;position:relative}#cadre{position:relative;display:inline-block}
#cadre img{display:block;max-width:100%;background:#fff;cursor:zoom-in}#img.reelle #cadre img{max-width:none;cursor:zoom-out}
.rep{position:absolute;width:7%;height:1.5%;transform:translate(-50%,-50%);border:1.5px solid #e00;
 background:transparent;box-sizing:border-box;pointer-events:none}
.rep::after{content:"";position:absolute;left:50%;top:50%;width:5px;height:5px;margin:-2.5px 0 0 -2.5px;background:#e00;border-radius:50%}
.rep span{position:absolute;right:100%;top:50%;transform:translateY(-50%);margin-right:2px;color:#fff;background:#e00;
 font:bold 12px sans-serif;padding:0 4px;border-radius:3px;opacity:.9}
.rep.gauche span{right:auto;left:100%;margin:0 0 0 2px}
.rep.actif{border:2.5px solid #f90;z-index:2}.rep.actif span{background:#f90;opacity:1;font-size:15px}
.guide{position:absolute;left:0;right:0;border-top:1px dashed #f90;pointer-events:none;display:none}.guide.actif{display:block}
.l.actif{outline:2px solid #f90}
#form{width:520px;overflow:auto;padding:10px;box-sizing:border-box}
h3{margin:14px 0 6px;border-bottom:1px solid #ccc}textarea,input[type=text]{width:100%;box-sizing:border-box;font:13px monospace}
.l{margin:6px 0;padding:4px;background:#f6f6f6}.err{color:#b00;white-space:pre-wrap}
table.g{border-collapse:collapse;margin:6px 0}table.g td{border:1px solid #888;min-width:26px;height:20px;text-align:center;font-size:11px}
table.g td.tiree{background:#fd6}button{margin:2px}
</style>
<div id="liste"></div><div id="img" onclick="this.classList.toggle('reelle')"><div id="cadre"></div></div><div id="form"></div>
<script>
let E=null, P=null, cur=null;
const $=s=>document.querySelector(s);
async function charger(){E=await (await fetch('/etat')).json(); if(!cur) cur=E.ordre.find(p=>E.pages[p].etat!='finie')||E.ordre[0]; montrer();}
function montrer(){
  $('#liste').innerHTML=E.ordre.map((p,i)=>{const e=E.pages[p].etat;return `<div class="${p==cur?'cur':''} ${e=='finie'?'finie':e=='en cours'?'encours':''}" onclick="cur='${p}';montrer()">${i+1}. ${p} <small>${e}</small></div>`}).join('');
  P=JSON.parse(JSON.stringify(E.pages[cur]));
  $('#cadre').innerHTML=`<img src="/image/${cur}">`+P.reperes.map(r=>`<div class="guide" id="g${r.n}" style="top:${r.y*100}%"></div><div class="rep${r.x<0.12?' gauche':''}" id="r${r.n}" style="left:${r.x*100}%;top:${r.y*100}%"><span>${r.n}</span></div>`).join('');
  dessiner();
}
function voir(n,on){['r','g'].forEach(k=>{const e=document.getElementById(k+n);if(e)e.classList.toggle('actif',on)});
  const e=document.getElementById('r'+n); if(on&&e) e.scrollIntoView({block:'nearest',inline:'nearest'});}
function v(x){return (x??'').toString().replace(/&/g,'&amp;').replace(/"/g,'&quot;').replace(/</g,'&lt;')}
function dessiner(){
  const fin=P.etat=='finie', dis=fin?'disabled':'';
  let h=`<h2>${cur} — ${P.etat}</h2>`;
  if(fin) h+='<p>Page finie : verrouillée. <button onclick="rouvrir()">Rouvrir (raison obligatoire, inscrite dans l\'historique ; seulement tant qu\'aucun outil n\'a été lancé)</button></p>';
  h+='<h3>Lignes (repères)</h3><small>Chaque repère est un petit cadre rouge (sans fond, pour laisser lire le texte), son numéro à côté, un point au centre : la ligne visée est celle qui passe sous le point. Passer la souris sur un repère ci-dessous le met en orange sur l\'image, avec un trait à sa hauteur. Recopier la ligne telle qu\'elle est écrite (tiret de fin de ligne compris) ; sans ligne sous le point : la plus proche au-dessous, dans la même colonne ; aucune : « marge ».<br><b>Précisions (annotation_precisions.md)</b> : un point dans l\'espace entre deux colonnes : « marge » ; un point dans l\'en-tête ou le pied de page : la ligne d\'en-tête ou de pied est gardée comme une ligne ordinaire, placée dans l\'ordre là où on la lit ; un point juste hors du texte d\'une colonne (avant son premier caractère, après sa fin) : « marge » ; le titre de partie répété dans l\'en-tête n\'est pas un titre de la page ; le point dans la hauteur des lettres d\'une ligne : cette ligne ; dans le blanc entre deux lignes : celle d\'en dessous ; les numéros de clause dans la marge gauche font partie de leur ligne (la colonne commence au début des numéros) ; deux repères sur la même ligne : le plus petit numéro la garde, l\'autre est « doublon » ; un numéro ne fait pas un titre ; puce, icône ou pictogramme en début de ligne : font partie de la ligne ; « la plus proche au-dessous » = la première ligne en dessous qui passe à la verticale du point, sinon « marge » ; bandeau d\'avertissement (« Attention »…) : pas un titre ; bandeau qui nomme la partie (« Ce qui est exclu ») : titre ; tout titre en dessous d\'un article ou d\'une garantie : niveau 3 ; grille : la plus fine, en-têtes et cases vides comptent, seul un trait fait une rangée ; en-tête de rangée = la case de la colonne 1, en-tête de colonne = la case d\'en-tête la plus basse au-dessus qui ne couvre que cette colonne (sinon la plus basse) ; une rangée-titre ou intercalaire du tableau n\'est pas un titre de la page ; symbole dans une case : un mot entre crochets, [coche] pour ✔, [rectangle] pour le petit rectangle creux, [rond] pour ●, [triangle] pour ▲, [barre] pour ▬, texte qui suit tel quel ([coche] si RP) ; colonnes qui continuent sous une seule rangée d\'en-tête : un seul tableau, ses intitulés sont des rangées ; tableau sans rangée d\'en-tête : en-tête de colonne vide.</small>';
  P.reperes.forEach((r,i)=>{h+=`<div class="l" onmouseenter="voir(${r.n},true)" onmouseleave="voir(${r.n},false)" onfocusin="voir(${r.n},true)" onfocusout="voir(${r.n},false)"><b>Repère ${r.n}</b>
   ${['ligne','tableau','marge','doublon'].map(s=>`<label><input type="radio" name="s${i}" ${dis} ${r.statut==s?'checked':''} onchange="P.reperes[${i}].statut='${s}';dessiner()">${{ligne:'ligne',tableau:'dans un tableau (retiré)',marge:'marge, aucune ligne dessous (retiré)',doublon:'doublon : même ligne qu\'un repère plus petit (retiré)'}[s]}</label>`).join(' ')}
   ${r.statut=='ligne'?`<textarea rows="2" ${dis} oninput="P.reperes[${i}].texte=this.value">${v(r.texte)}</textarea>`:''}
   ${r.statut=='doublon'?`<br>même ligne que le repère <select ${dis} onchange="P.reperes[${i}].de=+this.value||null"><option></option>${P.reperes.filter(x=>x.n<r.n&&x.statut=='ligne').map(x=>`<option ${r.de==x.n?'selected':''}>${x.n}</option>`).join('')}</select>`:''}</div>`});
  const gard=P.reperes.filter(r=>r.statut=='ligne').map(r=>r.n);
  h+=`<p>Ordre de lecture des lignes gardées (${gard.join(', ')||'aucune'}) : numéros des repères dans l'ordre, séparés par des espaces<br>
   <input type="text" ${dis} value="${P.ordre.join(' ')}" oninput="P.ordre=this.value.split(/[^0-9]+/).filter(Boolean).map(Number)"></p>`;
  h+=`<h3>Titres</h3><label><input type="checkbox" ${dis} ${P.aucun_titre?'checked':''} onchange="P.aucun_titre=this.checked">aucun titre sur la page</label>`;
  P.titres.forEach((t,i)=>{h+=`<div class="l">Titre ${i+1} : niveau <select ${dis} onchange="P.titres[${i}].niveau=+this.value">${['',1,2,3].map(n=>`<option ${t.niveau==n?'selected':''}>${n}</option>`).join('')}</select>
   <small>(1 chapitre, 2 article ou garantie, 3 sous-partie)</small> <button ${dis} onclick="P.titres.splice(${i},1);dessiner()">retirer</button>
   <textarea rows="2" ${dis} oninput="P.titres[${i}].texte=this.value">${v(t.texte)}</textarea></div>`});
  h+=`<button ${dis} onclick="P.titres.push({texte:'',niveau:''});dessiner()">+ titre</button>`;
  h+=`<h3>Tableaux</h3><label><input type="checkbox" ${dis} ${P.aucun_tableau?'checked':''} onchange="P.aucun_tableau=this.checked">aucun tableau sur la page</label>`;
  P.tableaux.forEach((t,i)=>{
    const ok=t.signature&&t.cases&&t.cases.length;
    h+=`<div class="l"><b>Tableau ${i+1}</b> <button ${dis} onclick="P.tableaux.splice(${i},1);dessiner()">retirer</button><br>
    rangées <input style="width:50px" type="number" min="1" ${dis} value="${t.rangees??''}" oninput="P.tableaux[${i}].rangees=+this.value||null;apercu(${i})">
    colonnes <input style="width:50px" type="number" min="1" ${dis} value="${t.colonnes??''}" oninput="P.tableaux[${i}].colonnes=+this.value||null;apercu(${i})"><br>
    Cases fusionnées, une par ligne : <code>rangée colonne hauteur largeur</code> (à partir de 1 ; ex. <code>1 5 1 2</code> = rangée 1, colonnes 5-6)
    <textarea rows="3" ${dis} oninput="lireFusions(${i},this.value)">${(t.fusions||[]).map(f=>f.join(' ')).join('\n')}</textarea>
    <div id="ap${i}"></div>`;
    if(ok){h+=`<p>Cases tirées au hasard (en jaune) : pour chacune, son texte et ses en-têtes (la case de gauche et la case du haut qui disent à quoi elle se rapporte).</p>`;
      t.cases.forEach((c,j)=>{h+=`<div>Rangée ${c.rangee}, colonne ${c.colonne}<br>texte <input type="text" ${dis} value="${v(c.texte)}" oninput="P.tableaux[${i}].cases[${j}].texte=this.value">
       <label><input type="checkbox" ${dis} ${c.vide?'checked':''} onchange="P.tableaux[${i}].cases[${j}].vide=this.checked"> case vide</label>
       en-tête de rangée <input type="text" ${dis} value="${v(c.entete_rangee)}" oninput="P.tableaux[${i}].cases[${j}].entete_rangee=this.value">
       <label><input type="checkbox" ${dis} ${c.entete_rangee_vide?'checked':''} onchange="P.tableaux[${i}].cases[${j}].entete_rangee_vide=this.checked"> en-tête de rangée vide</label>
       en-tête de colonne <input type="text" ${dis} value="${v(c.entete_colonne)}" oninput="P.tableaux[${i}].cases[${j}].entete_colonne=this.value">
       <label><input type="checkbox" ${dis} ${c.entete_colonne_vide?'checked':''} onchange="P.tableaux[${i}].cases[${j}].entete_colonne_vide=this.checked"> en-tête de colonne vide</label></div>`});}
    else h+=`<p><i>Les 5 cases seront tirées quand la grille sera enregistrée.</i></p>`;
    h+='</div>';});
  h+=`<button ${dis} onclick="P.tableaux.push({rangees:null,colonnes:null,fusions:[]});dessiner()">+ tableau</button>`;
  h+=`<h3></h3><button ${dis} onclick="envoyer(false)">Enregistrer</button> <button ${dis} onclick="envoyer(true)">Enregistrer et déclarer la page finie</button><div class="err" id="err"></div>`;
  $('#form').innerHTML=h; P.tableaux.forEach((t,i)=>apercu(i));
}
function lireFusions(i,txt){P.tableaux[i].fusions=txt.split('\n').map(l=>l.trim()).filter(Boolean).map(l=>l.split(/\s+/).map(Number));apercu(i)}
function apercu(i){
  const t=P.tableaux[i], el=$('#ap'+i); if(!el) return;
  if(!(t.rangees>=1&&t.colonnes>=1&&t.rangees<=60&&t.colonnes<=30)){el.innerHTML='';return}
  const cache=new Set(), dep={};
  (t.fusions||[]).forEach(f=>{if(f.length!=4||f.some(isNaN))return;const[r,c,hh,l]=f;dep[r+','+c]=[hh,l];
    for(let a=r;a<r+hh;a++)for(let b=c;b<c+l;b++)if(a!=r||b!=c)cache.add(a+','+b)});
  const tir=new Set((t.cases||[]).map(c=>c.rangee+','+c.colonne));
  let h='<table class="g">';
  for(let r=1;r<=t.rangees;r++){h+='<tr>';for(let c=1;c<=t.colonnes;c++){const k=r+','+c;if(cache.has(k))continue;
    const d=dep[k];h+=`<td ${d?`rowspan="${d[0]}" colspan="${d[1]}"`:''} class="${tir.has(k)?'tiree':''}">${r}·${c}</td>`}h+='</tr>'}
  el.innerHTML=h+'</table>';
}
async function envoyer(finir){
  const r=await fetch('/enregistrer',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({page:cur,donnees:P,finir})});
  const j=await r.json(); $('#err').textContent=j.erreurs&&j.erreurs.length?'À corriger :\n- '+j.erreurs.join('\n- '):(j.message||'');
  if(r.ok){E.pages[cur]=j.page; const msg=$('#err').textContent; montrer(); $('#err').textContent=msg;}
}
async function rouvrir(){
  const raison=prompt('Raison de la réouverture (ex. : mise en conformité avec la précision 14 corrigée) :');
  if(!raison||!raison.trim()) return;
  const r=await fetch('/rouvrir',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({page:cur,raison})});
  const j=await r.json(); if(r.ok){E.pages[cur]=j.page; montrer();} $('#err').textContent=j.message||'';
}
charger();
</script></html>"""


def servir(tirage_f, images, verite_f, port):
    tirage = json.loads(Path(tirage_f).read_text(encoding="utf-8"))
    ordre = [c["page"] for c in tirage["classements"] if c["sort"] == "retenue"]
    niveaux = {c["page"]: c["reponse"] for c in tirage["classements"] if c["sort"] == "retenue"}
    verite_f = Path(verite_f)
    if verite_f.exists():
        V = json.loads(verite_f.read_text(encoding="utf-8"))
        assert V["ordre"] == ordre, "la vérité ne correspond pas aux pages retenues du tirage"
        sha = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        versions = V.setdefault("versions_script", [{"sha256": V["script_sha256"], "depuis": V["cree_le"]}])
        if versions[-1]["sha256"] != sha:     # la page a changé de forme (jamais les repères ni les réponses)
            versions.append({"sha256": sha, "depuis": maintenant()})
            ecrire(verite_f, V)
    else:
        V = {"graine": GRAINE, "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
             "tirage_sha256": hashlib.sha256(Path(tirage_f).read_bytes()).hexdigest(), "cree_le": maintenant(),
             "ordre": ordre, "niveaux": niveaux, "pages": {p: nouvelle(p) for p in ordre}}
        ecrire(verite_f, V)

    class Gestion(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def envoyer(self, code, corps, type_="application/json; charset=utf-8"):
            if not isinstance(corps, bytes):
                corps = (corps if isinstance(corps, str) else json.dumps(corps, ensure_ascii=False)).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", type_)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(corps)

        def do_GET(self):
            if self.path == "/":
                self.envoyer(200, HTML, "text/html; charset=utf-8")
            elif self.path == "/etat":
                self.envoyer(200, {"ordre": V["ordre"], "pages": V["pages"]})
            elif self.path.startswith("/image/") and self.path[7:] in V["pages"]:
                self.envoyer(200, (Path(images) / f"{self.path[7:]}.png").read_bytes(), "image/png")
            else:
                self.envoyer(404, {"message": "introuvable"})

        def do_POST(self):
            if self.path not in ("/enregistrer", "/rouvrir"):
                return self.envoyer(404, {"message": "introuvable"})
            d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            page = d.get("page")
            if page not in V["pages"]:
                return self.envoyer(404, {"message": "page inconnue"})
            if self.path == "/rouvrir":
                return self.rouvrir(page, (d.get("raison") or "").strip())
            ancien, recu = V["pages"][page], d["donnees"]
            if ancien["etat"] == "finie":
                return self.envoyer(409, {"message": "Page finie : verrouillée.", "page": ancien})
            p = json.loads(json.dumps(ancien))
            # Les repères (positions) et les cases tirées viennent du serveur : seules les réponses sont reprises.
            for rp, rr in zip(p["reperes"], recu["reperes"], strict=True):
                rp["statut"] = rr.get("statut", "") if rr.get("statut") in STATUTS else ""
                rp["texte"] = rr.get("texte", "") if rp["statut"] == "ligne" else ""
                de = rr.get("de")
                rp["de"] = de if rp["statut"] == "doublon" and isinstance(de, int) else None
            p["ordre"] = [int(x) for x in recu.get("ordre", []) if str(x).lstrip("-").isdigit()]
            p["titres"] = [{"texte": t.get("texte", ""), "niveau": t.get("niveau") if t.get("niveau") in (1, 2, 3)
                            else None} for t in recu.get("titres", [])]
            p["aucun_titre"], p["aucun_tableau"] = bool(recu.get("aucun_titre")), bool(recu.get("aucun_tableau"))
            notes = []
            tableaux = []
            for k, t in enumerate(recu.get("tableaux", []), 1):
                n = {"rangees": t.get("rangees"), "colonnes": t.get("colonnes"), "fusions": t.get("fusions", [])}
                if not erreurs_grille(n):
                    avant = ancien["tableaux"][k - 1] if k <= len(ancien["tableaux"]) else {}
                    if avant.get("signature") == signature(n):
                        n["signature"] = avant["signature"]
                        n["cases"] = [dict(c, texte=x.get("texte", ""), vide=bool(x.get("vide")),
                                           entete_rangee=x.get("entete_rangee", ""),
                                           entete_rangee_vide=bool(x.get("entete_rangee_vide")),
                                           entete_colonne=x.get("entete_colonne", ""),
                                           entete_colonne_vide=bool(x.get("entete_colonne_vide")))
                                      for c, x in zip(avant["cases"], t.get("cases", avant["cases"]), strict=False)]
                    else:
                        n["signature"], n["cases"] = signature(n), tirer_cases(page, k, n)
                        notes.append(f"tableau {k} : cases tirées" + (" de nouveau (grille changée)"
                                                                       if avant.get("signature") else ""))
                tableaux.append(n)
            p["tableaux"] = tableaux
            erreurs = erreurs_page(p) if d.get("finir") else []
            if d.get("finir") and not erreurs:
                p["etat"] = "finie"
            elif p["etat"] == "à faire":
                p["etat"] = "en cours"
            p["historique"].append({"heure": maintenant(), "action": "finie" if p["etat"] == "finie" else
                                    "enregistrée", "notes": notes})
            V["pages"][page] = p
            ecrire(verite_f, V)
            finies = sum(1 for x in V["pages"].values() if x["etat"] == "finie")
            print(f"{page} : {p['etat']} ; {finies} pages finies sur {len(V['pages'])}", flush=True)
            msg = "Page finie." if p["etat"] == "finie" else "Enregistré." + (" " + " ; ".join(notes) if notes else "")
            self.envoyer(200, {"page": p, "erreurs": erreurs, "message": msg})

        def rouvrir(self, page, raison):
            """Rouvre une page finie (précision 16) : raison obligatoire, inscrite dans l'historique ; refusé pour
            toujours dès que V["verrou_definitif"] est posé (avant le premier passage d'un outil)."""
            p = V["pages"][page]
            if V.get("verrou_definitif"):
                return self.envoyer(409, {"message": "Vérité verrouillée pour toujours : les outils ont été lancés.",
                                          "page": p})
            if p["etat"] != "finie":
                return self.envoyer(409, {"message": "La page n'est pas finie.", "page": p})
            if not raison:
                return self.envoyer(400, {"message": "Une raison est obligatoire.", "page": p})
            p["etat"] = "en cours"
            p["historique"].append({"heure": maintenant(), "action": "rouverte", "notes": [raison]})
            ecrire(verite_f, V)
            print(f"{page} : rouverte ({raison})", flush=True)
            self.envoyer(200, {"page": p, "erreurs": [], "message": "Page rouverte : corriger, puis la déclarer finie."})

    print(f"Page d'annotation : http://127.0.0.1:{port}  (Ctrl+C pour arrêter ; on peut reprendre plus tard)")
    HTTPServer(("127.0.0.1", port), Gestion).serve_forever()


if __name__ == "__main__":
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    servir(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 8766)
