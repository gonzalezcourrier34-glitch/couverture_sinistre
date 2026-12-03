"""Forme normalisée des réglages d'un appel à un outil (src/couverture/document/reglages.py) : sans base.

Deux réglages de même sens doivent s'écrire pareil, sinon le verrou « ne jamais payer deux fois » ne les reconnaît
pas (bdd/SCHEMA.md, table `reponse_outil`)."""

import json
import math
import unicodedata

import pytest

from couverture.document.reglages import ReglagesInvalides, normaliser_reglages


def test_cles_rangees_et_valeurs_none_retirees():
    n = normaliser_reglages({"orientation": False, "dpi": 200, "langue": None})
    assert n == {"dpi": 200, "orientation": False}
    assert list(n) == ["dpi", "orientation"]


def test_meme_sens_meme_forme():
    """Ordre des clés, tuple ou liste, None ou clé absente : une seule écriture."""
    a = normaliser_reglages({"dpi": 200, "pages": (1, 2), "options": {"b": 1, "a": None, "c": "x"}})
    b = normaliser_reglages({"options": {"c": "x", "b": 1}, "pages": [1, 2], "dpi": 200})
    assert json.dumps(a) == json.dumps(b)


def test_textes_en_nfc():
    decompose = unicodedata.normalize("NFD", "français")
    n = normaliser_reglages({unicodedata.normalize("NFD", "modèle"): decompose, "liste": [decompose]})
    assert n == {"liste": ["français"], "modèle": "français"}
    assert all(unicodedata.is_normalized("NFC", s) for s in (*n, n["modèle"], n["liste"][0]))


def test_deja_normalise_inchange():
    n = normaliser_reglages({"b": [1, 2.5, True, "é"], "a": {"x": 1}})
    assert normaliser_reglages(n) == n and list(normaliser_reglages(n)) == list(n)


def test_booleens_gardes_tels_quels():
    """True n'est pas 1 : jsonb les distingue, et le sens n'est pas le même."""
    assert normaliser_reglages({"a": True, "b": 1}) == {"a": True, "b": 1}
    assert normaliser_reglages({"a": True})["a"] is True


@pytest.mark.parametrize("reglages, attendu", [
    ("dpi=200", "doivent être un objet"),
    ({1: "x"}, "clé 1 qui n'est pas un texte"),
    ({"dpi": math.nan}, "réglages.dpi : nombre non fini"),
    ({"o": {"seuil": math.inf}}, "réglages.o.seuil : nombre non fini"),
    ({"pages": [1, None]}, "réglages.pages : une liste ne peut pas contenir"),
    ({"fichier": b"x"}, "valeur de type bytes"),
    ({"ensemble": {1, 2}}, "valeur de type set"),
    ({"é": 1, unicodedata.normalize("NFD", "é"): 2}, "en double une fois normalisée"),
])
def test_reglages_invalides(reglages, attendu):
    with pytest.raises(ReglagesInvalides, match=attendu):
        normaliser_reglages(reglages)
