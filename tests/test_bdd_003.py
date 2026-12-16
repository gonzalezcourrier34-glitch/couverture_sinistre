"""Migration 003 (ligne, segment, vue ligne_numerotee) : chaque contrainte de bdd/SCHEMA.md refuse ce qu'elle doit
refuser, et la vue numérote comme le document le décrit. Données fictives, base jetable `couverture_test_…`."""

import psycopg
import pytest

from test_bdd_001 import document, lecture
from test_bdd_002 import NON_FINIS, bloc, du_parent, page


def ligne(cx, bloc_id, rang=1, texte="Sont exclus les dommages résul-", x0=56.7, y0=118.2, x1=512.3, y1=129.8):
    page_id, lecture_id = du_parent(cx, "bloc", bloc_id, "page_id, lecture_id")
    return cx.execute("INSERT INTO ligne (page_id, lecture_id, bloc_id, rang, texte, x0, y0, x1, y1)"
                      " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
                      (page_id, lecture_id, bloc_id, rang, texte, x0, y0, x1, y1)).fetchone()[0]


def segment(cx, ligne_id, debut=0, fin=9, police="Arial-BoldMT", taille=9.5, gras=True, italique=False,
            couleur="#1F3864"):
    return cx.execute("INSERT INTO segment (ligne_id, debut, fin, police, taille, gras, italique, couleur)"
                      " VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
                      (ligne_id, debut, fin, police, taille, gras, italique, couleur)).fetchone()[0]


@pytest.fixture
def une_lecture(base_migree):
    return base_migree, lecture(base_migree, document(base_migree))


@pytest.fixture
def un_bloc(une_lecture):
    cx, l = une_lecture
    return cx, bloc(cx, page(cx, l))


@pytest.fixture
def une_ligne(un_bloc):
    cx, b = un_bloc
    return cx, ligne(cx, b)


# --- ligne ------------------------------------------------------------------------------------------------------

def test_ligne_valide_texte_garde_tel_quel(un_bloc):
    cx, b = un_bloc
    brut = "  Sont exclus les dommages résul-  ﬁn"   # espaces et ligature gardés
    i = ligne(cx, b, texte=brut)
    assert cx.execute("SELECT texte FROM ligne WHERE id = %s", (i,)).fetchone()[0] == brut


@pytest.mark.parametrize("champs", [{"texte": ""}, {"texte": "   "}, {"texte": "\t"}, {"rang": 0}, {"x0": -1},
                                    {"x0": 600, "x1": 500}, {"y0": 140, "y1": 130}])
def test_ligne_valeurs_refusees(un_bloc, champs):
    cx, b = un_bloc
    with pytest.raises(psycopg.errors.CheckViolation), cx.transaction():
        ligne(cx, b, **champs)


@pytest.mark.parametrize("valeur", NON_FINIS)
@pytest.mark.parametrize("colonne", ["x0", "y0", "x1", "y1"])
def test_ligne_coordonnee_non_finie_refusee(un_bloc, colonne, valeur):
    cx, b = un_bloc
    with pytest.raises(psycopg.errors.CheckViolation), cx.transaction():
        ligne(cx, b, **{colonne: valeur})


def test_ligne_rang_unique_par_bloc(un_bloc):
    cx, b = un_bloc
    ligne(cx, b, rang=1)
    with pytest.raises(psycopg.errors.UniqueViolation), cx.transaction():
        ligne(cx, b, rang=1)


def test_ligne_sans_bloc(base_migree):
    with pytest.raises(psycopg.errors.ForeignKeyViolation), base_migree.transaction():
        ligne(base_migree, 12345)


# --- segment ----------------------------------------------------------------------------------------------------

def test_segment_valide_et_lecture_du_morceau(une_ligne):
    cx, i = une_ligne
    segment(cx, i, debut=0, fin=9)
    morceau = cx.execute("SELECT substr(l.texte, s.debut + 1, s.fin - s.debut) FROM segment s "
                         "JOIN ligne l ON l.id = s.ligne_id").fetchone()[0]
    assert morceau == "Sont excl"   # l'exemple de SCHEMA.md, avec la formule substr qu'il donne


def test_couleur_facultative(une_ligne):
    cx, i = une_ligne
    segment(cx, i, couleur=None)


@pytest.mark.parametrize("champs", [
    {"debut": -1}, {"debut": 5, "fin": 5}, {"debut": 5, "fin": 4}, {"police": ""}, {"police": "  "}, {"taille": 0},
    {"taille": -9.5},
    {"couleur": "#1f3864"}, {"couleur": "1F3864"}, {"couleur": "#1F386"}, {"couleur": "rouge"},
])
def test_segment_valeurs_refusees(une_ligne, champs):
    cx, i = une_ligne
    with pytest.raises(psycopg.errors.CheckViolation), cx.transaction():
        segment(cx, i, **champs)


@pytest.mark.parametrize("valeur", NON_FINIS)
def test_segment_taille_non_finie_refusee(une_ligne, valeur):
    cx, i = une_ligne
    with pytest.raises(psycopg.errors.CheckViolation), cx.transaction():
        segment(cx, i, taille=valeur)


@pytest.mark.parametrize("colonne", ["police", "taille", "gras", "italique"])
def test_segment_obligatoires(une_ligne, colonne):
    cx, i = une_ligne
    with pytest.raises(psycopg.errors.NotNullViolation), cx.transaction():
        segment(cx, i, **{colonne: None})


def test_segment_debut_unique_par_ligne(une_ligne):
    cx, i = une_ligne
    segment(cx, i, debut=0, fin=4)
    with pytest.raises(psycopg.errors.UniqueViolation), cx.transaction():
        segment(cx, i, debut=0, fin=9)


# --- suppressions -----------------------------------------------------------------------------------------------

def test_supprimer_une_lecture_efface_tout_jusqu_aux_segments(une_lecture):
    cx, l = une_lecture
    b = bloc(cx, page(cx, l))
    segment(cx, ligne(cx, b))
    cx.execute("DELETE FROM lecture WHERE id = %s", (l,))
    assert cx.execute("SELECT (SELECT count(*) FROM ligne), (SELECT count(*) FROM segment)").fetchone() == (0, 0)


def test_supprimer_une_ligne_ou_un_segment_seul_refuse(un_bloc):
    """Migration 009 : une ligne et ses segments ne partent qu'avec toute leur lecture (SCHEMA.md, décision 31)."""
    cx, b = un_bloc
    l1 = ligne(cx, b, rang=1)
    segment(cx, l1)
    with pytest.raises(psycopg.errors.RaiseException, match="seulement avec toute sa lecture"), cx.transaction():
        cx.execute("DELETE FROM ligne WHERE id = %s", (l1,))
    with pytest.raises(psycopg.errors.RaiseException, match="seulement avec toute sa lecture"), cx.transaction():
        cx.execute("DELETE FROM segment")
    assert cx.execute("SELECT (SELECT count(*) FROM ligne), (SELECT count(*) FROM segment)").fetchone() == (1, 1)


# --- vue ligne_numerotee ----------------------------------------------------------------------------------------

def test_numerotation_du_corps_dans_l_ordre_de_lecture(une_lecture):
    """Page 1 : en-tête, puis deux blocs du corps saisis dans le désordre, puis pied. Page 2 : la numérotation
    repart à 1. Seules les lignes du corps sont numérotées, dans l'ordre des blocs puis des rangs."""
    cx, l = une_lecture
    p1, p2 = page(cx, l, numero=1), page(cx, l, numero=2)
    entete = bloc(cx, p1, ordre=1, zone="en_tete")
    corps_b = bloc(cx, p1, ordre=3)          # inséré avant le bloc d'ordre 2
    corps_a = bloc(cx, p1, ordre=2)
    pied = bloc(cx, p1, ordre=4, zone="pied")
    ligne(cx, entete, texte="Conditions générales")
    ligne(cx, corps_b, rang=2, texte="C2")
    ligne(cx, corps_b, rang=1, texte="C1")
    ligne(cx, corps_a, rang=1, texte="A1")
    ligne(cx, pied, texte="Page 7")
    ligne(cx, bloc(cx, p2, ordre=1), texte="Suite")
    lignes = cx.execute("SELECT lecture_id, page, numero_dans_page, texte FROM ligne_numerotee "
                        "ORDER BY page, numero_dans_page").fetchall()
    assert lignes == [(l, 1, 1, "A1"), (l, 1, 2, "C1"), (l, 1, 3, "C2"), (l, 2, 1, "Suite")]


def test_numerotation_separee_par_lecture(une_lecture):
    """Deux lectures du même document numérotent chacune leurs propres lignes."""
    cx, l = une_lecture
    d = cx.execute("SELECT document_id FROM lecture WHERE id = %s", (l,)).fetchone()[0]
    l2 = lecture(cx, d, outil="marker", version="1.0")
    for lect in (l, l2):
        b = bloc(cx, page(cx, lect))
        ligne(cx, b, rang=1, texte="un")
        ligne(cx, b, rang=2, texte="deux")
    rangs = cx.execute("SELECT lecture_id, array_agg(numero_dans_page ORDER BY numero_dans_page) "
                       "FROM ligne_numerotee GROUP BY lecture_id ORDER BY lecture_id").fetchall()
    assert rangs == [(l, [1, 2]), (l2, [1, 2])]
