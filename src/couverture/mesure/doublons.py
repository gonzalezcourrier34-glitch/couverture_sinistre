"""Les doublons du vocabulaire, proposés par embeddings (DEMARCHE 7.276).

Chaque contrat ajoute des variables au vocabulaire ; la même notion finit par y entrer deux fois sous deux noms
(`travaux_construction` chez B, `travaux_batiment` au commun). En 7.140, une relecture à la main des questions, une
à une, en a trouvé huit groupes. Ici, chaque variable reçoit un vecteur (son libellé et sa question, ou avec ses
valeurs), et les paires les plus proches forment une liste courte à relire. Rien n'est fusionné : l'embedding
propose, un humain décide (deux délais comptés différemment se ressemblent et ne sont pas la même variable).

La mesure : où tombent, dans le classement des paires, celles que la relecture de 7.140 avait trouvées.

L'alerte (7.278) : quand le modèle propose une variable nouvelle (`couverture rediger`), les variables existantes
les plus proches s'affichent sous la proposition, au-dessus d'un seuil. La mesure de 7.277 a montré que l'embedding
rate les doublons qui changent de mots ; il ne remplace donc pas la relecture, il l'aide à ne pas en oublier.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

from ..analyse import sens

VARIANTES = ("question", "complet")

# Les groupes de 7.140, relus à la main, réduits aux variables qui existent encore : les clés laissées dehors
# (`cles_a_proximite`, `cles_deposees_exterieur`) ont été fusionnées depuis.
REFERENCE: tuple[tuple[str, ...], ...] = (
    ("travaux_construction", "travaux_batiment"),
    ("fermeture", "serrure_cylindre", "serrure_surete"),
    ("canalisation_enterree", "canalisation_encastree"),
    ("vent_80_kmh_irm", "vent_100_kmh"),
    ("batiment_vacant_90j", "local_inoccupe_12_mois"),
    ("emmenagement", "duree_demenagement"),
    ("vent_dommages_voisins", "neige_dommages_voisins"),
)
RANGS = (10, 20, 30, 50)
SOUSCRIPTION = "conditions_particulieres"
# Le seuil de l'alerte (variante « complet ») : en 7.277, les vrais doublons des 30 premières paires étaient entre
# 0,92 et 0,99. Une alerte de trop coûte une ligne à lire ; on descend un peu plus bas.
SEUIL_ALERTE = 0.90


@dataclass(frozen=True)
class Variable:
    nom: str
    fichier: str
    libelle: str
    question: str
    valeurs: tuple[str, ...]
    source: str | None = None

    def texte(self, variante: str) -> str:
        if variante == "question":
            return f"{self.libelle}. {self.question}"
        if variante == "complet":
            return f"{self.libelle}. {self.question} Réponses possibles : {', '.join(self.valeurs)}."
        raise ValueError(f"variante inconnue : {variante}")


def variables(dossier: Path) -> list[Variable]:
    """Toutes les variables des fichiers du vocabulaire, avec le fichier où elles sont rangées."""
    sortie = []
    for f in sorted(Path(dossier).glob("*.json")):
        for nom, v in json.loads(f.read_text(encoding="utf-8"))["variables"].items():
            libelles = v.get("libelles") or {}
            valeurs = tuple(libelles.get(x, x).replace("_", " ") for x in v.get("valeurs") or [])
            sortie.append(Variable(nom, f.stem, v.get("libelle", nom), v.get("question", ""), valeurs, v.get("source")))
    return sortie


def depuis_proposition(m: dict) -> Variable:
    """Une variable proposée par le modèle (`vocabulaire_manquant` d'une proposition de règles)."""
    libelles = m.get("libelles") or {}
    valeurs = tuple(str(libelles.get(x, x)).replace("_", " ") for x in m.get("valeurs") or [])
    return Variable(m.get("variable", "?"), "proposition", m.get("libelle") or m.get("variable", "?"),
                    m.get("question", ""), valeurs, m.get("source"))


def alerter(proposees: list[dict], existantes: list[Variable], embed, seuil: float = SEUIL_ALERTE,
            n: int = 3) -> list[str]:
    """Pour chaque variable proposée qui n'existe pas encore, les variables existantes les plus proches au-dessus du
    seuil (au plus n), comparées à celles de même nature : une question de souscription à des questions de
    souscription, une question de lecture à des questions de lecture. Rend les lignes à afficher."""
    noms = {v.nom for v in existantes}
    nouvelles = [depuis_proposition(m) for m in proposees if m.get("variable") and m.get("variable") not in noms]
    if not nouvelles or not existantes:
        return []
    vecteurs = embed([v.texte("complet") for v in nouvelles + existantes])
    vn, ve = vecteurs[:len(nouvelles)], [sens.normer(v) for v in vecteurs[len(nouvelles):]]
    lignes = []
    for v, q in zip(nouvelles, vn, strict=True):
        q = sens.normer(q)
        proches = sorted(((sum(x * y for x, y in zip(q, w, strict=True)), e) for e, w in zip(existantes, ve, strict=True)
                          if (e.source == SOUSCRIPTION) == (v.source == SOUSCRIPTION)), key=lambda x: -x[0])
        for score, e in [p for p in proches if p[0] >= seuil][:n]:
            lignes.append(f"  ~ doublon possible : {v.nom} ressemble à {e.nom} ({e.fichier}, {score:.2f}) "
                          f"« {e.question} »")
    return lignes


def paires_de_reference(noms: set[str]) -> set[frozenset[str]]:
    """Les paires des groupes de 7.140 dont les deux variables existent."""
    return {frozenset(p) for g in REFERENCE for p in combinations(g, 2) if set(p) <= noms}


def classer(vs: list[Variable], vecteurs: list[list[float]]) -> list[tuple[float, Variable, Variable]]:
    """Toutes les paires de variables, de la plus proche à la plus lointaine."""
    normes = [sens.normer(v) for v in vecteurs]
    paires = [(sum(x * y for x, y in zip(normes[i], normes[j], strict=True)), vs[i], vs[j])
              for i, j in combinations(range(len(vs)), 2)]
    return sorted(paires, key=lambda p: -p[0])


def mesurer(dossier: Path, embed, variantes=VARIANTES, montrer: int = 30, sans_souscription: bool = False) -> str:
    """Pour chaque variante : le rang de chaque paire de référence, combien tombent dans les N premières, et les
    premières paires du classement, à relire (une paire hors référence peut être un doublon que 7.140 n'a pas vu).
    `sans_souscription` : le périmètre de 7.140, sans les faits de souscription (les options, les packs)."""
    vs = [v for v in variables(dossier) if not (sans_souscription and v.source == SOUSCRIPTION)]
    reference = paires_de_reference({v.nom for v in vs})
    lignes = [f"{len(vs)} variables, {len(vs) * (len(vs) - 1) // 2} paires ; {len(reference)} paires de référence "
              f"(7.140)."]
    for variante in variantes:
        classement = classer(vs, embed([v.texte(variante) for v in vs]))
        rangs = {frozenset((a.nom, b.nom)): i + 1 for i, (_, a, b) in enumerate(classement)}
        lignes.append(f"=== {variante}")
        lignes.append("  trouvées parmi les N premières paires : " + ", ".join(
            f"N={n} : {sum(rangs[p] <= n for p in reference)}/{len(reference)}" for n in RANGS))
        for p in sorted(reference, key=lambda p: rangs[p]):
            a, b = sorted(p)
            lignes.append(f"  rang {rangs[p]:>5}  {a} ~ {b}")
        lignes.append(f"  les {montrer} premières paires (* : dans la référence) :")
        for s, a, b in classement[:montrer]:
            marque = "*" if frozenset((a.nom, b.nom)) in reference else " "
            lignes.append(f"  {marque} {s:.3f}  {a.nom} ({a.fichier}) ~ {b.nom} ({b.fichier})")
    return "\n".join(lignes)
