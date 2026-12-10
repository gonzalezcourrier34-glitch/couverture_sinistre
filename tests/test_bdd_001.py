"""Migration 001 (document, lecture) : chaque contrainte de bdd/SCHEMA.md refuse ce qu'elle doit refuser.

La structure (colonnes, types, clés) est vérifiée par test_bdd_schema.py ; ici, le comportement, sur des données
fictives, dans une base jetable `couverture_test_…`."""

import psycopg
import pytest

EMPREINTE = "a" * 64


def document(cx, empreinte=EMPREINTE, nom="assureur-a-habitation-2025.pdf", taille=1843200, pages=48):
    return cx.execute("INSERT INTO document (empreinte, nom_fichier, taille_octets, nb_pages) VALUES (%s, %s, %s, %s)"
                      " RETURNING id", (empreinte, nom, taille, pages)).fetchone()[0]


def lecture(cx, document_id, outil="pdfplumber", version="0.11.4", methode="marges-v1", pages=48, active=False):
    """Une lecture fictive ; `active` : retenue aussitôt, par une inscription au journal `activation` (migration 009)."""
    i = cx.execute("INSERT INTO lecture (document_id, outil, version_outil, methode, nb_pages_lues)"
                   " VALUES (%s, %s, %s, %s, %s) RETURNING id",
                   (document_id, outil, version, methode, pages)).fetchone()[0]
    if active:
        retenir(cx, document_id, i)
    return i


def retenir(cx, document_id, lecture_id, raison="essai", decide_par="test"):
    """Inscrit la lecture au journal `activation` (migration 009) ; `lecture_id` None : aucune lecture retenue."""
    return cx.execute("INSERT INTO activation (document_id, lecture_id, raison, decide_par) VALUES (%s, %s, %s, %s)"
                      " RETURNING id", (document_id, lecture_id, raison, decide_par)).fetchone()[0]


def refuse(cx, sql, params=(), erreur=psycopg.errors.IntegrityError):
    with pytest.raises(erreur), cx.transaction():
        cx.execute(sql, params)


# --- document ---------------------------------------------------------------------------------------------------

def test_document_valide_et_valeurs_par_defaut(base_migree):
    cx = base_migree
    i = document(cx)
    ajoute_le = cx.execute("SELECT ajoute_le FROM document WHERE id = %s", (i,)).fetchone()[0]
    assert ajoute_le is not None


@pytest.mark.parametrize("empreinte", ["A" * 64, "a" * 63, "a" * 63 + "g", "a" * 32])
def test_empreinte_mal_formee(base_migree, empreinte):
    with pytest.raises(psycopg.errors.CheckViolation), base_migree.transaction():
        document(base_migree, empreinte=empreinte)


def test_empreinte_unique(base_migree):
    document(base_migree)
    with pytest.raises(psycopg.errors.UniqueViolation), base_migree.transaction():
        document(base_migree, nom="autre-nom.pdf")


def test_meme_nom_deux_empreintes(base_migree):
    """Le nom n'est pas une identité : deux éditions peuvent porter le même nom."""
    document(base_migree)
    document(base_migree, empreinte="b" * 64)


@pytest.mark.parametrize("champs", [{"nom": ""}, {"nom": "   "}, {"nom": "\t\n"}, {"taille": 0}, {"taille": -1},
                                    {"pages": 0}])
def test_document_valeurs_refusees(base_migree, champs):
    with pytest.raises(psycopg.errors.CheckViolation), base_migree.transaction():
        document(base_migree, **champs)


@pytest.mark.parametrize("colonne", ["empreinte", "nom_fichier", "taille_octets", "nb_pages"])
def test_document_obligatoires(base_migree, colonne):
    valeurs = {"empreinte": EMPREINTE, "nom_fichier": "a.pdf", "taille_octets": 1, "nb_pages": 1}
    valeurs[colonne] = None
    refuse(base_migree, "INSERT INTO document (empreinte, nom_fichier, taille_octets, nb_pages) "
                        "VALUES (%(empreinte)s, %(nom_fichier)s, %(taille_octets)s, %(nb_pages)s)", valeurs,
           psycopg.errors.NotNullViolation)


def test_id_genere_jamais_impose(base_migree):
    refuse(base_migree, "INSERT INTO document (id, empreinte, nom_fichier, taille_octets, nb_pages) "
                        "VALUES (99, %s, 'a.pdf', 1, 1)", (EMPREINTE,), psycopg.errors.GeneratedAlways)


# --- lecture ----------------------------------------------------------------------------------------------------

def test_lecture_valide_et_valeurs_par_defaut(base_migree):
    cx = base_migree
    i = lecture(cx, document(cx))
    lu_le, avec_segments = cx.execute("SELECT lu_le, avec_segments FROM lecture WHERE id = %s", (i,)).fetchone()
    assert lu_le is not None and avec_segments is False


def test_lecture_sans_document(base_migree):
    with pytest.raises(psycopg.errors.ForeignKeyViolation), base_migree.transaction():
        lecture(base_migree, 12345)


@pytest.mark.parametrize("champs", [{"outil": ""}, {"outil": "  "}, {"version": ""}, {"version": " "},
                                    {"methode": ""}, {"methode": "   "}, {"pages": -1}])
def test_lecture_valeurs_refusees(base_migree, champs):
    cx = base_migree
    d = document(cx)
    with pytest.raises(psycopg.errors.CheckViolation), cx.transaction():
        lecture(cx, d, **champs)


def test_lecture_zero_page_permise(base_migree):
    """« positif ou nul » : une lecture qui n'a rien lu est enregistrable (elle ne pourra pas être active)."""
    cx = base_migree
    lecture(cx, document(cx), pages=0)


def test_relire_avec_le_meme_outil_permis(base_migree):
    cx = base_migree
    d = document(cx)
    lecture(cx, d)
    lecture(cx, d)


def test_zero_lecture_active_permise(base_migree):
    cx = base_migree
    d = document(cx)
    lecture(cx, d)
    lecture(cx, d, outil="marker", version="1.0")


def test_suppression_document_restreinte(base_migree):
    cx = base_migree
    d = document(cx)
    lecture(cx, d)
    # RestrictViolation (et non ForeignKeyViolation) : c'est bien la règle RESTRICT qui refuse.
    refuse(cx, "DELETE FROM document WHERE id = %s", (d,), psycopg.errors.RestrictViolation)
    cx.execute("DELETE FROM lecture WHERE document_id = %s", (d,))
    cx.execute("DELETE FROM document WHERE id = %s", (d,))   # sans lecture : permise
