"""Vraie connexion comme `lecteur` (bdd/SCHEMA.md, décision 39), sur une base jetable `couverture_test_…`.

Les tests de `test_bdd_011.py` passent à `lecteur` par `SET ROLE`, qui n'applique pas la lecture seule du rôle : ils
ne prouvent que les droits. Celui-ci se connecte avec le mot de passe de `lecteur` (`.env` ou environnement ; la CI le
donne à son serveur jetable) et prouve les deux barrières, chacune seule. Sans ce mot de passe, il est sauté, ou
échoue avec `COUVERTURE_TESTS_BASE_OBLIGATOIRE=1` ; jamais de repli sur `couverture`. La vraie base n'est jamais
ouverte : seulement la base jetable de `base_test`.

Les contrôles de `pg.ouvrir_lecteur` sont prouvés sur des rôles jetables `essai_lecteur_…` (un défaut chacun), créés
puis effacés par `couverture` : le vrai `lecteur` n'est jamais modifié."""

import dataclasses
import os
import secrets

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


# --- les contrôles de pg.ouvrir_lecteur (vérification n° 5, constat A) -----------------------------------------------

def test_le_vrai_lecteur_passe_les_quatre_controles(lecteur, base_test):
    """`lecteur` tel que l'ont fait 011 et Stéphane : `ouvrir_lecteur` l'accepte et rend une session en lecture seule."""
    env = {**lire_env(".env"), **os.environ}
    p = dataclasses.replace(pg.parametres_lecteur(env), base=base_test.base)
    with pg.ouvrir_lecteur(p) as cx:
        assert cx.execute("SELECT session_user, current_setting('transaction_read_only')").fetchone() == \
            ("lecteur", "on")
        assert cx.execute("SELECT count(*) FROM document").fetchone()[0] == 1


@pytest.fixture
def role_d_essai(base_test):
    """Fabrique de rôles jetables `essai_lecteur_<hex>` qui peuvent se connecter à la base jetable migrée, chacun
    avec un mot de passe tiré au hasard (jamais celui de `lecteur`). Par défaut le rôle passe les quatre contrôles ;
    `defaut` lui donne un seul défaut. Tout est effacé à la fin, même en cas d'échec."""
    with pg.ouvrir(base_test) as c:
        mg.migrer(c, MIGRATIONS, rapporter=lambda _: None)
    crees = []

    def creer(defaut: str | None = None) -> pg.Parametres:
        nom = "essai_lecteur_" + secrets.token_hex(4)
        mot_de_passe = secrets.token_urlsafe(16)
        with pg.ouvrir(base_test) as c:
            c.autocommit = True
            c.execute(f"CREATE ROLE {nom} LOGIN NOINHERIT PASSWORD '{mot_de_passe}'")
            crees.append(nom)
            if defaut != "lecture seule levée":
                c.execute(f"ALTER ROLE {nom} SET default_transaction_read_only = on")
            c.execute(f"GRANT SELECT ON ALL TABLES IN SCHEMA public TO {nom}")
            if defaut == "superutilisateur":
                c.execute(f"ALTER ROLE {nom} SUPERUSER")
            elif defaut == "droit d'écriture":
                c.execute(f"GRANT INSERT ON document TO {nom}")
            elif defaut == "membre d'un rôle":
                c.execute(f"GRANT pg_read_all_data TO {nom}")
        return dataclasses.replace(base_test, utilisateur=nom, mot_de_passe=mot_de_passe)

    try:
        yield creer
    finally:
        with pg.ouvrir(base_test) as c:
            c.autocommit = True
            for nom in crees:
                c.execute(f"DROP OWNED BY {nom}")
                c.execute(f"DROP ROLE {nom}")


def test_role_sans_defaut_accepte(role_d_essai):
    """Témoin : les contrôles ne refusent pas un rôle sain (sinon les refus ci-dessous ne prouveraient rien)."""
    with pg.ouvrir_lecteur(role_d_essai()) as cx:
        assert cx.execute("SHOW transaction_read_only").fetchone()[0] == "on"


@pytest.mark.parametrize("defaut, raison", [
    ("lecture seule levée", "la session n'est pas en lecture seule dès l'ouverture (default_transaction_read_only = off)"),
    ("superutilisateur", "il est superutilisateur"),
    ("droit d'écriture", "il a un droit d'écriture sur : document"),
    ("membre d'un rôle", "il est membre d'un rôle : pg_read_all_data"),
])
def test_chaque_controle_refuse_seul(role_d_essai, monkeypatch, defaut, raison):
    """Un seul défaut à la fois ; le refus nomme ce contrôle, mot pour mot, et la connexion est fermée."""
    p = role_d_essai(defaut)
    ouvertes, requetes = [], []
    vrai_connect = pg.psycopg.connect

    def connect(**kw):
        cx = vrai_connect(**kw)
        ouvertes.append(cx)
        vrai_execute = cx.execute
        cx.execute = lambda sql, *a, **k: requetes.append(sql) or vrai_execute(sql, *a, **k)
        return cx
    monkeypatch.setattr(pg.psycopg, "connect", connect)
    with pytest.raises(pg.ErreurPG) as e:
        pg.ouvrir_lecteur(p)
    assert str(e.value) == (f"refus de lire comme « {p.utilisateur} » : {raison} ; une lecture de la vraie base passe "
                            "par un utilisateur qui ne peut que lire (décision 39).")
    assert p.mot_de_passe not in str(e.value)
    assert len(ouvertes) == 1 and ouvertes[0].closed
    # Aucune requête après le contrôle qui refuse : seulement les contrôles, jusqu'à celui-là.
    rang = [r for r, _, _ in pg.CONTROLES_LECTEUR].index(requetes[-1])
    assert requetes == [r for r, _, _ in pg.CONTROLES_LECTEUR][:rang + 1]
    assert rang == ["lecture seule levée", "superutilisateur", "droit d'écriture", "membre d'un rôle"].index(defaut)
