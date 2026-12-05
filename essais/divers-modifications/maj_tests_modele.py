from pathlib import Path

t = None


def rep(ancien, nouveau):
    global t
    assert t.count(ancien) == 1, (t.count(ancien), ancien)
    t = t.replace(ancien, nouveau)


# --- modèle ---
p = Path("tests/test_document_modele.py")
t = p.read_text(encoding="utf-8")
rep("""from couverture.document.modele import (BlocLu, CelluleLue, LectureLue, LigneLue, PageLue, Rectangle,
                                        SegmentLu)

R = Rectangle(56.7, 118.2, 512.3, 129.8)
""", """from couverture.document.modele import (BlocLu, CelluleLue, LectureLue, LigneLue, MarqueLue, PageLue, Rectangle,
                                        SegmentLu)

R = Rectangle(56.7, 118.2, 512.3, 129.8)
PYMUPDF = {"outil": "pymupdf", "version_outil": "2.2", "source_texte": "natif"}
""")
rep("""    tableau = BlocLu("tableau", "corps", Rectangle(56.7, 300, 538.6, 360), cellules=[""",
    """    tableau = BlocLu("tableau", "corps", Rectangle(56.7, 300, 538.6, 360), **PYMUPDF, cellules=[""")
rep("""    page1 = PageLue(1, 595.28, 841.89, caracteres_invisibles=0, blocs=[
        BlocLu("texte", "en_tete", Rectangle(56.7, 20, 538.6, 32), lignes=[LigneLue("Conditions générales", R)]),
        BlocLu("texte", "corps", Rectangle(56.7, 118.2, 538.6, 142), lignes=[ligne, LigneLue("résul-", R)]),""",
    """    page1 = PageLue(1, 595.28, 841.89, blocs=[
        BlocLu("texte", "en_tete", Rectangle(56.7, 20, 538.6, 32), [LigneLue("Conditions générales", R)], **PYMUPDF),
        BlocLu("texte", "corps", Rectangle(56.7, 118.2, 538.6, 142), [ligne, LigneLue("résul-", R)], **PYMUPDF),""")
rep("""pages=[page1, PageLue(2, 595.28, 841.89, caracteres_invisibles=0, rotation=90)])""",
    """pages=[page1, PageLue(2, 595.28, 841.89, rotation=90)])""")
rep("""    page = PageLue(3, 595.28, 841.89, caracteres_invisibles=0)
    cellule = CelluleLue(1, 1, "", R)
    assert (page.rotation, page.blocs) == (0, [])""",
    """    page = PageLue(3, 595.28, 841.89)
    cellule = CelluleLue(1, 1, "", R)
    bloc = BlocLu("image", "corps", R, outil="pymupdf", version_outil="2.2", source_texte=None)
    assert (page.rotation, page.blocs) == (0, [])
    assert (bloc.lignes, bloc.cellules, bloc.reponse) == ([], [], None)
    assert (LigneLue("x", R).marques, MarqueLue(0, 1, "gras").niveau) == ([], None)""")
rep("""@pytest.mark.parametrize("classe, champs", [
    (PageLue, {"numero": 1, "largeur": 595.28, "hauteur": 841.89}),
    (LectureLue, {"outil": "o", "version_outil": "1", "methode": "m", "nb_pages_document": 1, "chiffre": False}),
])
def test_les_mesures_du_controle_natif_sont_obligatoires(classe, champs):
    \"\"\"Un lecteur ne peut pas oublier de mesurer : caractères invisibles, producteur, créateur, protection.\"\"\"""",
    """@pytest.mark.parametrize("classe, champs", [
    (LectureLue, {"outil": "o", "version_outil": "1", "methode": "m", "nb_pages_document": 1, "chiffre": False}),
    (BlocLu, {"type_bloc": "texte", "zone": "corps", "rectangle": R, "outil": "pymupdf", "version_outil": "2.2"}),
])
def test_ce_que_le_lecteur_doit_dire_est_obligatoire(classe, champs):
    \"\"\"Un lecteur ne peut pas oublier : producteur, créateur, protection ; la source du texte de chaque bloc.\"\"\"""")
rep("""    a, b = BlocLu("texte", "corps", R), BlocLu("texte", "corps", R)""",
    """    a, b = BlocLu("texte", "corps", R, **PYMUPDF), BlocLu("texte", "corps", R, **PYMUPDF)""")
rep("""    assert modules <= {"__future__", "dataclasses", "typing"}""",
    """    assert modules <= {"__future__", "dataclasses", "decimal", "typing"}""")
p.write_text(t, encoding="utf-8", newline="\n")

# --- enregistrement ---
p = Path("tests/test_document_enregistrement.py")
t = p.read_text(encoding="utf-8")
rep("""from test_document_controle import bloc_texte, case, ligne, lecture, page, seg, tableau""",
    """from test_document_controle import bloc, bloc_texte, case, image, ligne, lecture, page, reconnu, seg, tableau""")
rep("""    # Provisoire (décision 28, migration 007) : chaque bloc reçoit l'outil de la lecture et la source `natif`.
    assert cx.execute("SELECT DISTINCT outil, version_outil, source_texte FROM bloc").fetchall() == [
        ("pdfplumber", "0.11.4", "natif")]
""", """    # Chaque bloc garde l'outil qui l'a lu et la source de son texte (décision 28).
    assert cx.execute("SELECT DISTINCT outil, version_outil, source_texte FROM bloc").fetchall() == [
        ("pymupdf", "2.2", "natif")]


def test_outil_et_source_de_chaque_bloc(base_migree, fichier):
    \"\"\"Une image (sans source), un bloc de texte invisible lu par un autre outil : chacun garde les siens.\"\"\"
    invisible = bloc("texte", bloc_texte().rectangle, "invisible", outil="autre", version="1.0",
                     lignes=[ligne(segments=[])])
    enregistrer(base_migree, fichier, lecture(page(1, image(0.2), invisible), nb_pages=1))
    assert base_migree.execute("SELECT ordre, type_bloc, outil, version_outil, source_texte FROM bloc"
                               " ORDER BY ordre").fetchall() == [(1, "image", "pymupdf", "2.2", None),
                                                                 (2, "texte", "autre", "1.0", "invisible")]


def test_bloc_reconnu_pas_encore_enregistrable(base_migree, fichier):
    \"\"\"Les réponses d'outil et les marques attendent la migration 008 : refusées clairement, rien d'écrit.\"\"\"
    with pytest.raises(LectureRefusee, match="migration 008"):
        enregistrer(base_migree, fichier, lecture(page(1, reconnu()), nb_pages=1))
    assert compter(base_migree, *TOUTES) == (0,) * len(TOUTES)
""")
rep("""    from couverture.document.modele import BlocLu, Rectangle
    b = BlocLu("texte", "corps", Rectangle(56.7, 100, 538.6, 200), lignes=[ligne(segments=[])])
    enregistrer(""", """    b = bloc_texte(ligne(segments=[]))
    enregistrer(""")
rep("""    fautive = lecture(page(1, invisibles=40), page(3), nb_pages=3)
    with pytest.raises(LectureRefusee) as refus:
        enregistrer(base_migree, fichier, fautive)
    assert [str(c) for c in refus.value.constats] == [
        "page 1 : texte invisible (40 caractères), PDF scanné ? (PDF fabriqué par « Adobe PDF Library 17.0 »)",
""", """    fautive = lecture(page(1, bloc_texte(source="scan")), page(3), nb_pages=3)
    with pytest.raises(LectureRefusee) as refus:
        enregistrer(base_migree, fichier, fautive)
    assert [str(c) for c in refus.value.constats] == [
        "page 1, bloc 1 : source du texte inconnue « scan » (attendu : natif, invisible ou reconnu)",
""")
p.write_text(t, encoding="utf-8", newline="\n")
print("ok")
