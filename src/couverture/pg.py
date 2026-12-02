"""Connexion à la base PostgreSQL avec pgvector (service `base` de docker-compose.yml, voir docs/REFONTE.md).

Les réglages viennent de l'environnement (fichier `.env`, chargé par la ligne de commande et l'API). Les valeurs
par défaut visent la base lancée sur ce PC par `docker compose up -d base` ; depuis le conteneur `app`, mettre
`COUVERTURE_PG_HOTE=base` et `COUVERTURE_PG_PORT=5432`. Le mot de passe n'a pas de valeur par défaut.

`initialiser()` active pgvector, une fois par base ; `connecter()` ne crée rien. Aucune table n'est créée ici.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

import psycopg
from pgvector.psycopg import register_vector


class ErreurPG(RuntimeError):
    """Réglage manquant ou incorrect pour la base PostgreSQL."""


@dataclass(frozen=True)
class Parametres:
    hote: str
    port: int
    utilisateur: str
    base: str
    mot_de_passe: str


def parametres(env: dict[str, str] | None = None) -> Parametres:
    """Lit les réglages de connexion dans `env` (par défaut, l'environnement du processus)."""
    env = os.environ if env is None else env
    mot_de_passe = env.get("COUVERTURE_PG_MOT_DE_PASSE", "")
    if not mot_de_passe:
        raise ErreurPG("COUVERTURE_PG_MOT_DE_PASSE manque : le renseigner dans le fichier .env.")
    port = env.get("COUVERTURE_PG_PORT") or "5433"
    if not port.isdigit():
        raise ErreurPG(f"COUVERTURE_PG_PORT doit être un nombre, pas « {port} ».")
    return Parametres(
        hote=env.get("COUVERTURE_PG_HOTE") or "127.0.0.1",
        port=int(port),
        utilisateur=env.get("COUVERTURE_PG_UTILISATEUR") or "couverture",
        base=env.get("COUVERTURE_PG_BASE") or "couverture",
        mot_de_passe=mot_de_passe,
    )


def _ouvrir(p: Parametres, delai: int) -> psycopg.Connection:
    return psycopg.connect(host=p.hote, port=p.port, user=p.utilisateur, dbname=p.base, password=p.mot_de_passe,
                           connect_timeout=delai)


def vecteur_active(cx: psycopg.Connection) -> str | None:
    """Version de pgvector activée dans la base, ou None si l'extension ne l'est pas."""
    ligne = cx.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'").fetchone()
    return ligne[0] if ligne else None


def initialiser(p: Parametres | None = None, delai: int = 5) -> str:
    """Active pgvector dans la base ; à appeler une fois, à la mise en place d'une base. Rend la version activée.

    Sans effet si l'extension existe déjà. Utile surtout chez un hébergeur, qui n'exécute pas docker/base/init.sql.
    """
    p = p or parametres()
    with _ouvrir(p, delai) as cx:
        cx.execute("CREATE EXTENSION IF NOT EXISTS vector")
        cx.commit()
        return vecteur_active(cx)


def connecter(p: Parametres | None = None, delai: int = 5) -> psycopg.Connection:
    """Ouvre une connexion et apprend à psycopg le type `vector`. Ne crée rien dans la base : si pgvector n'y est
    pas activé, lève ErreurPG (lancer `couverture pg --initialiser`)."""
    p = p or parametres()
    cx = _ouvrir(p, delai)
    try:
        if vecteur_active(cx) is None:
            raise ErreurPG("pgvector n'est pas activé dans la base : lancer « couverture pg --initialiser ».")
        register_vector(cx)
    except Exception:
        cx.close()
        raise
    return cx
