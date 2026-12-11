"""Vraie connexion comme `lecteur` (bdd/SCHEMA.md, décision 39), sur une base jetable `couverture_test_…`.

Les tests de `test_bdd_011.py` passent à `lecteur` par `SET ROLE`, qui n'applique pas la lecture seule du rôle : ils
ne prouvent que les droits. Celui-ci se connecte avec le mot de passe de `lecteur` (`.env` ou environnement ; la CI le
donne à son serveur jetable) et prouve les deux barrières, chacune seule. Sans ce mot de passe, il est sauté, ou
échoue avec `COUVERTURE_TESTS_BASE_OBLIGATOIRE=1` ; jamais de repli sur `couverture`. La vraie base n'est jamais
ouverte : seulement la base jetable de `base_test`."""

import dataclasses
import os

import psycopg
import pytest

from conftest import sauter_ou_echouer
from couverture import migrations as mg
from couverture import pg
from couverture.config import lire_env
from test_bdd_001 import document
from test_bdd_schema import MIGRATIONS


@pytest.fixture
def lecteur(base_test):
    """Une base jetable migrée, avec un document fictif écrit par `couverture` ; rend une vraie connexion de
    `lecteur` à cette base."""
    env = {**lire_env(".env"), **os.environ}
    try:
        p = pg.parametres_lecteur(env)
    except pg.ErreurPG as e:
        sauter_ou_echouer(str(e), env)
    with pg.ouvrir(base_test) as c:
        mg.migrer(c, MIGRATIONS, rapporter=lambda _: None)
        c.autocommit = True
        document(c)
    with pg.ouvrir(dataclasses.replace(p, base=base_test.base)) as lx:
        lx.autocommit = True
        yield lx


def test_vraie_connexion_lecture_seule(lecteur):
    assert lecteur.execute("SELECT session_user, current_user").fetchone() == ("lecteur", "lecteur")
    assert lecteur.execute("SHOW transaction_read_only").fetchone()[0] == "on"


def test_lire_est_permis(lecteur):
    assert lecteur.execute("SELECT count(*) FROM document").fetchone()[0] == 1


INSERT = "INSERT INTO document (nom_fichier) VALUES ('essai-lecteur')"


def test_ecrire_est_refuse_par_chacune_des_deux_barrieres(lecteur):
    # Seconde barrière : la lecture seule par défaut de la session.
    with pytest.raises(psycopg.errors.ReadOnlySqlTransaction, match="cannot execute INSERT in a read-only transaction"):
        lecteur.execute(INSERT)
    # La session lève sa lecture seule : la première barrière, les droits, refuse seule.
    lecteur.execute("SET default_transaction_read_only = off")
    with pytest.raises(psycopg.errors.InsufficientPrivilege, match="^permission denied for table document$"):
        lecteur.execute(INSERT)
    assert lecteur.execute("SELECT count(*) FROM document").fetchone()[0] == 1
