"""Migration 009 : une lecture ne change plus ; journal des activations ; contrôles, corrections de rattachement,
relecture (bdd/SCHEMA.md, décisions 31 à 37). Chaque règle refuse ce qu'elle doit refuser, et la suppression d'une
lecture jamais retenue emporte encore tout. Données fictives, base jetable `couverture_test_…`."""

import psycopg
import pytest

from couverture import migrations as mg
from couverture import pg
from test_bdd_001 import document, lecture, retenir
from test_bdd_002 import bloc, du_parent, page
from test_bdd_003 import segment
from test_bdd_004 import Lecture, entree
from test_bdd_005 import cellule, renvoi
from test_bdd_schema import MIGRATIONS

FIGEE = (psycopg.errors.RaiseException, "une lecture ne change plus")
SEULE = (psycopg.errors.RaiseException, "seulement avec toute sa lecture")


def refuse(cx, erreur, sql, params=()):
    classe, message = erreur if isinstance(erreur, tuple) else (erreur, None)
    with pytest.raises(classe, match=message), cx.transaction():
        cx.execute(sql, params)


def signal(cx, lecture_id, regle="essai", version="1", message="signal d'essai", detail=None, **cible):
    colonnes = "".join(f", {c}" for c in cible)
    marques = "".join(", %s" for _ in cible)
    return cx.execute(
        f"INSERT INTO controle_document (lecture_id{colonnes}, regle, version_regle, message, detail)"
        f" VALUES (%s{marques}, %s, %s, %s, %s) RETURNING id",
        (lecture_id, *cible.values(), regle, version, message, detail)).fetchone()[0]


def corriger(cx, section_id, raison="essai", decide_par="test", **element):
    (colonne, valeur), = element.items()
    (lecture_id,) = du_parent(cx, colonne.removesuffix("_id"), valeur)
    return cx.execute(f"INSERT INTO rattachement (lecture_id, {colonne}, section_id, raison, decide_par)"
                      " VALUES (%s, %s, %s, %s, %s) RETURNING id",
                      (lecture_id, valeur, section_id, raison, decide_par)).fetchone()[0]


def relire(cx, controle_id, decision="juste", raison="fausse alerte", relecteur="Stéphane", correction=None):
    return cx.execute("INSERT INTO relecture (controle_document_id, decision, raison, correction, relecteur)"
                      " VALUES (%s, %s, %s, %s, %s) RETURNING id",
                      (controle_id, decision, raison, correction, relecteur)).fetchone()[0]


@pytest.fixture
def lect(base_migree):
    return Lecture(base_migree)


# --- bloc.regle_aiguillage ----------------------------------------------------------------------------------------

def test_regle_aiguillage_obligatoire(lect):
    cx, p = lect.cx, lect.page(1)
    refuse(cx, (psycopg.errors.NotNullViolation, "regle_aiguillage"),
           "INSERT INTO bloc (lecture_id, document_id, numero_page, page_id, ordre, type_bloc, zone, x0, y0, x1, y1,"
           " outil, version_outil, source_texte) SELECT %s, document_id, 1, %s, 5, 'texte', 'corps', 0, 0, 10, 10,"
           " 'pymupdf', '2.2', 'natif' FROM lecture WHERE id = %s",
           (lect.id, p, lect.id))
    with pytest.raises(psycopg.errors.CheckViolation), cx.transaction():
        bloc(cx, p, ordre=5, regle_aiguillage="  ")
    assert bloc(cx, p, ordre=5, regle_aiguillage="cadre-puces-texte")


def test_donnees_d_avant_la_009_completees(base_test, tmp_path):
    """Une base qui a déjà des blocs et une lecture active (migrations 000 à 008) : la 009 donne aux blocs
    `avant-aiguillage` et inscrit la lecture active au journal ; une lecture inactive n'y est pas."""
    for m in mg.lister(MIGRATIONS):
        if m.chemin.name < "009":
            (tmp_path / m.chemin.name).write_text(m.chemin.read_text(encoding="utf-8"), encoding="utf-8")
    with pg.ouvrir(base_test) as cx:
        cx.autocommit = True
        mg.migrer(cx, tmp_path, rapporter=lambda _: None)
        d = document(cx)
        active, inactive = [cx.execute("INSERT INTO lecture (document_id, outil, version_outil, methode, nb_pages_lues,"
                                       " active) VALUES (%s, 'pymupdf', '2.2', 'essai', 48, %s) RETURNING id",
                                       (d, a)).fetchone()[0] for a in (True, False)]
        p = page(cx, active)
        cx.execute("INSERT INTO bloc (page_id, ordre, type_bloc, zone, x0, y0, x1, y1, outil, version_outil,"
                   " source_texte) VALUES (%s, 1, 'texte', 'corps', 0, 0, 10, 10, 'pymupdf', '2.2', 'natif')", (p,))

        (tmp_path / "009_controle_relecture.sql").write_text(
            (MIGRATIONS / "009_controle_relecture.sql").read_text(encoding="utf-8"), encoding="utf-8")
        assert [m.chemin.name for m in mg.migrer(cx, tmp_path, rapporter=lambda _: None)] == [
            "009_controle_relecture.sql"]

        assert cx.execute("SELECT regle_aiguillage FROM bloc").fetchall() == [("avant-aiguillage",)]
        assert cx.execute("SELECT document_id, lecture_id, decide_par FROM activation").fetchall() == [
            (d, active, "migration 009")]
        assert cx.execute("SELECT lecture_id FROM lecture_retenue").fetchall() == [(active,)]
        refuse(cx, psycopg.errors.RestrictViolation, "DELETE FROM lecture WHERE id = %s", (active,))
        cx.execute("DELETE FROM lecture WHERE id = %s", (inactive,))     # jamais inscrite : supprimable


# --- une lecture ne change plus -----------------------------------------------------------------------------------

def test_lecture_jamais_modifiee(lect):
    refuse(lect.cx, FIGEE, "UPDATE lecture SET methode = 'autre' WHERE id = %s", (lect.id,))
    refuse(lect.cx, FIGEE, "UPDATE lecture SET avec_segments = avec_segments WHERE id = %s", (lect.id,))


@pytest.mark.parametrize("table, colonne", [("page", "numero"), ("bloc", "ordre"), ("ligne", "rang"),
                                            ("section", "rang"), ("entree_sommaire", "rang")])
def test_produits_de_la_lecture_jamais_modifies(lect, table, colonne):
    s = lect.section(2)
    entree(lect.cx, lect.id, lect.lignes[2], section_id=s)
    refuse(lect.cx, FIGEE, f"UPDATE {table} SET {colonne} = {colonne}")


def test_segment_cellule_renvoi_jamais_modifies(lect):
    cx = lect.cx
    lect.page(1)
    li = lect.lignes[1]
    segment(cx, li)
    renvoi(cx, li, debut=0, fin=5, cible_texte="ligne")
    cellule(cx, bloc(cx, lect.pages[1], ordre=2, type_bloc="tableau"))
    for table, colonne in (("segment", "fin"), ("renvoi", "fin"), ("cellule", "texte")):
        refuse(cx, FIGEE, f"UPDATE {table} SET {colonne} = {colonne}")


@pytest.mark.parametrize("table", ["lecture", "page", "bloc", "ligne", "segment", "marque", "cellule", "section",
                                   "entree_sommaire", "renvoi", "controle_document", "rattachement", "activation",
                                   "relecture"])
def test_truncate_refuse(base_migree, table):
    refuse(base_migree, (psycopg.errors.RaiseException, "TRUNCATE refusé"), f"TRUNCATE {table} CASCADE")


def test_supprimer_une_lecture_jamais_retenue_emporte_tout(lect):
    """La règle « seulement en cascade » laisse passer la vraie cascade, même avec tout ce qui s'y rattache : plan,
    sommaire, renvois rattachés, cases, segments, signaux et corrections."""
    cx = lect.cx
    lect.page(3)
    s1, s2 = lect.section(3, ligne_titre_id=lect.lignes[3]), lect.section(4, rang=2, numero="2")
    e = entree(cx, lect.id, lect.lignes[3], section_id=s1)
    r = renvoi(cx, lect.lignes[4], debut=0, fin=5, cible_texte="ligne", section_cible_id=s1)
    segment(cx, lect.lignes[3])
    cellule(cx, bloc(cx, lect.pages[3], ordre=2, type_bloc="tableau"))
    signal(cx, lect.id, renvoi_id=r)
    signal(cx, lect.id, page_id=lect.pages[4])
    corriger(cx, s2, renvoi_id=r)
    corriger(cx, s2, entree_sommaire_id=e)
    cx.execute("DELETE FROM lecture WHERE id = %s", (lect.id,))
    restes = cx.execute("SELECT (SELECT count(*) FROM page) + (SELECT count(*) FROM bloc) + (SELECT count(*) FROM ligne)"
                        " + (SELECT count(*) FROM segment) + (SELECT count(*) FROM cellule)"
                        " + (SELECT count(*) FROM section) + (SELECT count(*) FROM entree_sommaire)"
                        " + (SELECT count(*) FROM renvoi) + (SELECT count(*) FROM controle_document)"
                        " + (SELECT count(*) FROM rattachement)").fetchone()[0]
    assert restes == 0
    assert cx.execute("SELECT count(*) FROM document").fetchone()[0] == 1


# --- journal des activations --------------------------------------------------------------------------------------

def test_la_derniere_inscription_fait_foi(lect):
    cx = lect.cx
    autre = lecture(cx, lect.document, methode="essai-v2")
    assert cx.execute("SELECT count(*) FROM lecture_retenue").fetchone()[0] == 0     # jamais inscrite
    retenir(cx, lect.document, lect.id)
    retenir(cx, lect.document, autre)
    assert cx.execute("SELECT document_id, lecture_id FROM lecture_retenue").fetchall() == [(lect.document, autre)]
    retenir(cx, lect.document, None)                                                 # aucune lecture retenue
    assert cx.execute("SELECT count(*) FROM lecture_retenue").fetchone()[0] == 0
    retenir(cx, lect.document, lect.id)
    assert cx.execute("SELECT lecture_id FROM lecture_retenue").fetchall() == [(lect.id,)]


def test_deux_documents_independants(lect):
    cx = lect.cx
    d2 = document(cx, empreinte="b" * 64)
    l2 = lecture(cx, d2)
    retenir(cx, lect.document, lect.id)
    retenir(cx, d2, l2)
    assert sorted(cx.execute("SELECT document_id, lecture_id FROM lecture_retenue").fetchall()) == sorted(
        [(lect.document, lect.id), (d2, l2)])


def test_lecture_d_un_autre_document_refusee(lect):
    d2 = document(lect.cx, empreinte="b" * 64)
    with pytest.raises(psycopg.errors.ForeignKeyViolation), lect.cx.transaction():
        retenir(lect.cx, d2, lect.id)


@pytest.mark.parametrize("champs", [{"raison": " "}, {"decide_par": ""}])
def test_inscription_sans_raison_ni_auteur_refusee(lect, champs):
    with pytest.raises(psycopg.errors.CheckViolation), lect.cx.transaction():
        retenir(lect.cx, lect.document, lect.id, **champs)


def test_journal_jamais_modifie_ni_supprime(lect):
    i = retenir(lect.cx, lect.document, lect.id)
    refuse(lect.cx, FIGEE, "UPDATE activation SET raison = 'autre' WHERE id = %s", (i,))
    refuse(lect.cx, (psycopg.errors.RaiseException, "on n'y fait qu'ajouter"), "DELETE FROM activation")


def test_lecture_inscrite_jamais_supprimee(lect):
    """Désactiver plutôt que supprimer : une lecture qui a servi reste, même plus retenue (décision 32)."""
    retenir(lect.cx, lect.document, lect.id)
    retenir(lect.cx, lect.document, None)
    refuse(lect.cx, psycopg.errors.RestrictViolation, "DELETE FROM lecture WHERE id = %s", (lect.id,))


def test_table_des_matieres_suit_la_lecture_retenue(lect):
    cx = lect.cx
    lect.section(2)
    assert cx.execute("SELECT count(*) FROM table_des_matieres").fetchone()[0] == 0
    retenir(cx, lect.document, lect.id)
    assert cx.execute("SELECT lecture_id FROM table_des_matieres").fetchall() == [(lect.id,)]


# --- controle_document --------------------------------------------------------------------------------------------

def test_signal_valide(lect):
    cx = lect.cx
    lect.page(1)
    i = signal(cx, lect.id, regle="aiguillage-hesitant", detail='{"retenu": "tableau", "second_choix": "texte"}',
               bloc_id=cx.execute("SELECT id FROM bloc").fetchone()[0])
    assert cx.execute("SELECT detail ->> 'second_choix', signale_le IS NOT NULL FROM controle_document WHERE id = %s",
                      (i,)).fetchone() == ("texte", True)


def test_signal_exactement_une_cible(lect):
    cx = lect.cx
    lect.page(1)
    with pytest.raises(psycopg.errors.CheckViolation, match="controle_document_une_cible"), cx.transaction():
        signal(cx, lect.id)
    with pytest.raises(psycopg.errors.CheckViolation, match="controle_document_une_cible"), cx.transaction():
        signal(cx, lect.id, page_id=lect.pages[1], ligne_id=lect.lignes[1])


@pytest.mark.parametrize("champs", [{"regle": " "}, {"version": ""}, {"message": "  "}, {"detail": "[1, 2]"}])
def test_signal_valeurs_refusees(lect, champs):
    lect.page(1)
    with pytest.raises(psycopg.errors.CheckViolation), lect.cx.transaction():
        signal(lect.cx, lect.id, page_id=lect.pages[1], **champs)


def test_signal_jamais_modifie_ni_supprime_seul(lect):
    lect.page(1)
    i = signal(lect.cx, lect.id, page_id=lect.pages[1])
    refuse(lect.cx, FIGEE, "UPDATE controle_document SET message = 'autre' WHERE id = %s", (i,))
    refuse(lect.cx, SEULE, "DELETE FROM controle_document WHERE id = %s", (i,))


# --- rattachement et vue rattachement_retenu ----------------------------------------------------------------------

def rattache(cx, sorte, element_id):
    return cx.execute("SELECT section_id, corrige FROM rattachement_retenu WHERE sorte = %s AND element_id = %s",
                      (sorte, element_id)).fetchone()


def test_la_derniere_correction_fait_foi(lect):
    cx = lect.cx
    lect.page(1)
    s1, s2, s3 = (lect.section(n, rang=n, numero=str(n)) for n in (2, 3, 4))
    r = renvoi(cx, lect.lignes[1], debut=0, fin=5, cible_texte="ligne", section_cible_id=s1)
    assert rattache(cx, "renvoi", r) == (s1, False)                 # le rattachement d'origine
    corriger(cx, s2, renvoi_id=r)
    corriger(cx, s3, renvoi_id=r)
    assert rattache(cx, "renvoi", r) == (s3, True)
    corriger(cx, None, renvoi_id=r)                                 # rattachement retiré
    assert rattache(cx, "renvoi", r) == (None, True)
    assert cx.execute("SELECT section_cible_id FROM renvoi WHERE id = %s", (r,)).fetchone()[0] == s1   # intact


def test_correction_d_une_entree_suivie_par_la_table_des_matieres(lect):
    cx = lect.cx
    s1, s2 = lect.section(2), lect.section(3, rang=2, numero="2")
    e = entree(cx, lect.id, lect.lignes[2], page_annoncee="7", section_id=s1)
    retenir(cx, lect.document, lect.id)
    annoncees = "SELECT section_id, page_annoncee FROM table_des_matieres ORDER BY section_id"
    assert cx.execute(annoncees).fetchall() == [(s1, "7"), (s2, None)]
    corriger(cx, s2, entree_sommaire_id=e)
    assert rattache(cx, "entree_sommaire", e) == (s2, True)
    assert cx.execute(annoncees).fetchall() == [(s1, None), (s2, "7")]


def test_correction_exactement_un_element(lect):
    cx = lect.cx
    lect.page(1)
    s = lect.section(2)
    r = renvoi(cx, lect.lignes[1], debut=0, fin=5, cible_texte="ligne")
    e = entree(cx, lect.id, lect.lignes[2])
    refuse(cx, (psycopg.errors.CheckViolation, "rattachement_un_element"),
           "INSERT INTO rattachement (lecture_id, section_id, raison, decide_par) VALUES (%s, %s, 'x', 'y')",
           (lect.id, s))
    refuse(cx, (psycopg.errors.CheckViolation, "rattachement_un_element"),
           "INSERT INTO rattachement (lecture_id, entree_sommaire_id, renvoi_id, section_id, raison, decide_par)"
           " VALUES (%s, %s, %s, %s, 'x', 'y')", (lect.id, e, r, s))


def test_correction_jamais_modifiee_ni_supprimee_seule(lect):
    cx = lect.cx
    lect.page(1)
    s = lect.section(2)
    r = renvoi(cx, lect.lignes[1], debut=0, fin=5, cible_texte="ligne")
    i = corriger(cx, s, renvoi_id=r)
    refuse(cx, FIGEE, "UPDATE rattachement SET raison = 'autre' WHERE id = %s", (i,))
    refuse(cx, SEULE, "DELETE FROM rattachement WHERE id = %s", (i,))


# --- relecture ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("decision", ["juste", "erreur_corrigee", "erreur_ecartee"])
def test_relecture_valide(lect, decision):
    lect.page(1)
    relire(lect.cx, signal(lect.cx, lect.id, page_id=lect.pages[1]), decision=decision)


@pytest.mark.parametrize("champs", [{"decision": "valide"}, {"raison": " "}, {"relecteur": ""}, {"correction": " "}])
def test_relecture_valeurs_refusees(lect, champs):
    lect.page(1)
    with pytest.raises(psycopg.errors.CheckViolation), lect.cx.transaction():
        relire(lect.cx, signal(lect.cx, lect.id, page_id=lect.pages[1]), **champs)


def test_relecture_jamais_modifiee_ni_supprimee(lect):
    lect.page(1)
    i = relire(lect.cx, signal(lect.cx, lect.id, page_id=lect.pages[1]))
    refuse(lect.cx, FIGEE, "UPDATE relecture SET raison = 'autre' WHERE id = %s", (i,))
    refuse(lect.cx, (psycopg.errors.RaiseException, "on n'y fait qu'ajouter"), "DELETE FROM relecture")


def test_un_signal_relu_protege_sa_lecture(lect):
    """Une lecture jamais retenue, dont un signal a été relu, ne peut plus être supprimée (décision 32)."""
    lect.page(1)
    relire(lect.cx, signal(lect.cx, lect.id, page_id=lect.pages[1]))
    refuse(lect.cx, psycopg.errors.RestrictViolation, "DELETE FROM lecture WHERE id = %s", (lect.id,))
