"""Connexion PostgreSQL + pgvector (src/couverture/pg.py).

Les premiers tests n'ont besoin d'aucune base. Le dernier ouvre la vraie base (`docker compose up -d base`) **comme
`lecteur`** (décision 39 : toute lecture de la vraie base), avec `connecter()` seulement, sans rien y créer : il est
sauté si le mot de passe de `lecteur` manque, si la base ne répond pas ou si pgvector n'y est pas activé (migration
000, `couverture pg --migrer`), comme les tests Prolog sans swipl ; avec `COUVERTURE_TESTS_BASE_OBLIGATOIRE=1`, il
échoue au lieu d'être sauté (`conftest.sauter_ou_echouer`).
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


# --- lecteur (décision 39) -------------------------------------------------------------------------------------------

def test_lecteur_valeurs_par_defaut_sans_le_mot_de_passe_de_couverture():
    p = pg.parametres_lecteur({"COUVERTURE_PG_LECTEUR_MOT_DE_PASSE": "lu"})
    assert p == pg.Parametres("127.0.0.1", 5433, "lecteur", "couverture", "lu")


def test_lecteur_variables_lues():
    p = pg.parametres_lecteur({
        "COUVERTURE_PG_LECTEUR_MOT_DE_PASSE": "lu",
        "COUVERTURE_PG_LECTEUR": "lecteur2",
        "COUVERTURE_PG_HOTE": "base",
        "COUVERTURE_PG_PORT": "5432",
        "COUVERTURE_PG_BASE": "essai",
        "COUVERTURE_PG_MOT_DE_PASSE": "ecrit",
    })
    assert p == pg.Parametres("base", 5432, "lecteur2", "essai", "lu")


@pytest.mark.parametrize("env", [{}, {"COUVERTURE_PG_LECTEUR_MOT_DE_PASSE": ""},
                                 {"COUVERTURE_PG_MOT_DE_PASSE": "ecrit"}])
def test_lecteur_sans_mot_de_passe_jamais_de_repli(env):
    """Le mot de passe de `couverture` présent ne remplace jamais celui de `lecteur`."""
    with pytest.raises(pg.ErreurPG, match="COUVERTURE_PG_LECTEUR_MOT_DE_PASSE manque"):
        pg.parametres_lecteur(env)


@pytest.mark.parametrize("env", [
    {"COUVERTURE_PG_LECTEUR": "couverture"},
    {"COUVERTURE_PG_LECTEUR": "autre", "COUVERTURE_PG_UTILISATEUR": "autre"},
])
def test_lecteur_du_meme_nom_que_l_ecrivain_refuse(env):
    """Un repli déguisé : `lecteur` réglé sur l'utilisateur qui écrit."""
    with pytest.raises(pg.ErreurPG, match="refus : COUVERTURE_PG_LECTEUR"):
        pg.parametres_lecteur({**env, "COUVERTURE_PG_LECTEUR_MOT_DE_PASSE": "lu"})


@pytest.mark.parametrize("fabrique, env", [
    (pg.parametres, {"COUVERTURE_PG_MOT_DE_PASSE": "secret-ecrit-123"}),
    (pg.parametres_lecteur, {"COUVERTURE_PG_LECTEUR_MOT_DE_PASSE": "secret-lu-456"}),
])
def test_mot_de_passe_absent_de_l_affichage(fabrique, env):
    p = fabrique(env)
    secret = next(iter(env.values()))
    assert secret not in repr(p) and secret not in str(p) and "mot_de_passe" not in repr(p)
    assert p.mot_de_passe == secret


@pytest.fixture
def connexion():
    """La vraie base, lue comme `lecteur`, ou le test est sauté. Lit `.env` sans modifier l'environnement des autres
    tests. Jamais de repli sur `couverture`."""
    env = {**lire_env(".env"), **os.environ}
    try:
        p = pg.parametres_lecteur(env)
    except pg.ErreurPG:
        sauter_ou_echouer("COUVERTURE_PG_LECTEUR_MOT_DE_PASSE absent", env)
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
