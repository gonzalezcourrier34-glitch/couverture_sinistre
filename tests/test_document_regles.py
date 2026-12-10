"""Versionnage des règles de lecture (bdd/SCHEMA.md, décision 36) : empreinte du code, manifeste, archive, garde-fou,
et refus à l'enregistrement d'une lecture faite avec du code non versionné.

Aucune règle réelle n'existe encore : les tests portent sur une règle factice, écrite dans un dossier temporaire."""

import json
import sys
import textwrap

import pytest

from couverture.document.regles import REGLES
from couverture.document.regles import versionnage as vr

REGLE = textwrap.dedent('''\
    """Une règle factice."""
    FICHIERS = ["faux_regles.commun"]


    def decider(bloc):
        return "texte"
    ''')
COMMUN = '"""Code partagé."""\nSEUIL = 0.5\n'


@pytest.fixture
def faux(tmp_path, monkeypatch):
    """Un paquet `faux_regles` (une règle qui dépend d'un module commun), son registre et ses chemins."""
    paquet = tmp_path / "src" / "faux_regles"
    paquet.mkdir(parents=True)
    (paquet / "__init__.py").write_text("", encoding="utf-8")
    (paquet / "aiguillage.py").write_text(REGLE, encoding="utf-8")
    (paquet / "commun.py").write_text(COMMUN, encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path / "src"))
    for nom in [n for n in sys.modules if n.split(".")[0] == "faux_regles"]:   # celui d'un test précédent
        monkeypatch.delitem(sys.modules, nom)
    registre = {"aiguillage": ("faux_regles.aiguillage", "v1")}
    return {"paquet": paquet, "regles": registre, "manifeste": tmp_path / "versions_regles.json",
            "archive": tmp_path / "archive"}


def ecrire(f):
    return vr.ecrire_manifeste(f["regles"], f["manifeste"], f["archive"])


def verifier(f):
    return vr.verifier(f["regles"], vr.lire_manifeste(f["manifeste"]), f["archive"])


def test_manifeste_ecrit_puis_tout_coherent(faux):
    etat = ecrire(faux)
    assert etat["aiguillage"]["version"] == "v1"
    assert etat["aiguillage"]["modules"] == ["faux_regles.aiguillage", "faux_regles.commun"]
    assert json.loads(faux["manifeste"].read_text(encoding="utf-8")) == etat
    assert (faux["archive"] / "aiguillage" / "v1" / "faux_regles.commun.py.txt").read_text(encoding="utf-8") == COMMUN
    assert verifier(faux) == []


@pytest.mark.parametrize("fichier", ["aiguillage.py", "commun.py"])
def test_code_change_sans_version_detecte(faux, fichier):
    """Le module de la règle comme le code partagé qu'il déclare dans FICHIERS."""
    ecrire(faux)
    f = faux["paquet"] / fichier
    f.write_text(f.read_text(encoding="utf-8") + "# changé\n", encoding="utf-8")
    assert any("le code a changé mais pas sa version (v1)" in p for p in verifier(faux))


def test_fins_de_ligne_windows_ignorees(faux):
    ecrire(faux)
    f = faux["paquet"] / "aiguillage.py"
    lf = f.read_bytes().replace(b"\r\n", b"\n")
    f.write_bytes(b"\xef\xbb\xbf" + lf.replace(b"\n", b"\r\n"))
    assert verifier(faux) == []


def test_version_montee_sans_manifeste(faux):
    ecrire(faux)
    (faux["paquet"] / "aiguillage.py").write_text(REGLE + "# v2\n", encoding="utf-8")
    faux["regles"]["aiguillage"] = ("faux_regles.aiguillage", "v2")
    problemes = verifier(faux)
    assert any("manifeste pas à jour" in p for p in problemes)
    assert any("v2 pas archivée" in p for p in problemes)
    ecrire(faux)
    assert verifier(faux) == []
    # L'ancienne version reste archivée, telle qu'elle était.
    assert (faux["archive"] / "aiguillage" / "v1" / "faux_regles.aiguillage.py.txt").read_text(
        encoding="utf-8") == REGLE


def test_archive_jamais_reecrite(faux):
    ecrire(faux)
    archive = faux["archive"] / "aiguillage" / "v1" / "faux_regles.aiguillage.py.txt"
    archive.write_text("retouché à la main\n", encoding="utf-8")
    ecrire(faux)
    assert archive.read_text(encoding="utf-8") == "retouché à la main\n"
    assert any("ne correspond plus" in p for p in verifier(faux))


def test_regle_retiree_du_code(faux):
    ecrire(faux)
    faux["regles"].clear()
    assert verifier(faux) == ["règle aiguillage : dans le manifeste, mais plus dans le code."]


def test_fichiers_obligatoire(faux):
    (faux["paquet"] / "sans.py").write_text("def decider(bloc):\n    return 'texte'\n", encoding="utf-8")
    with pytest.raises(vr.RegleMalDeclaree, match="FICHIERS"):
        vr.empreinte("sans", {"sans": ("faux_regles.sans", "v1")})


# --- refus à l'enregistrement --------------------------------------------------------------------------------------

def lecture_ok(f, noms, methode):
    return vr.verifier_lecture(noms, methode, f["regles"], vr.lire_manifeste(f["manifeste"]))


def test_lecture_avec_regle_versionnee_acceptee(faux):
    ecrire(faux)
    assert lecture_ok(faux, ["aiguillage"], "deux-passes-v1 ; aiguillage v1") == []
    assert lecture_ok(faux, [], "deux-passes-v1") == []


def test_lecture_avec_code_non_versionne_refusee(faux):
    ecrire(faux)
    (faux["paquet"] / "commun.py").write_text(COMMUN + "SEUIL = 0.6\n", encoding="utf-8")
    assert any("non versionné" in p for p in lecture_ok(faux, ["aiguillage"], "aiguillage v1"))


def test_lecture_sans_manifeste_refusee(faux):
    assert any("non versionné" in p for p in lecture_ok(faux, ["aiguillage"], "aiguillage v1"))


def test_lecture_avec_regle_inconnue_refusee(faux):
    ecrire(faux)
    assert lecture_ok(faux, ["controle-x"], "controle-x v1") == [
        "règle controle-x : inconnue (absente de document/regles/__init__.py)"]


@pytest.mark.parametrize("methode", ["deux-passes-v1", "aiguillage v10", "sous-aiguillage v1", "aiguillage v1.2"])
def test_lecture_dont_la_methode_ne_cite_pas_la_regle_refusee(faux, methode):
    ecrire(faux)
    assert any("ne la cite pas" in p for p in lecture_ok(faux, ["aiguillage"], methode))


# --- les règles du projet (garde-fou de la CI) ---------------------------------------------------------------------

def test_manifeste_des_regles_a_jour():
    """Si ce test échoue : augmenter la version de la règle dans document/regles/__init__.py, puis
    `couverture versions --manifeste`."""
    assert vr.verifier() == []


def test_registre_et_manifeste_concordent():
    assert set(vr.lire_manifeste()) == set(REGLES)
