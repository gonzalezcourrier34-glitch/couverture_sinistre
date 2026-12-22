"""Erreur n° 60 : les connexions SQLite se ferment, et seules les commandes qui s'en servent ouvrent la base de la v4.

Le garde de `conftest.py` vérifie, pour toute la suite, qu'aucune connexion ne reste ouverte ; ces tests vérifient la
fonction `ouvrir` elle-même et le critère S6."""
import sqlite3

import pytest

from couverture import cli
from couverture.contrat.base import Base
from couverture.sqlite import ouvrir


def test_ouvrir_valide_puis_ferme(tmp_path):
    chemin = tmp_path / "b.sqlite"
    with ouvrir(chemin) as cx:
        cx.execute("CREATE TABLE t (x)")
        cx.execute("INSERT INTO t VALUES (1)")
    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        cx.execute("SELECT 1")                       # fermée à la sortie du bloc
    with ouvrir(chemin) as cx:
        assert cx.execute("SELECT x FROM t").fetchall() == [(1,)]   # et la transaction a été validée


def test_ouvrir_annule_puis_ferme_en_cas_d_erreur(tmp_path):
    chemin = tmp_path / "b.sqlite"
    with ouvrir(chemin) as cx:
        cx.execute("CREATE TABLE t (x)")
    with pytest.raises(RuntimeError), ouvrir(chemin) as cx:
        cx.execute("INSERT INTO t VALUES (1)")
        raise RuntimeError("en plein bloc")
    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        cx.execute("SELECT 1")
    with ouvrir(chemin) as cx:
        assert cx.execute("SELECT count(*) FROM t").fetchone() == (0,)


def test_ouvrir_en_lecture_seule_ne_cree_rien(tmp_path):
    chemin = tmp_path / "absente.sqlite"
    with pytest.raises(sqlite3.OperationalError), ouvrir(chemin, lecture_seule=True):
        pass
    assert not chemin.exists()


def test_creer_une_base_ne_touche_pas_au_disque(tmp_path):
    chemin = tmp_path / "sous" / "base.sqlite"
    base = Base(chemin)
    assert not chemin.parent.exists()
    assert base.contrats() == [] and chemin.exists()    # créée à la première opération, avec ses tables


@pytest.mark.parametrize("commande", [["versions"], ["noms", "{fichier}"]])
def test_les_commandes_qui_ne_s_en_servent_pas_n_ouvrent_pas_la_base(tmp_path, monkeypatch, commande):
    """S6 : `versions` et `noms` ne créent ni n'ouvrent la base SQLite de la v4 (`pg` non plus : comme elles, elle
    reçoit une `Base` sans jamais s'en servir, et créer une `Base` ne touche pas au disque)."""
    fichier = tmp_path / "texte.txt"
    fichier.write_text("Rien à signaler.\n", encoding="utf-8")
    liste = tmp_path / "noms.faux.json"
    liste.write_text('{"detecter": {"assureur-z-habitation-2025": ["Zorglub"]}}', encoding="utf-8")
    monkeypatch.setenv("COUVERTURE_NOMS", str(liste))
    donnees = tmp_path / "donnees"
    donnees.mkdir()
    cli.main(["--donnees", str(donnees), *[x.format(fichier=fichier) for x in commande]])
    assert not (donnees / "base.sqlite").exists()


def test_une_commande_qui_s_en_sert_ouvre_la_base(tmp_path):
    cli.main(["--donnees", str(tmp_path), "contrats"])
    assert (tmp_path / "base.sqlite").exists()
