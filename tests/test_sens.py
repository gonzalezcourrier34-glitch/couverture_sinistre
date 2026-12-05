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
    racine = dossier_donnees / "jeux_cas" / "sept"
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


def test_les_chapitres_communs_s_ajoutent_toujours(base, tmp_path):
    donnees = tmp_path / "data"
    _jeu(donnees, [("t1", "La tempête a arraché le store", ["3.1.2.1"]),
                   ("t2", "Un vol dans la cave", ["3.1.6.2"])])
    sens.indexer(base, "c1", faux)
    (donnees / "debug").mkdir(parents=True)
    (donnees / "debug" / "designation_c1_sept_faux-large.json").write_text(
        json.dumps({"t1": ["3.1.2"], "t2": ["3.1.2", "3.1.6"]}), encoding="utf-8")
    fixes = designation.communs(base, donnees, "c1", "sept", "faux-large")
    assert fixes == ["3.1.2"], "désigné dans les deux cas ; 3.1.6 une fois sur deux, sous le seuil"
    r = designation.mesurer(base, donnees, ["c1"], ["sept"], faux, variantes=("titres",),
                            reglages=(sens.Reglage(1),), communs={"c1": fixes})
    res = r["jeux"]["sept"]["resultats"]["communs + titres k=1"]
    assert res.trouves == 2, "t2 : le commun 3.1.2, puis la garantie vol, la plus proche des autres"
    assert res.dossiers[0] >= r["jeux"]["sept"]["resultats"]["titres k=1"].dossiers[0]


def test_les_phrases_d_une_clause():
    assert sens.phrases("Nous garantissons les dommages. - les fuites des conduites ; - le gel des canalisations\nNon.") \
        == ["Nous garantissons les dommages.", "les fuites des conduites ;", "le gel des canalisations"]


def test_chaque_garantie_a_ses_phrases_et_la_meilleure_gagne(base):
    attendu.enregistrer(base, "c1")
    toutes = sens.textes_des_phrases(base, "c1", "phrases")
    chapeau = [g for g in attendu.garanties(base, "c1") if len(g.chemin) == 1]
    for g in chapeau:
        assert not any("Tempête" in t for t in toutes[g.repere]), "un chapeau ne prend pas les phrases de ses enfants"
    seules = sens.textes_des_phrases(base, "c1", "phrases_garantie")
    assert sum(map(len, seules.values())) < sum(map(len, toutes.values()))
    n = sens.indexer_phrases(base, "c1", faux)
    assert n["calcules"] == n["phrases"] > 0 and sens.indexer_phrases(base, "c1", faux)["calcules"] == 0
    index = sens.charger_phrases(base, "c1", "phrases")
    premiere = sens.classer_phrases(faux(["un vol"])[0], index)[0][0]
    assert any("vol" in t.lower() for t in toutes[premiere])


def test_les_voisins_reprennent_les_designations_de_la_banque(base, tmp_path):
    donnees = tmp_path / "data"
    _jeu(donnees, [("t1", "La tempête a arraché le store", ["3.1.2.1"]),
                   ("t2", "Un vol dans la cave", ["3.1.6.2"]),
                   ("t3", "Encore une tempête sur le toit", ["3.1.2"])])
    sens.indexer(base, "c1", faux)
    sens.indexer_phrases(base, "c1", faux)
    (donnees / "debug").mkdir(parents=True)
    (donnees / "debug" / "designation_c1_sept_faux-large.json").write_text(
        json.dumps({"t1": ["3.1.2"], "t2": ["3.1.6"], "t3": ["3.1.2"]}), encoding="utf-8")
    r = designation.mesurer(base, donnees, ["c1"], ["sept"], faux, modele="faux-large", banque="sept",
                            variantes=("phrases",), reglages=(sens.Reglage(1),), voisins=(1,), communs={"c1": []})
    res = r["jeux"]["sept"]["resultats"]
    assert res["voisins n=1"].trouves == 2, "t1 et t3 sont voisins l'un de l'autre ; t2 n'a pas de voisin « vol »"
    assert res["voisins n=1"].manques == ["t2 : " + res["voisins n=1"].manques[0].split(" : ")[1]]
    assert res["communs + voisins n=1 + phrases k=3"].trouves == 3, "les phrases rattrapent le vol"
    assert "phrases k=1" in res


def test_les_doublons_du_vocabulaire(tmp_path):
    from couverture.mesure import doublons

    (tmp_path / "commun.json").write_text(json.dumps({"variables": {
        "travaux_batiment": {"libelle": "Travaux", "question": "Des travaux au bâtiment ?", "valeurs": ["oui", "non"]},
        "vol_cave": {"libelle": "Cave", "question": "Le vol a-t-il eu lieu dans la cave ?", "valeurs": ["oui"]}}}),
        encoding="utf-8")
    (tmp_path / "b.json").write_text(json.dumps({"variables": {
        "travaux_construction": {"libelle": "Travaux", "question": "Des travaux de construction au bâtiment ?",
                                 "valeurs": ["oui", "non"]}}}), encoding="utf-8")
    vs = doublons.variables(tmp_path)
    assert {v.nom for v in vs} == {"travaux_batiment", "vol_cave", "travaux_construction"}
    assert doublons.paires_de_reference({v.nom for v in vs}) == {frozenset({"travaux_batiment", "travaux_construction"})}

    def mots(textes):
        return [[float(m in t.lower()) for m in ("travaux", "vol", "cave", "bâtiment")] for t in textes]

    premiere = doublons.classer(vs, mots([v.texte("question") for v in vs]))[0]
    assert {premiere[1].nom, premiere[2].nom} == {"travaux_batiment", "travaux_construction"}
    texte = doublons.mesurer(tmp_path, mots, montrer=2)
    assert "N=10 : 1/1" in texte and "* " in texte


def test_l_alerte_montre_les_variables_proches_de_meme_nature():
    from couverture.mesure import doublons

    existantes = [doublons.Variable("travaux_batiment", "commun", "Travaux", "Des travaux au bâtiment ?", ("oui",)),
                  doublons.Variable("option_travaux", "b", "Option travaux", "Option travaux souscrite ?", ("oui",),
                                    doublons.SOUSCRIPTION),
                  doublons.Variable("vol_cave", "commun", "Cave", "Le vol était-il dans la cave ?", ("oui",))]
    proposees = [{"variable": "travaux_construction", "question": "Des travaux de construction au bâtiment ?",
                  "valeurs": ["oui"]},
                 {"variable": "vol_cave", "question": "déjà connue", "valeurs": ["oui"]}]

    def mots(textes):
        return [[float(m in t.lower()) for m in ("travaux", "bâtiment", "cave")] for t in textes]

    lignes = doublons.alerter(proposees, existantes, mots, seuil=0.5)
    assert len(lignes) == 1 and "travaux_construction ressemble à travaux_batiment" in lignes[0]
    assert not any("option_travaux" in x for x in lignes), "une question de lecture ne se compare pas aux options"
    assert doublons.alerter(proposees, existantes, mots, seuil=1.01) == [], "rien au-dessus du seuil"


def test_la_lecture_designe_par_le_sens_sans_appeler_le_modele(base):
    from test_clauses import DECLARATION, jugements

    from couverture.analyse import clauses
    from couverture.models import Decision

    attendu.enregistrer(base, "c1")
    tempete = next(g.repere for g in attendu.garanties(base, "c1") if "Tempête" in g.titre)
    vus = []

    def sens_(declaration):
        vus.append(declaration)
        return [tempete, "inconnue"]

    modele = Modele(jugements(**{"3_1_2_1": "couvre"}))      # une seule réponse : le jugement
    lecture = clauses.lire(base, "c1", modele, DECLARATION, regles=Decision.COUVERT, designation="sens", sens=sens_)
    assert vus == [DECLARATION] and len(modele.recus) == 1, "pas d'appel au modèle pour désigner"
    assert lecture.designation == "sens" and lecture.garanties == [tempete], "prise telle quelle, l'inconnue ignorée"
    assert lecture.decision == Decision.COUVERT


def test_le_designateur_met_les_communs_puis_les_plus_proches(base):
    attendu.enregistrer(base, "c1")
    sens.indexer_phrases(base, "c1", faux)
    tout = [g.repere for g in attendu.garanties(base, "c1")]
    d = sens.Designateur(base, "c1", embed=faux, variante="phrases", k=1, fixes=[tout[0]])
    choisies = d("un vol dans la cave")
    assert choisies[0] == tout[0] and len(choisies) == 2
    assert any("vol" in t.lower() for t in sens.textes_des_phrases(base, "c1", "phrases")[choisies[1]])
    assert d("un vol dans la cave") == choisies, "même déclaration, mêmes garanties"


def test_la_contre_verification_ne_retire_le_couvert_que_sur_la_declaration(base):
    """7.283 : une raison de ne pas couvrir qui cite la déclaration rend « à préciser » ; sans passage cité, elle
    reste un point à confirmer à côté du « couvert »."""
    from test_clauses import DECLARATION, jugements

    from couverture.analyse import clauses
    from couverture.models import Decision

    def lire(raison):
        modele = Modele({"chapitres": ["3.1.2.1"], "motif": "tempête"}, jugements(**{"3_1_2_1": "couvre"}),
                        {"raisons": [raison]})
        return clauses.lire(base, "c1", modele, DECLARATION, regles=Decision.COUVERT, contre_verification=True)

    evoquee = {"clause": "3.1.2.2", "effet": "a_verifier", "extrait_contrat": "Les objets non fixés",
               "extrait_declaration": "Rien n'était fixé", "question": "Les chaises étaient-elles fixées ?"}
    lecture = lire(evoquee)
    assert lecture.decision == Decision.INCERTAIN and "Les chaises étaient-elles fixées ?" in lecture.etat.questions
    soupcon = {**evoquee, "extrait_declaration": ""}
    lecture = lire(soupcon)
    assert lecture.decision == Decision.COUVERT and lecture.points == ["Les chaises étaient-elles fixées ?"]
    inventee = {**evoquee, "extrait_declaration": "les chaises n'étaient pas attachées"}
    assert lire(inventee).decision == Decision.COUVERT, "un passage qui n'est pas dans la déclaration ne compte pas"


def test_la_meme_clause_d_un_contrat_a_l_autre(base):
    """7.286 : les vecteurs des phrases donnent un vecteur par clause ; la plus proche d'une clause est elle-même."""
    attendu.enregistrer(base, "c1")
    sens.indexer_phrases(base, "c1", faux)
    v = sens.vecteurs_des_clauses(base, "c1")
    assert v and all(abs(sum(x * x for x in w) - 1) < 1e-6 for w in v.values())
    c = next(iter(v))
    proches = sens.correspondances(v, v, n=2, clauses=[c])[c]
    assert proches[0][0] == c and proches[0][1] > 0.999 and len(proches) == 2
