"""Connexion à la base PostgreSQL avec pgvector (service `base` de docker-compose.yml, voir docs/REFONTE.md).

Les réglages viennent de l'environnement (fichier `.env`, chargé par la ligne de commande et l'API). Les valeurs
par défaut visent la base lancée sur ce PC par `docker compose up -d base` ; depuis le conteneur `app`, mettre
`COUVERTURE_PG_HOTE=base` et `COUVERTURE_PG_PORT=5432`. Le mot de passe n'a pas de valeur par défaut.

`connecter()` ne crée rien : pgvector est activé par la migration 000 (`couverture pg --migrer`, voir migrations.py).
`ouvrir()` donne une connexion brute, sans le type `vector`, pour les migrations d'une base neuve.

Deux utilisateurs (bdd/SCHEMA.md, décision 39) : `parametres()` pour `couverture`, qui écrit (`--migrer`, bases
jetables) ; `parametres_lecteur()` pour `lecteur`, qui ne peut que lire et sert à toute lecture de la vraie base. Si le
mot de passe de `lecteur` manque, `parametres_lecteur()` s'arrête : jamais de repli sur `couverture`. Le mot de passe
n'apparaît pas dans l'affichage des paramètres (`repr`), donc ni dans une sortie ni dans une trace d'erreur.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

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
    mot_de_passe: str = field(repr=False)


def _parametres(env: dict[str, str], utilisateur: str, variable_mot_de_passe: str) -> Parametres:
    """Hôte, port et base communs aux deux utilisateurs ; le mot de passe est celui de `variable_mot_de_passe`."""
    mot_de_passe = env.get(variable_mot_de_passe, "")
    if not mot_de_passe:
        raise ErreurPG(f"{variable_mot_de_passe} manque : le renseigner dans le fichier .env.")
    port = env.get("COUVERTURE_PG_PORT") or "5433"
    if not port.isdigit():
        raise ErreurPG(f"COUVERTURE_PG_PORT doit être un nombre, pas « {port} ».")
    return Parametres(
        hote=env.get("COUVERTURE_PG_HOTE") or "127.0.0.1",
        port=int(port),
        utilisateur=utilisateur,
        base=env.get("COUVERTURE_PG_BASE") or "couverture",
        mot_de_passe=mot_de_passe,
    )


def parametres(env: dict[str, str] | None = None) -> Parametres:
    """Réglages de `couverture`, qui écrit, lus dans `env` (par défaut, l'environnement du processus)."""
    env = os.environ if env is None else env
    return _parametres(env, env.get("COUVERTURE_PG_UTILISATEUR") or "couverture", "COUVERTURE_PG_MOT_DE_PASSE")


def parametres_lecteur(env: dict[str, str] | None = None) -> Parametres:
    """Réglages de `lecteur`, qui ne peut que lire (décision 39). N'a pas besoin du mot de passe de `couverture`. Lève
    ErreurPG si le mot de passe de `lecteur` manque, ou si son nom est celui de l'utilisateur qui écrit : jamais de
    repli sur `couverture`."""
    env = os.environ if env is None else env
    lecteur = env.get("COUVERTURE_PG_LECTEUR") or "lecteur"
    ecrivain = env.get("COUVERTURE_PG_UTILISATEUR") or "couverture"
    if lecteur == ecrivain:
        raise ErreurPG(f"refus : COUVERTURE_PG_LECTEUR vaut « {lecteur} », l'utilisateur qui écrit ; une lecture de la "
                       "vraie base passe par un utilisateur qui ne peut que lire (décision 39).")
    return _parametres(env, lecteur, "COUVERTURE_PG_LECTEUR_MOT_DE_PASSE")


def ouvrir(p: Parametres | None = None, delai: int = 5) -> psycopg.Connection:
    """Connexion brute : sans le type `vector`, utilisable avant que pgvector soit activé (migrations)."""
    p = p or parametres()
    return psycopg.connect(host=p.hote, port=p.port, user=p.utilisateur, dbname=p.base, password=p.mot_de_passe,
                           connect_timeout=delai)


def vecteur_active(cx: psycopg.Connection) -> str | None:
    """Version de pgvector activée dans la base, ou None si l'extension ne l'est pas."""
    ligne = cx.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'").fetchone()
    return ligne[0] if ligne else None


def connecter(p: Parametres | None = None, delai: int = 5) -> psycopg.Connection:
    """Ouvre une connexion et apprend à psycopg le type `vector`. Ne crée rien dans la base : si pgvector n'y est
    pas activé, lève ErreurPG (appliquer les migrations : `couverture pg --migrer`)."""
    cx = ouvrir(p, delai)
    try:
        if vecteur_active(cx) is None:
            raise ErreurPG("pgvector n'est pas activé dans la base : appliquer les migrations "
                           "(« couverture pg --migrer », après accord).")
        register_vector(cx)
    except Exception:
        cx.close()
        raise
    return cx
