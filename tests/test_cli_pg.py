"""`couverture pg` et le tableau de bord : quel utilisateur se connecte à la vraie base (bdd/SCHEMA.md, décision 39).

Aucune base : la connexion est interceptée. On relève l'utilisateur demandé, puis on arrête la commande par une
erreur PostgreSQL simulée. Toute lecture de la vraie base passe par `lecteur` ; seul `--migrer` passe par
`couverture` ; `--comparer` lit comme `lecteur` et crée la base jetable sur le serveur de test séparé. Sans le mot de passe de
`lecteur`, une commande qui lit s'arrête sans aucune tentative de connexion : jamais de repli."""

import argparse
import subprocess

import psycopg
import pytest

from couverture import pg, schema_base
from couverture import tableau as tb
from couverture.cli import pg as cli_pg

VARIABLES = ("COUVERTURE_PG_HOTE", "COUVERTURE_PG_PORT", "COUVERTURE_PG_BASE", "COUVERTURE_PG_UTILISATEUR",
             "COUVERTURE_PG_MOT_DE_PASSE", "COUVERTURE_PG_LECTEUR_MOT_DE_PASSE",
             "COUVERTURE_PG_LECTEUR",   # ancienne variable, ignorée : retirée pour que le poste n'influe pas
             "COUVERTURE_PG_ESSAIS_HOTE", "COUVERTURE_PG_ESSAIS_PORT", "COUVERTURE_PG_ESSAIS_UTILISATEUR",
             "COUVERTURE_PG_ESSAIS_MOT_DE_PASSE", "COUVERTURE_PG_ESSAIS_LECTEUR_MOT_DE_PASSE")
ECRIT = "secret-ecrit-123"
LU = "secret-lu-456"
ESSAIS = "secret-essais-789"


@pytest.fixture
def env(monkeypatch):
    """Les trois mots de passe présents (`couverture`, `lecteur`, serveur de test), rien d'autre venu du poste."""
    for v in VARIABLES:
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("COUVERTURE_PG_MOT_DE_PASSE", ECRIT)
    monkeypatch.setenv("COUVERTURE_PG_LECTEUR_MOT_DE_PASSE", LU)
    monkeypatch.setenv("COUVERTURE_PG_ESSAIS_MOT_DE_PASSE", ESSAIS)
    return monkeypatch


@pytest.fixture
def connexions(monkeypatch):
    """Relève (utilisateur, mot de passe, base) de chaque tentative de connexion, puis la fait échouer."""
    vues = []

    def connect(**kw):
        vues.append((kw["user"], kw["password"], kw["dbname"]))
        raise psycopg.OperationalError("connexion interceptée par le test")
    monkeypatch.setattr(pg.psycopg, "connect", connect)
    return vues


def lancer(*options):
    a = argparse.Namespace(etat="--etat" in options, comparer="--comparer" in options, migrer="--migrer" in options)
    return cli_pg.executer(a, None, None)


@pytest.mark.parametrize("options", [(), ("--etat",)])
def test_lire_passe_par_lecteur(env, connexions, capsys, options):
    assert lancer(*options) == 1   # arrêtée par l'erreur simulée
    assert connexions == [("lecteur", LU, "couverture")]
    sortie = capsys.readouterr()
    assert "Base       : lecteur@127.0.0.1:5433/couverture" in sortie.out
    assert LU not in sortie.out + sortie.err and ECRIT not in sortie.out + sortie.err


def test_migrer_passe_par_couverture(env, connexions, capsys):
    assert lancer("--migrer") == 1
    assert connexions == [("couverture", ECRIT, "couverture")]
    assert "Base       : couverture@" in capsys.readouterr().out


@pytest.mark.parametrize("options", [(), ("--etat",), ("--comparer",)])
def test_sans_mot_de_passe_de_lecteur_aucune_connexion(env, connexions, capsys, options):
    """Le mot de passe de `couverture` est là ; celui de `lecteur` manque : arrêt, sans repli ni tentative."""
    env.delenv("COUVERTURE_PG_LECTEUR_MOT_DE_PASSE")
    assert lancer(*options) == 1
    assert connexions == []
    assert "COUVERTURE_PG_LECTEUR_MOT_DE_PASSE manque" in capsys.readouterr().err


@pytest.mark.parametrize("options", [(), ("--etat",), ("--comparer",)])
def test_lecteur_regle_sur_couverture_ignore(env, connexions, options):
    """Le cas A de la vérification n° 5 : écrivain renommé, `COUVERTURE_PG_LECTEUR=couverture` et le mot de passe de
    `couverture` à la place de celui de `lecteur`. La variable n'existe plus : la connexion est demandée pour `lecteur`
    (et le serveur refuserait ce mot de passe)."""
    env.setenv("COUVERTURE_PG_UTILISATEUR", "autre")
    env.setenv("COUVERTURE_PG_LECTEUR", "couverture")
    env.setenv("COUVERTURE_PG_LECTEUR_MOT_DE_PASSE", ECRIT)
    assert lancer(*options) == 1
    assert connexions[0] == ("lecteur", ECRIT, "couverture")
    assert all(u != "couverture" or b != "couverture" for u, _, b in connexions)


@pytest.fixture
def authentification_refusee(monkeypatch):
    """Le serveur refuse le mot de passe (message de PostgreSQL pour 28P01)."""
    vues = []

    def connect(**kw):
        vues.append(kw["user"])
        raise psycopg.OperationalError('connection failed: connection to server at "127.0.0.1", port 5433 failed: '
                                       f'FATAL:  password authentication failed for user "{kw["user"]}"')
    monkeypatch.setattr(pg.psycopg, "connect", connect)
    return vues


@pytest.mark.parametrize("options", [(), ("--etat",), ("--comparer",)])
def test_mot_de_passe_de_lecteur_refuse_dit_sa_vraie_raison(env, authentification_refusee, capsys, options):
    """Vérification n° 5, constat F : la vraie raison, sans « La base tourne-t-elle ? »."""
    assert lancer(*options) == 1
    assert authentification_refusee == ["lecteur"]
    sortie = capsys.readouterr()
    assert sortie.err == ("authentification refusée pour `lecteur` : mot de passe faux, ou droit de connexion absent "
                          "(COUVERTURE_PG_LECTEUR_MOT_DE_PASSE)\n")
    assert LU not in sortie.out + sortie.err


def test_tableau_mot_de_passe_de_lecteur_refuse(env, authentification_refusee, garde_fous_sans_architecture):
    base = tb.garde_fous()[-1]
    assert (base.etat, base.detail) == ("non vérifié", "authentification refusée (lecteur)")
    assert authentification_refusee == ["lecteur"]


def test_comparer_lit_comme_lecteur_et_cree_sur_le_serveur_de_test(env, monkeypatch, capsys):
    recu = []

    def comparer(lecture, ecriture, *_):
        recu.append((lecture.utilisateur, lecture.mot_de_passe, ecriture.utilisateur, ecriture.mot_de_passe))
        raise psycopg.OperationalError("arrêt du test")
    monkeypatch.setattr(schema_base, "comparer", comparer)
    assert lancer("--comparer") == 1
    assert recu == [("lecteur", LU, "essais", ESSAIS)]
    sortie = capsys.readouterr().out
    assert "Base       : lecteur@127.0.0.1:5433/couverture" in sortie
    assert "Jetable    : essais@127.0.0.1:5434 (base couverture_comparaison_…, créée puis effacée)" in sortie
    assert ESSAIS not in sortie


def test_comparer_sans_serveur_de_test_aucune_connexion(env, connexions, capsys):
    """Erreur n° 14 : sans réglages du serveur de test, la comparaison s'arrête avant toute connexion ; jamais de
    base jetable sur le serveur de la vraie base."""
    env.delenv("COUVERTURE_PG_ESSAIS_MOT_DE_PASSE")
    assert lancer("--comparer") == 1
    assert connexions == []
    assert "COUVERTURE_PG_ESSAIS_MOT_DE_PASSE manque" in capsys.readouterr().err


def test_tableau_sans_serveur_de_test(env, connexions, garde_fous_sans_architecture):
    env.delenv("COUVERTURE_PG_ESSAIS_MOT_DE_PASSE")
    base = tb.garde_fous()[-1]
    assert connexions == []
    assert base.etat == "non vérifié" and base.detail.startswith("COUVERTURE_PG_ESSAIS_MOT_DE_PASSE manque")


def test_comparer_lit_vraiment_comme_lecteur(env, connexions):
    """Sans remplacer `comparer` : la première connexion, celle qui lit la vraie base, est celle de `lecteur`."""
    assert lancer("--comparer") == 1
    assert connexions[0] == ("lecteur", LU, "couverture")


@pytest.fixture
def garde_fous_sans_architecture(monkeypatch):
    monkeypatch.setattr(tb.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0))


def test_tableau_lit_comme_lecteur(env, monkeypatch, garde_fous_sans_architecture):
    recu = []

    def comparer(lecture, ecriture, *_):
        recu.append((lecture.utilisateur, ecriture.utilisateur))
        raise psycopg.OperationalError("arrêt du test")
    monkeypatch.setattr(schema_base, "comparer", comparer)
    base = tb.garde_fous()[-1]
    assert recu == [("lecteur", "essais")]
    assert (base.etat, base.detail) == ("non vérifié", "base injoignable (OperationalError)")


def test_tableau_dit_la_vraie_raison_sans_repli(env, connexions, garde_fous_sans_architecture):
    env.delenv("COUVERTURE_PG_LECTEUR_MOT_DE_PASSE")
    base = tb.garde_fous()[-1]
    assert connexions == []
    assert base.etat == "non vérifié"
    assert "COUVERTURE_PG_LECTEUR_MOT_DE_PASSE manque" in base.detail and ECRIT not in base.detail


def test_comparer_regle_generale_violee_non_conforme(env, monkeypatch, capsys):
    """Une base identique à ses migrations qui viole une règle générale de SCHEMA.md : « non conforme », code 1."""
    def comparer(*_):
        return schema_base.Comparaison(regles=["lecture → bloc (x) : cascade depuis un parent que `bloc_en_cascade`"
                                               " n'accepte pas (page) (règle générale de SCHEMA.md)"])
    monkeypatch.setattr(schema_base, "comparer", comparer)
    assert lancer("--comparer") == 1
    sortie = capsys.readouterr().out
    assert "! lecture → bloc (x) : cascade depuis un parent" in sortie
    assert "1 règle(s) générale(s) de SCHEMA.md violée(s) par la base : non conforme." in sortie
    assert "Conforme" not in sortie
