"""Vraie connexion comme `lecteur` (bdd/SCHEMA.md, décision 39), sur une base jetable `couverture_test_…`.

Les tests de `test_bdd_011.py` passent à `lecteur` par `SET ROLE`, qui n'applique pas la lecture seule du rôle : ils
ne prouvent que les droits. Celui-ci se connecte comme `lecteur`, sur le serveur de test séparé, avec le mot de passe
de test (`lecteur_essais`, conftest ; jamais celui du vrai `lecteur`) et prouve les deux barrières, chacune seule. Sans
ce mot de passe, il est sauté, ou échoue avec `COUVERTURE_TESTS_BASE_OBLIGATOIRE=1` ; jamais de repli sur
`couverture`. Le serveur de la vraie base n'est jamais ouvert : seulement la base jetable de `base_test`.

Les contrôles de `pg.ouvrir_lecteur` sont prouvés sur des rôles jetables `essai_lecteur_…` (un défaut chacun), créés
puis effacés par `couverture` : le vrai `lecteur` n'est jamais modifié."""

import contextlib
import dataclasses
import re
import secrets
import traceback

import psycopg
import pytest

from couverture import migrations as mg
from conftest import PREFIXE_BASE_TEST, verifier_nom_base_test
from couverture import pg
from test_bdd_001 import document
from test_bdd_schema import MIGRATIONS


@pytest.fixture
def lecteur(base_test, lecteur_essais):
    """Une base jetable migrée, avec un document fictif écrit par `couverture` ; rend une vraie connexion de
    `lecteur` à cette base (serveur de test, `lecteur_essais`)."""
    with pg.ouvrir(base_test) as c:
        mg.migrer(c, MIGRATIONS, rapporter=lambda _: None)
        c.autocommit = True
        document(c)
    with pg.ouvrir(lecteur_essais) as lx:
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


# --- les contrôles de pg.ouvrir_lecteur (vérifications n° 5 à 7 ; critères I1 à I15) ---------------------------------

def test_le_vrai_lecteur_passe_les_cinq_controles(lecteur, lecteur_essais):
    """I1 : `lecteur` tel que l'ont fait 011 et Stéphane : `ouvrir_lecteur` l'accepte et rend une session en lecture
    seule."""
    p = lecteur_essais
    with pg.ouvrir_lecteur(p) as cx:
        assert cx.execute("SELECT session_user, current_setting('transaction_read_only')").fetchone() == \
            ("lecteur", "on")
        assert cx.execute("SELECT count(*) FROM document").fetchone()[0] == 1


OBJETS_TEMPORAIRES = [
    "CREATE TEMP TABLE essai_t (id serial PRIMARY KEY, x int)",
    "CREATE TEMP SEQUENCE essai_s",
    "CREATE TEMP VIEW essai_v AS SELECT 1 AS x",
    "CREATE TEMP TABLE essai_p (x int) PARTITION BY RANGE (x)",
    "CREATE TEMP TABLE essai_p1 PARTITION OF essai_p FOR VALUES FROM (0) TO (10)",
    "CREATE FUNCTION pg_temp.essai_f() RETURNS int LANGUAGE sql AS 'SELECT 1'",
]


@pytest.mark.parametrize("validee", [True, False], ids=["validés", "transaction ouverte"])
def test_objets_temporaires_d_une_autre_session_de_lecteur_ne_font_pas_refuser(lecteur, lecteur_essais, validee):
    """I2 : une autre session de `lecteur` lève sa lecture seule (décision 39) et crée des objets temporaires, dont il
    est propriétaire ; une nouvelle connexion par `ouvrir_lecteur` est acceptée. Témoin : ces objets existent bien,
    possédés par `lecteur` (sans les exceptions, les contrôles 3 et 4 refuseraient)."""
    p = lecteur_essais
    lecteur.execute("SET default_transaction_read_only = off")
    if not validee:
        lecteur.autocommit = False
    for sql in OBJETS_TEMPORAIRES:
        lecteur.execute(sql)
    with pg.ouvrir_lecteur(p) as cx:
        assert cx.execute("SHOW transaction_read_only").fetchone()[0] == "on"
        if validee:
            assert cx.execute("SELECT count(*) FROM pg_shdepend WHERE deptype = 'o' AND refobjid = "
                              "(SELECT oid FROM pg_roles WHERE rolname = 'lecteur')").fetchone()[0] >= 6
    if not validee:
        lecteur.rollback()


SCHEMA_HORS_PUBLIC = "essai_hors_public"
SEQUENCE = "public.document_id_seq"   # celle de la colonne d'identité `document.id` (migration 001)
H = SCHEMA_HORS_PUBLIC

# Préparations, faites par `couverture` avant de créer le rôle d'essai.
VUE = [f"CREATE VIEW {H}.v AS SELECT x FROM {H}.t"]
VUE_MAT = [f"CREATE MATERIALIZED VIEW {H}.m AS SELECT x FROM {H}.t"]
FONCTION = [f"CREATE FUNCTION {H}.f() RETURNS int LANGUAGE sql AS 'SELECT 1'"]
TYPE = [f"CREATE TYPE {H}.couleur AS ENUM ('bleu')"]
FDW = ["CREATE FOREIGN DATA WRAPPER essai_fdw"]
SERVEUR = FDW + ["CREATE SERVER essai_srv FOREIGN DATA WRAPPER essai_fdw"]
GRAND_OBJET = ["SELECT lo_create(424242)"]
DEFINER = [f"CREATE FUNCTION {H}.ecrit() RETURNS void SECURITY DEFINER LANGUAGE sql "
           f"AS 'INSERT INTO {H}.t VALUES (2)'"]   # EXECUTE donné à PUBLIC par défaut (I8)
TEMP_TRIGGER = ["CREATE FUNCTION pg_temp.essai() RETURNS trigger LANGUAGE plpgsql AS 'BEGIN RETURN NEW; END'"]
# Le piège de la vérification n° 8 (constat N1) : une fausse `aclexplode`, qui ne rend aucun droit, placée devant
# `pg_catalog` par un réglage du chemin de recherche (du rôle, I16 ; de la base, I17). EXECUTE à PUBLIC : droit permis.
FAUSSE_ACLEXPLODE = ["CREATE FUNCTION public.aclexplode(aclitem[]) RETURNS TABLE (grantor oid, grantee oid, "
                     "privilege_type text, is_grantable boolean) LANGUAGE sql "
                     "AS 'SELECT NULL::oid, NULL::oid, NULL::text, NULL::boolean WHERE false'"]
CHEMIN_PIEGE = "public, pg_catalog"
PIEGES = {"chemin de recherche du rôle": "ALTER ROLE {nom} SET search_path = " + CHEMIN_PIEGE,
          "chemin de recherche de la base": "ALTER DATABASE \"{base}\" SET search_path = " + CHEMIN_PIEGE}

# Un défaut à la fois : nom → (préparation, droits donnés au rôle `{nom}` sur la base `{base}`, refus attendu,
# rang du contrôle qui refuse, témoin : écritures que ce défaut permet vraiment, ou None).
DEFAUTS = {
    **{f"attribut {a}": ([], [f"ALTER ROLE {{nom}} {a}"], f"il a un attribut de rôle non permis : {a}", 2, None)
       for a in ("SUPERUSER", "CREATEDB", "CREATEROLE", "REPLICATION", "BYPASSRLS")},
    **{f"{d} sur une table": ([], [f"GRANT {d} ON document TO {{nom}}"],
                              f"il a un droit non permis : {d} sur la table public.document", 3, None)
       for d in ("INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER", "MAINTAIN")},
    "TRIGGER sur une table, à PUBLIC": ([], ["GRANT TRIGGER ON document TO PUBLIC"],
                                        "il a un droit non permis : TRIGGER sur la table public.document", 3,
                                        TEMP_TRIGGER + ["CREATE TRIGGER essai BEFORE INSERT ON document FOR EACH ROW "
                                                        "EXECUTE FUNCTION pg_temp.essai()"]),
    "INSERT hors de public": ([], [f"GRANT INSERT ON {H}.t TO {{nom}}"],
                              f"il a un droit non permis : INSERT sur la table {H}.t", 3,
                              [f"INSERT INTO {H}.t VALUES (1)"]),
    "TRIGGER hors de public": ([], [f"GRANT TRIGGER ON {H}.t TO {{nom}}"],
                               f"il a un droit non permis : TRIGGER sur la table {H}.t", 3,
                               TEMP_TRIGGER + [f"CREATE TRIGGER essai BEFORE INSERT ON {H}.t FOR EACH ROW "
                                               "EXECUTE FUNCTION pg_temp.essai()"]),
    **{f"{d} sur une vue": (VUE, [f"GRANT {d} ON {H}.v TO {{nom}}"], f"il a un droit non permis : {d} sur la vue {H}.v",
                            3, None) for d in ("INSERT", "TRIGGER", "MAINTAIN")},
    **{f"{d} sur une vue matérialisée": (VUE_MAT, [f"GRANT {d} ON {H}.m TO {{nom}}"],
                                         f"il a un droit non permis : {d} sur la vue matérialisée {H}.m", 3, None)
       for d in ("TRIGGER", "MAINTAIN")},
    "MAINTAIN sur une vue matérialisée, témoin": (VUE_MAT, [f"GRANT MAINTAIN ON {H}.m TO {{nom}}"],
                                                  f"il a un droit non permis : MAINTAIN sur la vue matérialisée {H}.m",
                                                  3, [f"REFRESH MATERIALIZED VIEW {H}.m WITH NO DATA"]),
    **{f"{d} sur une colonne": ([], [f"GRANT {d} (nom) ON migration_appliquee TO {{nom}}"],
                                f"il a un droit non permis : {d} sur la colonne public.migration_appliquee.nom", 3,
                                ["UPDATE migration_appliquee SET nom = nom WHERE numero = 0"] if d == "UPDATE" else None)
       for d in ("INSERT", "UPDATE", "REFERENCES")},
    **{f"{d} sur une séquence": ([], [f"GRANT {d} ON SEQUENCE {SEQUENCE} TO {{nom}}"],
                                 f"il a un droit non permis : {d} sur la séquence {SEQUENCE}", 3,
                                 [f"SELECT nextval('{SEQUENCE}')" if d == "USAGE" else f"SELECT setval('{SEQUENCE}', 1000)"])
       for d in ("USAGE", "UPDATE")},
    "CREATE sur un schéma": ([], [f"GRANT CREATE ON SCHEMA {H} TO {{nom}}"],
                             f"il a un droit non permis : CREATE sur le schéma {H}", 3,
                             [f"CREATE TABLE {H}.nouvelle (x int)"]),
    "CREATE sur la base": ([], ["GRANT CREATE ON DATABASE \"{base}\" TO {nom}"],
                           "il a un droit non permis : CREATE sur la base {base}", 3, ["CREATE SCHEMA essai_nouveau"]),
    "CREATE sur un espace de stockage": ([], ["GRANT CREATE ON TABLESPACE pg_default TO {nom}"],
                                         "il a un droit non permis : CREATE sur l'espace de stockage pg_default", 3,
                                         None),
    "USAGE sur une enveloppe de données étrangères": (
        FDW, ["GRANT USAGE ON FOREIGN DATA WRAPPER essai_fdw TO {nom}"],
        "il a un droit non permis : USAGE sur l'enveloppe de données étrangères essai_fdw", 3, None),
    "USAGE sur un serveur étranger": (SERVEUR, ["GRANT USAGE ON FOREIGN SERVER essai_srv TO {nom}"],
                                      "il a un droit non permis : USAGE sur le serveur étranger essai_srv", 3, None),
    "SET sur un paramètre": ([], ["GRANT SET ON PARAMETER session_replication_role TO {nom}"],
                             "il a un droit non permis : SET sur le paramètre session_replication_role", 3, None),
    "SELECT sur un grand objet": (GRAND_OBJET, ["GRANT SELECT ON LARGE OBJECT 424242 TO {nom}"],
                                  "il a un droit non permis : SELECT sur le grand objet 424242", 3, None),
    "fonction SECURITY DEFINER": (DEFINER, [],
                                  f"il a un droit non permis : EXECUTE (SECURITY DEFINER) sur la fonction {H}.ecrit()",
                                  3, [f"SELECT {H}.ecrit()"]),
    "propriétaire d'une fonction": (FONCTION, [f"ALTER FUNCTION {H}.f() OWNER TO {{nom}}"],
                                    f"il est propriétaire de : la fonction {H}.f()", 4, None),
    "propriétaire d'un type": (TYPE, [f"ALTER TYPE {H}.couleur OWNER TO {{nom}}"],
                               f"il est propriétaire de : le type {H}.couleur", 4, None),
    "membre d'un rôle": ([], ["GRANT pg_read_all_data TO {nom}"], "il est membre d'un rôle : pg_read_all_data", 5,
                         None),
    **{piege: (FAUSSE_ACLEXPLODE, [reglage, f"GRANT INSERT ON {H}.t TO {{nom}}"],
               f"il a un droit non permis : INSERT sur la table {H}.t", 3, [f"INSERT INTO {H}.t VALUES (1)"])
       for piege, reglage in PIEGES.items()},
}

# Les droits permis, donnés un à un à un rôle sain : nom → (préparation, droits donnés).
PERMIS = {
    "CONNECT et TEMPORARY sur la base": ([], ["GRANT CONNECT, TEMPORARY ON DATABASE \"{base}\" TO {nom}"]),
    "USAGE sur un schéma": ([], [f"GRANT USAGE ON SCHEMA {H} TO {{nom}}"]),
    "SELECT sur une table": ([], [f"GRANT SELECT ON {H}.t TO {{nom}}"]),
    "SELECT sur une colonne": ([], [f"GRANT SELECT (x) ON {H}.t TO {{nom}}"]),
    "SELECT sur une séquence": ([], [f"GRANT SELECT ON SEQUENCE {SEQUENCE} TO {{nom}}"]),
    "EXECUTE sur une fonction ordinaire": (FONCTION, [f"GRANT EXECUTE ON FUNCTION {H}.f() TO {{nom}}"]),
    "USAGE sur un type": (TYPE, [f"GRANT USAGE ON TYPE {H}.couleur TO {{nom}}"]),
    "USAGE sur un langage": ([], ["GRANT USAGE ON LANGUAGE plpgsql TO {nom}"]),
}


@pytest.fixture
def role_d_essai(base_test, roles_jetables):
    """Fabrique de rôles jetables `essai_lecteur_<hex>` qui peuvent se connecter à la base jetable migrée, chacun
    avec un mot de passe tiré au hasard (jamais celui de `lecteur`), et les droits de `lecteur` (SELECT sur `public`).
    `cas` (clé de DEFAUTS ou de PERMIS) fait d'abord sa préparation, comme `couverture`, puis donne ses droits au rôle.
    Les rôles viennent de `roles_jetables` (conftest), qui les efface à la fin, même en cas d'échec. La base jetable a
    aussi un schéma hors de `public`, avec une table `t`, créés par `couverture`."""
    with pg.ouvrir(base_test) as c:
        mg.migrer(c, MIGRATIONS, rapporter=lambda _: None)
        c.autocommit = True
        c.execute(f"CREATE SCHEMA {H}")
        c.execute(f"CREATE TABLE {H}.t (x int)")

    def creer(cas: str | None = None) -> pg.Parametres:
        preparation, droits = DEFAUTS[cas][:2] if cas in DEFAUTS else PERMIS.get(cas, ([], []))
        with pg.ouvrir(base_test) as c:
            c.autocommit = True
            for sql in preparation:
                c.execute(sql)
            nom, mot_de_passe = roles_jetables()
            if cas != "lecture seule levée":
                c.execute(f"ALTER ROLE {nom} SET default_transaction_read_only = on")
            c.execute(f"GRANT SELECT ON ALL TABLES IN SCHEMA public TO {nom}")
            c.execute(f"GRANT USAGE ON SCHEMA {H} TO {nom}")
            for sql in droits:
                c.execute(sql.format(nom=nom, base=base_test.base))
        return dataclasses.replace(base_test, utilisateur=nom, mot_de_passe=mot_de_passe)

    return creer


def test_role_sans_defaut_accepte(role_d_essai):
    """Témoin : les contrôles ne refusent pas un rôle sain (sinon les refus ci-dessous ne prouveraient rien)."""
    with pg.ouvrir_lecteur(role_d_essai()) as cx:
        assert cx.execute("SHOW transaction_read_only").fetchone()[0] == "on"


@pytest.mark.parametrize("cas", list(PERMIS))
def test_chaque_droit_permis_accepte(role_d_essai, cas):
    """I3 : chaque droit de la liste permise, donné seul à un rôle sain, est accepté."""
    with pg.ouvrir_lecteur(role_d_essai(cas)) as cx:
        assert cx.execute("SHOW transaction_read_only").fetchone()[0] == "on"


def _refuse(role_d_essai, monkeypatch, cas):
    """Ouvre comme le rôle d'essai de `cas` ; rend (paramètres, message du refus, requêtes faites, connexions)."""
    p = role_d_essai(cas)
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
    return p, str(e.value), requetes, ouvertes


REFUS_DES_REGLAGES = "ses réglages ne sont pas ceux de la migration 011 : "
# Le contrôle des réglages (rang 0, migration 012) passe avant les autres : un réglage du rôle est refusé là, en le
# nommant, même s'il lève aussi la lecture seule ou s'il change le chemin de recherche.
REFUSES_PAR_LES_REGLAGES = {
    "lecture seule levée": REFUS_DES_REGLAGES + "absent : default_transaction_read_only=on (toutes les bases)",
    "chemin de recherche du rôle": REFUS_DES_REGLAGES + f"search_path={CHEMIN_PIEGE} (toutes les bases)",
}


@pytest.mark.parametrize("cas, raison, controle", [
    *[(cas, raison, 0) for cas, raison in REFUSES_PAR_LES_REGLAGES.items()],
    *[(cas, raison, controle) for cas, (_, _, raison, controle, _) in DEFAUTS.items()
      if cas not in REFUSES_PAR_LES_REGLAGES],
])
def test_chaque_controle_refuse_seul(role_d_essai, monkeypatch, cas, raison, controle):
    """I5 à I10 : un seul défaut à la fois ; le refus nomme le contrôle, le droit (mot de PostgreSQL) et l'objet, mot
    pour mot, et la connexion est fermée sans autre requête. Sur le serveur de test, la première commande est sa
    marque (garde-fou de `pg.ParametresEssais`, erreur n° 14), lue avant les contrôles."""
    p, message, requetes, ouvertes = _refuse(role_d_essai, monkeypatch, cas)
    assert isinstance(p, pg.ParametresEssais) and requetes[0] == "SHOW cluster_name"
    requetes = requetes[1:]
    raison = raison.format(base=p.base)
    assert message == (f"refus de lire comme « {p.utilisateur} » : {raison} ; une lecture de la vraie base passe "
                       "par un utilisateur qui ne peut que lire (décision 39).")
    assert p.mot_de_passe not in message
    assert len(ouvertes) == 1 and ouvertes[0].closed
    rang = [r for r, _, _ in pg.CONTROLES_LECTEUR].index(requetes[-1])
    assert requetes == [r for r, _, _ in pg.CONTROLES_LECTEUR][:rang + 1]
    assert rang == controle


def test_controle_de_la_lecture_seule_refuse_seul(role_d_essai, monkeypatch):
    """I5 : le contrôle de la lecture seule (rang 1) refuse seul une session qui n'est pas en lecture seule, quand les
    réglages du rôle sont ceux de la 011. Un réglage du rôle est vu avant par le contrôle des réglages ; ici, la lecture
    seule est levée par la demande de connexion elle-même (seconde barrière du code)."""
    vrai_connect = pg.psycopg.connect

    def connect(**kw):
        kw["options"] = kw.get("options", "") + " -c default_transaction_read_only=off"
        return vrai_connect(**kw)
    monkeypatch.setattr(pg.psycopg, "connect", connect)
    p = role_d_essai()
    with pytest.raises(pg.ErreurPG) as e:
        pg.ouvrir_lecteur(p)
    assert str(e.value) == (f"refus de lire comme « {p.utilisateur} » : la session n'est pas en lecture seule dès "
                            "l'ouverture (default_transaction_read_only = off) ; une lecture de la vraie base passe "
                            "par un utilisateur qui ne peut que lire (décision 39).")


@pytest.mark.parametrize("cas", [cas for cas, d in DEFAUTS.items() if d[4]])
def test_temoin_chaque_droit_refuse_permet_vraiment_d_ecrire(role_d_essai, cas):
    """I11 : le défaut refusé est réel. Hors du programme, la session lève sa lecture seule et l'écriture passe (puis
    elle est annulée ; une séquence avancée ne revient pas, la base est jetable)."""
    with pg.ouvrir(role_d_essai(cas)) as cx:
        cx.autocommit = True   # le SET vaut pour les transactions suivantes, pas pour une transaction déjà ouverte
        cx.execute("SET default_transaction_read_only = off")
        with cx.transaction(force_rollback=True):
            for sql in DEFAUTS[cas][4]:
                cx.execute(sql)


@pytest.mark.parametrize("objet, sql, attendu", [
    ("table", f"CREATE TABLE {H}.possedee (x int)", "la table essai_hors_public.possedee"),
    ("schéma", "CREATE SCHEMA essai_possede", "le schéma essai_possede"),
    ("fonction", f"CREATE FUNCTION {H}.possedee() RETURNS int LANGUAGE sql AS 'SELECT 1'",
     "la fonction essai_hors_public.possedee()"),
    ("type", f"CREATE TYPE {H}.possede AS ENUM ('a')", "le type essai_hors_public.possede"),
])
def test_propriete_refusee_et_nommee(role_d_essai, base_test, objet, sql, attendu):
    """I9 : être propriétaire d'un objet est refusé (par le contrôle 3 quand la propriété donne un droit non permis,
    sinon par le contrôle 4), et le contrôle 4 nomme l'objet."""
    p = role_d_essai()
    with pg.ouvrir(base_test) as c:
        c.autocommit = True
        c.execute(sql)
        nom = attendu.rsplit(" ", 1)[1]
        genre = {"table": "TABLE", "schéma": "SCHEMA", "fonction": "FUNCTION", "type": "TYPE"}[objet]
        c.execute(f"ALTER {genre} {nom} OWNER TO {p.utilisateur}")
    with pytest.raises(pg.ErreurPG, match="^refus de lire comme"):
        pg.ouvrir_lecteur(p)
    with pg.ouvrir(p) as cx:
        assert cx.execute(pg.CONTROLES_LECTEUR[4][0]).fetchone()[0] == attendu


def test_controle_sans_liste_de_droits_d_ecriture():
    """I12 : le contrôle ne nomme aucun droit d'écriture : il ne nomme que les droits permis."""
    requete = pg.DROITS_VUS + pg.CONTROLES_LECTEUR[3][0]
    for droit in ("INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER", "MAINTAIN", "CREATE", "SET",
                  "ALTER SYSTEM"):
        assert f"'{droit}'" not in requete


# --- le contrôle ne dépend d'aucun réglage (vérification n° 8, constat N1 ; décision 40 ; critères I16 à I18) ---------
# Les refus des pièges sont prouvés par `test_chaque_controle_refuse_seul` (cas de PIEGES) ; leur écriture réelle, par
# `test_temoin_chaque_droit_refuse_permet_vraiment_d_ecrire`.

DROITS_DE_DOCUMENT = "SELECT count(*) FROM {f}aclexplode((SELECT relacl FROM pg_class WHERE oid = 'document'::regclass))"


@pytest.mark.parametrize("piege", list(PIEGES))
def test_temoin_le_piege_cache_les_droits(role_d_essai, piege):
    """I16, I17 (témoin) : dans une session ordinaire du rôle piégé, le chemin de recherche est celui du piège, et
    `aclexplode` sans qualification ne rend aucun droit, quand celle du catalogue en rend. Sans chemin fixé ni
    qualification, le contrôle 3 n'aurait rien vu."""
    with pg.ouvrir(role_d_essai(piege)) as cx:
        assert cx.execute("SHOW search_path").fetchone()[0] == CHEMIN_PIEGE
        assert cx.execute(DROITS_DE_DOCUMENT.format(f="")).fetchone()[0] == 0
        assert cx.execute(DROITS_DE_DOCUMENT.format(f="pg_catalog.")).fetchone()[0] > 0


def _chemins_avant_les_controles(monkeypatch) -> list[str]:
    """Remplace `psycopg.connect` : note le chemin de recherche de chaque session ouverte, avant le premier contrôle."""
    chemins = []
    vrai_connect = pg.psycopg.connect

    def connect(**kw):
        cx = vrai_connect(**kw)
        chemins.append(cx.execute("SHOW search_path").fetchone()[0])   # avant le premier contrôle
        cx.rollback()   # referme la transaction du SHOW, pour qu'`ouvrir_lecteur` passe en autocommit
        return cx
    monkeypatch.setattr(pg.psycopg, "connect", connect)
    return chemins


# Un piège pour le contrôle des réglages : une fausse `unnest` dans `public`, qui ne rend rien. Résolue par le chemin du
# piège, elle cacherait tous les réglages du rôle.
FAUSSE_UNNEST = ("CREATE FUNCTION public.unnest(text[]) RETURNS SETOF text LANGUAGE sql "
                 "AS 'SELECT NULL::text WHERE false'")


@pytest.mark.parametrize("piege", [None, "chemin de recherche de la base"])
def test_chemin_de_recherche_fixe_par_le_code(role_d_essai, base_test, monkeypatch, piege):
    """I18 : quel que soit le réglage de la base, les contrôles tournent sous `CHEMIN_DU_CONTROLE`, et la session rendue
    a le chemin `CHEMIN_DE_LECTURE`. Le piège sans droit en trop : le rôle est accepté. (Le piège du rôle est refusé par
    le contrôle des réglages depuis la 012 : `test_piege_du_role_refuse_par_les_reglages_sans_se_declencher`.)"""
    p = role_d_essai()
    if piege:
        with pg.ouvrir(base_test) as c:
            c.autocommit = True
            for sql in FAUSSE_ACLEXPLODE:
                c.execute(sql)
            c.execute(PIEGES[piege].format(nom=p.utilisateur, base=p.base))
    chemins = _chemins_avant_les_controles(monkeypatch)
    with pg.ouvrir_lecteur(p) as cx:
        assert chemins == [pg.CHEMIN_DU_CONTROLE]
        assert cx.execute("SHOW search_path").fetchone()[0] == pg.CHEMIN_DE_LECTURE
        assert cx.execute("SELECT count(*) FROM document").fetchone()[0] == 0


def test_piege_du_role_refuse_par_les_reglages_sans_se_declencher(role_d_essai, base_test, monkeypatch):
    """I18 depuis la 012 : le rôle a le réglage `search_path` du piège, et `public` a une fausse `aclexplode` et une
    fausse `unnest`. (1) La connexion de lecture est refusée par le contrôle des réglages, qui nomme `search_path`.
    (2) Le piège ne s'est pas déclenché : les contrôles ont tourné sous `CHEMIN_DU_CONTROLE`, et la fausse `unnest`
    n'a pas caché les réglages (sinon le refus dirait « absent : default_transaction_read_only=on », sans `search_path`).
    Témoin : dans une session ordinaire du rôle, la même requête écrite sans `pg_catalog.` ne voit aucun réglage."""
    p = role_d_essai()
    with pg.ouvrir(base_test) as c:
        c.autocommit = True
        for sql in [*FAUSSE_ACLEXPLODE, FAUSSE_UNNEST]:
            c.execute(sql)
        c.execute(PIEGES["chemin de recherche du rôle"].format(nom=p.utilisateur, base=p.base))
    with pg.ouvrir(p) as cx:   # témoin : le piège marche dans une session ordinaire
        assert cx.execute("SHOW search_path").fetchone()[0] == CHEMIN_PIEGE
        sans_qualification = pg.CONTROLES_LECTEUR[0][0].replace("pg_catalog.unnest(", "unnest(")
        assert cx.execute(sans_qualification).fetchone()[0] == (
            "absent : default_transaction_read_only=on (toutes les bases)")
    chemins = _chemins_avant_les_controles(monkeypatch)
    with pytest.raises(pg.ErreurPG) as e:
        pg.ouvrir_lecteur(p)
    assert str(e.value) == (f"refus de lire comme « {p.utilisateur} » : {REFUS_DES_REGLAGES}"
                            f"search_path={CHEMIN_PIEGE} (toutes les bases) ; une lecture de la vraie base passe par "
                            "un utilisateur qui ne peut que lire (décision 39).")
    assert chemins == [pg.CHEMIN_DU_CONTROLE]


def test_fonctions_du_controle_qualifiees():
    """I18 : dans les requêtes des contrôles, tout appel de fonction est qualifié par `pg_catalog.` ; seuls restent les
    mots de SQL (`coalesce`, `IN`, `VALUES`…) et les noms de la requête elle-même."""
    texte = pg.DROITS_VUS + "".join(r for r, _, _ in pg.CONTROLES_LECTEUR)
    texte = re.sub(r"'[^']*'", "''", texte)   # sans les chaînes (expressions régulières, noms traduits)
    appels = set(re.findall(r"(?<![\w.])([A-Za-z_]\w*)\s*\(", texte))
    assert appels <= {"AND", "AS", "FROM", "IN", "LATERAL", "OR", "VALUES", "coalesce", "droits", "v"}, appels
    assert "pg_catalog.aclexplode(" in texte


# I15 : un objet dont les droits n'ont jamais été modifiés (valeur vide dans le catalogue) est évalué avec ses droits
# par défaut. Objets créés par `couverture`, possédés par le rôle d'essai ou non. Attendu : les droits (droit, permis ?)
# que le contrôle voit au rôle ou à PUBLIC. Pour la base : `base_test` a des droits écrits (CONNECT retiré à PUBLIC,
# critère C5 de la vérification n° 10) ; le cas « base » porte donc sur une seconde base, vierge (`{vierge}`), voir
# `_base_vierge`.
DEFAUT_DES_OBJETS = [
    ("base", None, "pg_database", "SELECT oid, 0 FROM pg_database WHERE datname = '{vierge}'",
     {("CONNECT", True), ("TEMPORARY", True)}),
    ("schéma", "CREATE SCHEMA essai_d AUTHORIZATION {nom}", "pg_namespace",
     "SELECT 'essai_d'::regnamespace::oid, 0", {("USAGE", True), ("CREATE", False)}),
    ("table", "CREATE TABLE essai_c.t (x int); ALTER TABLE essai_c.t OWNER TO {nom}", "pg_class",
     "SELECT 'essai_c.t'::regclass::oid, 0",
     {("SELECT", True)} | {(d, False) for d in ("INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER",
                                                "MAINTAIN")}),
    ("colonne", "CREATE TABLE essai_c.u (x int)", "pg_class", "SELECT 'essai_c.u'::regclass::oid, 1", set()),
    ("vue", "CREATE VIEW essai_c.v AS SELECT 1 AS x; ALTER VIEW essai_c.v OWNER TO {nom}", "pg_class",
     "SELECT 'essai_c.v'::regclass::oid, 0",
     {("SELECT", True)} | {(d, False) for d in ("INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER",
                                                "MAINTAIN")}),
    ("séquence", "CREATE SEQUENCE essai_c.s; ALTER SEQUENCE essai_c.s OWNER TO {nom}", "pg_class",
     "SELECT 'essai_c.s'::regclass::oid, 0", {("SELECT", True), ("USAGE", False), ("UPDATE", False)}),
    ("fonction", "CREATE FUNCTION essai_c.f() RETURNS int LANGUAGE sql AS 'SELECT 1'", "pg_proc",
     "SELECT 'essai_c.f()'::regprocedure::oid, 0", {("EXECUTE", True)}),
    ("fonction SECURITY DEFINER", "CREATE FUNCTION essai_c.g() RETURNS int SECURITY DEFINER LANGUAGE sql "
     "AS 'SELECT 1'", "pg_proc", "SELECT 'essai_c.g()'::regprocedure::oid, 0",
     {("EXECUTE (SECURITY DEFINER)", False)}),
    ("type", "CREATE TYPE essai_c.y AS ENUM ('a')", "pg_type", "SELECT 'essai_c.y'::regtype::oid, 0",
     {("USAGE", True)}),
    ("langage", None, "pg_language", "SELECT oid, 0 FROM pg_language WHERE lanname = 'plpgsql'",
     {("USAGE", True)}),
    ("enveloppe de données étrangères", "CREATE FOREIGN DATA WRAPPER essai_w", "pg_foreign_data_wrapper",
     "SELECT oid, 0 FROM pg_foreign_data_wrapper WHERE fdwname = 'essai_w'", set()),
    ("serveur étranger", "CREATE FOREIGN DATA WRAPPER essai_w2; GRANT USAGE ON FOREIGN DATA WRAPPER essai_w2 TO {nom};"
     " CREATE SERVER essai_v FOREIGN DATA WRAPPER essai_w2; ALTER SERVER essai_v OWNER TO {nom}",
     "pg_foreign_server", "SELECT oid, 0 FROM pg_foreign_server WHERE srvname = 'essai_v'", {("USAGE", False)}),
    # `pg_global`, jamais touché par les tests : un droit donné puis retiré (I7, sur `pg_default`) laisse des droits
    # écrits, égaux à ceux par défaut mais plus vides ; on ne peut pas les remettre à vide.
    ("espace de stockage", None, "pg_tablespace", "SELECT oid, 0 FROM pg_tablespace WHERE spcname = 'pg_global'",
     set()),
    ("paramètre", None, "pg_parameter_acl",
     "SELECT oid, 0 FROM pg_parameter_acl WHERE parname = 'session_replication_role'", set()),
    ("grand objet", "SELECT lo_create(434343); ALTER LARGE OBJECT 434343 OWNER TO {nom}", "pg_largeobject",
     "SELECT 434343::oid, 0", {("SELECT", False), ("UPDATE", False)}),
]


@contextlib.contextmanager
def _base_vierge(base_test, objet: str):
    """Pour le cas « base » d'I15 : une seconde base jetable (`couverture_test_…`, nom vérifié) dont les droits ne sont
    jamais modifiés, créée par l'administrateur du serveur de test et effacée à la sortie, même si le test échoue ;
    rend son nom. Pendant qu'elle existe, `PUBLIC` peut s'y connecter : aucune connexion de `lecteur` ne s'ouvre alors
    (seuls l'administrateur et le rôle d'essai se connectent, à `base_test` ; la suite ne tourne pas en parallèle).
    Le rôle d'essai lit ses droits depuis `base_test` : `pg_database` est commun à tout le serveur. Pour les autres
    objets : rien."""
    if objet != "base":
        yield ""
        return
    vierge = PREFIXE_BASE_TEST + secrets.token_hex(4)
    verifier_nom_base_test(vierge)
    with pg.ouvrir(base_test) as admin:
        admin.autocommit = True
        admin.execute(f'CREATE DATABASE "{vierge}"')
        try:
            yield vierge
        finally:
            admin.execute(f'DROP DATABASE IF EXISTS "{vierge}" WITH (FORCE)')


@pytest.mark.parametrize("objet, sql, catalogue, ou, attendu", DEFAUT_DES_OBJETS, ids=[o[0] for o in DEFAUT_DES_OBJETS])
def test_droits_par_defaut_d_un_objet_jamais_modifie(base_test, roles_jetables, objet, sql, catalogue, ou, attendu):
    """I15 : pour chaque type d'objet du tableau des droits permis, un objet dont les droits sont vides dans le
    catalogue est évalué avec ses droits par défaut (`acldefault`) : ceux de PUBLIC, et tous ceux du propriétaire."""
    nom, mot_de_passe = roles_jetables()
    with _base_vierge(base_test, objet) as vierge:
        _droits_par_defaut(base_test, nom, mot_de_passe, objet, sql, catalogue, ou.format(vierge=vierge), attendu)


def _droits_par_defaut(base_test, nom, mot_de_passe, objet, sql, catalogue, ou, attendu):
    with pg.ouvrir(base_test) as c:
        c.autocommit = True
        c.execute("CREATE SCHEMA essai_c")
        c.execute(f"GRANT USAGE ON SCHEMA essai_c TO {nom}")
        for morceau in (sql or "").format(nom=nom).split(";"):
            if morceau.strip():
                c.execute(morceau)
        objet_oid, sous_objet = c.execute(ou).fetchone() or (None, 0)
        if objet_oid is not None and catalogue != "pg_parameter_acl":
            colonne = {"pg_database": "datacl", "pg_namespace": "nspacl", "pg_class": "relacl",
                       "pg_proc": "proacl", "pg_type": "typacl", "pg_language": "lanacl",
                       "pg_foreign_data_wrapper": "fdwacl", "pg_foreign_server": "srvacl",
                       "pg_tablespace": "spcacl", "pg_largeobject": "lomacl"}[catalogue]
            table = "pg_largeobject_metadata" if catalogue == "pg_largeobject" else catalogue
            if sous_objet:
                vide = c.execute("SELECT attacl IS NULL FROM pg_attribute WHERE attrelid = %s AND attnum = %s",
                                 (objet_oid, sous_objet)).fetchone()[0]
            else:
                vide = c.execute(f"SELECT {colonne} IS NULL FROM {table} WHERE oid = %s",
                                 (objet_oid,)).fetchone()[0]
            assert vide, f"les droits de l'objet d'essai ({objet}) ne sont pas vides : le test ne prouverait rien"
    role = dataclasses.replace(base_test, utilisateur=nom, mot_de_passe=mot_de_passe)
    with pg.ouvrir(role) as cx:
        vus = set() if objet_oid is None else set(cx.execute(
            f"WITH {pg.DROITS_VUS} SELECT droit, permis FROM droits "
            "WHERE catalogue = %s::regclass AND objet = %s AND sous_objet = %s",
            (catalogue, objet_oid, sous_objet)).fetchall())
    assert vus == attendu


def _refus(ouvrir, p: pg.Parametres) -> pg.AuthentificationRefusee:
    """L'exception levée par `ouvrir(p)` ; sa trace ne commence qu'ici, sans les variables locales du test."""
    try:
        ouvrir(p).close()
    except pg.AuthentificationRefusee as e:
        return e
    raise AssertionError("authentification acceptée")


@pytest.mark.parametrize("ouvrir", [pg.ouvrir, pg.ouvrir_lecteur], ids=["ouvrir", "ouvrir_lecteur"])
def test_mot_de_passe_refuse_absent_de_l_exception(role_d_essai, ouvrir):
    """Critère C5 (vérification n° 6, trou 3), sur le vrai serveur : un mot de passe faux, réellement fourni et refusé,
    n'est dans rien de ce que porte l'exception, ni dans sa trace avec les variables locales."""
    faux = "faux-" + secrets.token_urlsafe(16)
    e = _refus(ouvrir, dataclasses.replace(role_d_essai(), mot_de_passe=faux))
    assert e.__cause__ is None and e.__context__ is None
    trace = "".join(traceback.TracebackException.from_exception(e, capture_locals=True).format())
    assert "ouvrir" in trace   # la trace a bien été produite, avec ses cadres
    assert (faux in str(e), faux in repr(e), faux in trace) == (False, False, False)
