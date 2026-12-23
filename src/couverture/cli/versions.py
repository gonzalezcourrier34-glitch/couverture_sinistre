"""`couverture versions` : les règles de lecture versionnées (le garde-fou de la CI)."""

from __future__ import annotations

from pathlib import Path

from ..document.regles import versionnage


def ajouter(sous) -> None:
    """Déclare la commande « versions » et ses options."""
    p = sous.add_parser("versions", help="Versions des règles de lecture : vérifier, ou réécrire le manifeste")
    p.add_argument("--manifeste", action="store_true",
                   help="Réécrire config/versions_regles.json (et archiver le code dans docs/regles/)")
    p.set_defaults(executer=executer)


def _afficher(etat: dict) -> None:
    for nom, info in etat.items():
        print(f"{nom:<32} {info['version']:<8} {info['empreinte']}")


def executer(a, donnees: Path) -> int:
    """Affiche la version et l'empreinte de chaque règle de lecture, et signale les écarts avec le manifeste ;
    `--manifeste` le réécrit."""
    if a.manifeste:
        _afficher(versionnage.ecrire_manifeste())
        print(f"Manifeste écrit : {versionnage.MANIFESTE}")
        return 0
    problemes = versionnage.verifier()
    regles = versionnage.etat_actuel()
    if regles:
        print("Règles de lecture :")
        _afficher(regles)
    else:
        print("Règles de lecture : aucune pour l'instant.")
    for p_ in problemes:
        print(f"! {p_}")
    return 1 if problemes else 0
