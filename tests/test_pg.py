"""Connexion PostgreSQL + pgvector (src/couverture/pg.py).

Les premiers tests n'ont besoin d'aucune base. Le dernier ouvre la vraie base (`docker compose up -d base`) **comme
`lecteur`** (décision 39 : toute lecture de la vraie base), avec `connecter_lecteur()` seulement (ses contrôles
compris), sans rien y créer : il est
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
        "COUVERTURE_PG_HOTE": "base",
        "COUVERTURE_PG_PORT": "5432",
        "COUVERTURE_PG_BASE": "essai",
        "COUVERTURE_PG_MOT_DE_PASSE": "ecrit",
    })
    assert p == pg.Parametres("base", 5432, "lecteur", "essai", "lu")


@pytest.mark.parametrize("env", [
    {"COUVERTURE_PG_LECTEUR": "couverture"},
    {"COUVERTURE_PG_LECTEUR": "couverture", "COUVERTURE_PG_UTILISATEUR": "autre"},   # le cas A de la n° 5
    {"COUVERTURE_PG_LECTEUR": "lecteur2", "COUVERTURE_PG_UTILISATEUR": "lecteur"},
])
def test_le_nom_de_lecteur_est_fixe(env):
    """Vérification n° 5, constat A : aucun réglage ne change l'utilisateur qui lit."""
    p = pg.parametres_lecteur({**env, "COUVERTURE_PG_LECTEUR_MOT_DE_PASSE": "lu"})
    assert p.utilisateur == "lecteur" == pg.LECTEUR


@pytest.mark.parametrize("env", [{}, {"COUVERTURE_PG_LECTEUR_MOT_DE_PASSE": ""},
                                 {"COUVERTURE_PG_MOT_DE_PASSE": "ecrit"}])
def test_lecteur_sans_mot_de_passe_jamais_de_repli(env):
    """Le mot de passe de `couverture` présent ne remplace jamais celui de `lecteur`."""
    with pytest.raises(pg.ErreurPG, match="COUVERTURE_PG_LECTEUR_MOT_DE_PASSE manque"):
        pg.parametres_lecteur(env)


@pytest.mark.parametrize("fonction", [pg.ouvrir, pg.connecter, pg.ouvrir_lecteur, pg.connecter_lecteur])
def test_les_parametres_sont_toujours_donnes(fonction, monkeypatch):
    """Vérification n° 5, constat B : sans paramètres, aucune fonction ne choisit d'elle-même `couverture`."""
    def interdit(*_, **__):
        raise AssertionError("aucune connexion ne doit être tentée")
    monkeypatch.setattr(pg.psycopg, "connect", interdit)
    with pytest.raises(TypeError, match="missing 1 required positional argument: 'p'"):
        fonction()


@pytest.mark.parametrize("utilisateur, attendu", [
    ("lecteur", "authentification refusée pour `lecteur` : mot de passe faux, ou droit de connexion absent "
                "(COUVERTURE_PG_LECTEUR_MOT_DE_PASSE)"),
    ("couverture", "authentification refusée pour `couverture` : mot de passe faux, ou droit de connexion absent "
                   "(COUVERTURE_PG_MOT_DE_PASSE)"),
])
@pytest.mark.parametrize("message_serveur", [
    'FATAL:  password authentication failed for user "{}"',   # 28P01
    'FATAL:  role "{}" is not permitted to log in',            # 28000
])
def test_authentification_refusee_dit_sa_vraie_raison(utilisateur, attendu, message_serveur, monkeypatch):
    """Vérification n° 5, constat F : plus de « La base tourne-t-elle ? » pour un mot de passe faux."""
    def connect(**_):
        raise psycopg.OperationalError('connection failed: connection to server at "127.0.0.1", port 5433 failed: '
                                       + message_serveur.format(utilisateur))
    monkeypatch.setattr(pg.psycopg, "connect", connect)
    with pytest.raises(pg.AuthentificationRefusee) as e:
        pg.ouvrir(pg.Parametres("127.0.0.1", 5433, utilisateur, "couverture", "secret-faux-789"))
    assert (str(e.value), e.value.utilisateur) == (attendu, utilisateur)
    # Vérification n° 6, trou 3 : l'erreur de psycopg (qui porte le mot de passe) n'est pas attachée.
    assert e.value.__cause__ is None and e.value.__context__ is None


def test_autre_echec_de_connexion_reste_une_erreur_postgresql(monkeypatch):
    def connect(**_):
        raise psycopg.OperationalError("connection timeout expired")
    monkeypatch.setattr(pg.psycopg, "connect", connect)
    with pytest.raises(psycopg.OperationalError, match="^connection timeout expired$"):
        pg.ouvrir(pg.Parametres("127.0.0.1", 5433, "lecteur", "couverture", "x"))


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
        cx = pg.connecter_lecteur(p, delai=2)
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
