"""Contrôle d'une lecture en mémoire (src/couverture/document/controle.py) : sans base, sans PDF.

Une lecture fictive valide passe sans constat ; puis chaque règle est prise en défaut une à une, et le message dit
où et quoi."""

import math
from decimal import Decimal

import pytest

from couverture.document.controle import comparer_au_document, controler, controler_reponse, nettoyer_metadonnee
from couverture.document.modele import (BlocLu, CelluleLue, LectureLue, LigneLue, MarqueLue, PageLue, Rectangle,
                                        ReponseOutilLue, SegmentLu)

L, H = 595.28, 841.89
TEXTE = "Sont exclus les dommages"


def seg(debut, fin, **champs):
    return SegmentLu(debut, fin, champs.get("police", "ArialMT"), champs.get("taille", 9.5), champs.get("gras", False),
                     False, champs.get("couleur"))


def ligne(texte=TEXTE, y=120.0, segments=None):
    return LigneLue(texte, Rectangle(60, y, 500, y + 11),
                    [seg(0, len(texte))] if segments is None else segments)


def bloc(type_bloc, rect, source="natif", outil="pymupdf", version="2.2", aiguillage="essai", **champs):
    """Un bloc de test lu par PyMuPDF dans le texte natif (aucune source pour une image)."""
    return BlocLu(type_bloc, champs.pop("zone", "corps"), rect, outil=outil, version_outil=version,
                  source_texte=None if type_bloc == "image" else source, regle_aiguillage=aiguillage, **champs)


def bloc_texte(*lignes, zone="corps", source="natif"):
    return bloc("texte", Rectangle(56.7, 100, 538.6, 200), source, zone=zone, lignes=list(lignes) or [ligne()])


def tableau(*cellules):
    return bloc("tableau", Rectangle(56.7, 300, 538.6, 360), cellules=list(cellules) or [
        CelluleLue(1, 1, "Garantie", Rectangle(56.7, 300, 300, 330), entete=True),
        CelluleLue(1, 2, "Plafond", Rectangle(300, 300, 538.6, 330), entete=True),
        CelluleLue(2, 1, "Vol", Rectangle(56.7, 330, 300, 360)),
        CelluleLue(2, 2, "3 000 €\npar sinistre", Rectangle(300, 330, 538.6, 360)),
    ])


def page(numero=1, *blocs):
    return PageLue(numero, L, H, blocs=list(blocs) or [bloc_texte(), tableau()])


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
    sans = lecture(page(1, bloc_texte(ligne(segments=[]))),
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
    b = bloc("image", rect)
    une_anomalie(lecture(page(1, bloc_texte(), b), nb_pages=1), "page 1, bloc 2", attendu)


def test_lignes_hors_d_un_bloc_texte():
    b = bloc("image", Rectangle(56.7, 100, 538.6, 200), lignes=[ligne()])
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


# --- tous les types de PDF (décision 28) ---------------------------------------------------------------------------

def image(part=1.0):
    """Une image centrée qui couvre `part` de la surface de la page."""
    cote = math.sqrt(part)
    x0, y0 = L * (1 - cote) / 2, H * (1 - cote) / 2
    return bloc("image", Rectangle(x0, y0, L - x0, H - y0))


def reponse(**champs):
    """Une réponse réussie de PaddleOCR-VL pour la page 1."""
    valeurs = {"numero_page": 1, "outil": "paddleocr-vl", "version_outil": "3.7.0",
               "reglages": {"dpi": 200, "orientation_lignes": False}, "materiel": "gpu", "empreinte_image": "a" * 64,
               "contenu": '{"parsing_res_list": []}', "markdown": "## Article 1", "erreur": None, "duree_ms": 46000,
               "prix": Decimal("0"), "pages_facturees": None}
    return ReponseOutilLue(**{**valeurs, **champs})


def reconnu(*lignes, rep=None, **champs):
    """Un bloc reconnu par PaddleOCR-VL, tiré de `rep` (une réponse réussie de la page 1 par défaut)."""
    return bloc("texte", Rectangle(56.7, 100, 538.6, 200), "reconnu", outil="paddleocr-vl", version="3.7.0",
                lignes=list(lignes) or [ligne(segments=[])], reponse=reponse() if rep is None else rep, **champs)


def test_page_scannee_reconnue_acceptee():
    """Une image pleine page sous des blocs reconnus : le cas du PDF C, accepté depuis la décision 28."""
    r = controler(lecture(page(1, image(), reconnu(ligne("Article 1", segments=[]), ligne(segments=[]))),
                          nb_pages=1))
    assert r.acceptee and r.signalements == []


def test_texte_invisible_accepte():
    assert controler(lecture(page(1, bloc_texte(ligne(segments=[]), source="invisible")), nb_pages=1)).acceptee


def test_image_seule_signalee_pas_refusee():
    r = controler(lecture(page(1, image()), nb_pages=1))
    assert r.acceptee
    assert [str(s) for s in r.signalements] == ["page 1 : aucun texte (page blanche ou dessinée ?)"]


def test_page_blanche_signalee():
    r = controler(lecture(page(1), PageLue(2, L, H)))
    assert r.acceptee
    assert [str(s) for s in r.signalements] == ["page 2 : aucun texte (page blanche ou dessinée ?)"]


def test_pdf_protege_accepte():
    lect = lecture()
    lect.chiffre = True
    assert controler(lect).acceptee


# --- outil et source de chaque bloc -----------------------------------------------------------------------------

@pytest.mark.parametrize("nom", ["outil", "version_outil", "regle_aiguillage"])
@pytest.mark.parametrize("valeur", ["", " ", "a\x00b", None])
def test_outil_du_bloc(nom, valeur):
    b = bloc_texte()
    setattr(b, nom, valeur)
    une_anomalie(lecture(page(1, b), nb_pages=1), "page 1, bloc 1", nom)


def test_outil_et_source_obligatoires():
    """Un lecteur ne peut pas oublier de dire qui a lu le bloc, d'où vient son texte, ni quelle branche de la règle
    d'aiguillage a décidé de son type."""
    with pytest.raises(TypeError):
        BlocLu("texte", "corps", Rectangle(0, 0, 1, 1), outil="pymupdf", version_outil="2.2", regle_aiguillage="r")
    with pytest.raises(TypeError):
        BlocLu("texte", "corps", Rectangle(0, 0, 1, 1), source_texte="natif", regle_aiguillage="r")
    with pytest.raises(TypeError):
        BlocLu("texte", "corps", Rectangle(0, 0, 1, 1), outil="pymupdf", version_outil="2.2", source_texte="natif")


def test_source_inconnue():
    une_anomalie(lecture(page(1, bloc_texte(source="scan")), nb_pages=1), "page 1, bloc 1",
                 "source du texte inconnue « scan »")


def test_image_avec_une_source():
    b = image(0.2)
    b.source_texte = "natif"
    une_anomalie(lecture(page(1, bloc_texte(), b), nb_pages=1), "page 1, bloc 2", "une image n'a pas de source")


@pytest.mark.parametrize("type_bloc", ["texte", "tableau"])
def test_bloc_de_texte_sans_source(type_bloc):
    b = bloc_texte() if type_bloc == "texte" else tableau()
    b.source_texte = None
    une_anomalie(lecture(page(1, b), nb_pages=1), "page 1, bloc 1", f"un bloc « {type_bloc} » doit dire")


# --- bloc reconnu et sa réponse ---------------------------------------------------------------------------------

def test_bloc_reconnu_sans_reponse():
    b = reconnu()
    b.reponse = None
    une_anomalie(lecture(page(1, b), nb_pages=1), "page 1, bloc 1", "sans la réponse d'outil")


def test_reponse_pour_un_bloc_natif():
    b = bloc_texte()
    b.reponse = reponse()
    une_anomalie(lecture(page(1, b), nb_pages=1), "page 1, bloc 1", "qui n'est pas « reconnu »")


@pytest.mark.parametrize("champs, attendu", [
    ({"contenu": None, "markdown": None, "erreur": "délai dépassé"}, "appel en erreur"),
    ({"numero_page": 2}, "réponse de la page 2"),
    ({"outil": "pp-ocr"}, "tiré de la réponse de « pp-ocr 3.7.0 »"),
    ({"version_outil": "3.6.0"}, "tiré de la réponse de « paddleocr-vl 3.6.0 »"),
])
def test_reponse_qui_ne_va_pas_avec_le_bloc(champs, attendu):
    une_anomalie(lecture(page(1, reconnu(rep=reponse(**champs))), nb_pages=1), "page 1, bloc 1", attendu)


def test_ligne_reconnue_sans_position_signalee():
    b = reconnu(LigneLue("Article 1", Rectangle(56.7, 100, 538.6, 200)))
    r = controler(lecture(page(1, b), nb_pages=1))
    assert r.acceptee
    assert [str(s) for s in r.signalements] == ["page 1, bloc 1, ligne 1 : ligne reconnue sans position propre "
                                                "(rectangle de son bloc) : le rapprochement avec l'outil de position "
                                                "a échoué"]


# --- segments et marques : règle symétrique (décision 30) -------------------------------------------------------

def test_segments_hors_du_natif():
    une_anomalie(lecture(page(1, reconnu(ligne())), nb_pages=1), "des segments dans un bloc « reconnu »")
    une_anomalie(lecture(page(1, bloc_texte(ligne(), source="invisible")), nb_pages=1),
                 "des segments dans un bloc « invisible »")


@pytest.mark.parametrize("source", ["natif", "invisible"])
def test_marques_hors_du_reconnu(source):
    li = ligne(segments=[] if source == "invisible" else None)
    li.marques = [MarqueLue(0, 4, "gras")]
    une_anomalie(lecture(page(1, bloc_texte(li, source=source)), nb_pages=1),
                 f"des marques dans un bloc « {source} »")


def avec_marques(*marques, texte=TEXTE):
    return LigneLue(texte, Rectangle(60, 120, 500, 131), marques=list(marques))


def test_marques_valides():
    """Un titre de niveau 2, en gras sur un morceau ; deux natures différentes peuvent se chevaucher."""
    li = avec_marques(MarqueLue(0, 24, "titre", 2), MarqueLue(0, 11, "gras"), MarqueLue(5, 11, "italique"),
                      MarqueLue(11, 24, "gras"))
    assert controler(lecture(page(1, reconnu(li)), nb_pages=1)).acceptee


@pytest.mark.parametrize("marques, attendu", [
    ([MarqueLue(0, 30, "gras")], "dépasse la ligne (24 caractères)"),
    ([MarqueLue(4, 4, "gras")], "positions invalides"),
    ([MarqueLue(-1, 4, "gras")], "positions invalides"),
    ([MarqueLue(0, 12, "gras"), MarqueLue(10, 20, "gras")], "chevauche la marque « gras » précédente"),
    ([MarqueLue(0, 4, "souligne")], "nature inconnue « souligne »"),
    ([MarqueLue(0, 24, "titre")], "niveau de titre invalide (None)"),
    ([MarqueLue(0, 24, "titre", 7)], "niveau de titre invalide (7)"),
    ([MarqueLue(0, 4, "gras", 1)], "un niveau (1) pour une marque « gras »"),
])
def test_marques_fautives(marques, attendu):
    une_anomalie(lecture(page(1, reconnu(avec_marques(*marques))), nb_pages=1), "page 1, bloc 1, ligne 1",
                 attendu)


# --- réponse d'un outil, contrôlée à part ------------------------------------------------------------------------

def constats_reponse(**champs):
    return [str(c) for c in controler_reponse(reponse(**champs), nb_pages_document=3).anomalies]


def test_reponse_valide():
    assert constats_reponse() == []
    assert constats_reponse(contenu=None, markdown=None, erreur="HTTP 503") == []
    assert constats_reponse(materiel="api", prix=Decimal("0.004"), pages_facturees=1) == []


@pytest.mark.parametrize("champs, attendu", [
    ({"numero_page": 4}, "page 4 hors du document (3 pages)"),
    ({"numero_page": 0}, "page 0 hors du document"),
    ({"outil": " "}, "outil sans caractère visible"),
    ({"materiel": "tpu"}, "matériel inconnu « tpu »"),
    ({"empreinte_image": "A" * 64}, "empreinte de l'image invalide"),
    ({"empreinte_image": "a" * 63}, "empreinte de l'image invalide"),
    ({"erreur": "HTTP 503"}, "jamais les deux ni aucune"),
    ({"contenu": None, "markdown": None}, "jamais les deux ni aucune"),
    ({"contenu": " "}, "contenu sans caractère visible"),
    ({"contenu": None, "erreur": "HTTP 503"}, "un Markdown sans réponse"),
    ({"duree_ms": -1}, "durée invalide"),
    ({"prix": Decimal("-0.01")}, "prix invalide"),
    ({"prix": Decimal("NaN")}, "prix invalide"),
    ({"prix": 0.004}, "prix invalide"),
    ({"pages_facturees": -1}, "pages facturées invalides"),
    ({"reglages": {"orientation_lignes": False, "dpi": 200}}, "réglages non normalisés"),
    ({"reglages": {"dpi": 200, "langue": None}}, "réglages non normalisés"),
    ({"reglages": {"dpi": math.inf}}, "réglages invalides"),
    ({"reglages": "dpi=200"}, "réglages invalides"),
])
def test_reponse_fautive(champs, attendu):
    c = constats_reponse(**champs)
    assert len(c) == 1 and attendu in c[0] and c[0].startswith("réponse « "), c


# --- métadonnées et document déjà enregistré --------------------------------------------------------------------

@pytest.mark.parametrize("brut, net", [(None, None), ("", None), ("  \t", None), ("\x00", None),
                                       ("Adobe\x00 PDF", "Adobe PDF"), (" iLovePDF ", " iLovePDF ")])
def test_nettoyer_metadonnee(brut, net):
    assert nettoyer_metadonnee(brut) == net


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
    lect = lecture(page(1, bloc_texte(ligne(" ", segments=[]))), page(3, bloc_texte(source="scan")), nb_pages=3)
    a = anomalies(lect)
    assert len(a) == 4, a   # ligne vide, puis segments manquants, page mal numérotée, source inconnue
