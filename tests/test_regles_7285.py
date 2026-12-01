"""Les règles de 7.285, sur le moteur de référence (sans SWI-Prolog) : trois exclusions qui avaient laissé passer un
couvert à tort se demandent quand la déclaration en évoque la situation, et seulement alors (A 1.4 les travaux,
B 1.27 la cuisine équipée, D 2.4-c la canalisation enterrée)."""

from pathlib import Path

import pytest
from moteur_reference import Contrat, Moteur

REGLES = Path(__file__).resolve().parents[1] / "regles"


@pytest.fixture(scope="module")
def contrats():
    return {x: Contrat(REGLES / f"assureur-{x}.pl") for x in
            ("a-habitation-2025", "b-habitation-2017", "d-habitation-2026")}


def decision(contrat, faits):
    d = Moteur(contrat, faits).decider()
    return d["decision"], {q for g in d["garanties"] for q in g.get("questions") or []}


EAU = {"evenement": ["degat_eaux"], "lieu": ["logement"], "cause_eau": "fuite_installation", "bien": ["mobilier"]}


def test_les_travaux_font_demander_si_le_logement_etait_habitable(contrats):
    a = contrats["a-habitation-2025"]
    assert decision(a, EAU)[0] == "COUVERT", "sans travaux dits, rien ne se demande"
    travaux = {**EAU, "travaux_batiment": "entretien_reparation"}
    d, questions = decision(a, travaux)
    assert d == "INCERTAIN" and "logement_habitable" in questions
    assert decision(a, {**travaux, "logement_habitable": "non"})[0] == "NON_COUVERT"
    assert decision(a, {**travaux, "logement_habitable": "oui"})[0] == "COUVERT"
    assert decision(a, {**EAU, "travaux_batiment": "aucun"})[0] == "COUVERT"


def test_la_cuisine_equipee_fait_demander_les_conditions_particulieres(contrats):
    b = contrats["b-habitation-2017"]
    eau = {**EAU, "option_degats_eaux": "oui"}
    assert decision(b, eau)[0] == "COUVERT", "sans cuisine équipée en cause, rien ne se demande"
    cuisine = {**eau, "cuisine_equipee": "oui"}
    d, questions = decision(b, cuisine)
    assert d == "INCERTAIN" and "cuisine_equipee_aux_cp" in questions
    assert decision(b, {**cuisine, "cuisine_equipee_aux_cp": "oui"})[0] == "COUVERT"
    assert decision(b, {**cuisine, "cuisine_equipee_aux_cp": "non"})[0] == "NON_COUVERT"


def test_la_canalisation_enterree_se_demande_quand_une_installation_exterieure_est_en_cause(contrats):
    d_ = contrats["d-habitation-2026"]
    assert decision(d_, EAU)[0] == "COUVERT", "une fuite dans la maison ne fait pas poser la question"
    piscine = {**EAU, "cause_eau": "piscine_exterieure"}
    d, questions = decision(d_, piscine)
    assert d == "INCERTAIN" and "canalisation_enterree" in questions
    assert decision(d_, {**piscine, "canalisation_enterree": "non"})[0] == "COUVERT"
    assert decision(d_, {**piscine, "canalisation_enterree": "oui"})[0] == "NON_COUVERT"
    jardin = {**EAU, "lieu": ["logement", "jardin"]}
    assert decision(d_, jardin)[0] == "INCERTAIN"
