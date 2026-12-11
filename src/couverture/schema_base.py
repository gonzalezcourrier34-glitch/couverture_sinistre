"""Comparer la structure de la vraie base à celle de ses migrations (`couverture pg --comparer`).

`bdd/SCHEMA.md` décrit la base après toutes les migrations écrites ; un test le vérifie sur une base jetable
(`tests/test_bdd_schema.py`). La vraie base peut être en retard : on la compare donc à une **base jetable qui a reçu
exactement les mêmes migrations qu'elle** (vérifiées par leurs empreintes). Sans écart, elle est conforme à ses
migrations ; à jour, elle est donc conforme à SCHEMA.md (par le test ci-dessus).

- La vraie base n'est que **lue** : la session est en lecture seule, PostgreSQL refuse toute écriture.
- La base jetable (`couverture_comparaison_<aléatoire>`) est créée sur le même serveur, puis effacée, même en cas
  d'échec.
- On compare la **structure**, jamais les données : extensions, tables et colonnes, contraintes, index, vues,
  fonctions et déclencheurs, types. Les objets créés par une extension (pgvector) ne sont pas comparés un par un :
  l'extension et sa version suffisent.
"""

from __future__ import annotations

import dataclasses
import secrets
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import psycopg

from . import migrations as mg
from . import pg

PREFIXE_JETABLE = "couverture_comparaison_"

# Ce qu'on relève de la structure : nom de la sorte d'objet → requête qui rend (clé, définition).
_PAS_D_EXTENSION = "NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid = {oid} AND d.deptype = 'e')"
REQUETES = {
    "extension": "SELECT extname, extversion FROM pg_extension",
    "colonne": """
        SELECT table_name || '.' || column_name,
               concat_ws(' ', data_type, character_maximum_length, numeric_precision, numeric_scale,
                         'position ' || ordinal_position, CASE is_nullable WHEN 'NO' THEN 'NOT NULL' END,
                         'défaut ' || column_default, CASE is_identity WHEN 'YES' THEN 'identité ' || identity_generation END)
        FROM information_schema.columns WHERE table_schema = 'public'""",
    "contrainte": """
        SELECT c.conrelid::regclass::text || '.' || c.conname, c.contype::text || ' ' || pg_get_constraintdef(c.oid)
        FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace
        WHERE n.nspname = 'public' AND c.conrelid <> 0""",
    "index": "SELECT tablename || '.' || indexname, indexdef FROM pg_indexes WHERE schemaname = 'public'",
    "vue": "SELECT viewname, definition FROM pg_views WHERE schemaname = 'public'",
    "fonction": f"""
        SELECT p.oid::regprocedure::text, pg_get_functiondef(p.oid)
        FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
        WHERE n.nspname = 'public' AND {_PAS_D_EXTENSION.format(oid='p.oid')}""",
    "déclencheur": """
        SELECT t.tgrelid::regclass::text || '.' || t.tgname, pg_get_triggerdef(t.oid) || ' ' || t.tgenabled::text
        FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND NOT t.tgisinternal""",
    "type": f"""
        SELECT t.typname, t.typtype::text || ' ' || coalesce(pg_catalog.format_type(t.typbasetype, t.typtypmod), '')
               || ' ' || coalesce((SELECT string_agg(e.enumlabel, ',' ORDER BY e.enumsortorder)
                                   FROM pg_enum e WHERE e.enumtypid = t.oid), '')
        FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace
        WHERE n.nspname = 'public' AND t.typtype IN ('e', 'd') AND {_PAS_D_EXTENSION.format(oid='t.oid')}""",
}


@dataclass
class Comparaison:
    """Le résultat de `comparer`."""

    appliquees: list[mg.Appliquee] = field(default_factory=list)
    en_attente: list[mg.Migration] = field(default_factory=list)
    problemes: list[str] = field(default_factory=list)   # dossier et suivi incohérents : rien n'a été comparé
    ecarts: list[str] = field(default_factory=list)
    nombres: dict[str, int] = field(default_factory=dict)  # objets comparés, par sorte

    @property
    def conforme(self) -> bool:
        return not self.problemes and not self.ecarts


def structure(cx: psycopg.Connection) -> dict[str, dict[str, str]]:
    """La structure d'une base : pour chaque sorte d'objet, clé → définition. Ne fait que lire."""
    return {sorte: {cle: str(definition) for cle, definition in cx.execute(requete).fetchall()}
            for sorte, requete in REQUETES.items()}


def ecarts(vraie: dict[str, dict[str, str]], attendue: dict[str, dict[str, str]]) -> list[str]:
    """Les différences entre la structure de la vraie base et celle attendue, une phrase par différence."""
    resultat = []
    for sorte in REQUETES:
        a, b = vraie.get(sorte, {}), attendue.get(sorte, {})
        for cle in sorted(set(a) | set(b)):
            if cle not in a:
                resultat.append(f"{sorte} {cle} : absent de la vraie base")
            elif cle not in b:
                resultat.append(f"{sorte} {cle} : dans la vraie base, mais créé par aucune migration")
            elif a[cle] != b[cle]:
                resultat.append(f"{sorte} {cle} : « {a[cle]} » dans la vraie base, « {b[cle]} » attendu")
    return resultat


def ouvrir_en_lecture(p: pg.Parametres) -> psycopg.Connection:
    """Une connexion où PostgreSQL refuse toute écriture (session en lecture seule)."""
    cx = pg.ouvrir(p)
    cx.autocommit = True
    cx.execute("SET default_transaction_read_only = on")
    return cx


def _structure_jetable(p: pg.Parametres, appliquees: list[mg.Migration]) -> dict[str, dict[str, str]]:
    """Crée une base jetable sur le même serveur, y applique `appliquees`, relève sa structure, puis l'efface."""
    nom = PREFIXE_JETABLE + secrets.token_hex(4)
    if nom == p.base:
        raise pg.ErreurPG(f"refus : la base jetable porterait le nom de la vraie base ({nom})")
    admin = pg.ouvrir(dataclasses.replace(p, base="postgres"))
    admin.autocommit = True
    try:
        admin.execute(f'CREATE DATABASE "{nom}"')
        try:
            with tempfile.TemporaryDirectory() as dossier:
                for m in appliquees:
                    (Path(dossier) / m.chemin.name).write_bytes(m.texte.encode("utf-8"))
                with pg.ouvrir(dataclasses.replace(p, base=nom)) as cx:
                    mg.migrer(cx, dossier, rapporter=lambda _: None)
                    cx.autocommit = True
                    return structure(cx)
        finally:
            admin.execute(f'DROP DATABASE IF EXISTS "{nom}" WITH (FORCE)')
    finally:
        admin.close()


def comparer(lecture: pg.Parametres, ecriture: pg.Parametres, dossier: str | Path = mg.DOSSIER) -> Comparaison:
    """Compare la structure de la base à celle d'une base jetable qui a reçu les mêmes migrations. La base est lue
    avec `lecture` (pour la vraie base : `lecteur`, décision 39), en session en lecture seule ; la base jetable est
    créée et effacée avec `ecriture` (`couverture`). N'écrit rien dans la base lue. Si le dossier et la table de suivi
    ne concordent pas (migration appliquée modifiée…), ne compare rien et rend les problèmes."""
    if (lecture.hote, lecture.port, lecture.base) != (ecriture.hote, ecriture.port, ecriture.base):
        raise pg.ErreurPG("refus : les paramètres de lecture et d'écriture ne visent pas le même serveur et la même "
                          "base")
    fichiers = mg.lister(dossier)
    with ouvrir_en_lecture(lecture) as cx:
        etat = mg.comparer(fichiers, mg.lire_appliquees(cx))
        vraie = structure(cx)
    resultat = Comparaison(appliquees=etat.appliquees, en_attente=etat.en_attente, problemes=list(etat.problemes))
    if resultat.problemes:
        return resultat
    faits = {a.numero for a in etat.appliquees}
    attendue = _structure_jetable(ecriture, [f for f in fichiers if f.numero in faits])
    if not etat.suivi_present:
        # Aucune migration appliquée : la jetable a reçu la seule table de suivi, que la vraie base n'a pas.
        attendue = {sorte: {k: v for k, v in objets.items() if not k.startswith(mg.TABLE_SUIVI)}
                    for sorte, objets in attendue.items()}
    resultat.ecarts = ecarts(vraie, attendue)
    resultat.nombres = {sorte: len(objets) for sorte, objets in attendue.items()}
    return resultat
