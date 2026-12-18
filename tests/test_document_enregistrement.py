"""Enregistrement et activation d'une lecture (src/couverture/document/enregistrement.py).

Base jetable `couverture_test_…` ; le « PDF » est un fichier fictif : seule son empreinte compte ici."""

import hashlib

import pytest

from couverture.document import enregistrement as en
from couverture.document import enregistrement
from couverture.document.enregistrement import ActivationRefusee, LectureRefusee, enregistrer
from test_document_controle import bloc, bloc_texte, case, image, ligne, lecture, page, reconnu, seg, tableau

CONTENU = b"%PDF-1.7\n% fichier fictif pour les tests\n"


@pytest.fixture
def fichier(tmp_path):
    f = tmp_path / "cg-fictives.pdf"
    f.write_bytes(CONTENU)
    return f


def compter(cx, *tables):
    return tuple(cx.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in tables)


TOUTES = ("document", "lecture", "page", "bloc", "ligne", "segment", "cellule")


# --- aller-retour -----------------------------------------------------------------------------------------------

def test_aller_retour_complet(base_migree, fichier):
    cx = base_migree
    corps = bloc_texte(ligne("Sont exclus les dommages", y=120, segments=[seg(0, 11, police="Arial-BoldMT"),
                                                                           seg(11, 24, couleur="#1F3864")]),
                       ligne("résul-", y=140))
    lect = lecture(page(1, bloc_texte(ligne("En-tête", y=110), zone="en_tete"), corps, tableau()), page(2))
    e = enregistrer(cx, fichier, lect)
    assert e.document_cree and e.signalements == []

    doc = cx.execute("SELECT empreinte, nom_fichier, taille_octets, nb_pages, producteur, createur, chiffre"
                     " FROM document WHERE id = %s", (e.document_id,)).fetchone()
    assert doc == (hashlib.sha256(CONTENU).hexdigest(), "cg-fictives.pdf", len(CONTENU), 2,
                   "Adobe PDF Library 17.0", None, False)
    assert cx.execute("SELECT outil, version_outil, methode, nb_pages_lues, avec_segments FROM lecture"
                      " WHERE id = %s", (e.lecture_id,)).fetchone() == ("pdfplumber", "0.11.4", "essai-v1", 2, True)
    assert cx.execute("SELECT count(*) FROM activation").fetchone()[0] == 0    # enregistrée, pas retenue
    assert cx.execute("SELECT DISTINCT regle_aiguillage FROM bloc").fetchall() == [("essai",)]
    # L'ordre de lecture est retrouvé par la vue : seulement le corps, blocs puis rangs.
    corps_page1 = cx.execute("SELECT texte FROM ligne_numerotee WHERE page = 1 ORDER BY numero_dans_page").fetchall()
    assert corps_page1 == [("Sont exclus les dommages",), ("résul-",)]
    morceaux = cx.execute("SELECT substr(l.texte, s.debut + 1, s.fin - s.debut), s.police, s.couleur FROM segment s"
                          " JOIN ligne l ON l.id = s.ligne_id JOIN bloc b ON b.id = l.bloc_id"
                          " JOIN page p ON p.id = b.page_id WHERE p.numero = 1 AND l.texte LIKE 'Sont%'"
                          " ORDER BY s.debut").fetchall()
    assert morceaux == [("Sont exclus", "Arial-BoldMT", None), (" les dommages", "ArialMT", "#1F3864")]
    cases = cx.execute("SELECT rangee, colonne, entete, texte FROM cellule c JOIN bloc b ON b.id = c.bloc_id"
                       " JOIN page p ON p.id = b.page_id WHERE p.numero = 1 ORDER BY rangee, colonne").fetchall()
    assert cases == [(1, 1, True, "Garantie"), (1, 2, True, "Plafond"), (2, 1, False, "Vol"),
                     (2, 2, False, "3 000 €\npar sinistre")]
    ordres = cx.execute("SELECT b.ordre, b.type_bloc, b.zone FROM bloc b JOIN page p ON p.id = b.page_id"
                        " WHERE p.numero = 1 ORDER BY b.ordre").fetchall()
    assert ordres == [(1, "texte", "en_tete"), (2, "texte", "corps"), (3, "tableau", "corps")]
    # Chaque bloc garde l'outil qui l'a lu et la source de son texte (décision 28).
    assert cx.execute("SELECT DISTINCT outil, version_outil, source_texte FROM bloc").fetchall() == [
        ("pymupdf", "2.2", "natif")]


def test_outil_et_source_de_chaque_bloc(base_migree, fichier):
    """Une image (sans source), un bloc de texte invisible lu par un autre outil : chacun garde les siens."""
    invisible = bloc("texte", bloc_texte().rectangle, "invisible", outil="autre", version="1.0",
                     lignes=[ligne(segments=[])])
    enregistrer(base_migree, fichier, lecture(page(1, image(0.2), invisible), nb_pages=1))
    assert base_migree.execute("SELECT ordre, type_bloc, outil, version_outil, source_texte FROM bloc"
                               " ORDER BY ordre").fetchall() == [(1, "image", "pymupdf", "2.2", None),
                                                                 (2, "texte", "autre", "1.0", "invisible")]


def test_bloc_reconnu_pas_encore_enregistrable(base_migree, fichier):
    """Les réponses d'outil et les marques attendent la migration 008 : refusées clairement, rien d'écrit."""
    with pytest.raises(LectureRefusee, match="migration 008"):
        enregistrer(base_migree, fichier, lecture(page(1, reconnu()), nb_pages=1))
    assert compter(base_migree, *TOUTES) == (0,) * len(TOUTES)


def test_lecture_sans_segments(base_migree, fichier):
    b = bloc_texte(ligne(segments=[]))
    enregistrer(base_migree, fichier, lecture(page(1, b), nb_pages=1, avec_segments=False))
    assert compter(base_migree, "ligne", "segment") == (1, 0)


def test_metadonnees_nettoyees(base_migree, fichier):
    e = enregistrer(base_migree, fichier, lecture(producteur="  ", createur="Adobe\x00 InDesign"))
    assert base_migree.execute("SELECT producteur, createur FROM document WHERE id = %s",
                               (e.document_id,)).fetchone() == (None, "Adobe InDesign")


def test_signalements_rendus(base_migree, fichier):
    e = enregistrer(base_migree, fichier, lecture(nb_pages=5))
    assert [str(s) for s in e.signalements] == [
        "lecture : lecture incomplète : 2 pages lues sur 5 ; elle ne pourra pas être activée"]


# --- un même fichier lu deux fois -------------------------------------------------------------------------------

def test_meme_fichier_deux_lectures_un_document(base_migree, fichier, tmp_path):
    copie = tmp_path / "autre-nom.pdf"
    copie.write_bytes(CONTENU)
    e1 = enregistrer(base_migree, fichier, lecture())
    e2 = enregistrer(base_migree, copie, lecture())
    assert (e2.document_cree, e2.document_id) == (False, e1.document_id)
    assert e2.lecture_id != e1.lecture_id
    assert compter(base_migree, "document", "lecture") == (1, 2)
    # Le nom reste celui de la première entrée : un renseignement, pas une identité.
    assert base_migree.execute("SELECT nom_fichier FROM document").fetchone()[0] == "cg-fictives.pdf"


@pytest.mark.parametrize("autre", [{"nb_pages": 3}, {"producteur": "Autre"}, {"createur": "Autre"}])
def test_meme_fichier_lu_autrement_refuse_sans_rien_ecrire(base_migree, fichier, autre):
    enregistrer(base_migree, fichier, lecture())
    avant = compter(base_migree, *TOUTES)
    with pytest.raises(LectureRefusee) as refus:
        enregistrer(base_migree, fichier, lecture(**autre))
    assert "même fichier, il doit se lire pareil" in str(refus.value)
    assert compter(base_migree, *TOUTES) == avant


def test_meme_fichier_protection_differente_refuse(base_migree, fichier):
    enregistrer(base_migree, fichier, lecture())
    protegee = lecture()
    protegee.chiffre = True
    with pytest.raises(LectureRefusee, match="protection"):
        enregistrer(base_migree, fichier, protegee)


# --- refus : rien n'est écrit -----------------------------------------------------------------------------------

def test_lecture_fautive_refusee_sans_rien_ecrire(base_migree, fichier):
    fautive = lecture(page(1, bloc_texte(source="scan")), page(3), nb_pages=3)
    with pytest.raises(LectureRefusee) as refus:
        enregistrer(base_migree, fichier, fautive)
    assert [str(c) for c in refus.value.constats] == [
        "page 1, bloc 1 : source du texte inconnue « scan » (attendu : natif, invisible ou reconnu)",
        "page 2 de la lecture : numérotée 3 : les pages doivent se suivre à partir de 1",
    ]
    assert compter(base_migree, *TOUTES) == (0,) * len(TOUTES)


def test_echec_en_cours_d_ecriture_ne_laisse_pas_de_document_orphelin(base_migree, fichier, monkeypatch):
    """Le document est créé dans la même transaction que la lecture : si l'écriture d'une page échoue, il part
    avec le reste."""
    vraie = en._page

    def page_qui_echoue(cx, document_id, lecture_id, p):
        if p.numero == 2:
            raise RuntimeError("panne simulée à la page 2")
        vraie(cx, document_id, lecture_id, p)

    monkeypatch.setattr(en, "_page", page_qui_echoue)
    with pytest.raises(RuntimeError, match="panne simulée"):
        enregistrer(base_migree, fichier, lecture())
    assert compter(base_migree, *TOUTES) == (0,) * len(TOUTES)


def test_echec_sur_un_document_existant_le_laisse_intact(base_migree, fichier, monkeypatch):
    e = enregistrer(base_migree, fichier, lecture())
    avant = compter(base_migree, *TOUTES)
    monkeypatch.setattr(en, "_page", lambda *_: (_ for _ in ()).throw(RuntimeError("panne simulée")))
    with pytest.raises(RuntimeError):
        enregistrer(base_migree, fichier, lecture())
    assert compter(base_migree, *TOUTES) == avant
    assert base_migree.execute("SELECT id FROM document").fetchone()[0] == e.document_id


def test_grille_ecrite_avec_cases_fusionnees(base_migree, fichier):
    t = tableau(case(1, 1, fusion_colonnes=2, entete=True), case(2, 1), case(2, 2, texte=""))
    enregistrer(base_migree, fichier, lecture(page(1, bloc_texte(), t), nb_pages=1))
    assert base_migree.execute("SELECT rangee, colonne, fusion_colonnes, texte FROM cellule ORDER BY 1, 2").fetchall() \
        == [(1, 1, 2, "x"), (2, 1, 1, "x"), (2, 2, 1, "")]


def test_regle_non_versionnee_refusee(base_migree, fichier):
    """Décision 36 : une lecture qui cite une règle inconnue, ou dont le code ne correspond pas au manifeste, n'entre
    pas dans la base (le détail est testé dans test_document_regles.py)."""
    lect = lecture()
    lect.regles = ["aiguillage-inconnu"]
    with pytest.raises(LectureRefusee, match="aiguillage-inconnu : inconnue"):
        enregistrer(base_migree, fichier, lect)
    assert compter(base_migree, "document", "lecture") == (0, 0)


# --- activation -------------------------------------------------------------------------------------------------

def active(cx):
    """Les lectures retenues (vue `lecture_retenue`, migration 009)."""
    return [i for (i,) in cx.execute("SELECT lecture_id FROM lecture_retenue ORDER BY lecture_id").fetchall()]


def activer(cx, lecture_id, raison="essai", decide_par="test"):
    return enregistrement.activer(cx, lecture_id, raison, decide_par)


def test_activer_une_lecture_complete(base_migree, fichier):
    e = enregistrer(base_migree, fichier, lecture())
    assert active(base_migree) == []          # enregistrée, pas retenue
    assert activer(base_migree, e.lecture_id) is None
    assert active(base_migree) == [e.lecture_id]


def test_activer_remplace_l_ancienne(base_migree, fichier):
    e1 = enregistrer(base_migree, fichier, lecture())
    e2 = enregistrer(base_migree, fichier, lecture())
    activer(base_migree, e1.lecture_id)
    assert activer(base_migree, e2.lecture_id) == e1.lecture_id
    assert active(base_migree) == [e2.lecture_id]


def test_activer_deux_fois_ne_change_rien(base_migree, fichier):
    e = enregistrer(base_migree, fichier, lecture())
    activer(base_migree, e.lecture_id)
    assert activer(base_migree, e.lecture_id) == e.lecture_id
    assert active(base_migree) == [e.lecture_id]
    assert base_migree.execute("SELECT count(*) FROM activation").fetchone()[0] == 1   # rien de plus inscrit


def test_lecture_incomplete_jamais_active(base_migree, fichier):
    e = enregistrer(base_migree, fichier, lecture(nb_pages=48))
    with pytest.raises(ActivationRefusee, match="incomplète : 2 pages lues sur 48"):
        activer(base_migree, e.lecture_id)
    assert active(base_migree) == []


def test_activation_refusee_garde_l_ancienne(base_migree, fichier, tmp_path):
    """Un refus ne désactive pas la lecture en place."""
    e1 = enregistrer(base_migree, fichier, lecture())
    activer(base_migree, e1.lecture_id)
    with pytest.raises(ActivationRefusee, match="inconnue"):
        activer(base_migree, 999_999)
    assert active(base_migree) == [e1.lecture_id]


def test_activer_inscrit_la_raison_et_garde_l_ancienne(base_migree, fichier):
    """Le journal garde chaque choix, avec sa raison et son auteur ; l'ancienne lecture reste, intacte."""
    e1 = enregistrer(base_migree, fichier, lecture())
    e2 = enregistrer(base_migree, fichier, lecture())
    activer(base_migree, e1.lecture_id, "première lecture", "Stéphane")
    activer(base_migree, e2.lecture_id, "aiguillage v2", "Stéphane")
    journal = base_migree.execute("SELECT lecture_id, raison, decide_par FROM activation ORDER BY id").fetchall()
    assert journal == [(e1.lecture_id, "première lecture", "Stéphane"), (e2.lecture_id, "aiguillage v2", "Stéphane")]
    assert base_migree.execute("SELECT count(*) FROM lecture").fetchone()[0] == 2


@pytest.mark.parametrize("champs", [{"raison": " "}, {"decide_par": ""}])
def test_activer_sans_raison_ni_auteur_refuse(base_migree, fichier, champs):
    e = enregistrer(base_migree, fichier, lecture())
    with pytest.raises(ActivationRefusee, match="sans caractère visible"):
        activer(base_migree, e.lecture_id, **champs)
    assert active(base_migree) == []


def test_activations_de_deux_documents_independantes(base_migree, fichier, tmp_path):
    autre = tmp_path / "autre.pdf"
    autre.write_bytes(CONTENU + b"% autre edition\n")
    e1, e2 = enregistrer(base_migree, fichier, lecture()), enregistrer(base_migree, autre, lecture())
    activer(base_migree, e1.lecture_id)
    activer(base_migree, e2.lecture_id)
    assert active(base_migree) == [e1.lecture_id, e2.lecture_id]


# --- dans une transaction ouverte par l'appelant ------------------------------------------------------------------

def test_dans_une_transaction_de_l_appelant(base_test, fichier):
    """Sans autocommit, l'appelant décide : un rollback de sa transaction efface aussi l'enregistrement."""
    from pathlib import Path

    from couverture import migrations as mg
    from couverture import pg

    with pg.ouvrir(base_test) as cx:
        mg.migrer(cx, Path(__file__).resolve().parents[1] / "bdd" / "migrations", rapporter=lambda _: None)
        cx.execute("SELECT 1")                   # ouvre une transaction
        enregistrer(cx, fichier, lecture())
        cx.rollback()
        assert compter(cx, "document", "lecture") == (0, 0)
