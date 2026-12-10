"""`couverture tableau` : le tableau de bord du projet (docs/TABLEAU_DE_BORD.md). Aucun appel payant.

  couverture tableau            # garde-fous, mesures, coûts, erreurs ; reprend le dernier relevé des tests
  couverture tableau --tests    # relance d'abord toute la suite avec la couverture (plusieurs minutes)
  couverture tableau --sans-base  # sans comparer la base PostgreSQL à ses migrations
"""

from __future__ import annotations

from pathlib import Path

from .. import tableau
from ..contrat.base import Base


def ajouter(sous) -> None:
    """Déclare la commande « tableau » et ses options."""
    p = sous.add_parser("tableau", help="Tableau de bord : tests, couverture, garde-fous, mesures, coût, erreurs")
    p.add_argument("--tests", action="store_true",
                   help="Relancer toute la suite avec la couverture avant d'écrire le tableau (plusieurs minutes)")
    p.add_argument("--sans-base", action="store_true", help="Ne pas comparer la base PostgreSQL à ses migrations")
    p.set_defaults(executer=executer)


def executer(a, base: Base, donnees: Path) -> int:
    """Écrit docs/TABLEAU_DE_BORD.md et l'affiche ; rend 1 si un garde-fou signale un problème."""
    if a.tests:
        print("Toute la suite, avec la couverture…", flush=True)
        tableau.relever_tests()
    texte = tableau.ecrire(Path(base.chemin), avec_base=not a.sans_base)
    print(texte)
    print(f"Écrit : {tableau.TABLEAU}")
    return 1 if "| problème |" in texte else 0
