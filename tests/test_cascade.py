"""La cascade de 7.262 : la règle d'acceptation, le calcul sur deux bilans, la commande, et la décision des règles
gardée dans le bilan de `juger`."""

import argparse
import json

from test_clauses import base  # noqa: F401  (la fixture)

from couverture.mesure import cascade


def ligne(id_, obtenu, attendu, regles=None, secondes=10.0, envoyes=10_000, recus=1_000):
    l = {"id": id_, "attendu": attendu, "obtenu": obtenu, "juste": obtenu == attendu, "secondes": secondes,
         "envoyes": envoyes, "cache": 0, "recus": recus}
    if regles:
        l["decision_regles"] = regles
    return l


def test_la_reponse_rapide_n_est_gardee_que_ferme_et_signee_par_les_regles():
    assert cascade.accepter(ligne("x", "COUVERT", "COUVERT", regles="COUVERT"))
    assert cascade.accepter(ligne("x", "NON_COUVERT", "COUVERT", regles="NON_COUVERT"))
    assert not cascade.accepter(ligne("x", "COUVERT", "COUVERT", regles="INCERTAIN"))
    assert not cascade.accepter(ligne("x", "INCERTAIN", "INCERTAIN", regles="INCERTAIN"))
    assert not cascade.accepter(ligne("x", "COUVERT", "COUVERT")), "sans les règles, pas de cascade"


def test_la_cascade_prend_le_grand_modele_quand_le_rapide_n_est_pas_garde():
    rapide = {"modele": "mistral-medium-2604", "cas": [
        ligne("a", "COUVERT", "COUVERT", regles="COUVERT", secondes=15),
        ligne("b", "INCERTAIN", "NON_COUVERT", regles="NON_COUVERT", secondes=20),
        ligne("c", "COUVERT", "NON_COUVERT", regles="COUVERT", secondes=12),
        ligne("seul", "COUVERT", "COUVERT", regles="COUVERT")]}
    lent = {"modele": "mistral-large-latest", "cas": [
        ligne("a", "INCERTAIN", "COUVERT", secondes=150), ligne("b", "NON_COUVERT", "NON_COUVERT", secondes=160),
        ligne("c", "NON_COUVERT", "NON_COUVERT", secondes=170)]}
    c = cascade.combiner(rapide, lent)
    par_id = {x.id: x for x in c.choix}
    assert par_id["a"].rapide_garde and par_id["a"].juste and par_id["a"].secondes_ensemble == 15
    assert not par_id["b"].rapide_garde and par_id["b"].obtenu == "NON_COUVERT"
    assert par_id["b"].secondes_ensemble == 160 and par_id["b"].secondes_a_la_suite == 180
    assert par_id["c"].obtenu == "COUVERT" and not par_id["c"].juste, "le couvert à tort signé par les règles passe"
    assert c.absents == ["seul"]
    texte = "\n".join(c.resume())
    assert "2/3 réponses justes" in texte and "Couverts à tort : 1" in texte and "gardée : 2/3" in texte
    assert par_id["a"].dollars_a_la_suite < par_id["a"].dollars_ensemble


def test_la_commande_cascade(tmp_path, capsys):
    from couverture.cli import cascade as commande

    r, l = tmp_path / "r.json", tmp_path / "l.json"
    r.write_text(json.dumps({"modele": "mistral-medium-2604", "cas": [ligne("a", "COUVERT", "COUVERT", "COUVERT")]}))
    l.write_text(json.dumps({"modele": "mistral-large-latest", "cas": [ligne("a", "COUVERT", "COUVERT")]}))
    a = argparse.Namespace(paire=[[str(r), str(l)], [str(r), str(l)]])
    assert commande.executer(a, None, tmp_path) == 0
    sortie = capsys.readouterr().out
    assert "1/1 réponses justes" in sortie and "Ensemble" in sortie and "2/2 réponses justes" in sortie


def test_le_bilan_de_juger_garde_la_decision_des_regles(base, monkeypatch, capsys, tmp_path):
    from types import SimpleNamespace

    from test_clauses import DECLARATION, Modele, jugements, resultat_des_regles

    from couverture import llm
    from couverture.cli import commun, juger
    from couverture.models import Decision

    grand = Modele({"chapitres": ["3.1.2"], "motif": ""}, jugements(**{"3_1_2_1": "couvre"}))
    monkeypatch.setattr(llm, "MistralLLM", lambda modele, **_: grand)
    chaine = SimpleNamespace(analyser=lambda sinistre: resultat_des_regles(Decision.INCERTAIN))
    monkeypatch.setattr(commun, "chaine", lambda base, contrat: chaine)
    monkeypatch.setattr(juger, "fichiers_jeu", lambda donnees, contrat, jeu: ("s", "a"))
    monkeypatch.setattr(juger, "charger_cas", lambda s, a: [{"id": "x1", "sinistre": DECLARATION, "attendu": "COUVERT"}])
    (tmp_path / "debug").mkdir()
    a = argparse.Namespace(contrat="c1", sinistre=None, jeu="essai", cas=[], modele="grand", regles=True,
                           detail=False, echantillon=0, mesure_finale=False, paralleles=1, rejouer=False, hybride=False)
    juger.executer(a, base, tmp_path)
    capsys.readouterr()
    bilans = list(tmp_path.rglob("juger_bilan_*.json"))
    assert bilans, "le bilan est écrit"
    cas = json.loads(bilans[0].read_text(encoding="utf-8"))["cas"]
    assert cas[0]["decision_regles"] == "INCERTAIN"


def test_analyser_les_cas_d_un_jeu_vu_et_pas_d_un_jeu_jamais_vu(base, monkeypatch, capsys, tmp_path):
    """`couverture analyser --jeu --cas` : l'attendu et l'analyse des règles pour chaque cas ; un jeu jamais vu est
    refusé (7.265)."""
    import pytest
    from types import SimpleNamespace

    from test_clauses import DECLARATION, resultat_des_regles

    from couverture.cli import analyser
    from couverture.mesure import evaluation
    from couverture.models import Decision

    monkeypatch.setattr(evaluation, "fichiers_jeu", lambda donnees, contrat, jeu: ("s", "a"))
    monkeypatch.setattr(evaluation, "charger_cas",
                        lambda s, a: [{"id": "x1", "sinistre": DECLARATION, "attendu": "COUVERT"}])
    monkeypatch.setattr(analyser, "chaine", lambda base, contrat: SimpleNamespace(
        analyser=lambda texte: resultat_des_regles(Decision.INCERTAIN)))
    monkeypatch.setattr(analyser, "afficher", lambda r: f"réponse : {r.verdict.decision.value}")
    monkeypatch.setattr(evaluation, "JEUX_JAMAIS_VUS", ("huit",))
    a = argparse.Namespace(contrat="c1", sinistre=None, jeu="sept", cas=["x1"], json=False, detail=True)
    assert analyser.executer(a, base, tmp_path) == 0
    sortie = capsys.readouterr().out
    assert "=== x1 (attendu COUVERT)" in sortie and "réponse : INCERTAIN" in sortie
    with pytest.raises(SystemExit):
        analyser.executer(argparse.Namespace(contrat="c1", sinistre=None, jeu="huit", cas=["x1"], json=False,
                                             detail=True), base, tmp_path)
