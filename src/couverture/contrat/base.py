"""Stockage multi-contrats (SQLite).

Chaque contrat est lu et découpé une seule fois, à l'ingestion. Les questions
portent ensuite sur un contrat précis : on ne mélange jamais les clauses de deux contrats.

Tables :
  contrats(id, assureur, produit, version, fichier, empreinte, statut, rapport, texte_brut, ingere_le)
  clauses(contrat_id, id, ordre, article, groupe, titre, chemin, texte, type, pages)
  renvois(contrat_id, source_id, cible_id)

Une base créée avant le 18 nov. 2026 peut garder les tables `vecteurs` et `compilations` des méthodes
retirées : elles ne sont plus lues.
"""

from __future__ import annotations

import json
from datetime import datetime, UTC
from pathlib import Path

from pydantic import BaseModel

from ..models import Clause, TypeClause
from ..sqlite import ouvrir

SCHEMA = """
CREATE TABLE IF NOT EXISTS contrats (
    id TEXT PRIMARY KEY,
    assureur TEXT, produit TEXT, version TEXT,
    fichier TEXT, empreinte TEXT,
    statut TEXT, rapport TEXT,
    texte_brut TEXT,
    ingere_le TEXT
);
CREATE TABLE IF NOT EXISTS clauses (
    contrat_id TEXT REFERENCES contrats(id) ON DELETE CASCADE,
    id TEXT, ordre INTEGER, article TEXT, groupe TEXT,
    titre TEXT, chemin TEXT, texte TEXT, type TEXT, pages TEXT,
    PRIMARY KEY (contrat_id, id)
);
CREATE TABLE IF NOT EXISTS renvois (
    contrat_id TEXT REFERENCES contrats(id) ON DELETE CASCADE,
    source_id TEXT, cible_id TEXT
);
CREATE INDEX IF NOT EXISTS idx_clauses_type ON clauses(contrat_id, type);
CREATE INDEX IF NOT EXISTS idx_clauses_groupe ON clauses(contrat_id, groupe);
"""


class Contrat(BaseModel):
    """Un contrat de la base : ses métadonnées, son statut d'ingestion et le rapport des contrôles."""

    id: str
    assureur: str = ""
    produit: str = ""
    version: str = ""
    fichier: str = ""
    empreinte: str = ""
    statut: str = ""
    rapport: dict = {}
    ingere_le: str = ""


class Base:
    """La base SQLite : contrats, clauses et renvois. Chaque opération ouvre sa connexion et la ferme.

    Créer une `Base` ne touche pas au disque : le fichier et ses tables ne sont créés qu'à la première opération. Une
    commande qui ne s'en sert pas (`pg`, `noms`, `versions`…) n'ouvre donc pas la base de la v4 (erreur n° 60)."""

    def __init__(self, chemin: str | Path):
        self.chemin = str(chemin)
        self._prete = False

    def _cx(self):
        if not self._prete:
            Path(self.chemin).parent.mkdir(parents=True, exist_ok=True)
            with ouvrir(self.chemin, cles_etrangeres=True) as cx:
                cx.executescript(SCHEMA)
            self._prete = True
        return ouvrir(self.chemin, cles_etrangeres=True)

    def enregistrer(self, contrat: Contrat, clauses: list[Clause], texte_brut: str) -> None:
        """Remplace entièrement le contrat (ré-ingestion idempotente)."""
        contrat.ingere_le = datetime.now(UTC).isoformat(timespec="seconds")
        with self._cx() as cx:
            cx.execute("DELETE FROM contrats WHERE id = ?", (contrat.id,))
            cx.execute(
                "INSERT INTO contrats VALUES (?,?,?,?,?,?,?,?,?,?)",
                (contrat.id, contrat.assureur, contrat.produit, contrat.version, contrat.fichier,
                 contrat.empreinte, contrat.statut, json.dumps(contrat.rapport, ensure_ascii=False),
                 texte_brut, contrat.ingere_le),
            )
            cx.executemany(
                "INSERT INTO clauses VALUES (?,?,?,?,?,?,?,?,?,?)",
                [
                    (contrat.id, c.id, i, c.article, c.groupe, c.titre, json.dumps(c.chemin, ensure_ascii=False),
                     c.texte, c.type.value, json.dumps(c.pages))
                    for i, c in enumerate(clauses)
                ],
            )
            cx.executemany(
                "INSERT INTO renvois VALUES (?,?,?)",
                [(contrat.id, c.id, cible) for c in clauses for cible in c.renvois],
            )

    def contrats(self) -> list[Contrat]:
        """Tous les contrats, triés par identifiant."""
        with self._cx() as cx:
            lignes = cx.execute(
                "SELECT id, assureur, produit, version, fichier, empreinte, statut, rapport, ingere_le FROM contrats ORDER BY id"
            ).fetchall()
        return [
            Contrat(id=l[0], assureur=l[1], produit=l[2], version=l[3], fichier=l[4], empreinte=l[5],
                    statut=l[6], rapport=json.loads(l[7] or "{}"), ingere_le=l[8])
            for l in lignes
        ]

    def contrat(self, contrat_id: str) -> Contrat:
        """Un contrat ; `KeyError` s'il est inconnu."""
        for c in self.contrats():
            if c.id == contrat_id:
                return c
        raise KeyError(f"Contrat inconnu : {contrat_id}")

    def empreinte(self, contrat_id: str) -> str | None:
        """L'empreinte du fichier ingéré (un fichier inchangé n'est pas relu) ; rien si le contrat est inconnu."""
        with self._cx() as cx:
            l = cx.execute("SELECT empreinte FROM contrats WHERE id = ?", (contrat_id,)).fetchone()
        return l[0] if l else None

    def texte_brut(self, contrat_id: str) -> str:
        """Le texte du contrat tel qu'il a été lu, avant découpage ; `KeyError` s'il est inconnu."""
        with self._cx() as cx:
            l = cx.execute("SELECT texte_brut FROM contrats WHERE id = ?", (contrat_id,)).fetchone()
        if not l:
            raise KeyError(f"Contrat inconnu : {contrat_id}")
        return l[0]

    def clauses(self, contrat_id: str) -> list[Clause]:
        """Les clauses d'un contrat, dans l'ordre du document, chacune avec ses renvois."""
        with self._cx() as cx:
            lignes = cx.execute(
                "SELECT id, article, groupe, titre, chemin, texte, type, pages FROM clauses "
                "WHERE contrat_id = ? ORDER BY ordre",
                (contrat_id,),
            ).fetchall()
            renvois = cx.execute("SELECT source_id, cible_id FROM renvois WHERE contrat_id = ?", (contrat_id,)).fetchall()
        par_source: dict[str, list[str]] = {}
        for s, c in renvois:
            par_source.setdefault(s, []).append(c)
        if not lignes:
            raise KeyError(f"Contrat inconnu ou vide : {contrat_id}")
        return [
            Clause(id=l[0], article=l[1], groupe=l[2], titre=l[3], chemin=json.loads(l[4]), texte=l[5],
                   type=TypeClause(l[6]), pages=json.loads(l[7]), renvois=par_source.get(l[0], []))
            for l in lignes
        ]

    def supprimer(self, contrat_id: str) -> None:
        """Retire un contrat et tout ce qui en dépend (clauses, renvois)."""
        with self._cx() as cx:
            cx.execute("DELETE FROM contrats WHERE id = ?", (contrat_id,))
