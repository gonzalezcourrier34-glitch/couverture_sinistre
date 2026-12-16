"""Après la vérification n° 10 : `lecteur` confiné à sa base (constat 4a) ; réglages qui empêchaient le contrôle
(constat 3).

Critères écrits avant le code (validés par Stéphane le 14 déc. 2026) :
- C1 : `bdd/serveur/001_lecteur_confine.sql` ne contient que les retraits de `CONNECT` (postgres, template1) et de
  `TEMPORARY` (postgres) à `PUBLIC` ;
- C2 : le script appliqué (par Stéphane), un rôle fait comme `lecteur` ne peut plus se connecter à `postgres` ni à
  `template1` ;
- C3 : septième contrôle : la connexion de lecture est refusée si le rôle peut se connecter à une autre base que la
  sienne, en nommant chaque base ; C3b : aucun refus à tort (base où l'on ne peut pas se connecter, base du rôle) ;
- C4 : la suite échoue, sans être sautée, si `PUBLIC` peut se connecter à `postgres` ou `template1` sur le serveur de
  test ;
- C5 : les bases jetables (`base_test`, base de `mot_de_passe_lecteur_essais`, base de `pg --comparer`) ne donnent pas
  `CONNECT` à `PUBLIC` dès leur création ; `TEMPORARY` leur reste, comme sur `couverture` ; chaque rôle jetable a
  `CONNECT` sur `base_test` seulement ;
- R1 : un réglage du rôle qui empêchait le contrôle (délais, bibliothèque à charger, encodage) est refusé par le
  contrôle des réglages, qui le nomme mot pour mot ;
- R2 : toute erreur PostgreSQL à l'ouverture de la connexion de lecture ou pendant un contrôle devient un refus de lire
  qui donne la raison de PostgreSQL, sans deviner de cause, sans mot de passe, sans l'erreur de psycopg attachée ; un
  mot de passe refusé garde son message ; `couverture pg` n'affiche plus « La base tourne-t-elle ? » ;
- R3 : la session rendue garde la lecture seule et le chemin `public`.
(C6 : sur la vraie base, lectures seulement, après le script de Stéphane ; pas de test ici.)

Tout se passe sur le serveur de test : le vrai `lecteur` et la vraie base ne sont jamais touchés."""

import dataclasses
import os
import re
import secrets
import subprocess
import sys
from pathlib import Path

import psycopg
import pytest
from conftest import PREFIXE_BASE_TEST

from couverture import migrations as mg
from couverture import pg, schema_base
from test_bdd_012 import MIGRATIONS, _migrer, _session, fabrique  # noqa: F401

RACINE = Path(__file__).resolve().parents[1]
SCRIPT = RACINE / "bdd" / "serveur" / "001_lecteur_confine.sql"
FIN = " ; une lecture de la vraie base passe par un utilisateur qui ne peut que lire (décision 39)."
DROITS_DE_PUBLIC = ("SELECT a.privilege_type FROM pg_database d, "
                    "aclexplode(coalesce(d.datacl, acldefault('d', d.datdba))) a "
                    "WHERE d.datname = %s AND a.grantee = 0 ORDER BY 1")


def _droits_de_public(cx: psycopg.Connection, base: str) -> list[str]:
    return [r[0] for r in cx.execute(DROITS_DE_PUBLIC, (base,))]


def _admin(base_test, base: str = "postgres") -> psycopg.Connection:
    cx = pg.ouvrir(dataclasses.replace(base_test, base=base))
    cx.autocommit = True
    return cx


# --- C1 : le script de serveur --------------------------------------------------------------------------------------

def test_c1_le_script_ne_fait_que_retirer_ces_droits():
    texte = SCRIPT.read_text(encoding="utf-8")
    ordres = [" ".join(o.split()) for o in re.sub(r"--[^\n]*", "", texte).split(";") if o.strip()]
    assert ordres == ["REVOKE CONNECT ON DATABASE postgres, template1 FROM PUBLIC",
                      "REVOKE TEMPORARY ON DATABASE postgres FROM PUBLIC"]


# --- C7 : bdd/serveur/ ne contient que les scripts attendus -----------------------------------------------------------
# Le serveur de test lance tout ce que ce dossier contient, à chaque démarrage (`docker-entrypoint-initdb.d`).

SCRIPTS_DE_SERVEUR = ["001_lecteur_confine.sql"]


def _scripts_en_trop_ou_absents(dossier: Path) -> tuple[list[str], list[str]]:
    presents = sorted(f.name for f in dossier.iterdir())
    return ([n for n in presents if n not in SCRIPTS_DE_SERVEUR],
            [n for n in SCRIPTS_DE_SERVEUR if n not in presents])


def test_c7_le_dossier_ne_contient_que_les_scripts_attendus():
    assert _scripts_en_trop_ou_absents(SCRIPT.parent) == ([], [])


def test_c7_temoin_un_fichier_en_plus_est_vu(tmp_path):
    copie = tmp_path / "serveur"
    copie.mkdir()
    for f in SCRIPT.parent.iterdir():
        (copie / f.name).write_bytes(f.read_bytes())
    (copie / "002_ajoute.sh").write_text("echo ajouté\n", encoding="utf-8")
    assert _scripts_en_trop_ou_absents(copie) == (["002_ajoute.sh"], [])


# --- C2 : le script appliqué, lecteur ne sort plus de sa base --------------------------------------------------------

def test_c2_serveur_de_test_confine(base_test):
    with _admin(base_test) as cx:
        assert _droits_de_public(cx, "postgres") == []
        assert _droits_de_public(cx, "template1") == []


@pytest.mark.parametrize("autre", ["postgres", "template1"])
def test_c2_un_role_fait_comme_lecteur_ne_se_connecte_pas_ailleurs(fabrique, autre):
    p = fabrique()
    with pytest.raises(psycopg.OperationalError, match=f'permission denied for database "{autre}"'):
        pg.ouvrir(dataclasses.replace(p, base=autre)).close()


# --- C3 : septième contrôle ---------------------------------------------------------------------------------------

@pytest.fixture
def autres_bases(base_test):
    """Fabrique de bases d'essai `couverture_test_<hex>` en plus de `base_test`, effacées à la fin."""
    noms = []

    def creer(public: bool = True, connexion_permise: bool = True) -> str:
        nom = PREFIXE_BASE_TEST + secrets.token_hex(4)
        with _admin(base_test) as cx:
            cx.execute(f'CREATE DATABASE "{nom}"')
            noms.append(nom)
            if not public:
                cx.execute(f'REVOKE CONNECT ON DATABASE "{nom}" FROM PUBLIC')
            if not connexion_permise:
                cx.execute(f'ALTER DATABASE "{nom}" WITH ALLOW_CONNECTIONS false')
        return nom

    yield creer
    with _admin(base_test) as cx:
        for nom in noms:
            cx.execute(f'DROP DATABASE IF EXISTS "{nom}" WITH (FORCE)')


def _requetes_puis_refus(p, monkeypatch) -> tuple[str, list[str], list[psycopg.Connection]]:
    requetes, ouvertes = [], []
    vrai_connect = pg.psycopg.connect

    def connect(**kw):
        cx = vrai_connect(**kw)
        ouvertes.append(cx)
        vrai_execute = cx.execute

        def execute(sql, *args, **kwargs):
            requetes.append(sql)
            return vrai_execute(sql, *args, **kwargs)
        cx.execute = execute
        return cx
    monkeypatch.setattr(pg.psycopg, "connect", connect)
    with pytest.raises(pg.ErreurPG) as e:
        pg.ouvrir_lecteur(p)
    return str(e.value), requetes, ouvertes


@pytest.mark.parametrize("par", ["PUBLIC", "le rôle seul"])
def test_c3_autre_base_refusee_et_nommee(fabrique, base_test, autres_bases, monkeypatch, par):
    """Témoin : avec le code d'avant, le rôle est accepté."""
    p = fabrique()
    autre = autres_bases(public=(par == "PUBLIC"))
    if par != "PUBLIC":
        with _admin(base_test) as cx:
            cx.execute(f'GRANT CONNECT ON DATABASE "{autre}" TO {p.utilisateur}')
    message, requetes, ouvertes = _requetes_puis_refus(p, monkeypatch)
    assert message == f'refus de lire comme « {p.utilisateur} » : il peut se connecter à une autre base : "{autre}"{FIN}'
    assert requetes[-1] == pg.CONTROLES_LECTEUR[-1][0]   # le dernier contrôle, et rien après
    assert len(ouvertes) == 1 and ouvertes[0].closed


def test_c3_chaque_autre_base_nommee(fabrique, autres_bases):
    p = fabrique()
    noms = sorted([autres_bases(), autres_bases()])
    with pytest.raises(pg.ErreurPG) as e:
        pg.ouvrir_lecteur(p)
    assert str(e.value) == (f"refus de lire comme « {p.utilisateur} » : il peut se connecter à une autre base : "
                            f'"{noms[0]}", "{noms[1]}"{FIN}')   # entre guillemets droits (vérification n° 11, D4)


def test_c3b_base_sans_connexion_possible_acceptee(fabrique, autres_bases, lecteur_essais):
    """`template0`, et une base d'essai où les connexions sont interdites même si `PUBLIC` y a `CONNECT` : pas de
    refus. La base du rôle n'est pas « une autre base »."""
    p = fabrique()
    autres_bases(connexion_permise=False)
    with pg.ouvrir_lecteur(p) as cx:
        assert cx.execute("SHOW transaction_read_only").fetchone()[0] == "on"
    pg.ouvrir_lecteur(lecteur_essais).close()


# --- C4 : un serveur de test non confiné fait échouer la suite --------------------------------------------------------

def test_c4_serveur_non_confine_fait_echouer_la_suite(base_test):
    """`CONNECT` rendu un moment à `PUBLIC` sur `template1` (serveur de test seulement, remis ensuite à l'état d'avant) :
    un test de base lancé à part échoue, sans être sauté, en nommant le script. Témoin : sans la vérification, il passe.
    """
    with _admin(base_test) as cx:
        avant = _droits_de_public(cx, "template1")
        donne = "CONNECT" not in avant
        if donne:
            cx.execute("GRANT CONNECT ON DATABASE template1 TO PUBLIC")
        try:
            env = {k: v for k, v in os.environ.items() if k != "COUVERTURE_TESTS_BASE_OBLIGATOIRE"}
            env["PYTHONIOENCODING"] = "utf-8"   # le second pytest écrit en UTF-8, comme on le lit (sinon cp1252 sous Windows)
            r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                                "tests/test_bdd_012.py::test_m4_l_administrateur_cree_encore_un_objet_large"],
                               cwd=RACINE, env=env, capture_output=True, text=True, encoding="utf-8", timeout=300)
        finally:
            if donne:
                cx.execute("REVOKE CONNECT ON DATABASE template1 FROM PUBLIC")
            assert _droits_de_public(cx, "template1") == avant
    assert r.returncode != 0, r.stdout[-500:]
    assert "skipped" not in r.stdout
    assert "bdd/serveur/001_lecteur_confine.sql" in r.stdout


# --- C5 : les bases jetables sans CONNECT pour PUBLIC -----------------------------------------------------------------

def test_c5_base_test_sans_connect_pour_public(base_test, roles_jetables):
    with _admin(base_test) as cx:
        assert _droits_de_public(cx, base_test.base) == ["TEMPORARY"]
    nom, _ = roles_jetables()
    with _admin(base_test) as cx:
        bases = [r[0] for r in cx.execute(
            "SELECT datname FROM pg_database WHERE datallowconn AND has_database_privilege(%s, oid, 'CONNECT') "
            "ORDER BY 1", (nom,))]
    assert bases == [base_test.base]


@pytest.fixture
def droits_des_bases_migrees(monkeypatch):
    """Relève les droits de `PUBLIC` sur chaque base que `migrations.migrer` reçoit, juste avant de migrer."""
    vus = {}
    vrai_migrer = mg.migrer

    def migrer(cx, *args, **kwargs):
        base = cx.execute("SELECT current_database()").fetchone()[0]
        vus[base] = _droits_de_public(cx, base)
        cx.rollback()
        return vrai_migrer(cx, *args, **kwargs)
    monkeypatch.setattr(mg, "migrer", migrer)
    return vus


def test_c5_base_de_la_comparaison_sans_connect_pour_public(base_test, lecteur_essais, droits_des_bases_migrees):
    _migrer(base_test, None, None)
    droits_des_bases_migrees.clear()
    assert schema_base.comparer(lecteur_essais, base_test, MIGRATIONS).conforme
    [(nom, droits)] = droits_des_bases_migrees.items()
    assert nom.startswith(schema_base.PREFIXE_JETABLE)
    assert droits == ["TEMPORARY"]


def test_c5_base_du_mot_de_passe_de_lecteur_sans_connect_pour_public(mot_de_passe_lecteur_essais,
                                                                    droits_des_bases_migrees):
    """La fixture refaite une fois (même rôle, même mot de passe de test) : sa base jetable, juste avant la migration."""
    import conftest
    assert conftest.mot_de_passe_lecteur_essais.__wrapped__() == mot_de_passe_lecteur_essais
    [(nom, droits)] = droits_des_bases_migrees.items()
    assert nom.startswith(PREFIXE_BASE_TEST)
    assert droits == ["TEMPORARY"]


# --- R1 : réglages qui empêchaient le contrôle ------------------------------------------------------------------------

EMPECHEMENTS = {
    "statement_timeout = 1": "statement_timeout=1",
    "transaction_timeout = 1": "transaction_timeout=1",
    "idle_in_transaction_session_timeout = 1": "idle_in_transaction_session_timeout=1",
    "local_preload_libraries = 'essai_inexistante'": "local_preload_libraries=essai_inexistante",
    "client_encoding = 'SQL_ASCII'": "client_encoding=SQL_ASCII",
}


@pytest.mark.parametrize("reglage", list(EMPECHEMENTS))
def test_r1_reglage_qui_empechait_le_controle_refuse_et_nomme(fabrique, reglage):
    """Témoins (code d'avant) : `QueryCanceled`, `TransactionTimeout`, `OperationalError` à la connexion, ou le
    réglage nommé sous la forme `b'…'`."""
    p = fabrique()
    with _session(p, levee=True) as cx:
        cx.execute(f"ALTER ROLE {p.utilisateur} SET {reglage}")
    with pytest.raises(pg.ErreurPG) as e:
        pg.ouvrir_lecteur(p)
    assert str(e.value) == (f"refus de lire comme « {p.utilisateur} » : ses réglages ne sont pas ceux de la migration "
                            f"011 : {EMPECHEMENTS[reglage]} (toutes les bases){FIN}")


# --- R2 : tout échec du contrôle devient un refus qui donne la raison de PostgreSQL ------------------------------------

P = pg.Parametres(hote="127.0.0.1", port=5433, utilisateur=pg.LECTEUR, base="couverture",
                  mot_de_passe="secret-de-test-r2")


def _echec_a_la_connexion(monkeypatch):
    def connect(**_):
        raise psycopg.OperationalError("connection failed: panne simulée par le test")
    monkeypatch.setattr(pg.psycopg, "connect", connect)


def test_r2_echec_a_l_ouverture(monkeypatch):
    _echec_a_la_connexion(monkeypatch)
    with pytest.raises(pg.ErreurPG) as e:
        pg.ouvrir_lecteur(P)
    assert str(e.value) == ("refus de lire comme « lecteur » : le contrôle n'a pas pu se faire : connection failed: "
                            f"panne simulée par le test{FIN}")
    assert e.value.__cause__ is None and e.value.__context__ is None
    assert P.mot_de_passe not in str(e.value)


def test_r2_echec_pendant_un_controle(fabrique, monkeypatch):
    p = fabrique()
    monkeypatch.setattr(pg, "CONTROLES_LECTEUR", (*pg.CONTROLES_LECTEUR[:2], ("SELECT 1/0", "", "{}")))
    with pytest.raises(pg.ErreurPG) as e:
        pg.ouvrir_lecteur(p)
    assert str(e.value) == (f"refus de lire comme « {p.utilisateur} » : le contrôle n'a pas pu se faire : division by "
                            f"zero{FIN}")
    assert e.value.__cause__ is None and e.value.__context__ is None
    assert p.mot_de_passe not in str(e.value)


def test_r2_mot_de_passe_refuse_garde_son_message(fabrique):
    p = dataclasses.replace(fabrique(), mot_de_passe="pas-le-bon-" + secrets.token_hex(4))
    with pytest.raises(pg.AuthentificationRefusee) as e:
        pg.ouvrir_lecteur(p)
    assert "le contrôle n'a pas pu se faire" not in str(e.value)


@pytest.mark.parametrize("options", [(), ("--etat",), ("--migrer",)])
def test_r2_la_commande_ne_devine_pas(monkeypatch, capsys, options):
    """`couverture pg` donne la raison de PostgreSQL, sans « La base tourne-t-elle ? », en lecture comme pour
    `--migrer`."""
    import argparse

    from couverture.cli import pg as cli_pg
    monkeypatch.setenv("COUVERTURE_PG_MOT_DE_PASSE", "secret-ecrit-r2")
    monkeypatch.setenv("COUVERTURE_PG_LECTEUR_MOT_DE_PASSE", "secret-lu-r2")
    _echec_a_la_connexion(monkeypatch)
    a = argparse.Namespace(etat="--etat" in options, comparer=False, migrer="--migrer" in options)
    assert cli_pg.executer(a, None, None) == 1
    sortie = capsys.readouterr()
    assert "connection failed: panne simulée par le test" in sortie.err
    assert "tourne-t-elle" not in sortie.out + sortie.err
    assert "secret-" not in sortie.out + sortie.err


# --- R3 : la session rendue ---------------------------------------------------------------------------------------

def test_r3_session_rendue_en_lecture_seule_sur_public(fabrique):
    with pg.ouvrir_lecteur(fabrique()) as cx:
        assert cx.execute("SHOW transaction_read_only").fetchone()[0] == "on"
        assert cx.execute("SHOW search_path").fetchone()[0] == pg.CHEMIN_DE_LECTURE
