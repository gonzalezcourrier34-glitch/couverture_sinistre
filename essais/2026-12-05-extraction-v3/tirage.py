"""Tirage des pages de la mesure v3 (protocole_tirage.md).

  tirage.py ordre   <contrats> <exclues.json> <tirage.json>
      Écrit l'ordre complet des pages (graine 20261205) dans tirage.json, avant qu'aucune page soit montrée.
      Refuse si tirage.json existe déjà.
  tirage.py classer <contrats> <tirage.json> <dossier d'images privé> [port]
      Sert la page de classement sur http://127.0.0.1:<port> (8765 par défaut), en local seulement. Montre une page à
      la fois, dans l'ordre ; chaque réponse est écrite aussitôt dans tirage.json et ne peut plus changer. Peut être
      arrêté (Ctrl+C) et relancé : il reprend à la première page sans réponse.

N'affiche que des numéros de pages et des comptes. Les images des pages vont dans le dossier privé (data/essais/…).
Lancement : uv run --no-project --with pymupdf==2.2 python tirage.py …"""
import hashlib
import json
import os
import platform
import random
import sys
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pymupdf

GRAINE = 20261205
LETTRES = "ABDEFGHIJ"            # C est exclue en entier (pages scannées, N5 non testé)
NIVEAUX = ("N1", "N2", "N3", "N4")
ECARTS = ("scannée", "rien à lire")
PAR_NIVEAU, PAR_CG = 6, 2


def pdf(contrats, L):
    return next(Path(contrats).glob(f"assureur_{L.lower()}_*.pdf"))


def ecrire(chemin, donnees):
    """Écriture sûre : un fichier temporaire, puis remplacement (jamais de fichier à moitié écrit)."""
    tmp = Path(str(chemin) + ".tmp")
    tmp.write_text(json.dumps(donnees, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, chemin)


def ordre(contrats, exclues_f, tirage_f):
    tirage_f = Path(tirage_f)
    if tirage_f.exists():
        raise SystemExit(f"{tirage_f} existe déjà : l'ordre est fixé une seule fois.")
    brut = Path(exclues_f).read_bytes()
    exclues = set(json.loads(brut)["pages"])
    univers = [f"{L}-{p}" for L in LETTRES for p in range(1, len(pymupdf.open(pdf(contrats, L))) + 1)
               if f"{L}-{p}" not in exclues]
    random.Random(GRAINE).shuffle(univers)
    ecrire(tirage_f, {"graine": GRAINE, "exclues_sha256": hashlib.sha256(brut).hexdigest(),
                      # Le code exact et les versions qui ont produit l'ordre : le mélange par graine est stable en
                      # pratique, mais Python ne le garantit pas d'une version à l'autre.
                      "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                      "python": platform.python_version(), "pymupdf": pymupdf.pymupdf_version,
                      "regles": {"par_niveau": PAR_NIVEAU, "par_cg_et_niveau": PAR_CG},
                      "ordre": univers, "classements": [], "fin": None})
    print(f"Ordre écrit : {len(univers)} pages (graine {GRAINE}).")


def etat(t):
    """Pages retenues par niveau, et la prochaine page à montrer (None si le tirage est fini)."""
    retenues = {n: [] for n in NIVEAUX}
    for c in t["classements"]:
        if c["sort"] == "retenue":
            retenues[c["reponse"]].append(c["page"])
    pleins = all(len(v) >= PAR_NIVEAU for v in retenues.values())
    k = len(t["classements"])
    prochaine = None if pleins or k >= len(t["ordre"]) else t["ordre"][k]
    return retenues, prochaine


def sort_de(reponse, page, retenues):
    if reponse in ECARTS:
        return "écartée : " + reponse
    if len(retenues[reponse]) >= PAR_NIVEAU:
        return "écartée : niveau plein"
    if sum(1 for p in retenues[reponse] if p[0] == page[0]) >= PAR_CG:
        return f"écartée : déjà {PAR_CG} pages de cette CG dans ce niveau"
    return "retenue"


def clore(t):
    retenues, prochaine = etat(t)
    if prochaine is None and t["fin"] is None:
        t["fin"] = {"heure": datetime.now().isoformat(timespec="seconds"),
                    "pages_montrees": len(t["classements"]),
                    "retenues": retenues,
                    "niveaux_incomplets": {n: len(v) for n, v in retenues.items() if len(v) < PAR_NIVEAU}}


PAGE = """<!doctype html><html lang="fr"><meta charset="utf-8"><title>Tirage v3</title>
<style>body{font-family:system-ui,sans-serif;margin:0;display:flex;height:100vh}
#img{flex:1;overflow:auto;background:#ddd;text-align:center}#img img{max-width:100%;background:#fff;cursor:zoom-in}
#img.reelle img{max-width:none;cursor:zoom-out}
#cote{width:330px;padding:14px;box-sizing:border-box;overflow:auto}button{display:block;width:100%;margin:6px 0;
padding:10px;font-size:16px;cursor:pointer}button.ecart{background:#eee}small{color:#555}
table{border-collapse:collapse;margin-top:10px}td{border:1px solid #ccc;padding:3px 8px}</style>
<div id="img" onclick="this.classList.toggle('reelle')" title="Cliquer : taille réelle / ajustée">__IMAGE__</div><div id="cote">__COTE__</div>
<script>
function classer(r){
  if(!confirm("Classer __PAGE__ en « "+r+" » ? Ce choix est définitif.")) return;
  document.querySelectorAll("button").forEach(b=>b.disabled=true);
  fetch("/classer",{method:"POST",headers:{"Content-Type":"application/json"},
    body:JSON.stringify({page:"__PAGE__",reponse:r})}).then(x=>x.text().then(t=>{
      if(!x.ok) alert(t); location.reload();}));
}
</script></html>"""

DEFINITIONS = """<small>Critères v3, mot pour mot :<br><b>N1 texte simple</b> : paragraphes, une ou deux colonnes,
sans liste ni tableau.<br><b>N2 listes</b> : puces, énumérations, retraits, encadrés de texte.<br><b>N3 tableau
simple</b> : au moins un tableau, sans case fusionnée.<br><b>N4 tableau à cases fusionnées</b> : au moins un tableau
avec une case sur plusieurs rangées ou colonnes.<br>Une page native prend le niveau le plus haut qu'elle contient
(N4 &gt; N3 &gt; N2 &gt; N1). En cas de doute, le plus haut (protocole).<br><b>scannée</b> : la page est une image ;
<b>rien à lire</b> : page blanche, ou sans texte.</small>"""


def servir(contrats, tirage_f, images, port):
    tirage_f, images = Path(tirage_f), Path(images)
    images.mkdir(parents=True, exist_ok=True)
    t = json.loads(tirage_f.read_text(encoding="utf-8"))
    docs = {}

    def image(page):
        f = images / f"{page}.png"
        if not f.exists():
            L, p = page.split("-")
            if L not in docs:
                docs[L] = pymupdf.open(pdf(contrats, L))
            docs[L][int(p) - 1].get_pixmap(dpi=150).save(f)
        return f

    class Gestion(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def envoyer(self, code, corps, type_="text/html; charset=utf-8"):
            corps = corps if isinstance(corps, bytes) else corps.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", type_)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(corps)

        def do_GET(self):
            retenues, prochaine = etat(t)
            if self.path == "/":
                compte = "".join(f"<tr><td>{n}</td><td>{len(v)} / {PAR_NIVEAU}</td></tr>" for n, v in retenues.items())
                fait = f"<p>{len(t['classements'])} pages classées sur {len(t['ordre'])}.</p><table>{compte}</table>"
                if prochaine is None:
                    clore(t)
                    ecrire(tirage_f, t)
                    self.envoyer(200, PAGE.replace("__IMAGE__", "").replace("__PAGE__", "").replace(
                        "__COTE__", f"<h2>Tirage fini</h2>{fait}<p>Niveaux incomplets : "
                                    f"{t['fin']['niveaux_incomplets'] or 'aucun'}</p>"))
                    return
                boutons = "".join(f'<button onclick="classer(\'{n}\')">{n}</button>' for n in NIVEAUX)
                boutons += "".join(f'<button class="ecart" onclick="classer(\'{e}\')">{e}</button>' for e in ECARTS)
                self.envoyer(200, PAGE.replace("__IMAGE__", f'<img src="/image/{prochaine}">').replace(
                    "__COTE__", f"<h2>Page {len(t['classements']) + 1}</h2>{boutons}{DEFINITIONS}<p><small>Cliquer sur l'image : taille réelle (150 dpi), puis ajustée.</small></p>{fait}").replace(
                    "__PAGE__", prochaine))
            elif self.path == f"/image/{prochaine}" and prochaine:
                self.envoyer(200, image(prochaine).read_bytes(), "image/png")
            else:
                self.envoyer(404, "Seule la page en cours peut être montrée.")

        def do_POST(self):
            if self.path != "/classer":
                return self.envoyer(404, "")
            d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            retenues, prochaine = etat(t)
            if d.get("page") != prochaine:
                return self.envoyer(409, "Cette page n'est pas la page en cours : un classement ne se refait pas.")
            if d.get("reponse") not in NIVEAUX + ECARTS:
                return self.envoyer(400, "Réponse inconnue.")
            t["classements"].append({"page": prochaine, "reponse": d["reponse"],
                                     "heure": datetime.now().isoformat(timespec="seconds"),
                                     "sort": sort_de(d["reponse"], prochaine, retenues)})
            clore(t)
            ecrire(tirage_f, t)
            print(f"{len(t['classements'])} classées ; retenues : "
                  f"{ {n: len(v) for n, v in etat(t)[0].items()} }", flush=True)
            self.envoyer(200, "ok")

    print(f"Page de classement : http://127.0.0.1:{port}  (Ctrl+C pour arrêter ; on peut reprendre plus tard)")
    HTTPServer(("127.0.0.1", port), Gestion).serve_forever()


if __name__ == "__main__":
    if sys.argv[1] == "ordre":
        ordre(*sys.argv[2:5])
    elif sys.argv[1] == "classer":
        servir(*sys.argv[2:5], int(sys.argv[5]) if len(sys.argv) > 5 else 8765)
    else:
        raise SystemExit(__doc__)
