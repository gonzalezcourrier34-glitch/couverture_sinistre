"""Effet de la migration 012 sur la vraie base, lu comme `lecteur`, en lecture seule.

Ce qu'il relève :
- pour chacune des cinq fonctions dont la 012 retire l'exécution à `lecteur` (`lo_create`, `lo_creat`,
  `lo_from_bytea`, les deux formes de `pg_logical_emit_message`), si `lecteur` peut encore l'exécuter
  (`has_function_privilege`) : « True » avant la 012, « False » après ;
- le nombre de grands objets de la base (`pg_largeobject_metadata`), qui doit rester 0.

Il ne lit ni mot de passe ni aucune donnée des tables, et n'écrit rien : il affiche seulement.

Il se connecte comme `lecteur` (`pg.ouvrir_lecteur(pg.parametres_lecteur())`, bdd/SCHEMA.md, décision 39), après les
sept contrôles de la connexion de lecture ; jamais comme `couverture`. Si le mot de passe de `lecteur` manque, ou si
un contrôle refuse, il s'arrête. Le mot de passe n'est jamais affiché.

Usage, depuis la racine du dépôt :
    uv run python outils/effet_012.py
"""

from pathlib import Path

from couverture import pg
from couverture.config import charger_env

RACINE = Path(__file__).resolve().parents[1]

FONCTIONS = (
    "pg_catalog.lo_create(oid)",
    "pg_catalog.lo_creat(integer)",
    "pg_catalog.lo_from_bytea(oid, bytea)",
    "pg_catalog.pg_logical_emit_message(boolean, text, text, boolean)",
    "pg_catalog.pg_logical_emit_message(boolean, text, bytea, boolean)",
)


def relever() -> tuple[dict[str, bool], int]:
    """Lit, comme `lecteur`, son droit d'exécuter chaque fonction de FONCTIONS et le nombre de grands objets."""
    with pg.ouvrir_lecteur(pg.parametres_lecteur()) as cx:
        droits = {f: cx.execute("SELECT has_function_privilege(current_user, %s, 'EXECUTE')", (f,)).fetchone()[0]
                  for f in FONCTIONS}
        grands_objets = cx.execute("SELECT count(*) FROM pg_largeobject_metadata").fetchone()[0]
    return droits, grands_objets


if __name__ == "__main__":
    charger_env(RACINE / ".env")   # le .env de la racine du dépôt, d'où que l'on lance (comme releve_serveur.py)
    droits, grands_objets = relever()
    for fonction, permis in droits.items():
        print(fonction, "->", permis)
    print("grands objets :", grands_objets)
