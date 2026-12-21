"""Anonymisation du texte des contrats, à l'ingestion (DEMARCHE 7.160).

Le dépôt nomme les assureurs « A », « B », « C », « D » ; le texte de leurs conditions générales, lui, les nomme
en toutes lettres, avec leur assisteur, leur adresse et leurs numéros d'immatriculation. Ce texte est ce que
l'écran et la fiche citent. Une liste privée (`<donnees>/contrats/noms.prive.json`, jamais versionnée : elle
contient les vrais noms) dit, par contrat, ce qu'il faut remplacer et par quoi ; les courriels, les sites et les
numéros de téléphone le sont pour tout contrat qui figure dans la liste.

    {"assureur-x-habitation-2025": [{"motif": "Nom de l'assureur", "par": "Assureur X"},
                                    {"motif": "TVA LU [\\\\d ]+", "par": "TVA [numéro]", "regex": true}]}

Les motifs sont appliqués dans l'ordre de la liste (le plus long d'abord). Sans cette liste, rien n'est changé.

Ce que l'anonymisation ne fait pas : le texte reste celui de l'assureur, reconnaissable par qui le connaît ou le
cherche. Elle retire les noms, elle ne rend pas le texte publiable.
"""

from __future__ import annotations

import bisect
import hashlib
import json
import os
import re
from pathlib import Path

FICHIER = "noms.prive.json"
GENERIQUES = [
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[courriel]"),
    (re.compile(r"(?:https?://\s?(?:www\.)?|www\.)[^\s,;)»]+[^\s,;)».]"), "[site]"),
    # Téléphones : international (+33 1 40 25 50 01, (+352) 44 24 24 - 1) ou national français (01 40 25 50 01,
    # 0 969 327 326). Pas les montants : ils n'ont ni « + » ni « 0 » en tête suivi de groupes de chiffres.
    (re.compile(r"\(?\+ ?\d{2,3}\)?(?:[ .]?\d{1,3}){3,5}(?: - \d\b)?"), "[téléphone]"),
    (re.compile(r"\b0 ?\d(?:[ .]\d{2,3}){3,4}\b\*?"), "[téléphone]"),
]


def chemin_noms(dossier_contrats: Path) -> Path:
    """Où se trouve la liste privée des noms à masquer : `COUVERTURE_NOMS`, sinon le fichier privé à côté des contrats."""
    return Path(os.environ.get("COUVERTURE_NOMS") or Path(dossier_contrats) / FICHIER)


def charger_noms(dossier_contrats: Path) -> dict:
    """La liste privée, par contrat ; vide si le fichier n'existe pas (rien n'est alors masqué)."""
    f = chemin_noms(dossier_contrats)
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def _compiler(entree: dict, options: int = 0) -> re.Pattern:
    """Un motif de la liste, compilé. « regex » : tel quel ; sinon mot pour mot, et chaque espace accepte tout blanc
    (un nom coupé par une fin de ligne est le même nom)."""
    motif = entree["motif"]
    if not entree.get("regex"):
        motif = r"\s+".join(re.escape(m) for m in motif.split())
    return re.compile(motif, options)


def motifs(noms: dict, contrat_id: str) -> list[tuple[re.Pattern, str]]:
    """Les remplacements d'un contrat ; vide s'il n'est pas dans la liste. Un motif littéral accepte tout
    blanc là où il a une espace : un nom coupé par une fin de ligne est le même nom."""
    entrees = list(noms.get(contrat_id) or [])
    if not entrees:
        return []
    regles = [(_compiler(e), e["par"]) for e in entrees + list(noms.get("*") or [])]
    # Les courriels et les sites d'abord : ils contiennent les noms, et un nom masqué au milieu les couperait.
    return GENERIQUES + regles


# --- Détection : retrouver un vrai nom laissé dans un fichier, sans jamais l'afficher (erreur n° 57) ------------------

DETECTER = "detecter"  # clé de la liste privée : des formes simples par contrat, cherchées en plus des motifs


class ListeInvalide(ValueError):
    """La liste privée ne permet pas de conclure. Le message ne cite jamais un motif : seulement un contrat et un rang."""


def detecteurs(noms: dict) -> list[tuple[str, re.Pattern]]:
    """Ce que cherche un contrôle : chaque motif propre à un contrat (noms, adresses, immatriculations : ils identifient
    l'assureur), plus les formes de « detecter », cherchées comme mots entiers. Ne sont pas cherchés : les motifs
    communs à tous (« * ») et les motifs génériques du code (courriels, sites, téléphones).

    La casse : un motif de contrat est compilé comme pour le masquage, avec la casse telle qu'il l'écrit (un `(?i)` dans
    le motif le rend insensible) : la détection voit ce que le masquage voit. Une forme de « detecter » est cherchée
    sans tenir compte de la casse, sauf si elle est marquée `{"forme": "…", "casse": true}` : c'est le cas d'un nom qui
    est aussi un mot courant, que seule sa majuscule distingue. Rend (contrat, motif compilé) : jamais le texte d'un
    motif."""
    sortie = []
    for contrat, entrees in noms.items():
        if contrat in ("*", DETECTER) or contrat.startswith("_"):
            continue
        if not isinstance(entrees, list):
            raise ListeInvalide(f"{contrat} : une liste de motifs est attendue")
        for rang, e in enumerate(entrees, 1):
            try:
                sortie.append((contrat, _compiler(e)))
            except (KeyError, TypeError, AttributeError, re.error):
                raise ListeInvalide(f"{contrat}, motif n° {rang} : illisible") from None
    formes = noms.get(DETECTER) or {}
    if not isinstance(formes, dict):
        raise ListeInvalide(f"« {DETECTER} » : un objet (contrat → liste de formes) est attendu")
    for contrat, liste in formes.items():
        if not isinstance(liste, list):
            raise ListeInvalide(f"{DETECTER}, {contrat} : une liste de formes est attendue")
        for rang, forme in enumerate(liste, 1):
            texte, casse = _forme(forme)
            if texte is None:
                raise ListeInvalide(f"{DETECTER}, {contrat}, forme n° {rang} : vide ou illisible")
            mot = r"\s+".join(re.escape(m) for m in texte.split())
            sortie.append((contrat, re.compile(rf"(?<!\w){mot}(?!\w)", 0 if casse else re.IGNORECASE)))
    if not sortie:
        raise ListeInvalide("aucun motif à chercher : la liste est vide")
    return sortie


def _forme(forme) -> tuple[str | None, bool]:
    """Une forme de « detecter » : une chaîne (casse ignorée) ou {"forme": "…", "casse": true|false}. (None, …) si
    elle est vide ou mal écrite."""
    if isinstance(forme, str):
        return (forme if forme.strip() else None), False
    if isinstance(forme, dict) and set(forme) <= {"forme", "casse"} and isinstance(forme.get("forme"), str) \
            and forme["forme"].strip() and isinstance(forme.get("casse", False), bool):
        return forme["forme"], forme.get("casse", False)
    return None, False


def chercher(texte: str, dets: list[tuple[str, re.Pattern]]) -> dict[str, list[int]]:
    """Par contrat, les numéros des lignes (à partir de 1) où un motif est trouvé ; vide si rien. Jamais le texte."""
    debuts = [0] + [i + 1 for i, c in enumerate(texte) if c == "\n"]
    trouve: dict[str, set[int]] = {}
    for contrat, motif in dets:
        for m in motif.finditer(texte):
            ligne = _ligne(debuts, m.start())
            trouve.setdefault(contrat, set()).add(ligne)
    return {c: sorted(lignes) for c, lignes in sorted(trouve.items())}


def _ligne(debuts: list[int], position: int) -> int:
    return bisect.bisect_right(debuts, position)


def empreinte(noms: dict, contrat_id: str) -> str:
    """Entre dans l'empreinte du contrat : changer la liste relance son ingestion."""
    entrees = [noms.get(contrat_id) or [], noms.get("*") or []] if noms.get(contrat_id) else []
    return hashlib.sha256(json.dumps(entrees, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:8] if entrees else ""


def masquer(texte: str, regles: list[tuple[re.Pattern, str]]) -> tuple[str, int]:
    """Applique les remplacements dans l'ordre ; rend le texte masqué et le nombre de remplacements faits."""
    total = 0
    for motif, par in regles:
        texte, n = motif.subn(par, texte)
        total += n
    return texte, total


def masquer_clauses(clauses: list, regles: list[tuple[re.Pattern, str]]) -> int:
    """Masque le texte, le titre et le chemin de chaque clause, en place. Rend le nombre de remplacements."""
    total = 0
    if not regles:
        return 0
    for c in clauses:
        c.texte, n1 = masquer(c.texte, regles)
        c.titre, n2 = masquer(c.titre, regles)
        chemin = [masquer(x, regles) for x in c.chemin]
        c.chemin = [x for x, _ in chemin]
        total += n1 + n2 + sum(n for _, n in chemin)
    return total
