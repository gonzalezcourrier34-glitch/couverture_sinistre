"""Migration 005 (cellule, renvoi) : chaque contrainte de bdd/SCHEMA.md refuse ce qu'elle doit refuser.
Données fictives, base jetable `couverture_test_…`."""

import psycopg
import pytest

from test_bdd_002 import NON_FINIS, bloc, du_parent
from test_bdd_003 import ligne
from test_bdd_004 import Lecture

TYPES_CIBLE = ["section", "annexe", "tableau", "page", "externe"]
ORIGINES = ["lien_pdf", "numerotation", "llm", "manuel"]
PHRASE = "dans les conditions prévues à l'article 4"   # l'exemple de SCHEMA.md : « article 4 » en 32..41


def cellule(cx, bloc_id, rangee=1, colonne=1, texte="3 000 €\npar sinistre", x0=310.2, y0=402.0, x1=538.6,
            y1=430.5, **autres):
    colonnes = ["lecture_id", "bloc_id", "rangee", "colonne", "texte", "x0", "y0", "x1", "y1", *autres]
    valeurs = [*du_parent(cx, "bloc", bloc_id), bloc_id, rangee, colonne, texte, x0, y0, x1, y1, *autres.values()]
    return cx.execute(f"INSERT INTO cellule ({', '.join(colonnes)}) VALUES ({', '.join(['%s'] * len(valeurs))})"
                      " RETURNING id", valeurs).fetchone()[0]


def renvoi(cx, ligne_id, debut=32, fin=41, cible_texte="article 4", type_cible="section", section_cible_id=None,
           origine="numerotation"):
    return cx.execute(
        "INSERT INTO renvoi (lecture_id, ligne_id, debut, fin, cible_texte, type_cible, section_cible_id, origine)"
        " VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
        (*du_parent(cx, "ligne", ligne_id), ligne_id, debut, fin, cible_texte, type_cible, section_cible_id, origine)).fetchone()[0]


@pytest.fixture
def lect(base_migree):
    return Lecture(base_migree)


@pytest.fixture
def un_tableau(lect):
    return lect.cx, bloc(lect.cx, lect.page(1), ordre=2, type_bloc="tableau")


@pytest.fixture
def une_ligne(lect):
    lect.page(1)
    return lect.cx, ligne(lect.cx, bloc(lect.cx, lect.pages[1], ordre=2), texte=PHRASE)


# --- cellule ----------------------------------------------------------------------------------------------------

def test_cellule_valide_et_valeurs_par_defaut(un_tableau):
    cx, b = un_tableau
    i = cellule(cx, b)
    assert cx.execute("SELECT fusion_rangees, fusion_colonnes, entete, texte FROM cellule WHERE id = %s",
                      (i,)).fetchone() == (1, 1, False, "3 000 €\npar sinistre")


def test_case_vide_enregistree(un_tableau):
    """Une case vide est enregistrée, avec un texte vide : elle a souvent un sens dans un tableau de garanties."""
    cx, b = un_tableau
    cellule(cx, b, texte="")
    cellule(cx, b, colonne=2, texte="   ")


def test_case_fusionnee_et_entete(un_tableau):
    cx, b = un_tableau
    cellule(cx, b, rangee=1, colonne=1, texte="Garantie", entete=True, fusion_colonnes=2)
    cellule(cx, b, rangee=2, colonne=1, texte="Vol", fusion_rangees=3)


def test_texte_de_cellule_obligatoire(un_tableau):
    cx, b = un_tableau
    with pytest.raises(psycopg.errors.NotNullViolation), cx.transaction():
        cellule(cx, b, texte=None)


@pytest.mark.parametrize("champs", [{"rangee": 0}, {"colonne": 0}, {"fusion_rangees": 0}, {"fusion_colonnes": -1},
                                    {"x0": -1}, {"x0": 600, "x1": 500}, {"y0": 450, "y1": 430}])
def test_cellule_valeurs_refusees(un_tableau, champs):
    cx, b = un_tableau
    with pytest.raises(psycopg.errors.CheckViolation), cx.transaction():
        cellule(cx, b, **champs)


@pytest.mark.parametrize("valeur", NON_FINIS)
@pytest.mark.parametrize("colonne", ["x0", "y0", "x1", "y1"])
def test_cellule_coordonnee_non_finie_refusee(un_tableau, colonne, valeur):
    cx, b = un_tableau
    with pytest.raises(psycopg.errors.CheckViolation), cx.transaction():
        cellule(cx, b, **{colonne: valeur})


def test_une_case_par_position(un_tableau):
    cx, b = un_tableau
    cellule(cx, b, rangee=2, colonne=3)
    cellule(cx, b, rangee=3, colonne=2)
    with pytest.raises(psycopg.errors.UniqueViolation), cx.transaction():
        cellule(cx, b, rangee=2, colonne=3)


def test_supprimer_un_bloc_ou_une_case_seuls_refuse(un_tableau):
    """Migration 009 : un bloc et ses cases ne partent qu'avec toute leur lecture (SCHEMA.md, décision 31)."""
    cx, b = un_tableau
    cellule(cx, b)
    cellule(cx, b, colonne=2)
    with pytest.raises(psycopg.errors.RaiseException, match="seulement avec toute sa lecture"), cx.transaction():
        cx.execute("DELETE FROM bloc WHERE id = %s", (b,))
    with pytest.raises(psycopg.errors.RaiseException, match="seulement avec toute sa lecture"), cx.transaction():
        cx.execute("DELETE FROM cellule")
    assert cx.execute("SELECT count(*) FROM cellule").fetchone()[0] == 2


# --- renvoi -----------------------------------------------------------------------------------------------------

def test_renvoi_valide_et_exemple_de_schema(une_ligne):
    """L'exemple de SCHEMA.md : sur « … prévues à l'article 4 », debut = 32 et fin = 41 désignent « article 4 »."""
    cx, i = une_ligne
    renvoi(cx, i)
    lu = cx.execute("SELECT substr(l.texte, r.debut + 1, r.fin - r.debut), r.cible_texte FROM renvoi r "
                    "JOIN ligne l ON l.id = r.ligne_id").fetchone()
    assert lu == ("article 4", "article 4")


@pytest.mark.parametrize("type_cible", TYPES_CIBLE)
@pytest.mark.parametrize("origine", ORIGINES)
def test_types_et_origines_permis(une_ligne, type_cible, origine):
    cx, i = une_ligne
    renvoi(cx, i, type_cible=type_cible, origine=origine)


@pytest.mark.parametrize("champs", [{"type_cible": "article"}, {"type_cible": "Section"}, {"origine": "signets"},
                                    {"cible_texte": ""}, {"cible_texte": "  "}, {"debut": -1},
                                    {"debut": 32, "fin": 32}, {"debut": 41, "fin": 32}])
def test_renvoi_valeurs_refusees(une_ligne, champs):
    cx, i = une_ligne
    with pytest.raises(psycopg.errors.CheckViolation), cx.transaction():
        renvoi(cx, i, **champs)


@pytest.mark.parametrize("type_cible", ["section", "annexe"])
def test_section_ou_annexe_peut_viser_une_section(lect, une_ligne, type_cible):
    cx, i = une_ligne
    renvoi(cx, i, type_cible=type_cible, section_cible_id=lect.section(4, numero="4"))


@pytest.mark.parametrize("type_cible", ["tableau", "page", "externe"])
def test_les_autres_ne_visent_pas_de_section(lect, une_ligne, type_cible):
    cx, i = une_ligne
    s = lect.section(4, numero="4")
    with pytest.raises(psycopg.errors.CheckViolation), cx.transaction():
        renvoi(cx, i, type_cible=type_cible, cible_texte="article L113-1 du Code des assurances", section_cible_id=s)


def test_un_renvoi_par_debut_de_ligne(une_ligne):
    cx, i = une_ligne
    renvoi(cx, i, debut=32, fin=41)
    renvoi(cx, i, debut=0, fin=4, cible_texte="dans", type_cible="externe")
    with pytest.raises(psycopg.errors.UniqueViolation), cx.transaction():
        renvoi(cx, i, debut=32, fin=39)


def test_rattachement_du_renvoi_fige(lect, une_ligne):
    """Migration 009 : plus de `ON DELETE SET NULL` ; la section visée ne part pas seule, et le rattachement
    d'origine ne se modifie pas (une correction s'ajoute dans `rattachement`)."""
    cx, i = une_ligne
    s = lect.section(4, numero="4")
    r = renvoi(cx, i, section_cible_id=s)
    with pytest.raises(psycopg.errors.RaiseException), cx.transaction():
        cx.execute("DELETE FROM section WHERE id = %s", (s,))
    with pytest.raises(psycopg.errors.RaiseException), cx.transaction():
        cx.execute("UPDATE renvoi SET section_cible_id = NULL WHERE id = %s", (r,))
    assert cx.execute("SELECT section_cible_id FROM renvoi WHERE id = %s", (r,)).fetchone()[0] == s


def test_supprimer_une_ligne_ou_un_renvoi_seuls_refuse(une_ligne):
    cx, i = une_ligne
    renvoi(cx, i)
    with pytest.raises(psycopg.errors.RaiseException, match="seulement avec toute sa lecture"), cx.transaction():
        cx.execute("DELETE FROM ligne WHERE id = %s", (i,))
    with pytest.raises(psycopg.errors.RaiseException, match="seulement avec toute sa lecture"), cx.transaction():
        cx.execute("DELETE FROM renvoi")
    assert cx.execute("SELECT count(*) FROM renvoi").fetchone()[0] == 1


def test_supprimer_la_lecture_efface_toute_la_couche(lect, une_ligne):
    """La lecture emporte tout : pages, blocs, lignes, cellules, sections, sommaire et renvois."""
    cx, i = une_ligne
    s = lect.section(4, numero="4")
    renvoi(cx, i, section_cible_id=s)
    cellule(cx, bloc(cx, lect.pages[1], ordre=3, type_bloc="tableau"))
    cx.execute("DELETE FROM lecture WHERE id = %s", (lect.id,))
    restes = cx.execute("SELECT (SELECT count(*) FROM renvoi), (SELECT count(*) FROM cellule),"
                        " (SELECT count(*) FROM section), (SELECT count(*) FROM ligne)").fetchone()
    assert restes == (0, 0, 0, 0)
    assert cx.execute("SELECT count(*) FROM document").fetchone()[0] == 1   # le document, lui, reste
