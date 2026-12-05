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

@pytest.mark.parametrize("nom", ["outil", "version_outil"])
@pytest.mark.parametrize("valeur", ["", " ", "a\x00b", None])
def test_outil_du_bloc(nom, valeur):
    b = bloc_texte()
    setattr(b, nom, valeur)
    une_anomalie(lecture(page(1, b), nb_pages=1), "page 1, bloc 1", nom)


def test_outil_et_source_obligatoires():
    """Un lecteur ne peut pas oublier de dire qui a lu le bloc ni d'où vient son texte."""
    with pytest.raises(TypeError):
        BlocLu("texte", "corps", Rectangle(0, 0, 1, 1), outil="pymupdf", version_outil="2.2")
    with pytest.raises(TypeError):
        BlocLu("texte", "corps", Rectangle(0, 0, 1, 1), source_texte="natif")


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


