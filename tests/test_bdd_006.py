"""Migration 006 (document : producteur, createur, chiffre) : chaque contrainte de bdd/SCHEMA.md refuse ce qu'elle
doit refuser. Données fictives, base jetable `couverture_test_…`."""

import psycopg
import pytest

from test_bdd_001 import document


def avec_origine(cx, producteur="Adobe PDF Library 17.0", createur="Adobe InDesign 20.2 (Macintosh)", chiffre=False):
    return cx.execute(
        "INSERT INTO document (empreinte, nom_fichier, taille_octets, nb_pages, producteur, createur, chiffre)"
        " VALUES (%s, 'cg.pdf', 1843200, 48, %s, %s, %s) RETURNING id",
        ("c" * 64, producteur, createur, chiffre)).fetchone()[0]


def test_document_complet(base_migree):
    i = avec_origine(base_migree, chiffre=True)
    assert base_migree.execute("SELECT producteur, createur, chiffre FROM document WHERE id = %s", (i,)).fetchone() \
        == ("Adobe PDF Library 17.0", "Adobe InDesign 20.2 (Macintosh)", True)


def test_valeurs_par_defaut(base_migree):
    """Un document enregistré sans ces colonnes (comme le fait la 001) : textes vides, non chiffré."""
    i = document(base_migree)
    assert base_migree.execute("SELECT producteur, createur, chiffre FROM document WHERE id = %s",
                               (i,)).fetchone() == (None, None, False)


@pytest.mark.parametrize("champs", [{"producteur": ""}, {"producteur": "   "}, {"producteur": "\t\n"},
                                    {"createur": ""}, {"createur": "  "}])
def test_textes_sans_caractere_visible_refuses(base_migree, champs):
    with pytest.raises(psycopg.errors.CheckViolation), base_migree.transaction():
        avec_origine(base_migree, **champs)


def test_chiffre_obligatoire(base_migree):
    with pytest.raises(psycopg.errors.NotNullViolation), base_migree.transaction():
        avec_origine(base_migree, chiffre=None)


def test_texte_garde_tel_quel(base_migree):
    i = avec_origine(base_migree, producteur="  Microsoft: Print To PDF ")
    assert base_migree.execute("SELECT producteur FROM document WHERE id = %s",
                               (i,)).fetchone()[0] == "  Microsoft: Print To PDF "
