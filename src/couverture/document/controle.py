"""Contrôle d'une lecture en mémoire, avant tout enregistrement (bdd/SCHEMA.md, « Couche 1 : document »).

Deux sortes de constats :

- une **anomalie** refuse toute la lecture : rien n'est écrit. Ce sont les règles « Contrôlé par le code
  d'insertion » de SCHEMA.md et, pour un message lisible plutôt qu'une erreur SQL, ce que la base refuserait
  elle-même (texte vide, nombre non fini…) ;
- un **signalement** n'empêche rien : il est affiché par la commande, pas enregistré.

Chaque constat dit où il se trouve (« page 3, bloc 2, ligne 1 ») et quoi, en clair. Aucune base, aucun outil :
seulement la lecture en mémoire (modele.py). La comparaison avec un document déjà dans la base est faite par
`comparer_au_document`, que l'enregistrement appelle avec les valeurs lues dans la base. Une réponse d'outil de
reconnaissance, enregistrée à part, se contrôle avec `controler_reponse`.

Tous les types de PDF sont acceptés (décision 28) : un texte invisible ou une image pleine page ne refusent plus rien,
ils servent à la première passe à choisir l'outil de chaque bloc. Un PDF qui exige un mot de passe ne donne pas de
lecture : il est refusé avant.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from decimal import Decimal

from .modele import BlocLu, CelluleLue, LectureLue, LigneLue, MarqueLue, PageLue, Rectangle, ReponseOutilLue
from .reglages import ReglagesInvalides, normaliser_reglages

TYPES_BLOC = ("texte", "image", "tableau")
ZONES = ("en_tete", "corps", "pied")
ROTATIONS = (0, 90, 180, 270)
SOURCES = ("natif", "invisible", "reconnu")
NATURES = ("titre", "gras", "italique", "liste")
MATERIELS = ("cpu", "gpu", "api")
COULEUR = re.compile(r"#[0-9A-F]{6}")
EMPREINTE = re.compile(r"[0-9a-f]{64}")
VISIBLE = re.compile(r"\S")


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


class _Controle:
    def __init__(self, lecture: LectureLue | None = None):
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
            self.bloc(f"{ici}, bloc {j}", bloc, cadre, page.numero)
        texte = any(isinstance(ligne.texte, str) and VISIBLE.search(ligne.texte)
                    for b in page.blocs for ligne in b.lignes) or \
            any(isinstance(c.texte, str) and VISIBLE.search(c.texte) for b in page.blocs for c in b.cellules)
        if not texte:
            self.signalement(ici, "aucun texte (page blanche ou dessinée ?)")

    def bloc(self, ici: str, bloc: BlocLu, page: Rectangle, numero_page: int) -> None:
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
        source = self.source(ici, bloc, connu, numero_page)
        for k, ligne in enumerate(bloc.lignes, start=1):
            self.ligne(f"{ici}, ligne {k}", ligne, bloc.rectangle, source)
        if bloc.cellules:
            self.grille(ici, bloc.cellules, bloc.rectangle)

    def source(self, ici: str, bloc: BlocLu, connu: bool, numero_page: int) -> str | None:
        """Outil, version, source du texte et réponse d'outil du bloc. Rend la source si elle est valide (les règles
        des segments et des marques en dépendent), None sinon."""
        self.texte_visible(ici, "outil", bloc.outil)
        self.texte_visible(ici, "version_outil", bloc.version_outil)
        self.texte_visible(ici, "regle_aiguillage", bloc.regle_aiguillage)
        source = bloc.source_texte
        if source is not None and source not in SOURCES:
            self.anomalie(ici, f"source du texte inconnue « {source} » (attendu : natif, invisible ou reconnu)")
            return None
        if connu and bloc.type_bloc == "image" and source is not None:
            self.anomalie(ici, f"une image n'a pas de source de texte (ici « {source} »)")
        if connu and bloc.type_bloc != "image" and source is None:
            self.anomalie(ici, f"un bloc « {bloc.type_bloc} » doit dire d'où vient son texte (source absente)")
        if source == "reconnu":
            self.reponse_du_bloc(ici, bloc, numero_page)
        elif bloc.reponse is not None:
            self.anomalie(ici, "une réponse d'outil pour un bloc qui n'est pas « reconnu »")
        return source

    def reponse_du_bloc(self, ici: str, bloc: BlocLu, numero_page: int) -> None:
        """Le bloc reconnu désigne une réponse réussie, de la même page et du même outil (SCHEMA.md, table `bloc`)."""
        rep = bloc.reponse
        if not isinstance(rep, ReponseOutilLue):
            self.anomalie(ici, "bloc « reconnu » sans la réponse d'outil dont il est tiré")
            return
        if rep.erreur is not None or rep.contenu is None:
            self.anomalie(ici, "bloc tiré d'un appel en erreur : seule une réponse réussie peut donner un bloc")
        if rep.numero_page != numero_page:
            self.anomalie(ici, f"bloc tiré de la réponse de la page {rep.numero_page}")
        if (rep.outil, rep.version_outil) != (bloc.outil, bloc.version_outil):
            self.anomalie(ici, f"bloc lu par « {bloc.outil} {bloc.version_outil} », tiré de la réponse de "
                               f"« {rep.outil} {rep.version_outil} »")

    def ligne(self, ici: str, ligne: LigneLue, bloc: Rectangle, source: str | None) -> None:
        self.texte_visible(ici, "texte", ligne.texte)
        if self.rectangle(ici, ligne.rectangle):
            self.contenu_dans(ici, ligne.rectangle, bloc, "son bloc")
        if source is None:
            return   # source fautive ou absente : déjà rapportée, les règles qui en dépendent sont sautées
        if source == "reconnu" and ligne.rectangle == bloc:
            self.signalement(ici, "ligne reconnue sans position propre (rectangle de son bloc) : le rapprochement "
                                  "avec l'outil de position a échoué")
        # Règle symétrique (décision 30) : segments pour le natif, marques pour le reconnu, rien pour l'invisible.
        if source != "natif" and ligne.segments:
            self.anomalie(ici, f"des segments dans un bloc « {source} » : seules les lignes d'un bloc natif en ont")
        if source != "reconnu" and ligne.marques:
            self.anomalie(ici, f"des marques dans un bloc « {source} » : seules les lignes d'un bloc reconnu en ont")
        if source == "natif":
            self.segments(ici, ligne)
        elif source == "reconnu" and ligne.marques:
            self.marques(ici, ligne)

    def segments(self, ici: str, ligne: LigneLue) -> None:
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

    def marques(self, ici: str, ligne: LigneLue) -> None:
        longueur = len(ligne.texte) if isinstance(ligne.texte, str) else 0
        fin_par_nature: dict[str, int] = {}
        for m in sorted(ligne.marques, key=lambda m: (str(m.nature), m.debut, m.fin)):
            ou = f"{ici}, marque {m.nature} [{m.debut}:{m.fin}]"
            if m.nature not in NATURES:
                self.anomalie(ou, f"nature inconnue « {m.nature} » (attendu : titre, gras, italique ou liste)")
                continue
            if not _entier(m.debut) or not _entier(m.fin) or m.debut < 0 or m.fin <= m.debut:
                self.anomalie(ou, "positions invalides (il faut 0 <= début < fin)")
                continue
            if m.fin > longueur:
                self.anomalie(ou, f"dépasse la ligne ({longueur} caractères)")
            if m.debut < fin_par_nature.get(m.nature, 0):
                self.anomalie(ou, f"chevauche la marque « {m.nature} » précédente (qui finit en "
                                  f"{fin_par_nature[m.nature]})")
            fin_par_nature[m.nature] = max(fin_par_nature.get(m.nature, 0), m.fin)
            self.niveau(ou, m)

    def niveau(self, ou: str, m: MarqueLue) -> None:
        if m.nature == "titre":
            if not (_entier(m.niveau) and 1 <= m.niveau <= 6):
                self.anomalie(ou, f"niveau de titre invalide ({m.niveau}) : de 1 à 6")
        elif m.niveau is not None:
            self.anomalie(ou, f"un niveau ({m.niveau}) pour une marque « {m.nature} » : seul un titre en a")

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

    # --- réponse d'un outil de reconnaissance (table `reponse_outil`) -----------------------------------------

    def reponse(self, rep: ReponseOutilLue, nb_pages_document: int) -> Resultat:
        ici = f"réponse « {rep.outil} » de la page {rep.numero_page}"
        if not _entier(rep.numero_page) or not 1 <= rep.numero_page <= nb_pages_document:
            self.anomalie(ici, f"page {rep.numero_page} hors du document ({nb_pages_document} pages)")
        self.texte_visible(ici, "outil", rep.outil)
        self.texte_visible(ici, "version_outil", rep.version_outil)
        try:
            if normaliser_reglages(rep.reglages) != rep.reglages or \
                    list(rep.reglages) != list(normaliser_reglages(rep.reglages)):
                self.anomalie(ici, "réglages non normalisés : passer par normaliser_reglages")
        except ReglagesInvalides as e:
            self.anomalie(ici, f"réglages invalides : {e}")
        if rep.materiel not in MATERIELS:
            self.anomalie(ici, f"matériel inconnu « {rep.materiel} » (attendu : cpu, gpu ou api)")
        if not (isinstance(rep.empreinte_image, str) and EMPREINTE.fullmatch(rep.empreinte_image)):
            self.anomalie(ici, "empreinte de l'image invalide (attendu : SHA-256, 64 caractères hexadécimaux en "
                               "minuscules)")
        if (rep.contenu is None) == (rep.erreur is None):
            self.anomalie(ici, "il faut une réponse ou une erreur, jamais les deux ni aucune")
        if rep.contenu is not None:
            self.texte_visible(ici, "contenu", rep.contenu)
        if rep.erreur is not None:
            self.texte_visible(ici, "erreur", rep.erreur)
        if rep.markdown is not None:
            self.texte_brut(ici, "markdown", rep.markdown)
            if rep.contenu is None:
                self.anomalie(ici, "un Markdown sans réponse")
        if not _entier(rep.duree_ms) or rep.duree_ms < 0:
            self.anomalie(ici, f"durée invalide ({rep.duree_ms} ms)")
        if not (isinstance(rep.prix, Decimal) and rep.prix.is_finite() and rep.prix >= 0):
            self.anomalie(ici, f"prix invalide ({rep.prix!r}) : un Decimal positif ou nul, fini")
        if rep.pages_facturees is not None and (not _entier(rep.pages_facturees) or rep.pages_facturees < 0):
            self.anomalie(ici, f"pages facturées invalides ({rep.pages_facturees})")
        return self.r


def _fini(v) -> bool:
    return isinstance(v, int | float) and not isinstance(v, bool) and math.isfinite(v)


def _entier(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def controler(lecture: LectureLue) -> Resultat:
    """Tous les constats d'une lecture : anomalies (refus) et signalements (affichés)."""
    return _Controle(lecture).tout()


def controler_reponse(reponse: ReponseOutilLue, nb_pages_document: int) -> Resultat:
    """Les constats d'une réponse d'outil, avant son enregistrement (fait à part, tout de suite après l'appel)."""
    return _Controle().reponse(reponse, nb_pages_document)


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
