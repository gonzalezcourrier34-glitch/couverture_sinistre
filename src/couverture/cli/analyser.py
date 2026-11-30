"""`couverture analyser` : un sinistre, sur un contrat ; ou des cas d'un jeu déjà vu, pour voir les faits lus et la
réponse des règles seules (le diagnostic de 7.265) :

  couverture analyser --contrat assureur-a-habitation-2025 --jeu sept --cas t-a04 --cas t-a10
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

from ..analyse.journal import Journal
from ..contrat.base import Base
from .affichage import afficher, afficher_court
from .commun import chaine


def ajouter(sous) -> None:
    """Déclare la commande « analyser » et ses options."""
    p = sous.add_parser("analyser", help="Analyser un sinistre sur un contrat")
    p.add_argument("--contrat", required=True)
    p.add_argument("sinistre", nargs="?", help="La déclaration (sans --jeu)")
    p.add_argument("--jeu", help="Un jeu de cas déjà vu : analyse ses cas (--cas) au lieu d'une déclaration")
    p.add_argument("--cas", action="append", default=[], help="Avec --jeu : l'identifiant d'un cas ; répétable")
    p.add_argument("--json", action="store_true", help="Sortie JSON complète (traçabilité)")
    p.add_argument("--detail", action="store_true", help="Toutes les conditions et l'arbre de preuve complet")
    p.set_defaults(executer=executer)


def executer(a, base: Base, donnees: Path) -> int:
    """Analyse la déclaration, note l'analyse au journal et affiche la réponse (courte, détaillée ou en JSON). Avec
    `--jeu`, analyse les cas demandés, sans les noter au journal, avec la réponse attendue en tête."""
    if a.jeu:
        return _cas_du_jeu(a, base, donnees)
    if not a.sinistre:
        sys.exit("Donnez une déclaration, ou un jeu (--jeu) et ses cas (--cas).")
    debut = time.perf_counter()
    r = chaine(base, a.contrat).analyser(a.sinistre)
    Journal(base.chemin).noter(r, duree_ms=int((time.perf_counter() - debut) * 1000))
    print(r.model_dump_json(indent=2) if a.json else afficher(r) if a.detail else afficher_court(r))
    return 0


def _cas_du_jeu(a, base: Base, donnees: Path) -> int:
    """Les cas demandés d'un jeu déjà vu, un par un : l'attendu, puis l'analyse détaillée des règles. Un jeu jamais vu
    est refusé : le regarder le ferait passer dans les jeux vus."""
    from ..mesure.evaluation import JEUX_JAMAIS_VUS, charger_cas, fichiers_jeu

    if a.jeu in JEUX_JAMAIS_VUS:
        sys.exit(f"Le jeu « {a.jeu} » n'a jamais été regardé : il ne s'analyse pas cas par cas.")
    tous = {c["id"]: c for c in charger_cas(*fichiers_jeu(donnees, a.contrat, a.jeu))}
    inconnus = [i for i in a.cas if i not in tous]
    if inconnus or not a.cas:
        sys.exit(f"Cas inconnus dans « {a.jeu} » : {', '.join(inconnus)}" if inconnus else "Nommez les cas (--cas).")
    moteur = chaine(base, a.contrat)
    for i in a.cas:
        c = tous[i]
        r = moteur.analyser(c["sinistre"])
        print(f"=== {i} (attendu {c.get('attendu')}) — {c['sinistre']}")
        print(r.model_dump_json(indent=2) if a.json else afficher(r))
        print()
    return 0
