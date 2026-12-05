from pathlib import Path

p = Path("tests/test_document_controle.py")
t = p.read_text(encoding="utf-8")


def rep(ancien, nouveau, n=1):
    global t
    assert t.count(ancien) == n, (t.count(ancien), ancien)
    t = t.replace(ancien, nouveau)


rep("""import math

import pytest

from couverture.document.controle import (SEUIL_IMAGE_PLEINE_PAGE, comparer_au_document, controler, indice,
                                          nettoyer_metadonnee)
from couverture.document.modele import BlocLu, CelluleLue, LectureLue, LigneLue, PageLue, Rectangle, SegmentLu
""", """import math
from decimal import Decimal

import pytest

from couverture.document.controle import comparer_au_document, controler, controler_reponse, nettoyer_metadonnee
from couverture.document.modele import (BlocLu, CelluleLue, LectureLue, LigneLue, MarqueLue, PageLue, Rectangle,
                                        ReponseOutilLue, SegmentLu)
""")

rep("""def bloc_texte(*lignes, zone="corps"):
    return BlocLu("texte", zone, Rectangle(56.7, 100, 538.6, 200), lignes=list(lignes) or [ligne()])


def tableau(*cellules):
    return BlocLu("tableau", "corps", Rectangle(56.7, 300, 538.6, 360), cellules=list(cellules) or [""",
    """def bloc(type_bloc, rect, source="natif", outil="pymupdf", version="2.2", **champs):
    \"\"\"Un bloc de test lu par PyMuPDF dans le texte natif (aucune source pour une image).\"\"\"
    return BlocLu(type_bloc, champs.pop("zone", "corps"), rect, outil=outil, version_outil=version,
                  source_texte=None if type_bloc == "image" else source, **champs)


def bloc_texte(*lignes, zone="corps", source="natif"):
    return bloc("texte", Rectangle(56.7, 100, 538.6, 200), source, zone=zone, lignes=list(lignes) or [ligne()])


def tableau(*cellules):
    return bloc("tableau", Rectangle(56.7, 300, 538.6, 360), cellules=list(cellules) or [""")

rep("""def page(numero=1, *blocs, invisibles=0):
    return PageLue(numero, L, H, caracteres_invisibles=invisibles, blocs=list(blocs) or [bloc_texte(), tableau()])""",
    """def page(numero=1, *blocs):
    return PageLue(numero, L, H, blocs=list(blocs) or [bloc_texte(), tableau()])""")

rep("""    sans = lecture(page(1, BlocLu("texte", "corps", Rectangle(56.7, 100, 538.6, 200), lignes=[ligne(segments=[])])),""",
    """    sans = lecture(page(1, bloc_texte(ligne(segments=[]))),""")
rep("""    b = BlocLu("image", "corps", rect)""", """    b = bloc("image", rect)""")
rep("""    b = BlocLu("image", "corps", Rectangle(56.7, 100, 538.6, 200), lignes=[ligne()])""",
    """    b = bloc("image", Rectangle(56.7, 100, 538.6, 200), lignes=[ligne()])""")

debut = t.index("# --- PDF natifs seulement (décision 27)")
fin = t.index("# --- métadonnées et document déjà enregistré")
t = t[:debut] + (Path(__file__).parent / "nouveaux_tests.py").read_text(encoding="utf-8") + t[fin:]

rep("""def test_indice_ignore_les_valeurs_vides():
    assert indice(lecture(producteur="  ", createur=None)) == ""


""", "")
rep("""    lect = lecture(page(1, bloc_texte(ligne(" ", segments=[]))), page(3, invisibles=2), nb_pages=3)
    a = anomalies(lect)
    assert len(a) == 4, a   # ligne vide, puis segments manquants, page mal numérotée, texte invisible""",
    """    lect = lecture(page(1, bloc_texte(ligne(" ", segments=[]))), page(3, bloc_texte(source="scan")), nb_pages=3)
    a = anomalies(lect)
    assert len(a) == 4, a   # ligne vide, puis segments manquants, page mal numérotée, source inconnue""")
p.write_text(t, encoding="utf-8", newline="\n")
print("ok")
