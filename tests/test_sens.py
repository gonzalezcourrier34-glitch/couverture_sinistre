"""Le sens des garanties et la mesure de la désignation (7.270), avec des vecteurs factices : jamais d'appel."""

import json

from test_clauses import Modele, base  # noqa: F401  (la fixture)

from couverture.analyse import attendu, sens
from couverture.mesure import designation

MOTS = ("tempête", "vol", "frais", "générales")


def faux(textes):
    """Un vecteur par mot-clé présent : assez pour que « tempête » soit proche de la garantie tempête."""
    return [[float(m in t.lower()) + 0.01 for m in MOTS] for t in textes]


def test_le_numero_d_un_article_ramene_a_sa_garantie(base):
    attendu.enregistrer(base, "c1")
    garanties = attendu.garanties(base, "c1")
    vol = next(g.repere for g in garanties if "Vol" in g.titre)
    assert sens.garantie_de("3.1.2.2", garanties) == "3.1.2"
    assert sens.garantie_de("3.1.6.2.4", garanties) == vol, "un sous-article sans clause à lui"
    assert sens.garantie_de("2.10", garanties) == next(g.repere for g in garanties if g.chemin[0].startswith("2 "))
    assert sens.garantie_de("12", garanties) is None
    assert sens.numero("Article 2.4 Venues d’eau et gel") == "2.4" and sens.numero("Titre IX Assistance") == "titre ix"


def test_les_vecteurs_ne_sont_calcules_qu_une_fois(base):
    appels = []

    def compte(textes):
        appels.append(len(textes))
        return faux(textes)

    n = sens.indexer(base, "c1", compte)
    assert n["calcules"] == 3 * n["garanties"] and appels
    assert sens.indexer(base, "c1", compte)["calcules"] == 0, "rien n'a changé : rien n'est recalculé"
    index = sens.charger(base, "c1", "titres")
    assert set(index) == {g.repere for g in attendu.garanties(base, "c1")}
    tempete = next(g for g in attendu.garanties(base, "c1") if "Tempête" in g.titre)
    assert sens.texte(tempete, base.clauses("c1"), "titres") == " › ".join(tempete.chemin)
    assert sens.texte(tempete, base.clauses("c1"), "debut").startswith(" › ".join(tempete.chemin) + " — ")


def test_le_reglage_garde_les_premieres_et_coupe_a_l_ecart():
    classement = [("a", 0.90), ("b", 0.89), ("c", 0.80), ("d", 0.79)]
    assert sens.Reglage(3).garder(classement) == ["a", "b", "c"]
    assert sens.Reglage(3, 0.05).garder(classement) == ["a", "b"]
    assert sens.Reglage(1).garder([]) == []


def _jeu(dossier_donnees, cas):
    racine = dossier_donnees / "sept"
    (racine / "annotations").mkdir(parents=True)
    (racine / "sinistres.jsonl").write_text("".join(
        json.dumps({"id": i, "sinistre": d}, ensure_ascii=False) + "\n" for i, d, _ in cas), encoding="utf-8")
    (racine / "annotations" / "c1.jsonl").write_text("".join(
        json.dumps({"sinistre_id": i, "attendu": "COUVERT", "clauses_attendues": refs}, ensure_ascii=False) + "\n"
        for i, _, refs in cas), encoding="utf-8")


def test_la_mesure_compare_les_embeddings_et_le_modele(base, tmp_path):
    donnees = tmp_path / "data"
    _jeu(donnees, [("t1", "La tempête a arraché le store", ["3.1.2.1"]),
                   ("t2", "Un vol dans la cave", ["3.1.6.2"]),
                   ("t3", "Rien à voir", ["12"])])
    sens.indexer(base, "c1", faux)
    modele = Modele({"chapitres": ["3.1.2"], "motif": ""}, {"chapitres": ["3.1.2"], "motif": ""})
    modele.dernier_usage = {"prompt_tokens": 1000, "completion_tokens": 50}
    r = designation.mesurer(base, donnees, ["c1"], ["sept"], faux, modele="faux-large", llm=modele,
                            variantes=("titres",), reglages=(sens.Reglage(1),))
    res = r["jeux"]["sept"]["resultats"]
    assert r["jeux"]["sept"]["n"] == 2 and r["ecartes"]["c1 sept"] == ["t3 (12)"]
    assert res["titres k=1"].trouves == 2, "chacun trouve sa garantie en tête"
    assert res["modèle faux-large"].trouves == 1 and res["modèle faux-large"].manques[0].startswith("t2 : ")
    assert r["compte_modele"]["c1 sept"]["appels"] == 2
    gardees = json.loads((donnees / "debug" / "designation_c1_sept_faux-large.json").read_text(encoding="utf-8"))
    assert gardees == {"t1": ["3.1.2"], "t2": ["3.1.2"]}
    # Une seconde mesure reprend les désignations gardées, sans appeler le modèle.
    r2 = designation.mesurer(base, donnees, ["c1"], ["sept"], faux, modele="faux-large",
                             variantes=("titres",), reglages=(sens.Reglage(1),))
    assert r2["compte_modele"]["c1 sept"]["appels"] == 0
    assert r2["jeux"]["sept"]["resultats"]["modèle faux-large"].trouves == 1
    assert "trouvés" in designation.texte(r2, details=True) and "manque t2" in designation.texte(r2, details=True)
