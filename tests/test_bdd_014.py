"""Migration 014 : une réponse ne sert qu'à son appel (bdd/SCHEMA.md, « Une réponse ne sert qu'à son appel
(migration 014) » ; décision 43 ; erreurs connues n° 41, 44, 45, 47, 51, 52 et 53).

Critères écrits avant le code, validés par Stéphane le 18 déc. 2026 :
- R1 (n° 45) : un doublon de la retenue de son appel est accepté, même avec des réglages écrits autrement ; un doublon
  qui vise une autre page, un autre document, d'autres réglages, une autre image, un autre outil, une autre version,
  un échec, un autre doublon ou une réponse inexistante est refusé par `reponse_outil_doublon_de_meme_appel` ; sur un
  appel sans retenue, le « doublon » d'une autre réponse est refusé, la retenue acceptée, et il y a une réussite ;
- R2 (n° 41) : un bloc reconnu qui cite la retenue de son document, de sa page et de son outil est accepté ; une
  réponse d'un autre document, d'une autre page, en échec, doublon, d'un autre outil, d'une autre version, d'une page
  au-delà de `nb_pages` ou inexistante est refusée par `bloc_reponse_de_sa_page`, comme un bloc `mistral-ocr` qui
  cite une réponse `paddleocr-vl` ; la retenue faite sur une autre image de la même page est acceptée (N2, au code) ;
- R3 : `bloc.document_id` et `bloc.numero_page` sont ceux de la lecture et de la page ; une autre valeur est refusée
  (`bloc_document_de_sa_lecture`, `bloc_numero_de_sa_page`), une valeur absente aussi (23502) ;
- R4 (n° 44) : un `null` est refusé à toute profondeur dans les réglages (`reponse_outil_reglages_sans_null`) ; le
  texte `"null"`, `{}`, `[]`, `false` et `0` sont acceptés ;
- R5 (n° 47) : les formes de nom « outil-version » sur `lecture`, `bloc` et `reponse_outil`, avec les cas d'une
  lecture qui ne vient pas d'un outil (`annotation-humaine`) ; chaque paire acceptée se retrouve en coupant le nom
  exact au premier tiret suivi d'un chiffre ;
- R6 : pour les quatre clés nouvelles, chaque colonne autre que le lien est obligatoire et la clé est en
  `MATCH SIMPLE` ; une colonne calculée ne s'écrit pas (428C9), même vide ;
- R7 : sur une base à 013 qui a une ligne fausse (une par règle), la 014 s'arrête en nommant la règle et l'erreur,
  sans rien changer ; sur des données justes, elle complète `document_id` et `numero_page` depuis le parent, et les
  colonnes calculées sont justes ;
- R8 : après la 014, chaque déclencheur est actif, avec ou sans données ; la 014 ne contient aucune commande de
  transaction ; une panne juste après le `DISABLE TRIGGER` annule tout ;
- R9 : supprimer une lecture entière marche toujours et laisse les réponses, dans l'ordre de migration des clés comme
  dans l'ordre inverse, clés de fin de transaction vérifiées ; le verrou refuse toujours une seconde retenue et ne
  refuse toujours pas un échec ;
- R10 : `SCHEMA.md` décrit la base migrée (aussi `tests/test_bdd_schema.py` et les tests de la 013, inchangés) ;
- R11 : `enregistrement.py` écrit `document_id` et `numero_page` du parent (trois blocs de bout en bout) ;
- R12 (n° 51) : des réglages de 1024 octets binaires au plus sont acceptés ; au-delà, refusés par
  `reponse_outil_reglages_taille`, compressibles ou non, par ajout direct, `INSERT … SELECT` d'une valeur rangée
  compressée et `COPY` ; le pire cas (réglages au ras de la borne, outil et version
  de 64 caractères) est accepté en réussite comme en échec, sans `54000`.
- R13 : une base à 014 remplie de données justes (retenue, échec, doublon, réglages au ras de la borne, outil et
  version de 64 caractères, lecture avec blocs natifs et reconnus, lignes, segments et marques) est sauvegardée par
  `pg_dump`, puis restaurée dans une base neuve du serveur de test : par `pg_restore` (format personnalisé) et par
  `psql` (format texte). Elle revient sans erreur, identique : colonnes, contraintes, index, déclencheurs actifs, et
  contenu (nombre de lignes et empreinte `md5` de chaque table). Deux témoins, sur une copie altérée de la sauvegarde
  au format texte : T13a, des réglages grossis au-delà de la borne, fait échouer la restauration sur
  `reponse_outil_reglages_taille` ; T13b, un caractère changé dans un `markdown`, restauré sans erreur, est vu par la
  comparaison. Si `pg_dump`, `pg_restore` ou `psql` (version 18) manque, R13 échoue : il n'est jamais sauté.

Ajoutés le 18 déc. 2026 après la vérification n° 14 (erreurs n° 52 et 53), validés par Stéphane :
- R14 (n° 53) : supprimer une lecture entière (pages, blocs natifs et reconnus, lignes, segments, marques) efface tout
  sauf les réponses, validé (fin de transaction comprise), quel que soit l'ordre des déclencheurs de clé : ordre de
  migration ; ordre inverse (`page_lecture_id_fkey` recréée, l'ordre que donne un compteur d'OID qui franchit un
  seuil) ; base restaurée par `pg_dump` et `psql`. Chaque test vérifie d'abord que l'ordre voulu est bien en place ;
- R14b (n° 53) : par le catalogue, chaque clé `ON DELETE CASCADE` vers une table gardée par `<table>_en_cascade` part
  d'un parent que ce déclencheur accepte (`tests/test_bdd_schema.py`, règle générale) ;
- R15 (n° 52) : la borne des réglages donne la même réponse par ajout direct, `INSERT … SELECT` d'une valeur rangée
  compressée et `COPY` ; ce qui est accepté par ces trois voies se restaure ;
- R16 (n° 52) : par le catalogue, aucune règle de la base ne mesure une colonne nue par `pg_column_size`,
  `pg_column_compression` ou `pg_column_toast_chunk_id` (`tests/test_bdd_schema.py`, règle générale).

Chaque critère a son témoin : une copie fautive de la 014, placée dans `SOURCE_014` par une copie de ce fichier
(dossier de travail, jamais dans tests/), sur laquelle le critère doit échouer. Données fictives, base jetable
`couverture_test_…`, serveur de test."""

import dataclasses
import os
import re
import secrets
import shutil
import subprocess

import psycopg
import pytest

from couverture import migrations as mg
from couverture import pg
from couverture.document import enregistrement as en
from test_bdd_001 import document, lecture
from conftest import PREFIXE_BASE_TEST, verifier_nom_base_test
from test_bdd_002 import bloc, page
from test_bdd_003 import ligne, segment
from test_bdd_008 import IMAGE, echec, marque, reponse
from test_bdd_schema import MIGRATIONS, ecarts_avec_schema, tables_ecrites

# La 014 essayée : la vraie, sauf dans une copie de témoin. None : la base s'arrête à la 013.
SOURCE_014 = MIGRATIONS / "014_reponse_de_son_appel.sql"

CLE = psycopg.errors.ForeignKeyViolation
CONTROLE = psycopg.errors.CheckViolation
AUTRE_IMAGE = "d" * 64
NOUVELLES_CLES = ("reponse_outil_doublon_de_meme_appel", "bloc_reponse_de_sa_page", "bloc_document_de_sa_lecture",
                  "bloc_numero_de_sa_page")


# --- bases et aides -------------------------------------------------------------------------------------------------

def dossier(tmp_path, avec_014=True):
    """Les migrations 000 à 013 du projet, et la 014 essayée (`SOURCE_014`) si `avec_014`."""
    d = tmp_path / ("avec_014" if avec_014 else "jusqu_a_013")
    d.mkdir(exist_ok=True)
    for m in mg.lister(MIGRATIONS):
        if m.numero <= 13:
            shutil.copyfile(m.chemin, d / m.chemin.name)
    if avec_014 and SOURCE_014 is not None:
        shutil.copyfile(SOURCE_014, d / "014_reponse_de_son_appel.sql")
    return d


@pytest.fixture
def base(base_test, tmp_path):
    """Comme `base_migree`, avec la 014 essayée : tout le test dans une seule transaction."""
    with pg.ouvrir(base_test) as cx:
        mg.migrer(cx, dossier(tmp_path), rapporter=lambda _: None)
        cx.autocommit = True
        with cx.transaction():
            yield cx


@pytest.fixture
def base_013(base_test, tmp_path):
    """Une base migrée jusqu'à 013, en validation automatique ; rend (paramètres, connexion, dossier avec la 014)."""
    with pg.ouvrir(base_test) as cx:
        mg.migrer(cx, dossier(tmp_path, avec_014=False), rapporter=lambda _: None)
        cx.autocommit = True
        yield base_test, cx, dossier(tmp_path)


def appliquees(cx) -> list[int]:
    return [a.numero for a in mg.lire_appliquees(cx) or []]


def refuse(cx, classe, contrainte, faire):
    """`faire()` est refusé par une erreur `classe` qui nomme `contrainte`, y compris par une clé vérifiée en fin de
    transaction (`bloc_document_de_sa_lecture`) : elle est vérifiée tout de suite, dans le point de reprise."""
    with pytest.raises(classe) as e, cx.transaction():
        faire()
        cx.execute("SET CONSTRAINTS ALL IMMEDIATE")
    assert e.value.diag.constraint_name == contrainte


def reconnu(cx, page_id, reponse_id, outil="paddleocr-vl", version_outil="3.7.0", ordre=1):
    return bloc(cx, page_id, ordre=ordre, outil=outil, version_outil=version_outil, source_texte="reconnu",
                reponse_outil_id=reponse_id)


def declencheurs(cx) -> dict[str, str]:
    """Chaque déclencheur écrit par les migrations (gels de la 009, ajouts de la 010…) et son état."""
    return dict(cx.execute("SELECT tgname, tgenabled FROM pg_trigger WHERE NOT tgisinternal").fetchall())


def tous_actifs(cx):
    """Chaque déclencheur est actif ; s'il y a des blocs, en modifier un est refusé par le gel de la 009."""
    etats = declencheurs(cx)
    assert etats and {n: e for n, e in etats.items() if e != "O"} == {}
    if cx.execute("SELECT count(*) FROM bloc").fetchone()[0]:
        with pytest.raises(psycopg.errors.RaiseException, match="ne change plus"), cx.transaction():
            cx.execute("UPDATE bloc SET ordre = ordre")


# --- R1 : un doublon vise la retenue de son propre appel (n° 45) -----------------------------------------------------

@pytest.fixture
def appel(base):
    """Un document et la réponse retenue de l'appel par défaut (page 1, PaddleOCR-VL 3.7.0)."""
    d = document(base)
    return base, d, reponse(base, d)


def test_r1_doublon_de_la_retenue_de_son_appel_accepte(appel):
    cx, d, r = appel
    dd = reponse(cx, d, reglages='{ "orientation_lignes" : false,"dpi":200.0 }', doublon_de=r)
    assert cx.execute("SELECT doublon_de, retenue FROM reponse_outil WHERE id = %s", (dd,)).fetchone() == (r, False)


CIBLES_FAUSSES = {
    "autre page": lambda cx, d, r: reponse(cx, d, numero_page=2),
    "autre document": lambda cx, d, r: reponse(cx, document(cx, empreinte="e" * 64)),
    "autres réglages": lambda cx, d, r: reponse(cx, d, reglages='{"dpi": 300, "orientation_lignes": false}'),
    "autre image": lambda cx, d, r: reponse(cx, d, empreinte_image=AUTRE_IMAGE),
    "autre outil": lambda cx, d, r: reponse(cx, d, outil="pp-ocr", version_outil="3.0"),
    "autre version": lambda cx, d, r: reponse(cx, d, version_outil="3.7.1"),
    "un échec": lambda cx, d, r: echec(cx, d),
    "un autre doublon": lambda cx, d, r: reponse(cx, d, doublon_de=r),
    "inexistante": lambda cx, d, r: 999_999,
}


@pytest.mark.parametrize("cas", CIBLES_FAUSSES)
def test_r1_doublon_hors_de_son_appel_refuse(appel, cas):
    cx, d, r = appel
    cible = CIBLES_FAUSSES[cas](cx, d, r)
    refuse(cx, CLE, "reponse_outil_doublon_de_meme_appel", lambda: reponse(cx, d, doublon_de=cible))


def test_r1_appel_sans_retenue_garde_une_seule_reussite(appel):
    """Cas E2 de la vérification n° 13 : le faux doublon passait hors du verrou, puis la retenue."""
    cx, d, r = appel
    refuse(cx, CLE, "reponse_outil_doublon_de_meme_appel", lambda: reponse(cx, d, numero_page=3, doublon_de=r))
    reponse(cx, d, numero_page=3)
    assert cx.execute("SELECT count(*) FROM reponse_outil WHERE numero_page = 3 AND erreur IS NULL").fetchone() == (1,)


# --- R2 : un bloc reconnu vise la retenue de son document, de sa page et de son outil (n° 41) -------------------------

@pytest.fixture
def lect(appel):
    """Une lecture du document, sa page 1 et sa page 2, et la retenue de la page 1."""
    cx, d, r = appel
    lid = lecture(cx, d)
    return cx, d, r, page(cx, lid), page(cx, lid, numero=2)


def test_r2_bloc_qui_cite_sa_retenue_accepte(lect):
    cx, _, r, p, _ = lect
    b = reconnu(cx, p, r)
    assert cx.execute("SELECT reponse_outil_id, vise_une_retenue FROM bloc WHERE id = %s", (b,)).fetchone() == (r, True)


REPONSES_FAUSSES = {
    "autre document": lambda cx, d, r: reponse(cx, document(cx, empreinte="e" * 64)),
    "autre page": lambda cx, d, r: reponse(cx, d, numero_page=2),
    "en échec": lambda cx, d, r: echec(cx, d),
    "doublon": lambda cx, d, r: reponse(cx, d, doublon_de=r),
    "autre outil": lambda cx, d, r: reponse(cx, d, outil="pp-ocr", version_outil="3.0"),
    "autre version": lambda cx, d, r: reponse(cx, d, version_outil="3.7.1"),
    "page au-delà de nb_pages": lambda cx, d, r: reponse(cx, d, numero_page=49),
    "inexistante": lambda cx, d, r: 999_999,
}


@pytest.mark.parametrize("cas", REPONSES_FAUSSES)
def test_r2_bloc_qui_cite_une_autre_reponse_refuse(lect, cas):
    cx, d, r, p, _ = lect
    autre = REPONSES_FAUSSES[cas](cx, d, r)
    refuse(cx, CLE, "bloc_reponse_de_sa_page", lambda: reconnu(cx, p, autre))


def test_r2_bloc_mistral_qui_cite_paddleocr_refuse(lect):
    cx, _, r, p, _ = lect
    refuse(cx, CLE, "bloc_reponse_de_sa_page", lambda: reconnu(cx, p, r, outil="mistral-ocr", version_outil="2505"))


def test_r2_retenue_d_une_autre_image_de_la_page_acceptee(lect):
    """N2 : la base ne connaît pas l'image d'un bloc ; le choix de la bonne image est une règle du code."""
    cx, d, _, p, _ = lect
    reconnu(cx, p, reponse(cx, d, empreinte_image=AUTRE_IMAGE))


# --- R3 : le document et le numéro de page d'un bloc sont ceux de sa lecture et de sa page --------------------------

def test_r3_document_et_numero_du_parent(lect):
    cx, d, _, p, p2 = lect
    b1, b2 = bloc(cx, p), bloc(cx, p2)
    assert cx.execute("SELECT id, document_id, numero_page FROM bloc ORDER BY id").fetchall() == [(b1, d, 1),
                                                                                                   (b2, d, 2)]


@pytest.mark.parametrize("champ, contrainte", [("document_id", "bloc_document_de_sa_lecture"),
                                               ("numero_page", "bloc_numero_de_sa_page")])
def test_r3_autre_valeur_refusee(lect, champ, contrainte):
    cx, _, _, p, _ = lect
    autre = {"document_id": document(cx, empreinte="e" * 64), "numero_page": 2}[champ]
    refuse(cx, CLE, contrainte, lambda: bloc(cx, p, **{champ: autre}))


@pytest.mark.parametrize("champ", ["document_id", "numero_page"])
def test_r3_valeur_absente_refusee(lect, champ):
    cx, _, _, p, _ = lect
    with pytest.raises(psycopg.errors.NotNullViolation) as e, cx.transaction():
        bloc(cx, p, **{champ: None})
    assert e.value.diag.column_name == champ


# --- R4 : aucun null dans les réglages, à aucune profondeur (n° 44) --------------------------------------------------

@pytest.mark.parametrize("reglages", ['{"a": null}', '{"l": ["fr", null]}', '{"l": [[null]]}', '{"l": [{"a": null}]}',
                                      '{"o": {"p": [1, null]}}'])
def test_r4_null_refuse_a_toute_profondeur(appel, reglages):
    cx, d, _ = appel
    refuse(cx, CONTROLE, "reponse_outil_reglages_sans_null", lambda: reponse(cx, d, reglages=reglages))


def test_r4_valeurs_sans_null_acceptees(appel):
    cx, d, _ = appel
    for reglages in ('{"a": "null"}', "{}", '{"l": []}', '{"b": false}', '{"n": 0}'):
        reponse(cx, d, reglages=reglages)
    assert cx.execute("SELECT count(*) FROM reponse_outil").fetchone() == (6,)


# --- R5 : les formes de nom « outil-version » (n° 47) ---------------------------------------------------------------

NOMS_ACCEPTES = [("paddleocr-vl", "3.7.0"), ("mistral-ocr", "2505"), ("claude-sonnet", "5-5"), ("pymupdf", "1.26.4"),
                 ("pp-ocr", "3.0"), ("gpt", "4o-2024-08-06"), ("pymupdf", "1.26.4+cpu"), ("docling", "2.0.0rc1"),
                 ("olmocr", "1.0.0-beta.2"), ("annotation-humaine", "1"), ("annotation-humaine", "2"),
                 ("a" * 64, "1" * 64)]
OUTILS_REFUSES = ["PaddleOCR-VL", " paddleocr-vl", "paddleocr-vl ", "paddle_ocr", "paddleocr.vl", "gpt-4o",
                  "annotation humaine", "Annotation-Humaine", "annotation_humaine", "a" * 65, ""]
VERSIONS_REFUSEES = ["v3.7.0", "latest", " 3.7.0", "3.7.0 ", "v1", "guide-1", "1" * 65, ""]


def ecrire_nom(table, cx, d, p, outil, version, rang):
    if table == "lecture":
        return lecture(cx, d, outil=outil, version=version)
    if table == "bloc":
        return bloc(cx, p, ordre=rang, outil=outil, version_outil=version)
    return reponse(cx, d, numero_page=rang, outil=outil, version_outil=version)


def decouper(nom: str) -> tuple[str, str]:
    """Le nom exact coupé au premier tiret suivi d'un chiffre (règle générale de SCHEMA.md)."""
    m = re.fullmatch(r"(.*?)-(\d.*)", nom)
    return m.group(1), m.group(2)


@pytest.mark.parametrize("table", ["lecture", "bloc", "reponse_outil"])
def test_r5_noms_acceptes(base, table):
    cx = base
    d = document(cx)
    p = page(cx, lecture(cx, d))
    for rang, (outil, version) in enumerate(NOMS_ACCEPTES, start=1):
        ecrire_nom(table, cx, d, p, outil, version, rang)


@pytest.mark.parametrize("table", ["lecture", "bloc", "reponse_outil"])
def test_r5_noms_refuses(base, table):
    cx = base
    d = document(cx)
    p = page(cx, lecture(cx, d))
    rates = []
    essais = [(o, "1.0", f"{table}_outil_forme") for o in OUTILS_REFUSES]
    essais += [("pymupdf", v, f"{table}_version_forme") for v in VERSIONS_REFUSEES]
    for rang, (outil, version, contrainte) in enumerate(essais, start=1):
        try:
            with cx.transaction():
                ecrire_nom(table, cx, d, p, outil, version, rang)
            rates.append(f"{outil!r} / {version!r} : accepté")
        except CONTROLE as e:
            if e.diag.constraint_name != contrainte:
                rates.append(f"{outil!r} / {version!r} : refusé par {e.diag.constraint_name}")
    assert rates == []


@pytest.mark.parametrize("outil, version", NOMS_ACCEPTES)
def test_r5_decoupage_unique(outil, version):
    assert decouper(f"{outil}-{version}") == (outil, version)


# --- R6 : aucune colonne vide ne fait échapper une clé ---------------------------------------------------------------

def test_r6_colonnes_obligatoires_et_match_simple(base):
    cles = {nom: (match, obligatoires) for nom, match, obligatoires in base.execute(
        """SELECT c.conname, c.confmatchtype,
                  array(SELECT a.attnotnull FROM unnest(c.conkey) WITH ORDINALITY k(n, o)
                        JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = k.n ORDER BY k.o)
           FROM pg_constraint c WHERE c.contype = 'f' AND c.conname = ANY(%s)""", (list(NOUVELLES_CLES),))}
    assert set(cles) == set(NOUVELLES_CLES)
    for nom, (match, obligatoires) in cles.items():
        assert match == "s", nom
        assert len(obligatoires) >= 2 and all(obligatoires[1:]), nom


def test_r6_doublon_d_un_echec_avec_colonne_calculee_vide_refuse(appel):
    cx, d, _ = appel
    e = echec(cx, d)
    with pytest.raises(psycopg.errors.GeneratedAlways), cx.transaction():
        cx.execute("INSERT INTO reponse_outil (document_id, numero_page, outil, version_outil, reglages, materiel,"
                   " empreinte_image, contenu, empreinte, duree_ms, prix, doublon_de, vise_une_retenue)"
                   " SELECT document_id, numero_page, outil, version_outil, reglages, materiel, empreinte_image,"
                   " 'x', %s, 1, 0, id, NULL FROM reponse_outil WHERE id = %s", ("c" * 64, e))


def test_r6_bloc_qui_cite_un_echec_avec_colonne_calculee_vide_refuse(lect):
    cx, d, _, p, _ = lect
    e = echec(cx, d)
    with pytest.raises(psycopg.errors.GeneratedAlways), cx.transaction():
        cx.execute("INSERT INTO bloc (lecture_id, document_id, page_id, numero_page, ordre, type_bloc, zone, x0, y0,"
                   " x1, y1, outil, version_outil, source_texte, reponse_outil_id, regle_aiguillage, vise_une_retenue)"
                   " SELECT p.lecture_id, %s, p.id, p.numero, 9, 'texte', 'corps', 0, 0, 10, 10, 'paddleocr-vl',"
                   " '3.7.0', 'reconnu', %s, 'essai', NULL FROM page p WHERE p.id = %s", (d, e, p))


def test_r6_retenue_ne_s_ecrit_pas(appel):
    cx, d, r = appel
    with pytest.raises(psycopg.errors.GeneratedAlways), cx.transaction():
        cx.execute("INSERT INTO reponse_outil (document_id, numero_page, outil, version_outil, reglages, materiel,"
                   " empreinte_image, erreur, duree_ms, prix, retenue) VALUES (%s, 5, 'paddleocr-vl', '3.7.0', '{}',"
                   " 'gpu', %s, 'délai dépassé', 1, 0, true)", (d, "b" * 64))


# --- R7 : la 014 sur une base qui a déjà des données -----------------------------------------------------------------

def photo(cx) -> tuple:
    """Colonnes, contraintes et contenu de chaque table : de quoi voir que rien n'a changé."""
    colonnes = cx.execute("SELECT table_name, column_name, is_nullable, data_type FROM information_schema.columns"
                          " WHERE table_schema = 'public' ORDER BY 1, 2").fetchall()
    contraintes = cx.execute("SELECT conrelid::regclass::text, conname, pg_get_constraintdef(oid) FROM pg_constraint"
                             " WHERE connamespace = 'public'::regnamespace ORDER BY 1, 2").fetchall()
    tables = [t for (t,) in cx.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"
                                       " AND table_type = 'BASE TABLE' ORDER BY 1")]
    contenu = [(t, cx.execute(f"SELECT count(*), md5(coalesce(string_agg(x::text, '|' ORDER BY x::text), ''))"
                              f" FROM {t} x").fetchone()) for t in tables]
    return colonnes, contraintes, contenu, declencheurs(cx)


def _faux_doublon(cx):
    d = document(cx)
    reponse(cx, d, numero_page=2, doublon_de=reponse(cx, d))


def _faux_bloc(cx):
    d = document(cx)
    autre = reponse(cx, document(cx, empreinte="e" * 64))
    with cx.transaction():
        reconnu(cx, page(cx, lecture(cx, d)), autre)


def _bloc_mal_nomme(cx):
    with cx.transaction():
        bloc(cx, page(cx, lecture(cx, document(cx))), version_outil="v2.2")


def _lecture_mal_nommee(cx):
    lecture(cx, document(cx), outil="PyMuPDF")


DONNEES_FAUSSES = {
    "n° 45 doublon hors de son appel": (_faux_doublon, r"1 réponse\(s\) doublon .* erreur n° 45"),
    "n° 41 bloc qui cite un autre document": (_faux_bloc, r"1 bloc\(s\) reconnu\(s\) .* erreur n° 41"),
    "n° 44 null dans une liste": (lambda cx: reponse(cx, document(cx), reglages='{"l": ["fr", null]}'),
                                  r"1 réponse\(s\) ont une valeur null .* erreur n° 44"),
    "n° 51 réglages trop gros, compressibles": (
        lambda cx: reponse(cx, document(cx), reglages='{"x": "' + "a" * 5000 + '"}'),
        r"1 réponse\(s\) ont des réglages de plus de 1024 octets .* erreur n° 51"),
    "n° 47 lecture": (_lecture_mal_nommee, r"1 lecture\(s\) ont un outil .* erreur n° 47"),
    "n° 47 bloc": (_bloc_mal_nomme, r"1 bloc\(s\) ont un outil .* erreur n° 47"),
    "n° 47 réponse": (lambda cx: reponse(cx, document(cx), outil="PaddleOCR-VL"),
                      r"1 réponse\(s\) ont un outil .* erreur n° 47"),
}


@pytest.mark.parametrize("cas", DONNEES_FAUSSES)
def test_r7_donnee_fausse_arrete_la_014_sans_rien_changer(base_013, cas):
    _, cx, avec_014 = base_013
    fabriquer, message = DONNEES_FAUSSES[cas]
    fabriquer(cx)
    avant = photo(cx)
    with pytest.raises(mg.ErreurMigration, match="migration 014 refusée : " + message):
        mg.migrer(cx, avec_014, rapporter=lambda _: None)
    assert max(appliquees(cx)) == 13
    assert photo(cx) == avant


def test_r7_donnees_justes_completees(base_013):
    _, cx, avec_014 = base_013
    d = document(cx)
    r = reponse(cx, d)
    e = echec(cx, d)
    dd = reponse(cx, d, doublon_de=r)
    with cx.transaction():
        lid = lecture(cx, d)
        p1, p2 = page(cx, lid), page(cx, lid, numero=2)
        blocs = [bloc(cx, p1), reconnu(cx, p1, r, ordre=2), bloc(cx, p2)]
    mg.migrer(cx, avec_014, rapporter=lambda _: None)
    assert 14 in appliquees(cx)
    assert cx.execute("SELECT b.id, b.document_id, b.numero_page FROM bloc b ORDER BY b.id").fetchall() == [
        (blocs[0], d, 1), (blocs[1], d, 1), (blocs[2], d, 2)]
    assert cx.execute("SELECT id, retenue, vise_une_retenue FROM reponse_outil ORDER BY id").fetchall() == [
        (r, True, True), (e, False, True), (dd, False, True)]
    assert cx.execute("SELECT DISTINCT vise_une_retenue FROM bloc").fetchall() == [(True,)]
    tous_actifs(cx)


# --- R8 : le gel est remis, et la 014 tient dans une seule transaction ----------------------------------------------

def test_r8_declencheurs_actifs_sans_donnees(base):
    tous_actifs(base)


def test_r8_la_014_sans_commande_de_transaction():
    texte = SOURCE_014.read_text(encoding="utf-8")
    sans_commentaires = "\n".join(ligne.split("--")[0] for ligne in texte.splitlines())
    sans_commentaires = re.sub(r"\$\$.*?\$\$", "", sans_commentaires, flags=re.DOTALL)   # corps de DO : BEGIN … END
    assert not re.search(r"(?i)\b(BEGIN|COMMIT|ROLLBACK|SAVEPOINT|RELEASE|END\s*;|START\s+TRANSACTION)\b",
                         sans_commentaires)


def test_r8_panne_apres_le_disable_trigger_annule_tout(base_013, tmp_path):
    _, cx, avec_014 = base_013
    with cx.transaction():
        bloc(cx, page(cx, lecture(cx, document(cx))))
    avant = photo(cx)
    texte = (avec_014 / "014_reponse_de_son_appel.sql").read_text(encoding="utf-8")
    leve = "ALTER TABLE bloc DISABLE TRIGGER bloc_figee;"
    coupure = texte.index(leve) + len(leve)
    en_panne = tmp_path / "en_panne"
    shutil.copytree(avec_014, en_panne)
    (en_panne / "014_reponse_de_son_appel.sql").write_text(texte[:coupure] + "\nSELECT 1 / 0;\n", encoding="utf-8")
    with pytest.raises(mg.ErreurMigration, match="division by zero"):
        mg.migrer(cx, en_panne, rapporter=lambda _: None)
    assert max(appliquees(cx)) == 13
    assert photo(cx) == avant


# --- R9 : ce qui ne doit pas changer --------------------------------------------------------------------------------

def ordre_sur_lecture(cx) -> list[str]:
    """Les deux chemins vers les blocs d'une lecture, dans l'ordre où PostgreSQL déclenche leurs clés à la suppression
    d'une lecture (ordre des noms des déclencheurs, donc de leurs OID)."""
    return [c for (c,) in cx.execute(
        "SELECT c.conname FROM pg_trigger g JOIN pg_constraint c ON c.oid = g.tgconstraint"
        " JOIN pg_proc f ON f.oid = g.tgfoid WHERE g.tgrelid = 'lecture'::regclass"
        " AND f.proname IN ('RI_FKey_cascade_del', 'RI_FKey_noaction_del')"
        " AND c.conname IN ('bloc_document_de_sa_lecture', 'page_lecture_id_fkey') ORDER BY g.tgname").fetchall()]


MIGRATION = ["page_lecture_id_fkey", "bloc_document_de_sa_lecture"]
INVERSE = MIGRATION[::-1]


def inverser_ordre(cx):
    """Recrée `page_lecture_id_fkey` à l'identique : son déclencheur prend un OID plus grand et passe après celui de
    `bloc_document_de_sa_lecture`. C'est l'ordre que donnent une restauration, ou une 014 appliquée quand le compteur
    d'OID du serveur franchit un seuil (99 999 → 100 000) : vérification n° 14, constat B."""
    defn = cx.execute("SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname = 'page_lecture_id_fkey'"
                      ).fetchone()[0]
    cx.execute("ALTER TABLE page DROP CONSTRAINT page_lecture_id_fkey")
    cx.execute(f"ALTER TABLE page ADD CONSTRAINT page_lecture_id_fkey {defn}")
    assert ordre_sur_lecture(cx) == INVERSE


@pytest.mark.parametrize("ordre", ["migration", "inverse"])
def test_r9_supprimer_une_lecture_garde_les_reponses(base, ordre):
    cx = base
    if ordre == "inverse":
        inverser_ordre(cx)
    assert ordre_sur_lecture(cx) == {"migration": MIGRATION, "inverse": INVERSE}[ordre]
    d = document(cx)
    r = reponse(cx, d)
    lid = lecture(cx, d)
    p, p2 = page(cx, lid), page(cx, lid, numero=2)
    reconnu(cx, p, r)
    bloc(cx, p, ordre=2)
    bloc(cx, p2)
    cx.execute("DELETE FROM lecture")
    cx.execute("SET CONSTRAINTS ALL IMMEDIATE")   # les clés de fin de transaction, vérifiées ici
    assert cx.execute("SELECT (SELECT count(*) FROM bloc), (SELECT count(*) FROM page),"
                      " (SELECT count(*) FROM reponse_outil)").fetchone() == (0, 0, 1)


def test_r9_le_verrou_refuse_une_seconde_retenue_et_pas_un_echec(appel):
    cx, d, _ = appel
    refuse(cx, psycopg.errors.UniqueViolation, "reponse_outil_une_reussie", lambda: reponse(cx, d))
    echec(cx, d)


# --- R10 : SCHEMA.md décrit la base ---------------------------------------------------------------------------------

def test_r10_schema_md_decrit_la_base(base):
    ecarts = ecarts_avec_schema(base, tables_ecrites())
    assert not ecarts, "écarts entre la base et SCHEMA.md :\n" + "\n".join(ecarts)


# --- R11 : le code d'insertion écrit le document et le numéro de page de chaque bloc --------------------------------

def test_r11_enregistrement_ecrit_document_et_numero(base, tmp_path):
    from test_document_controle import bloc_texte, ligne
    from test_document_controle import lecture as lecture_lue
    from test_document_controle import page as page_lue

    fichier = tmp_path / "cg-fictives.pdf"
    fichier.write_bytes(b"%PDF-1.7\n% fichier fictif pour les tests\n")
    lue = lecture_lue(page_lue(1, bloc_texte(ligne("En-tête", y=110), zone="en_tete"),
                               bloc_texte(ligne("Sont exclus les dommages", y=120))),
                      page_lue(2, bloc_texte(ligne("Article 4", y=120))))
    e = en.enregistrer(base, fichier, lue)
    lignes = base.execute("SELECT b.document_id, b.numero_page, l.document_id, p.numero FROM bloc b"
                          " JOIN page p ON p.id = b.page_id JOIN lecture l ON l.id = p.lecture_id"
                          " ORDER BY p.numero, b.ordre").fetchall()
    assert lignes == [(e.document_id, 1, e.document_id, 1), (e.document_id, 1, e.document_id, 1),
                      (e.document_id, 2, e.document_id, 2)]


# --- R12 : la taille des réglages est bornée (n° 51) ---------------------------------------------------------------

def aleatoires(cx, octets_max=1024):
    """Des réglages incompressibles, les plus gros dont la taille binaire ne dépasse pas `octets_max` ; et les mêmes
    avec deux caractères de plus."""
    texte = secrets.token_hex(octets_max)
    n = octets_max
    while cx.execute("SELECT pg_column_size(%s::jsonb)", ('{"o": "' + texte[:n] + '"}',)).fetchone()[0] > octets_max:
        n -= 1
    return '{"o": "' + texte[:n] + '"}', '{"o": "' + texte[:n + 2] + '"}'


def test_r12_au_ras_de_la_borne_accepte_au_dela_refuse(appel):
    cx, d, _ = appel
    juste, trop = aleatoires(cx)
    assert cx.execute("SELECT pg_column_size(%s::jsonb), pg_column_size(%s::jsonb)", (juste, trop)).fetchone()[1] > 1024
    reponse(cx, d, numero_page=2, reglages=juste)
    refuse(cx, CONTROLE, "reponse_outil_reglages_taille", lambda: reponse(cx, d, numero_page=3, reglages=trop))


VOIES = ("ajout direct", "INSERT … SELECT", "COPY")
COLONNES = ("document_id, numero_page, outil, version_outil, reglages, materiel, empreinte_image, contenu, markdown,"
            " duree_ms, prix, empreinte")


def par_voie(cx, voie, d, numero_page, reglages):
    """Enregistre une réponse réussie aux réglages `reglages` (texte JSON) par `voie`. Pour `INSERT … SELECT`, la
    valeur est d'abord rangée dans une table, comme PostgreSQL la range (compressée si la ligne est grande) : elle
    arrive à `reponse_outil` telle qu'elle est rangée (vérification n° 14, constat A)."""
    if voie == "ajout direct":
        reponse(cx, d, numero_page=numero_page, reglages=reglages)
    elif voie == "INSERT … SELECT":
        cx.execute("CREATE TEMP TABLE IF NOT EXISTS source_reglages (r jsonb)")
        cx.execute("TRUNCATE source_reglages")
        cx.execute("INSERT INTO source_reglages VALUES (%s::jsonb)", (reglages,))
        cx.execute(f"INSERT INTO reponse_outil ({COLONNES}) SELECT %s, %s, 'paddleocr-vl', '3.7.0', r, 'gpu', %s,"
                   " '{}', '', 10, 0, %s FROM source_reglages", (d, numero_page, IMAGE, "c" * 64))
    else:
        with cx.cursor().copy(f"COPY reponse_outil ({COLONNES}) FROM STDIN") as c:
            c.write_row((d, numero_page, "paddleocr-vl", "3.7.0", reglages, "gpu", IMAGE, "{}", "", 10, 0, "c" * 64))


COMPRESSIBLE = '{"k": "' + "a" * 3000 + '"}'   # 3017 octets binaires, rangée compressée en une soixantaine


def test_r12_la_source_compressible_est_rangee_compressee(appel):
    """Le cas d'`INSERT … SELECT` porte bien sur une valeur rangée compressée (sinon R12 et R15 ne prouvent rien)."""
    cx, _, _ = appel
    cx.execute("CREATE TEMP TABLE source_reglages (r jsonb)")
    cx.execute("INSERT INTO source_reglages VALUES (%s::jsonb)", (COMPRESSIBLE,))
    rangee, binaire = cx.execute("SELECT pg_column_size(r), pg_column_size(r::text::jsonb) FROM source_reglages"
                                 ).fetchone()
    assert binaire > 1024 >= rangee


@pytest.mark.parametrize("voie", VOIES)
@pytest.mark.parametrize("reglages", ['{"o": "' + secrets.token_hex(2500) + '"}', '{"o": "' + "a" * 5000 + '"}',
                                      COMPRESSIBLE], ids=["5 Ko aléatoires", "5 Ko compressibles", "3 Ko compressibles"])
def test_r12_gros_reglages_refuses_par_la_borne(appel, reglages, voie):
    cx, d, _ = appel
    refuse(cx, CONTROLE, "reponse_outil_reglages_taille", lambda: par_voie(cx, voie, d, 2, reglages))


def test_r12_pire_cas_accepte_en_reussite_et_en_echec(appel):
    cx, d, _ = appel
    juste, _ = aleatoires(cx)
    chiffres_lettres = "abcdefghijklmnopqrstuvwxyz0123456789"
    outil = "a" + "".join(secrets.choice(chiffres_lettres) for _ in range(63))
    version = "1" + "".join(secrets.choice(chiffres_lettres) for _ in range(63))
    reponse(cx, d, numero_page=2, reglages=juste, outil=outil, version_outil=version)
    echec(cx, d, numero_page=2, reglages=juste, outil=outil, version_outil=version)
    reponse(cx, d, numero_page=2, reglages=juste, outil=outil, version_outil=version,
            doublon_de=cx.execute("SELECT id FROM reponse_outil WHERE outil = %s AND retenue", (outil,)).fetchone()[0])


# --- R13 : sauvegarde par pg_dump, restauration dans une base neuve -------------------------------------------------

def outil_client(nom: str) -> str:
    """Le chemin de `nom` (pg_dump, pg_restore, psql), en version 18 comme le serveur. Absent ou d'une autre version :
    le test échoue, il n'est jamais sauté (SCHEMA.md, « Les tests »)."""
    chemin = shutil.which(nom)
    if chemin is None:
        pytest.fail(f"{nom} introuvable : installer les outils clients de PostgreSQL 18 (critère R13, jamais sauté)",
                    pytrace=False)
    version = subprocess.run([chemin, "--version"], capture_output=True, text=True, check=True).stdout
    if not re.search(r"\b18\.\d+", version):
        pytest.fail(f"{nom} n'est pas en version 18 : {version.strip()}", pytrace=False)
    return chemin


def lancer(nom: str, p: pg.ParametresEssais, *arguments: str) -> subprocess.CompletedProcess:
    """Lance un outil client sur la base `p` du serveur de test. Le mot de passe passe par l'environnement du seul
    processus lancé, jamais par la ligne de commande ; aucune autre variable `PG…` ne lui est transmise."""
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PG")}
    env["PGPASSWORD"] = p.mot_de_passe
    return subprocess.run([outil_client(nom), "-h", p.hote, "-p", str(p.port), "-U", p.utilisateur, "--no-password",
                           *arguments], env=env, capture_output=True, text=True, encoding="utf-8")


@pytest.fixture
def base_neuve(base_test):
    """Une seconde base jetable, vide, sur le même serveur de test que `base_test` (dont la connexion a passé les deux
    garde-fous) ; effacée à la fin, même en cas d'échec."""
    nom = PREFIXE_BASE_TEST + secrets.token_hex(4)
    verifier_nom_base_test(nom)
    with pg.ouvrir(dataclasses.replace(base_test, base="postgres")) as admin:
        admin.autocommit = True
        admin.execute(f'CREATE DATABASE "{nom}"')
        try:
            admin.execute(f'REVOKE CONNECT ON DATABASE "{nom}" FROM PUBLIC')
            yield dataclasses.replace(base_test, base=nom)
        finally:
            admin.execute(f'DROP DATABASE IF EXISTS "{nom}" WITH (FORCE)')


def etat(p) -> tuple:
    """Ce que la restauration doit rendre à l'identique : `photo` et la définition de chaque index."""
    with pg.ouvrir(p) as cx:
        index = cx.execute("SELECT tablename, indexname, indexdef FROM pg_indexes WHERE schemaname = 'public'"
                           " ORDER BY 1, 2").fetchall()
        return (*photo(cx), index)


@pytest.fixture
def sauvee(base_test, tmp_path):
    """Une base à 014 remplie de données justes, puis sa sauvegarde aux formats texte et personnalisé."""
    with pg.ouvrir(base_test) as cx:
        mg.migrer(cx, dossier(tmp_path), rapporter=lambda _: None)
        cx.autocommit = True
        d = document(cx)
        juste, _ = aleatoires(cx)
        r = reponse(cx, d, reglages=juste)
        echec(cx, d)
        reponse(cx, d, reglages=juste, doublon_de=r)
        lettres = "abcdefghijklmnopqrstuvwxyz0123456789"
        reponse(cx, d, numero_page=2, outil="a" + "".join(secrets.choice(lettres) for _ in range(63)),
                version_outil="1" + "".join(secrets.choice(lettres) for _ in range(63)))
        with cx.transaction():
            lid = lecture(cx, d)
            p1, p2 = page(cx, lid), page(cx, lid, numero=2)
            segment(cx, ligne(cx, bloc(cx, p1)))
            marque(cx, ligne(cx, reconnu(cx, p1, r, ordre=2)), 0, 7, "titre", 2)
            ligne(cx, bloc(cx, p2))
    texte, perso = tmp_path / "sauvegarde.sql", tmp_path / "sauvegarde.dump"
    for fichier, format_ in ((texte, "p"), (perso, "c")):
        fait = lancer("pg_dump", base_test, "-d", base_test.base, "-F", format_, "-f", str(fichier))
        assert fait.returncode == 0, fait.stderr
    return base_test, texte, perso


def restaurer_texte(p, fichier) -> subprocess.CompletedProcess:
    return lancer("psql", p, "-X", "-q", "-v", "ON_ERROR_STOP=1", "--single-transaction", "-d", p.base,
                  "-f", str(fichier))


def test_r13_restauree_par_pg_restore_identique(sauvee, base_neuve):
    origine, _, perso = sauvee
    fait = lancer("pg_restore", base_neuve, "--exit-on-error", "--single-transaction", "-d", base_neuve.base,
                  str(perso))
    assert fait.returncode == 0, fait.stderr
    assert etat(base_neuve) == etat(origine)
    with pg.ouvrir(base_neuve) as cx:
        tous_actifs(cx)


def test_r13_restauree_depuis_le_format_texte_identique(sauvee, base_neuve):
    origine, texte, _ = sauvee
    fait = restaurer_texte(base_neuve, texte)
    assert fait.returncode == 0, fait.stderr
    assert etat(base_neuve) == etat(origine)


def test_r13_t13a_reglages_grossis_refuses_a_la_restauration(sauvee, base_neuve, tmp_path):
    """Témoin T13a : la restauration contrôle bien les règles de la base."""
    _, texte, _ = sauvee
    sql = texte.read_text(encoding="utf-8")
    debut = re.search(r'\{"o": "([0-9a-f]+)"\}', sql)
    alteree = tmp_path / "alteree.sql"
    alteree.write_text(sql[:debut.end(1)] + "ab" * 50 + sql[debut.end(1):], encoding="utf-8")
    fait = restaurer_texte(base_neuve, alteree)
    assert fait.returncode != 0
    assert "reponse_outil_reglages_taille" in fait.stderr


def test_r13_t13b_markdown_change_vu_par_la_comparaison(sauvee, base_neuve, tmp_path):
    """Témoin T13b : la comparaison voit un écart de contenu, même quand la restauration réussit."""
    origine, texte, _ = sauvee
    sql = texte.read_text(encoding="utf-8")
    assert "## Article 4" in sql
    alteree = tmp_path / "alteree.sql"
    alteree.write_text(sql.replace("## Article 4", "## Article 5", 1), encoding="utf-8")
    fait = restaurer_texte(base_neuve, alteree)
    assert fait.returncode == 0, fait.stderr
    restauree, attendue = etat(base_neuve), etat(origine)
    assert restauree != attendue
    contenu = dict(restauree[2]), dict(attendue[2])
    assert [t for t in contenu[1] if contenu[0][t] != contenu[1][t]] == ["reponse_outil"]


# --- R14 : supprimer une lecture ne dépend pas de l'ordre des clés (n° 53) ----------------------------------------

@pytest.fixture
def base_auto(base_test, tmp_path):
    """La base à 014, en validation automatique : chaque commande est validée, clés de fin de transaction comprises."""
    with pg.ouvrir(base_test) as cx:
        mg.migrer(cx, dossier(tmp_path), rapporter=lambda _: None)
        cx.autocommit = True
        yield cx


def lecture_complete(cx):
    """Une lecture jamais inscrite au journal : deux pages, un bloc natif avec sa ligne et son segment, un bloc reconnu
    avec sa ligne et sa marque, un bloc sur la page 2 ; et la réponse que cite le bloc reconnu."""
    d = document(cx)
    r = reponse(cx, d)
    with cx.transaction():
        lid = lecture(cx, d)
        p1, p2 = page(cx, lid), page(cx, lid, numero=2)
        segment(cx, ligne(cx, bloc(cx, p1)))
        marque(cx, ligne(cx, reconnu(cx, p1, r, ordre=2)), 0, 7, "titre", 2)
        ligne(cx, bloc(cx, p2))
    return lid


COMPTES = ("SELECT (SELECT count(*) FROM lecture), (SELECT count(*) FROM page), (SELECT count(*) FROM bloc),"
           " (SELECT count(*) FROM ligne), (SELECT count(*) FROM segment), (SELECT count(*) FROM marque),"
           " (SELECT count(*) FROM reponse_outil)")


@pytest.mark.parametrize("ordre", ["migration", "inverse", "restauree"])
def test_r14_supprimer_une_lecture_quel_que_soit_l_ordre(base_test, base_auto, base_neuve, tmp_path, ordre):
    cx = base_auto
    if ordre == "inverse":
        inverser_ordre(cx)
    lid = lecture_complete(cx)
    if ordre == "restauree":
        f = tmp_path / "sauvegarde.sql"
        fait = lancer("pg_dump", base_test, "-d", base_test.base, "-f", str(f))
        assert fait.returncode == 0, fait.stderr
        fait = restaurer_texte(base_neuve, f)
        assert fait.returncode == 0, fait.stderr
        cx = pg.ouvrir(base_neuve)
        cx.autocommit = True
    try:
        assert ordre_sur_lecture(cx) == (MIGRATION if ordre == "migration" else INVERSE)
        assert cx.execute(COMPTES).fetchone() == (1, 2, 3, 3, 1, 1, 1)
        cx.execute("DELETE FROM lecture WHERE id = %s", (lid,))
        assert cx.execute(COMPTES).fetchone() == (0, 0, 0, 0, 0, 0, 1)
    finally:
        if ordre == "restauree":
            cx.close()


# --- R15 : la borne des réglages, la même réponse par chaque voie (n° 52) ------------------------------------------

@pytest.mark.parametrize("cas", ["au ras de la borne", "3 Ko compressibles"])
def test_r15_meme_reponse_par_chaque_voie(appel, cas):
    cx, d, _ = appel
    reglages = aleatoires(cx)[0] if cas == "au ras de la borne" else COMPRESSIBLE
    reponses = {}
    for n, voie in enumerate(VOIES, start=2):
        try:
            with cx.transaction():
                par_voie(cx, voie, d, n, reglages)
            reponses[voie] = "acceptée"
        except psycopg.errors.CheckViolation as e:
            reponses[voie] = e.diag.constraint_name
    attendu = "acceptée" if cas == "au ras de la borne" else "reponse_outil_reglages_taille"
    assert reponses == dict.fromkeys(VOIES, attendu)


def test_r15_ce_qui_est_accepte_se_restaure(base_test, base_auto, base_neuve, tmp_path):
    """Des réglages au ras de la borne par les trois voies ; un essai de 3 Ko compressibles par `INSERT … SELECT`
    (refusé, il ne reste rien) ; la sauvegarde se restaure sans erreur, avec les mêmes réponses."""
    cx = base_auto
    d = document(cx)
    juste = aleatoires(cx)[0]
    for n, voie in enumerate(VOIES, start=1):
        par_voie(cx, voie, d, n, juste)
    try:
        with cx.transaction():
            par_voie(cx, "INSERT … SELECT", d, 9, COMPRESSIBLE)
    except psycopg.errors.CheckViolation:
        pass
    cx.execute("DROP TABLE IF EXISTS source_reglages")
    f = tmp_path / "sauvegarde.dump"
    fait = lancer("pg_dump", base_test, "-d", base_test.base, "-F", "c", "-f", str(f))
    assert fait.returncode == 0, fait.stderr
    fait = lancer("pg_restore", base_neuve, "--exit-on-error", "--single-transaction", "-d", base_neuve.base, str(f))
    assert fait.returncode == 0, fait.stderr
    assert etat(base_neuve) == etat(base_test)
