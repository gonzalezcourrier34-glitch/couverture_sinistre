"""La base SQLite locale : une seule façon d'ouvrir une connexion, qui la ferme toujours (erreur n° 60).

Dans le socle : la v4 (`contrat`, `analyse`) et le suivi du projet (`tableau`) s'en servent, sans que le suivi dépende de
la v4."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def ouvrir(chemin: str | Path, *, lecture_seule: bool = False, cles_etrangeres: bool = False) -> Iterator[sqlite3.Connection]:
    """Une connexion à la base SQLite, toujours fermée à la sortie du bloc (erreur n° 60) : la transaction est validée
    si le bloc finit bien, annulée sinon, puis la connexion est fermée. `with sqlite3.connect(...)` seul valide ou
    annule mais ne ferme pas. En lecture seule, le fichier n'est jamais créé ni modifié."""
    if lecture_seule:
        cx = sqlite3.connect(f"file:{Path(chemin).as_posix()}?mode=ro", uri=True)
    else:
        cx = sqlite3.connect(str(chemin))
    try:
        if cles_etrangeres:
            cx.execute("PRAGMA foreign_keys = ON")
        with cx:
            yield cx
    finally:
        cx.close()
