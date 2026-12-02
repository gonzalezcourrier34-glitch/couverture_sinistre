"""Migrations de la base PostgreSQL : des fichiers SQL numérotés, appliqués dans l'ordre (bdd/SCHEMA.md, « Migrations »).

  bdd/migrations/000_vector.sql, 001_document_lecture.sql, …   # NNN_nom.sql, à partir de 000, sans trou

La table `migration_appliquee` note chaque migration appliquée (numéro, nom, empreinte SHA-256, date). Une migration
appliquée ne se modifie jamais : si son fichier a changé, le programme refuse de continuer. Chaque migration passe
dans une transaction, avec sa ligne de suivi ; en cas d'erreur, rien n'est gardé et le programme s'arrête.

L'empreinte se calcule sur le texte du fichier sans BOM et avec des fins de ligne LF : un fichier réenregistré sous
Windows (BOM, CRLF) garde la même empreinte.

`etat()` ne modifie rien ; seul `migrer()` écrit (et crée la table de suivi si elle manque).
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import psycopg

DOSSIER = Path("bdd/migrations")
TABLE_SUIVI = "migration_appliquee"
MOTIF = re.compile(r"^(\d{3})_([a-z0-9_]+)\.sql$")
VERROU = 7_202_612  # clé du verrou pg_advisory_lock : un seul `--migrer` à la fois

CREER_SUIVI = f"""
CREATE TABLE IF NOT EXISTS {TABLE_SUIVI} (
    numero       integer PRIMARY KEY CHECK (numero >= 0),
    nom          text NOT NULL CHECK (nom <> ''),
    empreinte    char(64) NOT NULL CHECK (empreinte ~ '^[0-9a-f]{{64}}$'),
    appliquee_le timestamptz NOT NULL DEFAULT now()
)
"""


class ErreurMigration(RuntimeError):
    """Dossier de migrations incohérent, migration appliquée modifiée, ou migration en échec."""


@dataclass(frozen=True)
class Migration:
    """Un fichier de bdd/migrations/."""

    numero: int
    nom: str
    chemin: Path
    texte: str
    empreinte: str


@dataclass(frozen=True)
class Appliquee:
    """Une ligne de la table de suivi."""

    numero: int
    nom: str
    empreinte: str
    appliquee_le: datetime | None = None


@dataclass
class Etat:
    """Comparaison entre le dossier et la base."""

    suivi_present: bool
    appliquees: list[Appliquee] = field(default_factory=list)
    en_attente: list[Migration] = field(default_factory=list)
    problemes: list[str] = field(default_factory=list)


def texte_normalise(brut: bytes) -> str:
    """Le texte d'un fichier de migration, sans BOM et avec des fins de ligne LF."""
    if brut.startswith(b"\xef\xbb\xbf"):
        brut = brut[3:]
    return brut.replace(b"\r\n", b"\n").decode("utf-8")


def empreinte(texte: str) -> str:
    """SHA-256 du texte normalisé, en hexadécimal minuscule."""
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def lister(dossier: str | Path = DOSSIER) -> list[Migration]:
    """Les migrations du dossier, dans l'ordre. Erreur si un `.sql` est mal nommé, ou si les numéros ont un doublon
    ou un trou (ils doivent aller de 000 à N sans manque)."""
    dossier = Path(dossier)
    if not dossier.is_dir():
        raise ErreurMigration(f"dossier des migrations introuvable : {dossier}")
    migrations: dict[int, Migration] = {}
    for chemin in sorted(dossier.glob("*.sql")):
        m = MOTIF.match(chemin.name)
        if not m:
            raise ErreurMigration(f"nom de migration invalide : {chemin.name} (attendu : NNN_nom.sql, en minuscules)")
        numero = int(m.group(1))
        if numero in migrations:
            raise ErreurMigration(f"deux migrations portent le numéro {numero:03d} : "
                                  f"{migrations[numero].chemin.name} et {chemin.name}")
        texte = texte_normalise(chemin.read_bytes())
        migrations[numero] = Migration(numero, m.group(2), chemin, texte, empreinte(texte))
    for attendu, numero in enumerate(sorted(migrations)):
        if numero != attendu:
            raise ErreurMigration(f"numéro manquant : {attendu:03d} (les numéros vont de 000 à N, sans trou)")
    return [migrations[n] for n in sorted(migrations)]


def comparer(fichiers: list[Migration], appliquees: list[Appliquee] | None) -> Etat:
    """Compare le dossier à la table de suivi (`None` : la table n'existe pas). Ne touche pas à la base."""
    etat = Etat(suivi_present=appliquees is not None, appliquees=list(appliquees or []))
    par_numero = {f.numero: f for f in fichiers}
    for a in etat.appliquees:
        f = par_numero.get(a.numero)
        if f is None:
            etat.problemes.append(f"la migration appliquée {a.numero:03d}_{a.nom} n'a plus de fichier")
        elif f.nom != a.nom:
            etat.problemes.append(f"la migration {a.numero:03d} a changé de nom : appliquée sous « {a.nom} », "
                                  f"fichier « {f.chemin.name} »")
        elif f.empreinte != a.empreinte.strip():
            etat.problemes.append(f"la migration appliquée {f.chemin.name} a été modifiée "
                                  f"(empreinte en base {a.empreinte.strip()}, fichier {f.empreinte}) : "
                                  "remettre le fichier d'origine et écrire une nouvelle migration")
    faits = {a.numero for a in etat.appliquees}
    etat.en_attente = [f for f in fichiers if f.numero not in faits]
    if faits and etat.en_attente and etat.en_attente[0].numero < max(faits):
        etat.problemes.append(f"la migration {etat.en_attente[0].chemin.name} est en attente alors qu'une migration "
                              f"plus récente ({max(faits):03d}) est déjà appliquée")
    return etat


def lire_appliquees(cx: psycopg.Connection) -> list[Appliquee] | None:
    """Les migrations notées dans la table de suivi, ou `None` si la table n'existe pas. Ne modifie rien, et ne laisse
    pas de transaction ouverte derrière elle (sauf si l'appelant en avait une)."""
    with cx.transaction():
        if cx.execute("SELECT to_regclass(%s)", (TABLE_SUIVI,)).fetchone()[0] is None:
            return None
        lignes = cx.execute(f"SELECT numero, nom, empreinte, appliquee_le FROM {TABLE_SUIVI} "
                            "ORDER BY numero").fetchall()
    return [Appliquee(*ligne) for ligne in lignes]


def etat(cx: psycopg.Connection, dossier: str | Path = DOSSIER) -> Etat:
    """Migrations appliquées, en attente, et problèmes. Ne modifie rien dans la base."""
    return comparer(lister(dossier), lire_appliquees(cx))


def migrer(cx: psycopg.Connection, dossier: str | Path = DOSSIER, rapporter=print) -> list[Migration]:
    """Applique les migrations en attente, chacune dans sa transaction. Rend celles qui ont été appliquées.

    Refuse de commencer s'il y a un problème (migration appliquée modifiée…). Une migration en échec est annulée en
    entier, et les suivantes ne sont pas tentées. `cx` doit être une connexion sans transaction en cours.
    """
    fichiers = lister(dossier)
    if cx.info.transaction_status != psycopg.pq.TransactionStatus.IDLE:
        raise ErreurMigration("une transaction est en cours sur cette connexion : la valider ou l'annuler avant de migrer")
    ancien_autocommit = cx.autocommit
    cx.autocommit = True  # chaque `cx.transaction()` est alors une vraie transaction, validée ou annulée en entier
    try:
        cx.execute("SELECT pg_advisory_lock(%s)", (VERROU,))
        try:
            with cx.transaction():
                cx.execute(CREER_SUIVI)
            e = comparer(fichiers, lire_appliquees(cx))
            if e.problemes:
                raise ErreurMigration("migration impossible :\n- " + "\n- ".join(e.problemes))
            faites = []
            for m in e.en_attente:
                try:
                    with cx.transaction():
                        cx.execute(m.texte)
                        cx.execute(f"INSERT INTO {TABLE_SUIVI} (numero, nom, empreinte) VALUES (%s, %s, %s)",
                                   (m.numero, m.nom, m.empreinte))
                except psycopg.Error as err:
                    raise ErreurMigration(f"échec de {m.chemin.name}, rien n'en est gardé : {str(err).strip()}") from err
                rapporter(f"appliquée : {m.chemin.name}")
                faites.append(m)
            return faites
        finally:
            cx.execute("SELECT pg_advisory_unlock(%s)", (VERROU,))
    finally:
        cx.autocommit = ancien_autocommit
