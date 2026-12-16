"""Connexion à la base PostgreSQL avec pgvector (service `base` de docker-compose.yml, voir docs/REFONTE.md).

Les réglages viennent de l'environnement (fichier `.env`, chargé par la ligne de commande et l'API). Les valeurs
par défaut visent la base lancée sur ce PC par `docker compose up -d base` ; depuis le conteneur `app`, mettre
`COUVERTURE_PG_HOTE=base` et `COUVERTURE_PG_PORT=5432`. Le mot de passe n'a pas de valeur par défaut.

`connecter(p)` ne crée rien : pgvector est activé par la migration 000 (`couverture pg --migrer`, voir migrations.py).
`ouvrir(p)` donne une connexion brute, sans le type `vector`, pour les migrations d'une base neuve. Les paramètres sont
toujours donnés : aucune fonction ne choisit d'elle-même l'utilisateur (vérification n° 5, constat B).

Deux utilisateurs (bdd/SCHEMA.md, décision 39) : `parametres()` pour `couverture`, qui écrit (`--migrer`) ;
`parametres_lecteur()` pour `lecteur`, qui ne peut que lire et sert à toute lecture de la vraie base. Les bases
jetables (tests, `--comparer`, tableau de bord) vont sur un serveur de test séparé : `parametres_essais()`, avec ses
deux garde-fous (erreur n° 14 ; plus bas). Le
nom `lecteur` est fixé : aucun réglage ne le change. Si son mot de passe manque, `parametres_lecteur()` s'arrête :
jamais de repli sur `couverture`. Le mot de passe n'apparaît pas dans l'affichage des paramètres (`repr`), donc ni dans
une sortie ni dans une trace d'erreur.

Toute lecture de la vraie base s'ouvre par `ouvrir_lecteur(p)` (ou `connecter_lecteur(p)`), qui demande à la base, avant
toute autre commande, que la session soit en lecture seule dès l'ouverture, que l'utilisateur n'ait aucun attribut de
rôle autre que le droit de connexion, aucun droit hors de la liste permise, la propriété d'aucun objet, et qu'il ne soit
membre d'aucun rôle ; sinon elle ferme la connexion et lève ErreurPG en nommant le contrôle (vérification n° 5,
constat A ; vérifications n° 6 et 7 : on dit ce qui est permis, tout le reste est refusé).
"""

from __future__ import annotations

import os
import re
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


# --- le serveur de test séparé (erreur n° 14 ; bdd/SCHEMA.md, « Les tests ») -------------------------------------------
#
# Un rôle, un droit sur un paramètre ou sur un espace de stockage vaut pour tout le serveur : les tests, `pg --comparer`
# et le tableau de bord créent leurs bases jetables sur un serveur à part (service `base_essais` de docker-compose.yml),
# jamais sur celui de la vraie base. Ses réglages ont leurs propres noms (`COUVERTURE_PG_ESSAIS_*`) ; ceux de la vraie
# base (`COUVERTURE_PG_HOTE`, `COUVERTURE_PG_PORT`) ne servent qu'à savoir quelle adresse refuser. Deux garde-fous,
# sans repli, à chaque connexion ouverte avec des `ParametresEssais` (y compris après `dataclasses.replace`) :
# l'adresse de la vraie base est refusée avant toute connexion ; un serveur sans la marque `MARQUE_ESSAIS` est refusé
# juste après : sa lecture est la première commande SQL envoyée par le code.
#
# Après la vérification n° 9 (critères V1 à V10), avant toute connexion de test, sont aussi refusés : une liste d'hôtes
# ou un dossier de socket (V4) ; toute variable d'environnement `PG…`, que libpq lirait pour ce que le code ne donne pas
# (V7) ; un mot de passe vide, que libpq irait chercher dans un fichier pgpass (V10). Et les identifiants de test ne
# peuvent pas ouvrir de session sur la vraie base : l'administrateur `essais` n'y existe pas, et son mot de passe ne
# peut pas être celui de `couverture` (V5, V6). C'est ce qui rend acceptables les limites de l'erreur n° 34.
MARQUE_ESSAIS = "couverture-essais"   # `cluster_name` du serveur de test, donné à son démarrage (docker-compose.yml)
UTILISATEUR_ESSAIS = "essais"         # l'administrateur du serveur de test, absent de la vraie base (docker-compose.yml)
_HOTES_LOCAUX = {"127.0.0.1", "localhost", "::1"}


@dataclass(frozen=True)
class ParametresEssais(Parametres):
    """Paramètres d'une connexion au serveur de test : `adresse_interdite` est l'adresse (hôte, port) de la vraie
    base, refusée à chaque ouverture."""

    adresse_interdite: tuple[str, int] = field(kw_only=True)


def _port(env: dict[str, str], variable: str, defaut: str) -> int:
    port = env.get(variable) or defaut
    if not port.isdigit():
        raise ErreurPG(f"{variable} doit être un nombre, pas « {port} ».")
    return int(port)


def _meme_adresse(a: tuple[str, int], b: tuple[str, int]) -> bool:
    """Même hôte et même port ; les noms de cette machine (`127.0.0.1`, `localhost`, `::1`) comptent pour un seul."""
    def hote(h: str) -> str:
        h = h.strip().lower()
        return "local" if h in _HOTES_LOCAUX else h
    return (hote(a[0]), a[1]) == (hote(b[0]), b[1])


def _garde_adresse(p: ParametresEssais) -> None:
    if "," in p.hote or p.hote.strip().startswith("/"):
        raise ErreurPG(f"refus : hôte du serveur de test non permis ({p.hote}) : ni liste d'hôtes (virgule), ni dossier "
                       "de socket (« / ») ; une seule adresse, comparée à celle de la vraie base (erreur n° 14).")
    if _meme_adresse((p.hote, p.port), p.adresse_interdite):
        raise ErreurPG(f"refus : le serveur de test aurait l'adresse de la vraie base ({p.hote}:{p.port}) ; régler "
                       "COUVERTURE_PG_ESSAIS_HOTE et COUVERTURE_PG_ESSAIS_PORT (erreur n° 14).")


def _garde_avant_connexion(p: ParametresEssais) -> None:
    """Tout ce qui se contrôle avant d'ouvrir une connexion de test : l'environnement, l'adresse, le mot de passe."""
    variables = sorted(nom for nom in os.environ if nom.upper().startswith("PG"))
    if variables:
        raise ErreurPG(f"refus : variable d'environnement de libpq présente ({', '.join(variables)}) ; une connexion "
                       "de test n'en accepte aucune : libpq la lirait pour ce que le code ne donne pas (erreur n° 14).")
    _garde_adresse(p)
    if not p.mot_de_passe:
        raise ErreurPG(f"refus : mot de passe vide pour « {p.utilisateur} » sur le serveur de test ; libpq irait en "
                       "chercher un ailleurs (fichier pgpass) (erreur n° 14).")


def _garde_marque(cx: psycopg.Connection, p: ParametresEssais) -> None:
    """Première commande de la connexion : la marque du serveur. Sans elle, la connexion est fermée sans autre
    commande ; avec elle, la transaction ouverte par la lecture est close, pour rendre une connexion neuve."""
    try:
        marque = cx.execute("SHOW cluster_name").fetchone()[0]
        if marque != MARQUE_ESSAIS:
            raise ErreurPG(f"refus : le serveur {p.hote}:{p.port} ne porte pas la marque du serveur de test "
                           f"(cluster_name = « {marque} », attendu « {MARQUE_ESSAIS} ») ; les tests et les bases "
                           "jetables ne vont jamais sur le serveur de la vraie base (erreur n° 14).")
        cx.rollback()
    except Exception:
        cx.close()
        raise


def parametres_essais(env: dict[str, str] | None = None) -> ParametresEssais:
    """Réglages de l'administrateur du serveur de test (`COUVERTURE_PG_ESSAIS_*`), pour sa base `postgres`. Lève
    ErreurPG si son mot de passe manque (jamais de repli sur la vraie base), si son adresse est celle de la vraie base
    ou n'est pas une adresse unique, si son utilisateur est celui de la vraie base ou `lecteur`, ou si son mot de passe
    est celui de `couverture` : une connexion de test mal dirigée ne peut pas s'authentifier sur la vraie base."""
    env = os.environ if env is None else env
    mot_de_passe = env.get("COUVERTURE_PG_ESSAIS_MOT_DE_PASSE", "")
    if not mot_de_passe:
        raise ErreurPG("COUVERTURE_PG_ESSAIS_MOT_DE_PASSE manque : le serveur de test séparé n'est pas réglé (fichier "
                       ".env ; erreur n° 14).")
    p = ParametresEssais(
        hote=env.get("COUVERTURE_PG_ESSAIS_HOTE") or "127.0.0.1",
        port=_port(env, "COUVERTURE_PG_ESSAIS_PORT", "5434"),
        utilisateur=env.get("COUVERTURE_PG_ESSAIS_UTILISATEUR") or UTILISATEUR_ESSAIS,
        base="postgres",
        mot_de_passe=mot_de_passe,
        adresse_interdite=(env.get("COUVERTURE_PG_HOTE") or "127.0.0.1", _port(env, "COUVERTURE_PG_PORT", "5433")),
    )
    _garde_adresse(p)
    vrais = {env.get("COUVERTURE_PG_UTILISATEUR") or "couverture", LECTEUR}
    if p.utilisateur in vrais:
        raise ErreurPG(f"refus : l'utilisateur du serveur de test « {p.utilisateur} » est un utilisateur de la vraie "
                       f"base ; régler COUVERTURE_PG_ESSAIS_UTILISATEUR (par défaut « {UTILISATEUR_ESSAIS} ») "
                       "(erreur n° 14).")
    if mot_de_passe == env.get("COUVERTURE_PG_MOT_DE_PASSE"):
        raise ErreurPG("refus : le mot de passe du serveur de test est celui de `couverture` ; en choisir un autre "
                       "(COUVERTURE_PG_ESSAIS_MOT_DE_PASSE ; erreur n° 14).")
    return p


def _authentification_refusee(e: psycopg.OperationalError, utilisateur: str) -> bool:
    """Le serveur a-t-il refusé l'authentification de `utilisateur` ? psycopg ne transmet pas de code d'erreur pour un
    échec de connexion (SQLSTATE absent ; essai du 15 déc. 2026, vérification n° 11) : on reconnaît l'une des lignes
    complètes connues du message du serveur (28P01 mot de passe faux ; 28000 rôle NOLOGIN), qui nomme l'utilisateur
    demandé, et rien d'autre sur la ligne. Un texte pris ailleurs (le nom d'une base, par exemple) n'est pas une ligne
    complète ; un serveur qui parle une autre langue donne un refus ordinaire, avec la raison de PostgreSQL."""
    serveur = r"(?:connection failed: )?connection to server (?:at|on) [^\n]* failed: FATAL:  "
    connues = (f'password authentication failed for user "{re.escape(utilisateur)}"',
               f'role "{re.escape(utilisateur)}" is not permitted to log in')
    return any(re.search(rf"(?m)^{serveur}{ligne}$", str(e)) for ligne in connues)


def ouvrir(p: Parametres, delai: int = 5, options: str | None = None) -> psycopg.Connection:
    """Connexion brute : sans le type `vector`, utilisable avant que pgvector soit activé (migrations). `options` :
    réglages passés dans la demande de connexion (`-c nom=valeur`), qui l'emportent sur ceux du rôle et de la base. Un
    refus d'authentification devient AuthentificationRefusee (sa vraie raison, au lieu de « la base tourne-t-elle ? »),
    levée hors du bloc `except` : l'erreur de psycopg, qui porte le mot de passe (`pgconn`), ne lui est pas attachée
    (ni `__cause__` ni `__context__` ; vérification n° 6, trou 3). Avec des `ParametresEssais`, les deux garde-fous
    du serveur de test : avant la connexion, l'environnement, l'adresse et le mot de passe ; juste après, la marque."""
    essais = isinstance(p, ParametresEssais)
    if essais:
        _garde_avant_connexion(p)
    en_plus = {} if options is None else {"options": options}
    try:
        cx = psycopg.connect(host=p.hote, port=p.port, user=p.utilisateur, dbname=p.base, password=p.mot_de_passe,
                             connect_timeout=delai, **en_plus)
    except psycopg.OperationalError as e:
        if not _authentification_refusee(e, p.utilisateur):
            raise
        cx = None
    if cx is None:
        raise AuthentificationRefusee(p.utilisateur)
    if essais:
        _garde_marque(cx, p)
    return cx


# Les sept contrôles de `ouvrir_lecteur` (bdd/SCHEMA.md, « Contrôle à chaque connexion de lecture »), dans l'ordre :
# (requête, réponse attendue, refus si la réponse diffère).
#
# Contrôles 3 et 4 : on dit ce que `lecteur` peut avoir, et tout le reste est refusé (vérification n° 7). Le contrôle 3
# lit les droits tels que PostgreSQL les enregistre (`aclexplode`), donnés à l'utilisateur ou à tous (`PUBLIC`,
# grantee 0) ; un objet dont les droits n'ont jamais été modifiés (valeur vide) a ses droits par défaut (`acldefault`),
# ceux du propriétaire compris. Aucune liste de droits d'écriture : un droit hors de la liste permise est refusé, même
# un droit qu'une version future de PostgreSQL ajouterait. Exceptions, pour les contrôles 3 et 4 : les schémas du
# système (`pg_catalog`, `information_schema` : PostgreSQL y donne à tous `UPDATE` sur `pg_settings`, qui ne fait
# qu'un `SET` ; limite connue : un droit sur une table du catalogue, donné exprès par un superutilisateur, n'est pas
# vu) et les objets temporaires (schémas `pg_temp_…`, `pg_toast_temp_…` : ceux d'une autre session sont
# inaccessibles, et la connexion contrôlée n'en a encore aucun).
#
# Aucun réglage du rôle ou de la base ne change ce que lisent les contrôles (décision 40 ; vérification n° 8, constat
# N1) : la connexion est ouverte avec le chemin de recherche `CHEMIN_DU_CONTROLE`, et chaque fonction est qualifiée
# (`pg_catalog.`). Sinon, un réglage `search_path` et une fausse `aclexplode` suffiraient à cacher tout droit.
# Les réglages qui empêcheraient le contrôle de se faire (délais, bibliothèque à charger, encodage ; vérification
# n° 10, constat 3) sont eux aussi imposés dans la demande de connexion, qui l'emporte sur ceux du rôle : le contrôle
# des réglages peut alors les voir et les nommer.
#
# Les délais : tous ceux qu'une session peut régler (unité de temps, contexte `user` ou `backend` dans `pg_settings`),
# à 0 (vérification n° 11, constat R1-a). Liste fermée, tirée de PostgreSQL 18.7 et validée par Stéphane le
# 15 déc. 2026 : un test la compare au serveur de test, et un délai nouveau fait échouer la suite. Avant d'en ajouter
# un, vérifier que 0 veut dire « désactivé » pour lui (pour `tcp_keepalives_idle` et `tcp_keepalives_interval` : « valeur
# du système »). Les délais réservés à un superutilisateur ne peuvent pas être imposés (la connexion serait refusée) :
# limite connue, bdd/SCHEMA.md.
DELAIS_IMPOSES = ("statement_timeout", "transaction_timeout", "idle_in_transaction_session_timeout",
                  "idle_session_timeout", "lock_timeout", "tcp_user_timeout", "tcp_keepalives_idle",
                  "tcp_keepalives_interval", "client_connection_check_interval", "vacuum_cost_delay",
                  "wal_sender_timeout", "post_auth_delay")
CHEMIN_DU_CONTROLE = "pg_catalog,pg_temp"   # sans espace : la valeur passe telle quelle dans `options`
OPTIONS_DU_CONTROLE = " ".join(f"-c {nom}={valeur}" for nom, valeur in (
    ("search_path", CHEMIN_DU_CONTROLE), *((delai, "0") for delai in DELAIS_IMPOSES), ("client_encoding", "UTF8"),
    ("local_preload_libraries", "")))
CHEMIN_DE_LECTURE = "public"   # celui de la session après les contrôles, fixé lui aussi par le code
_MOI = "(SELECT oid FROM pg_roles WHERE rolname = session_user)"
_HORS_EXCEPTIONS = "{n}.nspname NOT IN ('pg_catalog', 'information_schema') AND {n}.nspname !~ '^pg_(toast_)?temp_'"
# Le nom d'un objet, en français, d'après `pg_identify_object` (dont les types sont fixes, non traduits).
_NOM = """CASE WHEN i.type LIKE '% column' THEN 'la colonne' ELSE coalesce((SELECT v.nom FROM (VALUES
        ('database', 'la base'), ('schema', 'le schéma'), ('table', 'la table'), ('view', 'la vue'),
        ('materialized view', 'la vue matérialisée'), ('foreign table', 'la table étrangère'),
        ('sequence', 'la séquence'), ('function', 'la fonction'), ('procedure', 'la procédure'),
        ('aggregate', 'l''agrégat'), ('type', 'le type'), ('domain', 'le domaine'), ('language', 'le langage'),
        ('foreign-data wrapper', 'l''enveloppe de données étrangères'), ('server', 'le serveur étranger'),
        ('tablespace', 'l''espace de stockage'), ('parameter ACL', 'le paramètre'), ('large object', 'le grand objet')
    ) AS v(t, nom) WHERE v.t = i.type), i.type) END || ' ' || i.identity"""
# Les droits de l'utilisateur, objet par objet (`i` : la ligne de `pg_identify_object`) ; `permis` dit s'ils sont dans
# la liste permise. Public pour les tests, qui y lisent les droits évalués d'un objet.
DROITS_VUS = f"""droits(catalogue, objet, sous_objet, droit, permis) AS (
        SELECT 'pg_database'::regclass, d.oid, 0, a.privilege_type, a.privilege_type IN ('CONNECT', 'TEMPORARY')
        FROM pg_database d, pg_catalog.aclexplode(coalesce(d.datacl, pg_catalog.acldefault('d', d.datdba))) a
        WHERE a.grantee IN (0, {_MOI})
      UNION ALL
        SELECT 'pg_namespace'::regclass, n.oid, 0, a.privilege_type, a.privilege_type = 'USAGE'
        FROM pg_namespace n, pg_catalog.aclexplode(coalesce(n.nspacl, pg_catalog.acldefault('n', n.nspowner))) a
        WHERE a.grantee IN (0, {_MOI}) AND {_HORS_EXCEPTIONS.format(n='n')}
      UNION ALL
        SELECT 'pg_class'::regclass, c.oid, 0, a.privilege_type, a.privilege_type = 'SELECT'
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace,
             pg_catalog.aclexplode(coalesce(c.relacl,
                                 pg_catalog.acldefault(CASE c.relkind WHEN 'S' THEN 's' ELSE 'r' END::"char", c.relowner))) a
        WHERE c.relkind IN ('r', 'p', 'v', 'm', 'f', 'S') AND a.grantee IN (0, {_MOI})
          AND {_HORS_EXCEPTIONS.format(n='n')}
      UNION ALL
        SELECT 'pg_class'::regclass, c.oid, t.attnum, a.privilege_type, a.privilege_type = 'SELECT'
        FROM pg_attribute t JOIN pg_class c ON c.oid = t.attrelid JOIN pg_namespace n ON n.oid = c.relnamespace,
             pg_catalog.aclexplode(t.attacl) a
        WHERE t.attacl IS NOT NULL AND NOT t.attisdropped AND a.grantee IN (0, {_MOI})
          AND {_HORS_EXCEPTIONS.format(n='n')}
      UNION ALL
        SELECT 'pg_proc'::regclass, p.oid, 0,
               a.privilege_type || CASE WHEN p.prosecdef THEN ' (SECURITY DEFINER)' ELSE '' END,
               a.privilege_type = 'EXECUTE' AND NOT p.prosecdef
        FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace,
             pg_catalog.aclexplode(coalesce(p.proacl, pg_catalog.acldefault('f', p.proowner))) a
        WHERE a.grantee IN (0, {_MOI}) AND {_HORS_EXCEPTIONS.format(n='n')}
      UNION ALL
        SELECT 'pg_type'::regclass, y.oid, 0, a.privilege_type, a.privilege_type = 'USAGE'
        FROM pg_type y JOIN pg_namespace n ON n.oid = y.typnamespace,
             pg_catalog.aclexplode(coalesce(y.typacl, pg_catalog.acldefault('T', y.typowner))) a
        WHERE a.grantee IN (0, {_MOI}) AND {_HORS_EXCEPTIONS.format(n='n')}
      UNION ALL
        SELECT 'pg_language'::regclass, l.oid, 0, a.privilege_type, a.privilege_type = 'USAGE'
        FROM pg_language l, pg_catalog.aclexplode(coalesce(l.lanacl, pg_catalog.acldefault('l', l.lanowner))) a
        WHERE a.grantee IN (0, {_MOI})
      UNION ALL
        SELECT 'pg_foreign_data_wrapper'::regclass, w.oid, 0, a.privilege_type, false
        FROM pg_foreign_data_wrapper w, pg_catalog.aclexplode(coalesce(w.fdwacl, pg_catalog.acldefault('F', w.fdwowner))) a
        WHERE a.grantee IN (0, {_MOI})
      UNION ALL
        SELECT 'pg_foreign_server'::regclass, s.oid, 0, a.privilege_type, false
        FROM pg_foreign_server s, pg_catalog.aclexplode(coalesce(s.srvacl, pg_catalog.acldefault('S', s.srvowner))) a
        WHERE a.grantee IN (0, {_MOI})
      UNION ALL
        SELECT 'pg_tablespace'::regclass, e.oid, 0, a.privilege_type, false
        FROM pg_tablespace e, pg_catalog.aclexplode(coalesce(e.spcacl, pg_catalog.acldefault('t', e.spcowner))) a
        WHERE a.grantee IN (0, {_MOI})
      UNION ALL
        SELECT 'pg_parameter_acl'::regclass, m.oid, 0, a.privilege_type, false
        FROM pg_parameter_acl m, pg_catalog.aclexplode(m.paracl) a
        WHERE a.grantee IN (0, {_MOI})
      UNION ALL
        SELECT 'pg_largeobject'::regclass, o.oid, 0, a.privilege_type, false
        FROM pg_largeobject_metadata o, pg_catalog.aclexplode(coalesce(o.lomacl, pg_catalog.acldefault('L', o.lomowner))) a
        WHERE a.grantee IN (0, {_MOI})
    )"""
_DROITS_NON_PERMIS = f"""
    WITH {DROITS_VUS}
    SELECT coalesce(pg_catalog.string_agg(refus, ', ' ORDER BY refus), '')
    FROM (SELECT DISTINCT d.droit || ' sur ' || {_NOM} AS refus
          FROM droits d, pg_catalog.pg_identify_object(d.catalogue, d.objet, d.sous_objet) i
          WHERE NOT d.permis) x"""
# Contrôle 4 : la propriété, de tout objet (`pg_shdepend`, type « o »), mêmes exceptions. Un objet d'une autre base
# ne peut pas être nommé d'ici : seule sa base l'est.
_PROPRIETES = f"""
    WITH miens AS (SELECT * FROM pg_shdepend WHERE refclassid = 'pg_authid'::regclass AND refobjid = {_MOI}
                                               AND deptype = 'o')
    SELECT coalesce(pg_catalog.string_agg(objet, ', ' ORDER BY objet), '')
    FROM (SELECT {_NOM} AS objet
          FROM miens m, pg_catalog.pg_identify_object(m.classid, m.objid, m.objsubid) i
          WHERE m.dbid IN (0, (SELECT oid FROM pg_database WHERE datname = pg_catalog.current_database()))
            AND (i.schema IS NULL OR (i.schema NOT IN ('pg_catalog', 'information_schema')
                                      AND i.schema !~ '^pg_(toast_)?temp_'))
          UNION
          SELECT 'un objet de la base ' || d.datname
          FROM miens m JOIN pg_database d ON d.oid = m.dbid WHERE d.datname <> pg_catalog.current_database()) x"""
_ATTRIBUTS = """
    SELECT coalesce(pg_catalog.string_agg(v.attribut, ', ' ORDER BY v.attribut), '')
    FROM pg_roles r, LATERAL (VALUES ('SUPERUSER', r.rolsuper), ('CREATEDB', r.rolcreatedb),
                                     ('CREATEROLE', r.rolcreaterole), ('REPLICATION', r.rolreplication),
                                     ('BYPASSRLS', r.rolbypassrls)) AS v(attribut, oui)
    WHERE r.rolname = session_user AND v.oui"""
_ROLES_PARENTS = f"""
    SELECT coalesce(pg_catalog.string_agg(r.rolname, ', ' ORDER BY r.rolname), '')
    FROM pg_auth_members m JOIN pg_roles r ON r.oid = m.roleid
    WHERE m.member = {_MOI}"""
# Contrôle des réglages (migration 012) : les réglages du rôle, pour toutes les bases et pour chaque base, celles du
# serveur comprises (la table est commune), sont exactement ceux de la 011. Tout rôle peut changer ses propres réglages
# sans aucun droit (vérification n° 5, constat C) : seul ce contrôle le voit. Il passe avant celui de la lecture seule,
# pour nommer le réglage qui la lève.
REGLAGE_DE_LA_011 = "default_transaction_read_only=on"
_REGLAGES = f"""
    WITH miens AS (SELECT s.setdatabase, reglage
                   FROM pg_db_role_setting s, pg_catalog.unnest(s.setconfig) AS reglage
                   WHERE s.setrole = {_MOI})
    SELECT coalesce(pg_catalog.string_agg(x, ', ' ORDER BY x), '')
    FROM (SELECT m.reglage || CASE WHEN m.setdatabase = 0 THEN ' (toutes les bases)'
                                   ELSE ' (base ' || coalesce(d.datname, m.setdatabase::text) || ')' END AS x
          FROM miens m LEFT JOIN pg_database d ON d.oid = m.setdatabase
          WHERE m.setdatabase <> 0 OR m.reglage <> '{REGLAGE_DE_LA_011}'
          UNION ALL
          SELECT 'absent : {REGLAGE_DE_LA_011} (toutes les bases)'
          FROM (SELECT pg_catalog.count(*) AS n FROM miens
                WHERE setdatabase = 0 AND reglage = '{REGLAGE_DE_LA_011}') c
          WHERE c.n = 0) y"""
# Septième contrôle (vérification n° 10, constat 4a ; script de serveur 001) : le rôle ne peut se connecter à aucune
# autre base que la sienne, où ses droits ne sont pas contrôlés et où la migration 012 ne s'applique pas. Une base où
# personne ne peut se connecter ne compte pas : connexions interdites (`template0`), ou base invalide après un `DROP
# DATABASE` interrompu (`datconnlimit = -2`) ; une base `CONNECTION LIMIT 0` compte (vérification n° 11, constat C3-a,
# remarque C3-c). Chaque base est citée entre guillemets droits, un `"` du nom doublé (remarque C3-b).
_AUTRES_BASES = f"""
    SELECT coalesce(pg_catalog.string_agg('"' || pg_catalog.replace(d.datname, '"', '""') || '"', ', '
                                          ORDER BY d.datname), '')
    FROM pg_database d
    WHERE d.datallowconn AND d.datconnlimit <> -2 AND d.datname <> pg_catalog.current_database()
      AND pg_catalog.has_database_privilege({_MOI}, d.oid, 'CONNECT')"""
CONTROLES_LECTEUR = (
    (_REGLAGES, "", "ses réglages ne sont pas ceux de la migration 011 : {}"),
    ("SHOW default_transaction_read_only", "on",
     "la session n'est pas en lecture seule dès l'ouverture (default_transaction_read_only = {})"),
    (_ATTRIBUTS, "", "il a un attribut de rôle non permis : {}"),
    (_DROITS_NON_PERMIS, "", "il a un droit non permis : {}"),
    (_PROPRIETES, "", "il est propriétaire de : {}"),
    (_ROLES_PARENTS, "", "il est membre d'un rôle : {}"),
    (_AUTRES_BASES, "", "il peut se connecter à une autre base : {}"),
)
_FIN_DU_REFUS = " ; une lecture de la vraie base passe par un utilisateur qui ne peut que lire (décision 39)."


def ouvrir_lecteur(p: Parametres, delai: int = 5) -> psycopg.Connection:
    """Connexion de lecture de la vraie base (décision 39), après les sept contrôles de `CONTROLES_LECTEUR`, faits
    avant toute autre commande, avec les réglages `OPTIONS_DU_CONTROLE` donnés dans la demande de connexion : sinon,
    ferme la connexion sans autre requête et lève ErreurPG en nommant le contrôle. Toute erreur de PostgreSQL à
    l'ouverture ou pendant un contrôle est aussi un refus, qui donne la raison de PostgreSQL sans en deviner la cause
    (vérification n° 10, constat 3) ; l'erreur de psycopg, qui porte le mot de passe (`pgconn`), ne lui est pas
    attachée. Un mot de passe refusé reste AuthentificationRefusee. Si tous passent, la session est en plus mise en
    lecture seule par elle-même, et reçoit le chemin `CHEMIN_DE_LECTURE`. Rend une connexion en `autocommit` (chaque
    requête est sa propre transaction, en lecture seule)."""
    refus = None
    cx = None
    try:
        cx = ouvrir(p, delai, options=OPTIONS_DU_CONTROLE)
        cx.autocommit = True
        for requete, attendu, motif in CONTROLES_LECTEUR:
            ligne = cx.execute(requete).fetchone()
            valeur = ligne[0] if ligne else None
            if valeur != attendu:
                refus = motif.format(valeur)
                break
        else:
            cx.execute("SET default_transaction_read_only = on")
            cx.execute(f"SET search_path = {CHEMIN_DE_LECTURE}")
    except psycopg.Error as e:
        refus = "le contrôle n'a pas pu se faire : " + str(e).strip()
    except BaseException:
        if cx is not None:
            cx.close()
        raise
    if refus is None:
        return cx
    if cx is not None:
        cx.close()
    raise ErreurPG(f"refus de lire comme « {p.utilisateur} » : {refus}{_FIN_DU_REFUS}")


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
