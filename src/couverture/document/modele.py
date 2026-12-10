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

Les réponses des outils de reconnaissance (`ReponseOutilLue`, table `reponse_outil`) ne font pas partie de la
lecture : elles sont enregistrées tout de suite après chaque appel, pour qu'une lecture refusée n'efface pas ce qui a
été payé (SCHEMA.md, décision 29). Un bloc reconnu désigne la sienne.
"""

from __future__ import annotations

from dataclasses import KW_ONLY, dataclass, field
from decimal import Decimal
from typing import Any, Literal

TypeBloc = Literal["texte", "image", "tableau"]
Zone = Literal["en_tete", "corps", "pied"]
SourceTexte = Literal["natif", "invisible", "reconnu"]
Nature = Literal["titre", "gras", "italique", "liste"]
Materiel = Literal["cpu", "gpu", "api"]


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


@dataclass(frozen=True)
class MarqueLue:
    """Un morceau de ligne reconnue que l'outil a marqué dans son Markdown : `ligne.texte[debut:fin]` (table
    `marque`). `niveau` : celui d'un titre (`#` = 1…), None pour les autres natures."""

    debut: int
    fin: int
    nature: Nature
    niveau: int | None = None


@dataclass
class LigneLue:
    """Une ligne d'un bloc `texte`, avec son texte exactement tel que lu (table `ligne`). Les segments sont pour le
    texte natif, les marques pour le texte reconnu (SCHEMA.md, décision 30)."""

    texte: str
    rectangle: Rectangle
    segments: list[SegmentLu] = field(default_factory=list)
    marques: list[MarqueLue] = field(default_factory=list)


@dataclass
class ReponseOutilLue:
    """Un appel à un outil de reconnaissance pour une page, avec sa réponse telle que reçue (table `reponse_outil`).

    `contenu` ou `erreur`, jamais les deux. `reglages` : tous les réglages effectifs de l'appel, normalisés
    (reglages.py). `prix` en dollars US, en `Decimal` pour éviter les arrondis. L'empreinte du contenu n'est pas
    saisie : l'enregistrement la calcule. Aucune valeur par défaut : un appel se décrit en entier."""

    numero_page: int
    outil: str
    version_outil: str
    reglages: dict[str, Any]
    materiel: Materiel
    empreinte_image: str
    contenu: str | None
    markdown: str | None
    erreur: str | None
    duree_ms: int
    prix: Decimal
    pages_facturees: int | None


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
    """Une zone d'une page, d'un seul type : ses lignes (bloc `texte`) ou ses cellules (bloc `tableau`).

    `outil`, `version_outil`, `source_texte` (None pour une image) et `regle_aiguillage` se donnent par leur nom et
    n'ont pas de valeur par défaut : chaque bloc dit qui l'a lu, d'où vient son texte (SCHEMA.md, décision 28) et quelle
    branche de la règle d'aiguillage a décidé de son type (décision 33). `reponse` : la réponse d'outil dont un bloc
    `reconnu` est tiré, None pour les autres."""

    type_bloc: TypeBloc
    zone: Zone
    rectangle: Rectangle
    lignes: list[LigneLue] = field(default_factory=list)
    cellules: list[CelluleLue] = field(default_factory=list)
    _: KW_ONLY
    outil: str
    version_outil: str
    source_texte: SourceTexte | None
    regle_aiguillage: str
    reponse: ReponseOutilLue | None = None


@dataclass
class PageLue:
    """Une page telle que la lecture l'a vue ; ses blocs dans l'ordre de lecture (table `page`)."""

    numero: int
    largeur: float
    hauteur: float
    rotation: int = 0
    blocs: list[BlocLu] = field(default_factory=list)


@dataclass
class LectureLue:
    """Une lecture complète d'un fichier (table `lecture`), avant son enregistrement. `outil` et `methode` sont ceux
    de la première passe, qui découpe les blocs et choisit l'outil de chacun (SCHEMA.md, décision 28).

    `nb_pages_document` est le nombre de pages du fichier selon l'outil : il remplit `document.nb_pages` quand le
    document entre dans la base, et sert au contrôle (une lecture qui s'arrête en route est incomplète). De même,
    `producteur`, `createur` et `chiffre` sont lus dans le fichier et remplissent la table `document` ; un PDF qui
    exige un mot de passe ne donne pas de lecture. Pas de valeur par défaut : le lecteur doit les donner.

    `regles` : les règles de lecture du projet que la lecture a appliquées (aiguillage, contrôles), par leur nom dans
    `document/regles`. `methode` les cite avec leur version ; l'enregistrement refuse une règle dont le code ne
    correspond pas au manifeste (SCHEMA.md, décision 36). Vide pour une lecture qui n'en applique aucune."""

    outil: str
    version_outil: str
    methode: str
    nb_pages_document: int
    producteur: str | None
    createur: str | None
    chiffre: bool
    avec_segments: bool = False
    pages: list[PageLue] = field(default_factory=list)
    regles: list[str] = field(default_factory=list)   # les règles de lecture appliquées (document/regles), par nom

    @property
    def nb_pages_lues(self) -> int:
        return len(self.pages)
