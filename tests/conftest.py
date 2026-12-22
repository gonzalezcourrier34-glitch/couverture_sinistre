"""Réglages communs aux tests."""
import os
import sqlite3
import subprocess
import traceback
from pathlib import Path

import pytest

from couverture.analyse import prolog

# --- Garde des ressources (erreur n° 60) -----------------------------------------------------------------------------
# On vérifie ce que le code fait, pas comment il est écrit : chaque connexion SQLite ouverte pendant un test doit être
# fermée à la fin du test ; chaque processus lancé pendant la suite doit être fini, ses tuyaux fermés, à la fin de la
# suite. Limite : seul le code exécuté par les tests est vu.

_RACINE = Path(__file__).resolve().parents[1]
_DOSSIERS_DU_PROJET = tuple(os.path.normcase(str(_RACINE / d)) + os.sep for d in ("src", "tests"))


def _lieu() -> str:
    """Les deux appels du projet (code ou test) les plus proches dans la pile, hors de ce fichier : « où, appelé par quoi »."""
    lieux = []
    for f in reversed(traceback.extract_stack()):
        nom = os.path.normcase(f.filename)
        if nom.startswith(_DOSSIERS_DU_PROJET) and not nom.endswith(os.path.normcase("conftest.py")):
            lieux.append(f"{Path(f.filename).resolve().relative_to(_RACINE).as_posix()}:{f.lineno}")
            if len(lieux) == 2:
                break
    return " appelé par ".join(lieux) or "?"


class _ConnexionSuivie(sqlite3.Connection):
    """Une connexion qui retient si elle a été fermée. Le drapeau évite d'interroger la connexion, ce qui échouerait
    depuis un autre fil que le sien."""

    fermee = False

    def close(self) -> None:
        super().close()
        self.fermee = True


@pytest.fixture(autouse=True)
def connexions_sqlite_fermees(monkeypatch):
    """Toute connexion SQLite ouverte pendant le test est fermée à sa fin ; sinon le test échoue en nommant où elle a
    été ouverte. (`with sqlite3.connect(...)` valide ou annule la transaction mais ne ferme pas la connexion.)"""
    ouvertes: list[tuple[_ConnexionSuivie, str]] = []
    vraie = sqlite3.connect

    def connect(*args, **kwargs):
        kwargs.setdefault("factory", _ConnexionSuivie)
        cx = vraie(*args, **kwargs)
        ouvertes.append((cx, _lieu()))
        return cx

    monkeypatch.setattr(sqlite3, "connect", connect)
    yield
    restees = [lieu for cx, lieu in ouvertes if not getattr(cx, "fermee", True)]
    for cx, _ in ouvertes:
        try:
            cx.close()
        except sqlite3.Error:
            pass
    if restees:
        lignes = "\n".join(f"  {n} fois : {lieu}" for lieu, n in sorted({x: restees.count(x) for x in restees}.items()))
        pytest.fail(f"{len(restees)} connexion(s) SQLite laissée(s) ouverte(s) (erreur n° 60) :\n{lignes}",
                    pytrace=False)


_PROCESSUS: list[tuple[subprocess.Popen, str]] = []
_VRAI_POPEN_INIT = subprocess.Popen.__init__


def _popen_suivi(self, *args, **kwargs):
    _VRAI_POPEN_INIT(self, *args, **kwargs)
    _PROCESSUS.append((self, _lieu()))


def pytest_configure(config):
    subprocess.Popen.__init__ = _popen_suivi


def pytest_unconfigure(config):
    subprocess.Popen.__init__ = _VRAI_POPEN_INIT


def pytest_sessionfinish(session, exitstatus):
    """À la fin de la suite, une fois les moteurs Prolog arrêtés : chaque processus lancé est fini et ses tuyaux sont
    fermés ; sinon la suite échoue en nommant où il a été lancé (erreur n° 59)."""
    prolog._fermer_moteurs()
    fautes = []
    for p, lieu in _PROCESSUS:
        ouverts = [nom for nom in ("stdin", "stdout", "stderr")
                   if getattr(p, nom) is not None and not getattr(p, nom).closed]
        if p.poll() is None or ouverts:
            fautes.append(f"  {lieu} : {'encore en vie' if p.poll() is None else 'fini'}"
                          + (f", tuyau(x) ouvert(s) : {', '.join(ouverts)}" if ouverts else ""))
    if fautes:
        rapport = session.config.pluginmanager.get_plugin("terminalreporter")
        texte = f"{len(fautes)} processus mal fermé(s) (erreur n° 59) :\n" + "\n".join(fautes)
        if rapport is not None:
            rapport.write_line(texte, red=True)
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


@pytest.fixture(autouse=True)
def traduction_non_declaree(monkeypatch):
    """Les tests ne dépendent pas de l'état déclaré dans `regles/traduction.json` : par défaut, aucun contrat n'est
    tenu pour traduit en entier. Un test qui porte sur un contrat complet le dit lui-même (7.177)."""
    monkeypatch.setattr(prolog, "traduction_complete", lambda contrat_id: False)


@pytest.fixture(autouse=True)
def aucun_appel_au_modele(monkeypatch):
    """Les tests n'appellent jamais le vrai modèle, quel que soit le `.env` du poste : un appel réseau échoue tout de
    suite. Un test qui simule le fournisseur remplace `urlopen` ou `_poster` lui-même, après celui-ci (7.204)."""
    from couverture import llm

    def interdit(*_, **__):
        raise RuntimeError("Un test a voulu appeler le vrai modèle : à remplacer par un modèle factice.")

    monkeypatch.setattr(llm.urllib.request, "urlopen", interdit)


PREFIXE_BASE_TEST = "couverture_test_"
BASE_OBLIGATOIRE = "COUVERTURE_TESTS_BASE_OBLIGATOIRE"


def sauter_ou_echouer(raison: str, env: dict[str, str]) -> None:
    """Un test de base qui ne peut pas tourner (serveur absent, mot de passe absent…) est sauté ; mais si
    `COUVERTURE_TESTS_BASE_OBLIGATOIRE=1` (dans l'environnement ou `.env` ; la CI le met), il **échoue** : une suite
    verte doit prouver que les tests de base ont tourné. Même logique que « jamais de repli » (SCHEMA.md, décision 39)."""
    if env.get(BASE_OBLIGATOIRE) == "1":
        pytest.fail(f"{raison} ; {BASE_OBLIGATOIRE}=1 : les tests de base ne sont jamais sautés", pytrace=False)
    pytest.skip(raison)


def verifier_nom_base_test(nom: str) -> None:
    """Refuse tout nom qui n'est pas celui d'une base de test jetable : jamais la vraie base `couverture`."""
    if nom == "couverture" or not nom.startswith(PREFIXE_BASE_TEST) or len(nom) <= len(PREFIXE_BASE_TEST):
        raise RuntimeError(f"refus de tester sur la base « {nom} » : seules les bases {PREFIXE_BASE_TEST}… sont permises")


def env_des_tests() -> dict[str, str]:
    """Le `.env` de la racine du projet, quel que soit le dossier courant (vérification n° 9, annexe 1), puis
    l'environnement du processus, qui l'emporte."""
    import os
    from pathlib import Path

    from couverture.config import lire_env
    return {**lire_env(Path(__file__).resolve().parents[1] / ".env"), **os.environ}


def serveur_essais(env: dict[str, str]):
    """Les paramètres de l'administrateur du serveur de test séparé (`pg.parametres_essais` : erreur n° 14, jamais le
    serveur de la vraie base), ou le test est sauté (échoue avec `COUVERTURE_TESTS_BASE_OBLIGATOIRE=1`). Un réglage
    qui viserait la vraie base fait toujours échouer : ce n'est pas une absence."""
    from couverture import pg

    try:
        return pg.parametres_essais(env)
    except pg.ErreurPG as e:
        if str(e).startswith("refus"):
            pytest.fail(str(e), pytrace=False)
        sauter_ou_echouer(str(e), env)


SERVEUR_ESSAIS_ABSENT = "serveur de test injoignable (docker compose --profile essais up -d base_essais)"
SCRIPT_DE_CONFINEMENT = "bdd/serveur/001_lecteur_confine.sql"


def exiger_serveur_confine(admin) -> None:
    """Critère C4 : sur le serveur de test, `PUBLIC` ne peut se connecter ni à `postgres` ni à `template1` (script de
    serveur 001, reçu à chaque démarrage). Sinon, échec (jamais un saut) qui nomme le script."""
    ouvertes = [r[0] for r in admin.execute(
        "SELECT d.datname FROM pg_database d, aclexplode(coalesce(d.datacl, acldefault('d', d.datdba))) a "
        "WHERE d.datname IN ('postgres', 'template1') AND a.grantee = 0 AND a.privilege_type = 'CONNECT' "
        "ORDER BY 1")]
    if ouvertes:
        pytest.fail(f"serveur de test non confiné : PUBLIC peut se connecter à {', '.join(ouvertes)} ; il doit recevoir "
                    f"{SCRIPT_DE_CONFINEMENT} (docker-compose.yml, service base_essais : le recréer)", pytrace=False)


# Critère C5 : chaque base jetable perd `CONNECT` pour `PUBLIC` dès sa création (une base neuve le donne à tous, et le
# septième contrôle de `pg.ouvrir_lecteur` refuserait alors `lecteur`) ; `TEMPORARY` reste, comme sur la vraie base.


@pytest.fixture
def base_test():
    """Une base PostgreSQL vide et jetable (`couverture_test_<aléatoire>`), sur le serveur de test séparé, créée pour
    le test puis supprimée, même en cas d'échec. Rend ses paramètres de connexion (`pg.ParametresEssais` : chaque
    connexion ouverte avec eux passe les deux garde-fous). Le test est sauté si le serveur de test ne répond pas, si
    son mot de passe manque ou si l'utilisateur n'a pas le droit de créer une base ; il échoue à la place si
    `COUVERTURE_TESTS_BASE_OBLIGATOIRE=1` (`sauter_ou_echouer`). Le serveur de la vraie base n'est jamais utilisé."""
    import dataclasses
    import secrets

    import psycopg

    from couverture import pg

    env = env_des_tests()
    p = serveur_essais(env)
    nom = PREFIXE_BASE_TEST + secrets.token_hex(4)
    verifier_nom_base_test(nom)
    try:
        admin = pg.ouvrir(dataclasses.replace(p, base="postgres"), delai=2)
    except psycopg.OperationalError:
        sauter_ou_echouer(SERVEUR_ESSAIS_ABSENT, env)
    admin.autocommit = True
    try:
        exiger_serveur_confine(admin)
        try:
            admin.execute(f'CREATE DATABASE "{nom}"')
        except psycopg.errors.InsufficientPrivilege:
            sauter_ou_echouer("droit de créer une base absent", env)
        try:
            admin.execute(f'REVOKE CONNECT ON DATABASE "{nom}" FROM PUBLIC')   # critère C5, plus haut
            yield dataclasses.replace(p, base=nom)
        finally:
            admin.execute(f'DROP DATABASE IF EXISTS "{nom}" WITH (FORCE)')
    finally:
        admin.close()


LECTEUR_ESSAIS = "COUVERTURE_PG_ESSAIS_LECTEUR_MOT_DE_PASSE"


def mot_de_passe_lecteur_de_test(env: dict[str, str]) -> str:
    """Le mot de passe de `lecteur` sur le serveur de test : absent ou vide, le test est sauté (échoue avec
    `COUVERTURE_TESTS_BASE_OBLIGATOIRE=1`) ; égal à celui du vrai `lecteur`, il échoue toujours. Jamais affiché."""
    from couverture import pg

    mot_de_passe = env.get(LECTEUR_ESSAIS, "")
    if not mot_de_passe:
        sauter_ou_echouer(f"{LECTEUR_ESSAIS} manque : le renseigner dans le fichier .env", env)
    if mot_de_passe == env.get(pg.VARIABLES_MOT_DE_PASSE[pg.LECTEUR]):
        pytest.fail(f"{LECTEUR_ESSAIS} est le mot de passe du vrai `lecteur` : en choisir un autre", pytrace=False)
    return mot_de_passe


@pytest.fixture(scope="session")
def mot_de_passe_lecteur_essais():
    """Sur le serveur de test seulement (`pg.ParametresEssais` : ses deux garde-fous passés), `lecteur` tel que le
    crée la migration 011 (toutes les migrations sont appliquées à une base jetable, aussitôt effacée), puis le droit
    de connexion et le mot de passe de test (`COUVERTURE_PG_ESSAIS_LECTEUR_MOT_DE_PASSE`), une fois par passage. Sur la
    vraie base, c'est Stéphane qui les donne, à la main (bdd/SCHEMA.md, décision 39). Le mot de passe de test ne doit
    pas être celui du vrai `lecteur`. Rend le mot de passe ; il n'est jamais affiché."""
    import dataclasses
    import secrets
    from pathlib import Path

    import psycopg
    from psycopg import sql

    from couverture import migrations as mg
    from couverture import pg

    env = env_des_tests()
    p = serveur_essais(env)
    mot_de_passe = mot_de_passe_lecteur_de_test(env)
    nom = PREFIXE_BASE_TEST + secrets.token_hex(4)
    verifier_nom_base_test(nom)
    try:
        admin = pg.ouvrir(p, delai=2)
    except psycopg.OperationalError:
        sauter_ou_echouer(SERVEUR_ESSAIS_ABSENT, env)
    with admin:
        admin.autocommit = True
        exiger_serveur_confine(admin)
        admin.execute(f'CREATE DATABASE "{nom}"')
        try:
            admin.execute(f'REVOKE CONNECT ON DATABASE "{nom}" FROM PUBLIC')   # critère C5, plus haut
            with pg.ouvrir(dataclasses.replace(p, base=nom)) as cx:
                mg.migrer(cx, Path(__file__).resolve().parents[1] / "bdd" / "migrations", rapporter=lambda _: None)
        finally:
            admin.execute(f'DROP DATABASE IF EXISTS "{nom}" WITH (FORCE)')
        admin.execute(sql.SQL("ALTER ROLE {} LOGIN PASSWORD {}").format(sql.Identifier(pg.LECTEUR),
                                                                        sql.Literal(mot_de_passe)))
    return mot_de_passe


@pytest.fixture
def lecteur_essais(base_test, mot_de_passe_lecteur_essais):
    """Les paramètres de `lecteur` pour la base jetable `base_test`, sur le serveur de test (garde-fous compris)."""
    import dataclasses

    from couverture import pg
    return dataclasses.replace(base_test, utilisateur=pg.LECTEUR, mot_de_passe=mot_de_passe_lecteur_essais)


PREFIXE_ROLE_ESSAI = "essai_lecteur_"


@pytest.fixture
def roles_jetables(base_test):
    """Fabrique de rôles jetables `essai_lecteur_<hex>` (LOGIN NOINHERIT, mot de passe tiré au hasard) ; rend
    `creer() -> (nom, mot_de_passe)`, sur le serveur de test (les connexions viennent de `base_test`, garde-fous
    compris). Un rôle vaut pour tout le serveur (erreur n° 14) : chaque rôle créé est effacé à la fin, même si le test
    échoue, et même si un autre effacement échoue.

    Les deux connexions de nettoyage (la base jetable ; `postgres`, pour les droits sur les objets du serveur) sont
    ouvertes **avant** le test : un test qui remplace `psycopg.connect`, ou qui laisse une connexion dans une
    transaction, ne peut pas les toucher (cause des trois rôles restés le 12 déc. 2026). Un rôle qui n'a pas pu être
    effacé fait échouer le test, avec son nom."""
    import dataclasses
    import secrets

    import psycopg

    from couverture import pg

    connexions = []
    try:
        for base in (base_test.base, "postgres"):
            cx = pg.ouvrir(dataclasses.replace(base_test, base=base))
            connexions.append(cx)
            cx.autocommit = True
            cx.execute("SET lock_timeout = '10s'")   # une transaction oubliée par le test ne bloque pas le nettoyage
        dans_la_base, serveur = connexions
        crees = []

        def creer() -> tuple[str, str]:
            nom, mot_de_passe = PREFIXE_ROLE_ESSAI + secrets.token_hex(4), secrets.token_urlsafe(16)
            serveur.execute(f"CREATE ROLE {nom} LOGIN NOINHERIT PASSWORD '{mot_de_passe}'")
            crees.append(nom)
            # `base_test` ne donne pas `CONNECT` à `PUBLIC` (critère C5) : le rôle le reçoit sur elle seule.
            serveur.execute(f'GRANT CONNECT ON DATABASE "{base_test.base}" TO {nom}')
            return nom, mot_de_passe

        yield creer
        restes = []
        for nom in crees:
            try:
                dans_la_base.execute(f"DROP OWNED BY {nom}")
                serveur.execute(f"DROP OWNED BY {nom}")   # droits sur les objets du serveur (espaces, paramètres)
                serveur.execute(f"DROP ROLE {nom}")
            except psycopg.Error as e:
                restes.append(f"{nom} ({type(e).__name__} : {str(e).splitlines()[0]})")
        if restes:
            pytest.fail("rôles d'essai restés sur le serveur : " + ", ".join(restes), pytrace=False)
    finally:
        for cx in connexions:
            cx.close()


@pytest.fixture
def base_migree(base_test):
    """Une base jetable où toutes les migrations de bdd/migrations/ sont appliquées. Rend une connexion dont tout le
    test tourne **dans une seule transaction**, comme le vrai code (`enregistrer` écrit une lecture et tout son contenu
    en une transaction ; SCHEMA.md, décision 38). Un refus attendu se teste dans un point de reprise
    (`with pytest.raises(...), cx.transaction():`), pour que la transaction du test continue après l'erreur. La
    transaction est validée à la fin du test : les contraintes vérifiées en fin de transaction le sont donc aussi
    (une violation fait échouer le test)."""
    from pathlib import Path

    from couverture import migrations as mg
    from couverture import pg

    with pg.ouvrir(base_test) as cx:
        mg.migrer(cx, Path(__file__).resolve().parents[1] / "bdd" / "migrations", rapporter=lambda _: None)
        cx.autocommit = True   # chaque `cx.transaction()` est alors une vraie transaction ; imbriquée, un point de reprise
        with cx.transaction():
            yield cx
