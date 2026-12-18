"""La base migrée correspond-elle à bdd/SCHEMA.md ? Tables, colonnes, types, obligatoire/facultatif, clés, unicités,
contrôles et valeurs par défaut, lus dans le document (schema_doc.py) et comparés au catalogue de PostgreSQL.

Les tables vérifiées sont celles des migrations marquées « écrite » dans SCHEMA.md. La base est jetable
(`couverture_test_…`) ; le test est sauté si le serveur ne répond pas."""

import re
from pathlib import Path

import schema_doc
from couverture import migrations as mg
from couverture import pg

MIGRATIONS = Path(__file__).resolve().parents[1] / "bdd" / "migrations"
SUPPRESSION = {"a": "NO ACTION", "r": "RESTRICT", "c": "CASCADE", "n": "SET NULL", "d": "SET DEFAULT"}


def test_migrations_ecrites_et_fichiers_concordent():
    """Les fichiers de bdd/migrations/ sont exactement les migrations marquées « écrite » dans SCHEMA.md."""
    ecrites = [f for f, _, etat in schema_doc.migrations_prevues() if etat == "écrite"]
    assert [m.chemin.name for m in mg.lister(MIGRATIONS)] == ecrites


def test_le_document_se_lit():
    """Garde-fou du lecteur : il trouve bien les colonnes et contraintes de document et lecture."""
    t = schema_doc.tables()
    assert set(t["document"].colonnes) == {"id", "empreinte", "nom_fichier", "taille_octets", "nb_pages", "producteur",
                                           "createur", "chiffre", "ajoute_le"}
    assert t["document"].colonnes["empreinte"].longueur == 64
    assert {"outil", "version_outil", "source_texte"} <= set(t["bloc"].colonnes)
    assert t["bloc"].colonnes["source_texte"].obligatoire is False and t["bloc"].colonnes["outil"].controlee
    assert t["bloc"].ajoutees == {"outil": "007", "version_outil": "007", "source_texte": "007",
                                  "reponse_outil_id": "008", "regle_aiguillage": "009", "lecture_id": "013",
                                  "document_id": "014", "numero_page": "014", "vise_une_retenue": "014"}
    assert t["lecture"].etrangeres["document_id"] == ("document", "id", "RESTRICT")
    assert not t["reponse_outil"].colonnes["reglages"].defaut      # « sans valeur par défaut » n'en annonce pas une
    assert all(c.obligatoire is not None for table in t.values() for c in table.colonnes.values())


def test_une_migration_prevue_n_est_pas_attendue_en_base():
    """Ce qu'une migration seulement « prévue » ajoutera (table, colonne, clé) n'est pas cherché dans la base."""
    prevues = {f[:3] for f, _, etat in schema_doc.migrations_prevues() if etat != "écrite"}
    ecrites = schema_doc.tables_ecrites()
    for nom, table in schema_doc.tables().items():
        if nom not in ecrites:
            continue
        futures = {c for c, m in table.ajoutees.items() if m in prevues}
        assert not futures & set(ecrites[nom].colonnes)
        assert not futures & set(ecrites[nom].etrangeres)


def _base(cx, table):
    colonnes = {
        nom: (type_, longueur, nullable == "NO", identite == "YES" and generation == "ALWAYS", defaut is not None)
        for nom, type_, longueur, nullable, identite, generation, defaut in cx.execute(
            "SELECT column_name, data_type, character_maximum_length, is_nullable, is_identity, identity_generation,"
            " column_default FROM information_schema.columns WHERE table_schema = 'public' AND table_name = %s",
            (table,)).fetchall()
    }
    contraintes = cx.execute(
        """SELECT c.contype,
                  array(SELECT a.attname FROM unnest(c.conkey) WITH ORDINALITY k(n, o)
                        JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = k.n ORDER BY k.o),
                  c.confrelid::regclass::text,
                  array(SELECT a.attname FROM unnest(c.confkey) k(n)
                        JOIN pg_attribute a ON a.attrelid = c.confrelid AND a.attnum = k.n),
                  c.confdeltype, coalesce(i.indnullsnotdistinct, false)
           FROM pg_constraint c LEFT JOIN pg_index i ON i.indexrelid = c.conindid
           WHERE c.conrelid = %s::regclass""", (table,)).fetchall()
    return colonnes, contraintes


def ecarts_avec_schema(cx, attendues: set[str]) -> list[str]:
    """Les écarts entre la base et SCHEMA.md, pour les tables `attendues` ; liste vide si tout correspond."""
    doc = schema_doc.tables_ecrites()  # sans les colonnes qu'une migration seulement prévue ajoutera
    presentes = {n for (n,) in cx.execute("SELECT table_name FROM information_schema.tables "
                                          "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'").fetchall()}
    ecarts = []
    if presentes - {mg.TABLE_SUIVI} != attendues:
        ecarts.append(f"tables {sorted(presentes - {mg.TABLE_SUIVI})} au lieu de {sorted(attendues)}")
    for nom in sorted(attendues):
        t = doc[nom]
        colonnes, contraintes = _base(cx, nom)
        if set(colonnes) != set(t.colonnes):
            ecarts.append(f"{nom} : colonnes {sorted(colonnes)} au lieu de {sorted(t.colonnes)}")
            continue
        controlees = {col for type_, cols, *_ in contraintes if type_ == "c" for col in cols}
        for c in t.colonnes.values():
            type_, longueur, non_nul, identite, defaut = colonnes[c.nom]
            if (type_, longueur) != (c.type_sql, c.longueur):
                ecarts.append(f"{nom}.{c.nom} : type {type_}({longueur}) au lieu de {c.type_sql}({c.longueur})")
            if non_nul != c.obligatoire:
                ecarts.append(f"{nom}.{c.nom} : {'obligatoire' if non_nul else 'facultatif'} dans la base")
            if identite != c.identite:
                ecarts.append(f"{nom}.{c.nom} : identité {identite} au lieu de {c.identite}")
            if c.controlee and c.nom not in controlees:
                ecarts.append(f"{nom}.{c.nom} : aucun CHECK alors que SCHEMA.md annonce un contrôle")
            if c.defaut and not defaut:
                ecarts.append(f"{nom}.{c.nom} : pas de valeur par défaut")
        cle = [tuple(cols) for type_, cols, *_ in contraintes if type_ == "p"]
        if cle != [t.cle_primaire]:
            ecarts.append(f"{nom} : clé primaire {cle} au lieu de {t.cle_primaire}")
        uniques = {(tuple(sorted(cols)), nnd) for type_, cols, _, _, _, nnd in contraintes if type_ == "u"}
        if uniques != {(tuple(sorted(cols)), nnd) for cols, nnd in t.uniques}:
            ecarts.append(f"{nom} : unicités {sorted(uniques)} au lieu de {sorted(t.uniques)}")
        etrangeres = {cols[0]: (cible, cibles[0], SUPPRESSION[sup])
                      for type_, cols, cible, cibles, sup, _ in contraintes if type_ == "f"}
        if etrangeres != t.etrangeres:
            ecarts.append(f"{nom} : clés étrangères {etrangeres} au lieu de {t.etrangeres}")
        indexees = {col for (col,) in cx.execute(
            """SELECT a.attname FROM pg_index i
               JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = i.indkey[0]
               WHERE i.indrelid = %s::regclass AND i.indpred IS NULL""", (nom,)).fetchall()}
        for col in sorted(set(etrangeres) - indexees):
            ecarts.append(f"{nom}.{col} : clé étrangère sans index (règle générale de SCHEMA.md)")
        bornees = {col for col, definition in cx.execute(
            """SELECT a.attname, pg_get_constraintdef(c.oid) FROM pg_constraint c
               JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = ANY (c.conkey)
               WHERE c.conrelid = %s::regclass AND c.contype = 'c'""", (nom,)).fetchall()
                   if re.search(rf"\b{col}\b < '?Infinity'?", definition)}
        for c in t.colonnes.values():
            if c.type_sql == "double precision" and c.nom not in bornees:
                ecarts.append(f"{nom}.{c.nom} : pas de contrôle « nombre fini » (règle générale de SCHEMA.md)")
    return ecarts


def tables_ecrites() -> set[str]:
    """Les tables créées par les migrations marquées « écrite » (une table seulement prévue n'est pas en base)."""
    return set(schema_doc.tables_ecrites())


def test_la_base_correspond_a_schema_md(base_migree):
    ecarts = ecarts_avec_schema(base_migree, tables_ecrites())
    assert not ecarts, "écarts entre la base et SCHEMA.md :\n" + "\n".join(ecarts)


def copier_migrations_sauf(dossier, faussee):
    """Copie les vraies migrations dans `dossier`, sauf celle que le test va fausser."""
    for m in mg.lister(MIGRATIONS):
        if m.chemin.name != faussee:
            (dossier / m.chemin.name).write_text(m.chemin.read_text(encoding="utf-8"), encoding="utf-8")


def test_un_ecart_est_detecte(base_test, tmp_path):
    """Preuve que la comparaison sert : une migration 001 volontairement fausse est prise en défaut, écart par écart."""
    copier_migrations_sauf(tmp_path, "001_document_lecture.sql")
    juste = (MIGRATIONS / "001_document_lecture.sql").read_text(encoding="utf-8")
    fausse = (juste.replace("char(64) NOT NULL UNIQUE", "char(32) NOT NULL UNIQUE")    # mauvais type
                   .replace("nom_fichier   text NOT NULL", "nom_fichier   text")        # devenu facultatif
                   .replace("CHECK (nb_pages > 0)", "")                                 # contrôle oublié
                   .replace("ON DELETE RESTRICT", "ON DELETE CASCADE")                  # mauvaise suppression
                   .replace("avec_segments boolean NOT NULL DEFAULT false",
                            "avec_segments boolean NOT NULL")                           # défaut oublié
                   .replace("CREATE INDEX lecture_document_id", "-- CREATE INDEX lecture_document_id"))  # index oublié
    assert fausse != juste
    (tmp_path / "001_document_lecture.sql").write_text(fausse, encoding="utf-8")
    with pg.ouvrir(base_test) as cx:
        mg.migrer(cx, tmp_path, rapporter=lambda _: None)
        cx.commit()
        ecarts = "\n".join(ecarts_avec_schema(cx, {"document", "lecture"}))
    assert "document.empreinte : type character(32)" in ecarts
    assert "document.nom_fichier : facultatif" in ecarts
    assert "document.nb_pages : aucun CHECK" in ecarts
    assert "'CASCADE'" in ecarts
    assert "lecture.avec_segments : pas de valeur par défaut" in ecarts
    assert "lecture.document_id : clé étrangère sans index" in ecarts


def test_un_nombre_non_borne_est_detecte(base_test, tmp_path):
    """Preuve que la règle « nombre fini » est vérifiée : une 002 qui oublie la borne de x0 est prise en défaut."""
    copier_migrations_sauf(tmp_path, "002_page_bloc.sql")
    juste = (MIGRATIONS / "002_page_bloc.sql").read_text(encoding="utf-8")
    fausse = juste.replace("CHECK (x0 >= 0 AND x0 < 'Infinity')", "CHECK (x0 >= 0)")
    assert fausse != juste
    (tmp_path / "002_page_bloc.sql").write_text(fausse, encoding="utf-8")
    with pg.ouvrir(base_test) as cx:
        mg.migrer(cx, tmp_path, rapporter=lambda _: None)
        cx.commit()
        ecarts = ecarts_avec_schema(cx, tables_ecrites())
    assert ecarts == ["bloc.x0 : pas de contrôle « nombre fini » (règle générale de SCHEMA.md)"]


def test_les_vues_correspondent_a_schema_md(base_migree):
    """Les vues de la base sont exactement celles des migrations marquées « écrite » dans SCHEMA.md."""
    attendues = {nom for nom, etat in schema_doc.vues_prevues().items() if etat == "écrite"}
    presentes = {n for (n,) in base_migree.execute(
        "SELECT table_name FROM information_schema.views WHERE table_schema = 'public'").fetchall()}
    assert presentes == attendues


# --- Règles générales ajoutées après la vérification n° 14 (erreurs n° 52 et 53) ------------------------------------

# Une cascade vers une table gardée, depuis un parent que la garde n'accepte pas, mais sans risque : la raison est
# écrite dans SCHEMA.md (« Une suppression ne dépend pas de l'ordre des déclencheurs de clé »).
CASCADES_SANS_RISQUE = {"section_parent_id_meme_lecture"}


def cascades_hors_garde(cx) -> list[str]:
    """Critère R14b (erreur n° 53) : chaque clé `ON DELETE CASCADE` vers une table gardée par un déclencheur
    `<table>_en_cascade` (migration 009) part d'un parent que ce déclencheur accepte ; sinon la suppression dépend de
    l'ordre où PostgreSQL déclenche les clés, donc des OID."""
    gardes = {}
    for table, args in cx.execute("SELECT tgrelid::regclass::text, encode(tgargs, 'escape') FROM pg_trigger"
                                  " WHERE NOT tgisinternal AND tgname LIKE '%\\_en\\_cascade'").fetchall():
        gardes[table] = args.split("\\000")[:-1][0::2]
    assert gardes, "aucun déclencheur `_en_cascade` trouvé"
    return [f"{parent} → {enfant} ({nom}) : cascade depuis un parent que `{enfant}_en_cascade` n'accepte pas"
            f" ({', '.join(gardes[enfant])}) (règle générale de SCHEMA.md)"
            for parent, enfant, nom in cx.execute(
                "SELECT confrelid::regclass::text, conrelid::regclass::text, conname FROM pg_constraint"
                " WHERE contype = 'f' AND confdeltype = 'c' AND connamespace = 'public'::regnamespace"
                " ORDER BY 2, 1, 3").fetchall()
            if enfant in gardes and parent not in gardes[enfant] and nom not in CASCADES_SANS_RISQUE]


MESURES_DE_STOCKAGE = re.compile(r"pg_column_(?:size|compression|toast_chunk_id)\s*\(")
SOURCES_DE_REGLES = (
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


def mesures_de_forme_rangee(cx) -> list[str]:
    """Critère R16 (erreur n° 52) : aucune règle de la base ne mesure une colonne nue par `pg_column_size`,
    `pg_column_compression` ou `pg_column_toast_chunk_id`. Une colonne nue arrive compressée ou non selon son chemin
    (`INSERT … SELECT`, restauration) ; une valeur refaite (`colonne::text::jsonb`) ne l'est jamais."""
    fautes = []
    for genre, sql in SOURCES_DE_REGLES:
        for nom, texte in cx.execute(sql).fetchall():
            for m in MESURES_DE_STOCKAGE.finditer(texte or ""):
                arg = _argument(texte, m.end())
                if re.fullmatch(r'"?[a-z_][a-z0-9_]*"?', arg):
                    fautes.append(f"{genre} {nom} : {m.group(0)}{arg}) mesure la forme rangée d'une colonne"
                                  " (règle générale de SCHEMA.md)")
    return fautes


def test_aucune_cascade_hors_garde(base_migree):
    assert cascades_hors_garde(base_migree) == []


def test_aucune_regle_sur_la_forme_rangee(base_migree):
    assert mesures_de_forme_rangee(base_migree) == []


def _migrer_014_faussee(base_test, tmp_path, avant, apres):
    copier_migrations_sauf(tmp_path, "014_reponse_de_son_appel.sql")
    juste = (MIGRATIONS / "014_reponse_de_son_appel.sql").read_text(encoding="utf-8")
    assert juste.count(avant) == 1
    (tmp_path / "014_reponse_de_son_appel.sql").write_text(juste.replace(avant, apres), encoding="utf-8")
    cx = pg.ouvrir(base_test)
    mg.migrer(cx, tmp_path, rapporter=lambda _: None)
    return cx


def test_une_cascade_hors_garde_est_detectee(base_test, tmp_path):
    """Preuve que R14b sert : la 014 avant sa correction (cascade directe lecture → bloc) est prise en défaut."""
    with _migrer_014_faussee(base_test, tmp_path, "REFERENCES lecture (id, document_id) DEFERRABLE INITIALLY DEFERRED,",
                             "REFERENCES lecture (id, document_id) ON DELETE CASCADE,") as cx:
        fautes = cascades_hors_garde(cx)
    assert [f.split(" : ")[0] for f in fautes] == ["lecture → bloc (bloc_document_de_sa_lecture)"]


def test_une_regle_sur_la_forme_rangee_est_detectee(base_test, tmp_path):
    """Preuve que R16 sert : la 014 avant sa correction (`pg_column_size(reglages)`) est prise en défaut."""
    with _migrer_014_faussee(base_test, tmp_path, "CHECK (pg_column_size(reglages::text::jsonb) <= 1024)",
                             "CHECK (pg_column_size(reglages) <= 1024)") as cx:
        fautes = mesures_de_forme_rangee(cx)
    assert [f.split(" mesure")[0] for f in fautes] == [
        "contrainte reponse_outil.reponse_outil_reglages_taille : pg_column_size(reglages)"]
