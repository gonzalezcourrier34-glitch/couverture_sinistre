"""Comparer la structure de la vraie base à celle de ses migrations (`couverture pg --comparer`).

`bdd/SCHEMA.md` décrit la base après toutes les migrations écrites ; un test le vérifie sur une base jetable
(`tests/test_bdd_schema.py`). La vraie base peut être en retard : on la compare donc à une **base jetable qui a reçu
exactement les mêmes migrations qu'elle** (vérifiées par leurs empreintes). Sans écart, elle est conforme à ses
migrations ; à jour, elle est donc conforme à SCHEMA.md (par le test ci-dessus).

- La vraie base n'est que **lue**, comme `lecteur` (`pg.ouvrir_lecteur` : session en lecture seule dès l'ouverture,
  aucun droit d'écriture, contrôlés avant toute lecture).
- La base jetable (`couverture_comparaison_<aléatoire>`) est créée sur le **serveur de test séparé**
  (`pg.parametres_essais`, ses deux garde-fous ; erreur n° 14), jamais sur celui de la vraie base, puis effacée,
  même en cas d'échec. Les deux serveurs viennent de la même image : la version de PostgreSQL est comparée, celle de
  pgvector aussi (avec les extensions).
- On compare la **structure**, jamais les données : extensions, tables et colonnes, contraintes, index, vues,
  fonctions et déclencheurs, types. Les objets créés par une extension (pgvector) ne sont pas comparés un par un :
  l'extension et sa version suffisent.
- On contrôle aussi, sur la vraie base, deux **règles générales** de `bdd/SCHEMA.md`, lues dans le catalogue
  (`regles_generales`) : une suppression ne dépend pas de l'ordre des déclencheurs de clé (critère R14b, erreur
  n° 53), aucune règle ne dépend de la forme rangée d'une valeur (critère R16, erreur n° 52). Une base qui en viole
  une n'est pas conforme, même identique à ses migrations. Les tests de schéma appellent les mêmes fonctions : une
  seule source.
"""

from __future__ import annotations

import dataclasses
import re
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
    "version du serveur": "SELECT 'PostgreSQL', current_setting('server_version_num')",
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
    # Les droits d'exécution des fonctions du catalogue que ferme la migration 012, et d'elles seules (les autres droits
    # ne sont pas encore comparés). Le propriétaire est nommé « propriétaire » : ce n'est pas le même rôle sur les deux
    # serveurs.
    "droit d'exécution": f"""
        SELECT p.oid::regprocedure::text,
               coalesce((SELECT string_agg(qui, ', ' ORDER BY qui)
                         FROM (SELECT CASE WHEN a.grantee = 0 THEN 'PUBLIC'
                                           WHEN a.grantee = p.proowner THEN 'propriétaire'
                                           ELSE a.grantee::regrole::text END AS qui
                               FROM aclexplode(coalesce(p.proacl, acldefault('f', p.proowner))) a
                               WHERE a.privilege_type = 'EXECUTE') x), 'personne')
        FROM pg_proc p
        WHERE p.oid::regprocedure::text IN ({", ".join(f"'{f}'" for f in (
            "lo_create(oid)", "lo_creat(integer)", "lo_from_bytea(oid,bytea)",
            "pg_logical_emit_message(boolean,text,text,boolean)",
            "pg_logical_emit_message(boolean,text,bytea,boolean)"))})""",
}


@dataclass
class Comparaison:
    """Le résultat de `comparer`."""

    appliquees: list[mg.Appliquee] = field(default_factory=list)
    en_attente: list[mg.Migration] = field(default_factory=list)
    problemes: list[str] = field(default_factory=list)   # dossier et suivi incohérents : rien n'a été comparé
    ecarts: list[str] = field(default_factory=list)
    nombres: dict[str, int] = field(default_factory=dict)  # objets comparés, par sorte
    regles: list[str] = field(default_factory=list)   # règles générales de SCHEMA.md violées par la vraie base

    @property
    def conforme(self) -> bool:
        return not self.problemes and not self.ecarts and not self.regles


def structure(cx: psycopg.Connection) -> dict[str, dict[str, str]]:
    """La structure d'une base : pour chaque sorte d'objet, clé → définition. Ne fait que lire."""
    return {sorte: {cle: str(definition) for cle, definition in cx.execute(requete).fetchall()}
            for sorte, requete in REQUETES.items()}


# --- Règles générales de SCHEMA.md, lues dans le catalogue (vérification n° 14, erreurs n° 52 et 53) ----------------

# Une cascade vers une table gardée, depuis un parent que la garde n'accepte pas, mais sans risque : la raison est
# écrite dans SCHEMA.md (« Une suppression ne dépend pas de l'ordre des déclencheurs de clé »).
CASCADES_SANS_RISQUE = frozenset({"section_parent_id_meme_lecture"})


def cascades_hors_garde(cx: psycopg.Connection) -> list[str]:
    """Critère R14b (erreur n° 53) : chaque clé `ON DELETE CASCADE` vers une table gardée par un déclencheur
    `<table>_en_cascade` (migration 009) part d'un parent que ce déclencheur accepte ; sinon la suppression dépend de
    l'ordre où PostgreSQL déclenche les clés, donc des OID. Rend une phrase par clé fautive. Ne fait que lire."""
    gardes = {}
    for table, args in cx.execute("SELECT tgrelid::regclass::text, encode(tgargs, 'escape') FROM pg_trigger"
                                  " WHERE NOT tgisinternal AND tgname LIKE '%\\_en\\_cascade'").fetchall():
        gardes[table] = args.split("\\000")[:-1][0::2]
    return [f"{parent} → {enfant} ({nom}) : cascade depuis un parent que `{enfant}_en_cascade` n'accepte pas"
            f" ({', '.join(gardes[enfant])}) (règle générale de SCHEMA.md)"
            for parent, enfant, nom in cx.execute(
                "SELECT confrelid::regclass::text, conrelid::regclass::text, conname FROM pg_constraint"
                " WHERE contype = 'f' AND confdeltype = 'c' AND connamespace = 'public'::regnamespace"
                " ORDER BY 2, 1, 3").fetchall()
            if enfant in gardes and parent not in gardes[enfant] and nom not in CASCADES_SANS_RISQUE]


_MESURES_DE_STOCKAGE = re.compile(r"pg_column_(?:size|compression|toast_chunk_id)\s*\(")
_SOURCES_DE_REGLES = (
    ("contrainte", "SELECT conrelid::regclass || '.' || conname, pg_get_constraintdef(oid) FROM pg_constraint"
                   " WHERE connamespace = 'public'::regnamespace"),
    ("index", "SELECT indexrelid::regclass::text, pg_get_indexdef(indexrelid) FROM pg_index i"
              " JOIN pg_class c ON c.oid = i.indrelid WHERE c.relnamespace = 'public'::regnamespace"),
    ("colonne calculée ou valeur par défaut", "SELECT adrelid::regclass || '.' || adnum, pg_get_expr(adbin, adrelid)"
                                              " FROM pg_attrdef a JOIN pg_class c ON c.oid = a.adrelid"
                                              " WHERE c.relnamespace = 'public'::regnamespace"),
    ("fonction", "SELECT proname, prosrc FROM pg_proc WHERE pronamespace = 'public'::regnamespace"),
    ("vue", "SELECT oid::regclass::text, pg_get_viewdef(oid) FROM pg_class"
            " WHERE relkind IN ('v', 'm') AND relnamespace = 'public'::regnamespace"),
    ("déclencheur", "SELECT tgname, pg_get_triggerdef(oid) FROM pg_trigger WHERE NOT tgisinternal"),
    ("politique", "SELECT polname, concat_ws(' ', pg_get_expr(polqual, polrelid), pg_get_expr(polwithcheck, polrelid))"
                  " FROM pg_policy"),
)


def _argument(texte: str, debut: int) -> str:
    """L'argument de l'appel ouvert juste avant `debut`, parenthèses équilibrées, sans ses parenthèses extérieures."""
    n, i = 1, debut
    while n:
        n += {"(": 1, ")": -1}.get(texte[i], 0)
        i += 1
    arg = texte[debut:i - 1].strip()
    while arg.startswith("(") and _argument(arg, 1) == arg[1:-1].strip():
        arg = arg[1:-1].strip()
    return arg


def mesures_de_forme_rangee(cx: psycopg.Connection) -> list[str]:
    """Critère R16 (erreur n° 52) : aucune règle de la base ne mesure une colonne nue par `pg_column_size`,
    `pg_column_compression` ou `pg_column_toast_chunk_id`. Une colonne nue arrive compressée ou non selon son chemin
    (`INSERT … SELECT`, restauration) ; une valeur refaite (`colonne::text::jsonb`) ne l'est jamais. Rend une phrase
    par mesure fautive. Ne fait que lire."""
    fautes = []
    for genre, sql in _SOURCES_DE_REGLES:
        for nom, texte in cx.execute(sql).fetchall():
            for m in _MESURES_DE_STOCKAGE.finditer(texte or ""):
                arg = _argument(texte, m.end())
                if re.fullmatch(r'"?[a-z_][a-z0-9_]*"?', arg):
                    fautes.append(f"{genre} {nom} : {m.group(0)}{arg}) mesure la forme rangée d'une colonne"
                                  " (règle générale de SCHEMA.md)")
    return fautes


def regles_generales(cx: psycopg.Connection) -> list[str]:
    """Les règles générales de SCHEMA.md lues dans le catalogue (R14b, R16) que la base viole. Ne fait que lire."""
    return cascades_hors_garde(cx) + mesures_de_forme_rangee(cx)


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


def _exiger_serveur_de_test(p: pg.Parametres) -> None:
    if not isinstance(p, pg.ParametresEssais):
        raise pg.ErreurPG("refus : la base jetable de la comparaison se crée sur le serveur de test "
                          "(pg.parametres_essais), jamais sur le serveur de la vraie base (erreur n° 14)")


def _structure_jetable(p: pg.Parametres, appliquees: list[mg.Migration]) -> dict[str, dict[str, str]]:
    """Crée une base jetable sur le serveur de test, y applique `appliquees`, relève sa structure, puis l'efface. Le
    refus des paramètres ordinaires est ici, là où la base est créée (vérification n° 9, constat E), et pas seulement
    chez l'appelant."""
    _exiger_serveur_de_test(p)
    nom = PREFIXE_JETABLE + secrets.token_hex(4)
    if nom == p.base:
        raise pg.ErreurPG(f"refus : la base jetable porterait le nom de la vraie base ({nom})")
    admin = pg.ouvrir(dataclasses.replace(p, base="postgres"))
    admin.autocommit = True
    try:
        admin.execute(f'CREATE DATABASE "{nom}"')
        try:
            # Une base neuve donne `CONNECT` à tous : `lecteur` pourrait s'y connecter (septième contrôle de
            # `pg.ouvrir_lecteur`, script de serveur 001). `TEMPORARY` reste, comme sur la vraie base.
            admin.execute(f'REVOKE CONNECT ON DATABASE "{nom}" FROM PUBLIC')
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
    avec `lecture` (`lecteur`, décision 39), par `pg.ouvrir_lecteur` et ses contrôles ; la base jetable est créée et
    effacée avec `ecriture`, l'administrateur du serveur de test (`pg.parametres_essais`). N'écrit rien dans la base
    lue. Si le dossier et la table de suivi ne concordent pas (migration appliquée modifiée…), ne compare rien et rend
    les problèmes. Les règles générales lues dans le catalogue (`regles_generales`) sont contrôlées sur la vraie base
    dans tous les cas."""
    _exiger_serveur_de_test(ecriture)   # avant même de lire la vraie base
    fichiers = mg.lister(dossier)
    with pg.ouvrir_lecteur(lecture) as cx:
        etat = mg.comparer(fichiers, mg.lire_appliquees(cx))
        vraie = structure(cx)
        regles = regles_generales(cx)
    resultat = Comparaison(appliquees=etat.appliquees, en_attente=etat.en_attente, problemes=list(etat.problemes),
                           regles=regles)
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
