"""Réglages communs aux tests."""
import pytest

from couverture.analyse import prolog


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


@pytest.fixture
def base_test():
    """Une base PostgreSQL vide et jetable (`couverture_test_<aléatoire>`), créée pour le test puis supprimée, même en
    cas d'échec. Rend ses paramètres de connexion. Le test est sauté si le serveur ne répond pas, si le mot de passe
    manque ou si l'utilisateur n'a pas le droit de créer une base ; il échoue à la place si
    `COUVERTURE_TESTS_BASE_OBLIGATOIRE=1` (`sauter_ou_echouer`). La vraie base n'est jamais utilisée."""
    import dataclasses
    import os
    import secrets

    import psycopg

    from couverture import pg
    from couverture.config import lire_env

    env = {**lire_env(".env"), **os.environ}
    try:
        p = pg.parametres(env)
    except pg.ErreurPG:
        sauter_ou_echouer("COUVERTURE_PG_MOT_DE_PASSE absent", env)
    nom = PREFIXE_BASE_TEST + secrets.token_hex(4)
    verifier_nom_base_test(nom)
    try:
        admin = pg.ouvrir(dataclasses.replace(p, base="postgres"), delai=2)
    except psycopg.OperationalError:
        sauter_ou_echouer("serveur PostgreSQL injoignable (docker compose up -d base)", env)
    admin.autocommit = True
    try:
        try:
            admin.execute(f'CREATE DATABASE "{nom}"')
        except psycopg.errors.InsufficientPrivilege:
            sauter_ou_echouer("droit de créer une base absent", env)
        try:
            yield dataclasses.replace(p, base=nom)
        finally:
            admin.execute(f'DROP DATABASE IF EXISTS "{nom}" WITH (FORCE)')
    finally:
        admin.close()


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
