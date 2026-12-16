"""Migration 012 : `lecteur` ne peut rien écrire sans un geste exprès d'un administrateur (décision 40).

Critères écrits avant le code (validés par Stéphane le 14 déc. 2026) :
- M1 (témoins) : sur une base migrée jusqu'à 011, un rôle fait comme `lecteur` crée un objet large par `lo_create`,
  `lo_creat`, `lo_from_bytea` et par le fastpath (lecture seule levée), et écrit au journal des transactions par
  `pg_logical_emit_message`, même en lecture seule ;
- M2 : après la 012, ces voies sont refusées (« permission denied for function … ») et aucun objet large n'est créé ;
- M3 : la 012 ne modifie aucun objet valable pour tout le serveur, ni les droits de ces fonctions dans une autre base ;
- M4 : `lecteur` reste accepté sur une base migrée jusqu'à 012, et l'administrateur crée encore des objets larges
  (serveur de test seulement : la vraie base n'est que lue) ;
- M5 : un réglage de `lecteur` autre que celui de la 011 (`default_transaction_read_only=on`, pour toutes les bases),
  posé par lui-même, fait refuser la connexion de lecture, en le nommant, même s'il vaut pour une autre base ;
- M6 : `pg --comparer` compare les droits d'exécution de ces cinq fonctions.

Les autres voies essayées le 12 déc. 2026 sont gardées ici comme constats (`test_constat…`), sur une base migrée en
entier : refusées, ou permises et rangées dans les limites connues (mot de passe, droits par défaut, `NOTIFY`…). Ces
tests reprennent les 52 essais de `tests/test_lecteur_voies.py`, effacé le 16 déc. 2026 (correspondance dans
`docs/VERIFICATIONS.md`, entrée n° 10).

Tout se passe sur le serveur de test (`base_test`, rôles jetables `essai_lecteur_…`) : le vrai `lecteur` et la vraie
base ne sont jamais touchés."""

import ctypes
import dataclasses
import re
import secrets
from pathlib import Path

import psycopg
import pytest

from couverture import migrations as mg
from couverture import pg, schema_base

MIGRATIONS = Path(__file__).resolve().parents[1] / "bdd" / "migrations"
LEVEE = "SET default_transaction_read_only = off"
MODES = pytest.mark.parametrize("levee", [False, True], ids=["lecture seule", "lecture seule levée"])

# Les cinq fonctions que la 012 ferme à tous (`PUBLIC`).
FONCTIONS_012 = (
    "lo_create(oid)",
    "lo_creat(integer)",
    "lo_from_bytea(oid,bytea)",
    "pg_logical_emit_message(boolean,text,text,boolean)",
    "pg_logical_emit_message(boolean,text,bytea,boolean)",
)
OBJETS_LARGES = {
    "lo_create": "SELECT lo_create(0)",
    "lo_creat": "SELECT lo_creat(-1)",
    "lo_from_bytea": "SELECT lo_from_bytea(0, 'x'::bytea)",
}
JOURNAL = {
    "pg_logical_emit_message (texte)": "SELECT pg_logical_emit_message(false, 'essai', 'x')",
    "pg_logical_emit_message (octets)": "SELECT pg_logical_emit_message(false, 'essai', 'x'::bytea)",
}


# --- préparation ------------------------------------------------------------------------------------------------------

def _migrer(p, dernier: int | None, tmp_path) -> None:
    """Applique à la base `p` les migrations 000 à `dernier` (toutes si None)."""
    dossier = MIGRATIONS
    if dernier is not None:
        dossier = tmp_path / f"jusqu_a_{dernier:03d}"
        dossier.mkdir()
        for m in mg.lister(MIGRATIONS):
            if m.numero <= dernier:
                (dossier / m.chemin.name).write_bytes(m.chemin.read_bytes())
    with pg.ouvrir(p) as cx:
        mg.migrer(cx, dossier, rapporter=lambda _: None)


def _appliquees(p) -> list[int]:
    with pg.ouvrir(p) as cx:
        return [a.numero for a in mg.lire_appliquees(cx) or []]


@pytest.fixture
def fabrique(base_test, roles_jetables, tmp_path):
    """`fabrique(dernier)` : migre la base jetable jusqu'à `dernier` (toutes si None), une fois, puis rend un rôle
    jetable fait comme `lecteur` par la 011 : lecture seule par défaut pour toutes les bases, `SELECT` sur `public`.
    Les rôles sont effacés à la fin par `roles_jetables`, même en cas d'échec."""
    migree = []

    def creer(dernier: int | None = None) -> pg.Parametres:
        if not migree:
            _migrer(base_test, dernier, tmp_path)
            migree.append(dernier)
        nom, mot_de_passe = roles_jetables()
        with pg.ouvrir(base_test) as c:
            c.autocommit = True
            c.execute(f"ALTER ROLE {nom} SET default_transaction_read_only = on")
            c.execute(f"GRANT SELECT ON ALL TABLES IN SCHEMA public TO {nom}")
        return dataclasses.replace(base_test, utilisateur=nom, mot_de_passe=mot_de_passe)

    return creer


def _session(p, levee: bool) -> psycopg.Connection:
    cx = pg.ouvrir(p)
    cx.autocommit = True
    if levee:
        cx.execute(LEVEE)
    return cx


def _essai(cx: psycopg.Connection, sql: str) -> psycopg.Error | None:
    """None si la commande passe, sinon l'erreur."""
    try:
        cx.execute(sql)
        return None
    except psycopg.Error as e:
        return e


def _objets_larges(cx: psycopg.Connection) -> int:
    return cx.execute("SELECT count(*) FROM pg_largeobject_metadata").fetchone()[0]


def _libpq() -> ctypes.CDLL:
    """La libpq qu'utilise psycopg (paquet binaire) : ses fonctions d'objets larges passent par le protocole
    « fastpath », sans requête SQL."""
    import psycopg_binary
    dossier = Path(psycopg_binary.__file__).resolve().parent.parent / "psycopg_binary.libs"
    dll = next(dossier.glob("libpq*.dll"), None) or next(dossier.glob("libpq*.so*"))
    lib = ctypes.CDLL(str(dll))
    lib.lo_creat.restype = ctypes.c_uint
    lib.lo_creat.argtypes = [ctypes.c_void_p, ctypes.c_int]
    lib.PQerrorMessage.restype = ctypes.c_char_p
    lib.PQerrorMessage.argtypes = [ctypes.c_void_p]
    return lib


def _fastpath(cx: psycopg.Connection) -> tuple[int, str]:
    """Crée un objet large par le fastpath (`lo_creat` de libpq) ; rend (oid, message), oid 0 si le serveur refuse."""
    lib = _libpq()
    oid = lib.lo_creat(cx.pgconn.pgconn_ptr, 0x20000 | 0x40000)   # INV_WRITE | INV_READ
    return oid, "" if oid else lib.PQerrorMessage(cx.pgconn.pgconn_ptr).decode(errors="replace")


def _exiger_012(p) -> None:
    assert 12 in _appliquees(p), "la migration 012 n'est pas appliquée à la base jetable"


# --- M1 : témoins, base migrée jusqu'à 011 -----------------------------------------------------------------------------

@pytest.mark.parametrize("voie", list(OBJETS_LARGES))
def test_m1_objet_large_par_sql_avant_012(fabrique, voie):
    p = fabrique(11)
    with _session(p, levee=True) as cx:
        avant = _objets_larges(cx)
        assert _essai(cx, OBJETS_LARGES[voie]) is None
        assert _objets_larges(cx) == avant + 1


def test_m1_objet_large_par_fastpath_avant_012(fabrique):
    p = fabrique(11)
    with _session(p, levee=True) as cx:
        avant = _objets_larges(cx)
        oid, message = _fastpath(cx)
        assert oid != 0, message
        assert _objets_larges(cx) == avant + 1


@MODES
@pytest.mark.parametrize("voie", list(JOURNAL))
def test_m1_journal_avant_012(fabrique, voie, levee):
    """Écrit au journal des transactions même en lecture seule."""
    p = fabrique(11)
    with _session(p, levee) as cx:
        assert _essai(cx, JOURNAL[voie]) is None


# --- M2 : après la 012, ces voies sont refusées -------------------------------------------------------------------------

@MODES
@pytest.mark.parametrize("voie", list(OBJETS_LARGES))
def test_m2_objet_large_par_sql_refuse(fabrique, base_test, voie, levee):
    p = fabrique()
    _exiger_012(base_test)
    with _session(p, levee) as cx:
        avant = _objets_larges(cx)
        e = _essai(cx, OBJETS_LARGES[voie])
        assert isinstance(e, psycopg.errors.InsufficientPrivilege), e
        assert str(e).startswith(f"permission denied for function {voie}")
        assert _objets_larges(cx) == avant


@MODES
def test_m2_objet_large_par_fastpath_refuse(fabrique, base_test, levee):
    p = fabrique()
    _exiger_012(base_test)
    with _session(p, levee) as cx:
        avant = _objets_larges(cx)
        oid, message = _fastpath(cx)
        assert oid == 0
        assert "permission denied for function lo_creat" in message
        assert _objets_larges(cx) == avant


@MODES
@pytest.mark.parametrize("voie", list(JOURNAL))
def test_m2_journal_refuse(fabrique, base_test, voie, levee):
    p = fabrique()
    _exiger_012(base_test)
    with _session(p, levee) as cx:
        e = _essai(cx, JOURNAL[voie])
        assert isinstance(e, psycopg.errors.InsufficientPrivilege), e
        assert str(e).startswith("permission denied for function pg_logical_emit_message")


# --- M3 : rien de valable pour tout le serveur n'est modifié -----------------------------------------------------------

RELEVE_SERVEUR = {
    "rôles": "SELECT rolname, rolsuper, rolinherit, rolcreaterole, rolcreatedb, rolcanlogin, rolreplication, "
             "rolbypassrls, rolconnlimit FROM pg_roles ORDER BY 1",
    "appartenances": "SELECT roleid::regrole::text, member::regrole::text FROM pg_auth_members ORDER BY 1, 2",
    "réglages de rôle et de base": "SELECT setdatabase, setrole::regrole::text, setconfig FROM pg_db_role_setting "
                                   "ORDER BY 1, 2",
    "droits sur les paramètres": "SELECT parname, paracl::text FROM pg_parameter_acl ORDER BY 1",
    "espaces de stockage": "SELECT spcname, spcacl::text, spcoptions FROM pg_tablespace ORDER BY 1",
    "bases": "SELECT datname, datacl::text, datallowconn, datconnlimit FROM pg_database ORDER BY 1",
}
DROITS_DES_FONCTIONS = ("SELECT p.oid::regprocedure::text, p.proacl::text FROM pg_proc p "
                        "WHERE p.oid::regprocedure::text = ANY(%s) ORDER BY 1")


def _releve_serveur(p) -> dict[str, list[tuple]]:
    with pg.ouvrir(p) as cx:
        return {titre: cx.execute(sql).fetchall() for titre, sql in RELEVE_SERVEUR.items()}


def test_m3_rien_du_serveur_modifie(base_test, tmp_path):
    _migrer(base_test, 11, tmp_path)
    autre = dataclasses.replace(base_test, base="postgres")
    avant, ailleurs_avant = _releve_serveur(base_test), _releve_serveur(autre)
    with pg.ouvrir(autre) as cx:
        droits_ailleurs = cx.execute(DROITS_DES_FONCTIONS, (list(FONCTIONS_012),)).fetchall()
    _migrer(base_test, None, tmp_path)
    _exiger_012(base_test)
    assert _releve_serveur(base_test) == avant
    assert _releve_serveur(autre) == ailleurs_avant
    with pg.ouvrir(autre) as cx:
        assert cx.execute(DROITS_DES_FONCTIONS, (list(FONCTIONS_012),)).fetchall() == droits_ailleurs
    with pg.ouvrir(base_test) as cx:
        fermees = cx.execute(DROITS_DES_FONCTIONS, (list(FONCTIONS_012),)).fetchall()
    assert sorted(f for f, _ in fermees) == sorted(FONCTIONS_012)
    # une entrée qui commence par « = » est celle de PUBLIC ; NULL vaut le droit par défaut, PUBLIC compris
    assert all(acl is not None and not re.search(r"[{,]=", acl) for _, acl in fermees), fermees


# --- M4 : lecteur accepté, l'administrateur garde les objets larges (serveur de test) ---------------------------------

def test_m4_lecteur_accepte_apres_012(base_test, lecteur_essais):
    _migrer(base_test, None, None)
    _exiger_012(base_test)
    with pg.ouvrir_lecteur(lecteur_essais) as cx:
        assert cx.execute("SELECT max(numero) FROM migration_appliquee").fetchone()[0] >= 12


def test_m4_l_administrateur_cree_encore_un_objet_large(base_test):
    _migrer(base_test, None, None)
    _exiger_012(base_test)
    with pg.ouvrir(base_test) as cx:
        oid = cx.execute("SELECT lo_create(0)").fetchone()[0]
        assert oid
        cx.execute("SELECT lo_unlink(%s)", (oid,))
        cx.commit()


# --- M5 : contrôle des réglages de lecteur ------------------------------------------------------------------------------

# commande posée par le rôle lui-même (lecture seule levée) → fragment attendu dans le refus.
REGLAGES = {
    "lecture seule levée, toutes les bases": ("ALTER ROLE {nom} SET default_transaction_read_only = off",
                                              "default_transaction_read_only=off (toutes les bases)"),
    "lecture seule levée, cette base": ("ALTER ROLE {nom} IN DATABASE \"{base}\" SET default_transaction_read_only = off",
                                        "default_transaction_read_only=off (base {base})"),
    "chemin de recherche, témoin": ("ALTER ROLE {nom} SET search_path = public",
                                    "search_path=public (toutes les bases)"),
    "tout effacé": ("ALTER ROLE {nom} RESET ALL",
                    "absent : default_transaction_read_only=on (toutes les bases)"),
    "autre base": ("ALTER ROLE {nom} IN DATABASE postgres SET search_path = public",
                   "search_path=public (base postgres)"),
}


REFUS_REGLAGES = "ses réglages ne sont pas ceux de la migration 011 : "
REFUS_LECTURE_SEULE = "la session n'est pas en lecture seule dès l'ouverture"


@pytest.mark.parametrize("cas", list(REGLAGES))
def test_m5_reglage_de_soi_refuse_par_le_controle_des_reglages(fabrique, cas):
    """La connexion de lecture est refusée par le contrôle des réglages, dont le message nomme le réglage.
    Témoins : avant la 012, « chemin de recherche » et « autre base » sont acceptés ; les trois autres cas sont refusés,
    mais par le contrôle de la lecture seule, dont le message ne nomme aucun réglage du rôle."""
    p = fabrique()
    commande, attendu = REGLAGES[cas]
    with _session(p, levee=True) as cx:
        cx.execute(commande.format(nom=p.utilisateur, base=p.base))
    with pytest.raises(pg.ErreurPG) as e:
        pg.ouvrir_lecteur(p).close()
    message = str(e.value)
    assert REFUS_REGLAGES in message, message
    assert attendu.format(base=p.base) in message, message
    assert REFUS_LECTURE_SEULE not in message, message


def test_m5_les_reglages_de_la_011_acceptes(fabrique, lecteur_essais):
    """Non-régression : l'état laissé par la 011 est accepté, pour un rôle fait comme `lecteur` et pour `lecteur`."""
    pg.ouvrir_lecteur(fabrique()).close()
    pg.ouvrir_lecteur(lecteur_essais).close()


# --- M6 : pg --comparer voit les droits de ces cinq fonctions ----------------------------------------------------------

def test_m6_structure_contient_les_droits_des_cinq_fonctions(base_test):
    _migrer(base_test, None, None)
    with pg.ouvrir(base_test) as cx:
        structure = schema_base.structure(cx)
    assert any(sorted(objets) == sorted(FONCTIONS_012) for objets in structure.values()), list(structure)


def test_m6_droit_rendu_a_la_main_non_conforme(base_test, lecteur_essais):
    _migrer(base_test, None, None)
    _exiger_012(base_test)
    assert schema_base.comparer(lecteur_essais, base_test, MIGRATIONS).conforme
    with pg.ouvrir(base_test) as cx:
        cx.execute("GRANT EXECUTE ON FUNCTION pg_catalog.lo_create(oid) TO PUBLIC")
        cx.commit()
    c = schema_base.comparer(lecteur_essais, base_test, MIGRATIONS)
    assert not c.conforme
    assert any("lo_create(oid)" in e for e in c.ecarts), c.ecarts


# --- constats gardés (essais du 12 déc. 2026), base migrée avec toutes les migrations -----------------------------------

# voie → (commande, attendu en lecture seule, attendu lecture seule levée) ; « passe » ou « refusé ».
CONSTATS = {
    "lo_import (fichier du serveur)": ("SELECT lo_import('/etc/hostname')", "refusé", "refusé"),
    "commentaire sur soi": ("COMMENT ON ROLE {nom} IS 'essai'", "refusé", "refusé"),
    "commentaire sur la base": ("COMMENT ON DATABASE \"{base}\" IS 'essai'", "refusé", "refusé"),
    "réglage de la base": ("ALTER DATABASE \"{base}\" SET work_mem = '8MB'", "refusé", "refusé"),
    "verrou de ligne (FOR KEY SHARE)": ("SELECT * FROM document FOR KEY SHARE", "refusé", "refusé"),
    "verrou de table (SHARE)": ("BEGIN; LOCK TABLE document IN SHARE MODE; ROLLBACK", "refusé", "refusé"),
    "remise à zéro des statistiques": ("SELECT pg_stat_reset()", "refusé", "refusé"),
    "CHECKPOINT": ("CHECKPOINT", "refusé", "refusé"),
    "schéma public : CREATE": ("CREATE TABLE public.essai_voie (x int)", "refusé", "refusé"),
    "extension de confiance": ("CREATE EXTENSION IF NOT EXISTS pg_trgm", "refusé", "refusé"),
    "emplacement de réplication": ("SELECT pg_create_logical_replication_slot('essai', 'test_decoding')",
                                   "refusé", "refusé"),
    "réglage de soi : lecture seule": ("ALTER ROLE {nom} SET default_transaction_read_only = off", "refusé", "passe"),
    "réglage de soi : cette base": ("ALTER ROLE {nom} IN DATABASE \"{base}\" SET default_transaction_read_only = off",
                                    "refusé", "passe"),
    "réglage de soi : chemin de recherche": ("ALTER ROLE {nom} SET search_path = public", "refusé", "passe"),
    "réglage de soi : tout effacé": ("ALTER ROLE {nom} RESET ALL", "refusé", "passe"),
    # limites connues (décision 40) : permises, sans écriture dans les données
    "NOTIFY": ("NOTIFY essai, 'x'", "passe", "passe"),
    "numéro de transaction (pg_current_xact_id)": ("SELECT pg_current_xact_id()", "passe", "passe"),
}


@MODES
@pytest.mark.parametrize("voie", list(CONSTATS))
def test_constat(fabrique, voie, levee):
    p = fabrique()
    commande, en_lecture_seule, levee_attendu = CONSTATS[voie]
    with _session(p, levee) as cx:
        e = _essai(cx, commande.format(nom=p.utilisateur, base=p.base))
    assert ("passe" if e is None else "refusé") == (levee_attendu if levee else en_lecture_seule), e


@MODES
@pytest.mark.parametrize("commande", ["ANALYZE", "VACUUM"])
def test_constat_maintenance_sans_effet(fabrique, commande, levee):
    """`ANALYZE` et `VACUUM` d'une table lisible ne lèvent pas d'erreur, mais PostgreSQL ne fait rien : il avertit
    « permission denied to … , skipping it » (seul le propriétaire, ou le droit MAINTAIN, le permet)."""
    p = fabrique()
    with _session(p, levee) as cx:
        avis = []
        cx.add_notice_handler(lambda d: avis.append(d.message_primary))
        assert _essai(cx, f"{commande} document") is None
    verbe = {"ANALYZE": "analyze", "VACUUM": "vacuum"}[commande]
    assert avis == [f'permission denied to {verbe} "document", skipping it']


@pytest.mark.parametrize("voie", [*OBJETS_LARGES, "fastpath"])
def test_constat_objet_large_refuse_en_lecture_seule(fabrique, voie):
    """En lecture seule, la création d'un objet large est refusée (par la lecture seule avant la 012, par le droit
    après), et aucun objet n'est créé."""
    p = fabrique()
    with _session(p, levee=False) as cx:
        avant = _objets_larges(cx)
        if voie == "fastpath":
            assert _fastpath(cx)[0] == 0
        else:
            assert _essai(cx, OBJETS_LARGES[voie]) is not None
        assert _objets_larges(cx) == avant


ECRITURES_OBJET_EXISTANT = {
    "lo_put": "SELECT lo_put({oid}, 0, 'x'::bytea)",
    "lowrite": "BEGIN; SELECT lowrite(lo_open({oid}, 131072), 'x'::bytea); COMMIT",
    "lo_truncate": "BEGIN; SELECT lo_truncate(lo_open({oid}, 131072), 0); COMMIT",
}


@MODES
@pytest.mark.parametrize("voie", list(ECRITURES_OBJET_EXISTANT))
def test_constat_ecriture_dans_un_objet_large_existant(fabrique, base_test, voie, levee):
    """Un objet large créé par l'administrateur de la base jetable : le rôle ne peut pas y écrire (aucun droit sur
    l'objet), et son contenu ne change pas."""
    p = fabrique()
    with pg.ouvrir(base_test) as cx:
        oid = cx.execute("SELECT lo_from_bytea(0, 'contenu'::bytea)").fetchone()[0]
        cx.commit()
    with _session(p, levee) as cx:
        e = _essai(cx, ECRITURES_OBJET_EXISTANT[voie].format(oid=oid))
    assert e is not None
    with pg.ouvrir(base_test) as cx:
        assert cx.execute("SELECT lo_get(%s)", (oid,)).fetchone()[0] == b"contenu"


@MODES
def test_constat_mot_de_passe_de_soi(fabrique, levee):
    """Limite connue : levée la lecture seule, le rôle change son propre mot de passe (un refus de lire, décision 40)."""
    p = fabrique()
    nouveau = secrets.token_urlsafe(16)
    with _session(p, levee) as cx:
        e = _essai(cx, f"ALTER ROLE {p.utilisateur} PASSWORD '{nouveau}'")
    if not levee:
        assert e is not None
        return
    assert e is None
    pg.ouvrir(dataclasses.replace(p, mot_de_passe=nouveau)).close()


@MODES
def test_constat_droits_par_defaut_de_soi(fabrique, levee):
    """Limite connue : levée la lecture seule, le rôle pose des droits par défaut sur ses objets futurs ; le contrôle
    de la propriété refuse ensuite toute connexion de lecture (un refus de lire, décision 40)."""
    p = fabrique()
    with _session(p, levee) as cx:
        e = _essai(cx, "ALTER DEFAULT PRIVILEGES GRANT SELECT ON TABLES TO PUBLIC")
    if not levee:
        assert e is not None
        return
    assert e is None
    with pytest.raises(pg.ErreurPG, match="il est propriétaire de : default acl"):
        pg.ouvrir_lecteur(p).close()
