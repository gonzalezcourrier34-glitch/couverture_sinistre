"""`couverture pg` : la base PostgreSQL + pgvector (sans appel payant).

  couverture pg             # vérifie la connexion et les versions ; n'écrit rien ; comme `lecteur`
  couverture pg --etat      # migrations appliquées et en attente ; n'écrit rien ; comme `lecteur`
  couverture pg --comparer  # structure de la base comparée à celle de ses migrations ; n'écrit rien dans la base ;
                            # lit comme `lecteur`, crée et efface la base jetable sur le serveur de test séparé
                            # (erreur n° 14 ; docker compose --profile essais up -d base_essais)
  couverture pg --migrer    # applique les migrations en attente (bdd/migrations/) ; écrit dans la base ; comme
                            # `couverture`

Toute lecture de la vraie base passe par `lecteur` (bdd/SCHEMA.md, décision 39), et par les contrôles de
`pg.ouvrir_lecteur` : si son mot de passe manque ou si un contrôle échoue, la commande le dit et s'arrête, sans se
connecter comme `couverture` à sa place.
"""

from __future__ import annotations

import sys
from pathlib import Path

import psycopg

from .. import migrations as mg
from .. import pg, schema_base
from ..contrat.base import Base


def ajouter(sous) -> None:
    """Déclare la commande « pg » et ses options (exclusives)."""
    p = sous.add_parser("pg", help="Base PostgreSQL + pgvector : connexion, état des migrations, migration")
    choix = p.add_mutually_exclusive_group()
    choix.add_argument("--etat", action="store_true", help="Migrations appliquées et en attente (ne modifie rien)")
    choix.add_argument("--comparer", action="store_true",
                       help="Comparer la structure de la base à celle de ses migrations (ne modifie rien dans la "
                            "base ; une base jetable est créée puis effacée sur le serveur de test séparé)")
    choix.add_argument("--migrer", action="store_true", help="Appliquer les migrations en attente")
    p.set_defaults(executer=executer)


def executer(a, base: Base, donnees: Path) -> int:
    """Lance l'action demandée ; rend 1 en cas d'échec ou de problème de migration."""
    try:
        if a.migrer:
            return _migrer(_annoncer(pg.parametres()))
        lecture = _annoncer(pg.parametres_lecteur())
        if a.comparer:
            return _comparer(lecture, _annoncer(pg.parametres_essais(), "Jetable   ", base=False))
        if a.etat:
            return _etat(lecture)
        return _verifier(lecture)
    except (pg.ErreurPG, mg.ErreurMigration) as e:
        print(str(e), file=sys.stderr)
        return 1
    except psycopg.Error as e:
        print(f"Erreur PostgreSQL : {str(e).strip()}", file=sys.stderr)   # sa raison, sans en deviner la cause
        return 1


def _annoncer(p: pg.Parametres, titre: str = "Base      ", base: bool = True) -> pg.Parametres:
    """Affiche l'utilisateur réellement employé (jamais le mot de passe) et rend `p`. Pour la base jetable, le nom de
    la vraie base n'est pas affiché : elle a son propre nom, tiré au hasard."""
    cible = f"/{p.base}" if base else f" (base {schema_base.PREFIXE_JETABLE}…, créée puis effacée)"
    print(f"{titre} : {p.utilisateur}@{p.hote}:{p.port}{cible}", flush=True)
    return p


def _verifier(p: pg.Parametres) -> int:
    with pg.connecter_lecteur(p) as cx:
        version = cx.execute("SHOW server_version").fetchone()[0]
        vecteur = pg.vecteur_active(cx)
    print(f"PostgreSQL : {version}")
    print(f"pgvector   : {vecteur}")
    print("Connexion OK")
    return 0


def _etat(p: pg.Parametres) -> int:
    fichiers = mg.lister()
    with pg.ouvrir_lecteur(p) as cx:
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


def _comparer(lecture: pg.Parametres, ecriture: pg.Parametres) -> int:
    print("Lecture seule de la base ; base jetable créée puis effacée sur le serveur de test…", flush=True)
    c = schema_base.comparer(lecture, ecriture)
    faites = [f"{a.numero:03d}" for a in c.appliquees]
    print(f"Migrations appliquées : {', '.join(faites) if faites else 'aucune'}")
    for probleme in c.problemes:
        print(f"! {probleme}")
    for regle in c.regles:
        print(f"! {regle}")
    if c.regles:
        print(f"{len(c.regles)} règle(s) générale(s) de SCHEMA.md violée(s) par la base : non conforme.")
    if c.problemes:
        print("Rien n'a été comparé : le dossier des migrations et la table de suivi ne concordent pas.")
        return 1
    print("Objets comparés : " + ", ".join(f"{n} {sorte}(s)" for sorte, n in c.nombres.items()))
    for ecart in c.ecarts:
        print(f"! {ecart}")
    if c.ecarts:
        print(f"{len(c.ecarts)} écart(s) entre la base et ses migrations.")
    if c.ecarts or c.regles:
        return 1
    print("Conforme : la structure de la base est exactement celle de ses migrations.")
    if c.en_attente:
        print(f"En attente : {', '.join(f.chemin.name for f in c.en_attente)} ; SCHEMA.md décrit la base après "
              "celles-ci (relancer --comparer après --migrer).")
    else:
        print("Aucune migration en attente : la base correspond donc aussi à SCHEMA.md (vérifié par "
              "tests/test_bdd_schema.py).")
    return 0


def _migrer(p: pg.Parametres) -> int:
    with pg.ouvrir(p) as cx:
        faites = mg.migrer(cx, rapporter=lambda texte: print(f"  {texte}", flush=True))
    print(f"{len(faites)} migration(s) appliquée(s)." if faites else "Aucune migration en attente.")
    return 0
