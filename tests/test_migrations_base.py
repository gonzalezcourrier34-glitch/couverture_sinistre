"""Migrations sur une vraie base PostgreSQL, toujours une base jetable `couverture_test_…` (fixture `base_test` de
conftest.py), jamais la vraie base. Sautés si le serveur ne répond pas."""

from pathlib import Path

import pytest

from conftest import verifier_nom_base_test
from couverture import migrations as mg
from couverture import pg

MIGRATIONS = Path(__file__).resolve().parents[1] / "bdd" / "migrations"


def ecrire(dossier, nom, texte):
    (dossier / nom).write_text(texte, encoding="utf-8")


def table_existe(cx, nom) -> bool:
    return cx.execute("SELECT to_regclass(%s)", (nom,)).fetchone()[0] is not None


@pytest.mark.parametrize("nom", ["couverture", "couverture_test_", "autre_base", "postgres", "couverture_testx"])
def test_garde_refuse_les_bases_qui_ne_sont_pas_de_test(nom):
    with pytest.raises(RuntimeError, match="refus de tester"):
        verifier_nom_base_test(nom)


def test_garde_accepte_une_base_de_test():
    verifier_nom_base_test("couverture_test_1a2b3c4d")


def test_etat_ne_cree_pas_la_table_de_suivi(base_test, tmp_path):
    ecrire(tmp_path, "000_a.sql", "CREATE TABLE a (x int);\n")
    with pg.ouvrir(base_test) as cx:
        e = mg.etat(cx, tmp_path)
        assert not e.suivi_present
        assert [m.numero for m in e.en_attente] == [0]
        assert not table_existe(cx, mg.TABLE_SUIVI)


def test_migrer_puis_rien_a_faire(base_test, tmp_path):
    ecrire(tmp_path, "000_a.sql", "CREATE TABLE a (x int);\n")
    ecrire(tmp_path, "001_b.sql", "INSERT INTO a VALUES (1);\nINSERT INTO a VALUES (2);\n")
    with pg.ouvrir(base_test) as cx:
        faites = mg.migrer(cx, tmp_path, rapporter=lambda _: None)
        assert [m.numero for m in faites] == [0, 1]
        assert cx.execute("SELECT count(*) FROM a").fetchone()[0] == 2
        cx.commit()  # le SELECT a ouvert une transaction : la fermer avant de migrer à nouveau
        e = mg.etat(cx, tmp_path)
        assert [a.numero for a in e.appliquees] == [0, 1] and e.en_attente == [] and e.problemes == []
        assert all(a.appliquee_le is not None for a in e.appliquees)
        assert mg.migrer(cx, tmp_path, rapporter=lambda _: None) == []


def test_migration_en_erreur_ne_laisse_aucune_trace(base_test, tmp_path):
    ecrire(tmp_path, "000_a.sql", "CREATE TABLE a (x int);\n")
    ecrire(tmp_path, "001_b.sql", "CREATE TABLE b (x int);\nSELECT * FROM table_inexistante;\n")
    ecrire(tmp_path, "002_c.sql", "CREATE TABLE c (x int);\n")
    with pg.ouvrir(base_test) as cx:
        with pytest.raises(mg.ErreurMigration, match="échec de 001_b.sql"):
            mg.migrer(cx, tmp_path, rapporter=lambda _: None)
        assert table_existe(cx, "a")
        assert not table_existe(cx, "b")      # annulée en entier, malgré le CREATE TABLE réussi
        assert not table_existe(cx, "c")      # la suivante n'a pas été tentée
        e = mg.etat(cx, tmp_path)
        assert [a.numero for a in e.appliquees] == [0]
        assert [m.numero for m in e.en_attente] == [1, 2]


def test_migration_appliquee_modifiee_refusee(base_test, tmp_path):
    ecrire(tmp_path, "000_a.sql", "CREATE TABLE a (x int);\n")
    with pg.ouvrir(base_test) as cx:
        mg.migrer(cx, tmp_path, rapporter=lambda _: None)
        ecrire(tmp_path, "000_a.sql", "CREATE TABLE a (x bigint);\n")
        ecrire(tmp_path, "001_b.sql", "CREATE TABLE b (x int);\n")
        with pytest.raises(mg.ErreurMigration, match="000_a.sql a été modifiée"):
            mg.migrer(cx, tmp_path, rapporter=lambda _: None)
        assert not table_existe(cx, "b")      # rien n'a été appliqué
        assert mg.etat(cx, tmp_path).problemes


def test_migrer_refuse_une_transaction_en_cours(base_test, tmp_path):
    ecrire(tmp_path, "000_a.sql", "CREATE TABLE a (x int);\n")
    with pg.ouvrir(base_test) as cx:
        cx.execute("SELECT 1")  # ouvre une transaction (connexion sans autocommit)
        with pytest.raises(mg.ErreurMigration, match="transaction est en cours"):
            mg.migrer(cx, tmp_path, rapporter=lambda _: None)


def test_fin_de_ligne_windows_pas_une_modification(base_test, tmp_path):
    (tmp_path / "000_a.sql").write_bytes(b"CREATE TABLE a (x int);\n")
    with pg.ouvrir(base_test) as cx:
        mg.migrer(cx, tmp_path, rapporter=lambda _: None)
        (tmp_path / "000_a.sql").write_bytes(b"\xef\xbb\xbfCREATE TABLE a (x int);\r\n")
        assert mg.etat(cx, tmp_path).problemes == []


def test_migration_000_active_pgvector(base_test):
    with pg.ouvrir(base_test) as cx:
        assert pg.vecteur_active(cx) is None
    with pytest.raises(pg.ErreurPG, match="--migrer"):
        pg.connecter(base_test)
    with pg.ouvrir(base_test) as cx:
        faites = mg.migrer(cx, MIGRATIONS, rapporter=lambda _: None)
        assert faites[0].chemin.name == "000_vector.sql"
    with pg.connecter(base_test) as cx:
        assert pg.vecteur_active(cx) is not None
        assert cx.execute("SELECT '[1,2,3]'::vector <-> '[1,2,4]'::vector").fetchone()[0] == pytest.approx(1.0)


def test_000_sans_effet_si_vector_deja_actif(base_test):
    """Cas de la vraie base, où l'extension a été activée avant les migrations."""
    with pg.ouvrir(base_test) as cx:
        cx.execute("CREATE EXTENSION vector")
        cx.commit()
        faites = mg.migrer(cx, MIGRATIONS, rapporter=lambda _: None)
        assert [m.numero for m in faites][:1] == [0]
