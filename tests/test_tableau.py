"""Le tableau de bord (`couverture tableau`) : chaque lecture sur des fichiers d'essai, puis la rédaction."""

import json
from pathlib import Path

from couverture import tableau as tb
from couverture.sqlite import ouvrir

JUNIT = """<?xml version="1.0" encoding="utf-8"?><testsuites><testsuite name="pytest" errors="1" failures="2"
 skipped="3" tests="20" time="125.4"></testsuite></testsuites>"""


def test_lire_junit(tmp_path):
    f = tmp_path / "junit.xml"
    f.write_text(JUNIT, encoding="utf-8")
    assert tb.lire_junit(f) == {"reussis": 14, "echoues": 3, "sautes": 3, "duree_s": 125}


def test_lire_couverture_par_paquet(tmp_path):
    def fichier(couvertes, lignes):
        return {"summary": {"covered_lines": couvertes, "num_statements": lignes}}
    f = tmp_path / "cov.json"
    f.write_text(json.dumps({"totals": {"percent_covered": 71.234}, "files": {
        "src\\couverture\\__init__.py": fichier(1, 1),
        "src\\couverture\\llm.py": fichier(30, 40),
        "src/couverture/document/modele.py": fichier(45, 50),
        "src/couverture/document/regles/versionnage.py": fichier(5, 50),
    }}), encoding="utf-8")
    assert tb.lire_couverture(f) == {"total": 71.2, "paquets": {"document": 50.0, "llm": 75.0}}


def test_mesures_titres_dates_mot_pour_mot(tmp_path):
    f = tmp_path / "METRIQUES.md"
    f.write_text("## 4. Les portes\n**1er déc. : pas une mesure**\n## 5. Dernières mesures\n\nIntro **en gras**.\n\n"
                 "**9 déc. 2026 : l'extraction, v3** (critères…)\n- détail\n**4 déc. 2026 : la structure** suite\n"
                 "**3 déc. : sur deux\nlignes** (suite)\n"
                 "## 6. Ce que valent les chiffres\n**8 déc. : hors partie**\n", encoding="utf-8")
    assert tb.mesures(f) == ["9 déc. 2026 : l'extraction, v3", "4 déc. 2026 : la structure",
                             "3 déc. : sur deux lignes"]


def test_metriques_absent_le_tableau_le_dit_sans_s_arreter(tmp_path):
    """Vérification n° 5, constat F : un fichier de docs/ absent ne fait pas tomber le tableau."""
    assert tb.mesures(tmp_path / "absent.md") is None
    texte = tb.rediger(None, [], None, None, (0, 0.0), [], "abc1234", "2026-12-11 10:00", None)
    assert "## Mesures\n\n`docs/METRIQUES.md` absent.\n" in texte


def test_tous_les_fichiers_de_docs_absents(tmp_path, monkeypatch):
    for nom in ("RELEVE_TESTS", "COUTS", "ERREURS", "METRIQUES", "VERIFICATIONS"):
        monkeypatch.setattr(tb, nom, tmp_path / f"{nom}.absent")
    for fonction in (tb.mesures, tb.dernier_releve_console, tb.erreurs, tb.verifications, tb.lire_releve_tests):
        monkeypatch.setattr(fonction, "__defaults__", (tmp_path / "absent",) + fonction.__defaults__[1:])
    monkeypatch.setattr(tb, "garde_fous", lambda avec_base: [])   # pas de sous-processus pytest ici
    monkeypatch.setattr(tb, "TABLEAU", tmp_path / "docs" / "TABLEAU_DE_BORD.md")
    texte = tb.ecrire(tmp_path / "base.sqlite", avec_base=False)
    assert "`docs/METRIQUES.md` absent." in texte and "Registre `docs/VERIFICATIONS.md` absent." in texte
    assert (tmp_path / "docs" / "TABLEAU_DE_BORD.md").read_text(encoding="utf-8") == texte


def test_mesures_du_projet_lues():
    titres = tb.mesures()
    assert len(titres) > 50 and titres[0].startswith("9 déc. 2026")


def test_tableaux_markdown_et_dernier_releve(tmp_path):
    f = tmp_path / "couts.md"
    assert tb.dernier_releve_console(f) is None
    f.write_text("# Coûts\n\n| Date | Montant | Remarque |\n|---|---|---|\n", encoding="utf-8")
    assert tb.dernier_releve_console(f) is None
    f.write_text(f.read_text(encoding="utf-8") + "| 1er déc. | 41,20 € | depuis le début |\n"
                 "| 10 déc. | 43,05 € | |\n", encoding="utf-8")
    assert tb.dernier_releve_console(f) == ["10 déc.", "43,05 €", ""]


def test_erreurs_par_rubrique_gravite_et_etat(tmp_path):
    f = tmp_path / "erreurs.md"
    en_tete = ["| N° | Constat | Erreur | Gravité | Source | État |", "|---|---|---|---|---|---|"]
    f.write_text("\n".join([
        "# Erreurs", "", "## Gravité", "", "- **haute** : …", "", "## Refonte", "", *en_tete,
        "| 10 | 9 déc. | a | haute | x | ouverte |", "",
        "## v4 (archivée) : leçons pour la couche métier", "", "Texte.", "", *en_tete,
        "| 1 | 9 déc. | b | Haute | y | Ouverte |",
        "| 7 | 9 déc. | c | basse | z | corrigée (`abc123`) |", ""]), encoding="utf-8")
    assert tb.erreurs(f) == [{"rubrique": "Refonte", "numero": "10", "gravite": "haute", "etat": "ouverte"},
                             {"rubrique": "v4", "numero": "1", "gravite": "haute", "etat": "ouverte"},
                             {"rubrique": "v4", "numero": "7", "gravite": "basse", "etat": "corrigée"}]
    assert tb.erreurs(tmp_path / "absent.md") == []


def test_erreurs_du_projet_lues():
    lues = tb.erreurs()
    assert {e["rubrique"] for e in lues} == {"Refonte", "Mesure", "v4"}
    assert all(e["gravite"] in {"haute", "moyenne", "basse"} and e["etat"] in {"ouverte", "corrigée"} for e in lues)


def test_cout_du_journal_en_lecture_seule(tmp_path):
    """Sans base ni journal, le coût est inconnu, pas nul : 0 voudrait dire « rien dépensé » (erreur n° 60). Rien n'est
    créé ni modifié."""
    base = tmp_path / "base.sqlite"
    assert tb.cout_du_journal(base) == "pas de journal" and not base.exists()
    with ouvrir(base) as cx:
        cx.execute("CREATE TABLE autre (x)")
    assert tb.cout_du_journal(base) == "pas de journal"
    with ouvrir(base, lecture_seule=True) as cx:
        assert [r[0] for r in cx.execute("SELECT name FROM sqlite_master")] == ["autre"]   # rien n'a été créé
    with ouvrir(base) as cx:
        cx.execute("CREATE TABLE analyses (cout_usd REAL)")
        cx.executemany("INSERT INTO analyses VALUES (?)", [(0.08,), (None,), (0.09,)])
    n, cout = tb.cout_du_journal(base)
    assert n == 3 and round(cout, 2) == 0.17


def test_cout_inconnu_s_affiche_comme_inconnu():
    texte = tb.rediger(None, [], None, None, "pas de journal", [], "abc1234", "2026-12-22 10:00")
    assert "**Journal des analyses** : coût inconnu (pas de journal)" in texte and "0.00 $" not in texte
    texte = tb.rediger(None, [], None, None, (3, 0.17), [], "abc1234", "2026-12-22 10:00")
    assert "**Journal des analyses** : 3 analyses, 0.17 $" in texte


def test_rediger_sans_releve():
    texte = tb.rediger(None, [tb.GardeFou("Versions des consignes", "ok")], ["9 déc. 2026 : x"], None, (0, 0.0), [],
                       "abc1234", "2026-12-10 18:00")
    assert "Ne pas modifier à la main" in texte
    assert "Aucun relevé : lancer `uv run couverture tableau --tests`" in texte
    assert "| Versions des consignes | ok |  |" in texte
    assert "aucun relevé noté" in texte and "Aucune erreur inscrite" in texte


def test_rediger_complet():
    releve = {"date": "2026-12-10T17:00", "code": "abc1234",
              "tests": {"reussis": 1065, "echoues": 0, "sautes": 1, "duree_s": 555},
              "couverture": {"total": 81.5, "paquets": {"document": 95.0, "llm": 70.0}}}
    texte = tb.rediger(releve, [tb.GardeFou("Base PostgreSQL conforme à ses migrations", "problème", "2 écart(s)")],
                       ["a", "b"], ["10 déc.", "43,05 €", ""], (12, 1.234),
                       [{"rubrique": "Refonte", "gravite": "haute", "etat": "ouverte"},
                        {"rubrique": "v4", "gravite": "haute", "etat": "ouverte"},
                        {"rubrique": "v4", "gravite": "basse", "etat": "ouverte"},
                        {"rubrique": "v4", "gravite": "moyenne", "etat": "corrigée"}],
                       "abc1234", "2026-12-10 18:00")
    assert "| 1065 | 0 | 1 | 9 min 15 s | 81.5 % |" in texte
    assert "`document` 95.0 %, `llm` 70.0 %" in texte
    assert "| problème | 2 écart(s) |" in texte
    assert "10 déc. ; 43,05 €" in texte and "12 analyses, 1.23 $" in texte
    assert "| Refonte | 1 | 1 | 0 | 0 | 0 |" in texte and "| v4 | 2 | 1 | 0 | 1 | 1 |" in texte


def _registre(f):
    """Un registre fabriqué : deux vérifications, puis la partie « Sans vérification », puis le détail d'une
    vérification avec un tableau d'écarts (qui ne doit pas être compté)."""
    f.write_text("\n".join([
        "# Vérifications", "", "Règles.", "",
        "| N° | Date | Résultat vérifié | Vérificateur | Verdict | Décision de Stéphane | État |",
        "|---|---|---|---|---|---|---|",
        "| 1 | 10 déc. | a | x | y | z | close |",
        "| 2 | 11 déc. | b | x | y | z | En cours |", "",
        "## Sans vérification", "", "Texte.", "",
        "| Date | Résultat important | Catégorie | Pourquoi | État |", "|---|---|---|---|---|",
        "| 10 déc. | Migrations 006 à 009 | migration | p | à vérifier |",
        "| 10 déc. | Garde-fou | règle d'architecture | p | exempté par Stéphane : raison |",
        "| 10 déc. | Mesure v3 | mesure | p | vérifié (n° 1) |", "",
        "## N° 1 : détail", "",
        "| Écart | Constat | Qui avait raison | Décision de Stéphane |", "|---|---|---|---|",
        "| e | c | q | d |", ""]), encoding="utf-8")


def test_verifications_lues(tmp_path):
    f = tmp_path / "VERIFICATIONS.md"
    _registre(f)
    v = tb.verifications(f)
    assert v["registre"] == [{"numero": "1", "etat": "close"}, {"numero": "2", "etat": "en cours"}]
    assert [s["etat"].split()[0] for s in v["sans"]] == ["à", "exempté", "vérifié"]
    assert v["sans"][0]["resultat"] == "Migrations 006 à 009"
    assert tb.verifications(tmp_path / "absent.md") is None


def test_rediger_compte_les_verifications(tmp_path):
    f = tmp_path / "VERIFICATIONS.md"
    _registre(f)
    texte = tb.rediger(None, [], [], None, (0, 0.0), [], "abc1234", "2026-12-10 18:00", tb.verifications(f))
    assert "1 close(s), 1 en cours" in texte
    assert "**1 à vérifier**, 1 exempté(s)" in texte
    assert "- Migrations 006 à 009" in texte and "- Garde-fou" not in texte
    absent = tb.rediger(None, [], [], None, (0, 0.0), [], "abc1234", "2026-12-10 18:00", None)
    assert "Registre `docs/VERIFICATIONS.md` absent." in absent
    assert "non reconnu" not in texte                                     # T3 : rien d'inconnu, rien d'affiché


def test_verification_ouverte_comptee():
    """T1 : une vérification « ouverte » est comptée, même suivie d'une précision."""
    verifs = {"registre": [{"numero": "5", "etat": "close (suite : n° 6)"},
                           {"numero": "6", "etat": "ouverte (n° 7 à faire)"}], "sans": []}
    texte = tb.rediger(None, [], [], None, (0, 0.0), [], "abc1234", "2026-12-11 20:00", verifs)
    assert "1 close(s), 0 en cours, 1 ouverte(s)" in texte and "non reconnu" not in texte


def test_etats_non_reconnus_affiches_a_part():
    """T2 : un état inconnu, dans chacune des trois tables, est affiché à part avec sa désignation et son texte."""
    verifs = {"registre": [{"numero": "7", "etat": "en attente"}, {"numero": "8", "etat": "closed"}],
              "sans": [{"resultat": "Migration 012", "etat": "à revoir"}]}
    erreurs = [{"rubrique": "Refonte", "numero": "24", "gravite": "haute", "etat": "suspendue"},
               {"rubrique": "Refonte", "numero": "25", "gravite": "basse", "etat": "ouverte"}]
    texte = tb.rediger(None, [], [], None, (0, 0.0), erreurs, "abc1234", "2026-12-11 20:00", verifs)
    assert "**État non reconnu** : Refonte n° 24 (« suspendue »)." in texte
    assert ("**État non reconnu** : vérification n° 7 (« en attente ») ; vérification n° 8 (« closed ») ; "
            "sans vérification « Migration 012 » (« à revoir »).") in texte
    assert "0 close(s), 0 en cours, 0 ouverte(s)" in texte            # « closed » n'est pas pris pour « close »
    assert "| Refonte | 1 | 0 | 0 | 1 | 0 |" in texte


def test_etats_du_projet_tous_reconnus():
    """T4 : sur les vrais fichiers, aucun état n'est inconnu (sinon, le montrer à Stéphane, pas l'ajouter d'office)."""
    v = tb.verifications()
    assert all(tb.etat_reconnu(r["etat"], tb.ETATS_REGISTRE) for r in v["registre"])
    assert all(tb.etat_reconnu(s["etat"], tb.ETATS_SANS_VERIFICATION) for s in v["sans"])
    assert all(tb.etat_reconnu(e["etat"], tb.ETATS_ERREURS) for e in tb.erreurs())


def test_registre_du_projet_lu():
    """Le vrai registre se lit : au moins la vérification n° 1, close."""
    v = tb.verifications()
    assert v is not None and {"numero": "1", "etat": "close"} in v["registre"]


def test_fichiers_tenus_par_stephane_lisibles():
    """Les deux fichiers créés vides se lisent sans erreur."""
    assert tb.dernier_releve_console() is None or len(tb.dernier_releve_console()) == 3


def test_ecrire_n_ecrit_que_le_tableau(tmp_path, monkeypatch):
    monkeypatch.setattr(tb, "TABLEAU", tmp_path / "TABLEAU_DE_BORD.md")
    monkeypatch.setattr(tb, "garde_fous", lambda avec_base: [tb.GardeFou("essai", "ok")])
    texte = tb.ecrire(Path(tmp_path / "base.sqlite"), avec_base=False)
    assert (tmp_path / "TABLEAU_DE_BORD.md").read_text(encoding="utf-8") == texte
    assert sorted(p.name for p in tmp_path.iterdir()) == ["TABLEAU_DE_BORD.md"]
