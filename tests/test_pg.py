"""Connexion PostgreSQL + pgvector (src/couverture/pg.py).

Les premiers tests n'ont besoin d'aucune base. Le dernier ouvre la vraie base (`docker compose up -d base`) avec
`connecter()` seulement, sans rien y créer : il est sauté si le mot de passe manque, si la base ne répond pas ou si
pgvector n'y est pas activé (migration 000, `couverture pg --migrer`), comme les tests Prolog sans swipl ; avec
`COUVERTURE_TESTS_BASE_OBLIGATOIRE=1`, il échoue au lieu d'être sauté (`conftest.sauter_ou_echouer`).
"""

import os

import psycopg
import pytest

from couverture import pg
from conftest import sauter_ou_echouer
from couverture.config import lire_env


def test_valeurs_par_defaut():
    p = pg.parametres({"COUVERTURE_PG_MOT_DE_PASSE": "secret"})
    assert p == pg.Parametres("127.0.0.1", 5433, "couverture", "couverture", "secret")


def test_variables_lues():
    p = pg.parametres({
        "COUVERTURE_PG_MOT_DE_PASSE": "secret",
        "COUVERTURE_PG_HOTE": "base",
        "COUVERTURE_PG_PORT": "5432",
        "COUVERTURE_PG_UTILISATEUR": "autre",
        "COUVERTURE_PG_BASE": "essai",
    })
    assert p == pg.Parametres("base", 5432, "autre", "essai", "secret")


def test_variable_vide_prend_la_valeur_par_defaut():
    p = pg.parametres({"COUVERTURE_PG_MOT_DE_PASSE": "secret", "COUVERTURE_PG_HOTE": "", "COUVERTURE_PG_PORT": ""})
    assert (p.hote, p.port) == ("127.0.0.1", 5433)


@pytest.mark.parametrize("env", [{}, {"COUVERTURE_PG_MOT_DE_PASSE": ""}])
def test_mot_de_passe_obligatoire(env):
    with pytest.raises(pg.ErreurPG, match="COUVERTURE_PG_MOT_DE_PASSE"):
        pg.parametres(env)


def test_port_non_numerique():
    with pytest.raises(pg.ErreurPG, match="COUVERTURE_PG_PORT"):
        pg.parametres({"COUVERTURE_PG_MOT_DE_PASSE": "secret", "COUVERTURE_PG_PORT": "cinq"})


@pytest.fixture
def connexion():
    """La vraie base, ou le test est sauté. Lit `.env` sans modifier l'environnement des autres tests."""
    env = {**lire_env(".env"), **os.environ}
    try:
        p = pg.parametres(env)
    except pg.ErreurPG:
        sauter_ou_echouer("COUVERTURE_PG_MOT_DE_PASSE absent", env)
    try:
        cx = pg.connecter(p, delai=2)
    except psycopg.OperationalError:
        sauter_ou_echouer("base PostgreSQL injoignable (docker compose up -d base)", env)
    except pg.ErreurPG as e:
        sauter_ou_echouer(str(e), env)
    with cx:
        yield cx


def test_connexion_reelle_et_vecteurs(connexion):
    from pgvector import Vector

    assert pg.vecteur_active(connexion) is not None
    distance = connexion.execute("SELECT %s::vector <-> %s::vector", (Vector([1, 2, 3]), Vector([1, 2, 4]))).fetchone()[0]
    assert distance == pytest.approx(1.0)
    relu = connexion.execute("SELECT '[1,2,3]'::vector").fetchone()[0]
    assert relu.to_list() == [1.0, 2.0, 3.0]
