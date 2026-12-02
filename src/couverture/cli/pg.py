"""`couverture pg` : la base PostgreSQL + pgvector (sans appel payant).

  couverture pg             # vérifie la connexion et les versions ; n'écrit rien
  couverture pg --etat      # migrations appliquées et en attente ; n'écrit rien
  couverture pg --migrer    # applique les migrations en attente (bdd/migrations/) ; écrit dans la base
"""

from __future__ import annotations

import sys
from pathlib import Path

import psycopg

from .. import migrations as mg
from .. import pg
from ..contrat.base import Base


def ajouter(sous) -> None:
    """Déclare la commande « pg » et ses options (exclusives)."""
    p = sous.add_parser("pg", help="Base PostgreSQL + pgvector : connexion, état des migrations, migration")
    choix = p.add_mutually_exclusive_group()
    choix.add_argument("--etat", action="store_true", help="Migrations appliquées et en attente (ne modifie rien)")
    choix.add_argument("--migrer", action="store_true", help="Appliquer les migrations en attente")
    p.set_defaults(executer=executer)


def executer(a, base: Base, donnees: Path) -> int:
    """Lance l'action demandée ; rend 1 en cas d'échec ou de problème de migration."""
    try:
        p = pg.parametres()
        print(f"Base       : {p.utilisateur}@{p.hote}:{p.port}/{p.base}", flush=True)
        if a.etat:
            return _etat(p)
        if a.migrer:
            return _migrer(p)
        return _verifier(p)
    except (pg.ErreurPG, mg.ErreurMigration) as e:
        print(str(e), file=sys.stderr)
        return 1
    except psycopg.Error as e:
        print(f"Erreur PostgreSQL : {str(e).strip()}", file=sys.stderr)
        print("La base tourne-t-elle ? (docker compose up -d base)", file=sys.stderr)
        return 1


def _verifier(p: pg.Parametres) -> int:
    with pg.connecter(p) as cx:
        version = cx.execute("SHOW server_version").fetchone()[0]
        vecteur = pg.vecteur_active(cx)
    print(f"PostgreSQL : {version}")
    print(f"pgvector   : {vecteur}")
    print("Connexion OK")
    return 0


def _etat(p: pg.Parametres) -> int:
    fichiers = mg.lister()
    with pg.ouvrir(p) as cx:
        e = mg.comparer(fichiers, mg.lire_appliquees(cx))
    if not e.suivi_present:
        print(f"Table de suivi absente ({mg.TABLE_SUIVI}) : aucune migration appliquée.")
    print(f"Appliquées : {len(e.appliquees)}")
    for m in e.appliquees:
        date = m.appliquee_le.strftime("%Y-%m-%d %H:%M") if m.appliquee_le else "?"
        print(f"  {m.numero:03d}_{m.nom}  ({date})")
    print(f"En attente : {len(e.en_attente)}")
    for f in e.en_attente:
        print(f"  {f.chemin.name}")
    for probleme in e.problemes:
        print(f"! {probleme}")
    return 1 if e.problemes else 0


def _migrer(p: pg.Parametres) -> int:
    with pg.ouvrir(p) as cx:
        faites = mg.migrer(cx, rapporter=lambda texte: print(f"  {texte}", flush=True))
    print(f"{len(faites)} migration(s) appliquée(s)." if faites else "Aucune migration en attente.")
    return 0
