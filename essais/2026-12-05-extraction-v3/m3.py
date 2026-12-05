"""M3, la chaîne d'outils (m3.md, version 1) : part de la sortie de M2 (structure_methodes.py m2) et du PDF lu par
PyMuPDF (la lecture de M1), et rend les blocs de chaque page avec leur trace de provenance.
N'affiche que des comptes, jamais le texte des CG.
Usage : m3.py contrats m2.json sortie.json"""
import html.parser
import json
import re
import statistics
import sys
import unicodedata
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

import pymupdf

# Valeurs fixées d'avance (m3.md), choisies sans essai : ne pas les changer.
ECART_COLLE = 1.0          # « collé » : un écart d'au plus une hauteur de ligne
MEME_LARGEUR = 0.03        # « même largeur » : un écart d'au plus 3 %
TITRE_LARGE = 0.90         # R3 : un titre d'au moins 90 % de la largeur du tableau
RESSEMBLANCE = 0.8         # étape 3 : un passage natif ressemblant à au moins 0,8
LIGNES_TITRE = 2           # étape 5 : un titre a au plus 2 lignes
ETIQUETTES_TITRE = {"paragraph_title", "doc_title", "figure_title"}
ZONES_M2 = {"header": "en-tête", "header_image": "en-tête", "footer": "pied", "footer_image": "pied", "number": "pied"}

contrats, m2_f, sortie_f = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
m2 = json.loads(m2_f.read_text(encoding="utf-8"))["blocs"]


# ---------- lecture du PDF (M1) ----------

def invisible(span):
    return span["type"] == 3 or span.get("opacity", 1) == 0


def net(w):
    return re.sub(r"^[^\w]+|[^\w]+$", "", w)


def centre(r):
    return ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)


def dedans(pt, r):
    return r[0] <= pt[0] <= r[2] and r[1] <= pt[1] <= r[3]


def gras(span):
    return bool(span["flags"] & 16) or "bold" in span["font"].lower()


def faire_ligne(spans, nb, nl):
    """Une ligne (ou un morceau de ligne) faite de morceaux du PDF : rectangle, texte, bloc et ligne PyMuPDF d'origine,
    taille et graisse dominantes (en caractères)."""
    tailles, graisses = Counter(), Counter()
    for s in spans:
        k = len(s["text"].strip())
        tailles[s["taille"]] += k
        graisses[s["gras"]] += k
    r = [min(s["rect"][0] for s in spans), min(s["rect"][1] for s in spans),
         max(s["rect"][2] for s in spans), max(s["rect"][3] for s in spans)]
    return {"rect": r, "texte": "".join(s["text"] for s in spans).strip(), "bloc": nb, "ligne": nl, "spans": spans,
            "taille": tailles.most_common(1)[0][0], "gras": graisses.most_common(1)[0][0]}


def lignes_natives(page):
    """Lignes visibles du PDF, chacune avec ses morceaux (spans) : une ligne du PDF peut couvrir deux blocs de M2
    (le numéro de page sur la même ligne que le pied), elle est alors partagée morceau par morceau."""
    inv = [s["bbox"] for s in page.get_texttrace() if invisible(s)]
    lignes, nl = [], 0
    for nb, b in enumerate(page.get_text("dict")["blocks"]):
        if b["type"] != 0:
            continue
        for li in b["lines"]:
            spans = [{"rect": list(s["bbox"]), "text": s["text"], "taille": round(s["size"], 1), "gras": gras(s)}
                     for s in li["spans"] if not any(dedans(centre(s["bbox"]), r) for r in inv)]
            if any(s["text"].strip() for s in spans):
                lignes.append(faire_ligne(spans, nb, nl))
            nl += 1
    return lignes, len(inv) > 0


def partager(lignes, blocs):
    """Étape 3 : chaque morceau de ligne va au bloc dont le cadre contient son centre (le plus petit s'il y en a
    plusieurs) ; les morceaux d'une même ligne allant au même bloc restent ensemble. Rend {bloc: [lignes]} et les
    morceaux sans bloc, regroupés de même."""
    def aire(b):
        return (b["rect"][2] - b["rect"][0]) * (b["rect"][3] - b["rect"][1])
    par_bloc, orphelins = {}, []
    for li in lignes:
        groupes = {}
        for s in li["spans"]:
            if not s["text"].strip():
                cible = list(groupes)[-1] if groupes else "rien"   # une espace suit le morceau qui la précède
            else:
                cs = [j for j, b in enumerate(blocs) if b["type"] != "image" and dedans(centre(s["rect"]), b["rect"])]
                cible = min(cs, key=lambda j: aire(blocs[j])) if cs else None
            if cible == "rien":
                continue
            groupes.setdefault(cible, []).append(s)
        for cible, spans in groupes.items():
            if not any(s["text"].strip() for s in spans):
                continue
            morceau = faire_ligne(spans, li["bloc"], li["ligne"])
            (orphelins if cible is None else par_bloc.setdefault(cible, [])).append(morceau)
    return par_bloc, orphelins


def ranger(lignes, h):
    """De haut en bas, puis de gauche à droite : deux lignes dont les centres sont à moins d'une demi-ligne sont sur
    la même rangée."""
    rangees = []
    for li in sorted(lignes, key=lambda x: centre(x["rect"])[1]):
        cy = centre(li["rect"])[1]
        if rangees and abs(cy - rangees[-1][0]) < h / 2:
            rangees[-1][1].append(li)
        else:
            rangees.append([cy, [li]])
    return [li for _, r in rangees for li in sorted(r, key=lambda x: x["rect"][0])]


def suites_isolees(mots):
    """P4 (décision 28) : part des mots faits d'une seule lettre, en suites d'au moins 3, au-dessus de 5 %."""
    seuls = [len(net(t)) == 1 and net(t).isalpha() for t in mots]
    en_suite, i = 0, 0
    while i < len(seuls):
        j = i
        while j < len(seuls) and seuls[j]:
            j += 1
        if j - i >= 3:
            en_suite += j - i
        i = max(j, i + 1)
    return bool(mots) and en_suite / len(mots) > 0.05


class Document:
    """Ce qui se calcule sur tout le PDF : la taille du corps, les styles de titres, les signets."""

    def __init__(self, chemin):
        self.pdf = pymupdf.open(chemin)
        tailles, candidats = Counter(), []
        self.lignes = {}
        for page in self.pdf:
            lignes, scan = lignes_natives(page)
            self.lignes[page.number + 1] = (lignes, scan)
            for li in lignes:
                tailles[li["taille"]] += len(li["texte"].replace(" ", ""))
            par_bloc = {}
            for li in lignes:
                par_bloc.setdefault(li["bloc"], []).append(li)
            candidats += [ls for ls in par_bloc.values()]
        self.corps = tailles.most_common(1)[0][0] if tailles else None
        styles = {s for ls in candidats if (s := style_titre(ls, self.corps))}
        # Du plus gros au plus petit ; à taille égale, le gras d'abord.
        self.styles = sorted(styles, key=lambda s: (-s[0], not s[1]))
        self.signets = [(niv, norme(t), p) for niv, t, p in self.pdf.get_toc()]


def style_titre(lignes, corps):
    """Étape 5 : (taille, gras) si ces lignes forment un titre, sinon None."""
    if corps is None or not lignes or len(lignes) > LIGNES_TITRE:
        return None
    texte = " ".join(li["texte"] for li in lignes).strip()
    if not texte or texte.endswith("."):
        return None
    taille = Counter(li["taille"] for li in lignes).most_common(1)[0][0]
    g = all(li["gras"] for li in lignes)
    if taille > corps or (taille == corps and g):
        return (taille, g)
    return None


def norme(t):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", t)).strip().casefold()


# ---------- tableaux de M2 (HTML) ----------

class Grille(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.rangees, self.case = [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "tr":
            self.rangees.append([])
        elif tag in ("td", "th"):
            self.case = {"texte": "", "rangees": int(a.get("rowspan") or 1), "colonnes": int(a.get("colspan") or 1)}

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.case is not None:
            if not self.rangees:
                self.rangees.append([])
            self.case["texte"] = self.case["texte"].strip()
            self.rangees[-1].append(self.case)
            self.case = None

    def handle_data(self, data):
        if self.case is not None:
            self.case["texte"] += data


def lire_grille(texte):
    g = Grille()
    g.feed(texte)
    return [r for r in g.rangees if r]


def nb_colonnes(grille):
    return max((sum(c["colonnes"] for c in r) for r in grille), default=0)


def passages(lignes):
    """Étape 3 : un passage natif est une ligne, ou 2 ou 3 lignes qui se suivent dans un même bloc du PDF."""
    out = [li["texte"] for li in lignes]
    for n in (2, 3):
        for i in range(len(lignes) - n + 1):
            groupe = lignes[i:i + n]
            if len({li["bloc"] for li in groupe}) == 1:
                out.append(" ".join(li["texte"] for li in groupe))
    return out


def comparable(t):
    return re.sub(r"\s+", " ", t).strip()


# ---------- la chaîne ----------

def hauteur_ligne(lignes, blocs):
    """La hauteur médiane des lignes natives de la page ; sur une page sans texte natif, celle des blocs de texte de
    M2 divisée par leur nombre de lignes."""
    if lignes:
        return statistics.median(li["rect"][3] - li["rect"][1] for li in lignes)
    hs = [(b["rect"][3] - b["rect"][1]) / max(1, b["texte"].count("\n") + 1) for b in blocs if b["type"] == "texte"]
    return statistics.median(hs) if hs else 12.0


def m3(doc, p, blocs_m2):
    page = doc.pdf[p - 1]
    lignes, scan = doc.lignes[p]
    h = hauteur_ligne(lignes, blocs_m2)
    images = [list(im["bbox"]) for im in page.get_image_info()]

    # Étape 2 : la structure de M2.
    blocs = []
    for i, b in enumerate(blocs_m2):
        zone = ZONES_M2.get(b["etiquette"], "corps")
        typ = b["type"]
        if b["etiquette"] in ("header_image", "footer_image"):   # images d'en-tête ou de pied (logos)
            typ = "image"
        elif b["etiquette"] in ETIQUETTES_TITRE:
            typ = "titre"
        nb = {"type": typ, "zone": zone, "rect": b["rect"], "texte": b.get("texte", ""),
              "provenance": {"structure": f"M2 n° {i} ({b['etiquette']})", "regles": []}}
        if typ == "tableau":
            nb["grille"] = lire_grille(b["texte"])
            nb["texte"] = ""
        blocs.append(nb)

    # Étape 3 : les lettres du PDF, morceau de ligne par morceau de ligne.
    par_bloc, _ = partager(lignes, blocs)
    for j, b in enumerate(blocs):
        pv = b["provenance"]
        siennes = par_bloc.get(j, [])
        if b["type"] == "image":
            pv["texte"] = "aucun (image)"
            continue
        if scan:
            pv["texte"] = "reconnaissance (P2 : page scannée)"
        elif not siennes:
            dans_image = any(dedans(centre(b["rect"]), r) for r in images)
            pv["texte"] = "reconnaissance (P1 : image)" if dans_image else "M2 (aucune ligne native dans le cadre)"
        elif suites_isolees([w for li in siennes for w in li["texte"].split()]):
            pv["texte"] = "reconnaissance (P4 : lettres isolées)"
        elif b["type"] == "tableau":
            pv["texte"] = "natif ou M2, case par case (source dans chaque case)"
            ps = passages(ranger(siennes, h))
            for r in b["grille"]:
                for c in r:
                    meilleur, score = None, 0.0
                    for t in ps:
                        s = SequenceMatcher(None, comparable(c["texte"]), comparable(t)).ratio()
                        if s > score:
                            meilleur, score = t, s
                    c["ressemblance"] = round(score, 3)
                    if c["texte"] and score >= RESSEMBLANCE:
                        c["texte"], c["source"] = meilleur, "natif"
                    else:
                        c["source"] = "M2"
        else:
            b["texte"] = "\n".join(li["texte"] for li in ranger(siennes, h))
            b["lignes_natives"] = siennes
            pv["texte"] = f"natif ({len(siennes)} lignes)"

    # Étape 4 : R1 à R4.
    def colle(haut, bas):
        return 0 <= bas["rect"][1] - haut["rect"][3] <= ECART_COLLE * h or \
            (bas["rect"][1] < haut["rect"][3] and bas["rect"][1] >= haut["rect"][1])

    def largeur(b):
        return b["rect"][2] - b["rect"][0]

    def meme_largeur(a, b):
        return abs(largeur(a) - largeur(b)) <= MEME_LARGEUR * max(largeur(a), largeur(b))

    def union(*bs):
        return [min(b["rect"][0] for b in bs), min(b["rect"][1] for b in bs),
                max(b["rect"][2] for b in bs), max(b["rect"][3] for b in bs)]

    def rangee_large(titre, n):
        return [{"texte": titre["texte"], "rangees": 1, "colonnes": max(1, n),
                 "source": "titre " + titre["provenance"]["structure"]}]

    # R1 : une seule colonne, ce n'est pas un tableau.
    for b in blocs:
        if b["type"] == "tableau" and nb_colonnes(b["grille"]) == 1:
            b["type"] = "texte"
            b["texte"] = "\n".join(c["texte"] for r in b["grille"] for c in r if c["texte"])
            b["provenance"]["regles"].append({"regle": "R1", "colonnes": 1})
            del b["grille"]

    # R2 : en-tête détaché (avec, s'il y en a un, le titre collé entre les deux).
    j = 0
    while j < len(blocs):
        a = blocs[j]
        if a["type"] == "tableau" and len(a["grille"]) == 1:
            suite = blocs[j + 1:j + 3]
            if suite and suite[0]["type"] == "tableau" and colle(a, suite[0]) and meme_largeur(a, suite[0]):
                c = suite[0]
                c["provenance"]["regles"].append({"regle": "R2", "ecart": round(c["rect"][1] - a["rect"][3], 2),
                                                  "largeurs": [round(largeur(a), 2), round(largeur(c), 2)],
                                                  "en_tete": a["provenance"]["structure"]})
                c["grille"] = a["grille"] + c["grille"]
                c["rect"] = union(a, c)
                del blocs[j]
                continue
            if len(suite) == 2 and suite[0]["type"] == "titre" and suite[1]["type"] == "tableau" \
                    and colle(a, suite[0]) and colle(suite[0], suite[1]) and meme_largeur(a, suite[1]):
                t, c = suite
                n = nb_colonnes(c["grille"])
                c["provenance"]["regles"].append({"regle": "R2", "ecarts": [round(t["rect"][1] - a["rect"][3], 2),
                                                  round(c["rect"][1] - t["rect"][3], 2)],
                                                  "largeurs": [round(largeur(a), 2), round(largeur(c), 2)],
                                                  "en_tete": a["provenance"]["structure"],
                                                  "section": t["provenance"]["structure"]})
                c["grille"] = a["grille"] + [rangee_large(t, n)] + c["grille"]
                c["rect"] = union(a, t, c)
                del blocs[j:j + 2]
                continue
        j += 1

    # R3 : un titre collé au haut d'un tableau, presque aussi large que lui, en est la première rangée.
    j = 0
    while j < len(blocs) - 1:
        t, c = blocs[j], blocs[j + 1]
        if t["type"] == "titre" and c["type"] == "tableau" and colle(t, c) \
                and largeur(t) >= TITRE_LARGE * largeur(c):
            c["provenance"]["regles"].append({"regle": "R3", "ecart": round(c["rect"][1] - t["rect"][3], 2),
                                              "part_largeur": round(largeur(t) / largeur(c), 3),
                                              "titre": t["provenance"]["structure"]})
            c["grille"] = [rangee_large(t, nb_colonnes(c["grille"]))] + c["grille"]
            c["rect"] = union(t, c)
            del blocs[j]
            continue
        j += 1

    # R4 : aucun texte perdu (page native seulement).
    if not scan:
        _, sans_bloc = partager(lignes, blocs)
        orphelines = {}
        for li in sans_bloc:
            orphelines.setdefault(li["bloc"], []).append(li)
        for nb, ls in orphelines.items():
            ls = ranger(ls, h)
            r = union(*({"rect": li["rect"]} for li in ls))
            nouveau = {"type": "texte", "zone": "corps", "rect": r, "texte": "\n".join(li["texte"] for li in ls),
                       "lignes_natives": ls,
                       "provenance": {"structure": "R4", "texte": f"natif ({len(ls)} lignes)",
                                      "regles": [{"regle": "R4", "bloc_pdf": nb, "lignes": len(ls)}]}}
            # Après le bloc qui la précède dans sa colonne : le plus bas des blocs au-dessus qui la chevauchent en x.
            avant = [i for i, b in enumerate(blocs) if b["rect"][3] <= r[1] + 0.5 * h
                     and b["rect"][0] < r[2] and r[0] < b["rect"][2]]
            if avant:
                i = max(avant, key=lambda i: blocs[i]["rect"][3]) + 1
                nouveau["provenance"]["regles"][0]["apres"] = blocs[i - 1]["provenance"]["structure"]
            else:
                dessous = [i for i, b in enumerate(blocs) if b["rect"][0] < r[2] and r[0] < b["rect"][2]]
                i = min(dessous) if dessous else len(blocs)
                nouveau["provenance"]["regles"][0]["apres"] = "début de colonne"
            blocs.insert(i, nouveau)

    # Étape 5 : les titres et leur niveau.
    for b in blocs:
        if b["type"] not in ("texte", "titre") or b["zone"] != "corps":
            continue
        pv = b["provenance"]
        if "lignes_natives" in b:
            s = style_titre(b["lignes_natives"], doc.corps)
            b["type"] = "titre" if s else "texte"
            pv["titre"] = {"decide_par": "police", "style": list(s) if s else None}
        elif b["type"] == "titre":
            s = None
            pv["titre"] = {"decide_par": "M2"}
        else:
            continue
        if b["type"] != "titre":
            continue
        texte = norme(b["texte"])
        signet = next((niv for niv, t, pg in doc.signets if pg == p and t == texte), None)
        numero = re.match(r"^(\d+(?:\.\d+)*)\.?\s", b["texte"].strip())
        if signet is not None:
            b["niveau"], pv["titre"]["niveau_par"] = min(signet, 3), "sommaire"
        elif numero:
            b["niveau"], pv["titre"]["niveau_par"] = min(numero.group(1).count(".") + 1, 3), "numéro"
        elif s and s in doc.styles:
            b["niveau"], pv["titre"]["niveau_par"] = min(doc.styles.index(s) + 1, 3), "style"
        else:
            b["niveau"], pv["titre"]["niveau_par"] = None, "M2 sans niveau"

    for b in blocs:
        b.pop("lignes_natives", None)
    return blocs


docs, resultats = {}, {}
for cle in m2:
    L, p = cle.split("-")
    if L not in docs:
        docs[L] = Document(next(contrats.glob(f"assureur_{L.lower()}_*.pdf")))
    resultats[cle] = m3(docs[L], int(p), m2[cle])

sortie_f.write_text(json.dumps({"blocs": resultats}, ensure_ascii=False, indent=1), encoding="utf-8")
types = Counter(b["type"] for v in resultats.values() for b in v)
regles = Counter(r["regle"] for v in resultats.values() for b in v for r in b["provenance"]["regles"])
sources = Counter(b["provenance"].get("texte", "?").split(" (")[0] for v in resultats.values() for b in v)
cases = Counter(c.get("source", "M2 (page reconnue)").split(" ")[0] for v in resultats.values() for b in v
                for r in b.get("grille", []) for c in r)
niveaux = Counter(b["provenance"]["titre"]["niveau_par"] for v in resultats.values() for b in v if b["type"] == "titre")
print(f"M3 : {len(resultats)} pages, {sum(types.values())} blocs {dict(types)}")
print(f"  règles : {dict(regles)} ; texte : {dict(sources)} ; cases : {dict(cases)} ; niveaux : {dict(niveaux)}")
