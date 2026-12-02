"""`couverture pg` : vérifie la connexion à la base PostgreSQL + pgvector (sans appel payant).

  couverture pg                  # vérifie seulement, n'écrit rien dans la base
  couverture pg --initialiser    # active pgvector (une fois, à la mise en place d'une base), puis vérifie
"""

from __future__ import annotations

import sys
from pathlib import Path

import psycopg

from .. import pg
from ..contrat.base import Base


def ajouter(sous) -> None:
    """Déclare la commande « pg » et son option."""
    p = sous.add_parser("pg", help="Base PostgreSQL + pgvector : test de connexion et versions")
    p.add_argument("--initialiser", action="store_true", help="Activer pgvector dans la base (une fois)")
    p.set_defaults(executer=executer)


def executer(a, base: Base, donnees: Path) -> int:
    """Affiche l'adresse (sans le mot de passe), la version de PostgreSQL et celle de pgvector ; 1 en cas d'échec."""
    try:
        p = pg.parametres()
    except pg.ErreurPG as e:
        print(f"Réglage manquant : {e}", file=sys.stderr)
        return 1
    print(f"Base       : {p.utilisateur}@{p.hote}:{p.port}/{p.base}", flush=True)
    try:
        if a.initialiser:
            print(f"Initialisé : pgvector {pg.initialiser(p)}", flush=True)
        with pg.connecter(p) as cx:
            version = cx.execute("SHOW server_version").fetchone()[0]
            vecteur = pg.vecteur_active(cx)
    except pg.ErreurPG as e:
        print(str(e), file=sys.stderr)
        return 1
    except psycopg.Error as e:
        print(f"Connexion impossible : {str(e).strip()}", file=sys.stderr)
        print("La base tourne-t-elle ? (docker compose up -d base)", file=sys.stderr)
        return 1
    print(f"PostgreSQL : {version}")
    print(f"pgvector   : {vecteur}")
    print("Connexion OK")
    return 0
