"""La logique de l'API (`couverture/api/service.py`), sans serveur ni FastAPI : l'oracle Python tient lieu de
moteur, une base temporaire tient lieu de base des contrats (20/11/2026)."""

from __future__ import annotations

import pytest

from couverture.api import service
from couverture.contrat.base import Base, Contrat
from couverture.models import Clause, Faits, TypeClause
from moteur_reference import Contrat as Regles, Explorateur
from couverture.analyse import chaine, prolog

CONTRAT = "assureur-a-habitation-2025"


@pytest.fixture(scope="module")
def regles():
    return Regles(prolog.fichier_regles(CONTRAT))


@pytest.fixture
def oracle(regles):
    def decider(f):  # comme moteur.pl : libellés et preuves des garanties retenues
        d = Explorateur(regles, f).decider()
        for r in d["retenues"] + d.get("possibles", []) + d.get("accessoires", []):
            g = next(x for x in regles.regles("garantie", 4) if x.args[0] == r["id"])
            r.update(garantie=g.args[1], article=g.args[2], motif="…",
                     preuves=[{"article": g.args[2], "texte": g.args[3], "role": "garantie"}])
        return d
    return decider


@pytest.fixture
def base(tmp_path, regles):
    """Une base avec le contrat A et, pour chaque garantie des règles, une clause qui porte son texte."""
    b = Base(tmp_path / "b.sqlite")
    clauses, vus = [], set()
    for g in regles.regles("garantie", 4):
        article, texte = str(g.args[2]), str(g.args[3])
        if article in vus:
            continue
        vus.add(article)
        clauses.append(Clause(id=article, article=article, titre=str(g.args[1]), chemin=[article], texte=texte,
                              type=TypeClause.GARANTIE))
    b.enregistrer(Contrat(id=CONTRAT, assureur="A", statut="OK"), clauses, "")
    return b


def test_faits_aller_retour():
    faits = {"evenement": ["vol"], "bien": ["velo"], "lieu": ["cave"], "fermeture": "cadenas"}
    assert service.faits_depuis(chaine.faits_lisibles(faits)) == faits
    assert service.faits_depuis(Faits()) == {}


def test_decision_couverte_avec_citation(base, oracle):
    faits = {"evenement": ["responsabilite"], "origine_rc": "personne", "victime": "tiers"}
    _, r = service.decider(base, CONTRAT, faits, oracle)
    assert r["decision"] == "COUVERT" and r["citations"] and r["mode"].startswith("regles:aucun")
    assert r["faits"]["origine_rc"] == "personne"
    assert {"variable": "evenement", "libelle": "Événement", "valeur": "responsabilité civile"} == r["faits_affiches"][0]


def test_incertain_puis_reponse_du_client(base, oracle):
    """Un « incertain » dit quoi demander ; la réponse ajoutée aux faits tranche (le vélo dans la cave)."""
    _, r = service.decider(base, CONTRAT, {"evenement": ["vol"], "bien": ["velo"], "lieu": ["cave"]}, oracle)
    assert r["decision"] == "INCERTAIN"
    fermeture = next(q for q in r["a_preciser"] if q["variable"] == "fermeture")
    assert fermeture["nature"] == "question" and "cadenas" in fermeture["valeurs"]
    assert fermeture["libelles"]["serrure_surete"] == "serrure de sûreté"
    assert set(fermeture["libelles"]) == set(fermeture["valeurs"])
    assert not any(q["variable"] == "serrure_surete" for q in r["a_preciser"]), "une seule question (7.248)"
    _, r2 = service.decider(base, CONTRAT, r["faits"] | {"fermeture": "cadenas"}, oracle)
    assert r2["decision"] == "NON_COUVERT"


def test_fermeture_a_cle_redemande_la_serrure(base, oracle):
    """« Fermé à clé » sans plus ne dit pas quelle serrure : seules les deux serrures sont proposées (7.248)."""
    faits = {"evenement": ["vol"], "bien": ["velo"], "lieu": ["garage"], "fermeture": "cle", "effraction": "oui"}
    _, r = service.decider(base, CONTRAT, faits, oracle)
    fermeture = next(q for q in r["a_preciser"] if q["variable"] == "fermeture")
    assert fermeture["valeurs"] == ["serrure_surete", "serrure_ordinaire"]
    _, r2 = service.decider(base, CONTRAT, faits | {"fermeture": "serrure_surete"}, oracle)
    assert r2["decision"] == "COUVERT"


def test_faits_hors_vocabulaire_signales(base, oracle):
    _, r = service.decider(base, CONTRAT, {"evenement": ["responsabilite"], "couleur": "bleu",
                                          "origine_rc": "soucoupe"}, oracle)
    assert any("couleur" in a for a in r["avertissements"]) and any("soucoupe" in a for a in r["avertissements"])
    assert "couleur" not in r["faits"]


def test_contrat_inconnu_ou_sans_regles(base, oracle):
    with pytest.raises(KeyError):
        service.decider(base, "inconnu", {"evenement": ["vol"]}, oracle)
    base.enregistrer(Contrat(id="sans-regles"), [], "")
    with pytest.raises(LookupError):
        service.decider(base, "sans-regles", {"evenement": ["vol"]}, oracle)


def test_analyse_un_fait_non_confirme_devient_la_question(base, oracle):
    """Un fait décisif que la confirmation n'a pas retrouvé (7.49) : retiré des faits rendus, première question."""
    class Chaine:
        decideur = staticmethod(oracle)

        def analyser(self, sinistre):
            resultat, _ = service.decider(base, CONTRAT, {"evenement": ["vol"], "bien": ["velo"], "lieu": ["cave"],
                                                          "fermeture": "cadenas"}, oracle)
            resultat.verdict.avertissements.append("fermeture" + service.NON_CONFIRME)
            return resultat

    _, r = service.analyser(Chaine(), "On m'a volé mon vélo dans la cave.")
    assert "fermeture" not in r["faits"] and r["a_preciser"][0]["variable"] == "fermeture"


def test_traduction_des_conditions_declaree():
    """7.169. Chaque jeu de conditions dit s'il est traduit en entier ; sans déclaration, il ne l'est pas."""
    import json

    from couverture.analyse import prolog

    declare = json.loads((prolog.DOSSIER / "traduction.json").read_text(encoding="utf-8"))
    for contrat_id, d in declare.items():
        if contrat_id.startswith("_"):
            continue
        assert service.traduction(contrat_id) == {"complet": d["complet"], "traduction": d["detail"]} and d["detail"]
    assert service.traduction("contrat-inconnu") == {"complet": False, "traduction": ""}


def test_souscription_publiee_et_gardee_a_la_decision(base, oracle):
    """Le contrat dit ce que ses conditions particulières précisent ; donnée dans les faits, une option n'est pas
    retirée comme « hors sujet » et n'est plus demandée (7.141)."""
    public = service.contrat_public(base.contrat(CONTRAT))
    assert {s["variable"] for s in public["souscription"]} == {"couverture_rc_locative", "option_materiel_multimedia"}
    assert all(s["libelle"] and set(s["libelles"]) == set(s["valeurs"]) for s in public["souscription"])
    faits = {"evenement": ["accident"], "bien": ["appareil_informatique"], "lieu": ["logement"]}
    _, r = service.decider(base, CONTRAT, faits, oracle)
    assert r["decision"] == "INCERTAIN" and "option_materiel_multimedia" in {p["variable"] for p in r["a_preciser"]}
    _, r = service.decider(base, CONTRAT, faits | {"option_materiel_multimedia": "oui"}, oracle)
    assert r["decision"] == "COUVERT" and r["faits"]["option_materiel_multimedia"] == "oui"
    assert r["faits_affiches"][-1]["libelle"] == "Garantie « matériel multimédia » souscrite"


def test_plusieurs_sinistres_par_les_regles_rendent_les_questions_de_chacun():
    """7.222 : à plusieurs sinistres, la chaîne de règles rangeait ses questions dans chaque ligne de `sinistres`,
    que l'écran ne lisait pas : aucune question affichée. L'ensemble les reprend, précédées du titre."""
    from couverture.models import Decision, Resultat, Verdict

    def partie(titre):
        r = Resultat(sinistre=titre, contrat_id=CONTRAT, methode="regles", faits=Faits(), clauses_consultees=[],
                     verdict=Verdict(decision=Decision.INCERTAIN, justification="."))
        r.titre = titre
        return r

    class Pipeline:
        def analyser(self, sinistre, **_):
            return Resultat(sinistre=sinistre, contrat_id=CONTRAT, methode="regles", faits=Faits(),
                            clauses_consultees=[], verdict=Verdict(decision=Decision.INCERTAIN, justification="."),
                            parties=[partie("Le vol"), partie("La fuite")])

    _, sortie = service.analyser(Pipeline(), "Deux sinistres.")
    assert [x["titre"] for x in sortie["sinistres"]] == ["Le vol", "La fuite"]
    assert [p["variable"] for p in sortie["a_preciser"]] == ["evenement_1", "evenement_2"]
    assert sortie["a_preciser"][0]["question"].startswith("Le vol — ")


def test_la_bougie_qui_a_brule_nomme_la_garantie_incendie(regles):
    """7.222 : « la table a brûlé », sans embrasement dit. La garantie incendie porte sur l'événement (une de ses
    conditions sur l'événement est établie, aucune n'est réfutée) : le refus la nomme et cite ce qui l'écarte, au
    lieu de « aucune garantie de ce contrat ne porte sur cet événement »."""
    faits = {"evenement": ["incendie"], "bien": ["mobilier_jardin"], "lieu": ["jardin"], "flammes": "oui"}
    d = Explorateur(regles, faits).decider()
    assert d["decision"] == "NON_COUVERT" and "incendie" in d["visent_evenement"]
    # Lu à l'essai : « feu propagé : non ». La définition de l'incendie est alors réfutée : la garantie reste nommée,
    # et c'est cette définition qui l'écarte.
    d = Explorateur(regles, faits | {"embrasement": "non"}).decider()
    assert d["decision"] == "NON_COUVERT" and "incendie" in d["visent_evenement"]
    assert "vol_batiment" not in d["visent_evenement"]


def test_un_sinistre_couvert_n_a_rien_a_demander_au_client():
    """7.232 (vu à l'essai) : la chaîne de règles range aussi ses réserves dans les questions du verdict ; à plusieurs
    sinistres, l'écran les demandait au client pour un sinistre déjà couvert. Seul un « à préciser » a des questions,
    et une réserve n'en devient jamais une."""
    reserve = {"variable": "travaux", "nature": "reserve", "question": "Des travaux sont-ils en cours ?", "valeurs": []}
    question = {"variable": "fermeture", "nature": "question", "question": "Comment le local était-il fermé ?",
                "valeurs": ["cle"]}
    couvert = {"decision": "COUVERT", "a_preciser": [reserve], "questions": ["Des travaux sont-ils en cours ?"]}
    doute = {"decision": "INCERTAIN", "a_preciser": [question, dict(reserve, variable="gel", question="Le gel ?")],
             "questions": ["Comment le local était-il fermé ?", "Le gel ?"]}
    a_preciser, questions = service.rassembler([("La vitre", couvert), ("Le vol", doute)])
    assert questions == ["Le vol — Comment le local était-il fermé ?"]
    assert [p["variable"] for p in a_preciser if p["nature"] == "question"] == ["fermeture_2"]
    assert couvert["a_preciser"] == [reserve], "la réserve reste dans la ligne du sinistre couvert"
