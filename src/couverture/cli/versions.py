"""`couverture versions` : les consignes et les règles de lecture versionnées (le garde-fou de la CI)."""

from __future__ import annotations

from pathlib import Path

from .. import consignes
from ..contrat.base import Base
from ..document.regles import versionnage


def ajouter(sous) -> None:
    """Déclare la commande « versions » et ses options."""
    p = sous.add_parser("versions", help="Versions des consignes et des règles de lecture : vérifier, ou réécrire "
                                         "les manifestes")
    p.add_argument("--manifeste", action="store_true",
                   help="Réécrire config/versions_consignes.json et config/versions_regles.json (et archiver)")
    p.set_defaults(executer=executer)


def _afficher(etat: dict) -> None:
    for nom, info in etat.items():
        print(f"{nom:<32} {info['version']:<8} {info['empreinte']}")


def executer(a, base: Base, donnees: Path) -> int:
    """Affiche la version et l'empreinte de chaque consigne et de chaque règle de lecture, et signale les écarts avec
    les manifestes ; `--manifeste` les réécrit."""
    if a.manifeste:
        _afficher(consignes.ecrire_manifeste())
        print(f"Manifeste écrit : {consignes.MANIFESTE}")
        _afficher(versionnage.ecrire_manifeste())
        print(f"Manifeste écrit : {versionnage.MANIFESTE}")
        return 0
    problemes = consignes.verifier() + versionnage.verifier()
    _afficher(consignes.etat_actuel())
    regles = versionnage.etat_actuel()
    if regles:
        print("Règles de lecture :")
        _afficher(regles)
    else:
        print("Règles de lecture : aucune pour l'instant.")
    for p_ in problemes:
        print(f"! {p_}")
    return 1 if problemes else 0
