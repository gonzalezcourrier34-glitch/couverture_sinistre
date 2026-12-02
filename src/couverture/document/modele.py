"""La forme d'une lecture en mémoire, entre le lecteur d'un PDF et l'enregistrement dans la base.

Ces classes ne connaissent ni l'outil de lecture ni PostgreSQL : un lecteur les remplit, le contrôle et
l'enregistrement les lisent. Elles suivent les tables de bdd/SCHEMA.md, à trois différences près, voulues :

- **les rangs et les ordres ne sont pas saisis** : l'ordre d'un bloc dans sa page et le rang d'une ligne dans son
  bloc sont leur position dans la liste (à partir de 1). Une liste n'a pas de trou : la règle « rangs sans trou »
  est tenue par construction ;
- **`nb_pages_lues` n'est pas saisi** : c'est le nombre de pages de la lecture ;
- **les identifiants** (`id`, `lecture_id`, `page_id`…) n'existent pas encore : la base les donne à l'enregistrement.

Le numéro d'une page, lui, est saisi : c'est sa place dans le fichier, que le contrôle compare à la liste. De même,
la rangée et la colonne d'une cellule : c'est sa place dans la grille.

Coordonnées en points PDF, origine en haut à gauche, y vers le bas, sur la page telle qu'elle s'affiche (après
rotation), comme dans SCHEMA.md. Rien n'est vérifié ici : c'est le rôle du contrôle.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

TypeBloc = Literal["texte", "image", "tableau"]
Zone = Literal["en_tete", "corps", "pied"]


@dataclass(frozen=True)
class Rectangle:
    """Un rectangle : coin haut gauche (x0, y0), coin bas droit (x1, y1)."""

    x0: float
    y0: float
    x1: float
    y1: float


@dataclass(frozen=True)
class SegmentLu:
    """Un morceau de ligne de même mise en forme : `ligne.texte[debut:fin]` (table `segment`)."""

    debut: int
    fin: int
    police: str
    taille: float
    gras: bool
    italique: bool
    couleur: str | None = None   # « #RRGGBB » en majuscules ; None si l'outil ne la donne pas


@dataclass
class LigneLue:
    """Une ligne d'un bloc `texte`, avec son texte exactement tel que lu (table `ligne`)."""

    texte: str
    rectangle: Rectangle
    segments: list[SegmentLu] = field(default_factory=list)


@dataclass
class CelluleLue:
    """Une case d'un bloc `tableau`, enregistrée à sa position en haut à gauche si elle est fusionnée (table `cellule`)."""

    rangee: int
    colonne: int
    texte: str                   # brut, avec ses retours à la ligne ; vide pour une case vide
    rectangle: Rectangle
    fusion_rangees: int = 1
    fusion_colonnes: int = 1
    entete: bool = False


@dataclass
class BlocLu:
    """Une zone d'une page, d'un seul type : ses lignes (bloc `texte`) ou ses cellules (bloc `tableau`)."""

    type_bloc: TypeBloc
    zone: Zone
    rectangle: Rectangle
    lignes: list[LigneLue] = field(default_factory=list)
    cellules: list[CelluleLue] = field(default_factory=list)


@dataclass
class PageLue:
    """Une page telle que la lecture l'a vue ; ses blocs dans l'ordre de lecture (table `page`).

    `caracteres_invisibles` compte les caractères en mode de rendu « invisible » (celui qu'ajoute une reconnaissance
    de caractères) : non enregistré, il sert au contrôle « PDF natifs seulement » (SCHEMA.md, décision 27). Il n'a pas
    de valeur par défaut : un lecteur qui ne le mesure pas ne peut pas passer le contrôle sans le dire. Les images de
    la page sont des blocs `image` : le contrôle y cherche une image pleine page."""

    numero: int
    largeur: float
    hauteur: float
    caracteres_invisibles: int
    rotation: int = 0
    blocs: list[BlocLu] = field(default_factory=list)


@dataclass
class LectureLue:
    """Une lecture complète d'un fichier par un outil (table `lecture`), avant son enregistrement.

    `nb_pages_document` est le nombre de pages du fichier selon l'outil : il remplit `document.nb_pages` quand le
    document entre dans la base, et sert au contrôle (une lecture qui s'arrête en route est incomplète). De même,
    `producteur`, `createur` et `chiffre` sont lus dans le fichier et remplissent la table `document` ; un PDF qui
    exige un mot de passe ne donne pas de lecture. Pas de valeur par défaut : le lecteur doit les donner."""

    outil: str
    version_outil: str
    methode: str
    nb_pages_document: int
    producteur: str | None
    createur: str | None
    chiffre: bool
    avec_segments: bool = False
    pages: list[PageLue] = field(default_factory=list)

    @property
    def nb_pages_lues(self) -> int:
        return len(self.pages)
