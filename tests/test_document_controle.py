"""Contrôle d'une lecture en mémoire (src/couverture/document/controle.py) : sans base, sans PDF.

Une lecture fictive valide passe sans constat ; puis chaque règle est prise en défaut une à une, et le message dit
où et quoi."""

import math

import pytest

from couverture.document.controle import (SEUIL_IMAGE_PLEINE_PAGE, comparer_au_document, controler, indice,
                                          nettoyer_metadonnee)
from couverture.document.modele import BlocLu, CelluleLue, LectureLue, LigneLue, PageLue, Rectangle, SegmentLu

L, H = 595.28, 841.89
TEXTE = "Sont exclus les dommages"


def seg(debut, fin, **champs):
    return SegmentLu(debut, fin, champs.get("police", "ArialMT"), champs.get("taille", 9.5), champs.get("gras", False),
                     False, champs.get("couleur"))


def ligne(texte=TEXTE, y=120.0, segments=None):
    return LigneLue(texte, Rectangle(60, y, 500, y + 11),
                    [seg(0, len(texte))] if segments is None else segments)


def bloc_texte(*lignes, zone="corps"):
    return BlocLu("texte", zone, Rectangle(56.7, 100, 538.6, 200), lignes=list(lignes) or [ligne()])


def tableau(*cellules):
    return BlocLu("tableau", "corps", Rectangle(56.7, 300, 538.6, 360), cellules=list(cellules) or [
        CelluleLue(1, 1, "Garantie", Rectangle(56.7, 300, 300, 330), entete=True),
        CelluleLue(1, 2, "Plafond", Rectangle(300, 300, 538.6, 330), entete=True),
        CelluleLue(2, 1, "Vol", Rectangle(56.7, 330, 300, 360)),
        CelluleLue(2, 2, "3 000 €\npar sinistre", Rectangle(300, 330, 538.6, 360)),
    ])


def page(numero=1, *blocs, invisibles=0):
    return PageLue(numero, L, H, caracteres_invisibles=invisibles, blocs=list(blocs) or [bloc_texte(), tableau()])


def lecture(*pages, nb_pages=2, avec_segments=True, producteur="Adobe PDF Library 17.0", createur=None):
    return LectureLue("pdfplumber", "0.11.4", "essai-v1", nb_pages, producteur, createur, False,
                      avec_segments=avec_segments, pages=list(pages) or [page(1), page(2)])


def anomalies(lect):
    return [str(c) for c in controler(lect).anomalies]


def une_anomalie(lect, *morceaux):
    """Exactement une anomalie, dont le texte contient chacun des morceaux."""
    a = anomalies(lect)
    assert len(a) == 1, a
    assert all(m in a[0] for m in morceaux), a[0]


def test_une_lecture_valide_passe_sans_constat():
    r = controler(lecture())
    assert r.acceptee and r.anomalies == [] and r.signalements == []


def test_une_lecture_sans_segments_valide():
    sans = lecture(page(1, BlocLu("texte", "corps", Rectangle(56.7, 100, 538.6, 200), lignes=[ligne(segments=[])])),
                   nb_pages=1, avec_segments=False)
    assert controler(sans).acceptee


# --- lecture ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("nom", ["outil", "version_outil", "methode"])
@pytest.mark.parametrize("valeur", ["", "  ", "a\x00b"])
def test_textes_de_la_lecture(nom, valeur):
    lect = lecture()
    setattr(lect, nom, valeur)
    une_anomalie(lect, "lecture : ", nom)


def test_plus_de_pages_lues_que_le_document():
    une_anomalie(lecture(nb_pages=1), "2 pages lues pour un document de 1")


def test_lecture_incomplete_signalee_pas_refusee():
    r = controler(lecture(nb_pages=48))
    assert r.acceptee
    assert [str(s) for s in r.signalements] == [
        "lecture : lecture incomplète : 2 pages lues sur 48 ; elle ne pourra pas être activée"]


@pytest.mark.parametrize("nb", [0, -3])
def test_nombre_de_pages_du_document_invalide(nb):
    une_anomalie(lecture(nb_pages=nb), "nombre de pages du document invalide")


# --- page -------------------------------------------------------------------------------------------------------

def test_pages_qui_ne_se_suivent_pas():
    une_anomalie(lecture(page(1), page(3), nb_pages=3), "page 2 de la lecture", "numérotée 3")


def test_page_en_double():
    une_anomalie(lecture(page(1), page(1)), "page 2 de la lecture", "numérotée 1")


@pytest.mark.parametrize("largeur, hauteur", [(0, H), (L, -1), (math.nan, H), (L, math.inf)])
def test_dimensions_de_page_invalides(largeur, hauteur):
    p = page(1)
    p.largeur, p.hauteur = largeur, hauteur
    une_anomalie(lecture(p, nb_pages=1), "page 1 : dimensions invalides")


def test_rotation_invalide():
    p = page(1)
    p.rotation = 45
    une_anomalie(lecture(p, nb_pages=1), "page 1 : rotation 45")


# --- bloc -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("champ, valeur, attendu", [("type_bloc", "titre", "type inconnu"),
                                                    ("zone", "marge", "zone inconnue")])
def test_type_ou_zone_inconnus(champ, valeur, attendu):
    b = bloc_texte()
    setattr(b, champ, valeur)
    une_anomalie(lecture(page(1, b), nb_pages=1), "page 1, bloc 1", attendu)


@pytest.mark.parametrize("rect, attendu", [
    (Rectangle(56.7, 100, 600, 200), "dépasse la page"),
    (Rectangle(-1, 100, 538.6, 200), "coordonnée non finie ou négative (x0)"),
    (Rectangle(56.7, math.nan, 538.6, 200), "coordonnée non finie ou négative (y0)"),
    (Rectangle(56.7, 100, math.inf, 200), "coordonnée non finie ou négative (x1)"),
    (Rectangle(538.6, 100, 56.7, 200), "rectangle à l'envers"),
])
def test_rectangle_de_bloc(rect, attendu):
    b = BlocLu("image", "corps", rect)
    une_anomalie(lecture(page(1, bloc_texte(), b), nb_pages=1), "page 1, bloc 2", attendu)


def test_lignes_hors_d_un_bloc_texte():
    b = BlocLu("image", "corps", Rectangle(56.7, 100, 538.6, 200), lignes=[ligne()])
    une_anomalie(lecture(page(1, b), nb_pages=1), "page 1, bloc 1", "seul un bloc « texte » en a")


def test_cellules_hors_d_un_bloc_tableau():
    b = bloc_texte()
    b.cellules = [CelluleLue(1, 1, "x", Rectangle(60, 120, 100, 130))]
    une_anomalie(lecture(page(1, b), nb_pages=1), "page 1, bloc 1", "seul un bloc « tableau » en a")


# --- ligne et segments ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("texte", ["", "   ", "ab\x00c"])
def test_texte_de_ligne(texte):
    une_anomalie(lecture(page(1, bloc_texte(ligne(texte, segments=[]))), nb_pages=1, avec_segments=False),
                 "page 1, bloc 1, ligne 1", "texte")


def test_texte_garde_tel_quel_accepte():
    """Espaces, ligature, trait d'union de fin de ligne : la couche document ne corrige rien."""
    brut = "  les dommages résul-  ﬁn "
    assert controler(lecture(page(1, bloc_texte(ligne(brut))), nb_pages=1)).acceptee


def test_ligne_hors_de_son_bloc():
    une_anomalie(lecture(page(1, bloc_texte(ligne(y=195))), nb_pages=1), "page 1, bloc 1, ligne 1", "dépasse son bloc")


def test_segments_absents_alors_qu_annonces():
    une_anomalie(lecture(page(1, bloc_texte(ligne(segments=[]))), nb_pages=1), "aucun segment alors que")


def test_segments_presents_alors_que_non_annonces():
    une_anomalie(lecture(page(1, bloc_texte(ligne())), nb_pages=1, avec_segments=False), "des segments alors que")


@pytest.mark.parametrize("segments, attendu", [
    ([seg(0, 10), seg(10, 30)], "dépasse la ligne (24 caractères)"),
    ([seg(0, 12), seg(10, 24)], "chevauche le segment précédent (qui finit en 12)"),
    ([seg(0, 10), seg(12, 24)], "trou avant ce segment (caractères 10 à 12"),
    ([seg(2, 24)], "trou avant ce segment (caractères 0 à 2"),
    ([seg(0, 20)], "segments incomplets : les caractères 20 à 24"),
    ([seg(0, 10), seg(10, 10), seg(10, 24)], "positions invalides"),
    ([seg(0, 24, police=" ")], "police sans caractère visible"),
    ([seg(0, 24, taille=0)], "taille invalide"),
    ([seg(0, 24, taille=math.nan)], "taille invalide"),
    ([seg(0, 24, couleur="#1f3864")], "couleur « #1f3864 »"),
    ([seg(0, 24, couleur="1F3864")], "couleur « 1F3864 »"),
])
def test_segments_fautifs(segments, attendu):
    une_anomalie(lecture(page(1, bloc_texte(ligne(segments=segments))), nb_pages=1), "page 1, bloc 1, ligne 1",
                 attendu)


def test_segments_dans_le_desordre_acceptes():
    """L'ordre de la liste ne compte pas : ce sont les positions qui comptent."""
    assert controler(lecture(page(1, bloc_texte(ligne(segments=[seg(11, 24), seg(0, 11)]))), nb_pages=1)).acceptee


# --- cellules ---------------------------------------------------------------------------------------------------

def case(rangee, colonne, **champs):
    return CelluleLue(rangee, colonne, champs.pop("texte", "x"), champs.pop("rect", Rectangle(60, 310, 100, 320)),
                      **champs)


def test_case_vide_acceptee():
    t = tableau(case(1, 1, texte=""), case(1, 2, texte="  "))
    assert controler(lecture(page(1, bloc_texte(), t), nb_pages=1)).acceptee


def test_case_fusionnee_acceptee():
    """Une case qui couvre deux colonnes, enregistrée une fois, en haut à gauche."""
    t = tableau(case(1, 1, fusion_colonnes=2), case(2, 1), case(2, 2))
    assert controler(lecture(page(1, bloc_texte(), t), nb_pages=1)).acceptee


@pytest.mark.parametrize("cases, attendu", [
    ([case(1, 1), case(2, 2)], "grille de 2 × 2 avec des positions vides : (1, 2), (2, 1)"),
    ([case(1, 1, fusion_colonnes=2), case(1, 2)], "la position (1, 2) est déjà occupée par la case (1, 1)"),
    ([case(1, 1), case(1, 1)], "la position (1, 1) est déjà occupée"),
    ([case(0, 1)], "au moins 1"),
    ([case(1, 1, fusion_rangees=0)], "au moins 1"),
    ([case(1, 1, rect=Rectangle(60, 290, 100, 320))], "dépasse son bloc"),
    ([case(1, 1, texte=None)], "texte absent"),
    ([case(1, 1, texte="a\x00")], "caractère nul"),
])
def test_grilles_fautives(cases, attendu):
    une_anomalie(lecture(page(1, bloc_texte(), tableau(*cases)), nb_pages=1), "page 1, bloc 2", attendu)


# --- PDF natifs seulement (décision 27) ---------------------------------------------------------------------------

def image(part=1.0):
    """Une image centrée qui couvre `part` de la surface de la page."""
    cote = math.sqrt(part)
    x0, y0 = L * (1 - cote) / 2, H * (1 - cote) / 2
    return BlocLu("image", "corps", Rectangle(x0, y0, L - x0, H - y0))


def test_texte_invisible_refuse_avec_indice():
    une_anomalie(lecture(page(1, invisibles=1250), nb_pages=1, createur="Adobe InDesign 20.2"),
                 "page 1 : texte invisible (1250 caractères), PDF scanné ? (PDF fabriqué par « Adobe PDF Library 17.0 »,"
                 " créé avec « Adobe InDesign 20.2 »)")


def test_texte_invisible_sans_metadonnees():
    une_anomalie(lecture(page(1, invisibles=3), nb_pages=1, producteur=None),
                 "page 1 : texte invisible (3 caractères), PDF scanné ?")
    assert anomalies(lecture(page(1, invisibles=3), nb_pages=1, producteur=None))[0].endswith("PDF scanné ?")


def test_nombre_d_invisibles_negatif():
    une_anomalie(lecture(page(1, invisibles=-1), nb_pages=1), "caractères invisibles invalide")


def test_image_pleine_page_sans_texte_refusee():
    une_anomalie(lecture(page(1, image()), nb_pages=1),
                 "page 1 : une image couvre la page et aucun texte n'est lisible, PDF scanné ? (PDF fabriqué par")


def test_image_pleine_page_et_cases_vides_refusee():
    """Des cases vides ne sont pas du texte lisible."""
    une_anomalie(lecture(page(1, image(), tableau(case(1, 1, texte=" "))), nb_pages=1),
                 "une image couvre la page et aucun texte n'est lisible")


def test_seuil_de_l_image_pleine_page():
    juste_dessous = controler(lecture(page(1, image(SEUIL_IMAGE_PLEINE_PAGE - 0.01)), nb_pages=1))
    assert juste_dessous.acceptee
    une_anomalie(lecture(page(1, image(SEUIL_IMAGE_PLEINE_PAGE + 0.01)), nb_pages=1), "une image couvre la page")


def test_image_de_fond_sous_du_texte_signalee():
    r = controler(lecture(page(1, image(), bloc_texte()), nb_pages=1))
    assert r.acceptee
    assert [str(s) for s in r.signalements] == ["page 1 : une image couvre la page, sous du texte lisible "
                                                "(image de fond ?)"]


def test_texte_d_un_tableau_suffit_sous_une_image():
    assert controler(lecture(page(1, image(), tableau()), nb_pages=1)).acceptee


def test_page_blanche_signalee():
    r = controler(lecture(page(1), PageLue(2, L, H, caracteres_invisibles=0)))
    assert r.acceptee
    assert [str(s) for s in r.signalements] == ["page 2 : aucun texte (page blanche ou dessinée ?)"]


def test_pdf_protege_accepte():
    lect = lecture()
    lect.chiffre = True
    assert controler(lect).acceptee


# --- métadonnées et document déjà enregistré --------------------------------------------------------------------

@pytest.mark.parametrize("brut, net", [(None, None), ("", None), ("  \t", None), ("\x00", None),
                                       ("Adobe\x00 PDF", "Adobe PDF"), (" iLovePDF ", " iLovePDF ")])
def test_nettoyer_metadonnee(brut, net):
    assert nettoyer_metadonnee(brut) == net


def test_indice_ignore_les_valeurs_vides():
    assert indice(lecture(producteur="  ", createur=None)) == ""


def test_meme_document_lu_pareil():
    assert comparer_au_document(lecture(nb_pages=2), 2, "Adobe PDF Library 17.0", None, False) == []


def test_metadonnees_nettoyees_avant_comparaison():
    assert comparer_au_document(lecture(producteur="Adobe PDF Library 17.0\x00", createur=" "), 2,
                                "Adobe PDF Library 17.0", None, False) == []


def test_meme_document_lu_autrement():
    ecarts = [str(c) for c in comparer_au_document(lecture(nb_pages=2), 3, "Autre", None, True)]
    assert ecarts == [
        "document : nombre de pages lu : 2 ; déjà enregistré : 3 (même fichier, il doit se lire pareil)",
        "document : producteur lu : 'Adobe PDF Library 17.0' ; déjà enregistré : 'Autre' (même fichier, il doit se "
        "lire pareil)",
        "document : protection (chiffre) lu : False ; déjà enregistré : True (même fichier, il doit se lire pareil)",
    ]


def test_plusieurs_anomalies_toutes_rapportees():
    """Une lecture fautive à plusieurs endroits : chaque faute est rapportée, pas seulement la première."""
    lect = lecture(page(1, bloc_texte(ligne(" ", segments=[]))), page(3, invisibles=2), nb_pages=3)
    a = anomalies(lect)
    assert len(a) == 4, a   # ligne vide, puis segments manquants, page mal numérotée, texte invisible
