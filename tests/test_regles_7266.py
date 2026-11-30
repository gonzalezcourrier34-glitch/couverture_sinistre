"""Les corrections de 7.266, sur le moteur de référence (sans SWI-Prolog) : le lieu hors de l'adresse assurée, le
bien confié par un tiers, le propriétaire d'appartement (A, 1.1), le délai de déclaration du multimédia (B, 3.1.7.4),
l'appareil à l'origine d'une fuite (B, 3.1.4.2), et les exclusions qui se demandent dès que la déclaration en évoque
la situation (la corrosion, le contrôle de la citerne)."""

from pathlib import Path

import pytest
from moteur_reference import Contrat, Moteur

REGLES = Path(__file__).resolve().parents[1] / "regles"


@pytest.fixture(scope="module")
def a():
    return Contrat(REGLES / "assureur-a-habitation-2025.pl")


@pytest.fixture(scope="module")
def b():
    return Contrat(REGLES / "assureur-b-habitation-2017.pl")


def decision(contrat, faits):
    return Moteur(contrat, faits).decider()["decision"]


def par_garantie(contrat, faits):
    return {g["id"]: g for g in Moteur(contrat, faits).decider()["garanties"]}


EAU = {"evenement": ["degat_eaux"], "lieu": ["logement"], "cause_eau": "fuite_installation"}


def test_le_proprietaire_d_un_appartement_n_assure_que_son_contenu(a):
    parquet = {**EAU, "bien": ["element_batiment"], "statut_logement": "proprietaire"}
    assert decision(a, {**parquet, "type_habitation": "appartement"}) == "NON_COUVERT"
    assert decision(a, {**parquet, "type_habitation": "maison"}) == "COUVERT"
    assert decision(a, parquet) == "INCERTAIN", "propriétaire établi, logement inconnu : la question se pose"
    meubles = {**parquet, "type_habitation": "appartement", "bien": ["element_batiment", "mobilier"]}
    assert decision(a, meubles) == "COUVERT", "le contenu reste couvert"


def test_un_bien_hors_de_l_adresse_assuree_n_est_pas_dans_le_batiment(a):
    foudre = {"evenement": ["foudre", "electricite"], "bien": ["electronique"]}
    assert decision(a, {**foudre, "lieu": ["autre_batiment"]}) == "NON_COUVERT"
    assert decision(a, {**foudre, "lieu": ["logement"]}) == "COUVERT"


def test_le_controle_de_la_citerne_se_demande_quand_le_mazout_est_en_cause(a):
    rc = {"evenement": ["mazout", "responsabilite"], "bien": ["plantation"], "lieu": ["jardin"],
          "origine_rc": "immeuble"}
    g = par_garantie(a, rc)["rc_immeuble"]
    assert g["decision"] == "INCERTAIN" and "controle_citerne_respecte" in g["questions"]
    assert par_garantie(a, {**rc, "controle_citerne_respecte": "non"})["rc_immeuble"]["decision"] == "NON_COUVERT"
    assert par_garantie(a, {**rc, "controle_citerne_respecte": "oui"})["rc_immeuble"]["decision"] == "COUVERT"


def test_la_corrosion_se_demande_quand_la_canalisation_est_apparente(a, b):
    for contrat, g in ((a, "degats_eaux"), (b, "degats_eaux_3_1_4")):
        eau = {**EAU, "bien": ["element_batiment"]}
        assert par_garantie(contrat, {**eau, "canalisation_encastree": "non"})[g]["decision"] == "INCERTAIN"
        assert par_garantie(contrat, {**eau, "canalisation_encastree": "oui"})[g]["decision"] == "COUVERT"
        assert par_garantie(contrat, {**eau, "corrosion_visible": "oui"})[g]["decision"] == "NON_COUVERT"
        assert par_garantie(contrat, eau)[g]["decision"] == "COUVERT", "rien ne l'évoque : une réserve, pas une question"


def test_le_vol_d_un_bien_confie_par_un_tiers(b):
    vol = {"evenement": ["vol"], "bien": ["appareil_audiovisuel"], "lieu": ["logement"], "plainte_deposee": "oui",
           "effraction": "oui"}
    assert par_garantie(b, {**vol, "proprietaire": "tiers"})["vol_batiment"]["decision"] == "NON_COUVERT"
    assert par_garantie(b, {**vol, "proprietaire": "assure"})["vol_batiment"]["decision"] != "NON_COUVERT"


def test_le_multimedia_declare_apres_quinze_jours(b):
    bris = {"evenement": ["bris"], "bien": ["electronique"], "lieu": ["logement"]}
    assert decision(b, {**bris, "delai_declaration": "de_16_a_30_jours"}) == "NON_COUVERT"
    assert decision(b, {**bris, "delai_declaration": "de_2_a_8_jours"}) != "NON_COUVERT"


def test_l_appareil_a_l_origine_de_la_fuite_est_exclu_le_reste_couvert(b):
    seul = {**EAU, "bien": ["appareil_electromenager"], "bien_a_l_origine_sinistre": "oui"}
    assert decision(b, seul) == "NON_COUVERT"
    assert decision(b, {**seul, "bien": ["appareil_electromenager", "element_batiment"]}) == "COUVERT"
