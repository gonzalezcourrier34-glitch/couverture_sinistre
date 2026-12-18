"""Enregistrer une lecture contrôlée dans la base PostgreSQL, et activer une lecture (bdd/SCHEMA.md, couche 1).

`enregistrer` est le seul chemin d'une lecture vers la base, quel que soit le lecteur :

1. la lecture est contrôlée (controle.py) ; une seule anomalie la refuse, avant toute écriture ;
2. dans **une seule transaction** : le document est retrouvé par son empreinte ou créé, comparé à la lecture s'il
   existait déjà, puis la lecture et tout son contenu sont écrits. Si quoi que ce soit échoue, rien ne reste, pas
   même un document créé pour l'occasion ;
3. la lecture n'est pas retenue : la retenir est une action à part (`activer`), inscrite au journal `activation`.
   Une fois enregistrée, la lecture ne change plus : la base refuse toute modification (SCHEMA.md, décision 31).

Les réponses des outils de reconnaissance ne font pas partie de cette transaction : elles sont enregistrées à part,
tout de suite après chaque appel, et restent si la lecture est refusée (SCHEMA.md, table `reponse_outil`). Tant que
la migration 008 n'existe pas, un bloc reconnu ou des marques sont refusés.

Les rangs et les ordres viennent de la position dans les listes de la lecture en mémoire (modele.py).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path

from .controle import Constat, comparer_au_document, controler, nettoyer_metadonnee
from .modele import BlocLu, LectureLue, PageLue
from .regles import versionnage


class LectureRefusee(Exception):
    """La lecture n'est pas enregistrée ; `constats` dit pourquoi."""

    def __init__(self, constats: list[Constat]):
        self.constats = constats
        super().__init__("lecture refusée :\n" + "\n".join(f"  {c}" for c in constats))


class ActivationRefusee(Exception):
    pass


@dataclass
class Enregistrement:
    document_id: int
    lecture_id: int
    document_cree: bool                 # False : le fichier était déjà dans la base
    signalements: list[Constat] = field(default_factory=list)


def empreinte_fichier(chemin: Path) -> tuple[str, int]:
    """SHA-256 (64 caractères hexadécimaux en minuscules) et taille en octets du fichier."""
    h, taille = hashlib.sha256(), 0
    with open(chemin, "rb") as f:
        while morceau := f.read(1 << 20):
            h.update(morceau)
            taille += len(morceau)
    return h.hexdigest(), taille


def enregistrer(cx, chemin: str | Path, lecture: LectureLue) -> Enregistrement:
    """Contrôle puis écrit la lecture du fichier `chemin`, en entier ou pas du tout. Lève `LectureRefusee`.

    `chemin` doit être le fichier que le lecteur a lu : son empreinte identifie le document."""
    chemin = Path(chemin)
    resultat = controler(lecture)
    if not resultat.anomalies and not chemin.name.strip():
        resultat.anomalies.append(Constat("document", "nom de fichier sans caractère visible"))
    if not resultat.anomalies:
        resultat.anomalies.extend(_pas_encore_enregistrable(lecture))
    if not resultat.anomalies:
        # Aucune lecture faite avec du code de règle non versionné n'entre dans la base (SCHEMA.md, décision 36).
        resultat.anomalies.extend(Constat("lecture", p)
                                  for p in versionnage.verifier_lecture(lecture.regles, lecture.methode))
    if resultat.anomalies:
        raise LectureRefusee(resultat.anomalies)
    empreinte, taille = empreinte_fichier(chemin)
    producteur, createur = nettoyer_metadonnee(lecture.producteur), nettoyer_metadonnee(lecture.createur)

    with cx.transaction():
        ligne = cx.execute(
            "INSERT INTO document (empreinte, nom_fichier, taille_octets, nb_pages, producteur, createur, chiffre)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s) ON CONFLICT (empreinte) DO NOTHING RETURNING id",
            (empreinte, chemin.name, taille, lecture.nb_pages_document, producteur, createur, lecture.chiffre),
        ).fetchone()
        document_cree = ligne is not None
        if document_cree:
            document_id = ligne[0]
        else:
            # Déjà dans la base : on verrouille la ligne le temps de la transaction, et la lecture doit le lire pareil.
            document_id, nb_pages, prod, crea, chiffre = cx.execute(
                "SELECT id, nb_pages, producteur, createur, chiffre FROM document WHERE empreinte = %s FOR UPDATE",
                (empreinte,)).fetchone()
            if ecarts := comparer_au_document(lecture, nb_pages, prod, crea, chiffre):
                raise LectureRefusee(ecarts)
        lecture_id = cx.execute(
            "INSERT INTO lecture (document_id, outil, version_outil, methode, nb_pages_lues, avec_segments)"
            " VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
            (document_id, lecture.outil, lecture.version_outil, lecture.methode, lecture.nb_pages_lues,
             lecture.avec_segments)).fetchone()[0]
        for page in lecture.pages:
            _page(cx, document_id, lecture_id, page)
    return Enregistrement(document_id, lecture_id, document_cree, resultat.signalements)


def _pas_encore_enregistrable(lecture: LectureLue) -> list[Constat]:
    """Les blocs reconnus et les marques attendent la migration 008 (tables `reponse_outil` et `marque`, colonne
    `bloc.reponse_outil_id`) : refusés clairement plutôt qu'écrits à moitié."""
    constats = []
    for page in lecture.pages:
        for j, bloc in enumerate(page.blocs, start=1):
            if bloc.source_texte == "reconnu" or any(li.marques for li in bloc.lignes):
                constats.append(Constat(f"page {page.numero}, bloc {j}", "bloc reconnu ou marques : pas encore "
                                        "enregistrables (migration 008 à venir)"))
    return constats


def _page(cx, document_id: int, lecture_id: int, page: PageLue) -> None:
    page_id = cx.execute(
        "INSERT INTO page (lecture_id, numero, largeur, hauteur, rotation) VALUES (%s, %s, %s, %s, %s) RETURNING id",
        (lecture_id, page.numero, page.largeur, page.hauteur, page.rotation)).fetchone()[0]
    for ordre, bloc in enumerate(page.blocs, start=1):
        _bloc(cx, document_id, lecture_id, page_id, page.numero, ordre, bloc)


def _ids(cur) -> list[int]:
    """Les id rendus par un executemany(..., returning=True), dans l'ordre des lignes envoyées."""
    ids = []
    while True:
        ids.append(cur.fetchone()[0])
        if not cur.nextset():
            return ids


def _bloc(cx, document_id: int, lecture_id: int, page_id: int, numero_page: int, ordre: int, bloc: BlocLu) -> None:
    """Le bloc, ses lignes et ses cases. La lecture (et, pour une ligne, la page) de chacun est écrite explicitement :
    la base vérifie qu'elle est celle du parent (migration 013, SCHEMA.md, décision 42). Le bloc porte aussi le
    document de sa lecture et le numéro de sa page, que la base vérifie de même (migration 014, décision 43)."""
    r = bloc.rectangle
    bloc_id = cx.execute(
        "INSERT INTO bloc (lecture_id, document_id, page_id, numero_page, ordre, type_bloc, zone, x0, y0, x1, y1,"
        " outil, version_outil, source_texte, regle_aiguillage)"
        " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
        (lecture_id, document_id, page_id, numero_page, ordre, bloc.type_bloc, bloc.zone, r.x0, r.y0, r.x1, r.y1,
         bloc.outil, bloc.version_outil, bloc.source_texte, bloc.regle_aiguillage)).fetchone()[0]
    with cx.cursor() as cur:
        if bloc.lignes:
            cur.executemany(
                "INSERT INTO ligne (lecture_id, page_id, bloc_id, rang, texte, x0, y0, x1, y1)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
                [(lecture_id, page_id, bloc_id, rang, li.texte, li.rectangle.x0, li.rectangle.y0, li.rectangle.x1, li.rectangle.y1)
                 for rang, li in enumerate(bloc.lignes, start=1)], returning=True)
            segments = [(ligne_id, s.debut, s.fin, s.police, s.taille, s.gras, s.italique, s.couleur)
                        for ligne_id, li in zip(_ids(cur), bloc.lignes, strict=True) for s in li.segments]
            if segments:
                cur.executemany(
                    "INSERT INTO segment (ligne_id, debut, fin, police, taille, gras, italique, couleur)"
                    " VALUES (%s, %s, %s, %s, %s, %s, %s, %s)", segments)
        if bloc.cellules:
            cur.executemany(
                "INSERT INTO cellule (lecture_id, bloc_id, rangee, colonne, fusion_rangees, fusion_colonnes, entete,"
                " texte, x0, y0, x1, y1) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                [(lecture_id, bloc_id, c.rangee, c.colonne, c.fusion_rangees, c.fusion_colonnes, c.entete, c.texte,
                  c.rectangle.x0, c.rectangle.y0, c.rectangle.x1, c.rectangle.y1) for c in bloc.cellules])


def activer(cx, lecture_id: int, raison: str, decide_par: str) -> int | None:
    """Retient la lecture pour son document : une inscription au journal `activation` (SCHEMA.md, décision 32). La
    lecture elle-même ne change pas ; l'ancienne reste dans la base, simplement plus retenue.

    Refuse une lecture inconnue ou incomplète (moins de pages lues que le document n'en a), et une raison ou un
    décideur sans caractère visible. Si la lecture est déjà retenue, rien n'est inscrit. Rend l'id de la lecture
    retenue avant, ou None."""
    for nom, valeur in (("raison", raison), ("decide_par", decide_par)):
        if not isinstance(valeur, str) or not valeur.strip():
            raise ActivationRefusee(f"{nom} sans caractère visible")
    with cx.transaction():
        ligne = cx.execute("SELECT l.document_id, l.nb_pages_lues, d.nb_pages FROM lecture l"
                           " JOIN document d ON d.id = l.document_id WHERE l.id = %s", (lecture_id,)).fetchone()
        if ligne is None:
            raise ActivationRefusee(f"lecture {lecture_id} inconnue")
        document_id, lues, nb_pages = ligne
        if lues < nb_pages:
            raise ActivationRefusee(f"lecture {lecture_id} incomplète : {lues} pages lues sur {nb_pages}")
        # Verrou sur le document : deux activations simultanées pour un même document passent l'une après l'autre.
        cx.execute("SELECT 1 FROM document WHERE id = %s FOR UPDATE", (document_id,))
        avant = retenue(cx, document_id)
        if avant != lecture_id:
            cx.execute("INSERT INTO activation (document_id, lecture_id, raison, decide_par) VALUES (%s, %s, %s, %s)",
                       (document_id, lecture_id, raison, decide_par))
    return avant


def retenue(cx, document_id: int) -> int | None:
    """La lecture retenue du document (vue `lecture_retenue`), ou None."""
    ligne = cx.execute("SELECT lecture_id FROM lecture_retenue WHERE document_id = %s", (document_id,)).fetchone()
    return ligne[0] if ligne else None
