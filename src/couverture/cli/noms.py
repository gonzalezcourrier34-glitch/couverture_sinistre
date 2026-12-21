"""`couverture noms` : cherche les vrais noms d'assureurs dans des fichiers, sans jamais les afficher (erreur n° 57).

La liste est la liste privée de l'anonymisation (`COUVERTURE_NOMS`, sinon `<donnees>/contrats/noms.prive.json`) :
chaque motif propre à un contrat, plus les formes de sa clé « detecter ». La sortie ne donne que l'identifiant anonyme
du contrat et les numéros de ligne. Code de sortie : 0 rien trouvé, 1 trouvé, 2 impossible de conclure.
"""

from __future__ import annotations

import json
from pathlib import Path

from ..contrat import anonymisation
from ..contrat.base import Base


def ajouter(sous) -> None:
    """Déclare la commande « noms » et ses options."""
    p = sous.add_parser("noms", help="Cherche les vrais noms d'assureurs dans des fichiers, sans les afficher")
    p.add_argument("fichiers", nargs="+", help="Fichiers texte à examiner (lus en UTF-8)")
    p.set_defaults(executer=executer)


def executer(a, base: Base, donnees: Path) -> int:
    """Compile la liste privée, examine chaque fichier, affiche les contrats et les lignes touchés."""
    chemin = anonymisation.chemin_noms(donnees / "contrats")
    if not chemin.exists():
        print("Impossible de conclure : la liste privée des noms est absente.")
        return 2
    try:
        dets = anonymisation.detecteurs(json.loads(chemin.read_text(encoding="utf-8")))
    except json.JSONDecodeError:
        print("Impossible de conclure : la liste privée des noms n'est pas un JSON lisible.")
        return 2
    except anonymisation.ListeInvalide as e:
        print(f"Impossible de conclure : {e}.")
        return 2
    contrats = {c for c, _ in dets}
    print(f"{len(dets)} motifs cherchés, {len(contrats)} contrats")
    code = 0
    for f in a.fichiers:
        try:
            texte = Path(f).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            print(f"Impossible de conclure sur {f} : {type(e).__name__} (fichier absent ou pas en UTF-8).")
            code = 2
            continue
        trouve = anonymisation.chercher(texte, dets)
        if trouve:
            n = sum(len(lignes) for lignes in trouve.values())
            detail = " ; ".join(f"{c} : lignes {', '.join(map(str, lignes))}" for c, lignes in trouve.items())
            print(f"TROUVÉ dans {f} : {n} ligne(s) ({detail})")
            code = max(code, 1)
    print("fin")
    return code
