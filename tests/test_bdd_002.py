"""Migration 002 (page, bloc) : chaque contrainte de bdd/SCHEMA.md refuse ce qu'elle doit refuser.

La structure est vérifiée par test_bdd_schema.py ; ici, le comportement, sur des données fictives, dans une base
jetable `couverture_test_…`."""

import psycopg
import pytest

from test_bdd_001 import document, lecture


def page(cx, lecture_id, numero=1, largeur=595.28, hauteur=841.89, rotation=None):
    if rotation is None:
        return cx.execute("INSERT INTO page (lecture_id, numero, largeur, hauteur) VALUES (%s, %s, %s, %s)"
                          " RETURNING id", (lecture_id, numero, largeur, hauteur)).fetchone()[0]
    return cx.execute("INSERT INTO page (lecture_id, numero, largeur, hauteur, rotation) VALUES (%s, %s, %s, %s, %s)"
                      " RETURNING id", (lecture_id, numero, largeur, hauteur, rotation)).fetchone()[0]


SELON_TYPE = object()  # source par défaut : aucune pour une image, `natif` sinon (migration 007)


def du_parent(cx, table, id_, colonnes="lecture_id", cle="id"):
    """La lecture (ou la page et la lecture) du parent, que la fabrique écrit explicitement comme le code d'insertion
    (migration 013). Parent absent : 0 partout, un id qu'aucune ligne n'a, pour que la clé étrangère refuse l'ajout."""
    ligne = cx.execute(f"SELECT {colonnes} FROM {table} WHERE {cle} = %s", (id_,)).fetchone()
    return ligne if ligne else (0,) * len(colonnes.split(","))


DU_PARENT = object()  # document et numéro de page du bloc : ceux de sa lecture et de sa page (migration 014)


def avec_colonnes_014(cx) -> bool:
    """La base a-t-elle `bloc.document_id` et `bloc.numero_page` (migration 014) ? Une base migrée seulement jusqu'à
    une migration plus ancienne ne les a pas : la fabrique ne les écrit alors pas."""
    return cx.execute("SELECT count(*) FROM information_schema.columns WHERE table_schema = 'public'"
                      " AND table_name = 'bloc' AND column_name IN ('document_id', 'numero_page')").fetchone()[0] == 2


def bloc(cx, page_id, ordre=1, type_bloc="texte", zone="corps", x0=56.7, y0=102.4, x1=538.6, y1=180.0,
         outil="pymupdf", version_outil="2.2", source_texte=SELON_TYPE, reponse_outil_id=None,
         regle_aiguillage="essai", document_id=DU_PARENT, numero_page=DU_PARENT):
    """Un bloc ; la lecture, le document et le numéro de page sont écrits explicitement, comme le code d'insertion
    (migrations 013 et 014), ceux du parent sauf s'ils sont donnés."""
    if source_texte is SELON_TYPE:
        source_texte = None if type_bloc == "image" else "natif"
    (lecture_id,) = du_parent(cx, "page", page_id)
    valeurs = {"lecture_id": lecture_id, "page_id": page_id, "ordre": ordre, "type_bloc": type_bloc, "zone": zone,
               "x0": x0, "y0": y0, "x1": x1, "y1": y1, "outil": outil, "version_outil": version_outil,
               "source_texte": source_texte, "reponse_outil_id": reponse_outil_id,
               "regle_aiguillage": regle_aiguillage}
    if avec_colonnes_014(cx):
        doc, numero = du_parent(cx, "page p JOIN lecture l ON l.id = p.lecture_id", page_id,
                                "l.document_id, p.numero", "p.id")
        valeurs["document_id"] = doc if document_id is DU_PARENT else document_id
        valeurs["numero_page"] = numero if numero_page is DU_PARENT else numero_page
    return cx.execute(f"INSERT INTO bloc ({', '.join(valeurs)}) VALUES ({', '.join(['%s'] * len(valeurs))})"
                      " RETURNING id", list(valeurs.values())).fetchone()[0]


@pytest.fixture
def une_lecture(base_migree):
    return base_migree, lecture(base_migree, document(base_migree))


def compte(cx, table):
    return cx.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


# --- page -------------------------------------------------------------------------------------------------------

def test_page_valide_rotation_zero_par_defaut(une_lecture):
    cx, l = une_lecture
    p = page(cx, l)
    assert cx.execute("SELECT rotation FROM page WHERE id = %s", (p,)).fetchone()[0] == 0


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_rotations_permises(une_lecture, rotation):
    cx, l = une_lecture
    page(cx, l, rotation=rotation)


@pytest.mark.parametrize("champs", [{"numero": 0}, {"numero": -1}, {"largeur": 0}, {"hauteur": -841.89},
                                    {"rotation": 45}, {"rotation": 360}, {"rotation": -90}])
def test_page_valeurs_refusees(une_lecture, champs):
    cx, l = une_lecture
    with pytest.raises(psycopg.errors.CheckViolation), cx.transaction():
        page(cx, l, **champs)


def test_page_paysage_permise(une_lecture):
    """Une page plus large que haute (paysage) au milieu d'un document en portrait."""
    cx, l = une_lecture
    page(cx, l, numero=1)
    page(cx, l, numero=2, largeur=841.89, hauteur=595.28)


def test_page_unique_par_lecture(une_lecture):
    cx, l = une_lecture
    page(cx, l, numero=3)
    with pytest.raises(psycopg.errors.UniqueViolation), cx.transaction():
        page(cx, l, numero=3)


def test_meme_page_dans_deux_lectures(une_lecture):
    """La page appartient à la lecture : deux lectures d'un document ont chacune leur page 1."""
    cx, l = une_lecture
    d = cx.execute("SELECT document_id FROM lecture WHERE id = %s", (l,)).fetchone()[0]
    page(cx, l, numero=1)
    page(cx, lecture(cx, d, outil="marker", version="1.0"), numero=1)


def test_page_sans_lecture(base_migree):
    with pytest.raises(psycopg.errors.ForeignKeyViolation), base_migree.transaction():
        page(base_migree, 12345)


# --- bloc -------------------------------------------------------------------------------------------------------

@pytest.fixture
def une_page(une_lecture):
    cx, l = une_lecture
    return cx, page(cx, l)


@pytest.mark.parametrize("type_bloc", ["texte", "image", "tableau"])
@pytest.mark.parametrize("zone", ["en_tete", "corps", "pied"])
def test_bloc_types_et_zones_permis(une_page, type_bloc, zone):
    cx, p = une_page
    bloc(cx, p, type_bloc=type_bloc, zone=zone)


@pytest.mark.parametrize("champs", [
    {"type_bloc": "titre"}, {"type_bloc": "Texte"}, {"zone": "marge"}, {"zone": "en-tete"},
    {"ordre": 0}, {"x0": -0.1}, {"y0": -1}, {"x0": 600, "x1": 500}, {"y0": 200, "y1": 100},
])
def test_bloc_valeurs_refusees(une_page, champs):
    cx, p = une_page
    with pytest.raises(psycopg.errors.CheckViolation), cx.transaction():
        bloc(cx, p, **champs)


def test_bloc_rectangle_plat_permis(une_page):
    """`x0 <= x1` : un trait (largeur nulle) est permis, comme un filet vertical."""
    cx, p = une_page
    bloc(cx, p, type_bloc="image", x0=300, x1=300)


def test_bloc_ordre_unique_par_page(une_page):
    cx, p = une_page
    bloc(cx, p, ordre=1)
    bloc(cx, p, ordre=2)
    with pytest.raises(psycopg.errors.UniqueViolation), cx.transaction():
        bloc(cx, p, ordre=2)


def test_bloc_sans_page(base_migree):
    with pytest.raises(psycopg.errors.ForeignKeyViolation), base_migree.transaction():
        bloc(base_migree, 12345)


# --- suppressions -----------------------------------------------------------------------------------------------

def test_supprimer_une_lecture_efface_pages_et_blocs(une_lecture):
    cx, l = une_lecture
    for n in (1, 2):
        p = page(cx, l, numero=n)
        bloc(cx, p, ordre=1)
        bloc(cx, p, ordre=2)
    assert (compte(cx, "page"), compte(cx, "bloc")) == (2, 4)
    cx.execute("DELETE FROM lecture WHERE id = %s", (l,))
    assert (compte(cx, "page"), compte(cx, "bloc")) == (0, 0)


def test_supprimer_une_page_seule_refuse(une_lecture):
    """Migration 009 : une page ne part qu'avec toute sa lecture (SCHEMA.md, décision 31)."""
    cx, l = une_lecture
    p1 = page(cx, l, numero=1)
    bloc(cx, p1)
    with pytest.raises(psycopg.errors.RaiseException, match="seulement avec toute sa lecture"), cx.transaction():
        cx.execute("DELETE FROM page WHERE id = %s", (p1,))
    with pytest.raises(psycopg.errors.RaiseException, match="seulement avec toute sa lecture"), cx.transaction():
        cx.execute("DELETE FROM bloc")
    assert (compte(cx, "page"), compte(cx, "bloc")) == (1, 1)


def test_document_toujours_protege(une_lecture):
    """La cascade s'arrête à la lecture : un document qui a des lectures reste impossible à supprimer."""
    cx, l = une_lecture
    page(cx, l)
    d = cx.execute("SELECT document_id FROM lecture WHERE id = %s", (l,)).fetchone()[0]
    with pytest.raises(psycopg.errors.RestrictViolation), cx.transaction():
        cx.execute("DELETE FROM document WHERE id = %s", (d,))


# --- nombres finis (règle générale de SCHEMA.md) ----------------------------------------------------------------

NON_FINIS = [float("nan"), float("inf"), float("-inf")]


@pytest.mark.parametrize("valeur", NON_FINIS)
@pytest.mark.parametrize("colonne", ["largeur", "hauteur"])
def test_page_dimension_non_finie_refusee(une_lecture, colonne, valeur):
    cx, l = une_lecture
    with pytest.raises(psycopg.errors.CheckViolation), cx.transaction():
        page(cx, l, **{colonne: valeur})


@pytest.mark.parametrize("valeur", NON_FINIS)
@pytest.mark.parametrize("colonne", ["x0", "y0", "x1", "y1"])
def test_bloc_coordonnee_non_finie_refusee(une_page, colonne, valeur):
    cx, p = une_page
    with pytest.raises(psycopg.errors.CheckViolation), cx.transaction():
        bloc(cx, p, **{colonne: valeur})
