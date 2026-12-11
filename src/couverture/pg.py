"""Connexion à la base PostgreSQL avec pgvector (service `base` de docker-compose.yml, voir docs/REFONTE.md).

Les réglages viennent de l'environnement (fichier `.env`, chargé par la ligne de commande et l'API). Les valeurs
par défaut visent la base lancée sur ce PC par `docker compose up -d base` ; depuis le conteneur `app`, mettre
`COUVERTURE_PG_HOTE=base` et `COUVERTURE_PG_PORT=5432`. Le mot de passe n'a pas de valeur par défaut.

`connecter(p)` ne crée rien : pgvector est activé par la migration 000 (`couverture pg --migrer`, voir migrations.py).
`ouvrir(p)` donne une connexion brute, sans le type `vector`, pour les migrations d'une base neuve. Les paramètres sont
toujours donnés : aucune fonction ne choisit d'elle-même l'utilisateur (vérification n° 5, constat B).

Deux utilisateurs (bdd/SCHEMA.md, décision 39) : `parametres()` pour `couverture`, qui écrit (`--migrer`, bases
jetables) ; `parametres_lecteur()` pour `lecteur`, qui ne peut que lire et sert à toute lecture de la vraie base. Le
nom `lecteur` est fixé : aucun réglage ne le change. Si son mot de passe manque, `parametres_lecteur()` s'arrête :
jamais de repli sur `couverture`. Le mot de passe n'apparaît pas dans l'affichage des paramètres (`repr`), donc ni dans
une sortie ni dans une trace d'erreur.

Toute lecture de la vraie base s'ouvre par `ouvrir_lecteur(p)` (ou `connecter_lecteur(p)`), qui demande à la base, avant
toute autre commande, que la session soit en lecture seule dès l'ouverture, que l'utilisateur ne soit pas
superutilisateur, qu'il n'ait aucun droit d'écriture sur les tables et vues de `public` et qu'il ne soit membre d'aucun
rôle ; sinon elle ferme la connexion et lève ErreurPG en nommant le contrôle (vérification n° 5, constat A).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

import psycopg
from pgvector.psycopg import register_vector


LECTEUR = "lecteur"   # l'utilisateur qui ne peut que lire (décision 39) : fixé, aucun réglage ne le change
VARIABLES_MOT_DE_PASSE = {LECTEUR: "COUVERTURE_PG_LECTEUR_MOT_DE_PASSE"}   # sinon : COUVERTURE_PG_MOT_DE_PASSE


class ErreurPG(RuntimeError):
    """Réglage manquant ou incorrect pour la base PostgreSQL."""


class AuthentificationRefusee(ErreurPG):
    """Le serveur a refusé l'authentification : mot de passe faux, ou droit de connexion absent."""

    def __init__(self, utilisateur: str):
        self.utilisateur = utilisateur
        variable = VARIABLES_MOT_DE_PASSE.get(utilisateur, "COUVERTURE_PG_MOT_DE_PASSE")
        super().__init__(f"authentification refusée pour `{utilisateur}` : mot de passe faux, ou droit de connexion "
                         f"absent ({variable})")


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
    """Réglages de `lecteur`, qui ne peut que lire (décision 39). Son nom est fixé ; n'a pas besoin du mot de passe de
    `couverture`. Lève ErreurPG si le mot de passe de `lecteur` manque : jamais de repli sur `couverture`."""
    env = os.environ if env is None else env
    return _parametres(env, LECTEUR, VARIABLES_MOT_DE_PASSE[LECTEUR])


def _authentification_refusee(e: psycopg.OperationalError) -> bool:
    """Le serveur a-t-il refusé l'authentification ? libpq ne donne pas de SQLSTATE pour un échec de connexion : on
    lit le message du serveur (28P01 mot de passe faux ; 28000 droit de connexion absent)."""
    texte = str(e)
    return "password authentication failed for user" in texte or "is not permitted to log in" in texte


def ouvrir(p: Parametres, delai: int = 5) -> psycopg.Connection:
    """Connexion brute : sans le type `vector`, utilisable avant que pgvector soit activé (migrations). Un refus
    d'authentification devient AuthentificationRefusee (sa vraie raison, au lieu de « la base tourne-t-elle ? »),
    levée hors du bloc `except` : l'erreur de psycopg, qui porte le mot de passe (`pgconn`), ne lui est pas attachée
    (ni `__cause__` ni `__context__` ; vérification n° 6, trou 3)."""
    try:
        return psycopg.connect(host=p.hote, port=p.port, user=p.utilisateur, dbname=p.base, password=p.mot_de_passe,
                               connect_timeout=delai)
    except psycopg.OperationalError as e:
        if not _authentification_refusee(e):
            raise
    raise AuthentificationRefusee(p.utilisateur)


# Les quatre contrôles de `ouvrir_lecteur`, dans l'ordre : (requête, réponse attendue, refus si la réponse diffère).
# Contrôle 3 (vérification n° 6) : dans tous les schémas, sauf ceux du système (`pg_catalog`, `information_schema` :
# PostgreSQL y donne à tous `UPDATE` sur `pg_settings`, qui ne fait qu'un `SET` ; limite connue : un droit sur une
# table du catalogue, donné exprès par un superutilisateur, n'est pas vu) ; un droit sur une seule colonne compte ;
# une séquence compte pour USAGE ou UPDATE (`nextval`, `setval`), pas pour SELECT (`currval`, lecture). Les objets
# temporaires sont exclus : ceux d'une autre session sont inaccessibles, et la connexion contrôlée n'en a encore aucun.
_DROITS_D_ECRITURE = """
    SELECT coalesce(string_agg(format('%s.%s', n.nspname, c.relname), ', ' ORDER BY n.nspname, c.relname), '')
    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE c.relpersistence <> 't' AND n.nspname NOT IN ('pg_catalog', 'information_schema') AND (
          (c.relkind IN ('r', 'p', 'v', 'm', 'f')
           AND (has_table_privilege(c.oid, 'DELETE, TRUNCATE') OR has_any_column_privilege(c.oid, 'INSERT, UPDATE')))
       OR (c.relkind = 'S' AND has_sequence_privilege(c.oid, 'USAGE, UPDATE')))"""
_ROLES_PARENTS = """
    SELECT coalesce(string_agg(r.rolname, ', ' ORDER BY r.rolname), '')
    FROM pg_auth_members m JOIN pg_roles r ON r.oid = m.roleid
    WHERE m.member = (SELECT oid FROM pg_roles WHERE rolname = session_user)"""
CONTROLES_LECTEUR = (
    ("SHOW default_transaction_read_only", "on",
     "la session n'est pas en lecture seule dès l'ouverture (default_transaction_read_only = {})"),
    ("SELECT rolsuper::text FROM pg_roles WHERE rolname = session_user", "false", "il est superutilisateur"),
    (_DROITS_D_ECRITURE, "", "il a un droit d'écriture sur : {}"),
    (_ROLES_PARENTS, "", "il est membre d'un rôle : {}"),
)


def ouvrir_lecteur(p: Parametres, delai: int = 5) -> psycopg.Connection:
    """Connexion de lecture de la vraie base (décision 39), après les quatre contrôles de `CONTROLES_LECTEUR`, faits
    avant toute autre commande : sinon, ferme la connexion sans autre requête et lève ErreurPG en nommant le contrôle.
    Si tous passent, la session est en plus mise en lecture seule par elle-même. Rend une connexion en `autocommit`
    (chaque requête est sa propre transaction, en lecture seule)."""
    cx = ouvrir(p, delai)
    try:
        cx.autocommit = True
        for requete, attendu, refus in CONTROLES_LECTEUR:
            ligne = cx.execute(requete).fetchone()
            valeur = ligne[0] if ligne else None
            if valeur != attendu:
                raise ErreurPG(f"refus de lire comme « {p.utilisateur} » : {refus.format(valeur)} ; une lecture de la "
                               "vraie base passe par un utilisateur qui ne peut que lire (décision 39).")
        cx.execute("SET default_transaction_read_only = on")
    except Exception:
        cx.close()
        raise
    return cx


def vecteur_active(cx: psycopg.Connection) -> str | None:
    """Version de pgvector activée dans la base, ou None si l'extension ne l'est pas."""
    ligne = cx.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'").fetchone()
    return ligne[0] if ligne else None


def connecter(p: Parametres, delai: int = 5) -> psycopg.Connection:
    """Ouvre une connexion et apprend à psycopg le type `vector`. Ne crée rien dans la base : si pgvector n'y est
    pas activé, lève ErreurPG (appliquer les migrations : `couverture pg --migrer`)."""
    return _avec_vecteurs(ouvrir(p, delai))


def connecter_lecteur(p: Parametres, delai: int = 5) -> psycopg.Connection:
    """Comme `connecter`, pour lire la vraie base : la connexion passe d'abord les contrôles de `ouvrir_lecteur`."""
    return _avec_vecteurs(ouvrir_lecteur(p, delai))


def _avec_vecteurs(cx: psycopg.Connection) -> psycopg.Connection:
    try:
        if vecteur_active(cx) is None:
            raise ErreurPG("pgvector n'est pas activé dans la base : appliquer les migrations "
                           "(« couverture pg --migrer », après accord).")
        register_vector(cx)
    except Exception:
        cx.close()
        raise
    return cx
