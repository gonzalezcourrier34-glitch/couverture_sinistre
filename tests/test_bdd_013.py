"""Migration 013 : tout lien d'une lecture vise un élément de la même lecture (erreur connue n° 12 ; bdd/SCHEMA.md).

Critères écrits avant le code (validés par Stéphane le 16 déc. 2026, option A : `lecture_id` ajouté à `bloc`, `ligne`,
`cellule`, `renvoi` et `rattachement`, et `page_id` à `ligne`, écrits explicitement par le code d'insertion, tenus par
une clé composée vers le parent) :
- L1 à L5 : `section.page_id`, `section.ligne_titre_id`, `entree_sommaire.ligne_id`, `entree_sommaire.section_id`,
  `renvoi.section_cible_id` vers un élément d'une **autre** lecture : refusé par une clé étrangère, et l'erreur nomme
  la contrainte (`<table>_<colonne>_meme_lecture` ; `section_ligne_titre_id_meme_page` pour L2, voir L14) ; vers un
  élément de sa lecture : accepté ; lien facultatif vide : accepté ;
- a, c, d (même règle, hors de l'erreur n° 12) : `section.parent_id`, les sept cibles de `controle_document`,
  `rattachement.section_id` (même lecture que l'élément rattaché) ;
- L6 : un élément visé qui n'existe pas encore à l'ajout, mais existe en fin de transaction, est accepté s'il est de la
  même lecture (liens vérifiés en fin de transaction : `entree_sommaire.section_id`, `renvoi.section_cible_id`,
  `rattachement.section_id`) ;
- L7 : la suppression d'une lecture entière marche toujours, et ne touche pas aux autres lectures ;
- L8 : un ajout hors de la transaction de sa lecture reste refusé (migration 010, inchangée) ;
- L9 : la 013 appliquée à une base qui a déjà des lectures justes les complète (le `lecture_id` de chaque enfant est
  celui de son parent, le `page_id` d'une ligne celui de son bloc) ; à une base dont une ligne vise une autre lecture,
  ou dont une section a la ligne de son titre sur une autre page, elle s'arrête en nommant le lien, sans rien changer ;
- L10 : `SCHEMA.md` décrit la base après 013 (`tests/test_bdd_schema.py`) et `pg --comparer` répond « Conforme » ;
- L11 : le `lecture_id` d'un bloc, d'une ligne, d'une cellule, d'un renvoi ou d'un rattachement est toujours celui de
  son parent, et le `page_id` d'une ligne celui de son bloc : une autre valeur est refusée, une valeur absente aussi ;
- L12 : une **modification** qui ferait viser une autre lecture est refusée, même sans le gel de la 009 (déclencheur
  `<table>_figee` désactivé le temps du test) ;
- L13 : après la 013, le gel de la 009 est actif de nouveau (chaque déclencheur `<table>_figee` est activé, une
  modification d'une lecture est refusée avec le message de la 009), y compris après le remplissage d'une base qui
  avait des lectures ; la 013 ne contient aucune commande de transaction (`BEGIN`, `COMMIT`, `ROLLBACK`, `SAVEPOINT`…) :
  le remplissage, la remise du gel et le reste tiennent dans la seule transaction où l'outil de migration l'applique ;
- L14 (point b) : la ligne du titre d'une section est sur la page de la section (`section_ligne_titre_id_meme_page`),
  à l'ajout comme à la modification ; une ligne d'une autre page de la même lecture est refusée ;
- L15 : aucune clé de la 013 ne peut être contournée par une colonne vide. Les 20 clés `…_meme_lecture` et
  `…_meme_page` existent ; dans chacune, toute colonne autre que le lien lui-même est obligatoire (un lien vide ne
  vise rien) ; le `lecture_id` d'un rattachement est toujours tenu, parce qu'un rattachement a exactement un élément
  (`rattachement_un_element`). Exemple : une section qui vise le titre d'une autre lecture sans donner de page est
  refusée (`section.page_id` est obligatoire depuis la 004).

Données fictives, base jetable `couverture_test_…`, serveur de test."""

import re
import secrets

import psycopg
import pytest

from couverture import migrations as mg
from couverture import pg
from test_bdd_001 import document, lecture
from test_bdd_002 import avec_colonnes_014, du_parent, page
from test_bdd_004 import entree, section
from test_bdd_009 import signal
from test_bdd_010 import close
from test_bdd_012 import _appliquees, _migrer
from test_bdd_schema import MIGRATIONS

# Les fabriques écrivent `lecture_id` dans bloc, ligne, cellule, renvoi et rattachement, et `page_id` dans ligne
# (option A). La copie de témoin, lancée sur une base migrée jusqu'à 012, met False : ces colonnes n'y existent pas.
AVEC_LECTURE = True

CLE = psycopg.errors.ForeignKeyViolation


# --- fabriques ------------------------------------------------------------------------------------------------------

def inserer(cx, table, valeurs, lecture_id=None, page_id=None):
    """Insère une ligne et rend son id ; `lecture_id` et `page_id` (colonnes de la 013) sont écrits s'ils sont donnés
    (et si AVEC_LECTURE)."""
    valeurs = dict(valeurs)
    if AVEC_LECTURE:
        valeurs.update({k: v for k, v in (("lecture_id", lecture_id), ("page_id", page_id)) if v is not None})
    colonnes = ", ".join(valeurs)
    marques = ", ".join(["%s"] * len(valeurs))
    return cx.execute(f"INSERT INTO {table} ({colonnes}) VALUES ({marques}) RETURNING id",
                      list(valeurs.values())).fetchone()[0]


def bloc_(cx, lecture_id, page_id, ordre=1, type_bloc="texte"):
    valeurs = {"page_id": page_id, "ordre": ordre, "type_bloc": type_bloc, "zone": "corps", "x0": 56.7, "y0": 102.4,
               "x1": 538.6, "y1": 180.0, "outil": "pymupdf", "version_outil": "2.2", "source_texte": "natif",
               "regle_aiguillage": "essai"}
    if lecture_id is not None and avec_colonnes_014(cx):
        # Migration 014 : le document de la lecture écrite et le numéro de la page, comme le code d'insertion. Ils
        # suivent `lecture_id` et `page_id` tels que le test les donne : un essai qui vise une autre lecture (L11)
        # n'est refusé que par la clé de la 013 qu'il essaie.
        (valeurs["document_id"],) = du_parent(cx, "lecture", lecture_id, "document_id")
        (valeurs["numero_page"],) = du_parent(cx, "page", page_id, "numero")
    return inserer(cx, "bloc", valeurs, lecture_id)


def ligne_(cx, lecture_id, bloc_id, page_id=None, rang=1, texte="dans les conditions prévues à l'article 4"):
    return inserer(cx, "ligne", {"bloc_id": bloc_id, "rang": rang, "texte": texte, "x0": 56.7, "y0": 118.2,
                                 "x1": 512.3, "y1": 129.8}, lecture_id, page_id)


def cellule_(cx, lecture_id, bloc_id, rangee=1):
    return inserer(cx, "cellule", {"bloc_id": bloc_id, "rangee": rangee, "colonne": 1, "texte": "3 000 €",
                                   "x0": 310.2, "y0": 402.0, "x1": 538.6, "y1": 430.5}, lecture_id)


def renvoi_(cx, lecture_id, ligne_id, debut=32, section_cible_id=None):
    return inserer(cx, "renvoi", {"ligne_id": ligne_id, "debut": debut, "fin": debut + 9, "cible_texte": "article 4",
                                  "type_cible": "section", "section_cible_id": section_cible_id,
                                  "origine": "numerotation"}, lecture_id)


def rattachement_(cx, lecture_id, section_id=None, **element):
    (colonne, valeur), = element.items()
    return inserer(cx, "rattachement", {colonne: valeur, "section_id": section_id, "raison": "essai",
                                        "decide_par": "test"}, lecture_id)


def section_d_id(cx, id_, lecture_id, page_id, rang=9):
    """Une section dont l'id est choisi (pour viser, avant de l'écrire, une section qui n'existe pas encore)."""
    cx.execute("INSERT INTO section (id, lecture_id, rang, titre, page_id, y, origine) OVERRIDING SYSTEM VALUE"
               " VALUES (%s, %s, %s, 'à venir', %s, 100, 'numerotation')", (id_, lecture_id, rang, page_id))


class Lect:
    """Une lecture fictive : une page, un bloc de texte avec une ligne, un tableau avec une cellule, une section, une
    entrée de sommaire et un renvoi, plus un bloc et une ligne sans rien qui les vise et un bloc vide (pour L12), et une seconde page
    avec un bloc et une ligne (pour L14)."""

    def __init__(self, cx, empreinte):
        self.cx = cx
        self.document = document(cx, empreinte=empreinte)
        self.id = lecture(cx, self.document)
        self.page = page(cx, self.id)
        self.bloc = bloc_(cx, self.id, self.page)
        self.ligne = ligne_(cx, self.id, self.bloc, self.page)
        self.tableau = bloc_(cx, self.id, self.page, ordre=2, type_bloc="tableau")
        self.cellule = cellule_(cx, self.id, self.tableau)
        self.section = section(cx, self.id, self.page)
        self.entree = entree(cx, self.id, self.ligne)
        self.renvoi = renvoi_(cx, self.id, self.ligne)
        self.bloc_seul = bloc_(cx, self.id, self.page, ordre=3)
        self.ligne_seule = ligne_(cx, self.id, self.bloc_seul, self.page)
        self.bloc_vide = bloc_(cx, self.id, self.page, ordre=4)
        self.page2 = page(cx, self.id, numero=2)
        self.bloc2 = bloc_(cx, self.id, self.page2)
        self.ligne2 = ligne_(cx, self.id, self.bloc2, self.page2)


@pytest.fixture
def ab(base_migree):
    """Deux lectures de deux documents, dans la transaction du test : A (la lecture qui écrit) et B (l'autre)."""
    return Lect(base_migree, "a" * 64), Lect(base_migree, "b" * 64)


def maintenant(cx):
    """Vérifie tout de suite les clés vérifiées en fin de transaction."""
    cx.execute("SET CONSTRAINTS ALL IMMEDIATE")


def refuse(cx, contrainte, faire, table=None, ligne_id=None):
    """`faire()` doit être refusé (23503) par la clé `contrainte` (y compris une clé vérifiée en fin de transaction),
    ou par l'une des clés d'un tuple : quand un essai viole plusieurs clés à la fois, PostgreSQL ne garantit pas
    laquelle répond la première, et un test ne dépend pas de cet ordre. Avec `table`, vérifie aussi que rien n'est
    enregistré : le nombre de lignes de la table, et la ligne `ligne_id` si elle est donnée, sont inchangés."""
    def etat():
        if table is None:
            return None
        lignes = cx.execute(f"SELECT count(*) FROM {table}").fetchone()
        if ligne_id is None:
            return lignes
        return lignes, cx.execute(f"SELECT x::text FROM {table} x WHERE id = %s", (ligne_id,)).fetchone()

    avant = etat()
    with pytest.raises(CLE) as e, cx.transaction():
        faire()
        maintenant(cx)
    attendues = contrainte if isinstance(contrainte, tuple) else (contrainte,)
    assert e.value.diag.constraint_name in attendues
    assert etat() == avant


def accepte(cx, faire):
    with cx.transaction():
        faire()
        maintenant(cx)


# --- L1 à L5, a, c, d : un lien vers une autre lecture est refusé, vers sa lecture accepté ----------------------------

# nom : (contrainte, ajout qui vise l'autre lecture, ajout qui vise sa lecture) ; `a` écrit, `o` est l'autre lecture.
LIENS = {
    "L1 section.page_id": (
        "section_page_id_meme_lecture",
        lambda a, o: section(a.cx, a.id, o.page, rang=2),
        lambda a, o: section(a.cx, a.id, a.page, rang=2)),
    "L2 section.ligne_titre_id": (
        "section_ligne_titre_id_meme_page",
        lambda a, o: section(a.cx, a.id, a.page, rang=2, ligne_titre_id=o.ligne),
        lambda a, o: section(a.cx, a.id, a.page, rang=2, ligne_titre_id=a.ligne)),
    "L3 entree_sommaire.ligne_id": (
        "entree_sommaire_ligne_id_meme_lecture",
        lambda a, o: entree(a.cx, a.id, o.ligne, rang=2),
        lambda a, o: entree(a.cx, a.id, a.ligne, rang=2)),
    "L4 entree_sommaire.section_id": (
        "entree_sommaire_section_id_meme_lecture",
        lambda a, o: entree(a.cx, a.id, a.ligne, rang=2, section_id=o.section),
        lambda a, o: entree(a.cx, a.id, a.ligne, rang=2, section_id=a.section)),
    "L5 renvoi.section_cible_id": (
        "renvoi_section_cible_id_meme_lecture",
        lambda a, o: renvoi_(a.cx, a.id, a.ligne, debut=50, section_cible_id=o.section),
        lambda a, o: renvoi_(a.cx, a.id, a.ligne, debut=50, section_cible_id=a.section)),
    "a section.parent_id": (
        "section_parent_id_meme_lecture",
        lambda a, o: section(a.cx, a.id, a.page, rang=1, parent_id=o.section),
        lambda a, o: section(a.cx, a.id, a.page, rang=1, parent_id=a.section)),
    **{f"c controle_document.{colonne}": (
        f"controle_document_{colonne}_meme_lecture",
        lambda a, o, colonne=colonne, attribut=attribut: signal(a.cx, a.id, **{colonne: getattr(o, attribut)}),
        lambda a, o, colonne=colonne, attribut=attribut: signal(a.cx, a.id, **{colonne: getattr(a, attribut)}))
       for colonne, attribut in (("page_id", "page"), ("bloc_id", "bloc"), ("ligne_id", "ligne"),
                                 ("cellule_id", "cellule"), ("section_id", "section"),
                                 ("entree_sommaire_id", "entree"), ("renvoi_id", "renvoi"))},
    "d rattachement.section_id (entrée)": (
        "rattachement_section_id_meme_lecture",
        lambda a, o: rattachement_(a.cx, a.id, section_id=o.section, entree_sommaire_id=a.entree),
        lambda a, o: rattachement_(a.cx, a.id, section_id=a.section, entree_sommaire_id=a.entree)),
    "d rattachement.section_id (renvoi)": (
        "rattachement_section_id_meme_lecture",
        lambda a, o: rattachement_(a.cx, a.id, section_id=o.section, renvoi_id=a.renvoi),
        lambda a, o: rattachement_(a.cx, a.id, section_id=a.section, renvoi_id=a.renvoi)),
}


@pytest.mark.parametrize("nom", LIENS)
def test_lien_vers_une_autre_lecture_refuse(ab, nom):
    a, o = ab
    contrainte, croise, _ = LIENS[nom]
    refuse(a.cx, contrainte, lambda: croise(a, o))


@pytest.mark.parametrize("nom", LIENS)
def test_lien_vers_sa_lecture_accepte(ab, nom):
    a, o = ab
    accepte(a.cx, lambda: LIENS[nom][2](a, o))


def test_liens_facultatifs_vides_acceptes(ab):
    a, _ = ab
    accepte(a.cx, lambda: (section(a.cx, a.id, a.page, rang=2, ligne_titre_id=None, parent_id=None),
                           entree(a.cx, a.id, a.ligne, rang=2, section_id=None),
                           renvoi_(a.cx, a.id, a.ligne, debut=50, section_cible_id=None),
                           rattachement_(a.cx, a.id, section_id=None, entree_sommaire_id=a.entree)))


# --- L6 : une section visée avant d'être écrite, dans la même transaction ---------------------------------------------

DIFFERES = {
    "entree_sommaire.section_id": ("entree_sommaire_section_id_meme_lecture",
                                   lambda a, futur: entree(a.cx, a.id, a.ligne, rang=2, section_id=futur)),
    "renvoi.section_cible_id": ("renvoi_section_cible_id_meme_lecture",
                                lambda a, futur: renvoi_(a.cx, a.id, a.ligne, debut=50, section_cible_id=futur)),
    "rattachement.section_id": ("rattachement_section_id_meme_lecture",
                                lambda a, futur: rattachement_(a.cx, a.id, section_id=futur,
                                                               entree_sommaire_id=a.entree)),
}


@pytest.mark.parametrize("nom", DIFFERES)
def test_l6_section_ecrite_apres_dans_sa_lecture_acceptee(ab, nom):
    a, _ = ab
    futur = 10**12 + secrets.randbelow(10**6)
    accepte(a.cx, lambda: (DIFFERES[nom][1](a, futur), section_d_id(a.cx, futur, a.id, a.page)))


@pytest.mark.parametrize("nom", DIFFERES)
def test_l6_section_ecrite_apres_dans_une_autre_lecture_refusee(ab, nom):
    a, o = ab
    futur = 10**12 + secrets.randbelow(10**6)
    refuse(a.cx, DIFFERES[nom][0], lambda: (DIFFERES[nom][1](a, futur), section_d_id(a.cx, futur, o.id, o.page)))


# --- L7 : supprimer une lecture entière -----------------------------------------------------------------------------

def test_l7_supprimer_une_lecture_entiere(ab):
    a, o = ab
    cx = a.cx
    sous = section(cx, a.id, a.page, rang=1, parent_id=a.section, ligne_titre_id=a.ligne)
    entree(cx, a.id, a.ligne, rang=2, section_id=sous)
    renvoi_(cx, a.id, a.ligne, debut=50, section_cible_id=a.section)
    rattachement_(cx, a.id, section_id=sous, renvoi_id=a.renvoi)
    for colonne, valeur in (("page_id", a.page), ("bloc_id", a.bloc), ("ligne_id", a.ligne),
                            ("cellule_id", a.cellule), ("section_id", a.section), ("entree_sommaire_id", a.entree),
                            ("renvoi_id", a.renvoi)):
        signal(cx, a.id, **{colonne: valeur})
    with cx.transaction():
        cx.execute("DELETE FROM lecture WHERE id = %s", (a.id,))
        maintenant(cx)
    for table in ("page", "section", "entree_sommaire", "controle_document"):
        assert cx.execute(f"SELECT count(*) FROM {table} WHERE lecture_id = %s", (a.id,)).fetchone()[0] == 0
    assert cx.execute("SELECT count(*) FROM rattachement").fetchone()[0] == 0
    for table, attribut in (("bloc", "bloc"), ("ligne", "ligne"), ("cellule", "cellule"), ("renvoi", "renvoi"),
                            ("section", "section"), ("entree_sommaire", "entree")):
        existe = f"SELECT count(*) FROM {table} WHERE id = %s"
        assert cx.execute(existe, (getattr(a, attribut),)).fetchone()[0] == 0, table      # parti avec A
        assert cx.execute(existe, (getattr(o, attribut),)).fetchone()[0] == 1, table      # B intact


# --- L8 : la migration 010 tient toujours -----------------------------------------------------------------------------

@pytest.fixture
def cx_autocommit(base_test):
    with pg.ouvrir(base_test) as c:
        mg.migrer(c, MIGRATIONS, rapporter=lambda _: None)
        c.autocommit = True
        yield c


def test_l8_ajout_hors_de_la_transaction_de_sa_lecture_refuse(cx_autocommit):
    cx = cx_autocommit
    with cx.transaction():
        a = Lect(cx, "a" * 64)
    classe, message = close("bloc")
    with pytest.raises(classe, match=message), cx.transaction():
        bloc_(cx, a.id, a.page, ordre=9)
    classe, message = close("renvoi")
    with pytest.raises(classe, match=message), cx.transaction():
        renvoi_(cx, a.id, a.ligne, debut=60)


# --- L9 : la 013 sur une base qui a déjà des lectures ---------------------------------------------------------------

def _lecture_d_avant_013(cx, empreinte):
    """Une lecture écrite avec le schéma de la 012 (sans `lecture_id` dans les enfants) ; rend ses ids."""
    e = {"lecture": lecture(cx, document(cx, empreinte=empreinte))}
    e["page"] = page(cx, e["lecture"])
    e["bloc"] = bloc_(cx, None, e["page"])
    e["ligne"] = ligne_(cx, None, e["bloc"])          # sans page_id : colonne de la 013
    e["tableau"] = bloc_(cx, None, e["page"], ordre=2, type_bloc="tableau")
    e["cellule"] = cellule_(cx, None, e["tableau"])
    e["section"] = section(cx, e["lecture"], e["page"])
    e["entree"] = entree(cx, e["lecture"], e["ligne"], section_id=e["section"])
    e["renvoi"] = renvoi_(cx, None, e["ligne"], section_cible_id=e["section"])
    e["rattachement"] = rattachement_(cx, None, section_id=e["section"], renvoi_id=e["renvoi"])
    return e


@pytest.fixture
def base_012(base_test, tmp_path):
    _migrer(base_test, 12, tmp_path)
    with pg.ouvrir(base_test) as c:
        c.autocommit = True
        yield base_test, c


def test_l9_lectures_justes_completees(base_012):
    p, cx = base_012
    with cx.transaction():
        lectures = [_lecture_d_avant_013(cx, x * 64) for x in "ab"]
    mg.migrer(cx, MIGRATIONS, rapporter=lambda _: None)
    assert 13 in _appliquees(p)
    for e in lectures:
        for table in ("bloc", "ligne", "cellule", "renvoi", "rattachement"):
            ids = [e[k] for k in {"bloc": ("bloc", "tableau"), "ligne": ("ligne",), "cellule": ("cellule",),
                                  "renvoi": ("renvoi",), "rattachement": ("rattachement",)}[table]]
            valeurs = cx.execute(f"SELECT DISTINCT lecture_id FROM {table} WHERE id = ANY(%s)", (ids,)).fetchall()
            assert valeurs == [(e["lecture"],)], table
        assert cx.execute("SELECT page_id FROM ligne WHERE id = %s", (e["ligne"],)).fetchall() == [(e["page"],)]
    _gel_actif(cx)


def test_l9_ligne_qui_vise_une_autre_lecture_arrete_la_013(base_012):
    p, cx = base_012
    with cx.transaction():
        a, o = _lecture_d_avant_013(cx, "a" * 64), _lecture_d_avant_013(cx, "b" * 64)
        section(cx, a["lecture"], o["page"], rang=2)                  # permis jusqu'à 012
    with pytest.raises(mg.ErreurMigration, match=r"section\.page_id visent une autre lecture"):
        mg.migrer(cx, MIGRATIONS, rapporter=lambda _: None)
    assert max(_appliquees(p)) == 12
    assert cx.execute("SELECT count(*) FROM information_schema.columns WHERE table_name = 'bloc'"
                      " AND column_name = 'lecture_id'").fetchone()[0] == 0


def test_l9_titre_sur_une_autre_page_arrete_la_013(base_012):
    p, cx = base_012
    with cx.transaction():
        a = _lecture_d_avant_013(cx, "a" * 64)
        autre_page = page(cx, a["lecture"], numero=2)
        section(cx, a["lecture"], autre_page, rang=2, ligne_titre_id=a["ligne"])   # titre lu page 1, section page 2
    with pytest.raises(mg.ErreurMigration, match=r"section\.ligne_titre_id ont la ligne du titre sur une autre page"):
        mg.migrer(cx, MIGRATIONS, rapporter=lambda _: None)
    assert max(_appliquees(p)) == 12


# --- L11 : le lecture_id d'un enfant est celui de son parent --------------------------------------------------------

ENFANTS = {
    # Depuis la 014, un bloc qui vise une autre lecture viole aussi `bloc_numero_de_sa_page` (sa page et sa lecture ne
    # vont pas ensemble) : l'une ou l'autre clé peut répondre, l'ordre n'est pas garanti par PostgreSQL.
    "bloc": (("bloc_page_id_meme_lecture", "bloc_numero_de_sa_page"),
             lambda a, o, lid: bloc_(a.cx, lid, a.page, ordre=9)),
    "ligne": ("ligne_bloc_id_meme_page", lambda a, o, lid: ligne_(a.cx, lid, a.bloc, a.page, rang=9)),
    "cellule": ("cellule_bloc_id_meme_lecture", lambda a, o, lid: cellule_(a.cx, lid, a.tableau, rangee=9)),
    "renvoi": ("renvoi_ligne_id_meme_lecture", lambda a, o, lid: renvoi_(a.cx, lid, a.ligne, debut=60)),
    "rattachement (entrée)": ("rattachement_entree_sommaire_id_meme_lecture",
                              lambda a, o, lid: rattachement_(a.cx, lid, entree_sommaire_id=a.entree)),
    "rattachement (renvoi)": ("rattachement_renvoi_id_meme_lecture",
                              lambda a, o, lid: rattachement_(a.cx, lid, renvoi_id=a.renvoi)),
}


@pytest.mark.parametrize("nom", ENFANTS)
def test_l11_lecture_d_un_enfant_differente_de_son_parent_refusee(ab, nom):
    a, o = ab
    contrainte, ajout = ENFANTS[nom]
    refuse(a.cx, contrainte, lambda: ajout(a, o, o.id), table=nom.split(" ")[0])


@pytest.mark.parametrize("nom", ENFANTS)
def test_l11_lecture_d_un_enfant_absente_refusee(ab, nom):
    a, o = ab
    with pytest.raises(psycopg.errors.NotNullViolation), a.cx.transaction():
        ENFANTS[nom][1](a, o, None)


# --- L12 : une modification qui viserait une autre lecture, même sans le gel de la 009 --------------------------------

MODIFICATIONS = {
    "L1 section.page_id": ("section", "section_page_id_meme_lecture",
                           lambda a, o: ("UPDATE section SET page_id = %s WHERE id = %s", (o.page, a.section))),
    "L2 section.ligne_titre_id": ("section", "section_ligne_titre_id_meme_page",
                                  lambda a, o: ("UPDATE section SET ligne_titre_id = %s WHERE id = %s",
                                                (o.ligne, a.section))),
    "L3 entree_sommaire.ligne_id": ("entree_sommaire", "entree_sommaire_ligne_id_meme_lecture",
                                    lambda a, o: ("UPDATE entree_sommaire SET ligne_id = %s WHERE id = %s",
                                                  (o.ligne, a.entree))),
    "L4 entree_sommaire.section_id": ("entree_sommaire", "entree_sommaire_section_id_meme_lecture",
                                      lambda a, o: ("UPDATE entree_sommaire SET section_id = %s WHERE id = %s",
                                                    (o.section, a.entree))),
    "L5 renvoi.section_cible_id": ("renvoi", "renvoi_section_cible_id_meme_lecture",
                                   lambda a, o: ("UPDATE renvoi SET section_cible_id = %s WHERE id = %s",
                                                 (o.section, a.renvoi))),
    "a section.parent_id": ("section", "section_parent_id_meme_lecture",
                            lambda a, o: ("UPDATE section SET parent_id = %s WHERE id = %s", (o.section, a.section))),
    "c controle_document.page_id": ("controle_document", "controle_document_page_id_meme_lecture",
                                    lambda a, o: ("UPDATE controle_document SET page_id = %s WHERE id = %s",
                                                  (o.page, signal(a.cx, a.id, page_id=a.page)))),
    "d rattachement.section_id": ("rattachement", "rattachement_section_id_meme_lecture",
                                  lambda a, o: ("UPDATE rattachement SET section_id = %s WHERE id = %s",
                                                (o.section, rattachement_(a.cx, a.id, section_id=a.section,
                                                                          entree_sommaire_id=a.entree)))),
    "L11 bloc.page_id": ("bloc", ("bloc_page_id_meme_lecture", "bloc_numero_de_sa_page"),   # voir ENFANTS
                         lambda a, o: ("UPDATE bloc SET page_id = %s, ordre = 9 WHERE id = %s",
                                       (o.page, a.bloc_vide))),
    "L11 ligne.lecture_id": ("ligne", "ligne_bloc_id_meme_page",
                             lambda a, o: ("UPDATE ligne SET lecture_id = %s WHERE id = %s", (o.id, a.ligne_seule))),
    "L11 cellule.lecture_id": ("cellule", "cellule_bloc_id_meme_lecture",
                               lambda a, o: ("UPDATE cellule SET lecture_id = %s WHERE id = %s", (o.id, a.cellule))),
    "L11 renvoi.lecture_id": ("renvoi", "renvoi_ligne_id_meme_lecture",
                              lambda a, o: ("UPDATE renvoi SET lecture_id = %s WHERE id = %s", (o.id, a.renvoi))),
}


@pytest.mark.parametrize("nom", MODIFICATIONS)
def test_l12_modification_vers_une_autre_lecture_refusee_sans_le_gel(ab, nom):
    a, o = ab
    table, contrainte, modification = MODIFICATIONS[nom]
    sql, params = modification(a, o)

    def faire():
        maintenant(a.cx)   # ALTER TABLE refuse tant que des vérifications de fin de transaction attendent
        a.cx.execute(f"ALTER TABLE {table} DISABLE TRIGGER {table}_figee")   # le gel de la 009, retiré pour ce test
        a.cx.execute(sql, params)

    refuse(a.cx, contrainte, faire, table=table, ligne_id=params[-1])


# --- L13 : le gel de la 009 est remis, dans la même transaction --------------------------------------------------------

def _gel_actif(cx):
    """Chaque déclencheur dont le nom finit par `_figee` est activé (liste tirée de la base, pas écrite ici : un gel
    ajouté plus tard est compté), dont ceux que la 013 lève ; une modification d'une lecture est refusée."""
    etats = dict(cx.execute(r"SELECT tgname, tgenabled FROM pg_trigger WHERE NOT tgisinternal"
                            r" AND tgname LIKE '%\_figee'").fetchall())
    (m,) = [m for m in mg.lister(MIGRATIONS) if m.numero == 13]
    leves = set(re.findall(r"DISABLE TRIGGER (\w+)", m.texte))
    assert leves and leves <= etats.keys()
    assert {n: e for n, e in etats.items() if e != "O"} == {}
    for table, colonne in (("bloc", "ordre"), ("ligne", "rang"), ("renvoi", "fin"), ("rattachement", "raison")):
        with pytest.raises(psycopg.errors.RaiseException, match="ne change plus"), cx.transaction():
            cx.execute(f"UPDATE {table} SET {colonne} = {colonne}")


def test_l13_gel_actif_apres_la_013(base_migree):
    cx = base_migree
    a = Lect(cx, "a" * 64)
    rattachement_(cx, a.id, section_id=a.section, entree_sommaire_id=a.entree)
    _gel_actif(cx)


def test_l13_la_013_sans_commande_de_transaction():
    (m,) = [m for m in mg.lister(MIGRATIONS) if m.numero == 13]
    sans_commentaires = "\n".join(ligne.split("--")[0] for ligne in m.texte.splitlines())
    sans_commentaires = re.sub(r"\$\$.*?\$\$", "", sans_commentaires, flags=re.DOTALL)   # corps de DO : BEGIN … END
    assert not re.search(r"(?i)\b(BEGIN|COMMIT|ROLLBACK|SAVEPOINT|RELEASE|END\s*;|START\s+TRANSACTION)\b",
                         sans_commentaires)


# --- L14 : la ligne du titre d'une section est sur la page de la section (point b) -------------------------------------

def test_l14_titre_sur_une_autre_page_refuse(ab):
    a, _ = ab
    refuse(a.cx, "section_ligne_titre_id_meme_page",
           lambda: section(a.cx, a.id, a.page, rang=2, ligne_titre_id=a.ligne2))


def test_l14_titre_sur_sa_page_accepte(ab):
    a, _ = ab
    accepte(a.cx, lambda: section(a.cx, a.id, a.page2, rang=2, ligne_titre_id=a.ligne2))


def test_l14_page_d_une_ligne_differente_de_celle_de_son_bloc_refusee(ab):
    a, _ = ab
    refuse(a.cx, "ligne_bloc_id_meme_page", lambda: ligne_(a.cx, a.id, a.bloc, a.page2, rang=9))


def test_l14_page_d_une_ligne_absente_refusee(ab):
    a, _ = ab
    with pytest.raises(psycopg.errors.NotNullViolation), a.cx.transaction():
        ligne_(a.cx, a.id, a.bloc, None, rang=9)


@pytest.mark.parametrize("table, sql, contrainte", [
    ("section", "UPDATE section SET ligne_titre_id = %(ligne2)s WHERE id = %(section)s",
     "section_ligne_titre_id_meme_page"),
    ("ligne", "UPDATE ligne SET page_id = %(page2)s WHERE id = %(ligne_seule)s", "ligne_bloc_id_meme_page"),
], ids=["section.ligne_titre_id", "ligne.page_id"])
def test_l14_modification_vers_une_autre_page_refusee_sans_le_gel(ab, table, sql, contrainte):
    a, _ = ab

    def faire():
        maintenant(a.cx)
        a.cx.execute(f"ALTER TABLE {table} DISABLE TRIGGER {table}_figee")
        a.cx.execute(sql, {"ligne2": a.ligne2, "section": a.section, "page2": a.page2, "ligne_seule": a.ligne_seule})

    refuse(a.cx, contrainte, faire)


# --- L15 : aucune clé de la 013 ne se contourne par une colonne vide ---------------------------------------------------

CLES_013 = {
    "bloc_page_id_meme_lecture", "ligne_bloc_id_meme_page", "cellule_bloc_id_meme_lecture",
    "renvoi_ligne_id_meme_lecture", "renvoi_section_cible_id_meme_lecture", "section_page_id_meme_lecture",
    "section_ligne_titre_id_meme_page", "section_parent_id_meme_lecture", "entree_sommaire_ligne_id_meme_lecture",
    "entree_sommaire_section_id_meme_lecture", "rattachement_entree_sommaire_id_meme_lecture",
    "rattachement_renvoi_id_meme_lecture", "rattachement_section_id_meme_lecture",
    *(f"controle_document_{c}_meme_lecture" for c in ("page_id", "bloc_id", "ligne_id", "cellule_id", "section_id",
                                                      "entree_sommaire_id", "renvoi_id")),
}


def test_l15_aucune_cle_contournable_par_une_colonne_vide(base_migree):
    cx = base_migree
    cles = cx.execute(
        """SELECT c.conname,
                  array(SELECT a.attnotnull FROM unnest(c.conkey) WITH ORDINALITY k(n, o)
                        JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = k.n ORDER BY k.o)
           FROM pg_constraint c WHERE c.contype = 'f' AND c.conname ~ '_meme_(lecture|page)$'""").fetchall()
    assert {nom for nom, _ in cles} == CLES_013
    for nom, obligatoires in cles:
        assert len(obligatoires) >= 2 and all(obligatoires[1:]), nom
    assert cx.execute("SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname = 'rattachement_un_element'"
                      ).fetchone()[0] == "CHECK ((num_nonnulls(entree_sommaire_id, renvoi_id) = 1))"


def test_l15_section_sans_page_refusee(ab):
    a, o = ab
    with pytest.raises(psycopg.errors.NotNullViolation), a.cx.transaction():
        a.cx.execute("INSERT INTO section (lecture_id, rang, titre, page_id, y, ligne_titre_id, origine)"
                     " VALUES (%s, 2, 't', NULL, 100, %s, 'numerotation')", (a.id, o.ligne))
