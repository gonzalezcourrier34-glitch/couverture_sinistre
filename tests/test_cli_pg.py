"""`couverture pg` et le tableau de bord : quel utilisateur se connecte à la vraie base (bdd/SCHEMA.md, décision 39).

Aucune base : la connexion est interceptée. On relève l'utilisateur demandé, puis on arrête la commande par une
erreur PostgreSQL simulée. Toute lecture de la vraie base passe par `lecteur` ; seul `--migrer` passe par
`couverture` ; `--comparer` lit comme `lecteur` et crée la base jetable comme `couverture`. Sans le mot de passe de
`lecteur`, une commande qui lit s'arrête sans aucune tentative de connexion : jamais de repli."""

import argparse
import subprocess

import psycopg
import pytest

from couverture import pg, schema_base
from couverture import tableau as tb
from couverture.cli import pg as cli_pg

VARIABLES = ("COUVERTURE_PG_HOTE", "COUVERTURE_PG_PORT", "COUVERTURE_PG_BASE", "COUVERTURE_PG_UTILISATEUR",
             "COUVERTURE_PG_MOT_DE_PASSE", "COUVERTURE_PG_LECTEUR", "COUVERTURE_PG_LECTEUR_MOT_DE_PASSE")
ECRIT = "secret-ecrit-123"
LU = "secret-lu-456"


@pytest.fixture
def env(monkeypatch):
    """Les deux mots de passe présents, rien d'autre venu du poste."""
    for v in VARIABLES:
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("COUVERTURE_PG_MOT_DE_PASSE", ECRIT)
    monkeypatch.setenv("COUVERTURE_PG_LECTEUR_MOT_DE_PASSE", LU)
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


def test_comparer_lit_comme_lecteur_et_cree_comme_couverture(env, monkeypatch, capsys):
    recu = []

    def comparer(lecture, ecriture, *_):
        recu.append((lecture.utilisateur, lecture.mot_de_passe, ecriture.utilisateur, ecriture.mot_de_passe))
        raise psycopg.OperationalError("arrêt du test")
    monkeypatch.setattr(schema_base, "comparer", comparer)
    assert lancer("--comparer") == 1
    assert recu == [("lecteur", LU, "couverture", ECRIT)]
    sortie = capsys.readouterr().out
    assert "Base       : lecteur@" in sortie and "Jetable    : couverture@" in sortie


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
    assert recu == [("lecteur", "couverture")]
    assert (base.etat, base.detail) == ("non vérifié", "base injoignable (OperationalError)")


def test_tableau_dit_la_vraie_raison_sans_repli(env, connexions, garde_fous_sans_architecture):
    env.delenv("COUVERTURE_PG_LECTEUR_MOT_DE_PASSE")
    base = tb.garde_fous()[-1]
    assert connexions == []
    assert base.etat == "non vérifié"
    assert "COUVERTURE_PG_LECTEUR_MOT_DE_PASSE manque" in base.detail and ECRIT not in base.detail
