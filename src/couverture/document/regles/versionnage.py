"""Versionnage des règles de lecture (bdd/SCHEMA.md, décision 36) : empreinte du code, manifeste, archive, garde-fou.

Sur le modèle des consignes de la v4 (`couverture/consignes.py`, retiré avec elle : étiquette `v4-finale`), avec deux
différences voulues :

- **le code, pas un texte** : l'empreinte est celle des fichiers Python de la règle (son module et ses `FICHIERS`),
  lus sur le disque, sans BOM et avec des fins de ligne LF, comme les migrations : un fichier réenregistré sous
  Windows n'est pas pris pour une modification ;
- **un refus à l'enregistrement** (`verifier_lecture`) : une lecture faite avec du code qui ne correspond pas au
  manifeste n'est pas écrite dans la base. Le commit seul ne suffirait pas : un essai peut tourner sur du code non
  commité.

Les fonctions prennent leurs chemins et leur registre en paramètres (pour les tests) ; laissés vides, ce sont ceux
du projet, lus au moment de l'appel.
"""

from __future__ import annotations

import hashlib
import importlib
import importlib.util
import json
import re
from pathlib import Path

from ...migrations import texte_normalise
from . import REGLES as _REGLES

RACINE = Path(__file__).resolve().parents[4]
MANIFESTE = RACINE / "config" / "versions_regles.json"
ARCHIVE = RACINE / "docs" / "regles"


class RegleMalDeclaree(Exception):
    pass


def _registre(regles: dict | None) -> dict[str, tuple[str, str]]:
    return _REGLES if regles is None else regles


def modules(nom: str, regles: dict | None = None) -> list[str]:
    """Les modules qui font la règle : le sien d'abord, puis ses `FICHIERS`, dans l'ordre déclaré."""
    module, _ = _registre(regles)[nom]
    m = importlib.import_module(module)
    if not hasattr(m, "FICHIERS"):
        raise RegleMalDeclaree(f"{nom} : le module {module} ne déclare pas FICHIERS (liste vide s'il n'en a pas).")
    return [module, *m.FICHIERS]


def _fichier(module: str) -> Path:
    spec = importlib.util.find_spec(module)
    if spec is None or spec.origin is None:
        raise RegleMalDeclaree(f"module introuvable : {module}")
    return Path(spec.origin)


def contenus(nom: str, regles: dict | None = None) -> list[tuple[str, str]]:
    """(module, code normalisé) de chaque fichier de la règle, dans l'ordre de `modules`."""
    return [(m, texte_normalise(_fichier(m).read_bytes())) for m in modules(nom, regles)]


def empreinte(nom: str, regles: dict | None = None) -> str:
    """L'empreinte courte du code de la règle (16 caractères de SHA-256) : nom et code de chaque fichier."""
    h = hashlib.sha256()
    for module, code in contenus(nom, regles):
        h.update(module.encode("utf-8") + b"\0" + code.encode("utf-8") + b"\0")
    return h.hexdigest()[:16]


def etat_actuel(regles: dict | None = None) -> dict[str, dict]:
    """Pour chaque règle : sa version déclarée, l'empreinte de son code actuel et ses modules."""
    return {nom: {"version": version, "empreinte": empreinte(nom, regles), "modules": modules(nom, regles)}
            for nom, (_, version) in sorted(_registre(regles).items())}


def lire_manifeste(chemin: Path | None = None) -> dict:
    """Le manifeste enregistré ; vide s'il n'existe pas."""
    chemin = MANIFESTE if chemin is None else chemin
    return json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else {}


def archive(nom: str, version: str, module: str, dossier: Path | None = None) -> Path:
    """Le fichier d'archive d'un module d'une version d'une règle : `<règle>/<version>/<module>.py.txt`. L'extension
    `.txt` empêche de l'importer ou de le vérifier comme du code en service."""
    return (ARCHIVE if dossier is None else dossier) / nom / version / f"{module}.py.txt"


def archiver(regles: dict | None = None, dossier: Path | None = None) -> list[Path]:
    """Écrit le code de chaque version en service qui n'est pas encore archivée ; jamais de réécriture."""
    ecrits = []
    for nom, (_, version) in _registre(regles).items():
        for module, code in contenus(nom, regles):
            f = archive(nom, version, module, dossier)
            if not f.exists():
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(code, encoding="utf-8", newline="\n")
                ecrits.append(f)
    return ecrits


def ecrire_manifeste(regles: dict | None = None, chemin: Path | None = None, dossier: Path | None = None) -> dict:
    """Archive le code actuel, puis réécrit le manifeste ; rend l'état écrit."""
    chemin = MANIFESTE if chemin is None else chemin
    archiver(regles, dossier)
    etat = etat_actuel(regles)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(etat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return etat


def verifier(regles: dict | None = None, manifeste: dict | None = None, dossier: Path | None = None) -> list[str]:
    """Problèmes entre le code des règles, le manifeste et l'archive. Vide si tout est cohérent."""
    manifeste = lire_manifeste() if manifeste is None else manifeste
    problemes = []
    for nom, actuel in etat_actuel(regles).items():
        connu = manifeste.get(nom)
        if connu is None:
            problemes.append(f"règle {nom} : absente du manifeste (lancer `couverture versions --manifeste`).")
        elif actuel["empreinte"] != connu["empreinte"] and actuel["version"] == connu["version"]:
            problemes.append(f"règle {nom} : le code a changé mais pas sa version ({actuel['version']}). "
                             f"Augmenter la version dans document/regles/__init__.py.")
        elif actuel != connu:
            problemes.append(f"règle {nom} : manifeste pas à jour (lancer `couverture versions --manifeste`).")
        for module, code in contenus(nom, regles):
            f = archive(nom, actuel["version"], module, dossier)
            if not f.exists():
                problemes.append(f"règle {nom} : {actuel['version']} pas archivée ({module}) "
                                 f"(lancer `couverture versions --manifeste`).")
            elif texte_normalise(f.read_bytes()) != code:
                problemes.append(f"règle {nom} : le code archivé de {actuel['version']} ne correspond plus ({module}). "
                                 f"Une version archivée ne change pas : augmenter la version.")
    for nom in set(manifeste) - set(_registre(regles)):
        problemes.append(f"règle {nom} : dans le manifeste, mais plus dans le code.")
    return problemes


def verifier_lecture(noms: list[str], methode: str, regles: dict | None = None,
                     manifeste: dict | None = None) -> list[str]:
    """Pourquoi une lecture faite avec les règles `noms` ne peut pas être enregistrée ; vide si elle le peut.

    Chaque règle doit être enregistrée, son code doit correspondre au manifeste (même version, même empreinte), et
    `methode` doit la citer avec sa version (« aiguillage v2 »)."""
    registre = _registre(regles)
    manifeste = lire_manifeste() if manifeste is None else manifeste
    problemes = []
    for nom in noms:
        if nom not in registre:
            problemes.append(f"règle {nom} : inconnue (absente de document/regles/__init__.py)")
            continue
        version = registre[nom][1]
        connu = manifeste.get(nom)
        if connu is None or connu["version"] != version or connu["empreinte"] != empreinte(nom, regles):
            problemes.append(f"règle {nom} {version} : le code ne correspond pas au manifeste ; une lecture faite avec "
                             f"du code non versionné n'est pas enregistrée (augmenter la version, puis "
                             f"`couverture versions --manifeste`)")
        elif not re.search(rf"(?<![\w-]){re.escape(nom)} {re.escape(version)}(?![\w.])", methode):
            problemes.append(f"règle {nom} {version} : la méthode de la lecture ne la cite pas (« {nom} {version} »)")
    return problemes
