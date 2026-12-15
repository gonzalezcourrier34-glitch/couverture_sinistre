"""Relevé S4 : ce qui vaut pour tout le serveur de la vraie base, lu comme `lecteur`, en lecture seule.

Ce qu'il relève (catalogues communs à tout le serveur, une section par catalogue) :
- les rôles et leurs attributs (`pg_roles` : superutilisateur, héritage, création de rôles et de bases, connexion,
  réplication, contournement des règles de sécurité des lignes, limite de connexions, date d'expiration) ;
- les appartenances entre rôles (`pg_auth_members`) ;
- les réglages de rôle et de base (`pg_db_role_setting`) ;
- les droits sur les paramètres (`pg_parameter_acl`) ;
- les espaces de stockage et leurs droits (`pg_tablespace`) ;
- les bases, leurs droits, si l'on peut s'y connecter, leur limite de connexions (`pg_database`) ;
- les réglages du serveur qui ne sont pas à leur valeur par défaut (`pg_settings` : fichier de configuration,
  `ALTER SYSTEM`, ligne de commande).

Il ne lit ni mot de passe ni empreinte de mot de passe (`pg_roles` les masque), ni aucune donnée des tables.

Il se connecte comme `lecteur` (`pg.ouvrir_lecteur(pg.parametres_lecteur())`, bdd/SCHEMA.md, décision 39), après les
sept contrôles de la connexion de lecture ; jamais comme `couverture`. Si le mot de passe de `lecteur` manque, ou si
un contrôle refuse, il s'arrête sans rien écrire. Le mot de passe n'est jamais affiché.

Il n'écrit que dans un fichier nouveau : si le fichier de sortie existe déjà, il refuse, avant toute connexion, pour
qu'aucune référence ne soit jamais écrasée.

Usage, depuis la racine du dépôt :
    uv run python outils/releve_serveur.py perso/releves/<nom>.txt
puis comparer le fichier écrit à la référence (perso/releves/LISEZ-MOI.md donne la référence actuelle), par exemple :
    git diff --no-index perso/releves/s4p_1.txt perso/releves/<nom>.txt
"""

import sys
from pathlib import Path

from couverture import pg
from couverture.config import charger_env

RACINE = Path(__file__).resolve().parents[1]

REQUETES = {
    "rôles": "SELECT rolname, rolsuper, rolinherit, rolcreaterole, rolcreatedb, rolcanlogin, rolreplication, "
             "rolbypassrls, rolconnlimit, rolvaliduntil FROM pg_roles ORDER BY 1",
    "appartenances": "SELECT roleid::regrole::text, member::regrole::text FROM pg_auth_members ORDER BY 1, 2",
    "réglages de rôle et de base": "SELECT setdatabase, setrole::regrole::text, setconfig FROM pg_db_role_setting "
                                   "ORDER BY 1, 2",
    "droits sur les paramètres": "SELECT parname, paracl::text FROM pg_parameter_acl ORDER BY 1",
    "espaces de stockage": "SELECT spcname, spcacl::text, spcoptions FROM pg_tablespace ORDER BY 1",
    "bases": "SELECT datname, datacl::text, datallowconn, datconnlimit FROM pg_database ORDER BY 1",
    "réglages du serveur modifiés (ALTER SYSTEM, fichier)": "SELECT name, setting, source FROM pg_settings "
        "WHERE source NOT IN ('default', 'client', 'session', 'override', 'environment variable') ORDER BY 1",
}


class SortieExistante(Exception):
    """Le fichier de sortie existe déjà : un relevé n'écrase jamais un autre relevé (une référence, par exemple)."""


def _refus_si_existe(sortie: Path) -> None:
    raise SortieExistante(f"{sortie} existe déjà : un relevé n'écrase jamais un fichier existant (une référence S4, "
                          "par exemple) ; donner un nom nouveau.")


def relever(sortie: Path) -> None:
    """Lit le serveur comme `lecteur`, puis écrit le relevé dans `sortie`, un fichier nouveau : s'il existe déjà, rien
    n'est lu ni écrit. Rien n'est écrit non plus si la lecture échoue."""
    if sortie.exists():
        _refus_si_existe(sortie)   # avant toute connexion
    with pg.ouvrir_lecteur(pg.parametres_lecteur()) as cx:
        sections = {titre: cx.execute(sql).fetchall() for titre, sql in REQUETES.items()}
    try:
        f = open(sortie, "x", encoding="utf-8")   # « x » : jamais d'écrasement, même si le fichier vient d'apparaître
    except FileExistsError:
        _refus_si_existe(sortie)
    with f:
        for titre, lignes in sections.items():
            f.write(f"## {titre}\n")
            for ligne in lignes:
                f.write(repr(ligne) + "\n")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage : uv run python outils/releve_serveur.py <fichier de sortie>")
    charger_env(RACINE / ".env")   # le .env de la racine du dépôt, d'où que l'on lance (vérification n° 9, annexe 1)
    try:
        relever(Path(sys.argv[1]))
    except SortieExistante as e:
        sys.exit(f"Refus : {e}")
    print("relevé écrit :", sys.argv[1])
