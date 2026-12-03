"""La forme normalisée des réglages d'un appel à un outil de reconnaissance (bdd/SCHEMA.md, table `reponse_outil`).

Le verrou « ne jamais payer deux fois » compare les réglages dans la base, en `jsonb`. `jsonb` rend égales deux
écritures du même objet (ordre des clés, espaces, `200` et `200.0`), mais pas deux réglages de même sens écrits
autrement. `normaliser_reglages` donne à chacun une seule forme :

- des clés en texte, rangées ; des textes en Unicode NFC (« ç » composé, jamais décomposé) ;
- aucune valeur `None` : une clé est présente avec sa valeur, ou absente ;
- des nombres finis ; des listes à la place des tuples ; rien d'autre que texte, nombre, booléen, liste, objet.

Une valeur impossible à normaliser lève `ReglagesInvalides` plutôt que d'être devinée. La liste des réglages permis
pour chaque outil, et l'écriture de ses valeurs par défaut, viennent avec chaque outil.
"""

from __future__ import annotations

import math
import unicodedata
from typing import Any


class ReglagesInvalides(ValueError):
    pass


def normaliser_reglages(reglages: dict[str, Any]) -> dict[str, Any]:
    """La forme normalisée de `reglages` (un objet). Lève `ReglagesInvalides`."""
    if not isinstance(reglages, dict):
        raise ReglagesInvalides(f"les réglages doivent être un objet, pas {type(reglages).__name__}")
    return _objet(reglages, "réglages")


def _objet(valeur: dict, chemin: str) -> dict[str, Any]:
    sortie = {}
    for cle, v in valeur.items():
        if not isinstance(cle, str):
            raise ReglagesInvalides(f"{chemin} : clé {cle!r} qui n'est pas un texte")
        cle_nfc = unicodedata.normalize("NFC", cle)
        if cle_nfc in sortie:
            raise ReglagesInvalides(f"{chemin} : clé « {cle_nfc} » en double une fois normalisée")
        if v is None:
            continue
        sortie[cle_nfc] = _valeur(v, f"{chemin}.{cle_nfc}")
    return dict(sorted(sortie.items()))


def _valeur(v: Any, chemin: str) -> Any:
    if isinstance(v, bool):
        return v
    if isinstance(v, int):
        return v
    if isinstance(v, float):
        if not math.isfinite(v):
            raise ReglagesInvalides(f"{chemin} : nombre non fini ({v})")
        return v
    if isinstance(v, str):
        return unicodedata.normalize("NFC", v)
    if isinstance(v, dict):
        return _objet(v, chemin)
    if isinstance(v, list | tuple):
        if any(e is None for e in v):
            raise ReglagesInvalides(f"{chemin} : une liste ne peut pas contenir de valeur vide (None)")
        return [_valeur(e, f"{chemin}[{i}]") for i, e in enumerate(v)]
    raise ReglagesInvalides(f"{chemin} : valeur de type {type(v).__name__} (attendu : texte, nombre, booléen, "
                            f"liste ou objet)")
