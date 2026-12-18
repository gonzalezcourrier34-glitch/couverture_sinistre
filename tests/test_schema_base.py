"""`couverture pg --comparer` (schema_base) : la structure d'une base comparée à celle de ses migrations.

Une base jetable du serveur de test joue le rôle de la vraie base ; elle est lue comme `lecteur` (`pg.ouvrir_lecteur`
et ses contrôles, comme la vraie base), et la comparaison crée à son tour sa propre base jetable sur le même serveur de
test (erreur n° 14). Le mot de passe de `lecteur` est celui du serveur de test (`lecteur_essais`, conftest) ; sans lui,
les tests qui lisent sont sautés, ou échouent avec `COUVERTURE_TESTS_BASE_OBLIGATOIRE=1`."""

from pathlib import Path

import psycopg
import pytest

from couverture import migrations as mg
from couverture import pg, schema_base

MIGRATIONS = Path(__file__).resolve().parents[1] / "bdd" / "migrations"


@pytest.fixture
def lecture(base_test, lecteur_essais):
    """Les paramètres de `lecteur` pour la base jetable `base_test` (serveur de test).

    `lecteur` reçoit le droit de se connecter à cette base, celui que la 011 lui donne sur sa base (`GRANT CONNECT ON
    DATABASE … TO lecteur`, `bdd/migrations/011_lecteur.sql`) : `PUBLIC` ne l'a plus (critère C5 de la vérification
    n° 10), et une base pas encore migrée jusqu'à 011 ne le donne pas encore. Aucun autre droit n'est donné ici."""
    executer(base_test, f'GRANT CONNECT ON DATABASE "{base_test.base}" TO lecteur')
    return lecteur_essais


def migrer_jusqu_a(p, dernier: int, tmp_path) -> None:
    """Applique à la base `p` les migrations 000 à `dernier`, comme une vraie base en retard. Avant 011, `lecteur`
    n'a encore aucun droit sur ces tables : on lui donne celui de les lire, comme le fera 011."""
    for m in mg.lister(MIGRATIONS):
        if m.numero <= dernier:
            (tmp_path / m.chemin.name).write_bytes(m.chemin.read_bytes())
    with pg.ouvrir(p) as cx:
        mg.migrer(cx, tmp_path, rapporter=lambda _: None)
        if dernier < 11:
            cx.execute("GRANT SELECT ON ALL TABLES IN SCHEMA public TO lecteur")
            cx.commit()


def executer(p, sql: str) -> None:
    with pg.ouvrir(p) as cx:
        cx.autocommit = True
        cx.execute(sql)


def bases_jetables_restantes(p) -> list[str]:
    import dataclasses
    with pg.ouvrir(dataclasses.replace(p, base="postgres")) as cx:
        return [n for (n,) in cx.execute("SELECT datname FROM pg_database WHERE datname LIKE %s",
                                          (schema_base.PREFIXE_JETABLE + "%",)).fetchall()]


def test_base_a_jour_conforme(base_test, lecture, tmp_path):
    migrer_jusqu_a(base_test, 999, tmp_path)
    c = schema_base.comparer(lecture, base_test, MIGRATIONS)
    assert c.conforme and c.ecarts == [] and c.en_attente == []
    assert c.nombres["colonne"] > 100 and c.nombres["déclencheur"] > 10 and c.nombres["vue"] >= 3
    assert bases_jetables_restantes(base_test) == []


def test_base_en_retard_conforme_a_ses_migrations(base_test, lecture, tmp_path):
    """Une base arrêtée à 005 est comparée à 000-005, pas à SCHEMA.md : pas d'écart pour ce qui manque après 005."""
    migrer_jusqu_a(base_test, 5, tmp_path)
    c = schema_base.comparer(lecture, base_test, MIGRATIONS)
    assert c.conforme
    assert [a.numero for a in c.appliquees] == [0, 1, 2, 3, 4, 5]
    assert [f.numero for f in c.en_attente] == [n for n in range(6, len(mg.lister(MIGRATIONS)))]


def test_base_vide_conforme(base_test, lecture):
    c = schema_base.comparer(lecture, base_test, MIGRATIONS)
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
def test_retouche_a_la_main_detectee(base_test, lecture, tmp_path, retouche, attendu):
    migrer_jusqu_a(base_test, 999, tmp_path)
    executer(base_test, retouche)
    c = schema_base.comparer(lecture, base_test, MIGRATIONS)
    assert not c.conforme
    assert any(e.startswith(attendu) for e in c.ecarts), c.ecarts


def test_migration_appliquee_modifiee_rien_compare(base_test, lecture, tmp_path):
    migrer_jusqu_a(base_test, 2, tmp_path)
    executer(base_test, f"UPDATE {mg.TABLE_SUIVI} SET empreinte = repeat('0', 64) WHERE numero = 1")
    c = schema_base.comparer(lecture, base_test, MIGRATIONS)
    assert not c.conforme and c.ecarts == [] and c.nombres == {}
    assert any("a été modifiée" in p for p in c.problemes)


def test_la_vraie_base_n_est_que_lue(base_test, lecture, tmp_path):
    migrer_jusqu_a(base_test, 999, tmp_path)
    with pg.ouvrir_lecteur(lecture) as cx:
        with pytest.raises(psycopg.errors.ReadOnlySqlTransaction,
                           match="^cannot execute CREATE TABLE in a read-only transaction$"):
            cx.execute("CREATE TABLE interdite (x int)")


def test_couverture_refuse_a_la_porte_de_la_lecture(base_test, tmp_path):
    """La comparaison ne lit jamais comme `couverture` : ses paramètres en lecture sont refusés par les contrôles, avant
    toute lecture (vérification n° 5, constat A)."""
    migrer_jusqu_a(base_test, 999, tmp_path)
    with pytest.raises(pg.ErreurPG) as e:
        schema_base.comparer(base_test, base_test, MIGRATIONS)
    assert str(e.value) == (f"refus de lire comme « {base_test.utilisateur} » : ses réglages ne sont pas ceux de la "
                            "migration 011 : absent : default_transaction_read_only=on (toutes les bases) ; une lecture "
                            "de la vraie base passe par un utilisateur qui ne peut que lire (décision 39).")
    assert bases_jetables_restantes(base_test) == []


@pytest.mark.parametrize("ecriture", [
    pg.Parametres("127.0.0.1", 5433, "couverture", "couverture", "x"),   # le serveur de la vraie base
    pg.Parametres("127.0.0.1", 5434, "couverture", "postgres", "x"),     # la bonne adresse, sans les garde-fous
])
def test_la_base_jetable_ne_va_que_sur_le_serveur_de_test(ecriture, monkeypatch):
    """La base jetable est créée sur le serveur de test (`pg.ParametresEssais`, ses deux garde-fous ; erreur n° 14) :
    des paramètres ordinaires, même à la bonne adresse, sont refusés avant toute connexion."""
    def interdit(*_, **__):
        raise AssertionError("aucune connexion ne doit être tentée")
    monkeypatch.setattr(pg.psycopg, "connect", interdit)
    lecture = pg.Parametres("127.0.0.1", 5433, "lecteur", "couverture", "y")
    with pytest.raises(pg.ErreurPG, match="^refus : la base jetable de la comparaison se crée sur le serveur de test"):
        schema_base.comparer(lecture, ecriture, MIGRATIONS)


def test_version_du_serveur_comparee():
    """Les deux serveurs viennent de la même image : une autre version de PostgreSQL est un écart."""
    vraie = {"version du serveur": {"PostgreSQL": "180001"}}
    assert schema_base.ecarts(vraie, {"version du serveur": {"PostgreSQL": "180002"}}) == [
        "version du serveur PostgreSQL : « 180001 » dans la vraie base, « 180002 » attendu"]
    assert schema_base.ecarts(vraie, vraie) == []


def test_base_jetable_effacee_meme_en_cas_d_echec(base_test, lecture, tmp_path, monkeypatch):
    def echec(*_, **__):
        raise mg.ErreurMigration("échec simulé")
    monkeypatch.setattr(mg, "migrer", echec)
    with pytest.raises(mg.ErreurMigration, match="échec simulé"):
        schema_base.comparer(lecture, base_test, MIGRATIONS)
    assert bases_jetables_restantes(base_test) == []


# --- Règles générales de SCHEMA.md lues dans le catalogue (R14b, R16 ; vérification n° 14) -------------------------

@pytest.mark.parametrize("avant, apres, attendu", [
    ("REFERENCES lecture (id, document_id) DEFERRABLE INITIALLY DEFERRED,",
     "REFERENCES lecture (id, document_id) ON DELETE CASCADE,", "lecture → bloc (bloc_document_de_sa_lecture)"),
    ("CHECK (pg_column_size(reglages::text::jsonb) <= 1024)", "CHECK (pg_column_size(reglages) <= 1024)",
     "contrainte reponse_outil.reponse_outil_reglages_taille"),
], ids=["R14b, cascade hors garde", "R16, forme rangée"])
def test_regle_generale_violee_non_conforme(base_test, lecture, tmp_path, avant, apres, attendu):
    """Témoin : une base identique à ses migrations, mais dont une migration viole une règle générale (ici la 014
    d'avant sa correction), n'est pas conforme ; la règle violée est nommée."""
    dossier = tmp_path / "migrations"
    dossier.mkdir()
    for m in mg.lister(MIGRATIONS):
        texte = m.chemin.read_text(encoding="utf-8")
        if m.numero == 14:
            assert texte.count(avant) == 1
            texte = texte.replace(avant, apres)
        (dossier / m.chemin.name).write_text(texte, encoding="utf-8")
    with pg.ouvrir(base_test) as cx:
        mg.migrer(cx, dossier, rapporter=lambda _: None)
    c = schema_base.comparer(lecture, base_test, dossier)
    assert c.problemes == [] and c.ecarts == [] and c.en_attente == []
    assert not c.conforme
    assert [r.split(" : ")[0] for r in c.regles] == [attendu]
