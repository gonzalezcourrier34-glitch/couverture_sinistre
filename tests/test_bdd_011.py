"""Migration 011 : l'utilisateur `lecteur` ne peut que lire (bdd/SCHEMA.md, décision 39). Chaque refus nomme sa
cause : `InsufficientPrivilege` et le message « permission denied for … ». Un refus venu d'un déclencheur prouverait
le mauvais verrou : il compte comme un échec. Les tests passent à `lecteur` par `SET ROLE` (sans son mot de passe),
sur une connexion en autocommit. Base jetable `couverture_test_…`, données fictives.

Le rôle vaut pour tout le serveur : appliquer la 011 à une base jetable le crée (sans droit de connexion) s'il
n'existe pas encore."""

from pathlib import Path

import psycopg
import pytest

from couverture import migrations as mg
from couverture import pg
from test_bdd_001 import document
from test_bdd_010 import copier
from test_bdd_schema import MIGRATIONS

INTERDIT = psycopg.errors.InsufficientPrivilege
MIGRATION_011 = (MIGRATIONS / "011_lecteur.sql").read_text(encoding="utf-8")


@pytest.fixture
def cx(base_test):
    with pg.ouvrir(base_test) as c:
        mg.migrer(c, MIGRATIONS, rapporter=lambda _: None)
        c.autocommit = True
        yield c


def relations(cx, sortes=("r", "p", "v", "m")):
    return [r[0] for r in cx.execute(
        "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace"
        " WHERE n.nspname = 'public' AND c.relkind = ANY(%s) ORDER BY 1", (list(sortes),))]


def comme_lecteur(cx, sql):
    """Joue `sql` comme `lecteur`, dans une transaction ; le rôle revient à `couverture` ensuite, même en cas d'erreur
    (l'annulation de la transaction annule aussi le `SET ROLE`)."""
    with cx.transaction():
        cx.execute("SET ROLE lecteur")
        lignes = cx.execute(sql).fetchall() if sql.lstrip().upper().startswith("SELECT") else cx.execute(sql)
        cx.execute("RESET ROLE")
    return lignes


def refuse(cx, sql, message):
    with pytest.raises(INTERDIT, match=message):
        comme_lecteur(cx, sql)
    assert cx.execute("SELECT current_user").fetchone()[0] != "lecteur"


# --- le rôle ------------------------------------------------------------------------------------------------------

def test_role_sans_aucun_pouvoir(cx):
    attributs = cx.execute("SELECT rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls, rolinherit"
                           " FROM pg_roles WHERE rolname = 'lecteur'").fetchone()
    assert attributs == (False, False, False, False, False, False)


def test_role_cree_sans_droit_de_connexion():
    """Le droit de connexion n'est pas vérifiable sur ce serveur une fois donné par Stéphane (le rôle est commun à
    toutes les bases) : on vérifie que la migration le crée `NOLOGIN` et ne le donne jamais."""
    code = " ".join(l for l in MIGRATION_011.splitlines() if not l.lstrip().startswith("--"))   # sans commentaires
    assert "CREATE ROLE lecteur NOLOGIN" in code
    assert "LOGIN" not in code.replace("NOLOGIN", "")
    assert "PASSWORD" not in code.upper()


def test_lecture_seule_par_defaut(cx):
    reglages = cx.execute("SELECT s.setconfig FROM pg_db_role_setting s JOIN pg_roles r ON r.oid = s.setrole"
                          " WHERE r.rolname = 'lecteur' AND s.setdatabase = 0").fetchone()
    assert reglages is not None and "default_transaction_read_only=on" in reglages[0]


def test_seconde_application_sur_le_meme_serveur(cx):
    """Le rôle existe déjà (cette base l'a, et il vaut pour tout le serveur) : la 011 rejouée ne lève rien et ne crée
    pas de second rôle."""
    with cx.transaction():
        cx.execute(MIGRATION_011)
    assert cx.execute("SELECT count(*) FROM pg_roles WHERE rolname = 'lecteur'").fetchone()[0] == 1


# --- lire ---------------------------------------------------------------------------------------------------------

def test_lit_toutes_les_tables_et_vues(cx):
    document(cx)
    toutes = relations(cx)
    assert "migration_appliquee" in toutes and "document" in toutes and "lecture_retenue" in toutes
    for nom in toutes:
        comme_lecteur(cx, f"SELECT count(*) FROM {nom}")
    assert comme_lecteur(cx, "SELECT count(*) FROM document") == [(1,)]


def test_lit_une_table_creee_apres_la_011(base_test, tmp_path):
    copier(tmp_path, "011", [("012_essai.sql", "CREATE TABLE essai_apres (id integer); CREATE VIEW vue_apres AS "
                                               "SELECT id FROM essai_apres;")])
    with pg.ouvrir(base_test) as c:
        mg.migrer(c, Path(tmp_path), rapporter=lambda _: None)
        c.autocommit = True
        assert comme_lecteur(c, "SELECT count(*) FROM essai_apres") == [(0,)]
        assert comme_lecteur(c, "SELECT count(*) FROM vue_apres") == [(0,)]


# --- rien d'autre -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("ordre", ["INSERT INTO {t} DEFAULT VALUES", "UPDATE {t} SET {c} = {c} WHERE false",
                                   "DELETE FROM {t} WHERE false", "TRUNCATE {t} CASCADE"])
def test_aucune_ecriture_sur_aucune_table(cx, ordre):
    """Sur chaque table, le refus vient des droits (« permission denied for table … »), avant tout déclencheur."""
    for t in relations(cx, ("r", "p")):
        colonne = cx.execute(   # une colonne ordinaire : une colonne générée refuserait l'UPDATE pour une autre raison
            "SELECT attname FROM pg_attribute WHERE attrelid = %s::regclass AND attnum > 0 AND NOT attisdropped"
            " AND attidentity = '' AND attgenerated = '' ORDER BY attnum LIMIT 1", (t,)).fetchone()[0]
        refuse(cx, ordre.format(t=t, c=colonne), f"permission denied for table {t}$")


def test_ne_cree_rien(cx):
    refuse(cx, "CREATE TABLE intruse (id integer)", "permission denied for schema public")
    refuse(cx, "CREATE VIEW intruse AS SELECT 1", "permission denied for schema public")
    refuse(cx, "CREATE FUNCTION intruse() RETURNS integer LANGUAGE sql AS 'SELECT 1'",
           "permission denied for schema public")
    assert "intruse" not in relations(cx)


def test_seule_exception_les_tables_temporaires(base_test):
    """Décision 39 : les tables temporaires de session restent permises ; elles disparaissent avec la session."""
    with pg.ouvrir(base_test) as c:
        mg.migrer(c, MIGRATIONS, rapporter=lambda _: None)
        c.autocommit = True
        c.execute("SET ROLE lecteur")
        c.execute("CREATE TEMP TABLE brouillon (id integer)")
        c.execute("INSERT INTO brouillon VALUES (1)")
        assert c.execute("SELECT count(*) FROM brouillon").fetchone()[0] == 1
    with pg.ouvrir(base_test) as c:
        assert c.execute("SELECT count(*) FROM pg_class WHERE relname = 'brouillon'").fetchone()[0] == 0
