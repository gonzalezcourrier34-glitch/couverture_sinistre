"""Contrôle d'une lecture en mémoire, avant tout enregistrement (bdd/SCHEMA.md, « Couche 1 : document »).

Deux sortes de constats :

- une **anomalie** refuse toute la lecture : rien n'est écrit. Ce sont les règles « Contrôlé par le code
  d'insertion » de SCHEMA.md, les refus de la décision 27 (PDF natifs seulement), et, pour un message lisible plutôt
  qu'une erreur SQL, ce que la base refuserait elle-même (texte vide, nombre non fini…) ;
- un **signalement** n'empêche rien : il est affiché par la commande, pas enregistré (décision 27).

Chaque constat dit où il se trouve (« page 3, bloc 2, ligne 1 ») et quoi, en clair. Aucune base, aucun outil :
seulement la lecture en mémoire (modele.py). La comparaison avec un document déjà dans la base est faite par
`comparer_au_document`, que l'enregistrement appelle avec les valeurs lues dans la base.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from .modele import BlocLu, CelluleLue, LectureLue, LigneLue, PageLue, Rectangle

TYPES_BLOC = ("texte", "image", "tableau")
ZONES = ("en_tete", "corps", "pied")
ROTATIONS = (0, 90, 180, 270)
COULEUR = re.compile(r"#[0-9A-F]{6}")
VISIBLE = re.compile(r"\S")
SEUIL_IMAGE_PLEINE_PAGE = 0.9   # part de la surface de la page couverte par une image (SCHEMA.md, décision 27)


@dataclass(frozen=True)
class Constat:
    endroit: str
    message: str

    def __str__(self) -> str:
        return f"{self.endroit} : {self.message}"


@dataclass
class Resultat:
    anomalies: list[Constat] = field(default_factory=list)
    signalements: list[Constat] = field(default_factory=list)

    @property
    def acceptee(self) -> bool:
        return not self.anomalies


def nettoyer_metadonnee(valeur: str | None) -> str | None:
    """Producteur ou créateur tel qu'il sera enregistré : caractère nul retiré, None si rien de visible."""
    if valeur is None:
        return None
    valeur = valeur.replace("\x00", "")
    return valeur if VISIBLE.search(valeur) else None


def indice(lecture: LectureLue) -> str:
    """Le producteur et le créateur, à joindre à un message de refus : un indice, jamais une règle."""
    morceaux = []
    if p := nettoyer_metadonnee(lecture.producteur):
        morceaux.append(f"fabriqué par « {p} »")
    if c := nettoyer_metadonnee(lecture.createur):
        morceaux.append(f"créé avec « {c} »")
    return f" (PDF {', '.join(morceaux)})" if morceaux else ""


class _Controle:
    def __init__(self, lecture: LectureLue):
        self.lecture = lecture
        self.r = Resultat()

    def anomalie(self, endroit: str, message: str) -> None:
        self.r.anomalies.append(Constat(endroit, message))

    def signalement(self, endroit: str, message: str) -> None:
        self.r.signalements.append(Constat(endroit, message))

    # --- outils -----------------------------------------------------------------------------------------------

    def texte_visible(self, endroit: str, nom: str, valeur) -> None:
        if not isinstance(valeur, str) or not VISIBLE.search(valeur):
            self.anomalie(endroit, f"{nom} sans caractère visible")
        elif "\x00" in valeur:
            self.anomalie(endroit, f"{nom} contient un caractère nul")

    def texte_brut(self, endroit: str, nom: str, valeur) -> None:
        if not isinstance(valeur, str):
            self.anomalie(endroit, f"{nom} absent")
        elif "\x00" in valeur:
            self.anomalie(endroit, f"{nom} contient un caractère nul")

    def rectangle(self, endroit: str, r: Rectangle) -> bool:
        """Coordonnées finies, positives ou nulles, dans l'ordre. Rend False si le rectangle est inutilisable."""
        valeurs = {"x0": r.x0, "y0": r.y0, "x1": r.x1, "y1": r.y1}
        mauvaises = [n for n, v in valeurs.items() if not _fini(v) or v < 0]
        if mauvaises:
            self.anomalie(endroit, f"coordonnée non finie ou négative ({', '.join(mauvaises)})")
            return False
        if r.x0 > r.x1 or r.y0 > r.y1:
            self.anomalie(endroit, f"rectangle à l'envers ({r.x0}, {r.y0}, {r.x1}, {r.y1})")
            return False
        return True

    def contenu_dans(self, endroit: str, r: Rectangle, cadre: Rectangle, nom_cadre: str) -> None:
        if r.x0 < cadre.x0 or r.y0 < cadre.y0 or r.x1 > cadre.x1 or r.y1 > cadre.y1:
            self.anomalie(endroit, f"dépasse {nom_cadre}")

    # --- lecture ----------------------------------------------------------------------------------------------

    def tout(self) -> Resultat:
        lect = self.lecture
        for nom in ("outil", "version_outil", "methode"):
            self.texte_visible("lecture", nom, getattr(lect, nom))
        if not isinstance(lect.nb_pages_document, int) or lect.nb_pages_document < 1:
            self.anomalie("lecture", f"nombre de pages du document invalide ({lect.nb_pages_document})")
            return self.r
        if lect.nb_pages_lues > lect.nb_pages_document:
            self.anomalie("lecture", f"{lect.nb_pages_lues} pages lues pour un document de {lect.nb_pages_document}")
        elif lect.nb_pages_lues < lect.nb_pages_document:
            self.signalement("lecture", f"lecture incomplète : {lect.nb_pages_lues} pages lues sur "
                                        f"{lect.nb_pages_document} ; elle ne pourra pas être activée")
        for i, page in enumerate(lect.pages, start=1):
            self.page(i, page)
        return self.r

    def page(self, rang: int, page: PageLue) -> None:
        ici = f"page {page.numero}"
        if page.numero != rang:
            self.anomalie(f"page {rang} de la lecture", f"numérotée {page.numero} : les pages doivent se suivre "
                                                         f"à partir de 1")
        if not (_fini(page.largeur) and _fini(page.hauteur) and page.largeur > 0 and page.hauteur > 0):
            self.anomalie(ici, f"dimensions invalides ({page.largeur} × {page.hauteur})")
            return
        if page.rotation not in ROTATIONS:
            self.anomalie(ici, f"rotation {page.rotation} (attendu : 0, 90, 180 ou 270)")
        cadre = Rectangle(0, 0, page.largeur, page.hauteur)
        for j, bloc in enumerate(page.blocs, start=1):
            self.bloc(f"{ici}, bloc {j}", bloc, cadre)
        self.natif(ici, page, cadre)

    def bloc(self, ici: str, bloc: BlocLu, page: Rectangle) -> None:
        if bloc.type_bloc not in TYPES_BLOC:
            self.anomalie(ici, f"type inconnu « {bloc.type_bloc} »")
        if bloc.zone not in ZONES:
            self.anomalie(ici, f"zone inconnue « {bloc.zone} »")
        if self.rectangle(ici, bloc.rectangle):
            self.contenu_dans(ici, bloc.rectangle, page, "la page")
        connu = bloc.type_bloc in TYPES_BLOC   # sinon, le type inconnu est la seule faute rapportée pour le contenu
        if connu and bloc.lignes and bloc.type_bloc != "texte":
            self.anomalie(ici, f"des lignes dans un bloc « {bloc.type_bloc} » : seul un bloc « texte » en a")
        if connu and bloc.cellules and bloc.type_bloc != "tableau":
            self.anomalie(ici, f"des cellules dans un bloc « {bloc.type_bloc} » : seul un bloc « tableau » en a")
        for k, ligne in enumerate(bloc.lignes, start=1):
            self.ligne(f"{ici}, ligne {k}", ligne, bloc.rectangle)
        if bloc.cellules:
            self.grille(ici, bloc.cellules, bloc.rectangle)

    def ligne(self, ici: str, ligne: LigneLue, bloc: Rectangle) -> None:
        self.texte_visible(ici, "texte", ligne.texte)
        if self.rectangle(ici, ligne.rectangle):
            self.contenu_dans(ici, ligne.rectangle, bloc, "son bloc")
        if not self.lecture.avec_segments:
            if ligne.segments:
                self.anomalie(ici, "des segments alors que la lecture est annoncée sans segments")
            return
        if not ligne.segments:
            self.anomalie(ici, "aucun segment alors que la lecture est annoncée avec segments")
            return
        if not isinstance(ligne.texte, str):
            return
        longueur, attendu = len(ligne.texte), 0
        for s in sorted(ligne.segments, key=lambda s: (s.debut, s.fin)):
            ou = f"{ici}, segment [{s.debut}:{s.fin}]"
            if s.debut < 0 or s.fin <= s.debut:
                self.anomalie(ou, "positions invalides (il faut 0 <= début < fin)")
                continue
            if s.fin > longueur:
                self.anomalie(ou, f"dépasse la ligne ({longueur} caractères)")
            if s.debut < attendu:
                self.anomalie(ou, f"chevauche le segment précédent (qui finit en {attendu})")
            elif s.debut > attendu:
                self.anomalie(ou, f"trou avant ce segment (caractères {attendu} à {s.debut} sans segment)")
            attendu = max(attendu, s.fin)
            self.texte_visible(ou, "police", s.police)
            if not (_fini(s.taille) and s.taille > 0):
                self.anomalie(ou, f"taille invalide ({s.taille})")
            if s.couleur is not None and not (isinstance(s.couleur, str) and COULEUR.fullmatch(s.couleur)):
                self.anomalie(ou, f"couleur « {s.couleur} » (attendu : #RRGGBB, en majuscules)")
        if 0 < attendu < longueur:
            self.anomalie(ici, f"segments incomplets : les caractères {attendu} à {longueur} n'en ont pas")

    def grille(self, ici: str, cellules: list[CelluleLue], bloc: Rectangle) -> None:
        occupees: dict[tuple[int, int], tuple[int, int]] = {}
        for c in cellules:
            ou = f"{ici}, case ({c.rangee}, {c.colonne})"
            self.texte_brut(ou, "texte", c.texte)
            if self.rectangle(ou, c.rectangle):
                self.contenu_dans(ou, c.rectangle, bloc, "son bloc")
            if min(c.rangee, c.colonne, c.fusion_rangees, c.fusion_colonnes) < 1:
                self.anomalie(ou, "rangée, colonne et fusions doivent valoir au moins 1")
                continue
            for r in range(c.rangee, c.rangee + c.fusion_rangees):
                for k in range(c.colonne, c.colonne + c.fusion_colonnes):
                    if (r, k) in occupees:
                        self.anomalie(ou, f"la position ({r}, {k}) est déjà occupée par la case {occupees[(r, k)]}")
                    else:
                        occupees[(r, k)] = (c.rangee, c.colonne)
        if not occupees:
            return
        rangees = max(r for r, _ in occupees)
        colonnes = max(k for _, k in occupees)
        trous = [(r, k) for r in range(1, rangees + 1) for k in range(1, colonnes + 1) if (r, k) not in occupees]
        if trous:
            liste = ", ".join(f"({r}, {k})" for r, k in trous[:5]) + (" …" if len(trous) > 5 else "")
            self.anomalie(ici, f"grille de {rangees} × {colonnes} avec des positions vides : {liste}")

    # --- PDF natifs seulement (SCHEMA.md, décision 27) ---------------------------------------------------------

    def natif(self, ici: str, page: PageLue, cadre: Rectangle) -> None:
        if not isinstance(page.caracteres_invisibles, int) or page.caracteres_invisibles < 0:
            self.anomalie(ici, f"nombre de caractères invisibles invalide ({page.caracteres_invisibles})")
        elif page.caracteres_invisibles > 0:
            self.anomalie(ici, f"texte invisible ({page.caracteres_invisibles} caractères), PDF scanné ?"
                               f"{indice(self.lecture)}")
        texte_lisible = any(isinstance(ligne.texte, str) and VISIBLE.search(ligne.texte)
                            for b in page.blocs for ligne in b.lignes) or \
            any(isinstance(c.texte, str) and VISIBLE.search(c.texte) for b in page.blocs for c in b.cellules)
        pleine = any(b.type_bloc == "image" and _part_couverte(b.rectangle, cadre) >= SEUIL_IMAGE_PLEINE_PAGE
                     for b in page.blocs)
        if pleine and not texte_lisible:
            self.anomalie(ici, f"une image couvre la page et aucun texte n'est lisible, PDF scanné ?"
                               f"{indice(self.lecture)}")
        elif pleine:
            self.signalement(ici, "une image couvre la page, sous du texte lisible (image de fond ?)")
        elif not texte_lisible:
            self.signalement(ici, "aucun texte (page blanche ou dessinée ?)")


def _fini(v) -> bool:
    return isinstance(v, int | float) and not isinstance(v, bool) and math.isfinite(v)


def _part_couverte(r: Rectangle, cadre: Rectangle) -> float:
    """Part de la surface de `cadre` couverte par `r`."""
    largeur = min(r.x1, cadre.x1) - max(r.x0, cadre.x0)
    hauteur = min(r.y1, cadre.y1) - max(r.y0, cadre.y0)
    if largeur <= 0 or hauteur <= 0 or not (_fini(largeur) and _fini(hauteur)):
        return 0.0
    return largeur * hauteur / ((cadre.x1 - cadre.x0) * (cadre.y1 - cadre.y0))


def controler(lecture: LectureLue) -> Resultat:
    """Tous les constats d'une lecture : anomalies (refus) et signalements (affichés)."""
    return _Controle(lecture).tout()


def comparer_au_document(lecture: LectureLue, nb_pages: int, producteur: str | None, createur: str | None,
                         chiffre: bool) -> list[Constat]:
    """Le document est déjà dans la base : une nouvelle lecture du même fichier doit le lire pareil (SCHEMA.md,
    table `document`). Rend les anomalies, à joindre à celles de `controler`."""
    lu = {"nombre de pages": lecture.nb_pages_document, "producteur": nettoyer_metadonnee(lecture.producteur),
          "créateur": nettoyer_metadonnee(lecture.createur), "protection (chiffre)": lecture.chiffre}
    base = {"nombre de pages": nb_pages, "producteur": producteur, "créateur": createur,
            "protection (chiffre)": chiffre}
    return [Constat("document", f"{nom} lu : {lu[nom]!r} ; déjà enregistré : {base[nom]!r} (même fichier, "
                                f"il doit se lire pareil)")
            for nom in lu if lu[nom] != base[nom]]
