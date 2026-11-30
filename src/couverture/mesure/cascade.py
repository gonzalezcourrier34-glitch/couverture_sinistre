"""La cascade (DEMARCHE 7.262) : un modèle rapide d'abord, le grand modèle seulement quand il le faut.

Mistral Medium juge en 15 à 30 s, mais se trompe sur les contrats chargés en définitions (7.198) ; Mistral Large
juge juste en deux à trois minutes (7.200). La cascade garde la réponse du modèle rapide quand elle est ferme et que la
chaîne de règles, qui ne partage rien avec lui, dit la même chose ; sinon, elle prend celle du grand modèle.

La règle d'acceptation est écrite avant toute mesure (`accepter`), et la cascade se calcule sans appel au modèle, à
partir de deux bilans de `couverture juger` sur le même jeu : celui du modèle rapide (qui garde la décision des règles,
`decision_regles`) et celui du grand modèle. Deux temps sont donnés : lancés ensemble (on attend le grand modèle
seulement quand on refuse le rapide), ou l'un après l'autre (le grand modèle n'est appelé qu'après le refus, et coûte
moins).
"""

from __future__ import annotations

import json
import statistics
from dataclasses import dataclass, field
from pathlib import Path

from .evaluation import en_pourcents

FERMES = ("COUVERT", "NON_COUVERT")

# Les tarifs de Mistral, en dollars par million de tokens (envoyés, repris du cache, reçus), ceux de l'API (`api.service`).
TARIFS = {"mistral-large": (1.36, 0.14, 4.18), "mistral-medium": (1.50, 0.15, 7.50), "mistral-small": (0.15, 0.015, 0.60)}


def accepter(ligne: dict) -> bool:
    """La règle de 7.262, fixée avant de mesurer : la réponse du modèle rapide est gardée si elle est ferme (« couvert »
    ou « non couvert ») et que les règles répondent la même chose. Un « à préciser », un désaccord ou l'absence des
    règles renvoient au grand modèle."""
    return ligne.get("obtenu") in FERMES and ligne.get("decision_regles") == ligne.get("obtenu")


def cout(ligne: dict, modele: str) -> float:
    """Le prix d'une analyse, en dollars, d'après ses tokens."""
    prix = next((t for nom, t in TARIFS.items() if modele.startswith(nom)), TARIFS["mistral-large"])
    cache = ligne.get("cache") or 0
    envoyes = ligne.get("envoyes") or 0
    return ((envoyes - cache) * prix[0] + cache * prix[1] + (ligne.get("recus") or 0) * prix[2]) / 1e6


@dataclass
class Choix:
    """Ce que la cascade répond pour un cas, et ce que cela a coûté en temps et en dollars."""

    id: str
    attendu: str
    obtenu: str
    juste: bool
    rapide_garde: bool
    secondes_ensemble: float
    secondes_a_la_suite: float
    dollars_ensemble: float
    dollars_a_la_suite: float


@dataclass
class Cascade:
    choix: list[Choix] = field(default_factory=list)
    absents: list[str] = field(default_factory=list)   # cas présents dans un seul des deux bilans

    def resume(self) -> list[str]:
        n = len(self.choix)
        if not n:
            return ["Aucun cas commun aux deux bilans."]
        justes = sum(c.juste for c in self.choix)
        a_tort = [c.id for c in self.choix if c.obtenu == "COUVERT" and not c.juste]
        refus = [c.id for c in self.choix if c.obtenu == "NON_COUVERT" and not c.juste]
        gardes = [c for c in self.choix if c.rapide_garde]
        med = statistics.median
        lignes = [
            f"{justes}/{n} réponses justes ou admises ({en_pourcents(justes, n)}). Couverts à tort : {len(a_tort)} "
            f"{a_tort or ''} ; refus à tort : {len(refus)} {refus or ''}",
            f"Réponse du modèle rapide gardée : {len(gardes)}/{n} ; parmi elles, justes : {sum(c.juste for c in gardes)}",
            f"Temps médian par cas : {med(c.secondes_ensemble for c in self.choix):.0f} s lancés ensemble, "
            f"{med(c.secondes_a_la_suite for c in self.choix):.0f} s l'un après l'autre ; sous la minute : "
            f"{sum(c.secondes_ensemble <= 60 for c in self.choix)}/{n} (ensemble)",
            f"Coût : {sum(c.dollars_ensemble for c in self.choix):.2f} $ lancés ensemble, "
            f"{sum(c.dollars_a_la_suite for c in self.choix):.2f} $ l'un après l'autre",
        ]
        if self.absents:
            lignes.append(f"Cas absents d'un des deux bilans, laissés de côté : {', '.join(self.absents)}")
        return lignes


def combiner(rapide: dict, lent: dict) -> Cascade:
    """La cascade d'après deux bilans de `couverture juger` (le contenu des fichiers JSON)."""
    lents = {l["id"]: l for l in lent.get("cas", [])}
    rapides = {l["id"]: l for l in rapide.get("cas", [])}
    cascade = Cascade(absents=sorted(set(lents) ^ set(rapides)))
    for id_, r in rapides.items():
        if id_ not in lents:
            continue
        l = lents[id_]
        garde = accepter(r)
        choisi = r if garde else l
        d_r, d_l = cout(r, rapide.get("modele", "")), cout(l, lent.get("modele", ""))
        t_r, t_l = r.get("secondes") or 0, l.get("secondes") or 0
        cascade.choix.append(Choix(
            id_, r.get("attendu"), choisi["obtenu"], bool(choisi["juste"]), garde,
            secondes_ensemble=t_r if garde else max(t_r, t_l), secondes_a_la_suite=t_r if garde else t_r + t_l,
            dollars_ensemble=d_r + d_l, dollars_a_la_suite=d_r if garde else d_r + d_l))
    return cascade


def lire(chemin: str | Path) -> dict:
    return json.loads(Path(chemin).read_text(encoding="utf-8"))
