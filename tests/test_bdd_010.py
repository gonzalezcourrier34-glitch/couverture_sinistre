"""Migration 010 : une lecture enregistrée ne se complète pas ; une réponse d'outil et un document ne changent pas
(bdd/SCHEMA.md, décision 38). Chaque refus nomme son message (leçon de la vérification n° 2, docs/VERIFICATIONS.md).
Ces tests ont besoin de plusieurs transactions : ils travaillent sur une connexion en autocommit (une commande, une
transaction), et regroupent dans `with cx.transaction():` ce qui doit tenir dans une seule. Base jetable
`couverture_test_…`, données fictives."""

import psycopg
import pytest

from couverture import migrations as mg
from couverture import pg
from test_bdd_001 import document, lecture, retenir
from test_bdd_002 import bloc, page
from test_bdd_003 import ligne, segment
from test_bdd_004 import entree, section
from test_bdd_005 import PHRASE, cellule, renvoi
from test_bdd_008 import marque, reconnu, reponse
from test_bdd_009 import corriger, relire, signal
from test_bdd_schema import MIGRATIONS

ERREUR = psycopg.errors.RaiseException


def close(table):
    return ERREUR, f"ajout refusé sur « {table} » : une lecture enregistrée ne se complète pas \\(SCHEMA.md, décision 38\\)"


def fige(operation, table):
    messages = {"UPDATE": f"modification refusée sur « {table} » : ne change plus",
                "DELETE": f"suppression refusée sur « {table} » : ne change plus",
                "TRUNCATE": f"TRUNCATE refusé sur « {table} »"}
    return ERREUR, messages[operation] + " \\(SCHEMA.md, décision 38\\)"


def refuse(cx, erreur, sql, params=()):
    classe, message = erreur
    with pytest.raises(classe, match=message), cx.transaction():
        cx.execute(sql, params)


def compte(cx, table):
    return cx.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


@pytest.fixture
def cx(base_test):
    """Toutes les migrations ; autocommit, sans transaction autour du test (contrairement à `base_migree`)."""
    with pg.ouvrir(base_test) as c:
        mg.migrer(c, MIGRATIONS, rapporter=lambda _: None)
        c.autocommit = True
        yield c


def lecture_complete(cx):
    """Une lecture et un élément de chaque table qu'elle produit, écrits dans une seule transaction."""
    with cx.transaction():
        e = {"document": document(cx)}
        e["lecture"] = lecture(cx, e["document"])
        e["page"] = page(cx, e["lecture"])
        e["bloc"] = bloc(cx, e["page"])
        e["ligne"] = ligne(cx, e["bloc"], texte=PHRASE)
        e["segment"] = segment(cx, e["ligne"])
        e["tableau"] = bloc(cx, e["page"], ordre=2, type_bloc="tableau")
        e["cellule"] = cellule(cx, e["tableau"])
        e["reponse"] = reponse(cx, e["document"])
        e["ligne_reconnue"] = ligne(cx, reconnu(cx, e["page"], e["reponse"], ordre=3))
        e["marque"] = marque(cx, e["ligne_reconnue"])
        e["section"] = section(cx, e["lecture"], e["page"])
        e["entree_sommaire"] = entree(cx, e["lecture"], e["ligne"])
        e["renvoi"] = renvoi(cx, e["ligne"])
    return e


# Un ajout de plus dans chaque table produite par une lecture.
AJOUTS = {
    "page": lambda cx, e: page(cx, e["lecture"], numero=2),
    "bloc": lambda cx, e: bloc(cx, e["page"], ordre=9),
    "ligne": lambda cx, e: ligne(cx, e["bloc"], rang=2),
    "segment": lambda cx, e: segment(cx, e["ligne"], debut=10, fin=12),
    "marque": lambda cx, e: marque(cx, e["ligne_reconnue"], 0, 4, "italique"),
    "cellule": lambda cx, e: cellule(cx, e["tableau"], rangee=2),
    "section": lambda cx, e: section(cx, e["lecture"], e["page"], rang=2, numero="2"),
    "entree_sommaire": lambda cx, e: entree(cx, e["lecture"], e["ligne"], rang=2, numero="2"),
    "renvoi": lambda cx, e: renvoi(cx, e["ligne"], debut=0, fin=4, cible_texte="dans"),
}


# --- lecture.transaction ------------------------------------------------------------------------------------------

def test_transaction_remplie_par_la_base(cx):
    """La base écrit la transaction en cours, et remplace une valeur fournie."""
    d = document(cx)
    with cx.transaction():
        courante = cx.execute("SELECT pg_current_xact_id()::text").fetchone()[0]
        lu = cx.execute("INSERT INTO lecture (document_id, outil, version_outil, methode, nb_pages_lues, transaction)"
                        " VALUES (%s, 'pymupdf', '2.2', 'essai', 48, '42') RETURNING transaction::text",
                        (d,)).fetchone()[0]
    assert lu == courante != "42"


def test_transaction_jamais_modifiee(cx):
    e = lecture_complete(cx)
    refuse(cx, (ERREUR, "modification refusée sur « lecture » : une lecture ne change plus"),
           "UPDATE lecture SET transaction = pg_current_xact_id() WHERE id = %s", (e["lecture"],))


# --- ajouts -------------------------------------------------------------------------------------------------------

def test_ajouts_permis_dans_la_transaction_de_creation(cx):
    """Tout ce qu'une lecture produit s'écrit dans sa transaction, y compris dans un point de reprise, comme le fait
    `enregistrer`."""
    lecture_complete(cx)
    assert all(compte(cx, t) == 1 for t in ("page", "segment", "marque", "cellule", "section", "entree_sommaire",
                                             "renvoi"))
    with cx.transaction():
        l2 = lecture(cx, document(cx, empreinte="b" * 64))
        with cx.transaction():
            p2 = page(cx, l2)
        bloc(cx, p2)
    assert compte(cx, "page") == 2


@pytest.mark.parametrize("table", AJOUTS)
def test_ajout_refuse_apres_coup(cx, table):
    """Dans une transaction suivante, rien ne s'ajoute à une lecture enregistrée."""
    e = lecture_complete(cx)
    avant = compte(cx, table)
    classe, message = close(table)
    with pytest.raises(classe, match=message), cx.transaction():
        AJOUTS[table](cx, e)
    assert compte(cx, table) == avant


@pytest.mark.parametrize("table", AJOUTS)
def test_ajout_refuse_meme_d_une_autre_lecture_en_cours(cx, table):
    """La transaction qui compte est celle de la lecture visée, pas « une transaction qui crée une lecture »."""
    e = lecture_complete(cx)
    classe, message = close(table)
    with pytest.raises(classe, match=message), cx.transaction():
        lecture(cx, document(cx, empreinte="c" * 64))
        AJOUTS[table](cx, e)


def test_ajouts_par_principe_permis_apres_coup(cx):
    """Les signaux, les corrections de rattachement, le journal et les relectures s'ajoutent après coup."""
    e = lecture_complete(cx)
    k = signal(cx, e["lecture"], page_id=e["page"])
    corriger(cx, e["section"], entree_sommaire_id=e["entree_sommaire"])
    retenir(cx, e["document"], e["lecture"])
    relire(cx, k)
    assert [compte(cx, t) for t in ("controle_document", "rattachement", "activation", "relecture")] == [1, 1, 1, 1]


def test_lecture_jamais_retenue_toujours_supprimable(cx):
    e = lecture_complete(cx)
    cx.execute("DELETE FROM lecture WHERE id = %s", (e["lecture"],))
    assert [compte(cx, t) for t in ("lecture", "page", "bloc", "ligne", "renvoi")] == [0, 0, 0, 0, 0]


# --- document -----------------------------------------------------------------------------------------------------

def test_document_jamais_modifie(cx):
    d = document(cx)
    refuse(cx, fige("UPDATE", "document"), "UPDATE document SET nom_fichier = 'autre.pdf' WHERE id = %s", (d,))


def test_document_jamais_vide(cx):
    document(cx)
    refuse(cx, fige("TRUNCATE", "document"), "TRUNCATE document CASCADE")
    assert compte(cx, "document") == 1


def test_document_sans_lecture_supprimable(cx):
    d = document(cx)
    cx.execute("DELETE FROM document WHERE id = %s", (d,))
    assert compte(cx, "document") == 0


def test_document_lu_non_supprimable(cx):
    e = lecture_complete(cx)
    refuse(cx, (psycopg.errors.RestrictViolation, "lecture_document_id_fkey|reponse_outil_document_id_fkey"),
           "DELETE FROM document WHERE id = %s", (e["document"],))


# --- reponse_outil ------------------------------------------------------------------------------------------------

def test_reponse_jamais_modifiee(cx):
    r = reponse(cx, document(cx))
    refuse(cx, fige("UPDATE", "reponse_outil"), "UPDATE reponse_outil SET prix = 1 WHERE id = %s", (r,))


def test_reponse_jamais_supprimee(cx):
    r = reponse(cx, document(cx))
    refuse(cx, fige("DELETE", "reponse_outil"), "DELETE FROM reponse_outil WHERE id = %s", (r,))


def test_reponse_jamais_videe(cx):
    """`TRUNCATE` simple est déjà refusé par PostgreSQL (la clé étrangère de `bloc`) ; `CASCADE` atteint le
    déclencheur."""
    reponse(cx, document(cx))
    with pytest.raises(psycopg.errors.FeatureNotSupported, match="referenced in a foreign key"), cx.transaction():
        cx.execute("TRUNCATE reponse_outil")
    refuse(cx, fige("TRUNCATE", "reponse_outil"), "TRUNCATE reponse_outil CASCADE")
    assert compte(cx, "reponse_outil") == 1


# --- lectures d'avant la 010 --------------------------------------------------------------------------------------

def copier(dossier, jusqu_a, en_plus=()):
    """Les migrations jusqu'à `jusqu_a` (compris), plus des fichiers `(nom, texte)` écrits pour le test."""
    for m in mg.lister(MIGRATIONS):
        if m.chemin.name[:3] <= jusqu_a:
            (dossier / m.chemin.name).write_text(m.chemin.read_text(encoding="utf-8"), encoding="utf-8")
    for nom, texte in en_plus:
        (dossier / nom).write_text(texte, encoding="utf-8")


def test_lectures_d_avant_la_010_closes(base_test, tmp_path):
    copier(tmp_path, "009")
    with pg.ouvrir(base_test) as c:
        mg.migrer(c, tmp_path, rapporter=lambda _: None)
        c.autocommit = True
        with c.transaction():
            ancienne = lecture(c, document(c))
            page(c, ancienne)
        copier(tmp_path, "010")
        assert [m.chemin.name for m in mg.migrer(c, tmp_path, rapporter=lambda _: None)] == ["010_lecture_close.sql"]
        assert c.execute("SELECT transaction::text FROM lecture").fetchall() == [("0",)]
        classe, message = close("page")
        with pytest.raises(classe, match=message), c.transaction():
            page(c, ancienne, numero=2)
        assert c.execute("SELECT column_default FROM information_schema.columns"
                         " WHERE table_name = 'lecture' AND column_name = 'transaction'").fetchone() == (None,)


# --- issue de secours ---------------------------------------------------------------------------------------------

def correction(document_id, faux, bon):
    """Une migration de correction, sur le modèle de SCHEMA.md (« Une lecture ne change plus », issue de secours)."""
    return f"""-- Correction de document.nom_fichier : « {faux} » → « {bon} » ; raison : essai ; décidé par : test.
ALTER TABLE document DISABLE TRIGGER document_fige;
DO $$
DECLARE n integer;
BEGIN
    UPDATE document SET nom_fichier = '{bon}' WHERE id = {document_id} AND nom_fichier = '{faux}';
    GET DIAGNOSTICS n = ROW_COUNT;
    IF n <> 1 THEN
        RAISE EXCEPTION 'correction : % ligne(s) touchée(s), 1 attendue', n;
    END IF;
END $$;
ALTER TABLE document ENABLE TRIGGER document_fige;
"""


def nom(c, d):
    return c.execute("SELECT nom_fichier FROM document WHERE id = %s", (d,)).fetchone()[0]


def test_issue_de_secours_corrige_une_ligne_puis_refige(base_test, tmp_path):
    copier(tmp_path, "010")
    with pg.ouvrir(base_test) as c:
        mg.migrer(c, tmp_path, rapporter=lambda _: None)
        c.autocommit = True
        d = document(c, nom="faux.pdf")
        copier(tmp_path, "010", [("011_correction_essai.sql", correction(d, "faux.pdf", "bon.pdf"))])
        mg.migrer(c, tmp_path, rapporter=lambda _: None)
        assert nom(c, d) == "bon.pdf"
        assert c.execute("SELECT count(*) FROM migration_appliquee WHERE numero = 11").fetchone()[0] == 1
        refuse(c, fige("UPDATE", "document"), "UPDATE document SET nom_fichier = 'encore.pdf' WHERE id = %s", (d,))


def test_issue_de_secours_echoue_si_l_ancienne_valeur_ne_correspond_pas(base_test, tmp_path):
    copier(tmp_path, "010")
    with pg.ouvrir(base_test) as c:
        mg.migrer(c, tmp_path, rapporter=lambda _: None)
        c.autocommit = True
        d = document(c, nom="vrai.pdf")
        copier(tmp_path, "010", [("011_correction_essai.sql", correction(d, "faux.pdf", "bon.pdf"))])
        with pytest.raises(mg.ErreurMigration, match="0 ligne\\(s\\) touchée\\(s\\), 1 attendue"):
            mg.migrer(c, tmp_path, rapporter=lambda _: None)
        assert nom(c, d) == "vrai.pdf"
        assert c.execute("SELECT count(*) FROM migration_appliquee WHERE numero = 11").fetchone()[0] == 0
        refuse(c, fige("UPDATE", "document"), "UPDATE document SET nom_fichier = 'bon.pdf' WHERE id = %s", (d,))
