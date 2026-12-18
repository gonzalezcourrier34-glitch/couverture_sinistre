"""Migration 007 (bloc : outil, version_outil, source_texte) : chaque contrainte de bdd/SCHEMA.md refuse ce qu'elle
doit refuser, et les blocs enregistrés avant elle sont complétés. Données fictives, base jetable `couverture_test_…`."""

import psycopg
import pytest

from couverture import migrations as mg
from couverture import pg
from test_bdd_001 import document, lecture
from test_bdd_002 import bloc, page
from test_bdd_008 import reponse
from test_bdd_schema import MIGRATIONS


@pytest.fixture
def une_page(base_migree):
    return base_migree, page(base_migree, lecture(base_migree, document(base_migree)))


def colonnes(cx, bloc_id):
    return cx.execute("SELECT outil, version_outil, source_texte FROM bloc WHERE id = %s", (bloc_id,)).fetchone()


@pytest.mark.parametrize("type_bloc", ["texte", "tableau"])
@pytest.mark.parametrize("source", ["natif", "invisible", "reconnu"])
def test_sources_permises(une_page, type_bloc, source):
    cx, p = une_page
    # Un bloc reconnu dit de quelle réponse il est tiré (migration 008).
    # Depuis la 014, elle est de son outil (`bloc_reponse_de_sa_page`) ; le nom suit la règle « outil-version ».
    rep = (reponse(cx, cx.execute("SELECT id FROM document").fetchone()[0], outil="mistral-ocr", version_outil="2505")
           if source == "reconnu" else None)
    b = bloc(cx, p, type_bloc=type_bloc, source_texte=source, outil="mistral-ocr", version_outil="2505",
             reponse_outil_id=rep)
    assert colonnes(cx, b) == ("mistral-ocr", "2505", source)


def test_image_sans_source(une_page):
    cx, p = une_page
    assert colonnes(cx, bloc(cx, p, type_bloc="image")) == ("pymupdf", "2.2", None)


@pytest.mark.parametrize("champs", [
    {"source_texte": "Natif"}, {"source_texte": "ocr"}, {"source_texte": ""},       # hors de la liste
    {"type_bloc": "image", "source_texte": "reconnu"},                              # une image n'a pas de source
    {"type_bloc": "texte", "source_texte": None},                                   # un texte en a une
    {"type_bloc": "tableau", "source_texte": None},
    {"outil": ""}, {"outil": "  "}, {"version_outil": "\t"},                         # sans caractère visible
])
def test_valeurs_refusees(une_page, champs):
    cx, p = une_page
    with pytest.raises(psycopg.errors.CheckViolation), cx.transaction():
        bloc(cx, p, **champs)


@pytest.mark.parametrize("colonne", ["outil", "version_outil"])
def test_outil_obligatoire(une_page, colonne):
    cx, p = une_page
    with pytest.raises(psycopg.errors.NotNullViolation), cx.transaction():
        bloc(cx, p, **{colonne: None})


def test_outil_oublie_refuse(une_page):
    """Pas de valeur par défaut : un bloc écrit sans dire qui l'a lu est refusé, pas rempli en silence."""
    cx, p = une_page
    with pytest.raises(psycopg.errors.NotNullViolation), cx.transaction():
        cx.execute("INSERT INTO bloc (lecture_id, document_id, numero_page, page_id, ordre, type_bloc, zone, x0, y0,"
                   " x1, y1, source_texte) SELECT p.lecture_id, l.document_id, p.numero, p.id, 1, 'texte', 'corps',"
                   " 0, 0, 10, 10, 'natif' FROM page p JOIN lecture l ON l.id = p.lecture_id WHERE p.id = %s", (p,))


def test_blocs_d_avant_la_007_completes(base_test, tmp_path):
    """Une base qui a déjà des blocs (migrations 000 à 006) : la 007 leur donne l'outil et la version de leur
    lecture, la source `natif`, et rien pour une image."""
    for m in mg.lister(MIGRATIONS):
        if m.chemin.name < "007":
            (tmp_path / m.chemin.name).write_text(m.chemin.read_text(encoding="utf-8"), encoding="utf-8")
    with pg.ouvrir(base_test) as cx:
        cx.autocommit = True
        mg.migrer(cx, tmp_path, rapporter=lambda _: None)
        l1 = lecture(cx, document(cx))
        l2 = cx.execute("INSERT INTO lecture (document_id, outil, version_outil, methode, nb_pages_lues)"
                        " SELECT document_id, 'pdfplumber', '0.11.10', 'essai-v2', 48 FROM lecture WHERE id = %s"
                        " RETURNING id", (l1,)).fetchone()[0]
        outil_l1 = cx.execute("SELECT outil, version_outil FROM lecture WHERE id = %s", (l1,)).fetchone()
        blocs = {}
        for nom, lect, type_bloc, ordre in [("texte", l1, "texte", 1), ("image", l1, "image", 2),
                                            ("tableau", l1, "tableau", 3), ("autre", l2, "texte", 1)]:
            p = cx.execute("SELECT id FROM page WHERE lecture_id = %s", (lect,)).fetchone()
            p = p[0] if p else page(cx, lect)
            blocs[nom] = cx.execute("INSERT INTO bloc (page_id, ordre, type_bloc, zone, x0, y0, x1, y1)"
                                    " VALUES (%s, %s, %s, 'corps', 0, 0, 10, 10) RETURNING id",
                                    (p, ordre, type_bloc)).fetchone()[0]

        (tmp_path / "007_bloc_source.sql").write_text(
            (MIGRATIONS / "007_bloc_source.sql").read_text(encoding="utf-8"), encoding="utf-8")
        assert [m.chemin.name for m in mg.migrer(cx, tmp_path, rapporter=lambda _: None)] == ["007_bloc_source.sql"]

        assert colonnes(cx, blocs["texte"]) == (*outil_l1, "natif")
        assert colonnes(cx, blocs["tableau"]) == (*outil_l1, "natif")
        assert colonnes(cx, blocs["image"]) == (*outil_l1, None)
        assert colonnes(cx, blocs["autre"]) == ("pdfplumber", "0.11.10", "natif")
