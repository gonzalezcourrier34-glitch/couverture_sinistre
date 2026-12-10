"""Lecture de bdd/SCHEMA.md : ce que le document dit de chaque table, pour le comparer à la base migrée.

Le test lit le document lui-même plutôt qu'une copie : si SCHEMA.md et les migrations divergent, il échoue.
Ce qui est lu, table par table :
- le tableau des colonnes : nom et type SQL (`bigint`, généré automatiquement → colonne d'identité) ;
- les puces de « Contraintes » : obligatoire / facultatif, clé primaire, clé étrangère et son `ON DELETE`,
  unicité (`**unique**` sur une colonne, ou `**Unique : (a, b)**`, avec ou sans `NULLS NOT DISTINCT`),
  contrôle de valeur (non vide, positif, au moins, `CHECK`…), valeur par défaut ;
- le tableau « Les migrations prévues » de la section « Migrations » : quelles tables chaque migration crée.
Les contrôles « faits par le code d'insertion » ne sont pas dans la base, et ne sont pas lus.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

SCHEMA = Path(__file__).resolve().parents[1] / "bdd" / "SCHEMA.md"

NOMS = re.compile(r"^((?:`\w+`, )*`\w+`) : (.*)$")
FK = re.compile(r"clé étrangère vers `(\w+)\((\w+)\)`(?:, `ON DELETE ([A-Z ]+)`)?")
UNIQUE_GROUPE = re.compile(r"\*\*unique : \(([^)]*)\)(, avec `NULLS NOT DISTINCT`)?", re.IGNORECASE)
AJOUTEES = re.compile(r"\*\*Ajoutées? par la migration (\d{3})\*\* : (.*)$")
CONTROLE = re.compile(r"non vide|positi|au moins|CHECK|caractère visible|exactement|> ")
TYPE_CHAR = re.compile(r"char\((\d+)\)")
TYPES = {"bigint": "bigint", "integer": "integer", "text": "text", "boolean": "boolean",
         "double precision": "double precision", "timestamptz": "timestamp with time zone", "jsonb": "jsonb",
         "numeric": "numeric", "xid8": "xid8"}


@dataclass
class Colonne:
    nom: str
    type_sql: str               # tel que information_schema l'écrit (`data_type`)
    longueur: int | None = None  # pour char(n)
    identite: bool = False
    obligatoire: bool | None = None
    controlee: bool = False      # SCHEMA.md annonce un contrôle de valeur (CHECK)
    defaut: bool = False         # SCHEMA.md annonce une valeur par défaut


@dataclass
class Table:
    nom: str
    colonnes: dict[str, Colonne] = field(default_factory=dict)
    cle_primaire: tuple[str, ...] = ()
    uniques: set[tuple[tuple[str, ...], bool]] = field(default_factory=set)  # (colonnes, NULLS NOT DISTINCT)
    etrangeres: dict[str, tuple[str, str, str]] = field(default_factory=dict)  # colonne → (table, colonne, ON DELETE)
    ajoutees: dict[str, str] = field(default_factory=dict)  # colonne → fichier de la migration qui l'ajoute ("007")

    def sans(self, retirees: set[str]) -> Table:
        """La même table sans les colonnes `retirees` (ni les clés et unicités qui les utilisent)."""
        return Table(self.nom, {n: c for n, c in self.colonnes.items() if n not in retirees}, self.cle_primaire,
                     {u for u in self.uniques if not set(u[0]) & retirees},
                     {n: e for n, e in self.etrangeres.items() if n not in retirees},
                     {n: m for n, m in self.ajoutees.items() if n not in retirees})


def _noms(texte: str) -> list[str]:
    return re.findall(r"`(\w+)`", texte)


def _type(cellule: str) -> tuple[str, int | None]:
    brut = re.search(r"`([^`]+)`", cellule).group(1)
    if m := TYPE_CHAR.fullmatch(brut):
        return "character", int(m.group(1))
    return TYPES[brut], None


def _sections(texte: str) -> dict[str, str]:
    """Le texte de chaque « ### Table `nom` », jusqu'au titre suivant."""
    morceaux = re.split(r"^(#{2,3} .*)$", texte, flags=re.MULTILINE)
    sections = {}
    for titre, corps in zip(morceaux[1::2], morceaux[2::2], strict=True):
        if m := re.fullmatch(r"### Table `(\w+)`", titre.strip()):
            sections[m.group(1)] = corps
    return sections


def _table(nom: str, corps: str) -> Table:
    t = Table(nom)
    colonnes, contraintes = corps.split("**Contraintes.**")
    contraintes = contraintes.split("**Raison des choix.**")[0]
    colonnes = colonnes.split("| Colonne | Type SQL |")[1].split("\n\n")[0]  # le seul tableau des colonnes
    for ligne in colonnes.splitlines():
        cellules = [c.strip() for c in ligne.strip().strip("|").split("|")]
        if not ligne.startswith("| `") or len(cellules) < 2:
            continue
        type_sql, longueur = _type(cellules[1])
        for n in _noms(cellules[0]):
            t.colonnes[n] = Colonne(n, type_sql, longueur, identite="généré automatiquement" in cellules[1])
    for puce in re.findall(r"^- (.*)$", contraintes, flags=re.MULTILINE):
        if m := AJOUTEES.match(puce):
            # « **Ajoutées par la migration 007** : `a`, `b` et `c`. Suite… » : les colonnes de la première phrase.
            for n in _noms(m.group(2).split(". ")[0]):
                if n in t.colonnes:
                    t.ajoutees[n] = m.group(1)
            continue
        for m in UNIQUE_GROUPE.finditer(puce):
            t.uniques.add((tuple(_noms(m.group(1))), bool(m.group(2))))
        noms: list[str] = []
        for partie in puce.split(" ; "):
            m = NOMS.match(partie)
            if m:
                noms, reste = _noms(m.group(1)), m.group(2)
            elif noms:  # suite de la même colonne : « `numero` : facultatif ; s'il est rempli, non vide »
                reste = partie
            else:
                continue
            for n in noms:
                c = t.colonnes[n]
                if reste.startswith("obligatoire") or "clé primaire" in reste:
                    c.obligatoire = True
                elif reste.startswith("facultati"):
                    c.obligatoire = False
                c.controlee = c.controlee or bool(CONTROLE.search(reste))
                c.defaut = c.defaut or ("par défaut" in reste and "sans valeur par défaut" not in reste)
            if "clé primaire" in reste:
                t.cle_primaire = tuple(noms)
            if re.search(r"\*\*unique\*\*|\*\*unique quand", reste):
                t.uniques.add((tuple(noms), False))
            if fk := FK.search(reste):
                t.etrangeres[noms[0]] = (fk.group(1), fk.group(2), fk.group(3) or "NO ACTION")
    return t


def tables(chemin: Path = SCHEMA) -> dict[str, Table]:
    """Toutes les tables décrites dans SCHEMA.md."""
    return {nom: _table(nom, corps) for nom, corps in _sections(chemin.read_text(encoding="utf-8")).items()}


def tables_ecrites(chemin: Path = SCHEMA) -> dict[str, Table]:
    """Les tables des migrations marquées « écrite », sans les colonnes qu'une migration seulement prévue ajoutera :
    ce que la base migrée doit contenir aujourd'hui."""
    prevues = migrations_prevues(chemin)
    ecrites = {f[:3] for f, _, etat in prevues if etat == "écrite"}
    noms = {t for _, tables, etat in prevues if etat == "écrite" for t in tables}
    return {n: t.sans({c for c, m in t.ajoutees.items() if m not in ecrites})
            for n, t in tables(chemin).items() if n in noms}


def vues_prevues(chemin: Path = SCHEMA) -> dict[str, str]:
    """Les vues annoncées dans « Les migrations prévues » (« vue `nom` ») : nom → état de leur migration."""
    texte = chemin.read_text(encoding="utf-8")
    bloc = texte.split("**Les migrations prévues.**")[1].split("\n\n**")[0]
    vues = {}
    for ligne in bloc.splitlines():
        cellules = [c.strip() for c in ligne.strip().strip("|").split("|")]
        if len(cellules) == 3 and cellules[0].startswith("`"):
            for nom in re.findall(r"vue `(\w+)`", cellules[1]):
                vues[nom] = cellules[2]
    return vues


def migrations_prevues(chemin: Path = SCHEMA) -> list[tuple[str, list[str], str]]:
    """Le tableau « Les migrations prévues » : (fichier, tables créées, état)."""
    texte = chemin.read_text(encoding="utf-8")
    bloc = texte.split("**Les migrations prévues.**")[1].split("\n\n**")[0]
    documentees = set(tables(chemin))
    lignes = []
    for ligne in bloc.splitlines():
        cellules = [c.strip() for c in ligne.strip().strip("|").split("|")]
        if len(cellules) == 3 and cellules[0].startswith("`"):
            fichier = _noms(cellules[0].replace(".sql", ""))[0] + ".sql"
            lignes.append((fichier, [n for n in _noms(cellules[1]) if n in documentees], cellules[2]))
    return lignes
