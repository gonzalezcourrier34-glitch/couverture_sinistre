"""Migration 004 (section, entree_sommaire, vue table_des_matieres) : chaque contrainte de bdd/SCHEMA.md refuse ce
qu'elle doit refuser, et la vue calcule niveau, chemins, ordre et pages comme le document le décrit.
Données fictives, base jetable `couverture_test_…`."""

import psycopg
import pytest

from test_bdd_001 import document, lecture
from test_bdd_002 import NON_FINIS, bloc, page
from test_bdd_003 import ligne

ORIGINES = ["signets", "balises", "sommaire", "numerotation", "typographie", "mise_en_page", "modele", "llm", "manuel"]


def section(cx, lecture_id, page_id, rang=1, titre="Les garanties", numero="1", parent_id=None, y=100.0,
            ligne_titre_id=None, origine="numerotation"):
    return cx.execute(
        "INSERT INTO section (lecture_id, parent_id, rang, numero, titre, page_id, y, ligne_titre_id, origine)"
        " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
        (lecture_id, parent_id, rang, numero, titre, page_id, y, ligne_titre_id, origine)).fetchone()[0]


def entree(cx, lecture_id, ligne_id, rang=1, titre="Les garanties", numero="1", page_annoncee="2", section_id=None):
    return cx.execute(
        "INSERT INTO entree_sommaire (lecture_id, rang, numero, titre, page_annoncee, ligne_id, section_id)"
        " VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
        (lecture_id, rang, numero, titre, page_annoncee, ligne_id, section_id)).fetchone()[0]


class Lecture:
    """Une lecture fictive de 48 pages, avec des pages créées à la demande et une ligne par page."""

    def __init__(self, cx, active=False, empreinte="a" * 64):
        self.cx = cx
        self.document = document(cx, empreinte=empreinte)
        self.id = lecture(cx, self.document, active=active)
        self.pages, self.lignes = {}, {}

    def page(self, numero):
        if numero not in self.pages:
            self.pages[numero] = page(self.cx, self.id, numero=numero)
            self.lignes[numero] = ligne(self.cx, bloc(self.cx, self.pages[numero]), texte=f"ligne de la page {numero}")
        return self.pages[numero]

    def section(self, numero_page, **champs):
        return section(self.cx, self.id, self.page(numero_page), **champs)


@pytest.fixture
def lect(base_migree):
    return Lecture(base_migree)


def refuse(cx, erreur, sql, params=()):
    with pytest.raises(erreur), cx.transaction():
        cx.execute(sql, params)


# --- section ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("origine", ORIGINES)
def test_section_origines_permises(lect, origine):
    lect.section(1, origine=origine)


def test_section_sans_numero_ni_ligne_permise(lect):
    lect.section(1, numero=None, ligne_titre_id=None)


@pytest.mark.parametrize("champs", [{"origine": "ocr"}, {"origine": "Signets"}, {"numero": ""}, {"numero": "  "},
                                    {"titre": ""}, {"titre": " \t"}, {"rang": 0}, {"y": -1}])
def test_section_valeurs_refusees(lect, champs):
    with pytest.raises(psycopg.errors.CheckViolation), lect.cx.transaction():
        lect.section(1, **champs)


@pytest.mark.parametrize("valeur", NON_FINIS)
def test_section_y_non_fini_refuse(lect, valeur):
    with pytest.raises(psycopg.errors.CheckViolation), lect.cx.transaction():
        lect.section(1, y=valeur)


def test_section_ne_peut_etre_son_propre_parent(lect):
    """Une section ne se modifie plus (migration 009) : le contrôle se vérifie à l'insertion, en choisissant l'id."""
    refuse(lect.cx, psycopg.errors.CheckViolation,
           "INSERT INTO section (id, lecture_id, parent_id, rang, titre, page_id, y, origine) OVERRIDING SYSTEM VALUE"
           " VALUES (999, %s, 999, 1, 'Les garanties', %s, 100, 'numerotation')", (lect.id, lect.page(1)))


def test_deux_premiers_niveaux_meme_rang_refuses(lect):
    """`NULLS NOT DISTINCT` : deux sections sans parent, de même rang, dans une même lecture, sont refusées."""
    lect.section(1, rang=1, numero="1")
    with pytest.raises(psycopg.errors.UniqueViolation), lect.cx.transaction():
        lect.section(2, rang=1, numero="2")


def test_meme_rang_sous_deux_parents_permis(lect):
    a, b = lect.section(1, rang=1, numero="1"), lect.section(2, rang=2, numero="2")
    lect.section(1, rang=1, numero="1.1", parent_id=a, y=200)
    lect.section(2, rang=1, numero="2.1", parent_id=b, y=200)


def test_meme_rang_dans_deux_lectures_permis(base_migree):
    for empreinte in ("a" * 64, "b" * 64):
        Lecture(base_migree, empreinte=empreinte).section(1, rang=1)


def test_section_page_obligatoire(lect):
    refuse(lect.cx, psycopg.errors.NotNullViolation,
           "INSERT INTO section (lecture_id, rang, titre, page_id, y, origine) VALUES (%s, 1, 't', NULL, 0, 'llm')",
           (lect.id,))


def test_page_ou_ligne_d_un_titre_protegees(lect):
    """On ne supprime pas seule une page ou une ligne qui situe un titre : la clé `NO ACTION` le refusait, et depuis
    la migration 009 aucune page ni ligne ne part sans toute sa lecture."""
    lect.section(3, ligne_titre_id=None)
    refuse(lect.cx, psycopg.errors.RaiseException, "DELETE FROM page WHERE id = %s", (lect.pages[3],))
    lect.page(4)
    lect.section(4, rang=2, numero="2", ligne_titre_id=lect.lignes[4])
    refuse(lect.cx, psycopg.errors.RaiseException, "DELETE FROM ligne WHERE id = %s", (lect.lignes[4],))


def test_supprimer_la_lecture_efface_tout_d_un_coup(lect):
    """Sauf en supprimant toute la lecture : pages, lignes, sections et sommaire partent ensemble."""
    lect.page(3)
    s = lect.section(3, ligne_titre_id=lect.lignes[3])
    entree(lect.cx, lect.id, lect.lignes[3], section_id=s)
    lect.cx.execute("DELETE FROM lecture WHERE id = %s", (lect.id,))
    restes = lect.cx.execute("SELECT (SELECT count(*) FROM section), (SELECT count(*) FROM entree_sommaire),"
                             " (SELECT count(*) FROM page)").fetchone()
    assert restes == (0, 0, 0)


def test_supprimer_un_parent_seul_refuse_la_lecture_emporte_tout(lect):
    """Migration 009 : une section ne part qu'avec toute sa lecture ; la lecture emporte tout le plan."""
    a = lect.section(1, rang=1, numero="1")
    b = lect.section(1, rang=1, numero="1.1", parent_id=a, y=200)
    lect.section(1, rang=1, numero="1.1.a", parent_id=b, y=300)
    lect.section(2, rang=2, numero="2")
    refuse(lect.cx, psycopg.errors.RaiseException, "DELETE FROM section WHERE id = %s", (a,))
    lect.cx.execute("DELETE FROM lecture WHERE id = %s", (lect.id,))
    assert lect.cx.execute("SELECT count(*) FROM section").fetchone()[0] == 0


# --- entree_sommaire --------------------------------------------------------------------------------------------

def test_entree_valide_page_annoncee_facultative(lect):
    lect.page(1)
    entree(lect.cx, lect.id, lect.lignes[1], rang=1, page_annoncee=None, numero=None)


@pytest.mark.parametrize("champs", [{"titre": ""}, {"titre": "  "}, {"numero": " "}, {"page_annoncee": ""},
                                    {"page_annoncee": "  "}, {"rang": 0}])
def test_entree_valeurs_refusees(lect, champs):
    lect.page(1)
    with pytest.raises(psycopg.errors.CheckViolation), lect.cx.transaction():
        entree(lect.cx, lect.id, lect.lignes[1], **champs)


def test_page_annoncee_gardee_telle_quelle(lect):
    lect.page(1)
    i = entree(lect.cx, lect.id, lect.lignes[1], page_annoncee="xii")
    assert lect.cx.execute("SELECT page_annoncee FROM entree_sommaire WHERE id = %s", (i,)).fetchone()[0] == "xii"


def test_entree_rang_unique(lect):
    lect.page(1)
    entree(lect.cx, lect.id, lect.lignes[1], rang=1)
    with pytest.raises(psycopg.errors.UniqueViolation), lect.cx.transaction():
        entree(lect.cx, lect.id, lect.lignes[1], rang=1)


def test_une_entree_au_plus_par_section(lect):
    s = lect.section(2)
    entree(lect.cx, lect.id, lect.lignes[2], rang=1, section_id=s)
    entree(lect.cx, lect.id, lect.lignes[2], rang=2, section_id=None)
    entree(lect.cx, lect.id, lect.lignes[2], rang=3, section_id=None)   # plusieurs vides : permis
    with pytest.raises(psycopg.errors.UniqueViolation), lect.cx.transaction():
        entree(lect.cx, lect.id, lect.lignes[2], rang=4, section_id=s)


def test_rattachement_de_l_entree_fige(lect):
    """Migration 009 : plus de `ON DELETE SET NULL` ; la section rattachée ne part pas seule, et le rattachement
    d'origine ne se modifie pas (une correction s'ajoute dans `rattachement`)."""
    s = lect.section(2)
    i = entree(lect.cx, lect.id, lect.lignes[2], section_id=s)
    refuse(lect.cx, psycopg.errors.RaiseException, "DELETE FROM section WHERE id = %s", (s,))
    refuse(lect.cx, psycopg.errors.RaiseException, "UPDATE entree_sommaire SET section_id = NULL WHERE id = %s", (i,))
    assert lect.cx.execute("SELECT section_id FROM entree_sommaire WHERE id = %s", (i,)).fetchone()[0] == s


def test_entree_ligne_obligatoire_et_existante(lect):
    with pytest.raises(psycopg.errors.ForeignKeyViolation), lect.cx.transaction():
        entree(lect.cx, lect.id, 12345)


# --- vue table_des_matieres -------------------------------------------------------------------------------------

def test_table_des_matieres(base_migree):
    """Un plan fictif : 1 (p. 2) > 1.1 (p. 2, plus bas) et 1.2 (p. 3) ; 2 (p. 5) > une annexe sans numéro (p. 6).
    Les sections sont saisies dans le désordre ; seule la lecture retenue apparaît."""
    cx = base_migree
    lect = Lecture(cx, active=True)
    deux = lect.section(5, rang=2, numero="2", titre="Les exclusions", y=50)
    un = lect.section(2, rang=1, numero="1", titre="Les garanties", y=100, origine="signets")
    lect.section(3, rang=2, numero="1.2", titre="Le vol", parent_id=un, y=100)
    lect.section(2, rang=1, numero="1.1", titre="L'incendie", parent_id=un, y=300)
    lect.page(6)
    lect.section(6, rang=1, numero=None, titre="Annexe", parent_id=deux, y=10, ligne_titre_id=lect.lignes[6])
    lect.page(1)
    entree(cx, lect.id, lect.lignes[1], rang=1, numero="2", titre="Les exclusions", page_annoncee="5", section_id=deux)
    inactive = Lecture(cx, active=False, empreinte="b" * 64)
    inactive.section(1)

    lignes = cx.execute(
        "SELECT ordre, niveau, numero, chemin_numeros, chemin_titres, page_debut, y_debut, page_fin, origine,"
        " page_annoncee, ligne_debut_id IS NOT NULL, document_id, lecture_id FROM table_des_matieres ORDER BY ordre"
    ).fetchall()
    attendu = [
        (1, 1, "1", "1", "Les garanties", 2, 100.0, 5, "signets", None, False),
        (2, 2, "1.1", "1 › 1.1", "Les garanties › L'incendie", 2, 300.0, 3, "numerotation", None, False),
        (3, 2, "1.2", "1 › 1.2", "Les garanties › Le vol", 3, 100.0, 5, "numerotation", None, False),
        (4, 1, "2", "2", "Les exclusions", 5, 50.0, 48, "numerotation", "5", False),
        (5, 2, None, "2", "Les exclusions › Annexe", 6, 10.0, 48, "numerotation", None, True),
    ]
    assert [ligne_[:11] for ligne_ in lignes] == attendu
    assert {(ligne_[11], ligne_[12]) for ligne_ in lignes} == {(lect.document, lect.id)}


def test_parent_avant_enfant_a_la_meme_hauteur(base_migree):
    lect = Lecture(base_migree, active=True)
    un = lect.section(4, rang=1, numero="3", y=80)
    lect.section(4, rang=1, numero="3.1", parent_id=un, y=80)
    numeros = base_migree.execute("SELECT numero FROM table_des_matieres ORDER BY ordre").fetchall()
    assert numeros == [("3",), ("3.1",)]


def test_section_suivante_en_haut_de_page(base_migree):
    """« À savoir » de SCHEMA.md : page_fin est la page où commence la suivante, sans correction, même si celle-ci
    commence tout en haut de sa page."""
    lect = Lecture(base_migree, active=True)
    lect.section(2, rang=1, numero="1", y=500)
    lect.section(4, rang=2, numero="2", y=0)
    fins = base_migree.execute("SELECT numero, page_fin FROM table_des_matieres ORDER BY ordre").fetchall()
    assert fins == [("1", 4), ("2", 48)]
