"""`couverture cascade` : la cascade de 7.262 calculée sur deux bilans de `couverture juger`, sans appel au modèle.

  couverture cascade --paire data/debug/juger_bilan_<contrat>_sept_mistral-medium-2604.json \\
                             data/debug/juger_bilan_<contrat>_sept_mistral-large-latest_v4.json   [--paire …]
"""

from __future__ import annotations

from pathlib import Path

from ..contrat.base import Base
from ..mesure import cascade


def ajouter(sous) -> None:
    """Déclare la commande « cascade » et ses options."""
    p = sous.add_parser("cascade", help="La cascade modèle rapide puis grand modèle, d'après deux bilans (7.262)")
    p.add_argument("--paire", nargs=2, action="append", required=True, metavar=("RAPIDE", "LENT"),
                   help="Le bilan du modèle rapide puis celui du grand modèle, sur le même jeu ; répétable")
    p.set_defaults(executer=executer)


def executer(a, base: Base, donnees: Path) -> int:
    """Une ligne par paire, puis l'ensemble."""
    tous = cascade.Cascade()
    for rapide, lent in a.paire:
        c = cascade.combiner(cascade.lire(rapide), cascade.lire(lent))
        print(Path(rapide).name)
        for ligne in c.resume():
            print(f"  {ligne}")
        tous.choix += c.choix
        tous.absents += c.absents
    if len(a.paire) > 1:
        print("Ensemble")
        for ligne in tous.resume():
            print(f"  {ligne}")
    return 0
