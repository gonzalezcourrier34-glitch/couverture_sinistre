"""`couverture pg --comparer` (schema_base) : la structure d'une base comparée à celle de ses migrations.

Une base jetable de test joue le rôle de la vraie base ; la comparaison crée à son tour sa propre base jetable."""

from pathlib import Path

import psycopg
import pytest

from couverture import migrations as mg
from couverture import pg, schema_base

MIGRATIONS = Path(__file__).resolve().parents[1] / "bdd" / "migrations"


def migrer_jusqu_a(p, dernier: int, tmp_path) -> None:
    """Applique à la base `p` les migrations 000 à `dernier`, comme une vraie base en retard."""
    for m in mg.lister(MIGRATIONS):
        if m.numero <= dernier:
            (tmp_path / m.chemin.name).write_bytes(m.chemin.read_bytes())
    with pg.ouvrir(p) as cx:
        mg.migrer(cx, tmp_path, rapporter=lambda _: None)


def executer(p, sql: str) -> None:
    with pg.ouvrir(p) as cx:
        cx.autocommit = True
        cx.execute(sql)


def bases_jetables_restantes(p) -> list[str]:
    import dataclasses
    with pg.ouvrir(dataclasses.replace(p, base="postgres")) as cx:
        return [n for (n,) in cx.execute("SELECT datname FROM pg_database WHERE datname LIKE %s",
                                          (schema_base.PREFIXE_JETABLE + "%",)).fetchall()]


def test_base_a_jour_conforme(base_test, tmp_path):
    migrer_jusqu_a(base_test, 999, tmp_path)
    c = schema_base.comparer(base_test, base_test, MIGRATIONS)
    assert c.conforme and c.ecarts == [] and c.en_attente == []
    assert c.nombres["colonne"] > 100 and c.nombres["déclencheur"] > 10 and c.nombres["vue"] >= 3
    assert bases_jetables_restantes(base_test) == []


def test_base_en_retard_conforme_a_ses_migrations(base_test, tmp_path):
    """Une base arrêtée à 005 est comparée à 000-005, pas à SCHEMA.md : pas d'écart pour ce qui manque après 005."""
    migrer_jusqu_a(base_test, 5, tmp_path)
    c = schema_base.comparer(base_test, base_test, MIGRATIONS)
    assert c.conforme
    assert [a.numero for a in c.appliquees] == [0, 1, 2, 3, 4, 5]
    assert [f.numero for f in c.en_attente] == [n for n in range(6, len(mg.lister(MIGRATIONS)))]


def test_base_vide_conforme(base_test):
    c = schema_base.comparer(base_test, base_test, MIGRATIONS)
    assert c.conforme and c.appliquees == [] and not c.ecarts


@pytest.mark.parametrize("retouche, attendu", [
    ("ALTER TABLE document ADD COLUMN remarque text",
     "colonne document.remarque : dans la vraie base, mais créé par aucune migration"),
    ("ALTER TABLE document ALTER COLUMN nom_fichier DROP NOT NULL", "colonne document.nom_fichier : « text"),
    ("DROP INDEX lecture_document_id", "index lecture.lecture_document_id : absent de la vraie base"),
    ("ALTER TABLE document DROP CONSTRAINT document_nb_pages_check",
     "contrainte document.document_nb_pages_check : absent de la vraie base"),
    ("CREATE VIEW a_la_main AS SELECT 1 AS un", "vue a_la_main : dans la vraie base"),
    ("ALTER TABLE page DISABLE TRIGGER page_figee", "déclencheur page.page_figee : «"),
    ("CREATE OR REPLACE FUNCTION refuser_vidage() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RETURN NULL; END $$",
     "fonction refuser_vidage() : «"),
])
def test_retouche_a_la_main_detectee(base_test, tmp_path, retouche, attendu):
    migrer_jusqu_a(base_test, 999, tmp_path)
    executer(base_test, retouche)
    c = schema_base.comparer(base_test, base_test, MIGRATIONS)
    assert not c.conforme
    assert any(e.startswith(attendu) for e in c.ecarts), c.ecarts


def test_migration_appliquee_modifiee_rien_compare(base_test, tmp_path):
    migrer_jusqu_a(base_test, 2, tmp_path)
    executer(base_test, f"UPDATE {mg.TABLE_SUIVI} SET empreinte = repeat('0', 64) WHERE numero = 1")
    c = schema_base.comparer(base_test, base_test, MIGRATIONS)
    assert not c.conforme and c.ecarts == [] and c.nombres == {}
    assert any("a été modifiée" in p for p in c.problemes)


def test_la_vraie_base_n_est_que_lue(base_test):
    with schema_base.ouvrir_en_lecture(base_test) as cx:
        with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
            cx.execute("CREATE TABLE interdite (x int)")


@pytest.mark.parametrize("ecriture", [
    pg.Parametres("127.0.0.1", 5433, "couverture", "autre", "x"),
    pg.Parametres("127.0.0.1", 5440, "couverture", "couverture", "x"),
    pg.Parametres("ailleurs", 5433, "couverture", "couverture", "x"),
])
def test_lecture_et_ecriture_doivent_viser_la_meme_base(ecriture, monkeypatch):
    """La base lue (comme `lecteur`) et la base jetable (créée comme `couverture`) sont sur le même serveur : des
    paramètres qui visent un autre serveur ou une autre base sont refusés avant toute connexion."""
    def interdit(*_, **__):
        raise AssertionError("aucune connexion ne doit être tentée")
    monkeypatch.setattr(pg, "ouvrir", interdit)
    lecture = pg.Parametres("127.0.0.1", 5433, "lecteur", "couverture", "y")
    with pytest.raises(pg.ErreurPG, match="même serveur et la même base"):
        schema_base.comparer(lecture, ecriture, MIGRATIONS)


def test_base_jetable_effacee_meme_en_cas_d_echec(base_test, tmp_path, monkeypatch):
    def echec(*_, **__):
        raise mg.ErreurMigration("échec simulé")
    monkeypatch.setattr(mg, "migrer", echec)
    with pytest.raises(mg.ErreurMigration, match="échec simulé"):
        schema_base.comparer(base_test, base_test, MIGRATIONS)
    assert bases_jetables_restantes(base_test) == []
