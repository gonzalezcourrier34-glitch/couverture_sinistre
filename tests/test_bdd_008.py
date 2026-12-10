"""Migration 008 (reponse_outil, marque, vue mise_en_forme ; bloc.reponse_outil_id) : chaque contrainte de
bdd/SCHEMA.md refuse ce qu'elle doit refuser, le verrou « ne jamais payer deux fois » tient, et la vue réunit
segments et marques. Données fictives, base jetable `couverture_test_…`."""

import json
from decimal import Decimal

import psycopg
import pytest

from test_bdd_001 import document, lecture
from test_bdd_002 import bloc, page
from test_bdd_003 import ligne, segment

IMAGE = "b" * 64
CONTENU = '{"parsing_res_list": [{"block_label": "text", "block_content": "Article 4"}]}'


def reponse(cx, document_id, numero_page=1, outil="paddleocr-vl", version_outil="3.7.0",
            reglages='{"dpi": 200, "orientation_lignes": false}', materiel="gpu", empreinte_image=IMAGE,
            contenu=CONTENU, markdown="## Article 4", erreur=None, doublon_de=None, duree_ms=46000,
            prix=Decimal("0"), pages_facturees=None, empreinte="SELON_CONTENU"):
    """Une réponse réussie de PaddleOCR-VL pour la page 1 ; `empreinte` suit le contenu sauf si elle est donnée."""
    if empreinte == "SELON_CONTENU":
        empreinte = None if contenu is None else "c" * 64
    return cx.execute(
        "INSERT INTO reponse_outil (document_id, numero_page, outil, version_outil, reglages, materiel,"
        " empreinte_image, contenu, markdown, erreur, doublon_de, duree_ms, prix, pages_facturees, empreinte)"
        " VALUES (%s, %s, %s, %s, %s::jsonb, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
        (document_id, numero_page, outil, version_outil, reglages, materiel, empreinte_image, contenu, markdown,
         erreur, doublon_de, duree_ms, prix, pages_facturees, empreinte)).fetchone()[0]


def echec(cx, document_id, **champs):
    return reponse(cx, document_id, **{"contenu": None, "markdown": None, "erreur": "délai dépassé (120 s)",
                                       **champs})


def marque(cx, ligne_id, debut=0, fin=9, nature="gras", niveau=None):
    return cx.execute("INSERT INTO marque (ligne_id, debut, fin, nature, niveau) VALUES (%s, %s, %s, %s, %s)"
                      " RETURNING id", (ligne_id, debut, fin, nature, niveau)).fetchone()[0]


@pytest.fixture
def un_document(base_migree):
    return base_migree, document(base_migree)


def compte(cx, table):
    return cx.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


# --- reponse_outil : valeurs -------------------------------------------------------------------------------------

def test_reponse_valide_et_valeurs_par_defaut(un_document):
    cx, d = un_document
    r = reponse(cx, d, materiel="api", prix=Decimal("0.004"), pages_facturees=1)
    recue, prix, reglages = cx.execute("SELECT recue_le, prix, reglages FROM reponse_outil WHERE id = %s",
                                       (r,)).fetchone()
    assert recue is not None and prix == Decimal("0.004")
    assert reglages == {"dpi": 200, "orientation_lignes": False}


def test_page_blanche_est_une_reussite(un_document):
    """Une page blanche reconnue : un contenu (un JSON sans bloc), un Markdown vide."""
    cx, d = un_document
    reponse(cx, d, contenu='{"parsing_res_list": []}', markdown="")
    assert compte(cx, "reponse_outil") == 1


def test_echec_garde_avec_son_prix(un_document):
    cx, d = un_document
    r = echec(cx, d, materiel="api", prix=Decimal("0.004"), pages_facturees=1)
    assert cx.execute("SELECT erreur, prix FROM reponse_outil WHERE id = %s", (r,)).fetchone() == (
        "délai dépassé (120 s)", Decimal("0.004"))


@pytest.mark.parametrize("champs", [
    {"numero_page": 0},
    {"outil": " "}, {"version_outil": ""},
    {"reglages": "[200]"}, {"reglages": '"dpi=200"'},                               # pas un objet
    {"reglages": '{"dpi": 200, "langue": null}'}, {"reglages": '{"o": {"a": null}}'},  # null, même à l'intérieur
    {"materiel": "tpu"}, {"materiel": "GPU"},
    {"empreinte_image": "B" * 64}, {"empreinte_image": "b" * 63 + "g"},
    {"contenu": " "}, {"erreur": "\t", "contenu": None, "markdown": None},
    {"erreur": "délai dépassé"},                                                   # réponse et erreur
    {"contenu": None, "markdown": None},                                           # ni l'une ni l'autre
    {"contenu": None, "markdown": "## x", "erreur": "délai dépassé"},             # Markdown sans réponse
    {"empreinte": None},                                                           # contenu sans empreinte
    {"contenu": None, "markdown": None, "erreur": "x", "empreinte": "c" * 64},     # empreinte sans contenu
    {"empreinte": "C" * 64},
    {"duree_ms": -1}, {"prix": Decimal("-0.001")}, {"prix": Decimal("Infinity")}, {"prix": Decimal("NaN")},
    {"pages_facturees": -1},
])
def test_reponse_valeurs_refusees(un_document, champs):
    cx, d = un_document
    with pytest.raises(psycopg.errors.CheckViolation), cx.transaction():
        reponse(cx, d, **champs)


@pytest.mark.parametrize("colonne", ["numero_page", "outil", "version_outil", "reglages", "materiel",
                                     "empreinte_image", "duree_ms", "prix"])
def test_reponse_obligatoires(un_document, colonne):
    cx, d = un_document
    with pytest.raises(psycopg.errors.NotNullViolation), cx.transaction():
        reponse(cx, d, **{colonne: None})


def test_reglages_sans_valeur_par_defaut(un_document):
    """Un appel écrit sans ses réglages est refusé, pas pris pour un appel « sans réglage »."""
    cx, d = un_document
    with pytest.raises(psycopg.errors.NotNullViolation), cx.transaction():
        cx.execute("INSERT INTO reponse_outil (document_id, numero_page, outil, version_outil, materiel,"
                   " empreinte_image, erreur, duree_ms, prix) VALUES (%s, 1, 'o', '1', 'cpu', %s, 'x', 0, 0)",
                   (d, IMAGE))


def test_reponse_sans_document(base_migree):
    with pytest.raises(psycopg.errors.ForeignKeyViolation), base_migree.transaction():
        reponse(base_migree, 999_999)


# --- le verrou « ne jamais payer deux fois » ---------------------------------------------------------------------

def test_deux_reussites_du_meme_appel_refusees(un_document):
    cx, d = un_document
    reponse(cx, d)
    with pytest.raises(psycopg.errors.UniqueViolation), cx.transaction():
        reponse(cx, d)


def test_reglages_ecrits_autrement_meme_appel(un_document):
    """jsonb rend égaux deux réglages qui ne diffèrent que par l'écriture : le verrou n'est pas trompé."""
    cx, d = un_document
    reponse(cx, d, reglages='{"dpi": 200, "orientation_lignes": false}')
    with pytest.raises(psycopg.errors.UniqueViolation), cx.transaction():
        reponse(cx, d, reglages='{ "orientation_lignes" : false,"dpi":200.0 }')


@pytest.mark.parametrize("autre", [{"numero_page": 2}, {"outil": "pp-ocr"}, {"version_outil": "3.8.0"},
                                   {"empreinte_image": "d" * 64}, {"reglages": '{"dpi": 300}'},
                                   {"reglages": '{"dpi": "200", "orientation_lignes": false}'}])
def test_un_autre_appel_permis(un_document, autre):
    """Une autre page, un autre outil, une autre image ou d'autres réglages : un autre appel."""
    cx, d = un_document
    reponse(cx, d)
    reponse(cx, d, **autre)
    assert compte(cx, "reponse_outil") == 2


def test_meme_appel_dans_un_autre_document_permis(un_document):
    cx, d = un_document
    reponse(cx, d)
    reponse(cx, document(cx, empreinte="e" * 64))
    assert compte(cx, "reponse_outil") == 2


def test_echecs_puis_reussite_permis(un_document):
    """Toutes les tentatives restent : deux échecs du même appel, puis la réussite."""
    cx, d = un_document
    echec(cx, d)
    echec(cx, d)
    reponse(cx, d)
    assert compte(cx, "reponse_outil") == 3


def test_echec_apres_reussite_permis(un_document):
    cx, d = un_document
    reponse(cx, d)
    echec(cx, d)
    assert compte(cx, "reponse_outil") == 2


# --- doublons ----------------------------------------------------------------------------------------------------

def test_doublon_garde_avec_son_contenu_et_son_prix(un_document):
    cx, d = un_document
    retenue = reponse(cx, d, materiel="api", prix=Decimal("0.004"))
    doublon = reponse(cx, d, materiel="api", prix=Decimal("0.004"), contenu=CONTENU + " ", doublon_de=retenue)
    assert cx.execute("SELECT sum(prix) FROM reponse_outil").fetchone()[0] == Decimal("0.008")
    assert cx.execute("SELECT doublon_de, contenu IS NOT NULL FROM reponse_outil WHERE id = %s",
                      (doublon,)).fetchone() == (retenue, True)


def test_doublon_sans_contenu_refuse(un_document):
    cx, d = un_document
    retenue = reponse(cx, d)
    with pytest.raises(psycopg.errors.CheckViolation), cx.transaction():
        echec(cx, d, doublon_de=retenue)


def test_doublon_de_lui_meme_refuse(un_document):
    cx, d = un_document
    prochain = cx.execute("SELECT nextval(pg_get_serial_sequence('reponse_outil', 'id'))").fetchone()[0] + 1
    with pytest.raises(psycopg.errors.CheckViolation), cx.transaction():
        reponse(cx, d, doublon_de=prochain)


def test_doublon_d_une_reponse_inexistante(un_document):
    cx, d = un_document
    with pytest.raises(psycopg.errors.ForeignKeyViolation), cx.transaction():
        reponse(cx, d, doublon_de=999_999)


def test_reponse_retenue_protegee_par_ses_doublons(un_document):
    cx, d = un_document
    retenue = reponse(cx, d)
    reponse(cx, d, doublon_de=retenue)
    # Depuis la migration 010 (décision 38), toute suppression d'une réponse est refusée, avant même la clé étrangère.
    with pytest.raises(psycopg.errors.RaiseException, match="suppression refusée sur « reponse_outil » : ne change plus"), cx.transaction():
        cx.execute("DELETE FROM reponse_outil WHERE id = %s", (retenue,))


# --- rattachement au document et aux blocs -----------------------------------------------------------------------

@pytest.fixture
def une_page_et_sa_reponse(un_document):
    cx, d = un_document
    return cx, d, page(cx, lecture(cx, d)), reponse(cx, d)


def reconnu(cx, p, r, **champs):
    return bloc(cx, p, outil="paddleocr-vl", version_outil="3.7.0", source_texte="reconnu", reponse_outil_id=r,
                **champs)


def test_bloc_reconnu_avec_sa_reponse(une_page_et_sa_reponse):
    cx, _, p, r = une_page_et_sa_reponse
    b = reconnu(cx, p, r)
    assert cx.execute("SELECT reponse_outil_id FROM bloc WHERE id = %s", (b,)).fetchone()[0] == r


@pytest.mark.parametrize("source, avec_reponse", [("reconnu", False), ("natif", True), ("invisible", True)])
def test_seul_un_bloc_reconnu_a_une_reponse(une_page_et_sa_reponse, source, avec_reponse):
    cx, _, p, r = une_page_et_sa_reponse
    with pytest.raises(psycopg.errors.CheckViolation), cx.transaction():
        bloc(cx, p, source_texte=source, reponse_outil_id=r if avec_reponse else None)


def test_image_sans_reponse(une_page_et_sa_reponse):
    cx, _, p, r = une_page_et_sa_reponse
    with pytest.raises(psycopg.errors.CheckViolation), cx.transaction():
        bloc(cx, p, type_bloc="image", reponse_outil_id=r)


def test_bloc_d_une_reponse_inexistante(une_page_et_sa_reponse):
    cx, _, p, _ = une_page_et_sa_reponse
    with pytest.raises(psycopg.errors.ForeignKeyViolation), cx.transaction():
        reconnu(cx, p, 999_999)


def test_supprimer_une_lecture_garde_ses_reponses(une_page_et_sa_reponse):
    """Les blocs partent avec la lecture ; les réponses, rattachées au document, restent."""
    cx, _, p, _ = une_page_et_sa_reponse
    reconnu(cx, p, cx.execute("SELECT id FROM reponse_outil").fetchone()[0])
    cx.execute("DELETE FROM lecture")
    assert (compte(cx, "bloc"), compte(cx, "reponse_outil")) == (0, 1)


def test_reponse_dont_un_bloc_est_tire_protegee(une_page_et_sa_reponse):
    cx, _, p, r = une_page_et_sa_reponse
    reconnu(cx, p, r)
    # Depuis la migration 010 (décision 38), toute suppression d'une réponse est refusée, avant même la clé étrangère.
    with pytest.raises(psycopg.errors.RaiseException, match="suppression refusée sur « reponse_outil » : ne change plus"), cx.transaction():
        cx.execute("DELETE FROM reponse_outil WHERE id = %s", (r,))


def test_document_protege_par_ses_reponses(un_document):
    cx, d = un_document
    reponse(cx, d)
    with pytest.raises(psycopg.errors.RestrictViolation), cx.transaction():   # ON DELETE RESTRICT
        cx.execute("DELETE FROM document WHERE id = %s", (d,))


# --- marque ------------------------------------------------------------------------------------------------------

@pytest.fixture
def une_ligne_reconnue(une_page_et_sa_reponse):
    cx, _, p, r = une_page_et_sa_reponse
    return cx, ligne(cx, reconnu(cx, p, r))


@pytest.mark.parametrize("nature, niveau", [("gras", None), ("italique", None), ("liste", None), ("titre", 1),
                                            ("titre", 6)])
def test_marques_permises(une_ligne_reconnue, nature, niveau):
    cx, li = une_ligne_reconnue
    marque(cx, li, nature=nature, niveau=niveau)
    assert compte(cx, "marque") == 1


def test_natures_differentes_peuvent_se_chevaucher(une_ligne_reconnue):
    cx, li = une_ligne_reconnue
    marque(cx, li, 0, 20, "titre", 2)
    marque(cx, li, 0, 9, "gras")
    marque(cx, li, 0, 9, "italique")
    assert compte(cx, "marque") == 3


@pytest.mark.parametrize("champs", [
    {"debut": -1}, {"debut": 5, "fin": 5}, {"debut": 5, "fin": 4},
    {"nature": "souligne"}, {"nature": "Gras"},
    {"nature": "titre", "niveau": None}, {"nature": "titre", "niveau": 0}, {"nature": "titre", "niveau": 7},
    {"nature": "gras", "niveau": 1},
])
def test_marque_valeurs_refusees(une_ligne_reconnue, champs):
    cx, li = une_ligne_reconnue
    with pytest.raises(psycopg.errors.CheckViolation), cx.transaction():
        marque(cx, li, **champs)


def test_marque_unique_par_ligne_nature_debut(une_ligne_reconnue):
    cx, li = une_ligne_reconnue
    marque(cx, li, 0, 9, "gras")
    with pytest.raises(psycopg.errors.UniqueViolation), cx.transaction():
        marque(cx, li, 0, 4, "gras")


def test_marques_effacees_avec_leur_lecture_seulement(une_ligne_reconnue):
    """Migration 009 : une marque ne part qu'avec toute sa lecture ; la réponse d'outil, payée, reste."""
    cx, li = une_ligne_reconnue
    marque(cx, li)
    with pytest.raises(psycopg.errors.RaiseException, match="seulement avec toute sa lecture"), cx.transaction():
        cx.execute("DELETE FROM marque")
    cx.execute("DELETE FROM lecture")
    assert (compte(cx, "marque"), compte(cx, "reponse_outil")) == (0, 1)


# --- vue mise_en_forme -------------------------------------------------------------------------------------------

def test_mise_en_forme_reunit_segments_et_marques(une_page_et_sa_reponse):
    """Un segment dit toujours gras et italique (true ou false) ; une marque ne dit que ce qu'elle marque (NULL :
    pas d'indication)."""
    cx, _, p, r = une_page_et_sa_reponse
    natif = ligne(cx, bloc(cx, p, ordre=1))
    segment(cx, natif, 0, 9, gras=True, italique=False)
    lu = ligne(cx, reconnu(cx, p, r, ordre=2))
    marque(cx, lu, 0, 20, "titre", 2)
    marque(cx, lu, 0, 9, "gras")
    marque(cx, lu, 10, 20, "liste")
    lignes = cx.execute("SELECT ligne_id, debut, fin, source_texte, gras, italique, titre_niveau, liste"
                        " FROM mise_en_forme ORDER BY source_texte, debut, fin").fetchall()
    assert lignes == [
        (natif, 0, 9, "natif", True, False, None, None),
        (lu, 0, 9, "reconnu", True, None, None, None),
        (lu, 0, 20, "reconnu", None, None, 2, None),
        (lu, 10, 20, "reconnu", None, None, None, True),
    ]


def test_mise_en_forme_vide_sans_rien(base_migree):
    assert base_migree.execute("SELECT count(*) FROM mise_en_forme").fetchone()[0] == 0


def test_reglages_relus_tels_quels(un_document):
    """Les réglages relus sont l'objet écrit, clés rangées par jsonb : ce que le code a normalisé reste lisible."""
    cx, d = un_document
    r = reponse(cx, d, reglages=json.dumps({"lang": "fr", "dpi": 200, "options": {"b": True, "a": [1, 2]}}))
    assert cx.execute("SELECT reglages FROM reponse_outil WHERE id = %s", (r,)).fetchone()[0] == {
        "dpi": 200, "lang": "fr", "options": {"a": [1, 2], "b": True}}
