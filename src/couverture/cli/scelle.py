"""`couverture scelle` : les empreintes du jeu de test scellé, calculées et vérifiées par Stéphane seul.

Le dossier scellé n'est jamais ouvert par Claude (`CLAUDE.md`) : Stéphane lance cette commande lui-même. Elle lit les
octets de chaque PDF du dossier (sans sous-dossier) pour en calculer le SHA-256, sans jamais ouvrir le fichier comme
un PDF : aucune bibliothèque PDF, donc aucun nombre de pages, aucun texte (définition de « jamais vu » :
`docs/FEUILLE_DE_ROUTE.md`). Le manifeste ne garde que le nom, l'empreinte, la taille et le groupe de chaque fichier
(« groupe neuf », ou « groupe connu » pour une autre édition d'un assureur déjà présent), triés par nom et sans
date : les mêmes fichiers donnent le même manifeste, octet pour octet. Un nom de fichier qui contient un vrai nom
d'assureur est refusé (liste privée de l'anonymisation), sans que ce nom soit affiché.

  couverture scelle --empreintes DOSSIER --manifeste FICHIER [--groupe-connu NOM]…  # écrit le manifeste, une fois
  couverture scelle --verifier DOSSIER --manifeste FICHIER                          # compare le dossier au manifeste

Code de sortie : 0 fait ou conforme, 1 écart trouvé, 2 impossible (rien n'est écrit).
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .. import anonymisation

GROUPES = ("groupe neuf", "groupe connu")
FORME_EMPREINTE = re.compile(r"[0-9a-f]{64}")
LISEZMOI = ("Manifeste du jeu de test scellé (couverture scelle) : nom, SHA-256 et taille de chaque PDF, et son groupe "
            "(« groupe neuf » ou « groupe connu »). Écrit une fois, puis commité : ne pas le modifier.")


class Impossible(Exception):
    """La commande ne peut pas conclure ; le message dit pourquoi, sans rien du contenu des fichiers."""


def ajouter(sous) -> None:
    """Déclare la commande « scelle » et ses options."""
    p = sous.add_parser("scelle", help="Empreintes du jeu de test scellé : les calculer, puis les vérifier")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--empreintes", metavar="DOSSIER", help="Calcule les empreintes des PDF et écrit le manifeste")
    mode.add_argument("--verifier", metavar="DOSSIER", help="Compare les PDF du dossier au manifeste")
    p.add_argument("--manifeste", required=True, help="Fichier JSON du manifeste")
    p.add_argument("--groupe-connu", action="append", default=[], metavar="NOM",
                   help="Fichier d'un assureur déjà présent dans le jeu de mise au point (répétable)")
    p.set_defaults(executer=executer)


def empreinte(fichier: Path) -> str:
    """Le SHA-256 de tous les octets du fichier, lus par blocs, en hexadécimal minuscule."""
    with open(fichier, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def executer(a, donnees: Path) -> int:
    """Calcule le manifeste ou vérifie le dossier ; affiche le bilan."""
    try:
        if a.empreintes:
            return _empreintes(Path(a.empreintes), Path(a.manifeste), a.groupe_connu, donnees)
        if a.groupe_connu:
            raise Impossible("--groupe-connu ne sert qu'avec --empreintes")
        return _verifier(Path(a.verifier), Path(a.manifeste), donnees)
    except Impossible as e:
        print(f"Impossible de conclure : {e}.")
        return 2


def _pdfs(dossier: Path) -> list[Path]:
    """Les PDF du dossier, sans sous-dossier, triés par nom ; les autres fichiers sont comptés, jamais nommés."""
    if not dossier.is_dir():
        raise Impossible("le dossier n'existe pas")
    fichiers = [f for f in dossier.iterdir() if f.is_file()]
    pdfs = sorted((f for f in fichiers if f.suffix.lower() == ".pdf"), key=lambda f: f.name)
    if len(fichiers) > len(pdfs):
        print(f"{len(fichiers) - len(pdfs)} fichier(s) non PDF ignoré(s)")
    return pdfs


def _controler_noms(noms: list[str], donnees: Path) -> None:
    """Refuse tout nom de fichier qui contient un vrai nom d'assureur ; ne montre que l'identifiant anonyme."""
    chemin = anonymisation.chemin_noms(donnees / "contrats")
    if not chemin.exists():
        raise Impossible("la liste privée des noms est absente : les noms de fichiers ne peuvent pas être contrôlés")
    try:
        dets = anonymisation.detecteurs(json.loads(chemin.read_text(encoding="utf-8")))
    except (json.JSONDecodeError, anonymisation.ListeInvalide):
        raise Impossible("la liste privée des noms n'est pas lisible") from None
    # « _ », « - » et « . » séparent les mots d'un nom de fichier : sans cela, « k_nom_2026 » cacherait « nom »
    texte = "\n".join(re.sub(r"[_\-.]", " ", n) for n in noms)
    trouve = anonymisation.chercher(texte, dets)
    if trouve:
        detail = " ; ".join(f"{c} : fichier(s) n° {', '.join(map(str, lignes))}" for c, lignes in trouve.items())
        raise Impossible(f"un nom de fichier contient le vrai nom d'un assureur ({detail}, dans l'ordre des noms) ; "
                         "renommez-le avec un nom anonyme")


def _empreintes(dossier: Path, manifeste: Path, groupe_connu: list[str], donnees: Path) -> int:
    if manifeste.exists():
        raise Impossible(f"le manifeste {manifeste} existe déjà ; il n'est jamais réécrit")
    pdfs = _pdfs(dossier)
    if not pdfs:
        raise Impossible("aucun PDF dans le dossier")
    noms = [f.name for f in pdfs]
    inconnus = sorted(set(groupe_connu) - set(noms))
    if inconnus:
        raise Impossible(f"--groupe-connu désigne un fichier absent du dossier : {', '.join(inconnus)}")
    _controler_noms(noms, donnees)
    fichiers = [{"nom": f.name, "empreinte": empreinte(f), "taille_octets": f.stat().st_size,
                 "groupe": "groupe connu" if f.name in groupe_connu else "groupe neuf"} for f in pdfs]
    contenu = {"_lisezmoi": LISEZMOI, "algorithme": "sha256", "fichiers": fichiers}
    manifeste.write_text(json.dumps(contenu, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    for e in fichiers:
        print(f"{e['empreinte']}  {e['taille_octets']:>12} octets  {e['groupe']:<12}  {e['nom']}")
    print(f"{len(fichiers)} PDF scellé(s) ; manifeste écrit : {manifeste}")
    return 0


def _lire_manifeste(manifeste: Path) -> dict[str, dict]:
    """Le manifeste, contrôlé : chaque entrée a un nom unique, une empreinte bien formée, une taille et un groupe valide."""
    try:
        fichiers = json.loads(manifeste.read_text(encoding="utf-8"))["fichiers"]
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError):
        raise Impossible("le manifeste est absent ou illisible") from None
    entrees: dict[str, dict] = {}
    for e in fichiers:
        if not isinstance(e, dict) or set(e) != {"nom", "empreinte", "taille_octets", "groupe"}:
            raise Impossible("une entrée du manifeste n'a pas les quatre champs attendus")
        if not isinstance(e["empreinte"], str) or not FORME_EMPREINTE.fullmatch(e["empreinte"]):
            raise Impossible(f"empreinte mal formée pour {e['nom']}")
        if e["groupe"] not in GROUPES:
            raise Impossible(f"groupe inconnu pour {e['nom']} (attendu : « groupe neuf » ou « groupe connu »)")
        if e["nom"] in entrees:
            raise Impossible(f"{e['nom']} figure deux fois dans le manifeste")
        entrees[e["nom"]] = e
    return entrees


def _verifier(dossier: Path, manifeste: Path, donnees: Path) -> int:
    attendu = _lire_manifeste(manifeste)
    pdfs = {f.name: f for f in _pdfs(dossier)}
    _controler_noms(sorted(pdfs), donnees)
    ecarts = [f"manquant : {n}" for n in sorted(set(attendu) - set(pdfs))]
    ecarts += [f"en trop : {n}" for n in sorted(set(pdfs) - set(attendu))]
    for nom in sorted(set(attendu) & set(pdfs)):
        f, e = pdfs[nom], attendu[nom]
        if f.stat().st_size != e["taille_octets"] or empreinte(f) != e["empreinte"]:
            ecarts.append(f"modifié : {nom}")
    for ligne in ecarts:
        print(ligne)
    if ecarts:
        print(f"Écarts : {len(ecarts)} ; le dossier ne correspond pas au manifeste.")
        return 1
    print(f"Conforme : les {len(attendu)} PDF du dossier sont exactement ceux du manifeste.")
    return 0
