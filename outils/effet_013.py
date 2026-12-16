"""Effet de la migration 013 sur la vraie base, lu comme `lecteur`, en lecture seule.

Ce qu'il relève :
- le nombre de lignes de chaque table de la couche document (`lecture`, `page`, `bloc`… `reponse_outil`) ; le
  16 déc. 2026, avant la 013, toutes sont vides ;
- les colonnes que la 013 ajoute (`lecture_id` de `bloc`, `ligne`, `cellule`, `renvoi`, `rattachement` ; `page_id`
  de `ligne`) : aucune avant la 013, les six après ;
- le nombre de clés étrangères composées `…_meme_lecture` et `…_meme_page` : 0 avant la 013, 20 après ;
- les déclencheurs `<table>_figee` du gel de la 009, tirés de la base, et ceux qui ne sont pas actifs : aucun, avant
  comme après.

Il ne lit ni mot de passe ni aucune donnée des tables (seulement leur nombre de lignes), et n'écrit rien : il affiche
seulement.

Il se connecte comme `lecteur` (`pg.ouvrir_lecteur(pg.parametres_lecteur())`, bdd/SCHEMA.md, décision 39), après les
sept contrôles de la connexion de lecture ; jamais comme `couverture`. Si le mot de passe de `lecteur` manque, ou si
un contrôle refuse, il s'arrête. Le mot de passe n'est jamais affiché.

Usage, depuis la racine du dépôt :
    uv run python outils/effet_013.py
"""

from pathlib import Path

from couverture import pg
from couverture.config import charger_env

RACINE = Path(__file__).resolve().parents[1]

TABLES = ("document", "lecture", "page", "bloc", "ligne", "segment", "marque", "cellule", "section", "entree_sommaire",
          "renvoi", "controle_document", "rattachement", "activation", "relecture", "reponse_outil")
COLONNES_013 = (("bloc", "lecture_id"), ("ligne", "lecture_id"), ("ligne", "page_id"), ("cellule", "lecture_id"),
                ("renvoi", "lecture_id"), ("rattachement", "lecture_id"))


def relever() -> dict:
    """Lit, comme `lecteur`, ce que la 013 change : lignes par table, colonnes ajoutées, clés composées, gel."""
    with pg.ouvrir_lecteur(pg.parametres_lecteur()) as cx:
        lignes = {t: cx.execute(f"SELECT count(*) FROM public.{t}").fetchone()[0] for t in TABLES}
        presentes = [f"{t}.{c}" for t, c in COLONNES_013
                     if cx.execute("SELECT 1 FROM information_schema.columns WHERE table_schema = 'public'"
                                   " AND table_name = %s AND column_name = %s", (t, c)).fetchone()]
        cles = cx.execute("SELECT count(*) FROM pg_constraint WHERE contype = 'f'"
                          " AND conname ~ '_meme_(lecture|page)$'").fetchone()[0]
        gels = dict(cx.execute(r"SELECT tgname, tgenabled FROM pg_trigger WHERE NOT tgisinternal"
                               r" AND tgname LIKE '%\_figee'").fetchall())
    return {"lignes": lignes, "colonnes": presentes, "cles": cles, "gels": gels}


if __name__ == "__main__":
    charger_env(RACINE / ".env")   # le .env de la racine du dépôt, d'où que l'on lance (comme releve_serveur.py)
    r = relever()
    for table, n in r["lignes"].items():
        print(f"{table} : {n} ligne(s)")
    print("colonnes de la 013 :", r["colonnes"])
    print("clés _meme_ :", r["cles"])
    print(f"déclencheurs _figee : {len(r['gels'])}, non actifs : {[n for n, e in r['gels'].items() if e != 'O']}")
