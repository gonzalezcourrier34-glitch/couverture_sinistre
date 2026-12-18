"""Effet de la migration 014 sur la vraie base, lu comme `lecteur`, en lecture seule.

Ce qu'il relève :
- le nombre de lignes de chaque table de la couche document ; le 16 déc. 2026, avant la 013, toutes sont vides ;
- les colonnes que la 014 ajoute (`bloc.document_id`, `bloc.numero_page`, `bloc.vise_une_retenue`,
  `reponse_outil.retenue`, `reponse_outil.vise_une_retenue`) : aucune avant la 014, les cinq après, dont les trois
  colonnes calculées (`GENERATED ALWAYS`) ;
- les quatre clés composées de la 014, avec leur action à la suppression et leur report : absentes avant ; après,
  `bloc_document_de_sa_lecture` sans action et vérifiée en fin de transaction (erreur n° 53), `bloc_numero_de_sa_page`
  en cascade, les deux autres sans action ;
- la définition de `reponse_outil_reglages_taille` (mesure sur la valeur refaite, erreur n° 52) et le nombre de
  contrôles de forme `_outil_forme` et `_version_forme` (6 après la 014) ;
- les règles générales de SCHEMA.md lues dans le catalogue, R14b et R16 (`schema_base.regles_generales`, la même
  fonction que `pg --comparer` et les tests) : aucune violée, avant comme après ;
- les déclencheurs `<table>_figee` du gel de la 009 et ceux qui ne sont pas actifs : aucun, avant comme après ;
- l'ordre des deux chemins vers les blocs à la suppression d'une lecture (pour mémoire : il ne change plus rien) ;
- le compteur d'OID du serveur au dernier point de contrôle (`pg_control_checkpoint`), si `lecteur` a le droit de
  lancer cette fonction ; sinon il le dit, sans chercher une autre voie.

Il ne lit ni mot de passe ni aucune donnée des tables (seulement leur nombre de lignes), et n'écrit rien : il affiche
seulement. Il n'importe rien de `tests/`.

Il se connecte comme `lecteur` (`pg.ouvrir_lecteur(pg.parametres_lecteur())`, bdd/SCHEMA.md, décision 39), après les
sept contrôles de la connexion de lecture ; jamais comme `couverture`. Si le mot de passe de `lecteur` manque, ou si
un contrôle refuse, il s'arrête. Le mot de passe n'est jamais affiché.

Usage, depuis la racine du dépôt :
    uv run python outils/effet_014.py
"""

from pathlib import Path

from couverture import pg, schema_base
from couverture.config import charger_env

RACINE = Path(__file__).resolve().parents[1]

TABLES = ("document", "lecture", "page", "bloc", "ligne", "segment", "marque", "cellule", "section", "entree_sommaire",
          "renvoi", "controle_document", "rattachement", "activation", "relecture", "reponse_outil")
COLONNES_014 = (("bloc", "document_id"), ("bloc", "numero_page"), ("bloc", "vise_une_retenue"),
                ("reponse_outil", "retenue"), ("reponse_outil", "vise_une_retenue"))
CLES_014 = ("reponse_outil_doublon_de_meme_appel", "bloc_reponse_de_sa_page", "bloc_document_de_sa_lecture",
            "bloc_numero_de_sa_page")
SUPPRESSION = {"a": "sans action", "r": "RESTRICT", "c": "CASCADE", "n": "SET NULL", "d": "SET DEFAULT"}


def relever() -> dict:
    """Lit, comme `lecteur`, ce que la 014 change, et ce qui doit rester tel quel."""
    with pg.ouvrir_lecteur(pg.parametres_lecteur()) as cx:
        lignes = {t: cx.execute(f"SELECT count(*) FROM public.{t}").fetchone()[0] for t in TABLES}
        colonnes = {}
        for t, c in COLONNES_014:
            r = cx.execute("SELECT is_nullable, is_generated FROM information_schema.columns"
                           " WHERE table_schema = 'public' AND table_name = %s AND column_name = %s", (t, c)).fetchone()
            if r:
                colonnes[f"{t}.{c}"] = ("obligatoire" if r[0] == "NO" else "facultative") + (
                    ", calculée" if r[1] == "ALWAYS" else "")
        cles = {nom: f"{SUPPRESSION[action]}" + (", fin de transaction" if differee else "")
                for nom, action, differee in cx.execute(
                    "SELECT conname, confdeltype, condeferred FROM pg_constraint WHERE contype = 'f'"
                    " AND conname = ANY(%s) ORDER BY conname", (list(CLES_014),)).fetchall()}
        taille = cx.execute("SELECT pg_get_constraintdef(oid) FROM pg_constraint"
                            " WHERE conname = 'reponse_outil_reglages_taille'").fetchone()
        formes = cx.execute(r"SELECT count(*) FROM pg_constraint WHERE contype = 'c'"
                            r" AND conname ~ '_(outil|version)_forme$'").fetchone()[0]
        regles = schema_base.regles_generales(cx)
        gels = dict(cx.execute(r"SELECT tgname, tgenabled FROM pg_trigger WHERE NOT tgisinternal"
                               r" AND tgname LIKE '%\_figee'").fetchall())
        ordre = [c for (c,) in cx.execute(
            "SELECT c.conname FROM pg_trigger g JOIN pg_constraint c ON c.oid = g.tgconstraint"
            " JOIN pg_proc f ON f.oid = g.tgfoid WHERE g.tgrelid = 'public.lecture'::regclass"
            " AND f.proname LIKE 'RI\\_FKey\\_%\\_del'"
            " AND c.conname IN ('bloc_document_de_sa_lecture', 'page_lecture_id_fkey') ORDER BY g.tgname").fetchall()]
        permis = cx.execute("SELECT has_function_privilege('pg_catalog.pg_control_checkpoint()', 'EXECUTE')"
                            ).fetchone()[0]
        oid = cx.execute("SELECT next_oid FROM pg_catalog.pg_control_checkpoint()").fetchone()[0] if permis else None
    return {"lignes": lignes, "colonnes": colonnes, "cles": cles, "taille": taille[0] if taille else None,
            "formes": formes, "regles": regles, "gels": gels, "ordre": ordre, "oid_permis": permis, "oid": oid}


if __name__ == "__main__":
    charger_env(RACINE / ".env")   # le .env de la racine du dépôt, d'où que l'on lance (comme releve_serveur.py)
    r = relever()
    for table, n in r["lignes"].items():
        print(f"{table} : {n} ligne(s)")
    print(f"colonnes de la 014 ({len(r['colonnes'])}) :", r["colonnes"] or "aucune")
    print(f"clés composées de la 014 ({len(r['cles'])}) :", r["cles"] or "aucune")
    print("reponse_outil_reglages_taille :", r["taille"] or "absente")
    print("contrôles de forme « outil-version » :", r["formes"])
    print(f"règles générales violées (R14b, R16) : {len(r['regles'])}")
    for regle in r["regles"]:
        print(f"  ! {regle}")
    print(f"déclencheurs _figee : {len(r['gels'])}, non actifs : {[n for n, e in r['gels'].items() if e != 'O']}")
    print("ordre des chemins vers les blocs (suppression d'une lecture) :", r["ordre"])
    if r["oid_permis"]:
        print("compteur d'OID au dernier point de contrôle :", r["oid"])
    else:
        print("compteur d'OID : `lecteur` n'a pas le droit de lancer pg_control_checkpoint() ; non relevé")
