"""Ligne de commande : une commande par module.

  couverture pg       [--etat | --comparer | --migrer]   # base PostgreSQL + pgvector : connexion, migrations (bdd/SCHEMA.md)
  couverture noms     FICHIER…                     # vrais noms d'assureurs laissés dans des fichiers, sans les afficher
  couverture scelle   --empreintes|--verifier DOSSIER --manifeste FICHIER   # jeu de test scellé (lancé par Stéphane)
  couverture tableau  [--tests] [--sans-base]      # le tableau de bord (docs/TABLEAU_DE_BORD.md)
  couverture versions [--manifeste]                # règles de lecture versionnées
"""

from __future__ import annotations

import argparse
from pathlib import Path

from ..config import charger_env
from . import noms, pg, scelle, tableau, versions

COMMANDES = (pg, noms, scelle, tableau, versions)


def main(argv: list[str] | None = None) -> int:
    """Lit la ligne de commande, charge `.env` et lance la commande demandée ; rend son code de sortie."""
    p = argparse.ArgumentParser(prog="couverture", description="Le sinistre est-il couvert par les conditions générales ?")
    p.add_argument("--donnees", default="data", help="Dossier des données (défaut : data)")
    sous = p.add_subparsers(dest="commande", required=True)
    for commande in COMMANDES:
        commande.ajouter(sous)
    a = p.parse_args(argv)
    charger_env(".env")  # mots de passe des bases : fichier .env à la racine du projet
    return a.executer(a, Path(a.donnees))


def principal() -> int:
    """Point d'entrée de la commande `couverture`."""
    return main()


if __name__ == "__main__":
    raise SystemExit(principal())
