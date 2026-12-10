"""La forme d'une lecture en mémoire (src/couverture/document/modele.py) : sans base, sans PDF."""

import ast
from pathlib import Path

import pytest

from couverture.document.modele import (BlocLu, CelluleLue, LectureLue, LigneLue, MarqueLue, PageLue, Rectangle,
                                        SegmentLu)

R = Rectangle(56.7, 118.2, 512.3, 129.8)
PYMUPDF = {"outil": "pymupdf", "version_outil": "2.2", "source_texte": "natif", "regle_aiguillage": "essai"}


def lecture_fictive() -> LectureLue:
    """Deux pages : un en-tête, un bloc de texte de deux lignes (avec segments), un tableau 2 × 2."""
    ligne = LigneLue("Sont exclus les dommages", R, [SegmentLu(0, 11, "Arial-BoldMT", 9.5, True, False, "#1F3864"),
                                                    SegmentLu(11, 24, "ArialMT", 9.5, False, False)])
    tableau = BlocLu("tableau", "corps", Rectangle(56.7, 300, 538.6, 360), **PYMUPDF, cellules=[
        CelluleLue(1, 1, "Garantie", Rectangle(56.7, 300, 300, 330), entete=True),
        CelluleLue(1, 2, "Plafond", Rectangle(300, 300, 538.6, 330), entete=True),
        CelluleLue(2, 1, "Vol", Rectangle(56.7, 330, 300, 360)),
        CelluleLue(2, 2, "3 000 €\npar sinistre", Rectangle(300, 330, 538.6, 360)),
    ])
    page1 = PageLue(1, 595.28, 841.89, blocs=[
        BlocLu("texte", "en_tete", Rectangle(56.7, 20, 538.6, 32), [LigneLue("Conditions générales", R)], **PYMUPDF),
        BlocLu("texte", "corps", Rectangle(56.7, 118.2, 538.6, 142), [ligne, LigneLue("résul-", R)], **PYMUPDF),
        tableau,
    ])
    return LectureLue("pdfplumber", "0.11.4", "essai-v1", nb_pages_document=48, producteur="Adobe PDF Library 17.0",
                      createur=None, chiffre=False, avec_segments=True,
                      pages=[page1, PageLue(2, 595.28, 841.89, rotation=90)])


def test_une_lecture_se_construit_et_garde_l_ordre():
    lect = lecture_fictive()
    assert lect.nb_pages_lues == 2
    blocs = lect.pages[0].blocs
    assert [b.zone for b in blocs] == ["en_tete", "corps", "corps"]   # l'ordre de lecture est l'ordre de la liste
    assert [ligne.texte for ligne in blocs[1].lignes] == ["Sont exclus les dommages", "résul-"]
    assert blocs[2].cellules[3].texte == "3 000 €\npar sinistre"


def test_valeurs_par_defaut():
    page = PageLue(3, 595.28, 841.89)
    cellule = CelluleLue(1, 1, "", R)
    bloc = BlocLu("image", "corps", R, outil="pymupdf", version_outil="2.2", source_texte=None,
                  regle_aiguillage="essai")
    assert (page.rotation, page.blocs) == (0, [])
    assert (bloc.lignes, bloc.cellules, bloc.reponse) == ([], [], None)
    assert (LigneLue("x", R).marques, MarqueLue(0, 1, "gras").niveau) == ([], None)
    assert (cellule.fusion_rangees, cellule.fusion_colonnes, cellule.entete) == (1, 1, False)
    assert SegmentLu(0, 1, "ArialMT", 9.0, False, False).couleur is None
    assert LectureLue("outil", "1", "m", 1, None, None, False).avec_segments is False


@pytest.mark.parametrize("classe, champs", [
    (LectureLue, {"outil": "o", "version_outil": "1", "methode": "m", "nb_pages_document": 1, "chiffre": False}),
    (BlocLu, {"type_bloc": "texte", "zone": "corps", "rectangle": R, "outil": "pymupdf", "version_outil": "2.2"}),
])
def test_ce_que_le_lecteur_doit_dire_est_obligatoire(classe, champs):
    """Un lecteur ne peut pas oublier : producteur, créateur, protection ; la source du texte de chaque bloc."""
    with pytest.raises(TypeError):
        classe(**champs)


def test_listes_non_partagees():
    """Chaque objet a ses propres listes : remplir un bloc ne remplit pas le voisin."""
    a, b = BlocLu("texte", "corps", R, **PYMUPDF), BlocLu("texte", "corps", R, **PYMUPDF)
    a.lignes.append(LigneLue("x", R))
    assert b.lignes == []


def test_le_modele_ne_depend_ni_d_un_outil_ni_de_la_base():
    source = Path("src/couverture/document/modele.py").read_text(encoding="utf-8")
    modules = {n.module for n in ast.walk(ast.parse(source)) if isinstance(n, ast.ImportFrom)}
    modules |= {a.name for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Import) for a in n.names}
    assert modules <= {"__future__", "dataclasses", "decimal", "typing"}
