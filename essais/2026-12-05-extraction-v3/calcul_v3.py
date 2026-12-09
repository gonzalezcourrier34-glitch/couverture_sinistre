"""Calcul de la mesure v3 (criteres_extraction_v3.md, figés) : L, O, G, C, T par outil et par niveau, les deux sortes
d'échec, les seuils, la lecture pondérée (lecture_ponderee.md) et la sortie (sorties_mesure_v3.md).
Écrit le 9 déc. 2026, après le verrou de la vérité et AVANT tout passage d'outil : rien de ce que rendent les outils
n'a pu l'influencer. N'affiche que des nombres, jamais le texte des CG.

Usage : calcul_v3.py <vérité> <dossier des sorties> <sortie des résultats .json> <outil> [<outil>…]
        un outil est m1, m1max, m2 ou m3 : sa sortie est <dossier des sorties>/<outil>.json.
Lancement : uv run --no-project --python 3.12 --with pymupdf==2.2 --with numpy python -I -W ignore calcul_v3.py …

Lectures des critères faites ici (écrites avant de voir une sortie, rendues dans le compte rendu) :
- Texte rendu (L, O) : les blocs de l'outil dans leur ordre (texte, titre, puis les cases d'un tableau rangée par
  rangée), quelle que soit leur zone ; une puce en début de ligne est retirée, puis tous les blancs (retours à la
  ligne compris) deviennent une espace : une ligne de la vérité peut ainsi se retrouver même si l'outil l'a coupée.
- L : « le passage le plus proche » = distance d'édition minimale entre la ligne et un passage du texte rendu
  (alignement semi-global) ; taux d'un niveau = somme des distances (une ligne manquante compte au plus sa longueur)
  sur somme des longueurs. Erreur grave : une opération d'édition qui touche un chiffre, « € » ou « % ».
  Rien rendu = ligne manquante (taux > 50 %) ; mal rendu = ligne retrouvée avec au moins une erreur. À distance
  égale, le passage choisi est le premier qui suit la ligne précédente dans l'ordre de Stéphane (un texte présent
  deux fois dans le rendu ne fausse pas l'ordre).
- O : place d'une ligne retrouvée = début de son passage ; lignes à déplacer = retrouvées moins la plus longue suite
  dans l'ordre de Stéphane (au sens large : deux lignes au même endroit sont dans l'ordre) ; taux d'un niveau = somme des lignes à déplacer sur somme des lignes retrouvées.
- G : un tableau de l'outil correspond à un tableau de la vérité s'il contient des textes connus de celui-ci (textes
  et en-têtes des cases tirées, ressemblance d'au moins 0,5) ; appariement qui en retrouve le plus. Tableau de la
  vérité sans correspondant : non trouvé (rien rendu) ; tableau de l'outil sans correspondant : faux tableau.
  Grille de M1 (`extract()` de PyMuPDF, None pour une position couverte par une case fusionnée, sans le sens) : une
  rangée dont seule la colonne 1 a une case est fusionnée sur toute la largeur ; sinon une case s'étend à
  droite sur les None qui la suivent, puis vers le bas sur les rangées où toutes ses colonnes sont None ; un None
  resté seul est une case vide (lecture approchée, ambiguë dans d'autres formes : limite pour M1 et M1-max). Grilles de M2 et M3 : rowspan et colspan du HTML.
  GriTS-Top : grits_reference.py (table-transformer, vérifié : grits_reference_verification.md).
- C : une case de la vérité est juste si une case d'un tableau de l'outil, sur la même page, a le même texte, si la
  case de sa rangée, sur elle ou à sa gauche, a l'en-tête de rangée (précision 14 bis), et si une case de sa colonne,
  sur elle ou au-dessus, a l'en-tête de colonne (précision 14) ; un en-tête vide dans la vérité (précisions 14 et 18) n'impose rien.
  Symboles, puces et retours à la ligne : symboles_v3.md. Rien rendu = aucune case de l'outil à la place donnée
  par les en-têtes, ou seulement des cases vides ; mal rendu = une case à cette place, au texte faux.
- T : titres de l'outil = blocs « titre » de M3, blocs de M2 étiquetés paragraph_title, doc_title, figure_title
  (les étiquettes de titre de m3.md) ; M1 et M1-max n'en rendent pas (T échoue d'office). Un titre de la vérité est
  trouvé si un titre de l'outil lui ressemble à au plus 50 % d'erreur (la règle « manquante » de L), un titre de
  l'outil ne servant qu'une fois ; faux titre = titre de l'outil sans correspondant. Niveau jugé si l'outil en donne
  (M3) : niveau absent ou faux = mal rendu. Non trouvé : mal rendu si son texte est dans le texte rendu (vu, pas
  rendu comme titre), rien rendu sinon.
"""
import html.parser
import itertools
import json
import re
import sys
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import grits_reference

NIVEAUX = ("N1", "N2", "N3", "N4")
MANQUANTE = 0.50          # L : une ligne dont le taux dépasse 50 % est manquante (critères)
SEUIL_L, SEUIL_O, SEUIL_G = 0.01, 0.02, 0.95
RESSEMBLE = 0.5           # G : un texte connu « se retrouve » dans un tableau de l'outil
GRAVES = set("0123456789€%")
ETIQUETTES_TITRE = {"paragraph_title", "doc_title", "figure_title"}

# ---------- normalisation (critères v3) ----------
LIGATURES = {"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl", "ﬅ": "st", "ﬆ": "st"}
APOSTROPHES = "’‘ʼ´`′"
PUCES = "•●▪◦‣⁃∙·-–—*"


def normaliser(s):
    s = unicodedata.normalize("NFC", s or "")
    for a, b in LIGATURES.items():
        s = s.replace(a, b)
    for a in APOSTROPHES:
        s = s.replace(a, "'")
    s = "".join(" " if unicodedata.category(c) == "Zs" or c in "\t\r\n" else c for c in s)
    s = re.sub(r" +", " ", s).strip()
    s = re.sub(r"(?<=\d) (?=\d)", "", s)
    return s


def sans_puce(ligne):
    return re.sub(rf"^\s*[{re.escape(PUCES)}](?=\s)", "", ligne)


# ---------- symboles et puces dans les cases (symboles_v3.md) ----------
def lire_symboles():
    t = (ICI / "symboles_v3.md").read_text(encoding="utf-8")
    table = {}
    for ligne in t.splitlines():
        m = re.match(r"\| `(\[[a-z]+\])` \|[^|]*\| (.*) \|$", ligne)
        if m:
            mot, ecr = m.group(1), m.group(2)
            formes = re.findall(r"(\S+) \(U\+[0-9A-F]+\)", ecr) + re.findall(r"`([^`]+)`", ecr)
            for f in formes:
                assert f not in table, f"écriture acceptée pour deux mots : {f}"
                table[f] = mot
    assert set(table.values()) == {"[coche]", "[rectangle]", "[rond]", "[triangle]", "[barre]"}, table
    return table


SYMBOLES = lire_symboles()


def remplacer_symboles(s):
    """Une écriture acceptée, rendue comme un mot à part, devient le mot entre crochets (symboles_v3.md, règle 3)."""
    for forme in sorted(SYMBOLES, key=len, reverse=True):
        s = re.sub(rf"(?<!\S){re.escape(forme)}(?!\S)", SYMBOLES[forme], s)
    return s


def puces_case(s):
    """Retours à la ligne en espaces ; puce en début de case ou entourée d'espaces retirée (symboles_v3.md)."""
    s = re.sub(r"\s+", " ", s or "")
    return re.sub(rf"(?:^|(?<= ))[{re.escape(PUCES)}](?= |$)", "", s)


def norm_case(texte_outil, texte_verite):
    """Le texte d'une case de l'outil, normalisé pour être comparé à celui de la vérité."""
    if re.search(r"\[[a-z]+\]", texte_verite or ""):
        return normaliser(remplacer_symboles(texte_outil or ""))
    return normaliser(puces_case(texte_outil))


def norm_verite_case(t):
    return normaliser(t) if re.search(r"\[[a-z]+\]", t or "") else normaliser(puces_case(t))


# ---------- distances ----------
def lev(a, b):
    if len(a) < len(b):
        a, b = b, a
    prec = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cour = [i]
        for j, cb in enumerate(b, 1):
            cour.append(min(prec[j] + 1, cour[j - 1] + 1, prec[j - 1] + (ca != cb)))
        prec = cour
    return prec[-1]


def passage(ligne, texte, apres=0):
    """Alignement semi-global : (distance minimale, début, fin, grave) du passage de `texte` le plus proche de
    `ligne`. grave : une opération d'édition de cet alignement touche un chiffre, « € » ou « % ». À distance égale,
    le passage qui commence au plus tôt à partir de `apres` (la place de la ligne précédente dans l'ordre de
    Stéphane), sinon le premier."""
    n, m = len(ligne), len(texte)
    if n == 0:
        return 0, 0, 0, False
    if m == 0:
        return n, 0, 0, any(c in GRAVES for c in ligne)
    # d[i][j] : coût d'aligner ligne[:i] sur un passage finissant en j ; départ libre dans le texte.
    d = [[0] * (m + 1)]
    for i in range(1, n + 1):
        prec, cour, c = d[-1], [i], ligne[i - 1]
        for j in range(1, m + 1):
            cour.append(min(prec[j] + 1, cour[j - 1] + 1, prec[j - 1] + (c != texte[j - 1])))
        d.append(cour)
    dist = min(d[n])
    candidats = [remonter(d, ligne, texte, fin) for fin in range(m + 1) if d[n][fin] == dist]
    debut, fin, grave = min(candidats, key=lambda x: (x[0] < apres, x[0]))
    return dist, debut, fin, grave


def remonter(d, ligne, texte, fin):
    """(début, fin, grave) de l'alignement optimal qui finit en `fin`."""
    i, j, grave = len(ligne), fin, False
    while i > 0:
        if j > 0 and d[i][j] == d[i - 1][j - 1] + (ligne[i - 1] != texte[j - 1]):
            if ligne[i - 1] != texte[j - 1] and (ligne[i - 1] in GRAVES or texte[j - 1] in GRAVES):
                grave = True
            i, j = i - 1, j - 1
        elif d[i][j] == d[i - 1][j] + 1:
            grave |= ligne[i - 1] in GRAVES
            i -= 1
        else:
            grave |= texte[j - 1] in GRAVES
            j -= 1
    return j, fin, grave


def plus_longue_suite(xs):
    """Longueur de la plus longue suite croissante au sens large (deux lignes au même endroit sont dans l'ordre)."""
    import bisect
    t = []
    for x in xs:
        k = bisect.bisect_right(t, x)
        t[k:k + 1] = [x]
    return len(t)


# ---------- lecture des sorties d'outils ----------
class GrilleHTML(html.parser.HTMLParser):
    """Recopié de m3.py (lire_grille), pour lire les tableaux HTML de M2 de la même façon que M3."""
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


def cases_html(rangees):
    """Cases (r0, c0, r1, c1, texte), fins exclues, d'une grille à rowspan/colspan."""
    pris, cases = set(), []
    for r, rangee in enumerate(rangees):
        c = 0
        for case in rangee:
            while (r, c) in pris:
                c += 1
            h, larg = max(1, case["rangees"]), max(1, case["colonnes"])
            cases.append((r, c, r + h, c + larg, case["texte"]))
            pris |= {(a, b) for a in range(r, r + h) for b in range(c, c + larg)}
            c += larg
    return cases


def cases_m1(grille):
    """Cases d'une grille `extract()` de PyMuPDF (None = position couverte par une case fusionnée)."""
    if not grille:
        return []
    n, m = len(grille), max(len(r) for r in grille)
    g = [list(r) + [None] * (m - len(r)) for r in grille]
    pris, cases = set(), []
    for r in range(n):   # rangée dont seule la colonne 1 a une case : fusionnée sur toute la largeur
        if m > 1 and g[r][0] is not None and all(x is None for x in g[r][1:]):
            cases.append((r, 0, r + 1, m, g[r][0]))
            pris |= {(r, b) for b in range(m)}
    for r in range(n):
        for c in range(m):
            if (r, c) in pris or g[r][c] is None:
                continue
            c1 = c + 1
            while c1 < m and g[r][c1] is None and (r, c1) not in pris:
                c1 += 1
            r1 = r + 1
            while r1 < n and all(g[r1][x] is None and (r1, x) not in pris for x in range(c, c1)):
                r1 += 1
            cases.append((r, c, r1, c1, g[r][c]))
            pris |= {(a, b) for a in range(r, r1) for b in range(c, c1)}
    cases += [(r, c, r + 1, c + 1, "") for r in range(n) for c in range(m) if (r, c) not in pris]
    return cases


def lire_outil(outil, blocs):
    """Pour une page : le texte rendu (morceaux dans l'ordre), les tableaux (listes de cases), les titres."""
    morceaux, tableaux, titres = [], [], []
    for b in blocs:
        if b["type"] == "tableau":
            if outil in ("m1", "m1max"):
                cs = cases_m1(b.get("grille") or [])
            elif outil == "m3":
                cs = cases_html(b.get("grille") or [])
            else:
                g = GrilleHTML()
                g.feed(b.get("texte") or "")
                cs = cases_html([r for r in g.rangees if r])
            tableaux.append(cs)
            for r0 in sorted({c[0] for c in cs}):
                morceaux += [c[4] or "" for c in sorted(cs, key=lambda c: c[1]) if c[0] == r0]
        elif b["type"] in ("texte", "titre"):
            morceaux.append(b.get("texte") or "")
            est_titre = (b["type"] == "titre") if outil == "m3" else (b.get("etiquette") in ETIQUETTES_TITRE)
            if est_titre and outil not in ("m1", "m1max"):
                titres.append({"texte": b.get("texte") or "", "niveau": b.get("niveau") if outil == "m3" else None})
    lignes = [sans_puce(li) for m in morceaux for li in (m or "").split("\n")]
    return normaliser(" ".join(lignes)), tableaux, titres


# ---------- mesures d'une page ----------
def mesurer_L_O(V, texte):
    lignes = {r["n"]: r["texte"] for r in V["reperes"] if r["statut"] == "ligne"}
    res, apres = {}, 0
    for n in [k for k in V["ordre"] if k in lignes] + [k for k in lignes if k not in V["ordre"]]:
        ref = normaliser(sans_puce(lignes[n]))
        dist, debut, _, grave = passage(ref, texte, apres)
        if dist / max(1, len(ref)) <= MANQUANTE:
            apres = debut
        taux = dist / max(1, len(ref))
        res[n] = {"long": len(ref), "dist": min(dist, len(ref)), "manquante": taux > MANQUANTE,
                  "grave": grave and taux <= MANQUANTE, "debut": debut}
    retrouvees = [n for n in V["ordre"] if n in res and not res[n]["manquante"]]
    a_deplacer = len(retrouvees) - plus_longue_suite([res[n]["debut"] for n in retrouvees])
    return {"lignes": len(res), "caracteres": sum(x["long"] for x in res.values()),
            "distance": sum(x["dist"] for x in res.values()),
            "manquantes": sum(x["manquante"] for x in res.values()),
            "graves": sum(x["grave"] for x in res.values()),
            "mal_rendues": sum((not x["manquante"]) and x["dist"] > 0 for x in res.values()),
            "retrouvees": len(retrouvees), "a_deplacer": a_deplacer}


def grille_relative(cases, n, m):
    a = np.empty((n, m), dtype=object)
    for r0, c0, r1, c1, _ in cases:
        for r in range(r0, r1):
            for c in range(c0, c1):
                a[r, c] = [c0 - c, r0 - r, c1 - c, r1 - r]
    for r in range(n):
        for c in range(m):
            if a[r, c] is None:
                a[r, c] = [0, 0, 1, 1]
    return a


def cases_verite(T):
    pris, cases = set(), []
    for r, c, h, larg in T["fusions"]:
        cases.append((r - 1, c - 1, r - 1 + h, c - 1 + larg, None))
        pris |= {(a, b) for a in range(r - 1, r - 1 + h) for b in range(c - 1, c - 1 + larg)}
    cases += [(r, c, r + 1, c + 1, None) for r in range(T["rangees"]) for c in range(T["colonnes"])
              if (r, c) not in pris]
    return cases


def textes_connus(T):
    out = []
    for c in T["cases"]:
        for k in ("texte", "entete_rangee", "entete_colonne"):
            t = norm_verite_case(c[k])
            if t:
                out.append(t)
    return out


def ressemble(a, b):
    return SequenceMatcher(None, a, b, autojunk=False).ratio() >= RESSEMBLE


def apparier(V, tableaux):
    """Appariement tableaux de la vérité -> tableaux de l'outil qui retrouve le plus de textes connus."""
    nv, no = len(V["tableaux"]), len(tableaux)
    textes_o = [[normaliser(puces_case(remplacer_symboles(c[4] or ""))) for c in cs] for cs in tableaux]
    score = [[sum(any(ressemble(t, x) for x in textes_o[j] if x) for t in textes_connus(V["tableaux"][i]))
              for j in range(no)] for i in range(nv)]
    meilleur, choix = -1, {}
    for perm in itertools.permutations(list(range(no)) + [None] * nv, nv):
        s = sum(score[i][j] for i, j in enumerate(perm) if j is not None)
        if any(j is not None and score[i][j] == 0 for i, j in enumerate(perm)):
            continue
        if s > meilleur:
            meilleur, choix = s, {i: j for i, j in enumerate(perm) if j is not None}
    return choix


def mesurer_G(V, tableaux, choix):
    res = []
    for i, T in enumerate(V["tableaux"]):
        j = choix.get(i)
        if j is None:
            res.append({"trouve": False})
            continue
        cs = tableaux[j]
        n = max((c[2] for c in cs), default=0)
        m = max((c[3] for c in cs), default=0)
        vraie = grille_relative(cases_verite(T), T["rangees"], T["colonnes"])
        rendue = grille_relative(cs, n, m) if n and m else grille_relative([], 1, 1)
        g = grits_reference.grits_top(vraie, rendue)[0]
        compte = (n, m) == (T["rangees"], T["colonnes"])
        res.append({"trouve": True, "compte": compte, "grits": round(float(g), 4),
                    "reussi": bool(compte and g >= SEUIL_G)})
    return {"tableaux": res, "faux": len(tableaux) - len(choix)}


def mesurer_C(V, tableaux):
    res = []
    for T in V["tableaux"]:
        for k in T["cases"]:
            ref = "" if k.get("vide") else norm_verite_case(k["texte"])
            er, ec = norm_verite_case(k["entete_rangee"]), norm_verite_case(k["entete_colonne"])
            juste, place = False, []
            for cs in tableaux:
                for x in cs:
                    r0, c0 = x[0], x[1]
                    ok_r = (not er) or any(normaliser(puces_case(y[4])) == er
                                           for y in cs if y[0] <= r0 < y[2] and y[1] <= c0)
                    ok_c = (not ec) or any(normaliser(puces_case(y[4])) == ec
                                           for y in cs if y[1] <= c0 < y[3] and y[0] <= r0)
                    if ok_r and ok_c:
                        t = norm_case(x[4], k["texte"])
                        place.append(t)
                        juste |= (t == ref)
            res.append("juste" if juste else ("mal rendu" if any(place) else "rien rendu"))
    return res


def mesurer_T(V, titres, texte, donne_niveaux):
    refs = [(normaliser(t["texte"]), t["niveau"]) for t in V["titres"]]
    outil = [(normaliser(t["texte"]), t["niveau"]) for t in titres]
    libres, res = set(range(len(outil))), []
    for ref, niv in refs:
        meilleur = min(libres, key=lambda j: lev(ref, outil[j][0]), default=None)
        if meilleur is not None and lev(ref, outil[meilleur][0]) / max(1, len(ref)) <= MANQUANTE:
            libres.discard(meilleur)
            n_o = outil[meilleur][1]
            res.append({"niveau": niv, "trouve": True,
                        "niveau_juste": (n_o == niv) if donne_niveaux else None})
        else:
            vu = passage(ref, texte)[0] / max(1, len(ref)) <= MANQUANTE if ref else False
            res.append({"niveau": niv, "trouve": False, "vu": vu})
    return {"titres": res, "faux": len(libres)}


# ---------- assemblage ----------
def mesurer_outil(outil, V, sortie):
    blocs = sortie["blocs"]
    pages = {}
    for p in V["ordre"]:
        texte, tableaux, titres = lire_outil(outil, blocs.get(p, []))
        Vp = V["pages"][p]
        choix = apparier(Vp, tableaux) if Vp["tableaux"] else {}
        pages[p] = {"niveau": V["niveaux"][p], "rendu": p in blocs and bool(blocs[p]),
                    "LO": mesurer_L_O(Vp, texte),
                    "G": mesurer_G(Vp, tableaux, choix),
                    "C": mesurer_C(Vp, tableaux),
                    "T": None if outil in ("m1", "m1max") else mesurer_T(Vp, titres, texte, outil == "m3"),
                    "duree_s": round(sortie.get("durees", {}).get(p, 0.0), 2)}
    return pages


def par_niveau(outil, pages):
    out = {}
    for N in NIVEAUX:
        ps = [x for x in pages.values() if x["niveau"] == N]
        if not ps:
            continue
        lo = {k: sum(x["LO"][k] for x in ps) for k in ps[0]["LO"]}
        tabs = [t for x in ps for t in x["G"]["tableaux"]]
        faux_tab = sum(x["G"]["faux"] for x in ps)
        cases = [c for x in ps for c in x["C"]]
        r = {"pages": len(ps), "peu_de_pages": len(ps) < 6, "duree_s": round(sum(x["duree_s"] for x in ps), 1)}
        if lo["lignes"]:
            r["L"] = {"taux": lo["distance"] / lo["caracteres"], "lignes": lo["lignes"], "manquantes": lo["manquantes"],
                      "graves": lo["graves"], "rien_rendu": lo["manquantes"], "mal_rendu": lo["mal_rendues"]}
            r["L"]["passe"] = r["L"]["taux"] <= SEUIL_L and not lo["manquantes"] and not lo["graves"]
            r["O"] = {"taux": lo["a_deplacer"] / lo["retrouvees"] if lo["retrouvees"] else None,
                      "a_deplacer": lo["a_deplacer"], "retrouvees": lo["retrouvees"],
                      "rien_rendu": lo["manquantes"], "mal_rendu": lo["a_deplacer"]}
            r["O"]["passe"] = r["O"]["taux"] is not None and r["O"]["taux"] <= SEUIL_O
        if tabs:
            r["G"] = {"tableaux": len(tabs), "trouves": sum(t["trouve"] for t in tabs), "faux": faux_tab,
                      "reussis": sum(t.get("reussi", False) for t in tabs),
                      "rien_rendu": sum(not t["trouve"] for t in tabs),
                      "mal_rendu": sum(t["trouve"] and not t["reussi"] for t in tabs) + faux_tab,
                      "grits": [t.get("grits") for t in tabs]}
            r["G"]["part"] = r["G"]["reussis"] / len(tabs)
            r["G"]["passe"] = r["G"]["trouves"] == len(tabs) and faux_tab <= 1 and r["G"]["reussis"] == len(tabs)
            r["C"] = {"cases": len(cases), "justes": cases.count("juste"), "rien_rendu": cases.count("rien rendu"),
                      "mal_rendu": cases.count("mal rendu")}
            r["C"]["part"] = r["C"]["justes"] / len(cases)
            r["C"]["passe"] = r["C"]["justes"] == len(cases)
        if outil in ("m1", "m1max"):
            r["T"] = {"passe": False, "raison": "T échoue d'office (critères)", "part": 0.0}
        else:
            ts = [t for x in ps for t in x["T"]["titres"]]
            t12 = [t for t in ts if t["niveau"] in (1, 2)]
            faux_max = max(x["T"]["faux"] for x in ps)
            r["T"] = {"titres": len(ts), "trouves": sum(t["trouve"] for t in ts), "titres_1_2": len(t12),
                      "trouves_1_2": sum(t["trouve"] for t in t12), "faux": sum(x["T"]["faux"] for x in ps),
                      "faux_max_par_page": faux_max,
                      "niveaux_faux": sum(t["trouve"] and t.get("niveau_juste") is False for t in ts),
                      "rien_rendu": sum(not t["trouve"] and not t["vu"] for t in ts),
                      "mal_rendu": sum(not t["trouve"] and t["vu"] for t in ts)
                      + sum(t["trouve"] and t.get("niveau_juste") is False for t in ts)}
            r["T"]["part"] = r["T"]["trouves_1_2"] / len(t12) if t12 else None
            r["T"]["passe"] = r["T"]["trouves_1_2"] == len(t12) and faux_max <= 1
        r["passe"] = all(r[k]["passe"] for k in ("L", "O", "G", "C", "T") if k in r)
        out[N] = r
    return out


def poids():
    """Lecture pondérée, règle 1 et 6 : part de chaque niveau parmi les pages montrées, schémas mis à part."""
    T = json.loads((ICI / "tirage.json").read_text(encoding="utf-8"))
    S = {s["page"] for s in json.loads((ICI / "schemas.json").read_text(encoding="utf-8"))["pages"]}
    compte = {N: sum(c["reponse"] == N and c["page"] not in S for c in T["classements"]) for N in NIVEAUX}
    total = sum(compte.values())
    return {N: compte[N] / total for N in NIVEAUX}, compte, len(S)


def pondere(niveaux, mesure, cle, w):
    vals = {N: niveaux[N][mesure][cle] for N in niveaux if mesure in niveaux[N] and niveaux[N][mesure].get(cle)
            is not None}
    if not vals:
        return None
    s = sum(w[N] for N in vals)
    return sum(w[N] * v for N, v in vals.items()) / s


def sortie(resultats):
    """sorties_mesure_v3.md : M2 et M3 sont les seuls candidats ; ordre de simplicité M2, puis M3."""
    cand = [o for o in ("m2", "m3") if o in resultats]
    if not cand:
        return {"decision": "aucun candidat mesuré"}
    passe = {o: {N for N, r in resultats[o]["niveaux"].items() if r["passe"]} for o in cand}
    for o in cand:
        if passe[o] >= set(NIVEAUX):
            return {"decision": "1. adopté", "outil": o}
    for o in cand:
        if passe[o] >= {"N2", "N4"}:
            return {"decision": "2. adopté avec réserve", "outil": o,
                    "niveaux_rates": sorted(set(NIVEAUX) - passe[o])}

    def couples(o):
        return sum(r[k]["passe"] for r in resultats[o]["niveaux"].values() for k in ("L", "O", "G", "C", "T") if k in r)
    proche = max(cand, key=lambda o: (couples(o), -(resultats[o]["pondere"]["L"] or 1), -cand.index(o)))
    return {"decision": "3. une correction, une seule", "outil_le_plus_proche": proche,
            "couples_passes": {o: couples(o) for o in cand}}


def principal():
    verite_f, dossier, sortie_f, outils = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4:]
    V = json.loads(verite_f.read_text(encoding="utf-8"))
    assert V.get("verrou_definitif"), "la vérité doit être verrouillée avant le calcul"
    w, compte, n_schemas = poids()
    resultats = {}
    for o in outils:
        s = json.loads((dossier / f"{o}.json").read_text(encoding="utf-8"))
        pages = mesurer_outil(o, V, s)
        niv = par_niveau(o, pages)
        resultats[o] = {"pages": pages, "niveaux": niv,
                        "pondere": {k: pondere(niv, k, c, w) for k, c in
                                    (("L", "taux"), ("O", "taux"), ("G", "part"), ("C", "part"), ("T", "part"))}}
    out = {"poids": w, "pages_par_niveau_au_tirage": compte, "schemas_mis_a_part": n_schemas,
           "resultats": resultats, "sortie": sortie(resultats)}
    sortie_f.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    # Affichage : des nombres seulement.
    print("poids :", {N: round(v, 3) for N, v in w.items()})
    for o, R in resultats.items():
        print(f"\n{o.upper()}")
        for N, r in R["niveaux"].items():
            morceaux = []
            if "L" in r:
                morceaux.append(f"L {r['L']['taux']:.2%} manq {r['L']['manquantes']} graves {r['L']['graves']} "
                                f"{'ok' if r['L']['passe'] else 'ÉCHEC'}")
                ot = "-" if r["O"]["taux"] is None else f"{r['O']['taux']:.1%}"
                morceaux.append(f"O {ot} {'ok' if r['O']['passe'] else 'ÉCHEC'}")
            if "G" in r:
                morceaux.append(f"G {r['G']['reussis']}/{r['G']['tableaux']} faux {r['G']['faux']} "
                                f"{'ok' if r['G']['passe'] else 'ÉCHEC'}")
                morceaux.append(f"C {r['C']['justes']}/{r['C']['cases']} {'ok' if r['C']['passe'] else 'ÉCHEC'}")
            t = r["T"]
            morceaux.append("T échec d'office" if "raison" in t else
                            f"T {t['trouves_1_2']}/{t['titres_1_2']} (tous {t['trouves']}/{t['titres']}) faux max "
                            f"{t['faux_max_par_page']} {'ok' if t['passe'] else 'ÉCHEC'}")
            print(f"  {N} ({r['pages']} p.{', peu de pages' if r['peu_de_pages'] else ''}) : " + " ; ".join(morceaux)
                  + f" -> {'PASSE' if r['passe'] else 'ne passe pas'}")
        print("  pondéré :", {k: (None if v is None else round(v, 4)) for k, v in R["pondere"].items()})
    print("\nsortie :", out["sortie"])


if __name__ == "__main__":
    principal()
